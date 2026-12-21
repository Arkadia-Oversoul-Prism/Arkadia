"""D3 — HTTP surface for the authorization capability.

A thin layer over ``weaver.authorization_service``: authentication, the `Govern`
decision check, and refusal-code → HTTP status. All authority logic lives in the
service; this module decides nothing.

Two properties are enforced here rather than trusted:

  * ``subject`` is the authenticated ``uid``. A body field named ``subject``,
    ``actor``, ``origin``, ``scope``, ``spec_hash`` or ``base_sha`` is ignored —
    those are derived server-side (see ``weaver.authorization_service``).
  * deciding requires `Govern` authority, checked through the same function the
    existing approval gate uses (``api.approval_routes.has_govern_authority``),
    so there is one notion of who may decide a governance act.
"""
from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException, Request

from api.approval_routes import has_govern_authority
from api.auth import require_auth
from weaver import authorization_service as service

logger = logging.getLogger("arkadia")

router = APIRouter()

_STATUS = {
    "APPROVAL_REQUEST_INVALID": 400,
    "APPROVAL_REPOSITORY_NOT_DECLARED": 400,
    "APPROVAL_PROJECT_NOT_OWNED": 403,
    "AUTHORIZATION_DECISION_NOT_PERMITTED": 403,
    "APPROVAL_PROJECT_UNKNOWN": 404,
    "APPROVAL_NOT_FOUND": 404,
    "APPROVAL_ALREADY_DECIDED": 409,
    "APPROVAL_EXPIRED": 410,
}


def _refuse(err: service.ApprovalError) -> HTTPException:
    return HTTPException(
        status_code=_STATUS.get(err.code, 400),
        detail={"code": err.code, "message": err.message},
    )


def _require_govern(user: dict[str, Any]) -> None:
    if not has_govern_authority(user):
        raise HTTPException(
            status_code=403,
            detail={
                "code": "AUTHORIZATION_DECISION_NOT_PERMITTED",
                "message": (
                    "Engineering authorization requires the `Govern` permission "
                    "(Flamekeeper, or the sovereign access tier). Authentication "
                    "alone does not entitle a principal to authorize consequential "
                    "writes."
                ),
            },
        )


async def _body(request: Request) -> dict[str, Any]:
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON")
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Expected a JSON object")
    return body


@router.post("/api/weaver/approvals")
async def api_request_approval(request: Request, user: dict = Depends(require_auth)):
    """Present a specification for review. Mints nothing."""
    body = await _body(request)
    try:
        preview = service.request_approval(
            # Identity comes from authentication; a body field cannot override it.
            subject=user["uid"],
            project_ref=body.get("project_ref", ""),
            repository=body.get("repository", ""),
            session_ref=body.get("session_ref", ""),
            objective=body.get("objective", ""),
            allowed_paths=body.get("allowed_paths") or [],
            required_tests=body.get("required_tests") or [],
            forbidden_paths=body.get("forbidden_paths") or [],
            non_goals=body.get("non_goals") or [],
            publication_required=bool(body.get("publication_required", False)),
            ttl_seconds=body.get("ttl_seconds"),
        )
    except service.ApprovalError as err:
        raise _refuse(err) from None
    logger.info(
        "[AUTHORIZATION] preview %s for project=%s repo=%s subject=%s",
        preview["request_id"], preview["project_ref"], preview["repository"], user["uid"],
    )
    return preview


@router.get("/api/weaver/approvals")
async def api_list_approvals(user: dict = Depends(require_auth)):
    """The caller's requests. A `Govern` principal sees every request, because a
    reviewer must be able to see what it is entitled to decide."""
    items = service.list_requests(
        subject=user["uid"], include_all=has_govern_authority(user)
    )
    return {"approvals": items}


@router.get("/api/weaver/approvals/{request_id}")
async def api_get_approval(request_id: str, user: dict = Depends(require_auth)):
    try:
        return service.get_request(
            request_id, subject=user["uid"], include_all=has_govern_authority(user)
        )
    except service.ApprovalError as err:
        raise _refuse(err) from None


@router.post("/api/weaver/approvals/{request_id}/approve")
async def api_approve(
    request_id: str,
    payload: dict[str, Any] | None = Body(default=None),
    user: dict = Depends(require_auth),
):
    """Mint the authorization from the stored request. Does not execute.

    ``artifact`` is the exact proposal the human is deciding on (D12). Approving
    without one is recorded, but authorizes no execution — the execution gate
    refuses an approval that binds nothing. The reviewer identity is the verified
    principal, never a client-supplied name.
    """
    _require_govern(user)
    artifact = (payload or {}).get("artifact")
    # The identity is minted here, from the verified principal, and is bound to
    # this request. Nothing in the body can name the reviewer: a client-supplied
    # "reviewed_by" or "reviewer" is not read at all.
    reviewer = service.ReviewerIdentity.from_authenticated_request(
        user["uid"], request_id, govern=True
    )
    try:
        decision = service.approve(
            request_id,
            decider=user["uid"],
            artifact=artifact,
            reviewer=reviewer,
        )
    except service.ApprovalError as err:
        raise _refuse(err) from None
    logger.info(
        "[AUTHORIZATION] %s approved by %s -> %s",
        request_id, user["uid"], decision.authorization_id,
    )
    return {
        "request_id": decision.request_id,
        "state": decision.state,
        "authorization_id": decision.authorization_id,
        "subject": decision.subject,
        "decided_by": decision.decided_by,
        # Stated on every approval: recording authority is not performing the act.
        "executed": False,
    }


@router.post("/api/weaver/approvals/{request_id}/decline")
async def api_decline(request_id: str, user: dict = Depends(require_auth)):
    """Record a refusal. Mints nothing."""
    _require_govern(user)
    try:
        decision = service.decline(request_id, decider=user["uid"])
    except service.ApprovalError as err:
        raise _refuse(err) from None
    logger.info("[AUTHORIZATION] %s declined by %s", request_id, user["uid"])
    return {
        "request_id": decision.request_id,
        "state": decision.state,
        "authorization_id": None,
        "subject": decision.subject,
        "decided_by": decision.decided_by,
        "executed": False,
    }


__all__ = ["router"]
