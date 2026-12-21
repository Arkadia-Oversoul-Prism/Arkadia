"""D6 — the transport from a project conversation to governed execution.

The chain this module implements, in order:

    conversation instruction
      → authenticated subject
      → project (owned by that subject)
      → repository (declared on the project)
      → persisted preview (a D3 approval request — nothing is authorized yet)
      → human authorization (the existing D3 approve route; not this module)
      → PassSpec carrying the authorization reference
      → K15 → K3 governed execution
      → evidence
      → branch + pull request

Two separations are load-bearing and are enforced here rather than described:

1. **Conversation consent is not authorization.** ``build_request`` persists a
   preview and mints nothing. ``execute_approved`` refuses any request that a
   human has not approved through the D3 route.

2. **The producer supplies a patch, never a spec.** The spec is rebuilt from the
   *stored* request plus the authorization reference, so a producer cannot widen
   the scope it is about to run in. If it tries, K15 refuses the content mismatch.

A produced patch is also not self-reviewing: ``execute_approved`` requires the
principal who reviewed it, so the readiness acknowledgement stays a human act.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Protocol

from solspire.github_publication import PublicationError, create_pull_request

#: The canonical capability rule lives in `weaver.publication` so that every path
#: which pushes consults one definition (D12/F6).
from weaver.publication import (
    PUBLICATION_CAPABILITY_ENV,
    publication_enabled as publication_capability,
)


def _patch_record(patch: Any) -> dict[str, Any]:
    """A dict view of a proposal, whether plain, bound or structured.

    D11 hands over an already-bound artifact: the frozen thing is what gets
    reviewed, so its record is read rather than re-derived.
    """
    if isinstance(patch, dict):
        return patch
    for attr in ("as_record", "to_dict"):
        if hasattr(patch, attr):
            return getattr(patch, attr)()
    return dict(patch)


def _assert_patch_within_authorized_scope(patch: Any, spec: dict[str, Any]) -> None:
    """The authorized paths are the boundary; name the offender, do not defer."""
    patch = _patch_record(patch)
    allowed = [str(p) for p in (spec.get("allowed_paths") or [])]
    for entry in patch.get("files") or []:
        path = str(entry.get("path") or "")
        if not any(path == a or path.startswith(a.rstrip("/") + "/") for a in allowed):
            raise ConversationExecutionError(
                "PATCH_OUTSIDE_AUTHORIZED_SCOPE",
                f"'{path}' is outside the authorized scope {allowed}",
            )


class ConversationExecutionError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass
class ProducedWork:
    """What a producer may contribute: a patch and its publication coordinates.

    Deliberately absent: ``pass_spec``, ``allowed_paths``, ``authorization_ref``.
    Those come from the authorization, not from the thing being authorized.
    """

    patch: dict[str, Any]
    head_branch: str
    base_branch: str = "main"
    title: str = ""
    body: str = ""
    test_evidence: dict[str, Any] = field(default_factory=dict)


class Producer(Protocol):
    def __call__(self, *, spec: dict[str, Any], repo_root: str, instruction: str) -> ProducedWork: ...


def build_request(
    *,
    subject: str,
    project_ref: str,
    repository: str,
    session_ref: str,
    instruction: str,
    allowed_paths: list[str],
    required_tests: list[str] | None = None,
    publication_required: bool = True,
    store: Any | None = None,
) -> dict[str, Any]:
    """Persist the preview a human will be asked to authorize.

    Ownership, the declared-repository check and the checkout binding all live in
    ``weaver.authorization_service.request_approval``; this function adds no
    authority of its own, so there is exactly one place where those rules exist.
    """
    from weaver import authorization_service as service

    instruction = str(instruction or "").strip()
    if not instruction:
        raise ConversationExecutionError(
            "INSTRUCTION_REQUIRED", "an engineering request needs an instruction"
        )
    if not allowed_paths:
        raise ConversationExecutionError(
            "SCOPE_REQUIRED",
            "an engineering request needs at least one allowed path; an unbounded "
            "scope is not a scope",
        )
    try:
        return service.request_approval(
            subject=subject,
            project_ref=project_ref,
            repository=repository,
            session_ref=session_ref,
            objective=instruction,
            allowed_paths=list(allowed_paths),
            required_tests=list(required_tests or ()),
            publication_required=bool(publication_required),
            store=store,
        )
    except service.ApprovalError as exc:
        raise ConversationExecutionError(exc.code, str(exc)) from None


def _authorized_spec(record: dict[str, Any]) -> dict[str, Any]:
    """The stored spec plus the references that identify its authorization."""
    authorization_ref = str(record.get("authorization_id") or "").strip()
    if not authorization_ref:
        raise ConversationExecutionError(
            "AUTHORIZATION_REQUIRED",
            f"approval request '{record.get('request_id')}' is {record.get('state')} "
            "but carries no authorization",
        )
    spec = dict(record.get("spec") or {})
    spec["authorization_ref"] = authorization_ref
    spec["subject_ref"] = record.get("subject")
    return spec


def execute_approved(
    *,
    subject: str,
    request_id: str,
    producer: Producer,
    instruction: str,
    reviewer: Any | None = None,
    reviewed_by: str | None = None,
    repo_root: str | None = None,
    store: Any | None = None,
    publisher: Callable[..., dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Run a human-approved request and publish its branch.

    ``reviewed_by`` is the principal who reviewed the *produced patch*. Without
    it the patch has not been reviewed by anyone, and the readiness
    acknowledgement would be fabricated by the system on the human's behalf.
    """
    from weaver import authorization_service as service
    from solspire.project_execution import build_patch_approval, pass_spec_hash, patch_content_hash
    from solspire.weaver_bridge import project_execute_governed
    from weaver.pass_spec import PassSpec

    # D12/F3: an identity is required, and a bare string is not one. The caller
    # must say which surface established it, so a seam can never be recorded as
    # human review.
    if reviewer is None:
        raise ConversationExecutionError(
            "REVIEWER_IDENTITY_REQUIRED",
            "execution needs a reviewer identity established by an authenticated "
            "surface (ReviewerIdentity); a bare name is not evidence that anyone "
            "reviewed the patch",
        )
    if getattr(reviewer, "source", None) not in {"authenticated_route", "govern_route", "test_seam"}:
        raise ConversationExecutionError(
            "REVIEWER_IDENTITY_INVALID", "the reviewer identity carries no known source"
        )

    from weaver.enterprise_orchestration import EnterpriseOrchestrationStore

    store = store or EnterpriseOrchestrationStore()
    try:
        record = service.get_request(request_id, subject=subject, store=store)
    except service.ApprovalError as exc:
        raise ConversationExecutionError(exc.code, str(exc)) from None

    # Conversation consent is not authorization: only an APPROVED request with a
    # minted authorization may proceed.
    if str(record.get("state") or "") in {"EXECUTING", "EXECUTED", "EXECUTION_FAILED"}:
        raise ConversationExecutionError(
            "AUTHORIZATION_ALREADY_CONSUMED",
            f"approval request '{request_id}' is {record.get('state')}; one "
            "authorization is one execution",
        )
    if str(record.get("state") or "") != "APPROVED":
        raise ConversationExecutionError(
            "AUTHORIZATION_REQUIRED",
            f"approval request '{request_id}' is {record.get('state')}; a human must "
            "approve it through the approval route before anything executes",
        )

    spec = _authorized_spec(record)

    # Two independent gates. Neither substitutes for the other, and each refusal
    # names the gate that failed (the convention set by the execution adapter).
    # Capability is checked *before* the work runs: a deployment that cannot
    # deliver a pull request must not mutate a checkout it cannot publish.
    if bool((record.get("spec") or {}).get("publication_required")) and not publication_capability():
        raise ConversationExecutionError(
            "CAPABILITY_REQUIRED",
            "this deployment is not configured to publish "
            f"({PUBLICATION_CAPABILITY_ENV} is not enabled); no authorization can "
            "substitute for the capability, and no work was started",
        )

    repository = str(record.get("repository") or "")
    project_ref = str(record.get("project_ref") or "")
    owner, _, name = repository.partition("/")
    if not owner or not name:
        raise ConversationExecutionError(
            "REPOSITORY_INVALID", f"'{repository}' is not owner/name"
        )

    if repo_root is None:
        from weaver.authorization_service import checkout_path

        repo_root = checkout_path(owner, name)

    # D12/F2: an approval must name the artifact it covers. A decision that binds
    # no artifact authorizes no execution.
    approved_artifact = record.get("artifact")
    if not approved_artifact:
        raise ConversationExecutionError(
            "ARTIFACT_REQUIRED",
            "this approval binds no artifact; bind the exact proposal and approve "
            "that artifact before execution — a scope is not a work item",
        )

    produced = producer(spec=spec, repo_root=str(repo_root), instruction=instruction)
    patch_record = _patch_record(produced.patch)
    _assert_patch_within_authorized_scope(patch_record, spec)

    from weaver.applier import bind_patch as _bind

    produced_bound = _bind(patch_record)
    approved_digest = str(approved_artifact.get("digest") or "")
    if produced_bound.digest != approved_digest:
        raise ConversationExecutionError(
            "ARTIFACT_MISMATCH",
            f"the produced artifact {produced_bound.digest[:16]} is not the approved "
            f"artifact {approved_digest[:16]}; execution runs exactly what was reviewed",
        )

    # D12/F2: consume the authorization exactly once. The claim is atomic, so a
    # concurrent second attempt cannot also leave APPROVED.
    if not store.claim_approval_request(
        request_id, decider=reviewer.subject, state=service.EXECUTING,
        expect=service.APPROVED,
    ):
        current = service.get_request(request_id, subject=subject, store=store)
        raise ConversationExecutionError(
            "AUTHORIZATION_ALREADY_CONSUMED",
            f"approval request '{request_id}' is {current.get('state')}; one "
            "authorization is one execution",
        )

    ps = dict(spec)
    ps["pass_spec_hash"] = pass_spec_hash(PassSpec.from_dict(record.get("spec") or {}))
    ps["bound_patch_id"] = patch_record.get("patch_id")
    ps["bound_patch_hash"] = patch_content_hash(patch_record)
    approval = build_patch_approval(patch_record, ps, readiness_acknowledged=True)

    try:
        outcome = project_execute_governed(
            {"id": project_ref},
            produced.patch,
            ps,
            approval,
            repo_root=str(repo_root),
            run_k3=True,
        )
    except Exception:
        store.mark_approval_executed(request_id, state=service.EXECUTION_FAILED)
        raise

    blocked = str(outcome.get("state") or "") != "K15_READY"
    # Terminal either way: the authorization has been spent.
    store.mark_approval_executed(
        request_id, state=service.EXECUTION_FAILED if blocked else service.EXECUTED
    )
    result: dict[str, Any] = {
        "request_id": request_id,
        "project_ref": project_ref,
        "repository": repository,
        "authorization_ref": spec["authorization_ref"],
        "reviewed_by": reviewer.subject,
        "review_source": reviewer.source,
        "artifact_digest": approved_digest,
        "state": outcome.get("state"),
        "pr_url": None,
        "evidence": {
            "execution": outcome.get("execution"),
            "verification": outcome.get("verification"),
            "test_evidence": produced.test_evidence,
            "publication": {"status": "NOT_ATTEMPTED"},
        },
    }
    if blocked:
        result["evidence"]["publication"] = {
            "status": "NOT_ATTEMPTED",
            "reason": "execution did not complete",
        }
        return result

    # D7 owns verification: `weaver.applier.verify_applied` runs inside
    # `run_authorized` before finalization, over every approved file, and reports
    # missing / altered / unexpected output. Re-comparing content here would be a
    # second, weaker definition of the same property. The publication checks below
    # are independent of it and stay.
    if not bool((record.get("spec") or {}).get("publication_required")):
        result["evidence"]["publication"] = {
            "status": "NOT_REQUIRED",
            "reason": "the authorized spec does not require publication",
        }
        return result

    try:
        published = (publisher or create_pull_request)(
            owner=owner,
            repo=name,
            head=produced.head_branch,
            base=produced.base_branch,
            title=produced.title or instruction[:120],
            body=produced.body,
            authorization_ref=spec["authorization_ref"],
        )
    except PublicationError as exc:
        # The work exists on a branch; no link is claimed for it.
        result["evidence"]["publication"] = {"status": "FAILED", "code": exc.code, "reason": str(exc)}
        return result

    result["pr_url"] = published.get("url")
    result["evidence"]["publication"] = {"status": "CREATED", **published}
    return result


__all__ = [
    "PUBLICATION_CAPABILITY_ENV",
    "ConversationExecutionError",
    "publication_capability",
    "ProducedWork",
    "Producer",
    "build_request",
    "execute_approved",
]
