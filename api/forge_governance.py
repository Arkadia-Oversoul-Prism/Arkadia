"""D4-1 — governed forge publication.

The forge writes a file into a GitHub repository with the **deployment token**, so
that token must not be a way around project authorization. Publication therefore
requires an authorization minted through the ordinary D3 chain, and this module
refuses anything the authorization does not name exactly:

* the project (``scope["project_ref"]``),
* the repository (``scope["repository"]``),
* the operation (``scope["operations"]`` contains ``push``),
* the exact file (``forge/<filename>`` in ``scope["allowed_paths"]``).

The approval is created with the existing ``POST /api/weaver/approvals`` route.
There is deliberately no forge-specific approval endpoint: a second way to obtain
authority is a second authority system.
"""

from __future__ import annotations

from typing import Any

#: A forge publication writes a file into the repository, which is a publication
#: operation. It reuses the derived operation vocabulary (``push``) rather than
#: inventing a parallel one: an operation name a caller can declare is an
#: operation name a caller can escalate.
OPERATION = "push"


class ForgePublicationError(Exception):
    """Publication refused. The message is safe to return to a caller."""


def forge_path(filename: str) -> str:
    """The single repository path a forge publication may write."""
    name = str(filename or "").strip()
    if not name or "/" in name or "\\" in name or name in {".", ".."}:
        raise ForgePublicationError(
            "a forge publication names one file, not a path"
        )
    return f"forge/{name}"


def resolve_forge_authorization(
    *,
    subject: str,
    project_ref: str,
    approval_request_id: str,
    filename: str,
    repository: str,
    store: Any | None = None,
) -> dict[str, Any]:
    """Resolve and verify the authorization a forge publication executes under.

    Raises :class:`ForgePublicationError` on any mismatch. Everything checked here
    is server-side: the caller supplies only identifiers, never a scope.
    """
    from weaver.authorization_service import ApprovalError, get_request
    from weaver.enterprise_orchestration import EnterpriseOrchestrationStore

    subject = str(subject or "").strip()
    if not subject:
        raise ForgePublicationError(
            "AUTHORIZATION_REQUIRED: publication is subject-scoped and this request "
            "carries no authenticated principal"
        )
    path = forge_path(filename)

    try:
        record = get_request(approval_request_id, subject=subject, store=store)
    except ApprovalError as exc:
        raise ForgePublicationError(str(exc)) from None

    if str(record.get("subject") or "") != subject:
        raise ForgePublicationError("AUTHORIZATION_SUBJECT_MISMATCH")
    if str(record.get("state") or "").upper() != "APPROVED":
        raise ForgePublicationError(
            f"AUTHORIZATION_NOT_APPROVED: request is {record.get('state')!r}"
        )
    authorization_id = str(record.get("authorization_id") or "")
    if not authorization_id:
        raise ForgePublicationError(
            "AUTHORIZATION_REQUIRED: the request was approved but minted no authorization"
        )

    resolved = store or EnterpriseOrchestrationStore()
    try:
        authorization = resolved.authorization(subject=subject, authorization_id=authorization_id)
    except Exception as exc:  # noqa: BLE001 - a lookup failure is a refusal
        raise ForgePublicationError(f"AUTHORIZATION_NOT_FOUND: {type(exc).__name__}") from None

    # The human approved the *persisted* artifact, so the record is the authority
    # for project, repository and paths; the minted authorization must agree with
    # it, and is cross-checked rather than trusted alone.
    if str(record.get("project_ref") or "") != str(project_ref or ""):
        raise ForgePublicationError("AUTHORIZATION_PROJECT_MISMATCH")
    if str(record.get("repository") or "") != str(repository or ""):
        raise ForgePublicationError("AUTHORIZATION_REPOSITORY_MISMATCH")
    if OPERATION not in (record.get("operations") or []):
        raise ForgePublicationError(
            f"AUTHORIZATION_OPERATION_NOT_GRANTED: {OPERATION} is not in the scope"
        )
    approved_paths = list((record.get("spec") or {}).get("allowed_paths") or [])
    if path not in approved_paths:
        raise ForgePublicationError(
            f"AUTHORIZATION_PATH_NOT_GRANTED: {path} is not in the approved spec"
        )

    scope = getattr(authorization, "scope", None) or {}
    if not isinstance(scope, dict):
        raise ForgePublicationError("AUTHORIZATION_SCOPE_INVALID")
    if str(scope.get("repository") or "") not in {"", str(repository or "")}:
        raise ForgePublicationError("AUTHORIZATION_SCOPE_DISAGREES_WITH_REQUEST")
    if OPERATION not in (scope.get("operations") or [OPERATION]):
        raise ForgePublicationError("AUTHORIZATION_SCOPE_DISAGREES_WITH_REQUEST")

    return {
        "authorization_id": authorization_id,
        "path": path,
        "filename": str(filename).strip(),
        "scope": scope,
    }


def record_publication(
    *,
    subject: str,
    authorization_id: str,
    path: str,
    url: str,
    repository: str,
    store: Any | None = None,
) -> str:
    """Record evidence of the mutation that actually happened."""
    from weaver.enterprise_orchestration import EnterpriseOrchestrationStore

    resolved = store or EnterpriseOrchestrationStore()
    record = resolved.evidence(
        subject=subject,
        evidence_type="FORGE_PUBLICATION",
        content_or_ref={"url": url, "path": path, "repository": repository},
        source_ref=f"forge:{authorization_id}:{path}",
    )
    return str(getattr(record, "id", "") or "")
