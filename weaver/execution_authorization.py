"""D1 — a PassSpec *references* a human authorization; it never is one.

    PREPARATION != PASSSPEC != K15 != K3

A PassSpec describes the intended execution. An independently recorded,
human-originated ``Authorization`` (an ``ew_authorizations`` row, produced by
``EnterpriseOrchestrationStore.authorize`` from a ``HumanAuthorityEvent``)
grants permission. This module is the boundary check K15 and K3 both call
before any mutation, so the reference cannot be bypassed by calling the
lower-level execution interface directly.

Resolution reuses the canonical primitives rather than reimplementing them:

  * ``EnterpriseOrchestrationStore.authorization`` resolves and subject-scopes
    the row (an authorization belonging to another subject is a lookup failure);
  * ``EnterpriseOrchestrationStore.authority_event_record`` establishes that the
    row descends from a human-originated authority event;
  * ``assert_dispatchable`` applies expiry, durable revocation and executive
    delegation re-read.

What this module adds is the *scope* comparison: the authorization must name
the project, repository, session, operations and exact spec content it covers,
and the execution must not exceed any of them.

This is deliberately not a second authority framework. It records nothing and
grants nothing; it only refuses.
"""
from __future__ import annotations

import subprocess
from dataclasses import dataclass
from typing import Any

from .authorization_revocation import assert_dispatchable
from .pass_spec import PassSpec, PassSpecError, spec_content_hash

#: Origins that may originate an engineering authorization. Anything else —
#: a model, an agent, a scheduler, a test harness — is refused.
HUMAN_ORIGINS: frozenset[str] = frozenset({"human"})

#: Scope keys an engineering authorization must carry. Absent keys are not
#: defaulted: an authorization that does not state its project, repository,
#: session, operations and bound spec content cannot constrain an execution.
REQUIRED_SCOPE_KEYS: tuple[str, ...] = (
    "project_ref",
    "repository",
    "session_ref",
    "operations",
    "spec_hash",
)

#: Operations a spec may require, in increasing consequence.
KNOWN_OPERATIONS: frozenset[str] = frozenset({"patch", "commit", "push"})


class ExecutionAuthorizationError(PassSpecError):
    """A governed execution was refused at the authorization boundary."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.detail = message


@dataclass(frozen=True)
class ExecutionContext:
    """Call-site context an execution claims to run under.

    Supplied by the caller that actually knows it (for example the SolSpire
    project adapter). Every value provided must match the authorization; a
    mismatch is a cross-project / cross-repository / cross-session attempt.
    """

    project_ref: str | None = None
    repository: str | None = None
    session_ref: str | None = None


def required_operations(spec: PassSpec) -> frozenset[str]:
    """The operations this spec would perform, derived — never declared.

    Deriving from the spec (rather than letting a caller state it) is what makes
    operation escalation detectable: a spec that enables push requires a `push`
    grant even if its author described the work as a patch.
    """
    ops = {"patch"}
    if spec.commit_required:
        ops.add("commit")
    if spec.push_allowed and spec.publication_required:
        ops.add("push")
    return frozenset(ops)


def build_engineering_scope(
    spec: PassSpec,
    *,
    project_ref: str,
    repository: str,
    session_ref: str,
    operations: list[str] | tuple[str, ...] | None = None,
) -> dict[str, Any]:
    """Shape the scope a human authorization must carry for this spec.

    Convenience for the *caller that records the human decision*: it does not
    create authority, it only describes the envelope. Operations default to what
    the spec needs; a human may grant more, never less.
    """
    return {
        "project_ref": str(project_ref),
        "repository": str(repository),
        "session_ref": str(session_ref),
        "operations": sorted(set(operations) if operations else required_operations(spec)),
        "spec_hash": spec_content_hash(spec),
    }


def _fail(code: str, message: str) -> None:
    raise ExecutionAuthorizationError(code, message)


def _scope_dict(authorization: Any) -> dict[str, Any]:
    scope = getattr(authorization, "scope", None)
    return scope if isinstance(scope, dict) else {}


def _text(value: Any) -> str:
    return str(value).strip() if value is not None else ""


def _checkout_repository(repo_root: str) -> str | None:
    """Resolve ``owner/name`` from the checkout's origin remote, if it is one.

    Returns None when there is no origin or it is not a hosted repository (a
    local path, for instance). Absence is not treated as a mismatch here:
    repository-to-checkout continuity is a separate concern from the
    authorization contract. A *resolvable* origin that disagrees is a refusal.
    """
    try:
        r = subprocess.run(
            ["git", "config", "--get", "remote.origin.url"],
            cwd=repo_root,
            capture_output=True,
            text=True,
            check=False,
        )
    except Exception:  # noqa: BLE001 - an unreadable checkout cannot be compared
        return None
    url = (r.stdout or "").strip()
    if r.returncode != 0 or not url:
        return None
    cleaned = url[:-4] if url.endswith(".git") else url
    if cleaned.startswith("git@"):
        host, _, path = cleaned.partition(":")
        parts = path.split("/")
    elif "://" in cleaned:
        parts = cleaned.split("://", 1)[1].split("/")
        parts = parts[1:] if parts else []
    else:
        return None
    if len(parts) < 2 or not parts[0] or not parts[1]:
        return None
    return f"{parts[0]}/{parts[1]}"


def validate_execution_authorization(
    spec: PassSpec,
    *,
    store: Any | None = None,
    revocations: Any | None = None,
    registry: Any | None = None,
    execution_context: ExecutionContext | None = None,
    repo_root: str = ".",
    now: float | None = None,
) -> Any:
    """Resolve and validate the spec's authorization. Returns the authorization.

    Raises ``ExecutionAuthorizationError`` on every failure path. There is no
    permissive mode: an execution that cannot prove its authorization is refused.
    """
    if spec is None:
        _fail("AUTHORIZATION_REQUIRED", "a PassSpec is required before authorization can be resolved")

    ref = _text(getattr(spec, "authorization_ref", None))
    if not ref:
        _fail(
            "AUTHORIZATION_REQUIRED",
            "PassSpec.authorization_ref is absent; a PassSpec describes execution and never authorizes it",
        )
    subject = _text(getattr(spec, "subject_ref", None))
    if not subject:
        _fail(
            "AUTHORIZATION_SUBJECT_REQUIRED",
            "PassSpec.subject_ref is absent; authorizations are subject-scoped and cannot be resolved without it",
        )

    if store is None:
        from .enterprise_orchestration import EnterpriseOrchestrationStore

        store = EnterpriseOrchestrationStore()

    try:
        authorization = store.authorization(subject=subject, authorization_id=ref)
    except Exception as exc:  # noqa: BLE001 - lookup failure is a refusal, never a pass
        _fail(
            "AUTHORIZATION_NOT_FOUND",
            f"no authorization '{ref}' for subject '{subject}' ({type(exc).__name__}: {exc})",
        )

    # Human origin: the authorization must descend from a human-originated
    # authority event. A row alone is not a decision.
    try:
        event = store.authority_event_record(
            authority_event_id=getattr(authorization, "authority_event_id", "")
        )
    except Exception as exc:  # noqa: BLE001
        _fail("AUTHORIZATION_LOOKUP_FAILED", f"authority event lookup failed: {exc}")
    if event is None:
        _fail(
            "AUTHORIZATION_NOT_HUMAN_ORIGIN",
            "authorization has no resolvable human authority event",
        )
    origin = _text(getattr(event, "origin", "")).lower()
    if origin not in HUMAN_ORIGINS:
        _fail(
            "AUTHORIZATION_NOT_HUMAN_ORIGIN",
            f"authority event origin '{origin or '<empty>'}' is not a human origin",
        )

    # Expiry, durable revocation, executive delegation re-read.
    try:
        assert_dispatchable(
            authorization=authorization, revocations=revocations, registry=registry, now=now
        )
    except Exception as exc:  # noqa: BLE001 - AuthorizationRevoked and friends
        _fail("AUTHORIZATION_NOT_DISPATCHABLE", str(exc))

    scope = _scope_dict(authorization)
    missing = [k for k in REQUIRED_SCOPE_KEYS if not _text(scope.get(k))]
    if missing:
        _fail(
            "AUTHORIZATION_SCOPE_INCOMPLETE",
            f"authorization '{ref}' does not declare {missing}; it cannot constrain an execution",
        )

    granted = {str(o).strip().lower() for o in (scope.get("operations") or []) if str(o).strip()}
    needed = required_operations(spec)
    escalated = sorted(needed - granted)
    if escalated:
        _fail(
            "AUTHORIZATION_OPERATION_ESCALATION",
            f"spec requires operations {escalated} that authorization '{ref}' does not grant "
            f"(granted: {sorted(granted)})",
        )

    bound_hash = _text(scope.get("spec_hash"))
    if bound_hash != spec_content_hash(spec):
        _fail(
            "AUTHORIZATION_SPEC_MISMATCH",
            f"spec content does not match the content bound by authorization '{ref}'; "
            "a PassSpec changed after authorization is not covered",
        )

    if execution_context is not None:
        for key, claimed in (
            ("project_ref", execution_context.project_ref),
            ("repository", execution_context.repository),
            ("session_ref", execution_context.session_ref),
        ):
            claimed_text = _text(claimed)
            if claimed_text and claimed_text != _text(scope.get(key)):
                _fail(
                    "AUTHORIZATION_CONTEXT_MISMATCH",
                    f"{key} '{claimed_text}' does not match authorization '{ref}' "
                    f"({_text(scope.get(key))})",
                )

    checkout = _checkout_repository(repo_root)
    if checkout and checkout != _text(scope.get("repository")):
        _fail(
            "AUTHORIZATION_REPOSITORY_MISMATCH",
            f"checkout repository '{checkout}' does not match authorization '{ref}' "
            f"({_text(scope.get('repository'))})",
        )

    return authorization


__all__ = [
    "ExecutionAuthorizationError",
    "ExecutionContext",
    "HUMAN_ORIGINS",
    "KNOWN_OPERATIONS",
    "REQUIRED_SCOPE_KEYS",
    "build_engineering_scope",
    "required_operations",
    "validate_execution_authorization",
]
