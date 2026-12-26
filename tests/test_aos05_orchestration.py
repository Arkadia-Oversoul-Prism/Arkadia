"""AOS-05 — governed engineering orchestration acceptance tests.

Drives the real state machine: legal/illegal transitions, durable persistence,
approval binding and single-use, expiry, cancellation, and the end-to-end
lifecycle from objective to deliverable preparation.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from lab.execution.orchestration import (
    AUTHORITY,
    OrchestrationError,
    Orchestrator,
    STATES,
    TERMINAL_STATES,
    TRANSITIONS,
)


def test_orchestrator(**kwargs):
    return Orchestrator(
        identity_verifier=lambda principal, project_id, action: principal == "human-1",
        **kwargs,
    )


def test_start_creates_workflow_in_request_received():
    orch = test_orchestrator()
    wf = orch.start(objective="Add a health endpoint", project_id="proj-1", user_id="user-1")
    assert wf.state == "REQUEST_RECEIVED"
    assert wf.workflow_id.startswith("WF-")
    assert wf.history[0]["event"] == "created"


def test_start_requires_objective_and_scope():
    orch = test_orchestrator()
    with pytest.raises(OrchestrationError):
        orch.start(objective="  ", project_id="p", user_id="u")
    with pytest.raises(OrchestrationError):
        orch.start(objective="x", project_id="", user_id="u")


def test_illegal_transition_is_refused():
    orch = test_orchestrator()
    wf = orch.start(objective="x", project_id="p", user_id="u")
    with pytest.raises(OrchestrationError):
        orch.transition(wf.workflow_id, "COMPLETED")


def test_every_transition_is_recorded():
    orch = test_orchestrator()
    wf = orch.start(objective="x", project_id="p", user_id="u")
    orch.transition(wf.workflow_id, "CONTEXT_RESOLUTION")
    orch.transition(wf.workflow_id, "AUTHORITY_CHECK")
    transitions = [h for h in wf.history if h["event"] == "transition"]
    assert [(h["from"], h["to"]) for h in transitions] == [
        ("REQUEST_RECEIVED", "CONTEXT_RESOLUTION"),
        ("CONTEXT_RESOLUTION", "AUTHORITY_CHECK"),
    ]


def test_plan_only_during_decomposition_or_planning():
    orch = test_orchestrator()
    wf = orch.start(objective="x", project_id="p", user_id="u")
    with pytest.raises(OrchestrationError):
        orch.set_plan(wf.workflow_id, [{"task": "a"}])
    orch.transition(wf.workflow_id, "CONTEXT_RESOLUTION")
    orch.transition(wf.workflow_id, "AUTHORITY_CHECK")
    orch.transition(wf.workflow_id, "TASK_DECOMPOSITION")
    orch.set_plan(wf.workflow_id, [{"task": "a"}])
    assert wf.plan == [{"task": "a"}]


def test_merge_requires_human_approval_and_is_single_use():
    orch = test_orchestrator()
    wf = orch.start(objective="x", project_id="p", user_id="u")
    decision = orch.check_authority(wf.workflow_id, "merge_pull_request")
    assert decision["decision"] == "HUMAN_APPROVAL_REQUIRED"

    approval = orch.grant_approval(wf.workflow_id, action="merge_pull_request", granted_by="human-1")
    first = orch.check_authority(wf.workflow_id, "merge_pull_request", approval_id=approval.approval_id)
    assert first["decision"] == "ALLOWED"
    second = orch.check_authority(wf.workflow_id, "merge_pull_request", approval_id=approval.approval_id)
    assert second["decision"] == "DENIED"
    assert second["reason"] == "approval_already_used"


def test_approval_for_one_action_cannot_authorize_another():
    orch = test_orchestrator()
    wf = orch.start(objective="x", project_id="p", user_id="u")
    approval = orch.grant_approval(wf.workflow_id, action="execute_tests", granted_by="human-1")
    decision = orch.check_authority(wf.workflow_id, "deploy_production", approval_id=approval.approval_id)
    assert decision["decision"] == "DENIED"


def test_expired_approval_is_refused():
    orch = test_orchestrator()
    wf = orch.start(objective="x", project_id="p", user_id="u")
    past = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
    approval = orch.grant_approval(
        wf.workflow_id, action="merge_pull_request", granted_by="human-1", expires_at=past
    )
    decision = orch.check_authority(wf.workflow_id, "merge_pull_request", approval_id=approval.approval_id)
    assert decision["decision"] == "DENIED"
    assert decision["reason"] == "approval_expired"


def test_approval_expiry_compares_absolute_time_across_offsets():
    orch = test_orchestrator()
    wf = orch.start(objective="x", project_id="p", user_id="u")
    # 2026-12-26 13:00 UTC, expressed with a +02:00 offset.
    approval = orch.grant_approval(
        wf.workflow_id,
        action="merge_pull_request",
        granted_by="human-1",
        expires_at="2026-12-26T15:00:00+02:00",
    )
    decision = orch.check_authority(
        wf.workflow_id, "merge_pull_request", approval_id=approval.approval_id
    )
    assert decision["decision"] == "DENIED"
    assert decision["reason"] == "approval_expired"


def test_approval_grant_fails_closed_without_identity_verifier():
    orch = Orchestrator()
    wf = orch.start(objective="x", project_id="p", user_id="u")
    with pytest.raises(OrchestrationError, match="identity verifier"):
        orch.grant_approval(
            wf.workflow_id, action="merge_pull_request", granted_by="human-1"
        )


def test_approval_grant_rejects_unverified_principal():
    orch = Orchestrator(identity_verifier=lambda principal, project, action: False)
    wf = orch.start(objective="x", project_id="p", user_id="u")
    with pytest.raises(OrchestrationError, match="not authorized"):
        orch.grant_approval(
            wf.workflow_id, action="merge_pull_request", granted_by="human-1"
        )


def test_approval_scope_is_bound_to_target_and_manifest():
    orch = test_orchestrator()
    wf = orch.start(objective="x", project_id="p", user_id="u")
    approval = orch.grant_approval(
        wf.workflow_id, action="modify_workspace", granted_by="human-1",
        target="repo/src", manifest_hash="sha256:abc",
    )
    mismatch = orch.check_authority(
        wf.workflow_id, "modify_workspace", approval_id=approval.approval_id,
        target="repo/other", manifest_hash="sha256:abc",
    )
    assert mismatch["decision"] == "DENIED"
    assert mismatch["reason"] == "approval_scope_mismatch"
    match = orch.check_authority(
        wf.workflow_id, "modify_workspace", approval_id=approval.approval_id,
        target="repo/src", manifest_hash="sha256:abc",
    )
    assert match["decision"] == "ALLOWED"


def test_non_human_authorization_expiry_is_enforced():
    orch = test_orchestrator()
    wf = orch.start(objective="x", project_id="p", user_id="u")
    past = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
    approval = orch.grant_approval(
        wf.workflow_id, action="modify_workspace", granted_by="human-1", expires_at=past
    )
    decision = orch.check_authority(
        wf.workflow_id, "modify_workspace", approval_id=approval.approval_id
    )
    assert decision["decision"] == "DENIED"
    assert decision["reason"] == "approval_expired"


def test_approval_consumed_state_survives_reload():
    saved: dict[str, dict] = {}
    orch = test_orchestrator(store=lambda k, v: saved.__setitem__(k, v), loader=lambda k: saved.get(k))
    wf = orch.start(objective="x", project_id="p", user_id="u")
    approval = orch.grant_approval(wf.workflow_id, action="merge_pull_request", granted_by="human-1")
    assert orch.check_authority(
        wf.workflow_id, "merge_pull_request", approval_id=approval.approval_id
    )["decision"] == "ALLOWED"
    fresh = test_orchestrator(loader=lambda k: saved.get(k))
    reloaded = fresh.get(wf.workflow_id)
    assert reloaded is not None
    assert reloaded.approvals[approval.approval_id].consumed is True
    assert fresh.check_authority(
        wf.workflow_id, "merge_pull_request", approval_id=approval.approval_id
    )["reason"] == "approval_already_used"


def test_cancelled_workflow_cannot_authorize_actions():
    orch = test_orchestrator()
    wf = orch.start(objective="x", project_id="p", user_id="u")
    approval = orch.grant_approval(wf.workflow_id, action="merge_pull_request", granted_by="human-1")
    orch.cancel(wf.workflow_id)
    decision = orch.check_authority(
        wf.workflow_id, "merge_pull_request", approval_id=approval.approval_id
    )
    assert decision["decision"] == "DENIED"
    assert decision["reason"] == "workflow_terminal"


def test_generate_plan_is_allowed_without_approval():
    orch = test_orchestrator()
    wf = orch.start(objective="x", project_id="p", user_id="u")
    decision = orch.check_authority(wf.workflow_id, "generate_plan")
    assert decision["decision"] == "ALLOWED"


def test_cancel_is_terminal_and_cannot_be_reused():
    orch = test_orchestrator()
    wf = orch.start(objective="x", project_id="p", user_id="u")
    orch.cancel(wf.workflow_id)
    assert wf.state == "CANCELLED"
    with pytest.raises(OrchestrationError):
        orch.cancel(wf.workflow_id)


def test_durable_persistence_round_trip():
    saved: dict[str, dict] = {}
    orch = test_orchestrator(store=lambda k, v: saved.__setitem__(k, v), loader=lambda k: saved.get(k))
    wf = orch.start(objective="x", project_id="p", user_id="u")
    orch.transition(wf.workflow_id, "CONTEXT_RESOLUTION")

    fresh = test_orchestrator(loader=lambda k: saved.get(k))
    reloaded = fresh.get(wf.workflow_id)
    assert reloaded is not None
    assert reloaded.state == "CONTEXT_RESOLUTION"
    assert reloaded.objective == "x"


def test_end_to_end_lifecycle_to_deliverable_preparation():
    orch = test_orchestrator()
    wf = orch.start(objective="Add a health endpoint", project_id="proj-1", user_id="user-1")
    for state in (
        "CONTEXT_RESOLUTION", "AUTHORITY_CHECK", "TASK_DECOMPOSITION",
    ):
        orch.transition(wf.workflow_id, state)
    orch.set_plan(wf.workflow_id, [{"task": "inspect"}, {"task": "implement"}, {"task": "test"}])
    for state in ("PLAN_GENERATION", "HUMAN_APPROVAL_REQUIRED"):
        orch.transition(wf.workflow_id, state)

    approval = orch.grant_approval(wf.workflow_id, action="modify_workspace", granted_by="human-1")
    decision = orch.check_authority(wf.workflow_id, "modify_workspace", approval_id=approval.approval_id)
    assert decision["decision"] == "ALLOWED"

    for state in ("EXECUTION", "TESTING", "EVIDENCE_COLLECTION", "REVIEW", "DELIVERABLE_PREPARATION"):
        orch.transition(wf.workflow_id, state)
    orch.record_evidence(wf.workflow_id, "tests", {"passed": 12, "failed": 0})
    orch.transition(wf.workflow_id, "COMPLETED")

    assert wf.state == "COMPLETED"
    assert wf.evidence["tests"]["passed"] == 12
    # Merge still requires a fresh human approval after completion.
    assert orch.check_authority(wf.workflow_id, "merge_pull_request")["decision"] == "HUMAN_APPROVAL_REQUIRED"
    post_completion = orch.grant_approval(
        wf.workflow_id, action="merge_pull_request", granted_by="human-1",
        target="pull/123", manifest_hash="sha256:release",
    )
    assert orch.check_authority(
        wf.workflow_id, "merge_pull_request", approval_id=post_completion.approval_id,
        target="pull/123", manifest_hash="sha256:release",
    )["decision"] == "ALLOWED"


def test_state_machine_is_closed():
    for state in STATES:
        assert state in TRANSITIONS
        for target in TRANSITIONS[state]:
            assert target in STATES
    for terminal in TERMINAL_STATES:
        assert TRANSITIONS[terminal] == ()


def test_authority_table_covers_consequential_actions():
    for action in ("merge_pull_request", "deploy_production", "modify_production_data", "delete_resources"):
        assert AUTHORITY[action] == "human"


def test_non_human_authorization_expiry_handles_offsets_and_invalid_values():
    orch = test_orchestrator()
    wf = orch.start(objective="x", project_id="p", user_id="u")
    past_offset = (datetime.now(timezone.utc) - timedelta(minutes=5)).astimezone(
        timezone(timedelta(hours=2))
    ).isoformat()
    approval = orch.grant_approval(
        wf.workflow_id, action="modify_workspace", granted_by="human-1", expires_at=past_offset
    )
    decision = orch.check_authority(
        wf.workflow_id, "modify_workspace", approval_id=approval.approval_id
    )
    assert decision["decision"] == "DENIED"
    assert decision["reason"] == "approval_expired"

    malformed = orch.grant_approval(
        wf.workflow_id, action="commit_changes", granted_by="human-1", expires_at="not-a-date"
    )
    invalid = orch.check_authority(
        wf.workflow_id, "commit_changes", approval_id=malformed.approval_id
    )
    assert invalid["decision"] == "DENIED"
    assert invalid["reason"] == "approval_expiry_invalid"
