"""The universal Event entity for ``/api/platform/v1``.

Directive section D.1 names ``Event`` among the eleven universal entities. It was
the last one with no binding: ``ASSET``, ``RESOURCE`` and ``PRODUCTION`` are carried
by the entity-integration slice and ``PERSON`` by its own, but nothing published an
``EVENT`` envelope, so section D.1 item 8 ("universal entity contracts") could not
be satisfied and section E item 9 ("governed cross-product visibility") had no
record to make visible.

The boundary mirrors the Project and Production entities and is the reason this is
one table:

* the platform owns **identity, sequence and provenance** - which workspace an
  event belongs to, what kind of thing happened, when it happened, when it was
  recorded, who recorded it, and which product declared it;
* the product owns **the detail** - the weights, the counts, the footage, the
  payload. None of that is stored here, and ``_COLUMNS`` is asserted against the
  live table so a later change cannot quietly start storing it.

An event is a *reference to something that happened*, not a copy of it. That is
what makes it useful across products: a reader learns that a harvest was recorded
and can follow the reference, without the platform becoming a second copy of every
product's operational data.

Three invariants are specific to this entity:

**An event is append-only.** There is no rename, no edit and no delete. A record of
what happened that can be rewritten is not provenance, so a correction is a *new*
event and the original stays readable. ``supersede`` therefore records a
relationship; it never rewrites the superseded row's content.

**A superseding event must be recorded after the event it supersedes.** Otherwise a
caller could file a "correction" that predates the thing it corrects, which would
make the ordering of the record meaningless.

**An event cannot have happened in the future.** ``occurred_at`` is rejected beyond
a small clock-skew tolerance. A future occurrence is not an observation.

Every reference (project, production, deliverable) is resolved through a
workspace-scoped read, so a caller cannot name another tenant's row: a foreign id
is the same ``404`` as an absent one, which is the concealment every other platform
read path already applies.

Nothing here grants authority. An event row is a recorded occurrence, not a
deliverable, not an approval, not an acceptance and not an entitlement.
"""
from __future__ import annotations

import re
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

#: ``RECORDED`` is the only state a fresh event enters. ``SUPERSEDED`` is reached
#: when a later event corrects it; the superseded row keeps its content, because a
#: correction is a new fact rather than an edit of an old one.
LIFECYCLES = ("RECORDED", "SUPERSEDED")

#: An event type is a namespaced token such as ``farm.harvest.recorded``. A bare
#: word would let two products collide on the same name while meaning different
#: things, so at least one dot is required.
_EVENT_TYPE = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z0-9_]+)+$")

#: Occurrences are stamped by the caller's clock, so a small forward tolerance is
#: permitted. Anything beyond it is a claim about the future, not a record.
FUTURE_TOLERANCE_SECONDS = 300

#: The universal columns, in one place so the guard in the test suite can assert
#: that no product domain data has been added to the entity.
_COLUMNS = (
    "id", "workspace_id", "project_id", "production_id", "deliverable_id",
    "event_type", "subject_ref", "occurred_at", "recorded_at", "created_by",
    "lifecycle", "superseded_by", "version", "source_product", "external_ref",
)

_SCHEMA: tuple[str, ...] = (
    """CREATE TABLE IF NOT EXISTS platform_events (
        id TEXT PRIMARY KEY,
        workspace_id TEXT NOT NULL,
        project_id TEXT,
        production_id TEXT,
        deliverable_id TEXT,
        event_type TEXT NOT NULL,
        subject_ref TEXT,
        occurred_at REAL NOT NULL,
        recorded_at REAL NOT NULL,
        created_by TEXT NOT NULL,
        lifecycle TEXT NOT NULL DEFAULT 'RECORDED'
            CHECK(lifecycle IN ('RECORDED','SUPERSEDED')),
        superseded_by TEXT,
        version INTEGER NOT NULL DEFAULT 1,
        source_product TEXT,
        external_ref TEXT
    )""",
    """CREATE INDEX IF NOT EXISTS idx_platform_events_workspace
        ON platform_events(workspace_id, occurred_at, recorded_at)""",
    """CREATE INDEX IF NOT EXISTS idx_platform_events_project
        ON platform_events(workspace_id, project_id)""",
    """CREATE UNIQUE INDEX IF NOT EXISTS uq_platform_events_external_ref
        ON platform_events(workspace_id, source_product, external_ref)
        WHERE source_product IS NOT NULL AND external_ref IS NOT NULL""",
)


@dataclass(frozen=True)
class PlatformEvent:
    id: str
    workspace_id: str
    project_id: str | None
    production_id: str | None
    deliverable_id: str | None
    event_type: str
    subject_ref: str | None
    occurred_at: float
    recorded_at: float
    created_by: str
    lifecycle: str
    superseded_by: str | None
    version: int
    source_product: str | None
    external_ref: str | None

    def to_dict(self) -> dict[str, Any]:
        return attach(
            {
                "id": self.id,
                "workspace_id": self.workspace_id,
                "project_id": self.project_id,
                "production_id": self.production_id,
                "deliverable_id": self.deliverable_id,
                "event_type": self.event_type,
                "subject_ref": self.subject_ref,
                "occurred_at": self.occurred_at,
                "recorded_at": self.recorded_at,
                "created_by": self.created_by,
                "lifecycle": self.lifecycle,
                "superseded_by": self.superseded_by,
                "version": self.version,
                "source_product": self.source_product,
                "external_ref": self.external_ref,
                "entity_type": "EVENT",
            },
            "EVENT",
            entity_id=self.id, workspace_id=self.workspace_id,
            lifecycle=self.lifecycle, revision=self.version,
            created_by=self.created_by,
            # A declared product reference is the only evidence the platform has
            # that a product owns this record; without one the platform does.
            source="PRODUCT" if self.source_product else "PLATFORM",
            external_ref=self.external_ref,
        )


def _event(row: Any) -> PlatformEvent:
    return PlatformEvent(
        id=row["id"], workspace_id=row["workspace_id"],
        project_id=row["project_id"], production_id=row["production_id"],
        deliverable_id=row["deliverable_id"], event_type=row["event_type"],
        subject_ref=row["subject_ref"], occurred_at=row["occurred_at"],
        recorded_at=row["recorded_at"], created_by=row["created_by"],
        lifecycle=row["lifecycle"], superseded_by=row["superseded_by"],
        version=row["version"], source_product=row["source_product"],
        external_ref=row["external_ref"],
    )


def _event_type(value: str) -> str:
    token = (value or "").strip().lower()
    if not _EVENT_TYPE.match(token):
        raise WorkspaceInvalid(
            "event_type must be a namespaced token such as 'farm.harvest.recorded'"
        )
    return token


class PlatformEventManager:
    """Events are append-only rows in the canonical platform store."""

    def _db(self):
        # Resolved from the workspace store at call time so the membership
        # authority and the event authority can never drift onto two databases.
        from solspire import organisation_workspace_manager as workspaces

        return durable.connect(
            workspaces._DB_PATH, _SCHEMA, key="platform_events_v1"
        )

    def ensure_schema(self) -> None:
        with self._db() as conn:
            conn.execute("SELECT 1")

    @staticmethod
    def _require_reference(conn: Any, table: str, workspace_id: str,
                           entity_id: str, label: str) -> None:
        """Resolve a referenced row inside this workspace, or conceal it.

        The workspace predicate is the whole point: without it an event could
        name another tenant's project, production or deliverable id and the
        reference itself would leak that the id exists.
        """
        row = conn.execute(
            f"SELECT id FROM {table} WHERE id=? AND workspace_id=?",
            (entity_id, workspace_id),
        ).fetchone()
        if not row:
            raise WorkspaceNotFound(f"{label} not found")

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
        """A product may only declare events where it is installed and enabled.

        Registering a product is not integrating it and it is not an
        entitlement; this check is what keeps a declaration from implying that a
        product operates in a workspace it was never installed into.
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

    @staticmethod
    def _projection_exists(conn: Any, workspace_id: str, product: str,
                           reference: str) -> bool:
        row = conn.execute(
            """SELECT id FROM platform_events
               WHERE workspace_id=? AND source_product=? AND external_ref=?""",
            (workspace_id, product, reference),
        ).fetchone()
        return row is not None

    def create(self, workspace_id: str, actor: str, event_type: str, *,
               project_id: str | None = None,
               production_id: str | None = None,
               deliverable_id: str | None = None,
               subject_ref: str | None = None,
               occurred_at: float | None = None,
               source_product: str | None = None,
               external_ref: str | None = None,
               request_id: str | None = None) -> PlatformEvent:
        """Record one occurrence.

        Recording is open to any active member rather than administrators only.
        An event asserts nothing about entitlement - it reports that something
        happened - whereas creating a production or accepting a deliverable
        declares output and is administrative for that reason.
        """
        creator = canonical_subject_ref(actor)
        if not creator:
            raise WorkspaceInvalid("Authenticated subject is required")
        token = _event_type(event_type)
        parent = (project_id or "").strip() or None
        production = (production_id or "").strip() or None
        deliverable = (deliverable_id or "").strip() or None
        subject = (subject_ref or "").strip() or None
        product = (source_product or "").strip() or None
        reference = (external_ref or "").strip() or None
        if reference is not None and product is None:
            raise WorkspaceInvalid(
                "external_ref requires source_product: the platform does not "
                "invent the owner of a product record"
            )
        now = time.time()
        happened = float(occurred_at) if occurred_at is not None else now
        if happened > now + FUTURE_TOLERANCE_SECONDS:
            raise WorkspaceInvalid(
                "occurred_at is in the future: an occurrence that has not "
                "happened is not an observation"
            )
        event_id = str(uuid.uuid4())
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            active_workspace_role(conn, workspace_id, creator)
            if parent is not None:
                self._require_reference(conn, "platform_projects", workspace_id,
                                        parent, "Project")
            if production is not None:
                self._require_reference(conn, "platform_productions", workspace_id,
                                        production, "Production")
            if deliverable is not None:
                self._require_reference(conn, "platform_deliverables", workspace_id,
                                        deliverable, "Deliverable")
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
                    """INSERT INTO platform_events
                       (id,workspace_id,project_id,production_id,deliverable_id,
                        event_type,subject_ref,occurred_at,recorded_at,created_by,
                        lifecycle,superseded_by,version,source_product,external_ref)
                       VALUES (?,?,?,?,?,?,?,?,?,?,'RECORDED',NULL,1,?,?)""",
                    (event_id, workspace_id, parent, production, deliverable,
                     token, subject, happened, now, creator, product, reference),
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
                conn, workspace_id, creator, "EVENT_RECORDED", event_id,
                {"event_type": token, "project_id": parent,
                 "production_id": production, "deliverable_id": deliverable,
                 "source_product": product, "external_ref": reference},
                request_id,
            )
            row = conn.execute(
                "SELECT * FROM platform_events WHERE id=?", (event_id,)
            ).fetchone()
        return _event(row)

    def list_for_workspace(self, workspace_id: str, actor: str, *,
                           project_id: str | None = None,
                           production_id: str | None = None,
                           deliverable_id: str | None = None
                           ) -> list[dict[str, Any]]:
        parent = (project_id or "").strip() or None
        production = (production_id or "").strip() or None
        deliverable = (deliverable_id or "").strip() or None
        clauses = ["workspace_id=?"]
        params: list[Any] = [workspace_id]
        if parent is not None:
            clauses.append("project_id=?")
            params.append(parent)
        if production is not None:
            clauses.append("production_id=?")
            params.append(production)
        if deliverable is not None:
            clauses.append("deliverable_id=?")
            params.append(deliverable)
        where = " AND ".join(clauses)
        with self._db() as conn:
            active_workspace_role(conn, workspace_id, canonical_subject_ref(actor))
            rows = conn.execute(
                f"""SELECT * FROM platform_events WHERE {where}
                    ORDER BY occurred_at ASC, recorded_at ASC""",
                tuple(params),
            ).fetchall()
        return [_event(row).to_dict() for row in rows]

    def get(self, workspace_id: str, event_id: str, actor: str) -> dict[str, Any]:
        with self._db() as conn:
            active_workspace_role(conn, workspace_id, canonical_subject_ref(actor))
            row = self._row(conn, workspace_id, event_id)
        return _event(row).to_dict()

    @staticmethod
    def _row(conn: Any, workspace_id: str, event_id: str) -> Any:
        row = conn.execute(
            "SELECT * FROM platform_events WHERE id=? AND workspace_id=?",
            (event_id, workspace_id),
        ).fetchone()
        if not row:
            # An event in another workspace is indistinguishable from an absent
            # one, which is the concealment the read paths already apply.
            raise WorkspaceNotFound("Event not found")
        return row

    def supersede(self, workspace_id: str, event_id: str, superseded_by: str,
                  actor: str, request_id: str | None = None) -> dict[str, Any]:
        """Mark ``event_id`` as corrected by ``superseded_by``.

        Only the link and the lifecycle change. The superseded row keeps every
        field it was recorded with, because a correction is a new fact rather
        than an edit of an old one.
        """
        editor = canonical_subject_ref(actor)
        if not editor:
            raise WorkspaceInvalid("Authenticated subject is required")
        replacement = (superseded_by or "").strip()
        if not replacement:
            raise WorkspaceInvalid("superseded_by is required")
        if replacement == event_id:
            raise WorkspaceInvalid("An event cannot supersede itself")
        now = time.time()
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, editor)
            require_workspace_admin(role)
            row = self._row(conn, workspace_id, event_id)
            if row["lifecycle"] != "RECORDED":
                raise WorkspaceConflict(
                    f"Event is already {row['lifecycle']} and cannot be superseded again"
                )
            successor = self._row(conn, workspace_id, replacement)
            if successor["recorded_at"] < row["recorded_at"]:
                raise WorkspaceConflict(
                    "A superseding event must be recorded after the event it "
                    "supersedes: a correction cannot predate what it corrects"
                )
            conn.execute(
                """UPDATE platform_events
                   SET lifecycle='SUPERSEDED', superseded_by=?, version=version+1,
                       recorded_at=recorded_at
                   WHERE id=? AND workspace_id=?""",
                (replacement, event_id, workspace_id),
            )
            record_audit_event(
                conn, workspace_id, editor, "EVENT_SUPERSEDED", event_id,
                {"superseded_by": replacement}, request_id,
            )
            updated = self._row(conn, workspace_id, event_id)
        return _event(updated).to_dict()


_MANAGER: PlatformEventManager | None = None


def get_event_manager() -> PlatformEventManager:
    global _MANAGER
    if _MANAGER is None:
        _MANAGER = PlatformEventManager()
    return _MANAGER
