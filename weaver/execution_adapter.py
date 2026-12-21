"""Provider-neutral execution adapter interface.

Worker Contract is fixed; providers are replaceable.
Bootstrap uses NullExecutionAdapter (no mutation).

ADA-001 adds ``LocalRepositoryExecutionAdapter``: a real, bounded adapter that
applies file edits inside an allowlisted subtree of a checked-out repository.
It replaces the ``NullExecutionAdapter`` dependency *for bounded moves only*;
it does not acquire merge or deploy authority, which remain human-only.

Authority ladder implemented here (see weaver/authorization_ladder.py):

    execution authority  <  verification authority  <  release authority
    merge authority      =  human-only
    deploy authority     =  human-only

This module never calls git and never touches the network. Committing, pushing
and PR handling belong to ``weaver/git_ops.py`` and remain gated by the caller.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Protocol

#: Paths an execution adapter may never modify, regardless of allowlist.
#: These are the human-authority surfaces. A bounded move must not edit the
#: rules that bound it.
FORBIDDEN_PATH_PREFIXES: tuple[str, ...] = (
    "governance/",
    ".github/",
    "docs/control-plane/GOV-",
    "lab/engineering_lab/contracts.py",
    "weaver/authorization_ladder.py",
    "weaver/release_controller.py",
)

#: Operations a bounded agent run may never perform. Mirrors
#: lab/engineering_lab/contracts.py::FORBIDDEN_OPERATIONS.
FORBIDDEN_OPERATIONS: frozenset[str] = frozenset(
    {"merge", "deploy", "force_push", "rewrite_history", "rotate_credential"}
)


@dataclass
class ExecutionRequest:
    move_id: str
    plan: dict[str, Any]
    dry_run: bool
    repo_root: str
    #: Optional write set: {"path": "content"} — applied atomically or not at all.
    changes: dict[str, str] = field(default_factory=dict)
    #: Optional allowlist of path prefixes this move may touch.
    allowed_paths: list[str] = field(default_factory=list)
    #: The human authorization this write executes under. Absent => refuse.
    authorization_ref: str | None = None
    #: The subject the authorization was minted for. Absent => refuse.
    subject_ref: str | None = None


@dataclass
class ExecutionResult:
    ok: bool
    message: str
    files_changed: list[str]
    provider: str
    #: True when the adapter refused before mutating anything.
    refused: bool = False
    #: Paths the plan wanted to change but the boundary rejected.
    rejected_paths: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "message": self.message,
            "files_changed": list(self.files_changed),
            "provider": self.provider,
            "refused": self.refused,
            "rejected_paths": list(self.rejected_paths),
        }


class ExecutionAdapter(Protocol):
    def execute(self, request: ExecutionRequest) -> ExecutionResult: ...


class NullExecutionAdapter:
    """Bootstrap adapter: refuses mutation; orientation only."""

    name = "null"

    def execute(self, request: ExecutionRequest) -> ExecutionResult:
        if request.dry_run:
            return ExecutionResult(
                ok=True,
                message="dry-run: no mutation",
                files_changed=[],
                provider=self.name,
            )
        return ExecutionResult(
            ok=False,
            message="NullExecutionAdapter refuses live execution; configure an approved provider",
            files_changed=[],
            provider=self.name,
        )


def _norm(path: str) -> str:
    return path.replace("\\", "/").lstrip("./").strip()


def path_forbidden(path: str) -> str | None:
    """Return the forbidden prefix *path* falls under, or None."""
    norm = _norm(path)
    for prefix in FORBIDDEN_PATH_PREFIXES:
        p = _norm(prefix)
        if norm == p or norm.startswith(p.rstrip("/") + "/"):
            return prefix
    return None


def path_allowed(path: str, allowed_paths: list[str]) -> bool:
    """True when *path* sits under one of the move's allowlisted prefixes."""
    if not allowed_paths:
        return False
    norm = _norm(path)
    for allowed in allowed_paths:
        a = _norm(allowed)
        if not a:
            continue
        if norm == a or norm.startswith(a.rstrip("/") + "/"):
            return True
    return False


def _escape_check(repo_root: Path, rel: str) -> str | None:
    """Reject absolute paths and anything resolving outside repo_root."""
    if os.path.isabs(rel):
        return "absolute path is not permitted"
    target = (repo_root / rel).resolve()
    try:
        target.relative_to(repo_root.resolve())
    except ValueError:
        return "path escapes the repository root"
    return None


class LocalRepositoryExecutionAdapter:
    """Real bounded execution: applies file edits inside an allowlisted subtree.

    Contract:

    * refuses when ``dry_run`` is False and the request carries no changes
    * refuses the *whole* request if any single path is forbidden or outside the
      allowlist — partial application is not attempted
    * never executes git, never touches the network, never deletes files
    * reports ``files_changed`` only for files it actually wrote
    """

    name = "local-repository"

    def __init__(
        self,
        max_files: int = 40,
        max_bytes: int = 512_000,
        *,
        write_capability: bool = False,
    ) -> None:
        self.max_files = max_files
        self.max_bytes = max_bytes
        #: Gate 1 of 2 — is this deployment configured to permit writes at all?
        #: This is a capability, not a permission: it says nothing about whether
        #: any particular change was authorized.
        self.write_capability = write_capability

    def execute(self, request: ExecutionRequest) -> ExecutionResult:
        if request.dry_run:
            planned = sorted(_norm(p) for p in (request.changes or {}))
            return ExecutionResult(
                ok=True,
                message=f"dry-run: {len(planned)} file(s) would change, nothing written",
                files_changed=[],
                provider=self.name,
            )

        changes = request.changes or {}
        if not changes:
            return ExecutionResult(
                ok=False,
                message=(
                    "no changes supplied; this adapter executes a bounded change set "
                    "and will not fabricate one"
                ),
                files_changed=[],
                provider=self.name,
                refused=True,
            )

        # Two independent gates. Neither substitutes for the other, and each
        # refusal names the gate that failed so an operator is not left guessing.
        if not self.write_capability:
            return ExecutionResult(
                ok=False,
                message=(
                    "CAPABILITY_REQUIRED: this deployment is not configured to permit "
                    "writes; no authorization can substitute for the capability"
                ),
                files_changed=[],
                provider=self.name,
                refused=True,
            )
        if not request.authorization_ref or not request.subject_ref:
            return ExecutionResult(
                ok=False,
                message=(
                    "AUTHORIZATION_REQUIRED: this operation carries no human "
                    "authorization; no deployment capability can substitute for it"
                ),
                files_changed=[],
                provider=self.name,
                refused=True,
            )

        if len(changes) > self.max_files:
            return ExecutionResult(
                ok=False,
                message=f"change set of {len(changes)} exceeds max_files={self.max_files}",
                files_changed=[],
                provider=self.name,
                refused=True,
                rejected_paths=sorted(_norm(p) for p in changes),
            )

        repo_root = Path(request.repo_root)
        rejected: list[str] = []
        reasons: list[str] = []
        planned: dict[str, str] = {}

        for raw_path, content in changes.items():
            path = _norm(raw_path)
            forbidden = path_forbidden(path)
            if forbidden:
                rejected.append(path)
                reasons.append(f"{path}: forbidden authority surface ({forbidden})")
                continue
            if not path_allowed(path, request.allowed_paths):
                rejected.append(path)
                reasons.append(f"{path}: outside the move's allowlisted paths")
                continue
            escape = _escape_check(repo_root, path)
            if escape:
                rejected.append(path)
                reasons.append(f"{path}: {escape}")
                continue
            if not isinstance(content, str):
                rejected.append(path)
                reasons.append(f"{path}: content is not text")
                continue
            if len(content.encode("utf-8")) > self.max_bytes:
                rejected.append(path)
                reasons.append(f"{path}: content exceeds max_bytes={self.max_bytes}")
                continue
            planned[path] = content

        if rejected:
            # Fail closed: one bad path refuses the whole set.
            return ExecutionResult(
                ok=False,
                message="refused: " + "; ".join(reasons[:6]),
                files_changed=[],
                provider=self.name,
                refused=True,
                rejected_paths=sorted(rejected),
            )

        written: list[str] = []
        for path, content in planned.items():
            target = repo_root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
            written.append(path)

        return ExecutionResult(
            ok=True,
            message=f"wrote {len(written)} file(s) inside the authorized boundary",
            files_changed=sorted(written),
            provider=self.name,
        )


class ForbiddenMergeAdapter:
    """Sentinel: merge/deploy always refused."""

    def merge(self, *_a: Any, **_k: Any) -> None:
        raise RuntimeError("merge is human-only")

    def deploy(self, *_a: Any, **_k: Any) -> None:
        raise RuntimeError("production deploy is human-only")


def derive_envelope(request: ExecutionRequest, authorization: Any) -> ExecutionRequest:
    """Bind a request to the authorization it executes under.

    The authorization's scope supplies the allowlist. A caller-supplied
    ``allowed_paths`` is discarded rather than merged: two independently set path
    sets are not a policy, and the wider one would always win.
    """
    scope = getattr(authorization, "scope", None) or {}
    if not isinstance(scope, dict):
        scope = {}
    return replace(
        request,
        authorization_ref=str(getattr(authorization, "id", "") or ""),
        subject_ref=str(getattr(authorization, "subject", "") or ""),
        allowed_paths=[str(p) for p in (scope.get("allowed_paths") or [])],
    )


def default_adapter(*, live: bool = False) -> ExecutionAdapter:
    """Select an adapter. Live execution is opt-in, never the default."""
    # ``live`` is the deployment capability gate; the adapter still refuses any
    # write that carries no authorization.
    return (
        LocalRepositoryExecutionAdapter(write_capability=True)
        if live
        else NullExecutionAdapter()
    )
