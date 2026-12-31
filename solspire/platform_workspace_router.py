"""Versioned Arkadia platform workspace API.

Product membership, entitlements and domain authorization remain product-owned.
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from api.auth import require_auth
from solspire.organisation_workspace_manager import (
    WorkspaceConflict, WorkspaceError, WorkspaceForbidden, WorkspaceInvalid,
    WorkspaceNotFound, canonical_subject_ref, get_organisation_workspace_manager,
)
from solspire.platform_contract import PlatformContractRoute
from solspire.platform_project_entity import get_project_manager
from solspire.platform_production_entity import get_production_manager
from solspire.platform_product_registry import CONTRACT_VERSION, get_product_registry
from solspire.platform_idempotency import idempotent

@asynccontextmanager
async def _platform_lifespan(app):
    """Materialise platform tables before the composed application serves requests."""
    get_organisation_workspace_manager().ensure_schema()
    get_product_registry().ensure_schema()
    get_project_manager().ensure_schema()
    get_production_manager().ensure_schema()
    yield


router = APIRouter(
    prefix="/api/platform/v1",
    tags=["Arkadia Platform"],
    lifespan=_platform_lifespan,
    route_class=PlatformContractRoute,
)

def _manager():
    return get_organisation_workspace_manager()

def _raise(error: WorkspaceError) -> None:
    if isinstance(error, WorkspaceNotFound):
        raise HTTPException(status_code=404, detail={"code": error.code, "message": str(error)})
    if isinstance(error, WorkspaceForbidden):
        raise HTTPException(status_code=403, detail={"code": error.code, "message": str(error)})
    if isinstance(error, WorkspaceConflict):
        raise HTTPException(status_code=409, detail={"code": error.code, "message": str(error)})
    if isinstance(error, WorkspaceInvalid):
        raise HTTPException(status_code=422, detail={"code": error.code, "message": str(error)})
    raise HTTPException(status_code=400, detail={"code": error.code, "message": str(error)})

class CreateWorkspaceBody(BaseModel):
    display_name: str = Field(min_length=1, max_length=160)

class UpdateWorkspaceBody(BaseModel):
    display_name: str = Field(min_length=1, max_length=160)

class InviteBody(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    role: Literal["ADMIN", "MEMBER", "GUEST"]
    expires_in_seconds: int = Field(default=604800, ge=300, le=1209600)

class AcceptInvitationBody(BaseModel):
    token: str = Field(min_length=20, max_length=256)

class TransferOwnershipBody(BaseModel):
    target_membership_id: str = Field(min_length=1, max_length=64)

class InstallProductBody(BaseModel):
    """No workspace, organisation, role or subject field is accepted.

    ``extra="forbid"`` makes a client-supplied scope identifier a 422 rather
    than a silently ignored value: the path workspace is the only authority.
    """
    model_config = ConfigDict(extra="forbid")

    product_id: str = Field(min_length=1, max_length=64)
    contract_version: str = Field(default=CONTRACT_VERSION, min_length=1, max_length=8)

def _registry():
    return get_product_registry()

def _request_id(request: Request) -> str | None:
    value = request.headers.get("x-request-id", "").strip()
    return value[:128] or None

@router.get("/me")
def get_my_identity(response: Response, user: dict = Depends(require_auth)) -> dict:
    """Verified subject claims for the calling account.

    Section 5.1 requires one frozen canonical serialization. It is
    `canonical_subject_ref`, the same function the membership store keys on, so
    the reference returned here always resolves the caller's own workspaces.

    Authorization is deliberately absent: role, access level, entitlement and
    membership are authoritative elsewhere and are never asserted from a profile
    or token claim.
    """
    subject_ref = canonical_subject_ref(user.get("uid"))
    if not subject_ref:
        raise HTTPException(
            status_code=401,
            detail={"code": "subject_unresolved",
                    "message": "Authenticated subject has no canonical reference"},
        )
    response.headers["Cache-Control"] = "no-store"
    return {
        "subject": {
            "subject_ref": subject_ref,
            "provider": "firebase",
            "email": (user.get("email") or "").strip() or None,
            "email_verified": user.get("email_verified") is True,
        },
        "contract_version": CONTRACT_VERSION,
    }

@router.get("/me/workspaces")
def list_my_workspaces(user: dict = Depends(require_auth)) -> dict:
    """Read-only list; never provisions a workspace as a side effect."""
    try:
        items = _manager().list_for_subject(user["uid"])
        from solspire.workspace_manager import get_workspace_manager
        personal = get_workspace_manager().get_for_subject(user["uid"])
        if personal:
            items.insert(0, {
                "id": personal.id,
                "workspace_id": personal.id,
                "workspace_type": "PERSONAL",
                "display_name": personal.display_name,
                "lifecycle": personal.lifecycle.upper(),
                "created_at": personal.created_at,
                "updated_at": personal.updated_at,
                "membership": {"role": "OWNER", "status": "ACTIVE"},
            })
        return {"items": items, "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)

@router.post("/organisation-workspaces", status_code=201)
@idempotent
def create_organisation_workspace(
    body: CreateWorkspaceBody,
    request: Request,
    user: dict = Depends(require_auth),
) -> dict:
    try:
        workspace = _manager().create(user["uid"], body.display_name, _request_id(request))
        return {"workspace": workspace.to_dict(),
                "membership": {"role": "OWNER", "status": "ACTIVE"},
                "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)

@router.get("/organisation-workspaces/{workspace_id}")
def get_organisation_workspace(
    workspace_id: str,
    user: dict = Depends(require_auth),
) -> dict:
    try:
        return {"workspace": _manager().get_for_subject(workspace_id, user["uid"]),
                "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)

@router.patch("/organisation-workspaces/{workspace_id}")
@idempotent
def update_organisation_workspace(
    workspace_id: str,
    body: UpdateWorkspaceBody,
    request: Request,
    expected_version: int = Header(..., alias="If-Match"),
    user: dict = Depends(require_auth),
) -> dict:
    try:
        workspace = _manager().update_display_name(
            workspace_id, user["uid"], body.display_name, expected_version, _request_id(request)
        )
        return {"workspace": workspace.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)

@router.get("/organisation-workspaces/{workspace_id}/audit")
def get_workspace_audit_trail(
    workspace_id: str,
    response: Response,
    limit: int = Query(default=50, ge=1, le=200),
    before_seq: int | None = Query(default=None, ge=1),
    event_type: str | None = Query(default=None, max_length=64),
    user: dict = Depends(require_auth),
) -> dict:
    """The workspace's audit trail, newest first, with a tamper-evident chain.

    Administrative read: the records name other members and their changes, so
    only OWNER and ADMIN reach it. ``before_seq`` is a sequence cursor, not an
    offset, so a concurrent append cannot make a client skip an event.
    """
    try:
        page = _manager().audit_trail(
            workspace_id, user["uid"], limit=limit, before_seq=before_seq,
            event_type=event_type,
        )
        response.headers["Cache-Control"] = "no-store"
        return {**page, "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)

@router.get("/organisation-workspaces/{workspace_id}/audit/verification")
def get_workspace_audit_verification(
    workspace_id: str,
    response: Response,
    user: dict = Depends(require_auth),
) -> dict:
    """Integrity verdict for the audit chain: ``INTACT``, ``BROKEN`` or ``EMPTY``.

    A break names its sequence and reason rather than returning a bare boolean,
    because "the trail was edited" and "an entry was deleted" require different
    operator responses.
    """
    try:
        verdict = _manager().audit_verification(workspace_id, user["uid"])
        response.headers["Cache-Control"] = "no-store"
        return {**verdict, "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)

@router.get("/organisation-workspaces/{workspace_id}/members")
def list_workspace_members(
    workspace_id: str,
    user: dict = Depends(require_auth),
) -> dict:
    try:
        return {"items": _manager().list_members(workspace_id, user["uid"]),
                "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)

@router.post("/organisation-workspaces/{workspace_id}/invitations", status_code=201)
@idempotent
def create_workspace_invitation(
    workspace_id: str,
    body: InviteBody,
    request: Request,
    user: dict = Depends(require_auth),
) -> dict:
    try:
        invitation = _manager().invite(
            workspace_id, user["uid"], body.email, body.role,
            _request_id(request), body.expires_in_seconds,
        )
        # One-time secret: show only to the authorized inviter at creation.
        # The platform has no configured delivery provider in this slice.
        return {"invitation": invitation, "delivery": "MANUAL_SECURE_HANDOFF_REQUIRED",
                "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)

@router.post("/organisation-workspaces/{workspace_id}/invitations/{invitation_id}/revoke")
@idempotent
def revoke_workspace_invitation(
    workspace_id: str,
    invitation_id: str,
    request: Request,
    user: dict = Depends(require_auth),
) -> dict:
    try:
        _manager().revoke_invitation(
            workspace_id, invitation_id, user["uid"], _request_id(request)
        )
        return {"ok": True, "status": "REVOKED", "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)

@router.post("/invitations/{invitation_id}/accept")
@idempotent
def accept_workspace_invitation(
    invitation_id: str,
    body: AcceptInvitationBody,
    request: Request,
    user: dict = Depends(require_auth),
) -> dict:
    try:
        membership = _manager().accept_invitation(
            invitation_id, body.token, user["uid"], user.get("email"),
            bool(user.get("email_verified")), _request_id(request),
        )
        return {"membership": membership.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)

@router.post("/organisation-workspaces/{workspace_id}/members/{membership_id}/suspend")
@idempotent
def suspend_workspace_member(
    workspace_id: str,
    membership_id: str,
    request: Request,
    user: dict = Depends(require_auth),
) -> dict:
    try:
        _manager().change_membership_status(
            workspace_id, membership_id, user["uid"], "SUSPENDED", _request_id(request)
        )
        return {"ok": True, "status": "SUSPENDED", "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)

@router.post("/organisation-workspaces/{workspace_id}/members/{membership_id}/revoke")
@idempotent
def revoke_workspace_member(
    workspace_id: str,
    membership_id: str,
    request: Request,
    user: dict = Depends(require_auth),
) -> dict:
    try:
        _manager().change_membership_status(
            workspace_id, membership_id, user["uid"], "REVOKED", _request_id(request)
        )
        return {"ok": True, "status": "REVOKED", "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)

@router.post("/organisation-workspaces/{workspace_id}/ownership-transfer")
@idempotent
def transfer_workspace_ownership(
    workspace_id: str,
    body: TransferOwnershipBody,
    request: Request,
    user: dict = Depends(require_auth),
) -> dict:
    try:
        transfer = _manager().transfer_ownership(
            workspace_id, user["uid"], body.target_membership_id, _request_id(request)
        )
        return {"transfer": transfer, "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)

@router.post("/ownership-transfers/{transfer_id}/accept")
@idempotent
def accept_workspace_ownership_transfer(
    transfer_id: str,
    request: Request,
    user: dict = Depends(require_auth),
) -> dict:
    try:
        _manager().accept_ownership_transfer(transfer_id, user["uid"], _request_id(request))
        return {"ok": True, "status": "TRANSFERRED", "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)

@router.post("/organisation-workspaces/{workspace_id}/restore")
@idempotent
def restore_organisation_workspace(
    workspace_id: str,
    request: Request,
    user: dict = Depends(require_auth),
) -> dict:
    try:
        _manager().restore_workspace(workspace_id, user["uid"], _request_id(request))
        return {"ok": True, "status": "ACTIVE", "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)

@router.post("/organisation-workspaces/{workspace_id}/suspend")
@idempotent
def suspend_organisation_workspace(
    workspace_id: str,
    request: Request,
    user: dict = Depends(require_auth),
) -> dict:
    try:
        _manager().suspend_workspace(workspace_id, user["uid"], _request_id(request))
        return {"ok": True, "status": "SUSPENDED", "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)

@router.get("/products")
def list_platform_products(user: dict = Depends(require_auth)) -> dict:
    """The published catalogue. Visibility is not entitlement or integration."""
    return {"items": _registry().catalogue(), "contract_version": CONTRACT_VERSION}

@router.get("/organisation-workspaces/{workspace_id}/product-installations")
def list_product_installations(
    workspace_id: str,
    user: dict = Depends(require_auth),
) -> dict:
    try:
        return {"items": _registry().list_installations(workspace_id, user["uid"]),
                "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)

@router.get("/organisation-workspaces/{workspace_id}/product-installations/{product_id}")
def get_product_installation(
    workspace_id: str,
    product_id: str,
    user: dict = Depends(require_auth),
) -> dict:
    """Installation state for one product, for an active member of the workspace.

    The path segment is the product identifier, not an installation id: an
    adapter asks "is product P installed for this workspace and this caller".
    """
    try:
        return {"installation": _registry().get_installation(workspace_id, product_id, user["uid"]),
                "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)

@router.post("/organisation-workspaces/{workspace_id}/product-installations", status_code=201)
@idempotent
def install_platform_product(
    workspace_id: str,
    body: InstallProductBody,
    request: Request,
    user: dict = Depends(require_auth),
) -> dict:
    try:
        installation = _registry().install(
            workspace_id, user["uid"], body.product_id, body.contract_version,
            _request_id(request),
        )
        return {"installation": installation, "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)

@router.post("/organisation-workspaces/{workspace_id}/product-installations/{installation_id}/revoke")
@idempotent
def revoke_platform_product(
    workspace_id: str,
    installation_id: str,
    request: Request,
    user: dict = Depends(require_auth),
) -> dict:
    try:
        revocation = _registry().revoke(
            workspace_id, installation_id, user["uid"], _request_id(request)
        )
        return {**revocation, "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)

@router.post("/organisation-workspaces/{workspace_id}/product-installations/{installation_id}/suspend")
@idempotent
def suspend_platform_product(
    workspace_id: str,
    installation_id: str,
    request: Request,
    user: dict = Depends(require_auth),
) -> dict:
    """Take an installation out of service without destroying its history."""
    try:
        suspension = _registry().suspend(
            workspace_id, installation_id, user["uid"], _request_id(request)
        )
        return {**suspension, "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)

@router.post("/organisation-workspaces/{workspace_id}/product-installations/{installation_id}/resume")
@idempotent
def resume_platform_product(
    workspace_id: str,
    installation_id: str,
    request: Request,
    user: dict = Depends(require_auth),
) -> dict:
    """Return a suspended installation to service."""
    try:
        resumed = _registry().resume(
            workspace_id, installation_id, user["uid"], _request_id(request)
        )
        return {**resumed, "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


# ---------------------------------------------------------------------------
# The universal Project entity
#
# Directive section D names ten universal entities. Project is the first of them
# beyond Organisation/Workspace/Person: the platform owns its identity and
# lifecycle, the product keeps the work. Routes are declared here rather than in
# a second router module because a nested ``include_router`` is not flattened
# into the composed application's route table by this FastAPI version, so a
# second module would publish nothing and would hide these operations from the
# derived anonymous-caller and idempotency gates.
# ---------------------------------------------------------------------------


class CreateProjectBody(BaseModel):
    display_name: str = Field(min_length=1, max_length=160)
    source_product: str | None = Field(default=None, max_length=80)
    external_ref: str | None = Field(default=None, max_length=200)


class UpdateProjectBody(BaseModel):
    display_name: str = Field(min_length=1, max_length=160)


def _projects():
    return get_project_manager()


@router.get("/organisation-workspaces/{workspace_id}/projects")
def list_projects(workspace_id: str, user: dict = Depends(require_auth)) -> dict:
    """Every project in the workspace, for any active member."""
    try:
        items = _projects().list_for_workspace(workspace_id, user["uid"])
        return {"items": items, "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post("/organisation-workspaces/{workspace_id}/projects", status_code=201)
@idempotent
def create_project(
    workspace_id: str,
    body: CreateProjectBody,
    request: Request,
    user: dict = Depends(require_auth),
) -> dict:
    """Create a project. Administrative, because it defines a work container."""
    try:
        project = _projects().create(
            workspace_id, user["uid"], body.display_name,
            source_product=body.source_product, external_ref=body.external_ref,
            request_id=_request_id(request),
        )
        return {"project": project.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.get("/organisation-workspaces/{workspace_id}/projects/{project_id}")
def get_project(workspace_id: str, project_id: str,
                user: dict = Depends(require_auth)) -> dict:
    try:
        project = _projects().get(workspace_id, project_id, user["uid"])
        return {"project": project, "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.patch("/organisation-workspaces/{workspace_id}/projects/{project_id}")
@idempotent
def rename_project(
    workspace_id: str,
    project_id: str,
    body: UpdateProjectBody,
    request: Request,
    expected_version: int = Header(..., alias="If-Match"),
    user: dict = Depends(require_auth),
) -> dict:
    try:
        project = _projects().rename(
            workspace_id, project_id, user["uid"], body.display_name,
            expected_version, _request_id(request),
        )
        return {"project": project.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post("/organisation-workspaces/{workspace_id}/projects/{project_id}/suspend")
@idempotent
def suspend_project(workspace_id: str, project_id: str, request: Request,
                    user: dict = Depends(require_auth)) -> dict:
    try:
        project = _projects().suspend(
            workspace_id, project_id, user["uid"], _request_id(request)
        )
        return {"project": project.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post("/organisation-workspaces/{workspace_id}/projects/{project_id}/restore")
@idempotent
def restore_project(workspace_id: str, project_id: str, request: Request,
                    user: dict = Depends(require_auth)) -> dict:
    try:
        project = _projects().restore(
            workspace_id, project_id, user["uid"], _request_id(request)
        )
        return {"project": project.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post("/organisation-workspaces/{workspace_id}/projects/{project_id}/archive")
@idempotent
def archive_project(workspace_id: str, project_id: str, request: Request,
                    user: dict = Depends(require_auth)) -> dict:
    """Terminal for normal use. Archiving is not deletion: references stay valid."""
    try:
        project = _projects().archive(
            workspace_id, project_id, user["uid"], _request_id(request)
        )
        return {"project": project.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


class CreateProductionBody(BaseModel):
    """A production names its own scope and, optionally, its parent project.

    ``extra="forbid"`` keeps a client-supplied workspace or subject from being
    silently ignored: the path workspace is the only authority, and a smuggled
    field is a 422 rather than a value the platform quietly drops.
    """
    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(min_length=1, max_length=160)
    project_id: str | None = Field(default=None, max_length=64)
    source_product: str | None = Field(default=None, max_length=80)
    external_ref: str | None = Field(default=None, max_length=200)


class UpdateProductionBody(BaseModel):
    display_name: str = Field(min_length=1, max_length=160)


def _productions():
    return get_production_manager()


@router.get("/organisation-workspaces/{workspace_id}/productions")
def list_productions(workspace_id: str, project_id: str | None = None,
                     user: dict = Depends(require_auth)) -> dict:
    """Every production in the workspace, for any active member.

    ``project_id`` narrows the read to one project's output, which is the shape a
    read-only adapter needs for "project and production discovery" (directive
    sections D.2 and D.3).
    """
    try:
        items = _productions().list_for_workspace(
            workspace_id, user["uid"], project_id=project_id
        )
        return {"items": items, "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post("/organisation-workspaces/{workspace_id}/productions", status_code=201)
@idempotent
def create_production(
    workspace_id: str,
    body: CreateProductionBody,
    request: Request,
    user: dict = Depends(require_auth),
) -> dict:
    """Create a production. Administrative, because it defines a unit of output."""
    try:
        production = _productions().create(
            workspace_id, user["uid"], body.display_name,
            project_id=body.project_id, source_product=body.source_product,
            external_ref=body.external_ref, request_id=_request_id(request),
        )
        return {"production": production.to_dict(),
                "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.get("/organisation-workspaces/{workspace_id}/productions/{production_id}")
def get_production(workspace_id: str, production_id: str,
                   user: dict = Depends(require_auth)) -> dict:
    try:
        production = _productions().get(workspace_id, production_id, user["uid"])
        return {"production": production, "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.patch("/organisation-workspaces/{workspace_id}/productions/{production_id}")
@idempotent
def rename_production(
    workspace_id: str,
    production_id: str,
    body: UpdateProductionBody,
    request: Request,
    expected_version: int = Header(..., alias="If-Match"),
    user: dict = Depends(require_auth),
) -> dict:
    try:
        production = _productions().rename(
            workspace_id, production_id, user["uid"], body.display_name,
            expected_version, _request_id(request),
        )
        return {"production": production.to_dict(),
                "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post("/organisation-workspaces/{workspace_id}/productions/{production_id}/suspend")
@idempotent
def suspend_production(workspace_id: str, production_id: str, request: Request,
                       user: dict = Depends(require_auth)) -> dict:
    try:
        production = _productions().suspend(
            workspace_id, production_id, user["uid"], _request_id(request)
        )
        return {"production": production.to_dict(),
                "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post("/organisation-workspaces/{workspace_id}/productions/{production_id}/resume")
@idempotent
def resume_production(workspace_id: str, production_id: str, request: Request,
                      user: dict = Depends(require_auth)) -> dict:
    try:
        production = _productions().resume(
            workspace_id, production_id, user["uid"], _request_id(request)
        )
        return {"production": production.to_dict(),
                "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post("/organisation-workspaces/{workspace_id}/productions/{production_id}/complete")
@idempotent
def complete_production(workspace_id: str, production_id: str, request: Request,
                        user: dict = Depends(require_auth)) -> dict:
    """Record the output as finished. A suspended production must be resumed first."""
    try:
        production = _productions().complete(
            workspace_id, production_id, user["uid"], _request_id(request)
        )
        return {"production": production.to_dict(),
                "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post("/organisation-workspaces/{workspace_id}/productions/{production_id}/archive")
@idempotent
def archive_production(workspace_id: str, production_id: str, request: Request,
                       user: dict = Depends(require_auth)) -> dict:
    """Terminal. Archiving is not deletion: references stay valid."""
    try:
        production = _productions().archive(
            workspace_id, production_id, user["uid"], _request_id(request)
        )
        return {"production": production.to_dict(),
                "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


__all__ = ["router"]
