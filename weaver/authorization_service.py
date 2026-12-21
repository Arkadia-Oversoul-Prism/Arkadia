"""D3 — the authorization capability.

The one place an engineering authorization is created for a human. It exists
because D1 established that a ``PassSpec`` *references* an authorization and D2
established that the thing authorized is the thing executed — but nothing could
produce such an authorization for a user. The only non-test callers of the
enterprise store's ``authority_event``/``authorize`` were a simulation and the
EDEN flow.

The shape is two-step, and the split is the point:

  * ``request_approval`` builds the spec and scope **server-side**, persists
    them, and grants nothing. This is the artifact a human reviews.
  * ``approve`` mints the authority event and authorization **from the stored
    record**. A client cannot submit a replacement spec at decision time,
    because no spec is accepted at decision time.

Nothing the browser sends can set ``subject``, ``origin``, ``actor``, ``scope``,
``spec_hash`` or ``base_sha``; those are derived here. ``origin="human"`` is
recorded because *this server* observed an authenticated principal decide — not
because a request claimed it.

That is a stronger statement than D1's writer-asserted field, and still not
attestation: it proves the server recorded a decision by the principal the
authentication layer named. It does not prove a human was present (G08–G11), and
in dev-mode ``require_auth`` accepts unverified tokens.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import time
import uuid
from dataclasses import dataclass
from typing import Any, Sequence

from weaver.enterprise_orchestration import EnterpriseOrchestrationStore
from weaver.execution_authorization import build_engineering_scope
from weaver.pass_spec import PassSpec, PassSpecError, current_head

#: Request states. ``DECIDING`` is an in-flight claim held while the authority
#: records are minted, so two concurrent approvals cannot both mint.
PENDING = "PENDING"
DECIDING = "DECIDING"
APPROVED = "APPROVED"
DECLINED = "DECLINED"
EXPIRED = "EXPIRED"
#: D12: execution consumes an authorization exactly once.
EXECUTING = "EXECUTING"
EXECUTED = "EXECUTED"
EXECUTION_FAILED = "EXECUTION_FAILED"

DEFAULT_TTL_SECONDS = 24 * 3600
MAX_TTL_SECONDS = 7 * 24 * 3600

#: Where a repository checkout lives. The path is derived from this root and the
#: repository identity — never taken from the request — so a caller cannot point
#: the server at an arbitrary directory.
CHECKOUT_ROOT_ENV = "WEAVER_CHECKOUT_ROOT"
DEFAULT_CHECKOUT_ROOT = os.path.join("data", "checkouts")


#: D12/F3: reviewer identity, and where it came from.
#:
#: A bare string is not evidence that a human reviewed anything. Callers must say
#: which surface established the identity, and the record keeps that distinction:
#: a seam used by a demonstration is recorded as a seam, never as human review.
#: Process-local. Never exported, never logged, never persisted: it exists only to
#: make "I am an authenticated reviewer" unforgeable from a string.
_REVIEW_KEY = secrets.token_bytes(32)


def _review_token(subject: str, request_id: str, source: str) -> str:
    message = f"{subject}\x00{request_id}\x00{source}".encode()
    return hmac.new(_REVIEW_KEY, message, hashlib.sha256).hexdigest()


@dataclass(frozen=True)
class ReviewerIdentity:
    """Who decided, on which surface, for which decision.

    A source *label* is not evidence: ``ReviewerIdentity(subject="x",
    source="govern_route")`` would let any library caller manufacture a human
    authorization from two strings. An identity that claims an authenticated
    origin must therefore carry a token minted by this process and bound to the
    request it decides, so it cannot be assembled by hand and cannot be carried
    over from a different decision.

    ``test_seam`` is deliberately exempt from the token — and is always recorded
    as a seam, never as human review.
    """

    subject: str
    source: str
    request_id: str = ""
    token: str = ""

    AUTHENTICATED = "authenticated_route"
    GOVERN = "govern_route"
    TEST_SEAM = "test_seam"
    _SOURCES = (AUTHENTICATED, GOVERN, TEST_SEAM)

    def __post_init__(self) -> None:
        if not str(self.subject or "").strip():
            raise ValueError("a reviewer identity needs a subject")
        if self.source not in self._SOURCES:
            raise ValueError(f"unknown reviewer source {self.source!r}")
        if self.source == self.TEST_SEAM:
            return
        if not self.request_id:
            raise ValueError(
                "an authenticated reviewer identity is bound to one decision; "
                "mint it with from_authenticated_request()"
            )
        expected = _review_token(self.subject, self.request_id, self.source)
        if not hmac.compare_digest(str(self.token or ""), expected):
            raise ValueError(
                "reviewer identity is not verifiable for this decision; a source "
                "label alone is not evidence of human review"
            )

    @classmethod
    def from_authenticated_request(
        cls, subject: str, request_id: str, *, govern: bool = False
    ) -> "ReviewerIdentity":
        """Mint for exactly one decision. Only a handler with a verified principal
        should call this."""
        subject = str(subject)
        request_id = str(request_id)
        source = cls.GOVERN if govern else cls.AUTHENTICATED
        return cls(subject=subject, source=source, request_id=request_id,
                   token=_review_token(subject, request_id, source))

    @classmethod
    def test_seam(cls, subject: str) -> "ReviewerIdentity":
        """A demonstration or test seam. Never evidence of independent human review."""
        return cls(subject=str(subject), source=cls.TEST_SEAM)

    @property
    def is_human_review(self) -> bool:
        return self.source in (self.AUTHENTICATED, self.GOVERN)


class ApprovalError(Exception):
    """A refusal, carrying a stable code the HTTP layer maps to a status."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class Decision:
    request_id: str
    state: str
    authorization_id: str | None
    subject: str
    decided_by: str


def checkout_path(owner: str, repo: str) -> str:
    """The server-side checkout for ``owner/repo``. Not client-controlled."""
    root = os.environ.get(CHECKOUT_ROOT_ENV) or DEFAULT_CHECKOUT_ROOT
    return os.path.realpath(os.path.join(root, owner, repo))


def _digest(spec: dict[str, Any], scope: dict[str, Any]) -> str:
    payload = json.dumps({"spec": spec, "scope": scope}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _text(value: Any) -> str:
    return str(value or "").strip()


def _load_project(project_ref: str) -> Any:
    from solspire.project_manager import get_project_manager

    try:
        return get_project_manager().load(project_ref)
    except (KeyError, ValueError):
        raise ApprovalError(
            "APPROVAL_PROJECT_UNKNOWN", f"project '{project_ref}' does not exist"
        ) from None


def _require_owned(project: Any, subject: str) -> None:
    """A project without a recorded owner cannot be authorized for anyone.

    Fail closed rather than assume: an unowned project has no principal whose
    work it is, so there is nobody for the authorization to belong to.
    """
    owner = _text(getattr(project, "owner_uid", None))
    if not owner:
        raise ApprovalError(
            "APPROVAL_PROJECT_NOT_OWNED",
            f"project '{getattr(project, 'id', '')}' has no recorded owner; "
            "an authorization needs a principal to belong to",
        )
    if owner != subject:
        raise ApprovalError(
            "APPROVAL_PROJECT_NOT_OWNED",
            f"project '{getattr(project, 'id', '')}' belongs to another principal",
        )


def _require_declared_repository(project_ref: str, repository: str) -> None:
    """The repository must already be declared on the project.

    ``repository_access`` is explicit that a declaration grants nothing — this
    check is that the work is about a repository the project actually names, not
    that the caller may write to it. Permission is the authorization's business.
    """
    from solspire.project_store import list_repositories

    wanted = repository.strip().lower()
    for row in list_repositories(project_ref):
        slug = f"{_text(row.get('owner'))}/{_text(row.get('repo'))}".lower()
        if slug == wanted:
            return
    raise ApprovalError(
        "APPROVAL_REPOSITORY_NOT_DECLARED",
        f"'{repository}' is not a repository declared on project '{project_ref}'",
    )


def _resolve_checkout(repository: str) -> str:
    owner, _, name = repository.partition("/")
    if not owner or not name:
        raise ApprovalError(
            "APPROVAL_REQUEST_INVALID", f"repository '{repository}' is not owner/name"
        )
    path = checkout_path(owner, name)
    if not os.path.isdir(path):
        raise ApprovalError(
            "APPROVAL_REQUEST_INVALID",
            f"no local checkout for '{repository}' at {path}; an authorization "
            "binds a checkout, so there is nothing to bind",
        )
    return path


def request_approval(
    *,
    subject: str,
    project_ref: str,
    repository: str,
    session_ref: str,
    objective: str,
    allowed_paths: Sequence[str],
    required_tests: Sequence[str] = (),
    forbidden_paths: Sequence[str] = (),
    non_goals: Sequence[str] = (),
    publication_required: bool = False,
    ttl_seconds: int | None = None,
    requires_checkout: bool = True,
    binding_ref: str | None = None,
    store: EnterpriseOrchestrationStore | None = None,
) -> dict[str, Any]:
    """Build and persist the artifact a human is asked to authorize.

    Mints nothing. The returned ``spec`` and ``scope`` are exactly what is
    stored; an approval later mints from the stored copy.
    """
    subject = _text(subject)
    project_ref = _text(project_ref)
    repository = _text(repository)
    session_ref = _text(session_ref)
    if not subject:
        raise ApprovalError("APPROVAL_REQUEST_INVALID", "a subject is required")
    for name, value in (
        ("project_ref", project_ref),
        ("repository", repository),
        ("session_ref", session_ref),
    ):
        if not value:
            raise ApprovalError("APPROVAL_REQUEST_INVALID", f"{name} is required")

    project = _load_project(project_ref)
    _require_owned(project, subject)
    _require_declared_repository(project_ref, repository)
    # A checkout binds a git operation to a tree. An operation that writes through
    # a provider API (a Contents-API publication) has no tree to bind, so it is
    # bound by repository + exact path instead. Requiring a checkout there would
    # refuse a legitimately authorizable operation.
    checkout = _resolve_checkout(repository) if requires_checkout else ""

    try:
        # Without a checkout the binding is the named reference (a branch),
        # which is what an API-side publication can actually be bound to.
        head = current_head(checkout) if checkout else _text(binding_ref)
        spec = PassSpec(
            pass_id=f"D3-{uuid.uuid4().hex[:12]}",
            objective=_text(objective),
            base_sha=str(head),
            allowed_paths=[_text(p) for p in allowed_paths if _text(p)],
            forbidden_paths=[_text(p) for p in forbidden_paths if _text(p)],
            required_tests=[_text(t) for t in required_tests if _text(t)],
            non_goals=[_text(n) for n in non_goals if _text(n)],
            publication_required=bool(publication_required),
            # Requesting publication *is* requesting a push, and the flag is part
            # of the spec a human reviews. A bare PassSpec still defaults to no
            # push (D12/F6); only an explicit request grants it here.
            push_allowed=bool(publication_required),
            project_ref=project_ref,
            repository=repository,
            session_ref=session_ref,
        )
        spec.validate_structure()
    except (PassSpecError, RuntimeError, OSError) as err:
        raise ApprovalError("APPROVAL_REQUEST_INVALID", str(err)) from None

    scope = build_engineering_scope(
        spec,
        project_ref=project_ref,
        repository=repository,
        session_ref=session_ref,
        checkout_ref=checkout,
    )
    spec_dict = spec.to_dict()
    digest = _digest(spec_dict, scope)

    ttl = DEFAULT_TTL_SECONDS if ttl_seconds is None else int(ttl_seconds)
    ttl = max(60, min(ttl, MAX_TTL_SECONDS))
    expires_at = time.time() + ttl

    store = store or EnterpriseOrchestrationStore()
    proposal = store.proposal(
        subject=subject,
        enterprise_id=project_ref,
        objective=spec.objective,
        rationale=f"Engineering execution requested for {repository}.",
        recommended_actions=["review the specification", "authorize or decline"],
        required_authority="human",
        tool_selections=list(scope.get("operations") or []),
    )
    row = store.approval_request(
        subject=subject,
        proposal_id=proposal.id,
        correlation_id=proposal.correlation_id,
        project_ref=project_ref,
        repository=repository,
        session_ref=session_ref,
        checkout_ref=checkout,
        spec=spec_dict,
        scope=scope,
        digest=digest,
        expires_at=expires_at,
    )
    return _present(row)


def _present(row: Any) -> dict[str, Any]:
    """The reviewable view of a stored request."""
    row = dict(row)  # sqlite3.Row has no .get(); PostgreSQL rows are already dicts
    return {
        "request_id": row["id"],
        "state": row["state"],
        "subject": row["subject"],
        "project_ref": row["project_ref"],
        "repository": row["repository"],
        "session_ref": row["session_ref"],
        "checkout_ref": row.get("checkout_ref"),
        "spec": json.loads(row["spec"]),
        "scope": json.loads(row["scope"]),
        "operations": (json.loads(row["scope"]) or {}).get("operations", []),
        "digest": row["digest"],
        "created_at": row.get("created_at"),
        "expires_at": row.get("expires_at"),
        "decided_at": row.get("decided_at"),
        "decided_by": row.get("decided_by"),
        "authorization_id": row.get("authorization_id"),
        "artifact": json.loads(row["artifact"]) if row.get("artifact") else None,
        "reviewed_by": row.get("reviewed_by"),
        "review_source": row.get("review_source"),
        "executed_at": row.get("executed_at"),
    }


def get_request(
    request_id: str,
    *,
    subject: str,
    include_all: bool = False,
    store: EnterpriseOrchestrationStore | None = None,
) -> dict[str, Any]:
    store = store or EnterpriseOrchestrationStore()
    row = store.approval_request_row(request_id)
    if not row:
        raise ApprovalError("APPROVAL_NOT_FOUND", f"approval request '{request_id}' not found")
    if not include_all and row["subject"] != subject:
        raise ApprovalError("APPROVAL_NOT_FOUND", f"approval request '{request_id}' not found")
    return _present(row)


def list_requests(
    *,
    subject: str,
    include_all: bool = False,
    store: EnterpriseOrchestrationStore | None = None,
) -> list[dict[str, Any]]:
    store = store or EnterpriseOrchestrationStore()
    rows = store.approval_requests(subject=None if include_all else subject)
    return [_present(row) for row in rows]


def _coerce_artifact(artifact: Any) -> tuple[dict[str, Any], str]:
    """Reduce an approvable artifact to ``(record, digest)``.

    Patch-shaped artifacts are bound and hashed file by file. A publication that
    is not a patch (a forge image, say) may present its own record, but it must
    still carry a digest: "the exact thing" is the invariant, not the shape.
    """
    from .applier import BoundPatch, bind_patch

    if isinstance(artifact, BoundPatch):
        return artifact.as_record(), artifact.digest
    if isinstance(artifact, dict):
        patch_shaped = bool(artifact.get("base_head_sha") or artifact.get("base_sha"))
        if patch_shaped and artifact.get("files"):
            bound = bind_patch(artifact)
            return bound.as_record(), bound.digest
        # An artifact that names its own digest is already exact; re-deriving it
        # would replace the thing the human decided on with something else.
        if str(artifact.get("digest") or "").strip():
            return dict(artifact), str(artifact["digest"])
        if artifact.get("files"):
            bound = bind_patch(artifact)
            return bound.as_record(), bound.digest
    raise ApprovalError(
        "APPROVAL_ARTIFACT_INVALID",
        "an approval must bind an artifact with a digest (a bound patch, or a "
        "record carrying 'digest'); a scope alone is not an artifact",
    )


def approve(
    request_id: str,
    *,
    decider: str,
    store: EnterpriseOrchestrationStore | None = None,
    artifact: Any | None = None,
    reviewer: ReviewerIdentity | None = None,
    review_source: str | None = None,
) -> Decision:
    """Mint the authority event and authorization from the *stored* request.

    A decision is a decision about an **artifact**. An approval that binds none is
    refused here, because a scope is not a reviewable thing and an authorization
    must not outlive the bytes it was granted for.

    The authority event's ``origin`` is *derived* from the reviewer identity, never
    asserted by the caller: ``human`` only when an identity minted by an
    authenticated handler says so. A bare string is recorded as
    ``caller_asserted``, which is honest evidence of nothing.
    """
    store = store or EnterpriseOrchestrationStore()
    stored = store.approval_request_row(request_id)
    if not stored:
        raise ApprovalError("APPROVAL_NOT_FOUND", f"approval request '{request_id}' not found")
    row = dict(stored)
    if row["state"] != PENDING:
        raise ApprovalError(
            "APPROVAL_ALREADY_DECIDED",
            f"approval request '{request_id}' is {row['state']}",
        )
    expires_at = row.get("expires_at")
    # `0.0` is a past instant, not "no expiry" — falsiness must not decide this.
    if expires_at is not None and time.time() > float(expires_at):
        store.claim_approval_request(request_id, decider=decider, state=EXPIRED)
        raise ApprovalError("APPROVAL_EXPIRED", f"approval request '{request_id}' has expired")

    if reviewer is not None:
        if str(reviewer.subject) != str(decider):
            raise ApprovalError(
                "REVIEWER_SUBJECT_MISMATCH",
                f"the identity is {reviewer.subject!r} but the decision names "
                f"{decider!r}; they must be the same principal",
            )
        source = reviewer.source
        human = reviewer.is_human_review
    else:
        source = str(review_source or "caller_asserted")
        human = False
    if human:
        origin, authentication_context = "human", "authenticated_subject"
    elif source == ReviewerIdentity.TEST_SEAM:
        origin, authentication_context = "seam", "labelled_seam"
    else:
        origin, authentication_context = "caller_asserted", "caller_asserted"

    # The artifact is validated *before* anything is claimed, so a refusal here
    # leaves the request decidable instead of minting an authorization it cannot
    # honour.
    if artifact is None:
        raise ApprovalError(
            "APPROVAL_ARTIFACT_REQUIRED",
            f"approval request '{request_id}' has no bound artifact to approve; "
            "bind the exact artifact first, because an approval authorizes that "
            "artifact, not a reusable scope",
        )
    record, digest = _coerce_artifact(artifact)
    spec_base = str((json.loads(row["spec"]) or {}).get("base_sha") or "").strip()
    record_base = str(record.get("base_sha") or record.get("base_head_sha") or "").strip()
    if spec_base and record_base and record_base != spec_base:
        raise ApprovalError(
            "ARTIFACT_BASE_MISMATCH",
            f"the artifact applies to {record_base}, the authorized scope to "
            f"{spec_base}; they are not the same tree",
        )

    # Claim before minting: two concurrent approvals must not both mint.
    if not store.claim_approval_request(request_id, decider=decider, state=DECIDING):
        raise ApprovalError(
            "APPROVAL_ALREADY_DECIDED", f"approval request '{request_id}' is being decided"
        )

    try:
        scope = json.loads(row["scope"])
        authority = store.authority_event(
            subject=row["subject"],
            actor=decider,
            authority_context=f"engineering execution for {row['repository']}",
            action="AUTHORIZE",
            previous_state=PENDING,
            new_state="AUTHORIZED",
            origin=origin,
            authentication_context=authentication_context,
            correlation_id=row["correlation_id"],
        )
        authorization = store.authorize(
            subject=row["subject"],
            proposal_id=row["proposal_id"],
            authority_event_id=authority.id,
            scope=scope,
            constraints={"merge": "human_only", "deployment": "not_authorized"},
            expires_at=row.get("expires_at"),
        )
    except Exception:
        # Leave the request decidable rather than stranded in DECIDING.
        store.finalize_approval_request(request_id, state=PENDING)
        raise

    store.finalize_approval_request(request_id, state=APPROVED, authorization_id=authorization.id)
    store.bind_approval_artifact(
        request_id,
        artifact=json.dumps(record, sort_keys=True),
        reviewed_by=decider,
        review_source=source,
    )
    return Decision(
        request_id=request_id,
        state=APPROVED,
        authorization_id=authorization.id,
        subject=row["subject"],
        decided_by=decider,
    )


def decline(
    request_id: str,
    *,
    decider: str,
    store: EnterpriseOrchestrationStore | None = None,
) -> Decision:
    """Record a refusal. Mints nothing."""
    store = store or EnterpriseOrchestrationStore()
    stored = store.approval_request_row(request_id)
    if not stored:
        raise ApprovalError("APPROVAL_NOT_FOUND", f"approval request '{request_id}' not found")
    row = dict(stored)
    if not store.claim_approval_request(request_id, decider=decider, state=DECLINED):
        current = store.approval_request_row(request_id)
        state = (current or {}).get("state", "unknown")
        raise ApprovalError(
            "APPROVAL_ALREADY_DECIDED", f"approval request '{request_id}' is {state}"
        )
    return Decision(
        request_id=request_id,
        state=DECLINED,
        authorization_id=None,
        subject=row["subject"],
        decided_by=decider,
    )


__all__ = [
    "ApprovalError",
    "Decision",
    "ReviewerIdentity",
    "EXECUTING",
    "EXECUTED",
    "EXECUTION_FAILED",
    "PENDING",
    "APPROVED",
    "DECLINED",
    "EXPIRED",
    "checkout_path",
    "request_approval",
    "approve",
    "decline",
    "get_request",
    "list_requests",
]
