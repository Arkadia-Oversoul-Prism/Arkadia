"""EXE-04 — governed execution sandbox: manifest, authorization, audit.

This is the *governance* layer over the existing execution boundary. It does
not replace ``lab.engineering_lab.sandbox.Sandbox`` or
``solspire.project_execution_boundary.run_isolated`` — it composes them and
adds the parts the mandate requires:

  * an explicit **execution manifest** (project, user, operation, target,
    allowed commands, resource limits, network policy, expiry, approval ref);
  * **server-side authorization** that distinguishes read-only inspection,
    local modification, test execution, dependency installation, network
    access, git operations and production operations;
  * **audit records** with execution id, requesting user, authorization ref,
    workspace identity, command, timestamps, exit code, sanitized output,
    resource usage, artifacts and policy decisions;
  * **secret redaction** in logs and artifacts.

Boundary rules:

    CAPABILITY   != AUTHORIZATION
    AUTHORIZED   != EXECUTED
    EXECUTED     != ACCEPTED
    NO SHELL, NO HOST FALLBACK, NO NETWORK BY DEFAULT
"""

from __future__ import annotations

import hashlib
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Mapping, Sequence

SCHEMA = "arkadia.execution.governed_sandbox/1"

#: Operation classes and the authority each requires.
OPERATION_CLASSES: dict[str, dict[str, Any]] = {
    "read_only_inspection": {"requires_approval": False, "network": False},
    "local_code_modification": {"requires_approval": True, "network": False},
    "test_execution": {"requires_approval": True, "network": False},
    "dependency_installation": {"requires_approval": True, "network": True},
    "external_network_access": {"requires_approval": True, "network": True},
    "git_operation": {"requires_approval": True, "network": False},
    "production_operation": {"requires_approval": True, "network": True, "forbidden": True},
}

#: Operations that are never permitted through this boundary.
FORBIDDEN_OPERATIONS: frozenset[str] = frozenset({"production_operation"})

#: Default resource envelope.
DEFAULT_LIMITS: dict[str, Any] = {
    "cpu_cores": 1.0,
    "memory_mb": 512,
    "disk_mb": 1024,
    "timeout_seconds": 120,
    "pids_limit": 128,
}

_SECRET_PATTERNS = (
    re.compile(r"ghs_[A-Za-z0-9_]+"),
    re.compile(r"ghp_[A-Za-z0-9_]+"),
    re.compile(r"github_pat_[A-Za-z0-9_]+"),
    re.compile(r"sk-[A-Za-z0-9]{16,}"),
    re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-]+"),
    re.compile(r"(?i)((?:token|secret|password|api[_-]?key)\s*[=:]\s*)\S+"),
)


class ExecutionDenied(RuntimeError):
    """The manifest is not authorized. Fails closed."""

    def __init__(self, message: str, *, reason: str) -> None:
        super().__init__(message)
        self.reason = reason


def redact(text: str) -> str:
    """Remove credential-shaped substrings from output before it is recorded."""
    out = text
    for pattern in _SECRET_PATTERNS:
        out = pattern.sub(lambda m: (m.group(1) if m.groups() else "") + "[redacted]", out)
    return out


def _now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class ExecutionManifest:
    """The explicit request. Every field is required to be present."""

    project_id: str
    user_id: str
    operation: str
    target: str
    allowed_commands: tuple[str, ...]
    limits: dict[str, Any] = field(default_factory=lambda: dict(DEFAULT_LIMITS))
    network_policy: str = "disabled"
    expires_at: str | None = None
    approval_ref: str | None = None
    workspace_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "project_id": self.project_id,
            "user_id": self.user_id,
            "operation": self.operation,
            "target": self.target,
            "allowed_commands": list(self.allowed_commands),
            "limits": dict(self.limits),
            "network_policy": self.network_policy,
            "expires_at": self.expires_at,
            "approval_ref": self.approval_ref,
            "workspace_id": self.workspace_id,
        }


def validate_manifest(manifest: ExecutionManifest) -> None:
    """Reject an incomplete or malformed manifest before any authorization."""
    if not manifest.project_id:
        raise ExecutionDenied("project_id is required", reason="missing_project")
    if not manifest.user_id:
        raise ExecutionDenied("user_id is required", reason="missing_user")
    if manifest.operation not in OPERATION_CLASSES:
        raise ExecutionDenied(
            f"unknown operation '{manifest.operation}'", reason="unknown_operation"
        )
    if manifest.operation in FORBIDDEN_OPERATIONS:
        raise ExecutionDenied(
            f"operation '{manifest.operation}' is forbidden through this boundary",
            reason="forbidden_operation",
        )
    if not manifest.target:
        raise ExecutionDenied("target is required", reason="missing_target")
    if not manifest.allowed_commands:
        raise ExecutionDenied("allowed_commands must be non-empty", reason="missing_commands")
    if manifest.network_policy not in ("disabled", "allowlisted"):
        raise ExecutionDenied(
            f"invalid network_policy '{manifest.network_policy}'", reason="invalid_network_policy"
        )
    limits = manifest.limits or {}
    for key in ("cpu_cores", "memory_mb", "disk_mb", "timeout_seconds"):
        if key not in limits:
            raise ExecutionDenied(f"limit '{key}' is required", reason="missing_limit")
    if int(limits["timeout_seconds"]) < 1 or int(limits["timeout_seconds"]) > 900:
        raise ExecutionDenied("timeout_seconds must be between 1 and 900", reason="invalid_timeout")


def authorize(manifest: ExecutionManifest, *, now: datetime | None = None) -> dict[str, Any]:
    """Server-side authority decision. Returns a decision record, never a token."""
    validate_manifest(manifest)
    cls = OPERATION_CLASSES[manifest.operation]
    now = now or _now()

    if manifest.expires_at:
        try:
            expiry = datetime.fromisoformat(manifest.expires_at.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ExecutionDenied("expires_at is not ISO-8601", reason="invalid_expiry") from exc
        if expiry <= now:
            raise ExecutionDenied("manifest has expired", reason="expired")

    if cls["requires_approval"] and not manifest.approval_ref:
        raise ExecutionDenied(
            f"operation '{manifest.operation}' requires a human approval reference",
            reason="approval_required",
        )

    if cls["network"] and manifest.network_policy != "allowlisted":
        raise ExecutionDenied(
            f"operation '{manifest.operation}' requires an allowlisted network policy",
            reason="network_not_authorized",
        )

    return {
        "schema": SCHEMA,
        "decision": "AUTHORIZED",
        "operation": manifest.operation,
        "requires_approval": bool(cls["requires_approval"]),
        "approval_ref": manifest.approval_ref,
        "network": manifest.network_policy,
        "decided_at": now.isoformat(),
        "project_id": manifest.project_id,
        "user_id": manifest.user_id,
    }


@dataclass
class ExecutionAudit:
    execution_id: str
    manifest: dict[str, Any]
    authorization: dict[str, Any]
    workspace_id: str
    command: list[str]
    started_at: str
    finished_at: str | None = None
    exit_code: int | None = None
    stdout: str = ""
    stderr: str = ""
    resource_usage: dict[str, Any] = field(default_factory=dict)
    artifacts: list[dict[str, Any]] = field(default_factory=list)
    policy_decisions: list[dict[str, Any]] = field(default_factory=list)
    status: str = "RUNNING"

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": SCHEMA,
            "execution_id": self.execution_id,
            "manifest": self.manifest,
            "authorization": self.authorization,
            "workspace_id": self.workspace_id,
            "command": self.command,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "exit_code": self.exit_code,
            "stdout": self.stdout,
            "stderr": self.stderr,
            "resource_usage": self.resource_usage,
            "artifacts": self.artifacts,
            "policy_decisions": self.policy_decisions,
            "status": self.status,
        }


class GovernedExecutionService:
    """Authorize, execute through an injected runner, and audit.

    ``runner`` is the execution boundary. In production it is the container
    boundary (``Sandbox.run_test`` / ``run_isolated``). Tests inject a runner
    that records the call; no test claims container isolation from a mock.
    """

    def __init__(self, *, runner: Callable[[ExecutionManifest, Sequence[str]], dict[str, Any]] | None = None) -> None:
        self._runner = runner
        self._audits: dict[str, ExecutionAudit] = {}

    def execute(
        self,
        manifest: ExecutionManifest,
        command: Sequence[str],
        *,
        now: datetime | None = None,
    ) -> ExecutionAudit:
        decision = authorize(manifest, now=now)
        argv = list(command)
        if not argv:
            raise ExecutionDenied("command is empty", reason="empty_command")
        binary = argv[0]
        if binary not in manifest.allowed_commands:
            raise ExecutionDenied(
                f"command '{binary}' is not in the manifest allowlist",
                reason="command_not_allowlisted",
            )

        execution_id = f"EX-{uuid.uuid4().hex[:12]}"
        workspace_id = manifest.workspace_id or f"ws-{manifest.project_id}"
        audit = ExecutionAudit(
            execution_id=execution_id,
            manifest=manifest.to_dict(),
            authorization=decision,
            workspace_id=workspace_id,
            command=argv,
            started_at=(now or _now()).isoformat(),
            policy_decisions=[
                {"decision": "authorized", "operation": manifest.operation},
                {"decision": "command_allowlisted", "binary": binary},
                {"decision": "network", "policy": manifest.network_policy},
            ],
        )
        self._audits[execution_id] = audit

        if self._runner is None:
            audit.status = "BLOCKED"
            audit.policy_decisions.append(
                {"decision": "no_runner", "detail": "no execution boundary configured"}
            )
            audit.finished_at = _now().isoformat()
            return audit

        try:
            result = self._runner(manifest, argv)
        except Exception as exc:  # noqa: BLE001 - recorded, never hidden
            audit.status = "FAILED"
            audit.stderr = redact(str(exc))
            audit.finished_at = _now().isoformat()
            audit.policy_decisions.append({"decision": "runner_error", "detail": redact(str(exc))})
            return audit

        audit.exit_code = result.get("returncode")
        audit.stdout = redact(str(result.get("stdout") or ""))
        audit.stderr = redact(str(result.get("stderr") or ""))
        audit.resource_usage = dict(result.get("resource_usage") or {})
        audit.artifacts = list(result.get("artifacts") or [])
        audit.status = "COMPLETED" if result.get("ok") else "FAILED"
        audit.finished_at = _now().isoformat()
        return audit

    def get_audit(self, execution_id: str) -> ExecutionAudit | None:
        return self._audits.get(execution_id)

    def list_audits(self) -> list[dict[str, Any]]:
        return [a.to_dict() for a in self._audits.values()]


__all__ = [
    "DEFAULT_LIMITS",
    "ExecutionAudit",
    "ExecutionDenied",
    "ExecutionManifest",
    "FORBIDDEN_OPERATIONS",
    "GovernedExecutionService",
    "OPERATION_CLASSES",
    "SCHEMA",
    "authorize",
    "redact",
    "validate_manifest",
]
