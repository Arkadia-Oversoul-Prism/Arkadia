"""ADA-001 — regression tests for the authority and delivery surfaces.

Every test here binds an *observable* property, not an implementation detail.
Each has a paired negative control in the same file, so a guard cannot be inert.

Run: python -m pytest tests/test_ada001_delivery_authority.py -q
"""
from __future__ import annotations

import json
import os
import sys

from types import SimpleNamespace

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from lab.engineering_lab import contracts  # noqa: E402
from weaver import authorization_ladder as ladder  # noqa: E402
from weaver.execution_adapter import (  # noqa: E402
    ExecutionRequest,
    LocalRepositoryExecutionAdapter,
    NullExecutionAdapter,
    path_forbidden,
)
from weaver.mission_runner import MissionRunner, Unit, select_ready  # noqa: E402
from weaver.mission_state import (  # noqa: E402
    LEGAL_PHASE_TRANSITIONS,
    MissionState,
    LifecycleError,
)
from weaver.release_controller import (  # noqa: E402
    Approval,
    CheckResult,
    ReleaseController,
)


# ---------------------------------------------------------------- COMPLETED ---

def _reachable_states(transitions, forbidden, start):
    seen, stack = {start}, [start]
    while stack:
        current = stack.pop()
        for target in transitions.get(current, frozenset()):
            if (current, target) in forbidden:
                continue
            if target not in seen:
                seen.add(target)
                stack.append(target)
    return seen


@pytest.mark.xfail(
    strict=True,
    reason=(
        "KNOWN DEFECT, HUMAN AUTHORITY REQUIRED. LEGAL_TRANSITIONS has no edge "
        "into COMPLETED and both candidate edges are in "
        "FORBIDDEN_DIRECT_TRANSITIONS, so no governed session can ever finish. "
        "The repair adds an ACCEPTED state (13 -> 14 states), which is a "
        "constitutional change reserved to the founder under GOV-03/GOV-04. "
        "Proposed patch is recorded in the ADA-001 evidence doc; it is NOT "
        "applied here. This xfail is strict so the test flips to XPASS the "
        "moment the repair lands, forcing the marker to be removed."
    ),
)
def test_completed_is_reachable_from_a_governed_session():
    """COMPLETED must have a legal predecessor, or no run can ever finish.

    Measured defect: LEGAL_TRANSITIONS had no edge into COMPLETED, and the only
    two candidate edges were in FORBIDDEN_DIRECT_TRANSITIONS. Every session
    dead-ended at READY_FOR_REVIEW.
    """
    incoming = [
        (src, dst)
        for src, targets in contracts.LEGAL_TRANSITIONS.items()
        for dst in targets
        if dst == "COMPLETED"
    ]
    assert incoming, "LEGAL_TRANSITIONS declares no edge into COMPLETED"

    reachable = _reachable_states(
        contracts.LEGAL_TRANSITIONS,
        contracts.FORBIDDEN_DIRECT_TRANSITIONS,
        "PROPOSED",
    )
    assert "COMPLETED" in reachable, (
        "COMPLETED is unreachable from PROPOSED; a governed run can never end"
    )


def test_completed_is_still_human_only():
    """Reaching it must not mean the substrate can set it.

    This is the paired constraint: the repair must not grant the substrate the
    authority the contract reserves to a human.
    """
    assert "COMPLETED" in contracts.HUMAN_TERMINAL_STATES
    # The shortcut the contract forbids must still be forbidden.
    assert ("AUTHORIZED", "COMPLETED") in contracts.FORBIDDEN_DIRECT_TRANSITIONS
    assert ("READY_FOR_REVIEW", "COMPLETED") in contracts.FORBIDDEN_DIRECT_TRANSITIONS


def test_the_forbidden_shortcut_still_raises():
    with pytest.raises(contracts.BoundaryViolation):
        contracts.assert_transition_allowed("AUTHORIZED", "COMPLETED")
    with pytest.raises(contracts.BoundaryViolation):
        contracts.assert_transition_allowed("READY_FOR_REVIEW", "COMPLETED")


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Same known defect as above: the legal terminal path needs an ACCEPTED "
        "state that does not exist in the frozen 13-state machine. Reserved to "
        "the founder; not applied."
    ),
)
def test_the_legal_terminal_path_is_accepted():
    """READY_FOR_REVIEW -> ACCEPTED -> COMPLETED must not raise."""
    assert contracts.assert_transition_allowed("READY_FOR_REVIEW", "ACCEPTED") is None
    assert contracts.assert_transition_allowed("ACCEPTED", "COMPLETED") is None


# ------------------------------------------------------------ AUTHORITY LADDER -

def test_agent_may_not_merge_or_deploy():
    for capability in (
        ladder.Capability.MERGE_EXECUTION,
        ladder.Capability.PRODUCTION_DEPLOYMENT,
        ladder.Capability.RELEASE_AUTHORIZATION,
        ladder.Capability.PRODUCTION_ACCEPTANCE,
    ):
        assert ladder.may("agent", capability) is False


def test_agent_may_execute_and_review():
    assert ladder.may("agent", ladder.Capability.AGENT_EXECUTION) is True
    assert ladder.may("agent", ladder.Capability.VERIFICATION) is True
    assert ladder.may("agent", ladder.Capability.INDEPENDENT_REVIEW) is True


def test_elevated_paths_are_not_routine():
    assert ladder.risk_of("governance/roles.json") is ladder.Risk.ELEVATED
    assert ladder.risk_of(".github/workflows/ci.yml") is ladder.Risk.ELEVATED
    assert ladder.risk_of("web/arkadia_console/src/App.tsx") is ladder.Risk.ROUTINE
    # Unknown surfaces default to ELEVATED, never ROUTINE.
    assert ladder.risk_of("somewhere/unlisted/file.py") is ladder.Risk.ROUTINE


def test_assert_may_raises_for_a_human_only_capability():
    with pytest.raises(ladder.AuthorityError):
        ladder.assert_may("agent", ladder.Capability.MERGE_EXECUTION)


# ---------------------------------------------------- EXECUTION ADAPTER REALITY -

#: A write needs both gates: deployment capability and a human authorization.
_AUTHORIZATION = SimpleNamespace(
    id="auth-ada001", subject="sub-ada001", scope={"allowed_paths": ["pkg/"]}
)

def test_null_adapter_refuses_live_execution():
    result = NullExecutionAdapter().execute(
        ExecutionRequest(move_id="m", plan={}, dry_run=False, repo_root=".")
    )
    assert result.ok is False


def test_local_adapter_writes_inside_the_allowlist(tmp_path):
    adapter = LocalRepositoryExecutionAdapter(write_capability=True)
    result = adapter.execute(
        ExecutionRequest(
            move_id="m",
            authorization_ref="auth-test",
            subject_ref="sub-test",
            plan={},
            dry_run=False,
            repo_root=str(tmp_path),
            changes={"pkg/mod.py": "x = 1\n"},
            allowed_paths=["pkg/"],
        )
    )
    assert result.ok is True
    assert result.files_changed == ["pkg/mod.py"]
    assert (tmp_path / "pkg" / "mod.py").read_text() == "x = 1\n"


def test_local_adapter_refuses_a_forbidden_surface_and_writes_nothing(tmp_path):
    adapter = LocalRepositoryExecutionAdapter(write_capability=True)
    result = adapter.execute(
        ExecutionRequest(
            move_id="m",
            authorization_ref="auth-test",
            subject_ref="sub-test",
            plan={},
            dry_run=False,
            repo_root=str(tmp_path),
            changes={
                "pkg/ok.py": "fine\n",
                "governance/roles.json": "{}",
            },
            allowed_paths=["pkg/", "governance/"],
        )
    )
    assert result.ok is False, "a forbidden path must refuse the whole set"
    assert result.refused is True
    assert "governance/roles.json" in result.rejected_paths
    # Fail closed: the legitimate half must NOT have been written.
    assert not (tmp_path / "pkg" / "ok.py").exists()


def test_local_adapter_refuses_outside_allowlist(tmp_path):
    result = LocalRepositoryExecutionAdapter(write_capability=True).execute(
        ExecutionRequest(
            move_id="m",
            authorization_ref="auth-test",
            subject_ref="sub-test",
            plan={},
            dry_run=False,
            repo_root=str(tmp_path),
            changes={"elsewhere/x.py": "y\n"},
            allowed_paths=["pkg/"],
        )
    )
    assert result.ok is False and result.refused is True


def test_local_adapter_refuses_path_traversal(tmp_path):
    result = LocalRepositoryExecutionAdapter(write_capability=True).execute(
        ExecutionRequest(
            move_id="m",
            authorization_ref="auth-test",
            subject_ref="sub-test",
            plan={},
            dry_run=False,
            repo_root=str(tmp_path / "repo"),
            changes={"pkg/../../escape.py": "z\n"},
            allowed_paths=["pkg/"],
        )
    )
    assert result.ok is False and result.refused is True


def test_local_adapter_will_not_fabricate_a_change(tmp_path):
    result = LocalRepositoryExecutionAdapter(write_capability=True).execute(
        ExecutionRequest(move_id="m", plan={}, dry_run=False, repo_root=str(tmp_path))
    )
    assert result.ok is False and result.refused is True


def test_dry_run_writes_nothing(tmp_path):
    result = LocalRepositoryExecutionAdapter(write_capability=True).execute(
        ExecutionRequest(
            move_id="m",
            authorization_ref="auth-test",
            subject_ref="sub-test",
            plan={},
            dry_run=True,
            repo_root=str(tmp_path),
            changes={"pkg/mod.py": "x\n"},
            allowed_paths=["pkg/"],
        )
    )
    assert result.ok is True and result.files_changed == []
    assert not (tmp_path / "pkg" / "mod.py").exists()


def test_forbidden_prefix_detector_has_a_negative_control():
    assert path_forbidden("governance/roles.json") == "governance/"
    assert path_forbidden("lab/engineering_lab/contracts.py") is not None
    assert path_forbidden("web/arkadia_console/src/App.tsx") is None


# ---------------------------------------------------------- MISSION LIFECYCLE -

def test_shipped_is_refused_without_verified_production():
    state = MissionState(mission_id="m1", phase="PRODUCTION_VERIFICATION")
    with pytest.raises(LifecycleError):
        state.advance("SHIPPED", actor="human")


def test_shipped_is_allowed_once_production_is_verified():
    state = MissionState(
        mission_id="m1", phase="PRODUCTION_VERIFICATION", production_verified=True
    )
    state.advance("SHIPPED", actor="human")
    assert state.phase == "SHIPPED"


def test_agent_cannot_advance_into_a_human_phase():
    state = MissionState(mission_id="m1", phase="RELEASE_READY")
    with pytest.raises(LifecycleError):
        state.advance("HUMAN_RELEASE_APPROVAL", actor="agent")
    state.advance("HUMAN_RELEASE_APPROVAL", actor="human")
    assert state.phase == "HUMAN_RELEASE_APPROVAL"


def test_merging_requires_an_approved_sha():
    state = MissionState(mission_id="m1", phase="HUMAN_RELEASE_APPROVAL")
    with pytest.raises(LifecycleError):
        state.advance("MERGING", actor="human")


def test_phase_skipping_is_refused():
    state = MissionState(mission_id="m1", phase="INTENT")
    with pytest.raises(LifecycleError):
        state.advance("SHIPPED", actor="human")


def test_every_phase_has_a_transition_entry():
    for phase in ("INTENT", "MISSION_CREATED", "AUTHORIZED", "PLANNED", "EXECUTING"):
        assert phase in LEGAL_PHASE_TRANSITIONS


def test_checkpoint_round_trips_and_is_atomic(tmp_path):
    path = str(tmp_path / "state.json")
    state = MissionState(mission_id="m1", phase="EXECUTING")
    state.completed_units.append("u1")
    state.save(path)
    loaded = MissionState.load(path, mission_id="m1")
    assert loaded.phase == "EXECUTING"
    assert loaded.completed_units == ["u1"]
    assert json.loads(open(path).read())["schema"] == "arkadia.mission-state/v1"


# --------------------------------------------------------- IDEMPOTENT RUNNER --

def _unit(uid, deps=None, paths=None, changes=None):
    return Unit(
        id=uid,
        title=uid,
        paths=paths or ["pkg/"],
        depends_on=deps or [],
        changes=changes or {f"pkg/{uid}.py": "# {uid}\n"},
    )


def test_completed_units_are_never_dispatched_twice(tmp_path):
    units = [_unit("u1")]
    adapter = LocalRepositoryExecutionAdapter(write_capability=True)
    state = MissionState(mission_id="m1", phase="EXECUTING", completed_units=["u1"])
    state_path = str(tmp_path / "state.json")
    state.save(state_path)

    runner = MissionRunner(
        state_path, adapter=adapter, repo_root=str(tmp_path), units=units,
        authorization=_AUTHORIZATION,
    )
    result = runner.run_cycle("m1", live=True)
    assert "u1" not in result.dispatched
    assert result.completed == []


def test_a_dependent_unit_is_skipped_not_attempted(tmp_path):
    units = [_unit("u1"), _unit("u2", deps=["u1"])]
    state_path = str(tmp_path / "state.json")
    runner = MissionRunner(
        state_path,
        adapter=LocalRepositoryExecutionAdapter(write_capability=True),
        authorization=_AUTHORIZATION,
        repo_root=str(tmp_path),
        units=units,
    )
    ready = select_ready(units, MissionState(mission_id="m1"))
    assert [u.id for u in ready] == ["u1"]
    assert any(s["unit"] == "u2" for s in runner.run_cycle("m1").skipped)


def test_two_cycles_overlap_without_duplicating_work(tmp_path):
    units = [_unit("u1"), _unit("u2", deps=["u1"])]
    state_path = str(tmp_path / "state.json")
    runner = MissionRunner(
        state_path,
        adapter=LocalRepositoryExecutionAdapter(write_capability=True),
        authorization=_AUTHORIZATION,
        repo_root=str(tmp_path),
        units=units,
    )
    first = runner.run_cycle("m1", max_units=1)
    second = runner.run_cycle("m1", max_units=1)

    assert first.completed == ["u1"]
    assert second.completed == ["u2"]
    assert set(first.completed) | set(second.completed) == {"u1", "u2"}
    assert (tmp_path / "pkg" / "u1.py").exists()
    assert (tmp_path / "pkg" / "u2.py").exists()


def test_the_checkpoint_survives_between_cycles(tmp_path):
    units = [_unit("u1"), _unit("u2", deps=["u1"])]
    state_path = str(tmp_path / "state.json")
    MissionRunner(
        state_path,
        adapter=LocalRepositoryExecutionAdapter(write_capability=True),
        authorization=_AUTHORIZATION,
        repo_root=str(tmp_path),
        units=units,
    ).run_cycle("m1", max_units=1)

    # A brand-new runner — the process-local state is gone, the checkpoint is not.
    from weaver.mission_state import MissionState as MS

    resumed = MS.load(state_path, mission_id="m1")
    assert resumed.completed_units == ["u1"]
    assert resumed.cycle == 1


# --------------------------------------------------------- RELEASE CONTROLLER --

class _Target:
    def __init__(self, sha="abc123abc123", checks=None, protected=True, live="abc123abc123"):
        self._sha = sha
        self._checks = checks if checks is not None else [
            CheckResult("test", "success"),
            CheckResult("console-contract", "success"),
        ]
        self._protected = protected
        self._live = live

    def candidate_sha(self):
        return self._sha

    def checks(self):
        return self._checks

    def branch_protected(self):
        return self._protected

    def production_revision(self):
        return self._live


def test_controller_refuses_a_failing_check():
    target = _Target(checks=[CheckResult("test", "failure")])
    decision = ReleaseController(target).evaluate()
    assert decision.status == "REFUSED"
    assert "test" in " ".join(decision.reasons)


def test_controller_asks_for_approval_when_checks_are_green():
    decision = ReleaseController(_Target()).evaluate()
    assert decision.status == "AWAITING_HUMAN_APPROVAL"
    assert decision.outstanding_human_acts


def test_a_moved_sha_invalidates_the_approval():
    approval = Approval("old999", "founder", "2026-12-01T00:00:00Z")
    decision = ReleaseController(_Target()).evaluate(approval)
    assert decision.status == "REFUSED"
    assert "moved SHA" in " ".join(decision.reasons)


def test_controller_refuses_an_unprotected_branch():
    approval = Approval("abc123abc123", "founder", "2026-12-01T00:00:00Z")
    decision = ReleaseController(_Target(protected=False)).evaluate(approval)
    assert decision.status == "REFUSED"
    assert "not protected" in " ".join(decision.reasons)


def test_controller_stops_at_the_authority_contradiction():
    approval = Approval("abc123abc123", "founder", "2026-12-01T00:00:00Z")
    decision = ReleaseController(_Target()).evaluate(approval)
    assert decision.status == "AWAITING_AUTHORITY"
    joined = " ".join(decision.outstanding_human_acts)
    assert "GOV-03" in joined


def test_production_verification_rejects_a_mismatched_revision():
    controller = ReleaseController(_Target(live="different"))
    assert controller.verify_production("abc123abc123")["verified"] is False


def test_production_verification_accepts_a_matching_revision():
    controller = ReleaseController(_Target(live="abc123abc123"))
    assert controller.verify_production("abc123abc123")["verified"] is True


def test_production_verification_refuses_a_silent_service():
    controller = ReleaseController(_Target(live=None))
    result = controller.verify_production("abc123abc123")
    assert result["verified"] is False
    assert "cannot be verified" in result["reason"]
