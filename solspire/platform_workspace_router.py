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
from solspire.platform_asset_entity import get_asset_manager
from solspire.platform_deliverable_entity import get_deliverable_manager
from solspire.platform_entity_envelope import attach
from solspire.platform_organisation_entity import (
    NotAnOrganisation, organisation_from_workspace,
)
from solspire.platform_person_entity import get_person_manager
from solspire.platform_event_entity import get_event_manager
from solspire.platform_project_entity import get_project_manager
from solspire.platform_production_entity import get_production_manager
from solspire.platform_resource_entity import get_resource_manager
from solspire.platform_product_registry import CONTRACT_VERSION, get_product_registry
from solspire.platform_idempotency import idempotent
from solspire.platform_task_entity import get_task_manager

@asynccontextmanager
async def _platform_lifespan(app):
    """Materialise platform tables before the composed application serves requests."""
    get_organisation_workspace_manager().ensure_schema()
    get_product_registry().ensure_schema()
    get_project_manager().ensure_schema()
    get_task_manager().ensure_schema()
    get_production_manager().ensure_schema()
    get_deliverable_manager().ensure_schema()
    get_asset_manager().ensure_schema()
    get_resource_manager().ensure_schema()
    get_person_manager().ensure_schema()
    get_event_manager().ensure_schema()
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
            items.insert(0, attach(
                {
                    "id": personal.id,
                    "workspace_id": personal.id,
                    "workspace_type": "PERSONAL",
                    "display_name": personal.display_name,
                    "lifecycle": personal.lifecycle.upper(),
                    "created_at": personal.created_at,
                    "updated_at": personal.updated_at,
                    "membership": {"role": "OWNER", "status": "ACTIVE"},
                },
                "WORKSPACE",
                entity_id=personal.id, workspace_id=personal.id,
                lifecycle=personal.lifecycle.upper(),
                # The personal workspace predates the revision counter and is a
                # read-only projection here; an untracked revision is stated.
                revision=None,
                created_by=personal.canonical_subject_ref, source="PLATFORM",
            ))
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
    status: str = "ACTIVE",
    user: dict = Depends(require_auth),
) -> dict:
    """Administrative read. ``status`` defaults to ACTIVE; ``ALL`` lists every row.

    Suspension removes a member from the default listing, so without this filter
    an administrator could suspend someone and then be unable to name the
    membership needed to restore them.
    """
    try:
        return {"items": _manager().list_members(workspace_id, user["uid"], status),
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

@router.post("/organisation-workspaces/{workspace_id}/members/{membership_id}/restore")
@idempotent
def restore_workspace_member(
    workspace_id: str,
    membership_id: str,
    request: Request,
    user: dict = Depends(require_auth),
) -> dict:
    """The exit from SUSPENDED. Revocation stays terminal.

    Returns the restored membership rather than a bare status because the caller
    needs the advanced ``version`` for the next optimistic-concurrency write.
    """
    try:
        membership = _manager().restore_membership(
            workspace_id, membership_id, user["uid"], _request_id(request)
        )
        return {"membership": membership.to_dict(), "contract_version": CONTRACT_VERSION}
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


# ---------------------------------------------------------------------------
# The universal Organisation entity
#
# An organisation is stored as a workspace of class ORGANISATION (CONTRACT-02
# section 5.2) and has always been readable through /organisation-workspaces.
# Directive D.1 names Organisation as a universal entity of its own, so it is
# published here as a projection over that same row rather than as a second
# store: the entity module reads the payload the workspace surface returns, so
# the two views cannot disagree about identity, name, lifecycle or revision.
# Routes are declared in this module for the reason recorded at the Project
# section below - a nested ``include_router`` is not flattened into the composed
# route table by this FastAPI version.
# ---------------------------------------------------------------------------


class UpdateOrganisationBody(BaseModel):
    display_name: str = Field(min_length=1, max_length=160)


def _organisation(payload: dict) -> dict:
    """Project a workspace payload, refusing anything that is not an organisation."""
    try:
        return organisation_from_workspace(payload)
    except NotAnOrganisation as exc:
        # Unreachable through the manager, which only reads the organisation
        # table. It is a 500 rather than a silent relabel if that ever changes.
        raise HTTPException(
            status_code=500,
            detail={"code": "organisation_projection_failed", "message": str(exc)},
        )


@router.get("/organisations")
def list_organisations(user: dict = Depends(require_auth)) -> dict:
    """Every active organisation the caller is an active member of."""
    try:
        items = _manager().list_for_subject(user["uid"])
        return {"items": [_organisation(item) for item in items],
                "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.get("/organisations/{organisation_id}")
def get_organisation(organisation_id: str,
                     user: dict = Depends(require_auth)) -> dict:
    """One organisation. A non-member is refused exactly as an absent one."""
    try:
        payload = _manager().get_for_subject(organisation_id, user["uid"])
        return {"organisation": _organisation(payload),
                "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.patch("/organisations/{organisation_id}")
@idempotent
def rename_organisation(
    organisation_id: str,
    body: UpdateOrganisationBody,
    request: Request,
    expected_version: int = Header(..., alias="If-Match"),
    user: dict = Depends(require_auth),
) -> dict:
    """Rename through the audited workspace operation, then re-read the projection.

    Delegating rather than writing means the organisation surface inherits the
    existing authority rule (ADMIN or OWNER), the existing optimistic-concurrency
    check and the existing ``WORKSPACE_UPDATED`` audit event - one mutation, two
    views - instead of a second write path with its own rules.
    """
    try:
        _manager().update_display_name(
            organisation_id, user["uid"], body.display_name, expected_version,
            _request_id(request),
        )
        payload = _manager().get_for_subject(organisation_id, user["uid"])
        return {"organisation": _organisation(payload),
                "contract_version": CONTRACT_VERSION}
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


# ---------------------------------------------------------------------------
# The universal Task entity and its approval checkpoint
#
# Directive section D.1 items 12 and 13: *governed task execution* and *human
# approval checkpoints*. A task is the platform's unit of work; its completion is
# gated by a recorded approval that the requester cannot issue themselves. The
# product keeps the work itself - no footage, animal, harvest or cost is stored
# here.
# ---------------------------------------------------------------------------


class CreateTaskBody(BaseModel):
    """No workspace, lifecycle or subject field is accepted.

    ``extra="forbid"`` makes a smuggled ``lifecycle`` or ``workspace_id`` a 422
    rather than a silently ignored value: the path workspace is the only
    authority and every task starts ``OPEN``.
    """
    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(min_length=1, max_length=160)
    project_id: str | None = Field(default=None, max_length=64)
    assignee_ref: str | None = Field(default=None, max_length=320)
    source_product: str | None = Field(default=None, max_length=80)
    external_ref: str | None = Field(default=None, max_length=200)


class UpdateTaskBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, min_length=1, max_length=160)
    assignee_ref: str | None = Field(default=None, max_length=320)


class RequestApprovalBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note: str | None = Field(default=None, max_length=2000)


class DecideApprovalBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["APPROVED", "REJECTED"]
    rationale: str | None = Field(default=None, max_length=2000)


def _tasks():
    return get_task_manager()


@router.get("/organisation-workspaces/{workspace_id}/tasks")
def list_tasks(workspace_id: str, user: dict = Depends(require_auth)) -> dict:
    """Every task in the workspace, for any active member."""
    try:
        items = _tasks().list_for_workspace(workspace_id, user["uid"])
        return {"items": items, "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post("/organisation-workspaces/{workspace_id}/tasks", status_code=201)
@idempotent
def create_task(
    workspace_id: str,
    body: CreateTaskBody,
    request: Request,
    user: dict = Depends(require_auth),
) -> dict:
    """Create a task. Administrative, because it defines a unit of work."""
    try:
        task = _tasks().create(
            workspace_id, user["uid"], body.display_name,
            project_id=body.project_id, assignee_ref=body.assignee_ref,
            source_product=body.source_product, external_ref=body.external_ref,
            request_id=_request_id(request),
        )
        return {"task": task.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.get("/organisation-workspaces/{workspace_id}/tasks/{task_id}")
def get_task(workspace_id: str, task_id: str,
             user: dict = Depends(require_auth)) -> dict:
    try:
        task = _tasks().get(workspace_id, task_id, user["uid"])
        return {"task": task, "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.patch("/organisation-workspaces/{workspace_id}/tasks/{task_id}")
@idempotent
def update_task(
    workspace_id: str,
    task_id: str,
    body: UpdateTaskBody,
    request: Request,
    expected_version: int = Header(..., alias="If-Match"),
    user: dict = Depends(require_auth),
) -> dict:
    try:
        task = _tasks().rename(
            workspace_id, task_id, user["uid"], body.display_name,
            body.assignee_ref, expected_version, _request_id(request),
        )
        return {"task": task.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post("/organisation-workspaces/{workspace_id}/tasks/{task_id}/start")
@idempotent
def start_task(workspace_id: str, task_id: str, request: Request,
               user: dict = Depends(require_auth)) -> dict:
    try:
        task = _tasks().start(
            workspace_id, task_id, user["uid"], _request_id(request)
        )
        return {"task": task.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post("/organisation-workspaces/{workspace_id}/tasks/{task_id}/submit-for-review")
@idempotent
def submit_task_for_review(workspace_id: str, task_id: str, request: Request,
                           user: dict = Depends(require_auth)) -> dict:
    """Enter review. The stamp this sets is what a later approval must not predate."""
    try:
        task = _tasks().submit_for_review(
            workspace_id, task_id, user["uid"], _request_id(request)
        )
        return {"task": task.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post("/organisation-workspaces/{workspace_id}/tasks/{task_id}/cancel")
@idempotent
def cancel_task(workspace_id: str, task_id: str, request: Request,
                user: dict = Depends(require_auth)) -> dict:
    try:
        task = _tasks().cancel(
            workspace_id, task_id, user["uid"], _request_id(request)
        )
        return {"task": task.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post("/organisation-workspaces/{workspace_id}/tasks/{task_id}/complete")
@idempotent
def complete_task(workspace_id: str, task_id: str, request: Request,
                  user: dict = Depends(require_auth)) -> dict:
    """Finish a task. Refused without an approval the requester did not issue."""
    try:
        task = _tasks().complete(
            workspace_id, task_id, user["uid"], _request_id(request)
        )
        return {"task": task.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post(
    "/organisation-workspaces/{workspace_id}/tasks/{task_id}/approvals",
    status_code=201,
)
@idempotent
def request_task_approval(
    workspace_id: str,
    task_id: str,
    request: Request,
    body: RequestApprovalBody | None = None,
    user: dict = Depends(require_auth),
) -> dict:
    try:
        approval = _tasks().request_approval(
            workspace_id, task_id, user["uid"],
            note=(body.note if body else None), request_id=_request_id(request),
        )
        return {"approval": approval.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.get("/organisation-workspaces/{workspace_id}/tasks/{task_id}/approvals")
def list_task_approvals(workspace_id: str, task_id: str,
                        user: dict = Depends(require_auth)) -> dict:
    try:
        items = _tasks().list_approvals(workspace_id, task_id, user["uid"])
        return {"items": items, "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.get("/organisation-workspaces/{workspace_id}/approvals/{approval_id}")
def get_task_approval(workspace_id: str, approval_id: str,
                      user: dict = Depends(require_auth)) -> dict:
    try:
        approval = _tasks().get_approval(workspace_id, approval_id, user["uid"])
        return {"approval": approval, "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post(
    "/organisation-workspaces/{workspace_id}/approvals/{approval_id}/decision"
)
@idempotent
def decide_task_approval(
    workspace_id: str,
    approval_id: str,
    body: DecideApprovalBody,
    request: Request,
    user: dict = Depends(require_auth),
) -> dict:
    """Record the human decision. A requester cannot decide their own request."""
    try:
        approval = _tasks().decide(
            workspace_id, approval_id, user["uid"], body.decision,
            body.rationale, _request_id(request),
        )
        return {"approval": approval.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


# ---------------------------------------------------------------------------
# The universal Production entity
#
# Directive section D.1 names Production among the universal entities, and both
# read-only proof lists (D.2 item 5 and D.3 item 5) require "project and
# production discovery" before an integration can be accepted. The platform owns
# identity and lifecycle; the product keeps the output, so no footage, bird, fish
# or harvest weight is stored on these routes.
#
# Declared in this module rather than a second router for the same reason as the
# Project entity: a nested ``include_router`` is not flattened into the composed
# application's route table by this FastAPI version, so a second module would
# publish nothing and would hide these operations from the derived
# anonymous-caller and idempotency gates.
# ---------------------------------------------------------------------------


class CreateProductionBody(BaseModel):
    """No workspace, subject or lifecycle field is accepted.

    ``extra="forbid"`` makes a smuggled ``workspace_id`` or ``created_by`` a 422
    rather than a silently ignored value: the path workspace and the verified
    caller are the only authority.
    """
    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(min_length=1, max_length=160)
    project_id: str | None = Field(default=None, max_length=64)
    source_product: str | None = Field(default=None, max_length=80)
    external_ref: str | None = Field(default=None, max_length=200)


class UpdateProductionBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(min_length=1, max_length=160)


def _productions():
    return get_production_manager()


@router.get("/organisation-workspaces/{workspace_id}/productions")
def list_productions(workspace_id: str, project_id: str | None = Query(default=None),
                     user: dict = Depends(require_auth)) -> dict:
    """Every production in the workspace, for any active member."""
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
    """Create a production. Administrative, because it declares a unit of output."""
    try:
        production = _productions().create(
            workspace_id, user["uid"], body.display_name,
            project_id=body.project_id, source_product=body.source_product,
            external_ref=body.external_ref, request_id=_request_id(request),
        )
        return {"production": production.to_dict(), "contract_version": CONTRACT_VERSION}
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
        return {"production": production.to_dict(), "contract_version": CONTRACT_VERSION}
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
        return {"production": production.to_dict(), "contract_version": CONTRACT_VERSION}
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
        return {"production": production.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post("/organisation-workspaces/{workspace_id}/productions/{production_id}/complete")
@idempotent
def complete_production(workspace_id: str, production_id: str, request: Request,
                        user: dict = Depends(require_auth)) -> dict:
    """Record the output as finished. ``ACTIVE`` only, so a hold cannot be bypassed."""
    try:
        production = _productions().complete(
            workspace_id, production_id, user["uid"], _request_id(request)
        )
        return {"production": production.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post("/organisation-workspaces/{workspace_id}/productions/{production_id}/archive")
@idempotent
def archive_production(workspace_id: str, production_id: str, request: Request,
                       user: dict = Depends(require_auth)) -> dict:
    """Terminal for normal use. Archiving is not deletion: references stay valid."""
    try:
        production = _productions().archive(
            workspace_id, production_id, user["uid"], _request_id(request)
        )
        return {"production": production.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


# ---------------------------------------------------------------------------
# The universal Deliverable entity
#
# Directive section D.1 names Deliverable among the universal entities, and both
# read-only proof lists require it before an integration can be accepted (D.2 item 8
# "approval and deliverable visibility", D.3 item 8 "event and deliverable
# visibility"). The platform owns identity, lifecycle and the decision record; the
# product keeps the artifact, so no footage, bird, fish or harvest weight is stored
# on these routes.
#
# Declared in this module rather than a second router for the same reason as the
# Project and Production entities: a nested ``include_router`` is not flattened into
# the composed application's route table by this FastAPI version, so a second module
# would publish nothing and would hide these operations from the derived
# anonymous-caller and idempotency gates.
# ---------------------------------------------------------------------------


class CreateDeliverableBody(BaseModel):
    """No workspace, lifecycle, submitter or decider field is accepted.

    ``extra="forbid"`` makes a client-supplied scope or decision field a 422
    rather than a silently ignored value: the path workspace is the only
    authority, and who submitted or decided is derived from the verified subject.
    """
    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(min_length=1, max_length=160)
    project_id: str = Field(min_length=1, max_length=64)
    production_id: str | None = Field(default=None, max_length=64)
    source_product: str | None = Field(default=None, max_length=80)
    external_ref: str | None = Field(default=None, max_length=200)


class UpdateDeliverableBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(min_length=1, max_length=160)


class DecideDeliverableBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision_note: str | None = Field(default=None, max_length=1000)


class CreateAssetBody(BaseModel):
    """No workspace, lifecycle or custodian-assignment stamp is accepted.

    ``extra="forbid"`` makes a client-supplied scope or state field a 422 rather
    than a silently ignored value: the path workspace is the only authority, a new
    asset is ``ACTIVE`` by definition, and the assignment timestamp is derived.
    """
    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(min_length=1, max_length=160)
    asset_kind: str = Field(min_length=1, max_length=32)
    project_id: str | None = Field(default=None, max_length=64)
    custodian: str | None = Field(default=None, max_length=200)
    source_product: str | None = Field(default=None, max_length=80)
    external_ref: str | None = Field(default=None, max_length=200)


class UpdateAssetBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(min_length=1, max_length=160)


class AssignCustodianBody(BaseModel):
    """``null`` is the explicit "nobody is accountable" value, not an omission."""
    model_config = ConfigDict(extra="forbid")

    custodian: str | None = Field(default=None, max_length=200)


class RetireAssetBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    retirement_reason: str = Field(min_length=1, max_length=500)


class CreateResourceBody(BaseModel):
    """No workspace, lifecycle or depth field is accepted.

    ``extra="forbid"`` makes a client-supplied scope or state field a 422 rather
    than a silently ignored value: the path workspace is the only authority, a new
    scope is ``ACTIVE`` by definition, and its depth is derived from the parent it
    names.
    """
    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(min_length=1, max_length=160)
    resource_kind: str = Field(min_length=1, max_length=32)
    parent_resource_id: str | None = Field(default=None, max_length=64)
    source_product: str | None = Field(default=None, max_length=80)
    external_ref: str | None = Field(default=None, max_length=200)


class UpdateResourceBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(min_length=1, max_length=160)


class ReparentResourceBody(BaseModel):
    """``null`` is the explicit "move to the top level" value, not an omission."""
    model_config = ConfigDict(extra="forbid")

    parent_resource_id: str | None = Field(default=None, max_length=64)


class RetireResourceBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    retirement_reason: str = Field(min_length=1, max_length=500)


def _deliverables():
    return get_deliverable_manager()


@router.get("/organisation-workspaces/{workspace_id}/deliverables")
def list_deliverables(
    workspace_id: str,
    project_id: str | None = Query(default=None, max_length=64),
    production_id: str | None = Query(default=None, max_length=64),
    user: dict = Depends(require_auth),
) -> dict:
    """Every deliverable in the workspace, for any active member.

    This is the read the adapters' "approval and deliverable visibility" proof
    item consumes, so it is scoped by workspace and optionally narrowed by the
    parent it belongs to.
    """
    try:
        items = _deliverables().list_for_workspace(
            workspace_id, user["uid"], project_id=project_id,
            production_id=production_id,
        )
        return {"items": items, "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post("/organisation-workspaces/{workspace_id}/deliverables", status_code=201)
@idempotent
def create_deliverable(
    workspace_id: str,
    body: CreateDeliverableBody,
    request: Request,
    user: dict = Depends(require_auth),
) -> dict:
    """Declare a deliverable. Administrative, because it defines a unit of output."""
    try:
        deliverable = _deliverables().create(
            workspace_id, user["uid"], body.display_name, body.project_id,
            production_id=body.production_id,
            source_product=body.source_product, external_ref=body.external_ref,
            request_id=_request_id(request),
        )
        return {
            "deliverable": deliverable.to_dict(),
            "contract_version": CONTRACT_VERSION,
        }
    except WorkspaceError as exc:
        _raise(exc)


@router.get("/organisation-workspaces/{workspace_id}/deliverables/{deliverable_id}")
def get_deliverable(workspace_id: str, deliverable_id: str,
                    user: dict = Depends(require_auth)) -> dict:
    try:
        deliverable = _deliverables().get(workspace_id, deliverable_id, user["uid"])
        return {"deliverable": deliverable, "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.patch("/organisation-workspaces/{workspace_id}/deliverables/{deliverable_id}")
@idempotent
def rename_deliverable(
    workspace_id: str,
    deliverable_id: str,
    body: UpdateDeliverableBody,
    request: Request,
    expected_version: int = Header(..., alias="If-Match"),
    user: dict = Depends(require_auth),
) -> dict:
    try:
        deliverable = _deliverables().rename(
            workspace_id, deliverable_id, user["uid"], body.display_name,
            expected_version, _request_id(request),
        )
        return {
            "deliverable": deliverable.to_dict(),
            "contract_version": CONTRACT_VERSION,
        }
    except WorkspaceError as exc:
        _raise(exc)


@router.post(
    "/organisation-workspaces/{workspace_id}/deliverables/{deliverable_id}/submit"
)
@idempotent
def submit_deliverable(workspace_id: str, deliverable_id: str, request: Request,
                       user: dict = Depends(require_auth)) -> dict:
    """Hand an artifact over for acceptance. Any active member may submit."""
    try:
        deliverable = _deliverables().submit(
            workspace_id, deliverable_id, user["uid"], _request_id(request)
        )
        return {
            "deliverable": deliverable.to_dict(),
            "contract_version": CONTRACT_VERSION,
        }
    except WorkspaceError as exc:
        _raise(exc)


@router.post(
    "/organisation-workspaces/{workspace_id}/deliverables/{deliverable_id}/accept"
)
@idempotent
def accept_deliverable(
    workspace_id: str,
    deliverable_id: str,
    request: Request,
    body: DecideDeliverableBody | None = None,
    user: dict = Depends(require_auth),
) -> dict:
    """Record acceptance. Refused for the subject that submitted it."""
    try:
        deliverable = _deliverables().accept(
            workspace_id, deliverable_id, user["uid"],
            body.decision_note if body else None, _request_id(request),
        )
        return {
            "deliverable": deliverable.to_dict(),
            "contract_version": CONTRACT_VERSION,
        }
    except WorkspaceError as exc:
        _raise(exc)


@router.post(
    "/organisation-workspaces/{workspace_id}/deliverables/{deliverable_id}/reject"
)
@idempotent
def reject_deliverable(
    workspace_id: str,
    deliverable_id: str,
    request: Request,
    body: DecideDeliverableBody | None = None,
    user: dict = Depends(require_auth),
) -> dict:
    """Send a submitted deliverable back for rework."""
    try:
        deliverable = _deliverables().reject(
            workspace_id, deliverable_id, user["uid"],
            body.decision_note if body else None, _request_id(request),
        )
        return {
            "deliverable": deliverable.to_dict(),
            "contract_version": CONTRACT_VERSION,
        }
    except WorkspaceError as exc:
        _raise(exc)


@router.post(
    "/organisation-workspaces/{workspace_id}/deliverables/{deliverable_id}/supersede"
)
@idempotent
def supersede_deliverable(
    workspace_id: str,
    deliverable_id: str,
    request: Request,
    body: DecideDeliverableBody | None = None,
    user: dict = Depends(require_auth),
) -> dict:
    """Retire an accepted deliverable that a newer revision replaced."""
    try:
        deliverable = _deliverables().supersede(
            workspace_id, deliverable_id, user["uid"],
            body.decision_note if body else None, _request_id(request),
        )
        return {
            "deliverable": deliverable.to_dict(),
            "contract_version": CONTRACT_VERSION,
        }
    except WorkspaceError as exc:
        _raise(exc)


def _assets():
    return get_asset_manager()


@router.get("/organisation-workspaces/{workspace_id}/assets")
def list_assets(
    workspace_id: str,
    project_id: str | None = Query(default=None, max_length=64),
    lifecycle: str | None = Query(default=None, max_length=32),
    asset_kind: str | None = Query(default=None, max_length=32),
    custodian: str | None = Query(default=None, max_length=200),
    user: dict = Depends(require_auth),
) -> dict:
    """Every asset in the workspace, for any active member.

    This is the read the adapters' "asset and resource discovery" proof item
    (directive section D.3 item 6) consumes, so it is scoped by workspace and
    then optionally narrowed - including by custodian, because "what is this
    person accountable for" is the question an operations surface asks.
    """
    try:
        items = _assets().list_for_workspace(
            workspace_id, user["uid"], project_id=project_id,
            lifecycle=lifecycle, asset_kind=asset_kind, custodian=custodian,
        )
        return {"items": items, "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post("/organisation-workspaces/{workspace_id}/assets", status_code=201)
@idempotent
def create_asset(
    workspace_id: str,
    body: CreateAssetBody,
    request: Request,
    user: dict = Depends(require_auth),
) -> dict:
    """Register an asset. Administrative, because it records accountability."""
    try:
        asset = _assets().create(
            workspace_id, user["uid"], body.display_name, body.asset_kind,
            project_id=body.project_id, custodian=body.custodian,
            source_product=body.source_product, external_ref=body.external_ref,
            request_id=_request_id(request),
        )
        return {"asset": asset.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.get("/organisation-workspaces/{workspace_id}/assets/{asset_id}")
def get_asset(workspace_id: str, asset_id: str,
              user: dict = Depends(require_auth)) -> dict:
    try:
        asset = _assets().get(workspace_id, asset_id, user["uid"])
        return {"asset": asset, "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.patch("/organisation-workspaces/{workspace_id}/assets/{asset_id}")
@idempotent
def rename_asset(
    workspace_id: str,
    asset_id: str,
    body: UpdateAssetBody,
    request: Request,
    expected_version: int = Header(..., alias="If-Match"),
    user: dict = Depends(require_auth),
) -> dict:
    try:
        asset = _assets().rename(
            workspace_id, asset_id, user["uid"], body.display_name,
            expected_version, _request_id(request),
        )
        return {"asset": asset.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post(
    "/organisation-workspaces/{workspace_id}/assets/{asset_id}/custodian"
)
@idempotent
def assign_asset_custodian(
    workspace_id: str,
    asset_id: str,
    body: AssignCustodianBody,
    request: Request,
    expected_version: int = Header(..., alias="If-Match"),
    user: dict = Depends(require_auth),
) -> dict:
    """Set or clear who is accountable. The custodian must be an active member."""
    try:
        asset = _assets().assign_custodian(
            workspace_id, asset_id, user["uid"], body.custodian,
            expected_version, _request_id(request),
        )
        return {"asset": asset.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post("/organisation-workspaces/{workspace_id}/assets/{asset_id}/maintenance")
@idempotent
def enter_asset_maintenance(
    workspace_id: str,
    asset_id: str,
    request: Request,
    expected_version: int = Header(..., alias="If-Match"),
    user: dict = Depends(require_auth),
) -> dict:
    try:
        asset = _assets().enter_maintenance(
            workspace_id, asset_id, user["uid"], expected_version,
            _request_id(request),
        )
        return {"asset": asset.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post(
    "/organisation-workspaces/{workspace_id}/assets/{asset_id}/return-to-service"
)
@idempotent
def return_asset_to_service(
    workspace_id: str,
    asset_id: str,
    request: Request,
    expected_version: int = Header(..., alias="If-Match"),
    user: dict = Depends(require_auth),
) -> dict:
    try:
        asset = _assets().return_to_service(
            workspace_id, asset_id, user["uid"], expected_version,
            _request_id(request),
        )
        return {"asset": asset.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post("/organisation-workspaces/{workspace_id}/assets/{asset_id}/retire")
@idempotent
def retire_asset(
    workspace_id: str,
    asset_id: str,
    body: RetireAssetBody,
    request: Request,
    expected_version: int = Header(..., alias="If-Match"),
    user: dict = Depends(require_auth),
) -> dict:
    """Take an asset out of service. The reason is required and is audited."""
    try:
        asset = _assets().retire(
            workspace_id, asset_id, user["uid"], body.retirement_reason,
            expected_version, _request_id(request),
        )
        return {"asset": asset.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post("/organisation-workspaces/{workspace_id}/assets/{asset_id}/restore")
@idempotent
def restore_asset(
    workspace_id: str,
    asset_id: str,
    request: Request,
    expected_version: int = Header(..., alias="If-Match"),
    user: dict = Depends(require_auth),
) -> dict:
    try:
        asset = _assets().restore(
            workspace_id, asset_id, user["uid"], expected_version,
            _request_id(request),
        )
        return {"asset": asset.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post("/organisation-workspaces/{workspace_id}/assets/{asset_id}/archive")
@idempotent
def archive_asset(
    workspace_id: str,
    asset_id: str,
    request: Request,
    expected_version: int = Header(..., alias="If-Match"),
    user: dict = Depends(require_auth),
) -> dict:
    """Close the record. Terminal: no verb leaves ``ARCHIVED``."""
    try:
        asset = _assets().archive(
            workspace_id, asset_id, user["uid"], expected_version,
            _request_id(request),
        )
        return {"asset": asset.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


def _resources():
    return get_resource_manager()


@router.get("/organisation-workspaces/{workspace_id}/resources")
def list_resources(
    workspace_id: str,
    lifecycle: str | None = Query(default=None, max_length=32),
    resource_kind: str | None = Query(default=None, max_length=32),
    parent_resource_id: str | None = Query(default=None, max_length=64),
    roots_only: bool = Query(default=False),
    user: dict = Depends(require_auth),
) -> dict:
    """Every scope in the workspace, for any active member.

    This is the read the adapters' "asset and resource discovery" proof item
    (directive section D.3 item 6) consumes. ``roots_only`` is offered because a
    discovery surface renders the top-level operating scopes and then descends,
    while a reconciling product wants the flat list.
    """
    try:
        items = _resources().list_for_workspace(
            workspace_id, user["uid"], lifecycle=lifecycle,
            resource_kind=resource_kind,
            parent_resource_id=parent_resource_id, roots_only=roots_only,
        )
        return {"items": items, "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post("/organisation-workspaces/{workspace_id}/resources", status_code=201)
@idempotent
def create_resource(
    workspace_id: str,
    body: CreateResourceBody,
    request: Request,
    user: dict = Depends(require_auth),
) -> dict:
    """Declare a scope. Administrative, because it defines an operating container."""
    try:
        resource = _resources().create(
            workspace_id, user["uid"], body.display_name, body.resource_kind,
            parent_resource_id=body.parent_resource_id,
            source_product=body.source_product, external_ref=body.external_ref,
            request_id=_request_id(request),
        )
        return {"resource": resource.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.get("/organisation-workspaces/{workspace_id}/resources/{resource_id}")
def get_resource(workspace_id: str, resource_id: str,
                 user: dict = Depends(require_auth)) -> dict:
    try:
        resource = _resources().get(workspace_id, resource_id, user["uid"])
        return {"resource": resource, "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.patch("/organisation-workspaces/{workspace_id}/resources/{resource_id}")
@idempotent
def rename_resource(
    workspace_id: str,
    resource_id: str,
    body: UpdateResourceBody,
    request: Request,
    expected_version: int = Header(..., alias="If-Match"),
    user: dict = Depends(require_auth),
) -> dict:
    try:
        resource = _resources().rename(
            workspace_id, resource_id, user["uid"], body.display_name,
            expected_version, _request_id(request),
        )
        return {"resource": resource.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post(
    "/organisation-workspaces/{workspace_id}/resources/{resource_id}/parent"
)
@idempotent
def reparent_resource(
    workspace_id: str,
    resource_id: str,
    body: ReparentResourceBody,
    request: Request,
    expected_version: int = Header(..., alias="If-Match"),
    user: dict = Depends(require_auth),
) -> dict:
    """Move a scope. The one operation that could build a cycle, so it refuses one."""
    try:
        resource = _resources().reparent(
            workspace_id, resource_id, user["uid"], body.parent_resource_id,
            expected_version, _request_id(request),
        )
        return {"resource": resource.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post(
    "/organisation-workspaces/{workspace_id}/resources/{resource_id}/suspend"
)
@idempotent
def suspend_resource(
    workspace_id: str,
    resource_id: str,
    request: Request,
    expected_version: int = Header(..., alias="If-Match"),
    user: dict = Depends(require_auth),
) -> dict:
    try:
        resource = _resources().suspend(
            workspace_id, resource_id, user["uid"], expected_version,
            _request_id(request),
        )
        return {"resource": resource.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post(
    "/organisation-workspaces/{workspace_id}/resources/{resource_id}/resume"
)
@idempotent
def resume_resource(
    workspace_id: str,
    resource_id: str,
    request: Request,
    expected_version: int = Header(..., alias="If-Match"),
    user: dict = Depends(require_auth),
) -> dict:
    try:
        resource = _resources().resume(
            workspace_id, resource_id, user["uid"], expected_version,
            _request_id(request),
        )
        return {"resource": resource.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post(
    "/organisation-workspaces/{workspace_id}/resources/{resource_id}/retire"
)
@idempotent
def retire_resource(
    workspace_id: str,
    resource_id: str,
    body: RetireResourceBody,
    request: Request,
    expected_version: int = Header(..., alias="If-Match"),
    user: dict = Depends(require_auth),
) -> dict:
    """Take a scope out of service. Refused while a sub-scope is still open."""
    try:
        resource = _resources().retire(
            workspace_id, resource_id, user["uid"], body.retirement_reason,
            expected_version, _request_id(request),
        )
        return {"resource": resource.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post(
    "/organisation-workspaces/{workspace_id}/resources/{resource_id}/archive"
)
@idempotent
def archive_resource(
    workspace_id: str,
    resource_id: str,
    request: Request,
    expected_version: int = Header(..., alias="If-Match"),
    user: dict = Depends(require_auth),
) -> dict:
    """Close the record. Reachable from ``RETIRED`` only, and terminal."""
    try:
        resource = _resources().archive(
            workspace_id, resource_id, user["uid"], expected_version,
            _request_id(request),
        )
        return {"resource": resource.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


# ---------------------------------------------------------------------------
# The universal Person entity
#
# Directive section D.1 item 8 names Person among the eleven universal entities and
# it was the last of them with a live surface and no binding. Both read-only proof
# lists require it: D.2 item 3 / D.3 item 2 ("identity mapping") need a platform
# identity a product can map its own user onto, and D.2 items 7-8 / D.3 item 8
# ("approval and deliverable visibility") name an actor no entity published.
#
# The platform owns identity only. Role and status stay on the membership and are
# resolved there on every operation, so a person row grants nothing and
# deactivating one does not revoke access.
#
# Declared in this module rather than a second router for the same reason as the
# Project, Production and Deliverable entities: a nested ``include_router`` is not
# flattened into the composed application's route table by this FastAPI version, so
# a second module would publish nothing and would hide these operations from the
# derived anonymous-caller and idempotency gates.
# ---------------------------------------------------------------------------


class CreatePersonBody(BaseModel):
    """No lifecycle, role or authority field is accepted.

    ``extra="forbid"`` makes a client-supplied scope, lifecycle or role a 422
    rather than a silently ignored value: the path workspace is the only
    authority, and the subject is a verified token holder with a membership.
    """
    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(min_length=1, max_length=160)
    subject_ref: str | None = Field(default=None, max_length=200)
    source_product: str | None = Field(default=None, max_length=80)
    external_ref: str | None = Field(default=None, max_length=200)


class UpdatePersonBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, min_length=1, max_length=160)
    source_product: str | None = Field(default=None, max_length=80)
    external_ref: str | None = Field(default=None, max_length=200)


def _people():
    return get_person_manager()


@router.get("/organisation-workspaces/{workspace_id}/people")
def list_people(
    workspace_id: str,
    lifecycle: str | None = Query(default=None, max_length=16),
    user: dict = Depends(require_auth),
) -> dict:
    """The workspace roster. Administrative, mirroring the membership listing."""
    try:
        items = _people().list_for_workspace(workspace_id, user["uid"],
                                             lifecycle=lifecycle)
        return {"items": items, "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post("/organisation-workspaces/{workspace_id}/people", status_code=201)
@idempotent
def create_person(
    workspace_id: str,
    body: CreatePersonBody,
    request: Request,
    user: dict = Depends(require_auth),
) -> dict:
    """Mint an identity for a subject that already holds a membership here."""
    try:
        person = _people().create(
            workspace_id, user["uid"], body.display_name,
            subject_ref=body.subject_ref,
            source_product=body.source_product, external_ref=body.external_ref,
            request_id=_request_id(request),
        )
        return {"person": person.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.get("/organisation-workspaces/{workspace_id}/people/{person_id}")
def get_person(workspace_id: str, person_id: str,
               user: dict = Depends(require_auth)) -> dict:
    """Read one person: an administrator, or the subject the record names."""
    try:
        person = _people().get(workspace_id, person_id, user["uid"])
        return {"person": person, "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.patch("/organisation-workspaces/{workspace_id}/people/{person_id}")
@idempotent
def update_person(
    workspace_id: str,
    person_id: str,
    body: UpdatePersonBody,
    request: Request,
    expected_version: int = Header(..., alias="If-Match"),
    user: dict = Depends(require_auth),
) -> dict:
    """Rename a person, or declare which product record they are."""
    try:
        person = _people().update(
            workspace_id, person_id, user["uid"], expected_version,
            display_name=body.display_name,
            source_product=body.source_product, external_ref=body.external_ref,
            request_id=_request_id(request),
        )
        return {"person": person.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post(
    "/organisation-workspaces/{workspace_id}/people/{person_id}/deactivate"
)
@idempotent
def deactivate_person(workspace_id: str, person_id: str, request: Request,
                      user: dict = Depends(require_auth)) -> dict:
    """Withdraw an identity from operational use. Access is the membership's."""
    try:
        person = _people().deactivate(workspace_id, person_id, user["uid"],
                                      _request_id(request))
        return {"person": person.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post(
    "/organisation-workspaces/{workspace_id}/people/{person_id}/reactivate"
)
@idempotent
def reactivate_person(workspace_id: str, person_id: str, request: Request,
                      user: dict = Depends(require_auth)) -> dict:
    """Return a deactivated identity to use. The same row, not a second person."""
    try:
        person = _people().reactivate(workspace_id, person_id, user["uid"],
                                      _request_id(request))
        return {"person": person.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


# ---------------------------------------------------------------------------
# The universal Event entity
#
# Directive section D.1 names Event among the eleven universal entities, and it was
# the last one with no binding: ASSET, RESOURCE and PRODUCTION are carried by the
# entity-integration slice and PERSON by its own, but nothing published an EVENT
# envelope, so D.1 item 8 ("universal entity contracts") could not be satisfied.
# Section E item 9 ("governed cross-product visibility") also had no record to make
# visible.
#
# The platform owns identity, sequence and provenance; the product keeps the detail.
# An event is a *reference to something that happened*, not a copy of it, so the
# platform does not become a second copy of every product's operational data.
#
# Declared in this module rather than a second router for the same reason as the
# Project, Production and Deliverable entities: a nested ``include_router`` is not
# flattened into the composed application's route table by this FastAPI version, so
# a second module would publish nothing and would hide these operations from the
# derived anonymous-caller and idempotency gates.
# ---------------------------------------------------------------------------


class CreateEventBody(BaseModel):
    """No workspace, lifecycle, recorder or timestamp-of-record field is accepted.

    ``extra="forbid"`` makes a client-supplied scope or lifecycle field a 422
    rather than a silently ignored value: the path workspace is the only authority,
    and who recorded the event is derived from the verified subject.
    """
    model_config = ConfigDict(extra="forbid")

    event_type: str = Field(min_length=3, max_length=120)
    project_id: str | None = Field(default=None, max_length=64)
    production_id: str | None = Field(default=None, max_length=64)
    deliverable_id: str | None = Field(default=None, max_length=64)
    subject_ref: str | None = Field(default=None, max_length=200)
    occurred_at: float | None = Field(default=None)
    source_product: str | None = Field(default=None, max_length=80)
    external_ref: str | None = Field(default=None, max_length=200)


class SupersedeEventBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    superseded_by: str = Field(min_length=1, max_length=64)


def _events():
    return get_event_manager()


@router.get("/organisation-workspaces/{workspace_id}/events")
def list_events(
    workspace_id: str,
    project_id: str | None = Query(default=None, max_length=64),
    production_id: str | None = Query(default=None, max_length=64),
    deliverable_id: str | None = Query(default=None, max_length=64),
    user: dict = Depends(require_auth),
) -> dict:
    """Every recorded occurrence in the workspace, for any active member."""
    try:
        items = _events().list_for_workspace(
            workspace_id, user["uid"], project_id=project_id,
            production_id=production_id, deliverable_id=deliverable_id,
        )
        return {"items": items, "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post("/organisation-workspaces/{workspace_id}/events", status_code=201)
@idempotent
def record_event(
    workspace_id: str,
    body: CreateEventBody,
    request: Request,
    user: dict = Depends(require_auth),
) -> dict:
    """Record one occurrence.

    Recording is open to any active member rather than administrators only: an
    event asserts nothing about entitlement, it reports that something happened.
    """
    try:
        event = _events().create(
            workspace_id, user["uid"], body.event_type,
            project_id=body.project_id, production_id=body.production_id,
            deliverable_id=body.deliverable_id, subject_ref=body.subject_ref,
            occurred_at=body.occurred_at, source_product=body.source_product,
            external_ref=body.external_ref, request_id=_request_id(request),
        )
        return {"event": event.to_dict(), "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.get("/organisation-workspaces/{workspace_id}/events/{event_id}")
def get_event(workspace_id: str, event_id: str,
              user: dict = Depends(require_auth)) -> dict:
    try:
        event = _events().get(workspace_id, event_id, user["uid"])
        return {"event": event, "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


@router.post(
    "/organisation-workspaces/{workspace_id}/events/{event_id}/supersede"
)
@idempotent
def supersede_event(
    workspace_id: str,
    event_id: str,
    request: Request,
    body: SupersedeEventBody,
    user: dict = Depends(require_auth),
) -> dict:
    """Link a correction to the occurrence it corrects.

    The superseded row keeps every field it was recorded with: an event that can be
    rewritten is not provenance, so a correction is a new fact.
    """
    try:
        event = _events().supersede(
            workspace_id, event_id, body.superseded_by, user["uid"],
            _request_id(request),
        )
        return {"event": event, "contract_version": CONTRACT_VERSION}
    except WorkspaceError as exc:
        _raise(exc)


__all__ = ["router"]
