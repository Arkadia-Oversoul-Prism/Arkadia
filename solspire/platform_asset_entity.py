"""The universal Asset entity for ``/api/platform/v1``.

Directive section D.1 names ``Asset`` among the universal entities, and section
D.3 proof item 6 requires "asset and resource discovery" before the Farm OS
read-only integration can be accepted. ``rhema-farm-os``'s merged adapter
already consumes this: ``src/lib/integration/arkadia/port.ts`` declares
``readAssets`` and ``discovery.ts`` projects every returned row as a universal
``Asset``. Nothing served that type, so the proof item had no entity to
discover.

The boundary is the split the Project, Production and Deliverable entities
apply, and it is what keeps this row universal rather than a farm table:

* the platform owns **identity and custody** - which workspace is responsible
  for the thing, what category it belongs to, who is accountable for it, and
  whether it is in service;
* the product owns **the thing** - its plate number, its acreage, its lens
  mount, its pen count, its depreciation schedule. None of that is stored here,
  and ``_COLUMNS`` is asserted against the live table so a later change cannot
  quietly start storing it.

Four invariants are specific to this entity rather than inherited:

**Custody is a membership question, not a free-text field.** A custodian must
hold an *active* membership of the same workspace. A subject reference from
another tenant is refused, so an assignment cannot become a cross-tenant
reference that a product later resolves. This is the one check that makes the
entity's authorization more than a role test, and it is why the refusal is a
``409`` (the caller is authorized, the assignment is not) rather than the ``404``
concealment the read paths use.

**Retirement states a reason, and the reason is the record.** Taking a machine,
a facility or a herd out of service is an operational decision, so ``RETIRED``
requires a stated reason that lands in the audit trail. Restoring the asset
clears that stamp, so a later retirement has to earn its own reason instead of
inheriting the withdrawn one.

**``ARCHIVED`` is terminal.** Every other lifecycle state has an exit; archive
does not. A row that can be edited back out of archive is a deletion that keeps
its references, which is worse than either a delete or a durable record.

**The parent project is optional, and that is the difference from a
Deliverable.** A media library is organised by project; a farm's land, pens and
machinery are organised by division and belong to the workspace itself. When a
project *is* named it must resolve inside the workspace - a foreign project is
the same ``404`` as an absent one - and an archived project takes no new assets.

Nothing here grants authority. An asset row records that a workspace is
accountable for something; it is not an entitlement, not a valuation, and not an
acceptance of the product that projected it.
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

#: Asset lifecycle. ``RETIRED`` is recoverable by an explicit restore;
#: ``ARCHIVED`` is terminal, because an archived row is the record that the thing
#: existed and no state may edit that away.
LIFECYCLES = ("ACTIVE", "MAINTENANCE", "RETIRED", "ARCHIVED")

#: A closed category vocabulary, because an adapter has to classify what it
#: discovers and a product cannot project a category the platform does not
#: publish. ``OTHER`` is an honest value: an asset whose category the caller
#: cannot state is classified as unknown rather than guessed into a domain.
ASSET_KINDS = (
    "LAND", "FACILITY", "EQUIPMENT", "VEHICLE", "ANIMAL", "MEDIA", "DIGITAL",
    "OTHER",
)

#: The universal columns, in one place so the guard in the test suite can assert
#: that no product domain data has been added to the entity.
_COLUMNS = (
    "id", "workspace_id", "project_id", "asset_kind", "display_name",
    "lifecycle", "custodian", "custodian_assigned_at", "retired_by", "retired_at",
    "retirement_reason", "created_by", "created_at", "updated_at", "version",
    "source_product", "external_ref",
)

_SCHEMA: tuple[str, ...] = (
    """CREATE TABLE IF NOT EXISTS platform_assets (
        id TEXT PRIMARY KEY,
        workspace_id TEXT NOT NULL,
        project_id TEXT,
        asset_kind TEXT NOT NULL,
        display_name TEXT NOT NULL,
        lifecycle TEXT NOT NULL DEFAULT 'ACTIVE'
            CHECK(lifecycle IN ('ACTIVE','MAINTENANCE','RETIRED','ARCHIVED')),
        custodian TEXT,
        custodian_assigned_at REAL,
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
    """CREATE INDEX IF NOT EXISTS idx_platform_assets_workspace
        ON platform_assets(workspace_id, lifecycle, created_at)""",
    """CREATE INDEX IF NOT EXISTS idx_platform_assets_project
        ON platform_assets(workspace_id, project_id)""",
    """CREATE INDEX IF NOT EXISTS idx_platform_assets_custodian
        ON platform_assets(workspace_id, custodian)""",
    """CREATE UNIQUE INDEX IF NOT EXISTS uq_platform_assets_external_ref
        ON platform_assets(workspace_id, source_product, external_ref)
        WHERE source_product IS NOT NULL AND external_ref IS NOT NULL""",
)


@dataclass(frozen=True)
class PlatformAsset:
    id: str
    workspace_id: str
    project_id: str | None
    asset_kind: str
    display_name: str
    lifecycle: str
    custodian: str | None
    custodian_assigned_at: float | None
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
                "project_id": self.project_id,
                "asset_kind": self.asset_kind,
                "display_name": self.display_name,
                "lifecycle": self.lifecycle,
                "custodian": self.custodian,
                "custodian_assigned_at": self.custodian_assigned_at,
                "retired_by": self.retired_by,
                "retired_at": self.retired_at,
                "retirement_reason": self.retirement_reason,
                "created_by": self.created_by,
                "created_at": self.created_at,
                "updated_at": self.updated_at,
                "version": self.version,
                "source_product": self.source_product,
                "external_ref": self.external_ref,
                "entity_type": "ASSET",
            },
            "ASSET",
            entity_id=self.id, workspace_id=self.workspace_id,
            lifecycle=self.lifecycle, revision=self.version,
            created_by=self.created_by,
            # A declared product reference is the only evidence the platform has
            # that a product owns this record; without one the platform does.
            source="PRODUCT" if self.source_product else "PLATFORM",
            external_ref=self.external_ref,
        )


def _asset(row: Any) -> PlatformAsset:
    return PlatformAsset(
        id=row["id"], workspace_id=row["workspace_id"],
        project_id=row["project_id"], asset_kind=row["asset_kind"],
        display_name=row["display_name"], lifecycle=row["lifecycle"],
        custodian=row["custodian"],
        custodian_assigned_at=row["custodian_assigned_at"],
        retired_by=row["retired_by"], retired_at=row["retired_at"],
        retirement_reason=row["retirement_reason"],
        created_by=row["created_by"], created_at=row["created_at"],
        updated_at=row["updated_at"], version=row["version"],
        source_product=row["source_product"], external_ref=row["external_ref"],
    )


def _name(display_name: str) -> str:
    name = (display_name or "").strip()
    if not name or len(name) > 160:
        raise WorkspaceInvalid("Asset name must contain 1-160 characters")
    return name


def _kind(asset_kind: str) -> str:
    kind = (asset_kind or "").strip().upper()
    if kind not in ASSET_KINDS:
        raise WorkspaceInvalid(
            f"Asset kind must be one of {', '.join(ASSET_KINDS)}"
        )
    return kind


def _reason(retirement_reason: str | None) -> str:
    """A retirement without a stated reason is an unexplained state change."""
    reason = (retirement_reason or "").strip()
    if not reason:
        raise WorkspaceInvalid(
            "Retiring an asset requires a stated reason: the audit trail records "
            "why the asset left service"
        )
    if len(reason) > 500:
        raise WorkspaceInvalid("A retirement reason must contain at most 500 characters")
    return reason


class PlatformAssetManager:
    """Assets are rows in the canonical platform store, scoped to a workspace."""

    def _db(self):
        # Resolved from the workspace store at call time so the membership
        # authority and the asset authority can never drift onto two databases.
        from solspire import organisation_workspace_manager as workspaces

        return durable.connect(
            workspaces._DB_PATH, _SCHEMA, key="platform_assets_v1"
        )

    def ensure_schema(self) -> None:
        with self._db() as conn:
            conn.execute("SELECT 1")

    @staticmethod
    def _require_project(conn: Any, workspace_id: str, project_id: str) -> None:
        """Resolve an optional parent project inside this workspace, or conceal it.

        The workspace predicate is the whole point: without it an asset could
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
            raise WorkspaceConflict("An archived project cannot take new assets")

    @staticmethod
    def _require_custodian(conn: Any, workspace_id: str, custodian: str) -> None:
        """A custodian must be an active member of *this* workspace.

        This is the check that keeps custody from becoming a cross-tenant
        reference: the platform stores a subject reference, and a product that
        later resolves it must be able to trust that the subject belongs here.
        """
        row = conn.execute(
            """SELECT role FROM workspace_memberships
               WHERE workspace_id=? AND subject_ref=? AND status='ACTIVE'""",
            (workspace_id, custodian),
        ).fetchone()
        if not row:
            raise WorkspaceConflict(
                "The custodian must be an active member of this workspace"
            )

    @staticmethod
    def _row(conn: Any, workspace_id: str, asset_id: str) -> Any:
        row = conn.execute(
            "SELECT * FROM platform_assets WHERE id=? AND workspace_id=?",
            (asset_id, workspace_id),
        ).fetchone()
        if not row:
            raise WorkspaceNotFound("Asset not found")
        return row

    @staticmethod
    def _require_live(row: Any) -> None:
        """``ARCHIVED`` is terminal: no verb edits an archived asset."""
        if row["lifecycle"] == "ARCHIVED":
            raise WorkspaceConflict(
                "An archived asset is closed: it accepts no further change"
            )

    def create(self, workspace_id: str, actor: str, display_name: str,
               asset_kind: str, project_id: str | None = None,
               custodian: str | None = None,
               source_product: str | None = None,
               external_ref: str | None = None,
               request_id: str | None = None) -> PlatformAsset:
        creator = canonical_subject_ref(actor)
        if not creator:
            raise WorkspaceInvalid("Authenticated subject is required")
        name = _name(display_name)
        kind = _kind(asset_kind)
        parent = (project_id or "").strip() or None
        holder = canonical_subject_ref(custodian) or None
        product = (source_product or "").strip() or None
        reference = (external_ref or "").strip() or None
        if reference is not None and product is None:
            raise WorkspaceInvalid(
                "external_ref requires source_product: the platform does not "
                "invent the owner of a product record"
            )
        now = _now()
        asset_id = str(uuid.uuid4())
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, creator)
            require_workspace_admin(role)
            if parent is not None:
                self._require_project(conn, workspace_id, parent)
            if holder is not None:
                self._require_custodian(conn, workspace_id, holder)
            if product is not None:
                self._require_registered_product(product)
                self._require_enabled_installation(workspace_id, product, creator)
                if self._projection_exists(conn, workspace_id, product, reference):
                    raise WorkspaceConflict(
                        "That product record is already projected into this workspace"
                    )
            try:
                conn.execute(
                    """INSERT INTO platform_assets
                       (id,workspace_id,project_id,asset_kind,display_name,
                        lifecycle,custodian,custodian_assigned_at,created_by,
                        created_at,updated_at,version,source_product,external_ref)
                       VALUES (?,?,?,?,?,'ACTIVE',?,?,?,?,?,1,?,?)""",
                    (asset_id, workspace_id, parent, kind, name, holder,
                     now if holder else None, creator, now, now, product,
                     reference),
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
                conn, workspace_id, creator, "ASSET_CREATED", asset_id,
                {"display_name": name, "asset_kind": kind, "project_id": parent,
                 "custodian": holder, "source_product": product,
                 "external_ref": reference},
                request_id,
            )
            row = self._row(conn, workspace_id, asset_id)
        return _asset(row)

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
            """SELECT id FROM platform_assets
               WHERE workspace_id=? AND source_product=? AND external_ref=?""",
            (workspace_id, product, reference),
        ).fetchone()
        return row is not None

    def list_for_workspace(self, workspace_id: str, actor: str,
                           project_id: str | None = None,
                           lifecycle: str | None = None,
                           asset_kind: str | None = None,
                           custodian: str | None = None) -> list[dict[str, Any]]:
        """The read Farm OS's ``readAssets`` proof item consumes.

        Scoped by workspace first, then optionally narrowed. ``project_id`` is
        not the only filter because workspace-level assets have no project.
        """
        clauses = ["workspace_id=?"]
        params: list[Any] = [workspace_id]
        parent = (project_id or "").strip() or None
        if parent is not None:
            clauses.append("project_id=?")
            params.append(parent)
        state = (lifecycle or "").strip().upper() or None
        if state is not None:
            clauses.append("lifecycle=?")
            params.append(state)
        kind = (asset_kind or "").strip().upper() or None
        if kind is not None:
            clauses.append("asset_kind=?")
            params.append(kind)
        holder = canonical_subject_ref(custodian) or None
        if holder is not None:
            clauses.append("custodian=?")
            params.append(holder)
        with self._db() as conn:
            active_workspace_role(conn, workspace_id, canonical_subject_ref(actor))
            rows = conn.execute(
                f"""SELECT * FROM platform_assets
                    WHERE {' AND '.join(clauses)}
                    ORDER BY created_at ASC""",
                tuple(params),
            ).fetchall()
        return [_asset(row).to_dict() for row in rows]

    def get(self, workspace_id: str, asset_id: str, actor: str) -> dict[str, Any]:
        with self._db() as conn:
            active_workspace_role(conn, workspace_id, canonical_subject_ref(actor))
            row = self._row(conn, workspace_id, asset_id)
        return _asset(row).to_dict()

    def rename(self, workspace_id: str, asset_id: str, actor: str,
               display_name: str, expected_version: int,
               request_id: str | None = None) -> PlatformAsset:
        subject = canonical_subject_ref(actor)
        name = _name(display_name)
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, subject)
            require_workspace_admin(role)
            row = self._row(conn, workspace_id, asset_id)
            self._require_live(row)
            self._apply_version(conn, workspace_id, asset_id, row,
                                expected_version, {"display_name": name})
            record_audit_event(
                conn, workspace_id, subject, "ASSET_RENAMED", asset_id,
                {"display_name": name}, request_id,
            )
            updated = self._row(conn, workspace_id, asset_id)
        return _asset(updated)

    def assign_custodian(self, workspace_id: str, asset_id: str, actor: str,
                         custodian: str | None, expected_version: int,
                         request_id: str | None = None) -> PlatformAsset:
        """Set or clear accountability.

        ``None`` is the explicit "nobody is accountable" value and is recorded as
        such; it is not the same as an assignment to a subject that does not
        resolve, which is refused.
        """
        subject = canonical_subject_ref(actor)
        holder = canonical_subject_ref(custodian) or None
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, subject)
            require_workspace_admin(role)
            row = self._row(conn, workspace_id, asset_id)
            self._require_live(row)
            if holder is not None:
                self._require_custodian(conn, workspace_id, holder)
            self._apply_version(
                conn, workspace_id, asset_id, row, expected_version,
                {"custodian": holder,
                 "custodian_assigned_at": _now() if holder else None},
            )
            record_audit_event(
                conn, workspace_id, subject, "ASSET_CUSTODIAN_ASSIGNED", asset_id,
                {"custodian": holder}, request_id,
            )
            updated = self._row(conn, workspace_id, asset_id)
        return _asset(updated)

    def enter_maintenance(self, workspace_id: str, asset_id: str, actor: str,
                          expected_version: int,
                          request_id: str | None = None) -> PlatformAsset:
        return self._transition(
            workspace_id, asset_id, actor, expected_version,
            allowed=("ACTIVE",), target="MAINTENANCE",
            changes={}, event="ASSET_MAINTENANCE_STARTED", request_id=request_id,
        )

    def return_to_service(self, workspace_id: str, asset_id: str, actor: str,
                          expected_version: int,
                          request_id: str | None = None) -> PlatformAsset:
        return self._transition(
            workspace_id, asset_id, actor, expected_version,
            allowed=("MAINTENANCE",), target="ACTIVE",
            changes={}, event="ASSET_RETURNED_TO_SERVICE", request_id=request_id,
        )

    def retire(self, workspace_id: str, asset_id: str, actor: str,
               retirement_reason: str, expected_version: int,
               request_id: str | None = None) -> PlatformAsset:
        """Take an asset out of service, stating why."""
        reason = _reason(retirement_reason)
        subject = canonical_subject_ref(actor)
        return self._transition(
            workspace_id, asset_id, actor, expected_version,
            allowed=("ACTIVE", "MAINTENANCE"), target="RETIRED",
            changes={"retired_by": subject, "retired_at": _now(),
                     "retirement_reason": reason},
            event="ASSET_RETIRED", request_id=request_id,
            details={"reason": reason},
        )

    def restore(self, workspace_id: str, asset_id: str, actor: str,
                expected_version: int,
                request_id: str | None = None) -> PlatformAsset:
        """Return a retired asset to service.

        The retirement stamp is cleared, so a later retirement must state its own
        reason rather than inherit the withdrawn one.
        """
        return self._transition(
            workspace_id, asset_id, actor, expected_version,
            allowed=("RETIRED",), target="ACTIVE",
            changes={"retired_by": None, "retired_at": None,
                     "retirement_reason": None},
            event="ASSET_RESTORED", request_id=request_id,
        )

    def archive(self, workspace_id: str, asset_id: str, actor: str,
                expected_version: int,
                request_id: str | None = None) -> PlatformAsset:
        """Close the record. Terminal: no verb leaves ``ARCHIVED``."""
        return self._transition(
            workspace_id, asset_id, actor, expected_version,
            allowed=("ACTIVE", "MAINTENANCE", "RETIRED"), target="ARCHIVED",
            changes={}, event="ASSET_ARCHIVED", request_id=request_id,
        )

    def _transition(self, workspace_id: str, asset_id: str, actor: str,
                    expected_version: int, *, allowed: tuple[str, ...],
                    target: str, changes: dict[str, Any], event: str,
                    request_id: str | None = None,
                    details: dict[str, Any] | None = None) -> PlatformAsset:
        subject = canonical_subject_ref(actor)
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, subject)
            require_workspace_admin(role)
            row = self._row(conn, workspace_id, asset_id)
            self._require_live(row)
            current = row["lifecycle"]
            if current not in allowed:
                raise WorkspaceConflict(
                    f"A {current.lower()} asset cannot become {target.lower()}"
                )
            self._apply_version(conn, workspace_id, asset_id, row,
                                expected_version,
                                {"lifecycle": target, **changes})
            record_audit_event(
                conn, workspace_id, subject, event, asset_id,
                {"from": current, "to": target, **(details or {})}, request_id,
            )
            updated = self._row(conn, workspace_id, asset_id)
        return _asset(updated)

    def _apply_version(self, conn: Any, workspace_id: str, asset_id: str,
                       row: Any, expected_version: int,
                       changes: dict[str, Any]) -> None:
        """Optimistic concurrency: a stale ``If-Match`` is a 409, not a lost write."""
        if int(row["version"]) != int(expected_version):
            raise WorkspaceConflict(
                f"Asset version conflict: expected {row['version']}, "
                f"caller supplied {expected_version}"
            )
        assignments = ", ".join(f"{column}=?" for column in changes)
        cur = conn.execute(
            f"""UPDATE platform_assets
                SET {assignments}, version=version+1, updated_at=?
                WHERE id=? AND workspace_id=? AND version=?""",
            (*changes.values(), _now(), asset_id, workspace_id, expected_version),
        )
        if cur.rowcount != 1:
            raise WorkspaceConflict(
                "Asset was modified concurrently; re-read and retry"
            )


def _now() -> float:
    return time.time()


_MANAGER = PlatformAssetManager()


def get_asset_manager() -> PlatformAssetManager:
    return _MANAGER
