"""The universal Resource entity for ``/api/platform/v1``.

Directive section D.1 names ``Resource`` among the universal entities, and section
D.3 proof item 6 requires "asset and resource discovery" before the Farm OS
read-only integration can be accepted. ``rhema-farm-os``'s merged adapter already
consumes this type: ``src/lib/integration/arkadia/discovery.ts`` declares
``divisions: { universal_entity: "Resource"; farm_record: FarmDivision }[]``, and
``mapping.ts::projectDivision`` states the reason in its own words - a division
"is an operating scope inside the workspace, not a workspace of its own: it is
reported as a Resource so the platform can see the shape". Nothing served that
type, so the proof item had an entity to discover only on the product side.

**A Resource is a scope, not a thing.** The Asset entity already covers a thing
the organisation owns: custody, maintenance, retirement. This entity covers the
containers that things and work are allocated *into* - a division, a site, a
department, a pool, a production line - which is why it carries a parent and why
its lifecycle is about whether the scope may still receive allocations. That is
the whole difference between the two entities, and it is why neither is a copy of
the other.

The boundary is the split every platform entity applies:

* the platform owns **identity, hierarchy and scope state** - which workspace the
  scope belongs to, what it is called, what category it is, which scope contains
  it, and whether it is open, suspended, out of service or closed;
* the product owns **the scope's operating content** - acreage, head count,
  shift pattern, feed capacity, the division's own code. None of that is stored
  here, and ``_COLUMNS`` is asserted against the live table so a later change
  cannot quietly start storing it.

Four invariants are specific to this entity rather than inherited:

**The hierarchy stays inside one workspace.** A parent resource in another tenant
is the same ``404`` as an absent one, so the reference cannot be used to probe for
another tenant's scope ids.

**The ancestor chain must be open.** A resource may only be created - or moved -
under a parent whose whole ancestor chain is ``ACTIVE``. Deriving a scope from a
suspended or retired one would allocate work into a container that is closed,
which is the failure the state exists to prevent.

**A cycle is refused, because the chain is walked.** ``reparent`` is the one
operation that can build a cycle, and every consumer of this entity resolves a
scope by walking its ancestors. A cycle makes that walk non-terminating, and the
depth bound (``MAX_DEPTH``) keeps a legitimate nesting from becoming an
unbounded one. This is a structural check, not a policy preference.

**Closure is ordered, not a toggle.** A scope cannot be retired while a
sub-scope is still open, and cannot be archived while a sub-scope is still
retired-but-open, so the hierarchy is closed from the leaves upward and an
archived row is never the parent of a live one. ``retire`` is out-of-service and
reversible only into ``archive``; ``ARCHIVED`` is terminal and refuses every verb.

Nothing here grants authority. A Resource row is a named scope inside a
workspace, not an entitlement to it and not an acceptance of the product that
declared it.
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

#: Scope lifecycle. ``SUSPENDED`` keeps the scope and its history while refusing
#: new derivations; ``RETIRED`` is out of service; ``ARCHIVED`` is terminal.
LIFECYCLES = ("ACTIVE", "SUSPENDED", "RETIRED", "ARCHIVED")

#: How deep a scope may nest. Bounded because the ancestor walk is the read path
#: every consumer uses, and an unbounded walk is an unbounded cost.
MAX_DEPTH = 8

#: The universal category vocabulary. A scope's kind is one of these, so a
#: consumer can act on it; a product's own taxonomy (a division code, a site
#: number) is product data and stays in the product. ``OTHER`` is first-class
#: because an operating scope that fits none of the others must still be
#: declarable rather than forced into a wrong category.
RESOURCE_KINDS = (
    "DIVISION", "SITE", "FACILITY", "DEPARTMENT", "TEAM", "POOL", "LINE",
    "OTHER",
)

#: The universal columns, in one place so the guard in the test suite can assert
#: that no product domain data has been added to the entity.
_COLUMNS = (
    "id", "workspace_id", "display_name", "resource_kind", "parent_resource_id",
    "lifecycle", "retired_by", "retired_at", "retirement_reason",
    "created_by", "created_at", "updated_at", "version",
    "source_product", "external_ref",
)

_SCHEMA: tuple[str, ...] = (
    """CREATE TABLE IF NOT EXISTS platform_resources (
        id TEXT PRIMARY KEY,
        workspace_id TEXT NOT NULL,
        display_name TEXT NOT NULL,
        resource_kind TEXT NOT NULL,
        parent_resource_id TEXT,
        lifecycle TEXT NOT NULL DEFAULT 'ACTIVE'
            CHECK(lifecycle IN ('ACTIVE','SUSPENDED','RETIRED','ARCHIVED')),
        retired_by TEXT,
        retired_at REAL,
        retirement_reason TEXT,
        created_by TEXT NOT NULL,
        created_at REAL NOT NULL,
        updated_at REAL NOT NULL,
        version INTEGER NOT NULL DEFAULT 1,
        source_product TEXT,
        external_ref TEXT
    )""",
    """CREATE INDEX IF NOT EXISTS idx_platform_resources_workspace
        ON platform_resources(workspace_id, lifecycle, created_at)""",
    """CREATE INDEX IF NOT EXISTS idx_platform_resources_parent
        ON platform_resources(workspace_id, parent_resource_id)""",
    """CREATE UNIQUE INDEX IF NOT EXISTS uq_platform_resources_external_ref
        ON platform_resources(workspace_id, source_product, external_ref)
        WHERE source_product IS NOT NULL AND external_ref IS NOT NULL""",
)


@dataclass(frozen=True)
class PlatformResource:
    id: str
    workspace_id: str
    display_name: str
    resource_kind: str
    parent_resource_id: str | None
    lifecycle: str
    retired_by: str | None
    retired_at: float | None
    retirement_reason: str | None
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
                "resource_kind": self.resource_kind,
                "parent_resource_id": self.parent_resource_id,
                "lifecycle": self.lifecycle,
                "retired_by": self.retired_by,
                "retired_at": self.retired_at,
                "retirement_reason": self.retirement_reason,
                "created_by": self.created_by,
                "created_at": self.created_at,
                "updated_at": self.updated_at,
                "version": self.version,
                "source_product": self.source_product,
                "external_ref": self.external_ref,
                "entity_type": "RESOURCE",
            },
            "RESOURCE",
            entity_id=self.id, workspace_id=self.workspace_id,
            lifecycle=self.lifecycle, revision=self.version,
            created_by=self.created_by,
            # A declared product reference is the only evidence the platform has
            # that a product owns this record; without one the platform does.
            source="PRODUCT" if self.source_product else "PLATFORM",
            external_ref=self.external_ref,
        )


def _resource(row: Any) -> PlatformResource:
    return PlatformResource(
        id=row["id"], workspace_id=row["workspace_id"],
        display_name=row["display_name"], resource_kind=row["resource_kind"],
        parent_resource_id=row["parent_resource_id"],
        lifecycle=row["lifecycle"], retired_by=row["retired_by"],
        retired_at=row["retired_at"],
        retirement_reason=row["retirement_reason"],
        created_by=row["created_by"], created_at=row["created_at"],
        updated_at=row["updated_at"], version=row["version"],
        source_product=row["source_product"], external_ref=row["external_ref"],
    )


def _name(display_name: str) -> str:
    name = (display_name or "").strip()
    if not name or len(name) > 160:
        raise WorkspaceInvalid("Resource name must contain 1-160 characters")
    return name


def _kind(resource_kind: str) -> str:
    kind = (resource_kind or "").strip().upper()
    if kind not in RESOURCE_KINDS:
        raise WorkspaceInvalid(
            f"Resource kind must be one of {', '.join(RESOURCE_KINDS)}"
        )
    return kind


def _reason(retirement_reason: str | None) -> str:
    reason = (retirement_reason or "").strip()
    if not reason:
        raise WorkspaceInvalid(
            "Retiring a resource scope requires a stated reason"
        )
    if len(reason) > 500:
        raise WorkspaceInvalid("A retirement reason must be at most 500 characters")
    return reason


class PlatformResourceManager:
    """Resources are rows in the canonical platform store, scoped to a workspace."""

    def _db(self):
        # Resolved from the workspace store at call time so the membership
        # authority and the resource authority can never drift onto two
        # databases.
        from solspire import organisation_workspace_manager as workspaces

        return durable.connect(
            workspaces._DB_PATH, _SCHEMA, key="platform_resources_v1"
        )

    def ensure_schema(self) -> None:
        with self._db() as conn:
            conn.execute("SELECT 1")

    # -- hierarchy -------------------------------------------------------

    @classmethod
    def _ancestry(cls, conn: Any, workspace_id: str,
                  resource_id: str) -> list[Any]:
        """The row followed by its ancestors, nearest first.

        Terminates because the depth bound is enforced on every write, and the
        ``seen`` guard makes a pre-existing cycle a ``409`` rather than a hang
        in the read path.
        """
        chain: list[Any] = []
        seen: set[str] = set()
        current: str | None = resource_id
        while current is not None:
            if current in seen:
                raise WorkspaceConflict(
                    "Resource hierarchy contains a cycle"
                )
            seen.add(current)
            row = conn.execute(
                """SELECT * FROM platform_resources
                   WHERE id=? AND workspace_id=?""",
                (current, workspace_id),
            ).fetchone()
            if row is None:
                raise WorkspaceNotFound("Resource not found")
            chain.append(row)
            current = row["parent_resource_id"]
            if len(chain) > MAX_DEPTH:
                raise WorkspaceConflict(
                    f"A resource scope may nest at most {MAX_DEPTH} levels"
                )
        return chain

    @classmethod
    def _require_open_parent(cls, conn: Any, workspace_id: str,
                             parent_id: str) -> Any:
        """Resolve a candidate parent and require its whole chain to be ACTIVE.

        Concealment first: the workspace predicate makes another tenant's scope
        the same ``404`` as a missing one. Then the chain check, because a scope
        derived from a suspended or retired container would receive allocations
        the container is closed to.
        """
        for row in cls._ancestry(conn, workspace_id, parent_id):
            if row["lifecycle"] != "ACTIVE":
                raise WorkspaceConflict(
                    f"A {row['lifecycle'].lower()} resource scope cannot receive "
                    f"a sub-scope: {row['id']}"
                )
        return cls._row(conn, workspace_id, parent_id)

    @classmethod
    def _depth_of(cls, conn: Any, workspace_id: str,
                  parent_id: str | None) -> int:
        if parent_id is None:
            return 1
        return len(cls._ancestry(conn, workspace_id, parent_id)) + 1

    @staticmethod
    def _row(conn: Any, workspace_id: str, resource_id: str) -> Any:
        row = conn.execute(
            """SELECT * FROM platform_resources
               WHERE id=? AND workspace_id=?""",
            (resource_id, workspace_id),
        ).fetchone()
        if not row:
            raise WorkspaceNotFound("Resource not found")
        return row

    @staticmethod
    def _live_children(conn: Any, workspace_id: str, resource_id: str,
                      allowed: tuple[str, ...]) -> list[str]:
        """Children whose lifecycle is outside ``allowed``, by id.

        Returned rather than counted so the refusal can name what still holds
        the scope open; a message that only says "it has children" makes the
        operator go looking.
        """
        placeholders = ",".join("?" for _ in allowed)
        rows = conn.execute(
            f"""SELECT id FROM platform_resources
                WHERE workspace_id=? AND parent_resource_id=?
                  AND lifecycle NOT IN ({placeholders})
                ORDER BY created_at ASC""",
            (workspace_id, resource_id, *allowed),
        ).fetchall()
        return [row["id"] for row in rows]

    # -- product projection ---------------------------------------------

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
            """SELECT id FROM platform_resources
               WHERE workspace_id=? AND source_product=? AND external_ref=?""",
            (workspace_id, product, reference),
        ).fetchone()
        return row is not None

    # -- operations ------------------------------------------------------

    def create(self, workspace_id: str, actor: str, display_name: str,
               resource_kind: str,
               parent_resource_id: str | None = None,
               source_product: str | None = None,
               external_ref: str | None = None,
               request_id: str | None = None) -> PlatformResource:
        creator = canonical_subject_ref(actor)
        if not creator:
            raise WorkspaceInvalid("Authenticated subject is required")
        name = _name(display_name)
        kind = _kind(resource_kind)
        parent = (parent_resource_id or "").strip() or None
        product = (source_product or "").strip() or None
        reference = (external_ref or "").strip() or None
        if reference is not None and product is None:
            raise WorkspaceInvalid(
                "external_ref requires source_product: the platform does not "
                "invent the owner of a product record"
            )
        now = _now()
        resource_id = str(uuid.uuid4())
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, creator)
            require_workspace_admin(role)
            if parent is not None:
                self._require_open_parent(conn, workspace_id, parent)
            if self._depth_of(conn, workspace_id, parent) > MAX_DEPTH:
                raise WorkspaceConflict(
                    f"A resource scope may nest at most {MAX_DEPTH} levels"
                )
            if product is not None:
                self._require_registered_product(product)
                self._require_enabled_installation(workspace_id, product, creator)
                if self._projection_exists(conn, workspace_id, product, reference):
                    raise WorkspaceConflict(
                        "That product record is already projected into this workspace"
                    )
            try:
                conn.execute(
                    """INSERT INTO platform_resources
                       (id,workspace_id,display_name,resource_kind,
                        parent_resource_id,lifecycle,created_by,created_at,
                        updated_at,version,source_product,external_ref)
                       VALUES (?,?,?,?,?,'ACTIVE',?,?,?,1,?,?)""",
                    (resource_id, workspace_id, name, kind, parent, creator,
                     now, now, product, reference),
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
                conn, workspace_id, creator, "RESOURCE_CREATED", resource_id,
                {"display_name": name, "resource_kind": kind,
                 "parent_resource_id": parent, "source_product": product,
                 "external_ref": reference},
                request_id,
            )
            row = self._row(conn, workspace_id, resource_id)
        return _resource(row)

    def list_for_workspace(self, workspace_id: str, actor: str,
                           lifecycle: str | None = None,
                           resource_kind: str | None = None,
                           parent_resource_id: str | None = None,
                           roots_only: bool = False) -> list[dict[str, Any]]:
        """Every scope in the workspace, for any active member.

        ``roots_only`` answers "what are the top-level operating scopes", which
        is the shape a discovery surface renders; the full list answers "what
        exists", which is what a product reconciles against.
        """
        clauses = ["workspace_id=?"]
        params: list[Any] = [workspace_id]
        if lifecycle:
            clauses.append("lifecycle=?")
            params.append(lifecycle.strip().upper())
        if resource_kind:
            clauses.append("resource_kind=?")
            params.append(resource_kind.strip())
        if parent_resource_id:
            clauses.append("parent_resource_id=?")
            params.append(parent_resource_id.strip())
        if roots_only:
            clauses.append("parent_resource_id IS NULL")
        with self._db() as conn:
            active_workspace_role(conn, workspace_id, canonical_subject_ref(actor))
            rows = conn.execute(
                f"""SELECT * FROM platform_resources
                    WHERE {' AND '.join(clauses)}
                    ORDER BY created_at ASC""",
                tuple(params),
            ).fetchall()
        return [_resource(row).to_dict() for row in rows]

    def get(self, workspace_id: str, resource_id: str,
            actor: str) -> dict[str, Any]:
        with self._db() as conn:
            active_workspace_role(conn, workspace_id, canonical_subject_ref(actor))
            row = self._row(conn, workspace_id, resource_id)
        return _resource(row).to_dict()

    def rename(self, workspace_id: str, resource_id: str, actor: str,
               display_name: str, expected_version: int,
               request_id: str | None = None) -> PlatformResource:
        subject = canonical_subject_ref(actor)
        name = _name(display_name)
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, subject)
            require_workspace_admin(role)
            row = self._row(conn, workspace_id, resource_id)
            if row["lifecycle"] == "ARCHIVED":
                raise WorkspaceConflict("An archived resource cannot be renamed")
            self._apply_version(conn, workspace_id, resource_id, row,
                                expected_version, {"display_name": name})
            record_audit_event(
                conn, workspace_id, subject, "RESOURCE_RENAMED", resource_id,
                {"display_name": name}, request_id,
            )
            updated = self._row(conn, workspace_id, resource_id)
        return _resource(updated)

    def reparent(self, workspace_id: str, resource_id: str, actor: str,
                 parent_resource_id: str | None, expected_version: int,
                 request_id: str | None = None) -> PlatformResource:
        """Move a scope, refusing a cycle and refusing to move under a closed one.

        ``parent_resource_id=None`` lifts the scope to the top level, which is a
        real operation rather than an omission: a scope's position in the
        hierarchy is what the read path resolves.
        """
        subject = canonical_subject_ref(actor)
        target = (parent_resource_id or "").strip() or None
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, subject)
            require_workspace_admin(role)
            row = self._row(conn, workspace_id, resource_id)
            if row["lifecycle"] == "ARCHIVED":
                raise WorkspaceConflict(
                    "An archived resource cannot be moved in the hierarchy"
                )
            if target is not None:
                if target == resource_id:
                    raise WorkspaceConflict(
                        "A resource cannot be its own parent"
                    )
                self._require_open_parent(conn, workspace_id, target)
                # A cycle exists exactly when the proposed parent is already a
                # descendant of this resource, i.e. this resource appears in the
                # parent's own ancestor chain.
                ancestors = {
                    link["id"] for link in self._ancestry(conn, workspace_id, target)
                }
                if resource_id in ancestors:
                    raise WorkspaceConflict(
                        "That move would create a cycle in the resource hierarchy"
                    )
                if len(ancestors) + 1 > MAX_DEPTH:
                    raise WorkspaceConflict(
                        f"A resource scope may nest at most {MAX_DEPTH} levels"
                    )
            self._apply_version(conn, workspace_id, resource_id, row,
                                expected_version,
                                {"parent_resource_id": target})
            record_audit_event(
                conn, workspace_id, subject, "RESOURCE_REPARENTED", resource_id,
                {"from": row["parent_resource_id"], "to": target}, request_id,
            )
            updated = self._row(conn, workspace_id, resource_id)
        return _resource(updated)

    def suspend(self, workspace_id: str, resource_id: str, actor: str,
                expected_version: int,
                request_id: str | None = None) -> PlatformResource:
        return self._transition(workspace_id, resource_id, actor, expected_version,
                                request_id, target="SUSPENDED", allowed=("ACTIVE",),
                                event="RESOURCE_SUSPENDED")

    def resume(self, workspace_id: str, resource_id: str, actor: str,
               expected_version: int,
               request_id: str | None = None) -> PlatformResource:
        """Reopen a suspended scope. Refused if its own chain is not open."""
        return self._transition(workspace_id, resource_id, actor, expected_version,
                                request_id, target="ACTIVE",
                                allowed=("SUSPENDED",),
                                event="RESOURCE_RESUMED", require_open_chain=True)

    def retire(self, workspace_id: str, resource_id: str, actor: str,
               retirement_reason: str, expected_version: int,
               request_id: str | None = None) -> PlatformResource:
        """Take a scope out of service, from the leaves upward.

        Refused while a sub-scope is still open, because a live container under
        a closed one is exactly the state the hierarchy exists to prevent. The
        reason is required and is audited.
        """
        subject = canonical_subject_ref(actor)
        reason = _reason(retirement_reason)
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, subject)
            require_workspace_admin(role)
            row = self._row(conn, workspace_id, resource_id)
            if row["lifecycle"] not in {"ACTIVE", "SUSPENDED"}:
                raise WorkspaceConflict(
                    f"A {row['lifecycle'].lower()} resource cannot be retired"
                )
            open_children = self._live_children(
                conn, workspace_id, resource_id, ("RETIRED", "ARCHIVED")
            )
            if open_children:
                raise WorkspaceConflict(
                    "A resource scope with open sub-scopes cannot be retired: "
                    + ", ".join(open_children)
                )
            self._apply_version(
                conn, workspace_id, resource_id, row, expected_version,
                {"lifecycle": "RETIRED", "retired_by": subject,
                 "retired_at": _now(), "retirement_reason": reason},
            )
            record_audit_event(
                conn, workspace_id, subject, "RESOURCE_RETIRED", resource_id,
                {"from": row["lifecycle"], "to": "RETIRED", "reason": reason},
                request_id,
            )
            updated = self._row(conn, workspace_id, resource_id)
        return _resource(updated)

    def archive(self, workspace_id: str, resource_id: str, actor: str,
                expected_version: int,
                request_id: str | None = None) -> PlatformResource:
        """Close the record. Terminal, and only from ``RETIRED``.

        Archiving straight from ``ACTIVE`` would skip the ordered closure the
        hierarchy needs, so the state is reachable in one direction only.
        """
        subject = canonical_subject_ref(actor)
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, subject)
            require_workspace_admin(role)
            row = self._row(conn, workspace_id, resource_id)
            if row["lifecycle"] != "RETIRED":
                raise WorkspaceConflict(
                    f"A {row['lifecycle'].lower()} resource cannot be archived; "
                    "retire it first"
                )
            open_children = self._live_children(
                conn, workspace_id, resource_id, ("ARCHIVED",)
            )
            if open_children:
                raise WorkspaceConflict(
                    "A resource scope with unarchived sub-scopes cannot be "
                    "archived: " + ", ".join(open_children)
                )
            self._apply_version(conn, workspace_id, resource_id, row,
                                expected_version, {"lifecycle": "ARCHIVED"})
            record_audit_event(
                conn, workspace_id, subject, "RESOURCE_ARCHIVED", resource_id,
                {"from": "RETIRED", "to": "ARCHIVED"}, request_id,
            )
            updated = self._row(conn, workspace_id, resource_id)
        return _resource(updated)

    def _transition(self, workspace_id: str, resource_id: str, actor: str,
                    expected_version: int, request_id: str | None, *,
                    target: str, allowed: tuple[str, ...], event: str,
                    require_open_chain: bool = False) -> PlatformResource:
        subject = canonical_subject_ref(actor)
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, subject)
            require_workspace_admin(role)
            row = self._row(conn, workspace_id, resource_id)
            if row["lifecycle"] not in allowed:
                raise WorkspaceConflict(
                    f"A {row['lifecycle'].lower()} resource cannot move to {target}"
                )
            if require_open_chain:
                ancestors = self._ancestry(conn, workspace_id, resource_id)[1:]
                closed = [
                    link["id"] for link in ancestors
                    if link["lifecycle"] != "ACTIVE"
                ]
                if closed:
                    raise WorkspaceConflict(
                        "A scope cannot reopen under a closed ancestor: "
                        + ", ".join(closed)
                    )
            self._apply_version(conn, workspace_id, resource_id, row,
                                expected_version, {"lifecycle": target})
            record_audit_event(
                conn, workspace_id, subject, event, resource_id,
                {"from": row["lifecycle"], "to": target}, request_id,
            )
            updated = self._row(conn, workspace_id, resource_id)
        return _resource(updated)

    def _apply_version(self, conn: Any, workspace_id: str, resource_id: str,
                       row: Any, expected_version: int,
                       changes: dict[str, Any]) -> None:
        """Optimistic concurrency: a stale ``If-Match`` is a 409, not a lost write."""
        if int(row["version"]) != int(expected_version):
            raise WorkspaceConflict(
                f"Resource version conflict: expected {row['version']}, "
                f"caller supplied {expected_version}"
            )
        assignments = ", ".join(f"{column}=?" for column in changes)
        cur = conn.execute(
            f"""UPDATE platform_resources
                SET {assignments}, version=version+1, updated_at=?
                WHERE id=? AND workspace_id=? AND version=?""",
            (*changes.values(), _now(), resource_id, workspace_id,
             expected_version),
        )
        if cur.rowcount != 1:
            raise WorkspaceConflict(
                "Resource was modified concurrently; re-read and retry"
            )


def _now() -> float:
    return time.time()


_MANAGER = PlatformResourceManager()


def get_resource_manager() -> PlatformResourceManager:
    return _MANAGER
