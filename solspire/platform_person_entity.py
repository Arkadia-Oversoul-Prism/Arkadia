"""The universal Person entity for ``/api/platform/v1``.

Directive section D.1 item 8 names eleven universal entities; ``PERSON`` was the
only one of the eleven with a live surface and no binding. Every platform
operation already resolves an actor from a verified token and stores it as an
opaque ``subject_ref`` on ``workspace_memberships``, on audit events, and on the
``created_by``/``submitted_by``/``decided_by`` columns of Task, Approval and
Deliverable - and none of those subjects was nameable. Both read-only proof lists
require the missing half before an integration can be accepted: section D.2 item 3
and section D.3 item 2 read "identity mapping", i.e. a product must be able to
name the platform person its own user is, and section D.2 items 7-8 and D.3 item 8
("approval and deliverable visibility") name an actor no entity published.

The boundary is the same split Project, Production and Deliverable apply, applied
to identity:

* the platform owns **identity** - which workspace this person is in, which
  verified subject they are, what they are called, whether the record is live, and
  which product record (if any) they are the mapping target of;
* the *product* owns the profile - a job title, a photograph, a phone number, an
  equipment qualification. None of that is stored here, and ``_COLUMNS`` is
  asserted against the live table so a later change cannot quietly start storing
  it.

Four invariants are specific to identity and are the reason this is not a
rename of ``workspace_memberships``:

**A person carries no authority, and duplicating the role would create a second
source of truth.** Role and status stay on the membership and are read there on
every operation. So deactivating a person does not revoke access - revoking the
membership does - and a person row can never be used to grant anything. The guard
asserts the columns, so "person" cannot grow a ``role`` field later without
somebody noticing.

**An identity is minted from an existing membership, never invented.** A subject
with no membership row in this workspace is a stranger, and a stranger gets the
same ``404`` as an absent workspace rather than an id in somebody else's tenant.
The membership row may be in any status: a suspended member keeps their identity
and loses their access, which is exactly the distinction the two records exist to
make.

**Identity mapping is explicit and collision-free.** ``external_ref`` is the
product's own user id and requires ``source_product``, because the platform does
not invent the owner of a product record (the rule the Deliverable entity already
applies). ``(workspace, product, external_ref)`` is unique, so one product record
maps to one person and a second attempt is a conflict rather than a silent
shadowing.

**One live person per subject per workspace.** ``(workspace, subject_ref)`` is
unique. A subject who left and returned gets the same person back rather than a
second one, because tasks, approvals and deliverables already reference the
subject and two person rows would make that history ambiguous.

Nothing here grants authority. A person row is a nameable identity, not a
membership, not a role, and not an acceptance of anything.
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

#: Person lifecycle. There is no terminal state and no deletion: a subject who
#: authored an approval or a deliverable is referenced by that history, so a
#: person is deactivated rather than removed. ``INACTIVE`` withdraws the name from
#: operational use and changes no permission - access is the membership's.
LIFECYCLES = ("ACTIVE", "INACTIVE")

#: The universal columns, in one place so the guard in the test suite can assert
#: that neither product profile data nor an authority field has been added.
_COLUMNS = (
    "id", "workspace_id", "subject_ref", "display_name", "lifecycle",
    "source_product", "external_ref", "created_by", "created_at", "updated_at",
    "version",
)

_SCHEMA: tuple[str, ...] = (
    """CREATE TABLE IF NOT EXISTS platform_people (
        id TEXT PRIMARY KEY,
        workspace_id TEXT NOT NULL,
        subject_ref TEXT NOT NULL,
        display_name TEXT NOT NULL,
        lifecycle TEXT NOT NULL DEFAULT 'ACTIVE'
            CHECK(lifecycle IN ('ACTIVE','INACTIVE')),
        source_product TEXT,
        external_ref TEXT,
        created_by TEXT NOT NULL,
        created_at REAL NOT NULL,
        updated_at REAL NOT NULL,
        version INTEGER NOT NULL DEFAULT 1
    )""",
    # One person per subject per workspace. Deliberately not conditioned on the
    # lifecycle: a reactivated person is the same person, so a deactivated row
    # must still block a second one.
    """CREATE UNIQUE INDEX IF NOT EXISTS uq_platform_people_subject
        ON platform_people(workspace_id, subject_ref)""",
    """CREATE UNIQUE INDEX IF NOT EXISTS uq_platform_people_external_ref
        ON platform_people(workspace_id, source_product, external_ref)
        WHERE source_product IS NOT NULL AND external_ref IS NOT NULL""",
    """CREATE INDEX IF NOT EXISTS idx_platform_people_workspace
        ON platform_people(workspace_id, lifecycle, created_at)""",
)


@dataclass(frozen=True)
class PlatformPerson:
    id: str
    workspace_id: str
    subject_ref: str
    display_name: str
    lifecycle: str
    source_product: str | None
    external_ref: str | None
    created_by: str
    created_at: float
    updated_at: float
    version: int

    def to_dict(self) -> dict[str, Any]:
        return attach(
            {
                "id": self.id,
                "workspace_id": self.workspace_id,
                "subject_ref": self.subject_ref,
                "display_name": self.display_name,
                "lifecycle": self.lifecycle,
                "source_product": self.source_product,
                "external_ref": self.external_ref,
                "created_by": self.created_by,
                "created_at": self.created_at,
                "updated_at": self.updated_at,
                "version": self.version,
                "entity_type": "PERSON",
            },
            "PERSON",
            entity_id=self.id, workspace_id=self.workspace_id,
            lifecycle=self.lifecycle, revision=self.version,
            created_by=self.created_by,
            # A declared product reference is the only evidence the platform has
            # that a product owns this record; without one the platform does.
            source="PRODUCT" if self.source_product else "PLATFORM",
            external_ref=self.external_ref,
        )


def _person(row: Any) -> PlatformPerson:
    return PlatformPerson(
        id=row["id"], workspace_id=row["workspace_id"],
        subject_ref=row["subject_ref"], display_name=row["display_name"],
        lifecycle=row["lifecycle"], source_product=row["source_product"],
        external_ref=row["external_ref"], created_by=row["created_by"],
        created_at=row["created_at"], updated_at=row["updated_at"],
        version=row["version"],
    )


def _now() -> float:
    return time.time()


def _name(display_name: str) -> str:
    name = (display_name or "").strip()
    if not name or len(name) > 160:
        raise WorkspaceInvalid("Person name must contain 1-160 characters")
    return name


def _optional(value: str | None, *, limit: int, label: str) -> str | None:
    text = (value or "").strip() or None
    if text is not None and len(text) > limit:
        raise WorkspaceInvalid(f"{label} must contain at most {limit} characters")
    return text


class PlatformPersonManager:
    """People are rows in the canonical platform store, scoped to a workspace."""

    def _db(self):
        # Resolved from the workspace store at call time so the membership
        # authority and the identity authority can never drift onto two
        # databases.
        from solspire import organisation_workspace_manager as workspaces

        return durable.connect(
            workspaces._DB_PATH, _SCHEMA, key="platform_people_v1"
        )

    def ensure_schema(self) -> None:
        with self._db() as conn:
            conn.execute("SELECT 1")

    @staticmethod
    def _row(conn: Any, workspace_id: str, person_id: str) -> Any:
        row = conn.execute(
            "SELECT * FROM platform_people WHERE id=? AND workspace_id=?",
            (person_id, workspace_id),
        ).fetchone()
        if not row:
            raise WorkspaceNotFound("Person not found")
        return row

    @staticmethod
    def _require_membership(conn: Any, workspace_id: str, subject: str) -> None:
        """An identity is minted from a membership, in any status.

        The workspace predicate and the membership predicate together conceal a
        stranger: the caller learns "not found" and not whether the subject exists
        somewhere else. Any status is accepted on purpose - a SUSPENDED member
        keeps their identity and loses their access, and conflating the two is the
        defect this entity and the membership exist to separate.
        """
        row = conn.execute(
            """SELECT id FROM workspace_memberships
               WHERE workspace_id=? AND subject_ref=?""",
            (workspace_id, subject),
        ).fetchone()
        if not row:
            raise WorkspaceNotFound(
                "That subject holds no membership in this workspace"
            )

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

    @staticmethod
    def _mapping_taken(conn: Any, workspace_id: str, product: str | None,
                       reference: str | None, *, person_id: str | None = None) -> bool:
        if reference is None or product is None:
            return False
        row = conn.execute(
            """SELECT id FROM platform_people
               WHERE workspace_id=? AND source_product=? AND external_ref=?""",
            (workspace_id, product, reference),
        ).fetchone()
        return row is not None and row["id"] != person_id

    def create(self, workspace_id: str, actor: str, display_name: str,
               subject_ref: str | None = None,
               source_product: str | None = None,
               external_ref: str | None = None,
               request_id: str | None = None) -> PlatformPerson:
        """Mint one identity. Administrative, because it names someone else."""
        creator = canonical_subject_ref(actor)
        if not creator:
            raise WorkspaceInvalid("Authenticated subject is required")
        name = _name(display_name)
        subject = canonical_subject_ref(subject_ref) or creator
        product = _optional(source_product, limit=80, label="source_product")
        reference = _optional(external_ref, limit=200, label="external_ref")
        if reference is not None and product is None:
            raise WorkspaceInvalid(
                "external_ref requires source_product: the platform does not "
                "invent the owner of a product record"
            )
        if product is not None:
            self._require_registered_product(product)
        now = _now()
        person_id = str(uuid.uuid4())
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, creator)
            require_workspace_admin(role)
            self._require_membership(conn, workspace_id, subject)
            if self._mapping_taken(conn, workspace_id, product, reference):
                raise WorkspaceConflict(
                    "That product record is already mapped to a person in this workspace"
                )
            try:
                conn.execute(
                    """INSERT INTO platform_people
                       (id,workspace_id,subject_ref,display_name,lifecycle,
                        source_product,external_ref,created_by,created_at,updated_at,
                        version)
                       VALUES (?,?,?,?,'ACTIVE',?,?,?,?,?,1)""",
                    (person_id, workspace_id, subject, name, product, reference,
                     creator, now, now),
                )
            except Exception as exc:  # noqa: BLE001 - unique identity collision
                # SQLite names the columns, PostgreSQL names the index; either way
                # a concurrent create can lose the race the pre-check won.
                if "UNIQUE" in str(exc).upper() or "duplicate key" in str(exc).lower():
                    raise WorkspaceConflict(
                        "That subject already has a person in this workspace"
                    ) from exc
                raise
            record_audit_event(
                conn, workspace_id, creator, "PERSON_CREATED", person_id,
                {"display_name": name, "subject_ref": subject,
                 "source_product": product, "external_ref": reference},
                request_id,
            )
            row = self._row(conn, workspace_id, person_id)
        return _person(row)

    def list_for_workspace(self, workspace_id: str, actor: str,
                           lifecycle: str | None = None) -> list[dict[str, Any]]:
        """The roster is administrative, mirroring ``list_members``.

        A member reads their own person through ``get``; a directory of everybody's
        name and product mapping is a disclosure the membership surface does not
        make either.
        """
        wanted = (lifecycle or "").strip().upper() or None
        if wanted is not None and wanted not in LIFECYCLES:
            raise WorkspaceInvalid(
                "Person lifecycle filter must be one of " + ", ".join(LIFECYCLES)
            )
        clauses = ["workspace_id=?"]
        params: list[Any] = [workspace_id]
        if wanted is not None:
            clauses.append("lifecycle=?")
            params.append(wanted)
        with self._db() as conn:
            role = active_workspace_role(conn, workspace_id,
                                         canonical_subject_ref(actor))
            require_workspace_admin(role)
            rows = conn.execute(
                f"""SELECT * FROM platform_people
                    WHERE {' AND '.join(clauses)}
                    ORDER BY display_name ASC, created_at ASC""",
                tuple(params),
            ).fetchall()
        return [_person(row).to_dict() for row in rows]

    def get(self, workspace_id: str, person_id: str, actor: str) -> dict[str, Any]:
        """Read one person: an administrator, or the subject the row names.

        Self-read is the operation section D.2 item 3 needs - a product mapping its
        own signed-in user onto a platform identity cannot require that user to be
        a workspace administrator. The branch is an *addition* on a new surface, so
        it relaxes no existing route: authority everywhere else is unchanged.
        """
        subject = canonical_subject_ref(actor)
        with self._db() as conn:
            role = active_workspace_role(conn, workspace_id, subject)
            row = self._row(conn, workspace_id, person_id)
            if role not in {"OWNER", "ADMIN"} and row["subject_ref"] != subject:
                raise WorkspaceForbidden(
                    "Reading another person requires workspace administrator permission"
                )
        return _person(row).to_dict()

    def _apply_version(self, conn: Any, workspace_id: str, person_id: str,
                       row: Any, expected_version: int,
                       changes: dict[str, Any]) -> None:
        """Optimistic concurrency: a stale ``If-Match`` is a conflict, not a write."""
        if int(expected_version) != int(row["version"]):
            raise WorkspaceConflict(
                f"Expected version {expected_version} but the person is at "
                f"{row['version']}"
            )
        assignments = ", ".join(f"{column}=?" for column in changes)
        params = list(changes.values()) + [
            _now(), int(row["version"]) + 1, person_id, workspace_id,
        ]
        cursor = conn.execute(
            f"""UPDATE platform_people SET {assignments}, updated_at=?, version=?
                WHERE id=? AND workspace_id=?""",
            tuple(params),
        )
        if not getattr(cursor, "rowcount", 1):
            raise WorkspaceConflict("That person changed while it was being written")

    def update(self, workspace_id: str, person_id: str, actor: str,
               expected_version: int, display_name: str | None = None,
               source_product: str | None = None,
               external_ref: str | None = None,
               request_id: str | None = None) -> PlatformPerson:
        """Rename a person, or declare which product record they are."""
        subject = canonical_subject_ref(actor)
        changes: dict[str, Any] = {}
        if display_name is not None:
            changes["display_name"] = _name(display_name)
        if source_product is not None or external_ref is not None:
            product = _optional(source_product, limit=80, label="source_product")
            reference = _optional(external_ref, limit=200, label="external_ref")
            if product is None:
                raise WorkspaceInvalid(
                    "external_ref requires source_product: the platform does not "
                    "invent the owner of a product record"
                )
            self._require_registered_product(product)
            changes["source_product"] = product
            changes["external_ref"] = reference
        if not changes:
            raise WorkspaceInvalid("No person field was supplied")
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, subject)
            require_workspace_admin(role)
            row = self._row(conn, workspace_id, person_id)
            if self._mapping_taken(
                conn, workspace_id,
                changes.get("source_product", row["source_product"]),
                changes.get("external_ref", row["external_ref"]),
                person_id=person_id,
            ):
                raise WorkspaceConflict(
                    "That product record is already mapped to a person in this workspace"
                )
            self._apply_version(conn, workspace_id, person_id, row,
                                expected_version, changes)
            record_audit_event(
                conn, workspace_id, subject, "PERSON_UPDATED", person_id,
                {key: value for key, value in changes.items()}, request_id,
            )
            updated = self._row(conn, workspace_id, person_id)
        return _person(updated)

    def _set_lifecycle(self, workspace_id: str, person_id: str, actor: str,
                       target: str, event: str,
                       request_id: str | None) -> PlatformPerson:
        """Move between ACTIVE and INACTIVE. Authority is never touched."""
        subject = canonical_subject_ref(actor)
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, subject)
            require_workspace_admin(role)
            row = self._row(conn, workspace_id, person_id)
            current = row["lifecycle"]
            if current == target:
                raise WorkspaceConflict(
                    f"A {current.lower()} person cannot be made {target.lower()}"
                )
            self._apply_version(conn, workspace_id, person_id, row, row["version"],
                                {"lifecycle": target})
            record_audit_event(
                conn, workspace_id, subject, event, person_id,
                {"from": current, "to": target}, request_id,
            )
            updated = self._row(conn, workspace_id, person_id)
        return _person(updated)

    def deactivate(self, workspace_id: str, person_id: str, actor: str,
                   request_id: str | None = None) -> PlatformPerson:
        """Withdraw an identity from operational use, keeping its history.

        This does not revoke access: the membership does that. Stated here because
        a caller who believes otherwise would leave a departed person's token able
        to read the workspace.
        """
        return self._set_lifecycle(workspace_id, person_id, actor, "INACTIVE",
                                   "PERSON_DEACTIVATED", request_id)

    def reactivate(self, workspace_id: str, person_id: str, actor: str,
                   request_id: str | None = None) -> PlatformPerson:
        """Return a deactivated identity to use. The same row, not a new person."""
        return self._set_lifecycle(workspace_id, person_id, actor, "ACTIVE",
                                   "PERSON_REACTIVATED", request_id)


def get_person_manager() -> PlatformPersonManager:
    """The process-wide manager, so one schema key owns the person table."""
    return PlatformPersonManager()


__all__ = [
    "LIFECYCLES",
    "PlatformPerson",
    "PlatformPersonManager",
    "get_person_manager",
]
