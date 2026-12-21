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

D2 adds identity continuity. The spec must itself name the project, repository
and session it will execute (a spec that does not say *what* it touches cannot
be bound), all three must equal the authorization's, and the checkout the
execution will actually run in must resolve to the authorized repository. A
checkout with no resolvable origin is bound by the canonical path the
authorization declares; an undeclared local checkout is refused rather than
assumed.

This is deliberately not a second authority framework. It records nothing and
grants nothing; it only refuses.
"""
from __future__ import annotations

import os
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
    checkout_ref: str | None = None,
) -> dict[str, Any]:
    """Shape the scope a human authorization must carry for this spec.

    Convenience for the *caller that records the human decision*: it does not
    create authority, it only describes the envelope. Operations default to what
    the spec needs; a human may grant more, never less.
    """
    scope: dict[str, Any] = {
        "project_ref": str(project_ref),
        "repository": str(repository),
        "session_ref": str(session_ref),
        "operations": sorted(set(operations) if operations else required_operations(spec)),
        "spec_hash": spec_content_hash(spec),
    }
    # Declaring the checkout binds a repository that has no resolvable origin
    # (a local path) to the decision. It is optional for origin-bearing
    # checkouts, where the origin is the stronger reading.
    if checkout_ref:
        scope["checkout_ref"] = os.path.realpath(str(checkout_ref))
    return scope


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


#: Refusal code per identity the spec fails to name.
_IDENTITY_REQUIRED_CODE: dict[str, str] = {
    "project_ref": "AUTHORIZATION_PROJECT_REQUIRED",
    "repository": "AUTHORIZATION_REPOSITORY_REQUIRED",
    "session_ref": "AUTHORIZATION_SESSION_REQUIRED",
}

#: Refusal code per identity that disagrees with the authorization.
_IDENTITY_MISMATCH_CODE: dict[str, str] = {
    "project_ref": "AUTHORIZATION_PROJECT_MISMATCH",
    "repository": "AUTHORIZATION_REPOSITORY_MISMATCH",
    "session_ref": "AUTHORIZATION_SESSION_MISMATCH",
}


def _identity_key(key: str, value: str) -> str:
    """Normalise an identity for comparison.

    Repository slugs are compared case-insensitively because GitHub treats
    ``Owner/Repo`` and ``owner/repo`` as the same repository; the other
    identities are opaque and compared exactly.
    """
    text = _text(value)
    return text.lower() if key == "repository" else text


def _checkout_root(repo_root: str) -> str:
    """The canonical path of the checkout the execution will run in."""
    try:
        r = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=repo_root,
            capture_output=True,
            text=True,
            check=False,
        )
        if r.returncode == 0 and (r.stdout or "").strip():
            return os.path.realpath(r.stdout.strip())
    except Exception:  # noqa: BLE001 - fall back to the path we were given
        pass
    return os.path.realpath(repo_root)


def _validate_checkout(*, scope: dict[str, Any], repo_root: str, authorization_ref: str) -> None:
    """Bind the checkout to the authorization.

    An origin-bearing checkout is verified by repository identity, which is the
    stronger reading. A checkout with no resolvable origin (a local path, a
    bundle, a worktree without a remote) cannot be identified that way, so it is
    bound by the canonical path the authorization declares. Absent both, the
    execution is refused: an unidentifiable checkout is not an authorized one.

    Path binding is continuity, not tamper-proofing. It proves the execution ran
    where the human said; it does not prove the files there are the repository's.
    """
    authorized_repo = _text(scope.get("repository"))
    declared_path = _text(scope.get("checkout_ref"))
    resolved_path = _checkout_root(repo_root)
    origin_repo = _checkout_repository(repo_root)

    if origin_repo:
        if _identity_key("repository", origin_repo) != _identity_key("repository", authorized_repo):
            _fail(
                "AUTHORIZATION_REPOSITORY_MISMATCH",
                f"checkout repository '{origin_repo}' does not match authorization "
                f"'{authorization_ref}' ('{authorized_repo}')",
            )
    elif not declared_path:
        _fail(
            "AUTHORIZATION_CHECKOUT_UNBOUND",
            f"checkout '{resolved_path}' has no resolvable origin and authorization "
            f"'{authorization_ref}' declares no checkout_ref; an unidentifiable checkout "
            "cannot be bound to an authorized repository",
        )

    if declared_path and os.path.realpath(declared_path) != resolved_path:
        _fail(
            "AUTHORIZATION_CHECKOUT_MISMATCH",
            f"checkout '{resolved_path}' is not the authorized checkout "
            f"'{os.path.realpath(declared_path)}'",
        )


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
        # A seam execution is permitted only when the *event itself* declares the
        # seam, which only a labelled test identity can write. An executor cannot
        # assert it here, and no path turns a seam into a human origin.
        authentication = _text(getattr(event, "authentication_context", "")).lower()
        if not (origin == "seam" and authentication == "labelled_seam"):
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

    # --- Identity continuity: the spec must name what it will execute -------
    spec_identity = {
        "project_ref": _text(getattr(spec, "project_ref", None)),
        "repository": _text(getattr(spec, "repository", None)),
        "session_ref": _text(getattr(spec, "session_ref", None)),
    }
    missing_identity = [k for k, v in spec_identity.items() if not v]
    if missing_identity:
        _fail(
            _IDENTITY_REQUIRED_CODE[missing_identity[0]],
            f"PassSpec does not name {missing_identity}; the thing authorized must be "
            "the thing executed",
        )

    for key in ("project_ref", "repository", "session_ref"):
        claimed = spec_identity[key]
        authorized = _text(scope.get(key))
        if _identity_key(key, claimed) != _identity_key(key, authorized):
            _fail(
                _IDENTITY_MISMATCH_CODE[key],
                f"spec {key} '{claimed}' does not match authorization '{ref}' "
                f"('{authorized}'); an authorization is not reusable across projects, "
                "repositories or sessions",
            )

    if execution_context is not None:
        for key, claimed in (
            ("project_ref", execution_context.project_ref),
            ("repository", execution_context.repository),
            ("session_ref", execution_context.session_ref),
        ):
            claimed_text = _text(claimed)
            if claimed_text and _identity_key(key, claimed_text) != _identity_key(
                key, _text(scope.get(key))
            ):
                _fail(
                    "AUTHORIZATION_CONTEXT_MISMATCH",
                    f"{key} '{claimed_text}' does not match authorization '{ref}' "
                    f"({_text(scope.get(key))})",
                )

    _validate_checkout(scope=scope, repo_root=repo_root, authorization_ref=ref)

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
