"""The universal Production entity for ``/api/platform/v1``.

Directive section D.1 names ``Production`` among the universal entities, and both
product proof lists in sections D.2 and D.3 require "project and production
discovery" before a read-only integration can be accepted. Neither product could
prove it: ``Project`` had a platform identity, ``Production`` did not, so a unit
of output existed only inside whichever product happened to hold it and no
adapter could reference one.

The boundary mirrors the Project entity and is the reason this is one table:

* the platform owns **identity and lifecycle** - which workspace a production
  belongs to, which project it is output *for*, what it is called, whether it is
  running, finished or archived, and who changed it;
* the product owns **the output** - footage, birds, fish, harvest weights,
  costs. None of that is stored here, and ``_COLUMNS`` is asserted against the
  live table so a later change cannot quietly start storing it.

Two invariants are specific to this entity rather than inherited from Project:

**A production's parent project must live in the same workspace.** The reference
is resolved through a workspace-scoped read, so a caller cannot point a
production at another tenant's project id. A foreign project is the same
``404`` as an absent one, which is the concealment every other platform read
path already applies. A production cannot be created under an ``ARCHIVED``
project either: the work container is closed, so it fails closed rather than
silently reopening it.

**Completion is a recorded fact, not a toggle.** ``COMPLETED`` is reachable from
``ACTIVE`` only - a suspended production must be resumed first, so a hold cannot
be bypassed by completing around it - and ``ARCHIVED`` is the only exit from
``COMPLETED``. A production is never moved back to ``ACTIVE`` once finished,
because "this output was completed" is history, and history that can be edited
is not provenance.

Nothing here grants authority. A production row is a unit of output, not a
deliverable, not an acceptance and not an entitlement.
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass
from typing import Any

from persistence import durable
from solspire.organisation_workspace_manager import (
    WorkspaceConflict,
    WorkspaceInvalid,
    WorkspaceNotFound,
    active_workspace_role,
    canonical_subject_ref,
    lock_workspace,
    record_audit_event,
    require_workspace_admin,
)
from solspire.platform_entity_envelope import attach

#: Production lifecycle. ``COMPLETED`` is a recorded outcome; ``ARCHIVED`` is the
#: only state a finished production may move to, because a referenced entity that
#: disappears breaks every reference to it.
LIFECYCLES = ("ACTIVE", "SUSPENDED", "COMPLETED", "ARCHIVED")

#: The universal columns, in one place so the guard in the test suite can assert
#: that no product domain data has been added to the entity.
_COLUMNS = (
    "id", "workspace_id", "project_id", "display_name", "lifecycle",
    "created_by", "created_at", "updated_at", "version", "source_product",
    "external_ref",
)

_SCHEMA: tuple[str, ...] = (
    """CREATE TABLE IF NOT EXISTS platform_productions (
        id TEXT PRIMARY KEY,
        workspace_id TEXT NOT NULL,
        project_id TEXT,
        display_name TEXT NOT NULL,
        lifecycle TEXT NOT NULL DEFAULT 'ACTIVE'
            CHECK(lifecycle IN ('ACTIVE','SUSPENDED','COMPLETED','ARCHIVED')),
        created_by TEXT NOT NULL,
        created_at REAL NOT NULL,
        updated_at REAL NOT NULL,
        version INTEGER NOT NULL DEFAULT 1,
        source_product TEXT,
        external_ref TEXT
    )""",
    """CREATE INDEX IF NOT EXISTS idx_platform_productions_workspace
        ON platform_productions(workspace_id, lifecycle, created_at)""",
    """CREATE INDEX IF NOT EXISTS idx_platform_productions_project
        ON platform_productions(workspace_id, project_id)""",
    """CREATE UNIQUE INDEX IF NOT EXISTS uq_platform_productions_external_ref
        ON platform_productions(workspace_id, source_product, external_ref)
        WHERE source_product IS NOT NULL AND external_ref IS NOT NULL""",
)


@dataclass(frozen=True)
class PlatformProduction:
    id: str
    workspace_id: str
    project_id: str | None
    display_name: str
    lifecycle: str
    created_by: str
    created_at: float
    updated_at: float
    version: int
    source_product: str | None
    external_ref: str | None

    def to_dict(self) -> dict[str, Any]:
        return attach(
            {
                "id": self.id,
                "workspace_id": self.workspace_id,
                "project_id": self.project_id,
                "display_name": self.display_name,
                "lifecycle": self.lifecycle,
                "created_by": self.created_by,
                "created_at": self.created_at,
                "updated_at": self.updated_at,
                "version": self.version,
                "source_product": self.source_product,
                "external_ref": self.external_ref,
                "entity_type": "PRODUCTION",
            },
            "PRODUCTION",
            entity_id=self.id, workspace_id=self.workspace_id,
            lifecycle=self.lifecycle, revision=self.version,
            created_by=self.created_by,
            # A declared product reference is the only evidence the platform has
            # that a product owns this record; without one the platform does.
            source="PRODUCT" if self.source_product else "PLATFORM",
            external_ref=self.external_ref,
        )


def _production(row: Any) -> PlatformProduction:
    return PlatformProduction(
        id=row["id"], workspace_id=row["workspace_id"],
        project_id=row["project_id"], display_name=row["display_name"],
        lifecycle=row["lifecycle"], created_by=row["created_by"],
        created_at=row["created_at"], updated_at=row["updated_at"],
        version=row["version"], source_product=row["source_product"],
        external_ref=row["external_ref"],
    )


def _name(display_name: str) -> str:
    name = (display_name or "").strip()
    if not name or len(name) > 160:
        raise WorkspaceInvalid("Production name must contain 1-160 characters")
    return name


class PlatformProductionManager:
    """Productions are rows in the canonical platform store, scoped to a workspace."""

    def _db(self):
        # Resolved from the workspace store at call time so the membership
        # authority and the production authority can never drift onto two
        # databases.
        from solspire import organisation_workspace_manager as workspaces

        return durable.connect(
            workspaces._DB_PATH, _SCHEMA, key="platform_productions_v1"
        )

    def ensure_schema(self) -> None:
        with self._db() as conn:
            conn.execute("SELECT 1")

    @staticmethod
    def _require_project(conn: Any, workspace_id: str, project_id: str) -> str:
        """Resolve the parent project inside this workspace, or conceal it.

        The workspace predicate is the whole point: without it a production could
        name another tenant's project id and the reference itself would leak that
        the id exists.
        """
        row = conn.execute(
            "SELECT lifecycle FROM platform_projects WHERE id=? AND workspace_id=?",
            (project_id, workspace_id),
        ).fetchone()
        if not row:
            raise WorkspaceNotFound("Project not found")
        if row["lifecycle"] == "ARCHIVED":
            raise WorkspaceConflict(
                "An archived project cannot take new production"
            )
        return row["lifecycle"]

    @staticmethod
    def _require_registered_product(product_id: str) -> None:
        """Reuse the registry's catalogue as the only product identity source."""
        from solspire.platform_product_registry import get_product_registry

        registered = {
            item["product_id"].strip().casefold()
            for item in get_product_registry().catalogue()
        }
        if product_id.strip().casefold() not in registered:
            raise WorkspaceInvalid(f"Unknown product: {product_id}")

    def _require_enabled_installation(self, workspace_id: str, product_id: str,
                                      actor: str) -> None:
        """A product may only project into a workspace where it is installed.

        Registering a product is not integrating it and it is not an
        entitlement; this check is what keeps a declaration from implying that a
        product operates in a workspace it was never installed into. The read
        goes through the registry's own membership-checked accessor, so a
        suspended installation fails closed here exactly as it does for an
        adapter.
        """
        from solspire.platform_product_registry import get_product_registry

        try:
            installation = get_product_registry().get_installation(
                workspace_id, product_id, actor
            )
        except WorkspaceNotFound as exc:
            raise WorkspaceConflict(
                f"Product {product_id} is not installed in this workspace"
            ) from exc
        if installation.get("state") != "ENABLED":
            raise WorkspaceConflict(
                f"Product {product_id} is not enabled in this workspace"
            )

    def create(self, workspace_id: str, actor: str, display_name: str,
               project_id: str | None = None,
               source_product: str | None = None,
               external_ref: str | None = None,
               request_id: str | None = None) -> PlatformProduction:
        creator = canonical_subject_ref(actor)
        if not creator:
            raise WorkspaceInvalid("Authenticated subject is required")
        name = _name(display_name)
        parent = (project_id or "").strip() or None
        product = (source_product or "").strip() or None
        reference = (external_ref or "").strip() or None
        if reference is not None and product is None:
            raise WorkspaceInvalid(
                "external_ref requires source_product: the platform does not "
                "invent the owner of a product record"
            )
        now = _now()
        production_id = str(uuid.uuid4())
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, creator)
            require_workspace_admin(role)
            if parent is not None:
                self._require_project(conn, workspace_id, parent)
            if product is not None:
                self._require_registered_product(product)
                self._require_enabled_installation(workspace_id, product, creator)
                if reference is not None and self._projection_exists(
                    conn, workspace_id, product, reference
                ):
                    raise WorkspaceConflict(
                        "That product record is already projected into this workspace"
                    )
            try:
                conn.execute(
                    """INSERT INTO platform_productions
                       (id,workspace_id,project_id,display_name,lifecycle,created_by,
                        created_at,updated_at,version,source_product,external_ref)
                       VALUES (?,?,?,?,'ACTIVE',?,?,?,1,?,?)""",
                    (production_id, workspace_id, parent, name, creator, now, now,
                     product, reference),
                )
            except Exception as exc:  # noqa: BLE001 - unique projection collision
                # SQLite names the columns, PostgreSQL names the index; either way
                # a concurrent create can lose the race the pre-check won.
                if "UNIQUE" in str(exc).upper() or "duplicate key" in str(exc).lower():
                    raise WorkspaceConflict(
                        "That product record is already projected into this workspace"
                    ) from exc
                raise
            record_audit_event(
                conn, workspace_id, creator, "PRODUCTION_CREATED", production_id,
                {"display_name": name, "project_id": parent,
                 "source_product": product, "external_ref": reference},
                request_id,
            )
            row = conn.execute(
                "SELECT * FROM platform_productions WHERE id=?", (production_id,)
            ).fetchone()
        return _production(row)

    @staticmethod
    def _projection_exists(conn: Any, workspace_id: str, product: str,
                           reference: str) -> bool:
        row = conn.execute(
            """SELECT id FROM platform_productions
               WHERE workspace_id=? AND source_product=? AND external_ref=?""",
            (workspace_id, product, reference),
        ).fetchone()
        return row is not None

    def list_for_workspace(self, workspace_id: str, actor: str,
                           project_id: str | None = None) -> list[dict[str, Any]]:
        parent = (project_id or "").strip() or None
        with self._db() as conn:
            active_workspace_role(conn, workspace_id, canonical_subject_ref(actor))
            if parent is None:
                rows = conn.execute(
                    """SELECT * FROM platform_productions WHERE workspace_id=?
                       ORDER BY created_at ASC""",
                    (workspace_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """SELECT * FROM platform_productions
                       WHERE workspace_id=? AND project_id=?
                       ORDER BY created_at ASC""",
                    (workspace_id, parent),
                ).fetchall()
        return [_production(row).to_dict() for row in rows]

    def get(self, workspace_id: str, production_id: str, actor: str) -> dict[str, Any]:
        with self._db() as conn:
            active_workspace_role(conn, workspace_id, canonical_subject_ref(actor))
            row = self._row(conn, workspace_id, production_id)
        return _production(row).to_dict()

    @staticmethod
    def _row(conn: Any, workspace_id: str, production_id: str) -> Any:
        row = conn.execute(
            "SELECT * FROM platform_productions WHERE id=? AND workspace_id=?",
            (production_id, workspace_id),
        ).fetchone()
        if not row:
            # A production in another workspace is indistinguishable from an
            # absent one, which is the concealment the read paths already apply.
            raise WorkspaceNotFound("Production not found")
        return row

    def rename(self, workspace_id: str, production_id: str, actor: str,
               display_name: str, expected_version: int,
               request_id: str | None = None) -> PlatformProduction:
        name = _name(display_name)
        subject = canonical_subject_ref(actor)
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, subject)
            require_workspace_admin(role)
            row = self._row(conn, workspace_id, production_id)
            if row["lifecycle"] == "ARCHIVED":
                raise WorkspaceConflict("An archived production cannot be renamed")
            self._apply_version(conn, workspace_id, production_id, row, expected_version,
                                {"display_name": name})
            record_audit_event(
                conn, workspace_id, subject, "PRODUCTION_RENAMED", production_id,
                {"from": row["display_name"], "to": name}, request_id,
            )
            updated = self._row(conn, workspace_id, production_id)
        return _production(updated)

    def suspend(self, workspace_id: str, production_id: str, actor: str,
                request_id: str | None = None) -> PlatformProduction:
        return self._transition(workspace_id, production_id, actor, "SUSPENDED",
                                {"ACTIVE"}, "PRODUCTION_SUSPENDED", request_id)

    def resume(self, workspace_id: str, production_id: str, actor: str,
               request_id: str | None = None) -> PlatformProduction:
        return self._transition(workspace_id, production_id, actor, "ACTIVE",
                                {"SUSPENDED"}, "PRODUCTION_RESUMED", request_id)

    def complete(self, workspace_id: str, production_id: str, actor: str,
                 request_id: str | None = None) -> PlatformProduction:
        """Record the output as finished. ``ACTIVE`` only: a hold cannot be bypassed."""
        return self._transition(workspace_id, production_id, actor, "COMPLETED",
                                {"ACTIVE"}, "PRODUCTION_COMPLETED", request_id)

    def archive(self, workspace_id: str, production_id: str, actor: str,
                request_id: str | None = None) -> PlatformProduction:
        return self._transition(workspace_id, production_id, actor, "ARCHIVED",
                                {"ACTIVE", "SUSPENDED", "COMPLETED"},
                                "PRODUCTION_ARCHIVED", request_id)

    def _transition(self, workspace_id: str, production_id: str, actor: str,
                    target: str, permitted_from: set[str], event: str,
                    request_id: str | None) -> PlatformProduction:
        subject = canonical_subject_ref(actor)
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, subject)
            require_workspace_admin(role)
            row = self._row(conn, workspace_id, production_id)
            current = row["lifecycle"]
            if current not in permitted_from:
                raise WorkspaceConflict(
                    f"A {current.lower()} production cannot be moved to "
                    f"{target.lower()}"
                )
            self._apply_version(conn, workspace_id, production_id, row, row["version"],
                                {"lifecycle": target})
            record_audit_event(
                conn, workspace_id, subject, event, production_id,
                {"from": current, "to": target}, request_id,
            )
            updated = self._row(conn, workspace_id, production_id)
        return _production(updated)

    def _apply_version(self, conn: Any, workspace_id: str, production_id: str,
                       row: Any, expected_version: int,
                       changes: dict[str, Any]) -> None:
        """Optimistic concurrency: a stale ``If-Match`` is a 409, not a lost write."""
        if int(row["version"]) != int(expected_version):
            raise WorkspaceConflict(
                f"Production version conflict: expected {row['version']}, "
                f"caller supplied {expected_version}"
            )
        assignments = ", ".join(f"{column}=?" for column in changes)
        cur = conn.execute(
            f"""UPDATE platform_productions
                SET {assignments}, version=version+1, updated_at=?
                WHERE id=? AND workspace_id=? AND version=?""",
            (*changes.values(), _now(), production_id, workspace_id,
             expected_version),
        )
        if cur.rowcount != 1:
            raise WorkspaceConflict(
                "Production was modified concurrently; re-read and retry"
            )


def _now() -> float:
    return time.time()


_MANAGER = PlatformProductionManager()


def get_production_manager() -> PlatformProductionManager:
    return _MANAGER


__all__ = [
    "LIFECYCLES", "PlatformProduction", "PlatformProductionManager",
    "get_production_manager",
]
