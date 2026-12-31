"""The universal Project entity for ``/api/platform/v1``.

Directive section D names ten universal entities. Nine of them had no platform
identity at all: ``Project`` was owned entirely by whichever product happened to
hold the work, so no workspace could enumerate its own projects and no adapter
could reference one. This module adds the smallest entity that fixes that
without moving product data.

The boundary is deliberate and is the reason this is one table:

* the platform owns **identity and lifecycle** - which workspace a project
  belongs to, what it is called, whether it is active or suspended, and who
  changed it;
* the product owns **the work** - briefs, media, animals, harvests, costs. None
  of that is stored here, and ``_COLUMNS`` is asserted against the live table so
  a later change cannot quietly start storing it;
* a product that already owns a project may *declare* the reference
  (``source_product`` + ``external_ref``). The platform never dereferences it and
  never reads the product's records, so a declaration is not a data dependency.

Project suspension is an operational state, not a concealment boundary. The
security boundary is workspace membership: a non-member gets the same 404 as a
workspace that does not exist, and a suspended *workspace* fails closed for every
project path. A suspended *project* stays readable to its members because they
are the people who have to restore it.

Nothing here grants authority. Creating a project is not an approval, and a
project row is a reference, not an entitlement.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

from persistence import durable
from solspire.platform_entity_envelope import attach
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

#: Project lifecycle. ``ARCHIVED`` is terminal for normal use and is the state a
#: project reaches when its work is finished; it is not a deletion, because a
#: referenced entity that disappears breaks every reference to it.
LIFECYCLES = ("ACTIVE", "SUSPENDED", "ARCHIVED")

#: The universal columns, in one place so the guard in the test suite can assert
#: that no product domain data has been added to the entity.
_COLUMNS = (
    "id", "workspace_id", "display_name", "lifecycle", "created_by",
    "created_at", "updated_at", "version", "source_product", "external_ref",
)

_SCHEMA: tuple[str, ...] = (
    """CREATE TABLE IF NOT EXISTS platform_projects (
        id TEXT PRIMARY KEY,
        workspace_id TEXT NOT NULL,
        display_name TEXT NOT NULL,
        lifecycle TEXT NOT NULL DEFAULT 'ACTIVE'
            CHECK(lifecycle IN ('ACTIVE','SUSPENDED','ARCHIVED')),
        created_by TEXT NOT NULL,
        created_at REAL NOT NULL,
        updated_at REAL NOT NULL,
        version INTEGER NOT NULL DEFAULT 1,
        source_product TEXT,
        external_ref TEXT
    )""",
    """CREATE INDEX IF NOT EXISTS idx_platform_projects_workspace
        ON platform_projects(workspace_id, lifecycle, created_at)""",
    """CREATE UNIQUE INDEX IF NOT EXISTS uq_platform_projects_external_ref
        ON platform_projects(workspace_id, source_product, external_ref)
        WHERE source_product IS NOT NULL AND external_ref IS NOT NULL""",
)


@dataclass(frozen=True)
class PlatformProject:
    id: str
    workspace_id: str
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
                "display_name": self.display_name,
                "lifecycle": self.lifecycle,
                "created_by": self.created_by,
                "created_at": self.created_at,
                "updated_at": self.updated_at,
                "version": self.version,
                "source_product": self.source_product,
                "external_ref": self.external_ref,
                "entity_type": "PROJECT",
            },
            "PROJECT",
            entity_id=self.id, workspace_id=self.workspace_id,
            lifecycle=self.lifecycle, revision=self.version,
            created_by=self.created_by,
            # A declared product reference is the only evidence the platform has
            # that a product owns this record; without one the platform does.
            source="PRODUCT" if self.source_product else "PLATFORM",
            external_ref=self.external_ref,
        )


def _project(row: Any) -> PlatformProject:
    return PlatformProject(
        id=row["id"], workspace_id=row["workspace_id"],
        display_name=row["display_name"], lifecycle=row["lifecycle"],
        created_by=row["created_by"], created_at=row["created_at"],
        updated_at=row["updated_at"], version=row["version"],
        source_product=row["source_product"], external_ref=row["external_ref"],
    )


def _name(display_name: str) -> str:
    name = (display_name or "").strip()
    if not name or len(name) > 160:
        raise WorkspaceInvalid("Project name must contain 1-160 characters")
    return name


class PlatformProjectManager:
    """Projects are rows in the canonical platform store, scoped to a workspace."""

    def _db(self):
        # Resolved from the workspace store at call time so the membership
        # authority and the project authority can never drift onto two databases.
        from solspire import organisation_workspace_manager as workspaces

        return durable.connect(
            workspaces._DB_PATH, _SCHEMA, key="platform_projects_v1"
        )

    def ensure_schema(self) -> None:
        with self._db() as conn:
            conn.execute("SELECT 1")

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
               source_product: str | None = None, external_ref: str | None = None,
               request_id: str | None = None) -> PlatformProject:
        creator = canonical_subject_ref(actor)
        if not creator:
            raise WorkspaceInvalid("Authenticated subject is required")
        name = _name(display_name)
        product = (source_product or "").strip() or None
        reference = (external_ref or "").strip() or None
        if reference is not None and product is None:
            raise WorkspaceInvalid(
                "external_ref requires source_product: the platform does not "
                "invent the owner of a product record"
            )
        now = _now()
        project_id = str(uuid.uuid4())
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, creator)
            require_workspace_admin(role)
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
                    """INSERT INTO platform_projects
                       (id,workspace_id,display_name,lifecycle,created_by,
                        created_at,updated_at,version,source_product,external_ref)
                       VALUES (?,?,?,'ACTIVE',?,?,?,1,?,?)""",
                    (project_id, workspace_id, name, creator, now, now,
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
                conn, workspace_id, creator, "PROJECT_CREATED", project_id,
                {"display_name": name, "source_product": product,
                 "external_ref": reference},
                request_id,
            )
            row = conn.execute(
                "SELECT * FROM platform_projects WHERE id=?", (project_id,)
            ).fetchone()
        return _project(row)

    @staticmethod
    def _projection_exists(conn: Any, workspace_id: str, product: str,
                           reference: str) -> bool:
        row = conn.execute(
            """SELECT id FROM platform_projects
               WHERE workspace_id=? AND source_product=? AND external_ref=?""",
            (workspace_id, product, reference),
        ).fetchone()
        return row is not None

    def list_for_workspace(self, workspace_id: str, actor: str) -> list[dict[str, Any]]:
        with self._db() as conn:
            active_workspace_role(conn, workspace_id, canonical_subject_ref(actor))
            rows = conn.execute(
                """SELECT * FROM platform_projects WHERE workspace_id=?
                   ORDER BY created_at ASC""",
                (workspace_id,),
            ).fetchall()
        return [_project(row).to_dict() for row in rows]

    def get(self, workspace_id: str, project_id: str, actor: str) -> dict[str, Any]:
        with self._db() as conn:
            active_workspace_role(conn, workspace_id, canonical_subject_ref(actor))
            row = self._row(conn, workspace_id, project_id)
        return _project(row).to_dict()

    @staticmethod
    def _row(conn: Any, workspace_id: str, project_id: str) -> Any:
        row = conn.execute(
            "SELECT * FROM platform_projects WHERE id=? AND workspace_id=?",
            (project_id, workspace_id),
        ).fetchone()
        if not row:
            # A project in another workspace is indistinguishable from an absent
            # one, which is the same concealment the workspace read path applies.
            raise WorkspaceNotFound("Project not found")
        return row

    def rename(self, workspace_id: str, project_id: str, actor: str,
               display_name: str, expected_version: int,
               request_id: str | None = None) -> PlatformProject:
        name = _name(display_name)
        subject = canonical_subject_ref(actor)
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, subject)
            require_workspace_admin(role)
            row = self._row(conn, workspace_id, project_id)
            if row["lifecycle"] == "ARCHIVED":
                raise WorkspaceConflict("An archived project cannot be renamed")
            self._apply_version(conn, workspace_id, project_id, row, expected_version,
                                {"display_name": name})
            record_audit_event(
                conn, workspace_id, subject, "PROJECT_RENAMED", project_id,
                {"from": row["display_name"], "to": name}, request_id,
            )
            updated = self._row(conn, workspace_id, project_id)
        return _project(updated)

    def suspend(self, workspace_id: str, project_id: str, actor: str,
                request_id: str | None = None) -> PlatformProject:
        return self._transition(workspace_id, project_id, actor, "SUSPENDED",
                                {"ACTIVE"}, "PROJECT_SUSPENDED", request_id)

    def restore(self, workspace_id: str, project_id: str, actor: str,
                request_id: str | None = None) -> PlatformProject:
        return self._transition(workspace_id, project_id, actor, "ACTIVE",
                                {"SUSPENDED"}, "PROJECT_RESTORED", request_id)

    def archive(self, workspace_id: str, project_id: str, actor: str,
                request_id: str | None = None) -> PlatformProject:
        return self._transition(workspace_id, project_id, actor, "ARCHIVED",
                                {"ACTIVE", "SUSPENDED"}, "PROJECT_ARCHIVED",
                                request_id)

    def _transition(self, workspace_id: str, project_id: str, actor: str,
                    target: str, permitted_from: set[str], event: str,
                    request_id: str | None) -> PlatformProject:
        subject = canonical_subject_ref(actor)
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, subject)
            require_workspace_admin(role)
            row = self._row(conn, workspace_id, project_id)
            current = row["lifecycle"]
            if current not in permitted_from:
                raise WorkspaceConflict(
                    f"A {current.lower()} project cannot be moved to {target.lower()}"
                )
            self._apply_version(conn, workspace_id, project_id, row, row["version"],
                                {"lifecycle": target})
            record_audit_event(
                conn, workspace_id, subject, event, project_id,
                {"from": current, "to": target}, request_id,
            )
            updated = self._row(conn, workspace_id, project_id)
        return _project(updated)

    def _apply_version(self, conn: Any, workspace_id: str, project_id: str,
                       row: Any, expected_version: int, changes: dict[str, Any]) -> None:
        """Optimistic concurrency: a stale ``If-Match`` is a 409, not a lost write."""
        if int(row["version"]) != int(expected_version):
            raise WorkspaceConflict(
                f"Project version conflict: expected {row['version']}, "
                f"caller supplied {expected_version}"
            )
        assignments = ", ".join(f"{column}=?" for column in changes)
        cur = conn.execute(
            f"""UPDATE platform_projects
                SET {assignments}, version=version+1, updated_at=?
                WHERE id=? AND workspace_id=? AND version=?""",
            (*changes.values(), _now(), project_id, workspace_id, expected_version),
        )
        if cur.rowcount != 1:
            raise WorkspaceConflict("Project was modified concurrently; re-read and retry")


def _now() -> float:
    import time

    return time.time()


_MANAGER = PlatformProjectManager()


def get_project_manager() -> PlatformProjectManager:
    return _MANAGER


__all__ = [
    "LIFECYCLES", "PlatformProject", "PlatformProjectManager", "get_project_manager",
]
