"""EXE-04 — governed execution sandbox acceptance tests.

Covers the governance layer: manifest validation, server-side authorization,
command allowlisting, audit records, secret redaction, and the fail-closed
behaviour when no execution boundary is configured.

Container isolation itself is NOT claimed here: this sandbox has no Docker
runtime, so the live isolation tests are recorded as BLOCKED in the register.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from lab.execution.governed_sandbox import (
    DEFAULT_LIMITS,
    ExecutionDenied,
    ExecutionManifest,
    GovernedExecutionService,
    authorize,
    redact,
    validate_manifest,
)


def manifest(**overrides):
    base = dict(
        project_id="proj-1",
        user_id="user-1",
        operation="test_execution",
        target="repo/apps/arkadia-one",
        allowed_commands=("npm", "pytest"),
        limits=dict(DEFAULT_LIMITS),
        network_policy="disabled",
        approval_ref="APR-1",
    )
    base.update(overrides)
    return ExecutionManifest(**base)


def test_manifest_requires_every_field():
    with pytest.raises(ExecutionDenied) as exc:
        validate_manifest(manifest(project_id=""))
    assert exc.value.reason == "missing_project"
    with pytest.raises(ExecutionDenied) as exc:
        validate_manifest(manifest(user_id=""))
    assert exc.value.reason == "missing_user"
    with pytest.raises(ExecutionDenied) as exc:
        validate_manifest(manifest(allowed_commands=()))
    assert exc.value.reason == "missing_commands"


def test_unknown_operation_is_refused():
    with pytest.raises(ExecutionDenied) as exc:
        validate_manifest(manifest(operation="rm_rf"))
    assert exc.value.reason == "unknown_operation"


def test_production_operation_is_forbidden():
    with pytest.raises(ExecutionDenied) as exc:
        validate_manifest(manifest(operation="production_operation"))
    assert exc.value.reason == "forbidden_operation"


def test_consequential_operation_requires_approval():
    with pytest.raises(ExecutionDenied) as exc:
        authorize(manifest(approval_ref=None))
    assert exc.value.reason == "approval_required"


def test_read_only_inspection_needs_no_approval():
    decision = authorize(manifest(operation="read_only_inspection", approval_ref=None))
    assert decision["decision"] == "AUTHORIZED"
    assert decision["requires_approval"] is False


def test_expired_manifest_is_refused():
    past = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
    with pytest.raises(ExecutionDenied) as exc:
        authorize(manifest(expires_at=past))
    assert exc.value.reason == "expired"


def test_network_operation_requires_allowlisted_policy():
    with pytest.raises(ExecutionDenied) as exc:
        authorize(manifest(operation="dependency_installation", network_policy="disabled"))
    assert exc.value.reason == "network_not_authorized"


def test_command_outside_allowlist_is_refused():
    svc = GovernedExecutionService(runner=lambda m, c: {"ok": True, "returncode": 0})
    with pytest.raises(ExecutionDenied) as exc:
        svc.execute(manifest(), ["curl", "http://example.com"])
    assert exc.value.reason == "command_not_allowlisted"


def test_execution_records_audit_with_redacted_output():
    def runner(m, c):
        return {
            "ok": True,
            "returncode": 0,
            "stdout": "token ghs_abcdef123456 leaked",
            "stderr": "Authorization: Bearer sk-1234567890abcdef",
            "resource_usage": {"cpu_seconds": 0.4, "memory_mb": 64},
            "artifacts": [{"path": "report.txt", "bytes": 12}],
        }

    svc = GovernedExecutionService(runner=runner)
    audit = svc.execute(manifest(), ["npm", "test"])
    assert audit.status == "COMPLETED"
    assert audit.exit_code == 0
    assert "ghs_abcdef123456" not in audit.stdout
    assert "sk-1234567890abcdef" not in audit.stderr
    assert audit.resource_usage["memory_mb"] == 64
    assert audit.artifacts[0]["path"] == "report.txt"
    assert audit.authorization["decision"] == "AUTHORIZED"
    assert audit.workspace_id == "ws-proj-1"
    assert svc.get_audit(audit.execution_id) is audit


def test_failed_command_is_recorded_not_hidden():
    svc = GovernedExecutionService(
        runner=lambda m, c: {"ok": False, "returncode": 1, "stdout": "", "stderr": "test failed"}
    )
    audit = svc.execute(manifest(), ["pytest"])
    assert audit.status == "FAILED"
    assert audit.exit_code == 1
    assert "test failed" in audit.stderr


def test_no_runner_fails_closed():
    svc = GovernedExecutionService()
    audit = svc.execute(manifest(), ["npm", "test"])
    assert audit.status == "BLOCKED"
    assert any(d["decision"] == "no_runner" for d in audit.policy_decisions)


def test_redact_removes_credential_shapes():
    assert "ghs_" not in redact("ghs_secretvalue")
    assert "sk-" not in redact("sk-abcdefghijklmnop")
    assert "hunter2" not in redact("password=hunter2")
