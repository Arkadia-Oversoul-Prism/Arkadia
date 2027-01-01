"""The universal Deliverable entity for ``/api/platform/v1``.

Directive section D.1 names ``Deliverable`` among the universal entities. Both
product proof lists require it before a read-only integration can be accepted:
section D.2 item 8 reads "Approval and deliverable visibility" and section D.3
item 8 reads "Event and deliverable visibility". ``Approval`` was bound when the
Task entity landed; ``Deliverable`` had no platform identity, so an artifact a
product handed back existed only inside whichever product held it and no adapter
could reference one.

The boundary is the same split the Project and Production entities apply:

* the platform owns **identity and lifecycle** - which workspace the deliverable
  belongs to, which project and production it is output *from*, what it is
  called, where it sits between draft and acceptance, and who decided;
* the product owns **the artifact** - the file, the render, the batch record, the
  harvest lot. None of that is stored here, and ``_COLUMNS`` is asserted against
  the live table so a later change cannot quietly start storing it.

Three invariants are specific to this entity rather than inherited:

**The parent chain must live in the same workspace, and the production must sit
under the deliverable's own project.** A foreign project or production is the
same ``404`` as an absent one, which is the concealment every other platform read
path already applies. Without the second half of that check a caller could file a
deliverable against production *A* while naming project *B*, and the two
references would disagree about what the artifact belongs to.

**Acceptance is a decision by someone other than the submitter.** ``SUBMITTED``
records who submitted and when; ``ACCEPTED`` records who decided and when, and
the two subjects must differ. A platform that let a submitter accept their own
deliverable would record a decision that was never taken.

**Acceptance is not a toggle.** ``ACCEPTED`` is reachable from ``SUBMITTED``
only, and ``SUPERSEDED`` is its only exit - a newer revision replaced it, which
is history rather than a state a caller may edit away. A rejection returns the
deliverable to ``DRAFT`` and clears the submission stamp, so a later resubmission
needs a fresh decision and cannot inherit the withdrawn one.

Nothing here grants authority. A deliverable row is a unit of output offered for
acceptance, not an acceptance of the product that produced it and not an
entitlement to anything.
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass
from typing import Any

from persistence import durable
from solspire.organisation_workspace_manager import (
    WorkspaceConflict,
    WorkspaceForbidden,
    WorkspaceInvalid,
    WorkspaceNotFound,
    active_workspace_role,
    canonical_subject_ref,
    lock_workspace,
    record_audit_event,
    require_workspace_admin,
)
from solspire.platform_entity_envelope import attach

#: Deliverable lifecycle. ``ACCEPTED`` is a recorded decision; ``SUPERSEDED`` is
#: the only state an accepted deliverable may move to, because a referenced
#: artifact that disappears breaks every reference to it.
LIFECYCLES = ("DRAFT", "SUBMITTED", "ACCEPTED", "REJECTED", "SUPERSEDED")

#: The universal columns, in one place so the guard in the test suite can assert
#: that no product domain data has been added to the entity.
_COLUMNS = (
    "id", "workspace_id", "project_id", "production_id", "display_name",
    "lifecycle", "submitted_by", "submitted_at", "decided_by", "decided_at",
    "decision_note", "created_by", "created_at", "updated_at", "version",
    "source_product", "external_ref",
)

_SCHEMA: tuple[str, ...] = (
    """CREATE TABLE IF NOT EXISTS platform_deliverables (
        id TEXT PRIMARY KEY,
        workspace_id TEXT NOT NULL,
        project_id TEXT NOT NULL,
        production_id TEXT,
        display_name TEXT NOT NULL,
        lifecycle TEXT NOT NULL DEFAULT 'DRAFT'
            CHECK(lifecycle IN ('DRAFT','SUBMITTED','ACCEPTED','REJECTED','SUPERSEDED')),
        submitted_by TEXT,
        submitted_at REAL,
        decided_by TEXT,
        decided_at REAL,
        decision_note TEXT,
        created_by TEXT NOT NULL,
        created_at REAL NOT NULL,
        updated_at REAL NOT NULL,
        version INTEGER NOT NULL DEFAULT 1,
        source_product TEXT,
        external_ref TEXT
    )""",
    """CREATE INDEX IF NOT EXISTS idx_platform_deliverables_workspace
        ON platform_deliverables(workspace_id, lifecycle, created_at)""",
    """CREATE INDEX IF NOT EXISTS idx_platform_deliverables_parents
        ON platform_deliverables(workspace_id, project_id, production_id)""",
    """CREATE UNIQUE INDEX IF NOT EXISTS uq_platform_deliverables_external_ref
        ON platform_deliverables(workspace_id, source_product, external_ref)
        WHERE source_product IS NOT NULL AND external_ref IS NOT NULL""",
)


@dataclass(frozen=True)
class PlatformDeliverable:
    id: str
    workspace_id: str
    project_id: str
    production_id: str | None
    display_name: str
    lifecycle: str
    submitted_by: str | None
    submitted_at: float | None
    decided_by: str | None
    decided_at: float | None
    decision_note: str | None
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
                "production_id": self.production_id,
                "display_name": self.display_name,
                "lifecycle": self.lifecycle,
                "submitted_by": self.submitted_by,
                "submitted_at": self.submitted_at,
                "decided_by": self.decided_by,
                "decided_at": self.decided_at,
                "decision_note": self.decision_note,
                "created_by": self.created_by,
                "created_at": self.created_at,
                "updated_at": self.updated_at,
                "version": self.version,
                "source_product": self.source_product,
                "external_ref": self.external_ref,
                "entity_type": "DELIVERABLE",
            },
            "DELIVERABLE",
            entity_id=self.id, workspace_id=self.workspace_id,
            lifecycle=self.lifecycle, revision=self.version,
            created_by=self.created_by,
            # A declared product reference is the only evidence the platform has
            # that a product owns this record; without one the platform does.
            source="PRODUCT" if self.source_product else "PLATFORM",
            external_ref=self.external_ref,
        )


def _deliverable(row: Any) -> PlatformDeliverable:
    return PlatformDeliverable(
        id=row["id"], workspace_id=row["workspace_id"],
        project_id=row["project_id"], production_id=row["production_id"],
        display_name=row["display_name"], lifecycle=row["lifecycle"],
        submitted_by=row["submitted_by"], submitted_at=row["submitted_at"],
        decided_by=row["decided_by"], decided_at=row["decided_at"],
        decision_note=row["decision_note"], created_by=row["created_by"],
        created_at=row["created_at"], updated_at=row["updated_at"],
        version=row["version"], source_product=row["source_product"],
        external_ref=row["external_ref"],
    )


def _name(display_name: str) -> str:
    name = (display_name or "").strip()
    if not name or len(name) > 160:
        raise WorkspaceInvalid("Deliverable name must contain 1-160 characters")
    return name


def _note(decision_note: str | None) -> str | None:
    note = (decision_note or "").strip() or None
    if note is not None and len(note) > 1000:
        raise WorkspaceInvalid("A decision note must contain at most 1000 characters")
    return note


def _require_contributor(role: str) -> None:
    """A GUEST reads the workspace; producing an artifact is a write."""
    if role not in {"OWNER", "ADMIN", "MEMBER"}:
        raise WorkspaceForbidden("A guest cannot submit a deliverable")


class PlatformDeliverableManager:
    """Deliverables are rows in the canonical platform store, scoped to a workspace."""

    def _db(self):
        # Resolved from the workspace store at call time so the membership
        # authority and the deliverable authority can never drift onto two
        # databases.
        from solspire import organisation_workspace_manager as workspaces

        return durable.connect(
            workspaces._DB_PATH, _SCHEMA, key="platform_deliverables_v1"
        )

    def ensure_schema(self) -> None:
        with self._db() as conn:
            conn.execute("SELECT 1")

    @staticmethod
    def _require_project(conn: Any, workspace_id: str, project_id: str) -> str:
        """Resolve the parent project inside this workspace, or conceal it.

        The workspace predicate is the whole point: without it a deliverable
        could name another tenant's project id and the reference itself would
        leak that the id exists. The predicate is deliberately the same one the
        Production entity applies, and the guard holds both to the same
        behaviour rather than to the same source line.
        """
        row = conn.execute(
            "SELECT lifecycle FROM platform_projects WHERE id=? AND workspace_id=?",
            (project_id, workspace_id),
        ).fetchone()
        if not row:
            raise WorkspaceNotFound("Project not found")
        if row["lifecycle"] == "ARCHIVED":
            raise WorkspaceConflict(
                "An archived project cannot take new deliverables"
            )
        return row["lifecycle"]

    @staticmethod
    def _require_production(conn: Any, workspace_id: str, project_id: str,
                            production_id: str) -> None:
        """Resolve the parent production, inside this workspace and this project.

        Both predicates are load-bearing. Workspace scoping conceals a foreign
        production; the project predicate stops a deliverable from being filed
        against a production that belongs to a different work container than the
        project the deliverable names.
        """
        row = conn.execute(
            """SELECT project_id FROM platform_productions
               WHERE id=? AND workspace_id=?""",
            (production_id, workspace_id),
        ).fetchone()
        if not row:
            raise WorkspaceNotFound("Production not found")
        if (row["project_id"] or "") != project_id:
            raise WorkspaceConflict(
                "That production belongs to a different project"
            )

    @staticmethod
    def _row(conn: Any, workspace_id: str, deliverable_id: str) -> Any:
        row = conn.execute(
            """SELECT * FROM platform_deliverables
               WHERE id=? AND workspace_id=?""",
            (deliverable_id, workspace_id),
        ).fetchone()
        if not row:
            raise WorkspaceNotFound("Deliverable not found")
        return row

    def create(self, workspace_id: str, actor: str, display_name: str,
               project_id: str,
               production_id: str | None = None,
               source_product: str | None = None,
               external_ref: str | None = None,
               request_id: str | None = None) -> PlatformDeliverable:
        creator = canonical_subject_ref(actor)
        if not creator:
            raise WorkspaceInvalid("Authenticated subject is required")
        name = _name(display_name)
        parent = (project_id or "").strip()
        if not parent:
            raise WorkspaceInvalid(
                "A deliverable must name the project it is output for"
            )
        production = (production_id or "").strip() or None
        product = (source_product or "").strip() or None
        reference = (external_ref or "").strip() or None
        if reference is not None and product is None:
            raise WorkspaceInvalid(
                "external_ref requires source_product: the platform does not "
                "invent the owner of a product record"
            )
        now = _now()
        deliverable_id = str(uuid.uuid4())
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, creator)
            require_workspace_admin(role)
            self._require_project(conn, workspace_id, parent)
            if production is not None:
                self._require_production(conn, workspace_id, parent, production)
            if product is not None:
                self._require_registered_product(product)
                self._require_enabled_installation(workspace_id, product, creator)
                if self._projection_exists(conn, workspace_id, product, reference):
                    raise WorkspaceConflict(
                        "That product record is already projected into this workspace"
                    )
            try:
                conn.execute(
                    """INSERT INTO platform_deliverables
                       (id,workspace_id,project_id,production_id,display_name,
                        lifecycle,created_by,created_at,updated_at,version,
                        source_product,external_ref)
                       VALUES (?,?,?,?,?,'DRAFT',?,?,?,1,?,?)""",
                    (deliverable_id, workspace_id, parent, production, name,
                     creator, now, now, product, reference),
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
                conn, workspace_id, creator, "DELIVERABLE_CREATED", deliverable_id,
                {"display_name": name, "project_id": parent,
                 "production_id": production,
                 "source_product": product, "external_ref": reference},
                request_id,
            )
            row = self._row(conn, workspace_id, deliverable_id)
        return _deliverable(row)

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
        """A product may only project into a workspace where it is installed."""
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
                           reference: str | None) -> bool:
        if reference is None:
            return False
        row = conn.execute(
            """SELECT id FROM platform_deliverables
               WHERE workspace_id=? AND source_product=? AND external_ref=?""",
            (workspace_id, product, reference),
        ).fetchone()
        return row is not None

    def list_for_workspace(self, workspace_id: str, actor: str,
                           project_id: str | None = None,
                           production_id: str | None = None) -> list[dict[str, Any]]:
        parent = (project_id or "").strip() or None
        production = (production_id or "").strip() or None
        clauses = ["workspace_id=?"]
        params: list[Any] = [workspace_id]
        if parent is not None:
            clauses.append("project_id=?")
            params.append(parent)
        if production is not None:
            clauses.append("production_id=?")
            params.append(production)
        with self._db() as conn:
            active_workspace_role(conn, workspace_id, canonical_subject_ref(actor))
            rows = conn.execute(
                f"""SELECT * FROM platform_deliverables
                    WHERE {' AND '.join(clauses)}
                    ORDER BY created_at ASC""",
                tuple(params),
            ).fetchall()
        return [_deliverable(row).to_dict() for row in rows]

    def get(self, workspace_id: str, deliverable_id: str,
            actor: str) -> dict[str, Any]:
        with self._db() as conn:
            active_workspace_role(conn, workspace_id, canonical_subject_ref(actor))
            row = self._row(conn, workspace_id, deliverable_id)
        return _deliverable(row).to_dict()

    def rename(self, workspace_id: str, deliverable_id: str, actor: str,
               display_name: str, expected_version: int,
               request_id: str | None = None) -> PlatformDeliverable:
        """Rename before a decision fixes it.

        An accepted deliverable's name is history: the decision was recorded
        against this text, so renaming afterwards would rewrite what was decided.
        """
        subject = canonical_subject_ref(actor)
        name = _name(display_name)
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, subject)
            require_workspace_admin(role)
            row = self._row(conn, workspace_id, deliverable_id)
            if row["lifecycle"] not in {"DRAFT", "SUBMITTED"}:
                raise WorkspaceConflict(
                    f"A {row['lifecycle'].lower()} deliverable cannot be renamed"
                )
            self._apply_version(conn, workspace_id, deliverable_id, row,
                                expected_version, {"display_name": name})
            record_audit_event(
                conn, workspace_id, subject, "DELIVERABLE_RENAMED", deliverable_id,
                {"display_name": name}, request_id,
            )
            updated = self._row(conn, workspace_id, deliverable_id)
        return _deliverable(updated)

    def submit(self, workspace_id: str, deliverable_id: str, actor: str,
               request_id: str | None = None) -> PlatformDeliverable:
        """Enter review, as any active member who may contribute.

        Production work is done by MEMBERs, so the subject who hands an artifact
        over is not required to be an administrator. The decision that follows is
        administrative, and it is the separation recorded on ``accept``. A GUEST
        is refused: a guest reads the workspace, and handing over an artifact is a
        write.
        """
        subject = canonical_subject_ref(actor)
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, subject)
            _require_contributor(role)
            row = self._row(conn, workspace_id, deliverable_id)
            current = row["lifecycle"]
            if current != "DRAFT":
                raise WorkspaceConflict(
                    f"A {current.lower()} deliverable cannot be submitted"
                )
            now = _now()
            self._apply_version(
                conn, workspace_id, deliverable_id, row, row["version"],
                {"lifecycle": "SUBMITTED", "submitted_by": subject,
                 "submitted_at": now,
                 # A resubmission starts from a clean decision slate: a rejection
                 # cannot be inherited by the next submission.
                 "decided_by": None, "decided_at": None, "decision_note": None},
            )
            record_audit_event(
                conn, workspace_id, subject, "DELIVERABLE_SUBMITTED", deliverable_id,
                {"from": current, "to": "SUBMITTED"}, request_id,
            )
            updated = self._row(conn, workspace_id, deliverable_id)
        return _deliverable(updated)

    def accept(self, workspace_id: str, deliverable_id: str, actor: str,
               decision_note: str | None = None,
               request_id: str | None = None) -> PlatformDeliverable:
        """Accept a submitted deliverable. Refused for the submitting subject."""
        return self._decide(workspace_id, deliverable_id, actor, "ACCEPTED",
                            decision_note, request_id,
                            event="DELIVERABLE_ACCEPTED")

    def reject(self, workspace_id: str, deliverable_id: str, actor: str,
               decision_note: str | None = None,
               request_id: str | None = None) -> PlatformDeliverable:
        """Reject a submitted deliverable and return it for rework."""
        return self._decide(workspace_id, deliverable_id, actor, "DRAFT",
                            decision_note, request_id,
                            event="DELIVERABLE_REJECTED")

    def _decide(self, workspace_id: str, deliverable_id: str, actor: str,
                target: str, decision_note: str | None,
                request_id: str | None, *, event: str) -> PlatformDeliverable:
        subject = canonical_subject_ref(actor)
        note = _note(decision_note)
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, subject)
            require_workspace_admin(role)
            row = self._row(conn, workspace_id, deliverable_id)
            if row["lifecycle"] != "SUBMITTED":
                raise WorkspaceConflict(
                    f"A {row['lifecycle'].lower()} deliverable cannot be decided"
                )
            if row["submitted_by"] == subject:
                raise WorkspaceConflict(
                    "A deliverable must be decided by a subject other than the "
                    "one that submitted it"
                )
            now = _now()
            changes: dict[str, Any] = {
                "lifecycle": target, "decided_by": subject,
                "decided_at": now, "decision_note": note,
            }
            if target == "DRAFT":
                # Rework: the withdrawn submission is history, not a stamp the
                # next submission may present as its own.
                changes["submitted_by"] = None
                changes["submitted_at"] = None
            self._apply_version(conn, workspace_id, deliverable_id, row,
                                row["version"], changes)
            record_audit_event(
                conn, workspace_id, subject, event, deliverable_id,
                {"from": "SUBMITTED", "to": target, "note": note}, request_id,
            )
            updated = self._row(conn, workspace_id, deliverable_id)
        return _deliverable(updated)

    def supersede(self, workspace_id: str, deliverable_id: str, actor: str,
                  decision_note: str | None = None,
                  request_id: str | None = None) -> PlatformDeliverable:
        """Retire an accepted deliverable that a newer revision replaced."""
        subject = canonical_subject_ref(actor)
        note = _note(decision_note)
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, subject)
            require_workspace_admin(role)
            row = self._row(conn, workspace_id, deliverable_id)
            if row["lifecycle"] != "ACCEPTED":
                raise WorkspaceConflict(
                    f"A {row['lifecycle'].lower()} deliverable cannot be superseded"
                )
            self._apply_version(conn, workspace_id, deliverable_id, row,
                                row["version"],
                                {"lifecycle": "SUPERSEDED", "decision_note": note})
            record_audit_event(
                conn, workspace_id, subject, "DELIVERABLE_SUPERSEDED",
                deliverable_id,
                {"from": "ACCEPTED", "to": "SUPERSEDED", "note": note},
                request_id,
            )
            updated = self._row(conn, workspace_id, deliverable_id)
        return _deliverable(updated)

    def _apply_version(self, conn: Any, workspace_id: str, deliverable_id: str,
                       row: Any, expected_version: int,
                       changes: dict[str, Any]) -> None:
        """Optimistic concurrency: a stale ``If-Match`` is a 409, not a lost write."""
        if int(row["version"]) != int(expected_version):
            raise WorkspaceConflict(
                f"Deliverable version conflict: expected {row['version']}, "
                f"caller supplied {expected_version}"
            )
        assignments = ", ".join(f"{column}=?" for column in changes)
        cur = conn.execute(
            f"""UPDATE platform_deliverables
                SET {assignments}, version=version+1, updated_at=?
                WHERE id=? AND workspace_id=? AND version=?""",
            (*changes.values(), _now(), deliverable_id, workspace_id,
             expected_version),
        )
        if cur.rowcount != 1:
            raise WorkspaceConflict(
                "Deliverable was modified concurrently; re-read and retry"
            )


def _now() -> float:
    return time.time()


_MANAGER = PlatformDeliverableManager()


def get_deliverable_manager() -> PlatformDeliverableManager:
    return _MANAGER
