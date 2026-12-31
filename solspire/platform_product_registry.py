"""Product catalogue and installation authority for ``/api/platform/v1``.

Catalogue identity is code-defined: a product exists in the platform catalogue
because this module declares it, not because a row was inserted. Installations
are durable rows in the same canonical SolSpire store as organisation
workspaces, so a single database holds both the membership authority and the
installation authority an adapter must satisfy.

This module deliberately introduces no entitlement source, machine credential,
product tenant mapping or domain data access. Registering a product is not
integrating it: ``adapter_state`` stays ``NOT_IMPLEMENTED`` until a real product
adapter passes the conformance gates.
"""
from __future__ import annotations

import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any

from persistence import durable
from solspire.platform_entity_envelope import attach
from solspire.organisation_workspace_manager import (
    WorkspaceConflict,
    WorkspaceInvalid,
    WorkspaceNotFound,
    active_workspace_role,
    lock_active_workspace,
    record_audit_event,
    require_workspace_admin,
    workspace_membership_role,
)

CONTRACT_VERSION = "1"

_SCHEMA: tuple[str, ...] = (
    """CREATE TABLE IF NOT EXISTS platform_product_installations (
        id TEXT PRIMARY KEY,
        workspace_id TEXT NOT NULL,
        product_id TEXT NOT NULL,
        state TEXT NOT NULL CHECK(state IN ('ENABLED','SUSPENDED','REVOKED')),
        contract_version TEXT NOT NULL,
        installed_by TEXT NOT NULL,
        created_at REAL NOT NULL,
        updated_at REAL NOT NULL,
        version INTEGER NOT NULL DEFAULT 1
    )""",
    # One live installation per (workspace, product). A revoked installation is
    # history and must not block a later, explicitly audited re-installation.
    """CREATE UNIQUE INDEX IF NOT EXISTS uq_platform_installation_live
        ON platform_product_installations(workspace_id, product_id)
        WHERE state IN ('ENABLED','SUSPENDED')""",
    """CREATE INDEX IF NOT EXISTS idx_platform_installations_workspace
        ON platform_product_installations(workspace_id, state)""",
)


@dataclass(frozen=True)
class PlatformProduct:
    """A product the platform can install into an organisation workspace."""

    product_id: str
    display_name: str
    supported_contract_versions: tuple[str, ...]
    adapter_state: str = "NOT_IMPLEMENTED"

    def to_dict(self) -> dict[str, Any]:
        return {
            "product_id": self.product_id,
            "display_name": self.display_name,
            "supported_contract_versions": list(self.supported_contract_versions),
            "registration_state": "REGISTERED",
            "adapter_state": self.adapter_state,
        }


#: The published catalogue. Arkadia One is the platform itself and is never an
#: installation inside a workspace.
_PRODUCTS: tuple[PlatformProduct, ...] = (
    PlatformProduct("church-media-os", "Church Media OS", (CONTRACT_VERSION,)),
    PlatformProduct("rhema-farm-os", "Rhema Farm OS", (CONTRACT_VERSION,)),
)

_PRODUCTS_BY_ID = {product.product_id: product for product in _PRODUCTS}


@dataclass(frozen=True)
class ProductInstallation:
    id: str
    workspace_id: str
    product_id: str
    state: str
    contract_version: str
    installed_by: str
    created_at: float
    updated_at: float
    version: int = field(default=1)

    def to_dict(self) -> dict[str, Any]:
        # `installed_by` stays in the durable row and the audit trail; it is not
        # projected to ordinary workspace members. The envelope states that
        # withholding rather than leaving the actor to look merely absent.
        data = asdict(self)
        data.pop("installed_by", None)
        return attach(
            data, "INSTALLATION",
            entity_id=self.id, workspace_id=self.workspace_id,
            lifecycle=self.state, revision=self.version,
            created_by=None, source="PLATFORM", visibility="WITHHELD",
        )


class ProductNotRegistered(WorkspaceInvalid):
    code = "PRODUCT_NOT_REGISTERED"


class ContractVersionUnsupported(WorkspaceConflict):
    code = "CONTRACT_VERSION_UNSUPPORTED"


class InstallationNotFound(WorkspaceNotFound):
    code = "PRODUCT_INSTALLATION_NOT_FOUND"


class InstallationConflict(WorkspaceConflict):
    code = "PRODUCT_INSTALLATION_CONFLICT"


class InstallationSuspended(WorkspaceConflict):
    """The installation exists but must not be used.

    Distinct from `InstallationNotFound` (absent, revoked or concealed) and from
    `InstallationConflict` (a transition against the current state). CONTRACT-02
    section 6 requires `SUSPENDED` to stay distinguishable internally even where
    an external 404 deliberately conceals existence.
    """

    code = "PRODUCT_INSTALLATION_SUSPENDED"


def _now() -> float:
    return time.time()


def _installation(row: Any) -> ProductInstallation:
    return ProductInstallation(
        id=row["id"], workspace_id=row["workspace_id"], product_id=row["product_id"],
        state=row["state"], contract_version=row["contract_version"],
        installed_by=row["installed_by"], created_at=row["created_at"],
        updated_at=row["updated_at"], version=row["version"],
    )


def _declared_product(product_id: str) -> PlatformProduct:
    key = (product_id or "").strip().casefold()
    product = _PRODUCTS_BY_ID.get(key)
    if product is None:
        raise ProductNotRegistered("Product is not registered with the platform")
    return product


class ProductRegistry:
    """Catalogue reads and workspace installation authority."""

    def _db(self):
        # Resolved at call time from the workspace store so the two authorities
        # can never drift onto different databases.
        from solspire import organisation_workspace_manager as workspaces

        return durable.connect(
            workspaces._DB_PATH, _SCHEMA, key="platform_product_installations_v1"
        )

    def ensure_schema(self) -> None:
        with self._db() as conn:
            conn.execute("SELECT 1")

    @staticmethod
    def catalogue() -> list[dict[str, Any]]:
        """The published catalogue. Visibility is not entitlement."""
        return [product.to_dict() for product in _PRODUCTS]

    def install(self, workspace_id: str, actor: str, product_id: str,
                contract_version: str = CONTRACT_VERSION,
                request_id: str | None = None) -> dict[str, Any]:
        product = _declared_product(product_id)
        version = (contract_version or "").strip()
        if version not in product.supported_contract_versions:
            raise ContractVersionUnsupported(
                "Requested contract version is not supported by this product"
            )
        now = _now()
        installation_id = str(uuid.uuid4())
        with self._db() as conn:
            lock_active_workspace(conn, workspace_id)
            require_workspace_admin(workspace_membership_role(conn, workspace_id, actor))
            existing = conn.execute(
                """SELECT id FROM platform_product_installations
                   WHERE workspace_id=? AND product_id=? AND state IN ('ENABLED','SUSPENDED')""",
                (workspace_id, product.product_id),
            ).fetchone()
            if existing:
                raise InstallationConflict("Product is already installed in this workspace")
            try:
                conn.execute(
                    """INSERT INTO platform_product_installations
                       (id,workspace_id,product_id,state,contract_version,installed_by,
                        created_at,updated_at,version)
                       VALUES (?,?,?,'ENABLED',?,?,?,?,1)""",
                    (installation_id, workspace_id, product.product_id, version, actor, now, now),
                )
            except Exception as exc:
                if exc.__class__.__name__ not in {"IntegrityError", "UniqueViolation"}:
                    raise
                raise InstallationConflict(
                    "Product is already installed in this workspace"
                ) from exc
            record_audit_event(
                conn, workspace_id, actor, "PRODUCT_INSTALLED", installation_id,
                {"product_id": product.product_id, "contract_version": version},
                request_id,
            )
            row = conn.execute(
                "SELECT * FROM platform_product_installations WHERE id=?", (installation_id,)
            ).fetchone()
        return _installation(row).to_dict()

    def list_installations(self, workspace_id: str, actor: str) -> list[dict[str, Any]]:
        """Installations an active member may discover. Never product domain data."""
        with self._db() as conn:
            active_workspace_role(conn, workspace_id, actor)
            rows = conn.execute(
                """SELECT * FROM platform_product_installations
                   WHERE workspace_id=? AND state IN ('ENABLED','SUSPENDED')
                   ORDER BY created_at ASC""",
                (workspace_id,),
            ).fetchall()
        return [_installation(row).to_dict() for row in rows]

    def get_installation(self, workspace_id: str, product_id: str, actor: str) -> dict[str, Any]:
        """Installation state for one product, visible to active members only.

        A suspended installation is discoverable and reports `state=SUSPENDED`,
        because an operator has to be able to see why a product stopped serving.
        A revoked, suspended-workspace, non-member or never-installed read is
        concealed identically: the caller cannot distinguish those states.

        Discovery is not use. `active_installation` is the predicate an adapter
        calls, and it fails closed for a suspended installation.
        """
        product = _declared_product(product_id)
        with self._db() as conn:
            active_workspace_role(conn, workspace_id, actor)
            row = conn.execute(
                """SELECT * FROM platform_product_installations
                   WHERE workspace_id=? AND product_id=? AND state IN ('ENABLED','SUSPENDED')""",
                (workspace_id, product.product_id),
            ).fetchone()
        if not row:
            raise InstallationNotFound("Product installation not found")
        return _installation(row).to_dict()

    def active_installation(self, workspace_id: str, product_id: str, actor: str) -> dict:
        """Resolve a usable installation, or fail closed with a distinct reason.

        This is the predicate a product adapter must call before acting on a
        workspace: only `ENABLED` resolves. A suspended installation raises
        `InstallationSuspended` rather than resolving as usable or collapsing into
        the same 404 a never-installed product returns, so an adapter can report
        "suspended" and an operator can tell the two apart.
        """
        installation = self.get_installation(workspace_id, product_id, actor)
        if installation["state"] != "ENABLED":
            raise InstallationSuspended("Product installation is suspended")
        return installation

    def suspend(self, workspace_id: str, installation_id: str, actor: str,
                request_id: str | None = None) -> dict[str, Any]:
        """Suspend a live installation. The row survives; the product stops serving."""
        return self._transition(
            workspace_id, installation_id, actor, request_id,
            from_state="ENABLED", to_state="SUSPENDED",
            event="PRODUCT_SUSPENDED", invalid="Installation is already suspended",
            stamp="suspended_at",
        )

    def resume(self, workspace_id: str, installation_id: str, actor: str,
               request_id: str | None = None) -> dict[str, Any]:
        """Return a suspended installation to service. Audited, like suspension."""
        return self._transition(
            workspace_id, installation_id, actor, request_id,
            from_state="SUSPENDED", to_state="ENABLED",
            event="PRODUCT_RESUMED", invalid="Installation is not suspended",
            stamp="resumed_at",
        )

    def _transition(self, workspace_id: str, installation_id: str, actor: str,
                    request_id: str | None, *, from_state: str, to_state: str,
                    event: str, invalid: str, stamp: str) -> dict[str, Any]:
        """Move one installation between two named states, or refuse.

        A revoked installation is history and is concealed with the same 404 a
        nonexistent one returns, so revocation is terminal from the caller's
        point of view; re-installation is a new audited row.
        """
        with self._db() as conn:
            lock_active_workspace(conn, workspace_id)
            require_workspace_admin(workspace_membership_role(conn, workspace_id, actor))
            row = conn.execute(
                """SELECT * FROM platform_product_installations
                   WHERE id=? AND workspace_id=? AND state IN ('ENABLED','SUSPENDED')""",
                (installation_id, workspace_id),
            ).fetchone()
            if not row:
                raise InstallationNotFound("Product installation not found")
            if row["state"] != from_state:
                raise InstallationConflict(invalid)
            now = _now()
            changed = conn.execute(
                """UPDATE platform_product_installations
                   SET state=?,updated_at=?,version=version+1
                   WHERE id=? AND workspace_id=? AND state=?""",
                (to_state, now, installation_id, workspace_id, from_state),
            )
            if changed.rowcount != 1:
                raise InstallationConflict("Installation changed concurrently; reload and retry")
            record_audit_event(
                conn, workspace_id, actor, event, installation_id,
                {"product_id": row["product_id"], "contract_version": row["contract_version"],
                 "previous_state": row["state"]},
                request_id,
            )
        return {"id": installation_id, "workspace_id": workspace_id,
                "product_id": row["product_id"], "state": to_state, stamp: now}

    def revoke(self, workspace_id: str, installation_id: str, actor: str,
               request_id: str | None = None) -> dict[str, Any]:
        """Revoke an installation immediately. The next read fails closed."""
        with self._db() as conn:
            lock_active_workspace(conn, workspace_id)
            require_workspace_admin(workspace_membership_role(conn, workspace_id, actor))
            row = conn.execute(
                """SELECT * FROM platform_product_installations
                   WHERE id=? AND workspace_id=? AND state IN ('ENABLED','SUSPENDED')""",
                (installation_id, workspace_id),
            ).fetchone()
            if not row:
                raise InstallationNotFound("Product installation not found")
            now = _now()
            changed = conn.execute(
                """UPDATE platform_product_installations
                   SET state='REVOKED',updated_at=?,version=version+1
                   WHERE id=? AND workspace_id=? AND state IN ('ENABLED','SUSPENDED')""",
                (now, installation_id, workspace_id),
            )
            if changed.rowcount != 1:
                raise InstallationConflict("Installation changed concurrently; reload and retry")
            record_audit_event(
                conn, workspace_id, actor, "PRODUCT_REVOKED", installation_id,
                {"product_id": row["product_id"], "contract_version": row["contract_version"],
                 "previous_state": row["state"]},
                request_id,
            )
        return {"id": installation_id, "workspace_id": workspace_id,
                "product_id": row["product_id"], "state": "REVOKED", "revoked_at": now}


_REGISTRY = ProductRegistry()


def get_product_registry() -> ProductRegistry:
    return _REGISTRY


__all__ = [
    "CONTRACT_VERSION", "PlatformProduct", "ProductInstallation", "ProductRegistry",
    "ProductNotRegistered", "ContractVersionUnsupported", "InstallationNotFound",
    "InstallationConflict", "InstallationSuspended", "get_product_registry",
]
