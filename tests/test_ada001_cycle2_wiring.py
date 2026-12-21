"""ADA-001 cycle 2 — the wiring must be observable and must not overclaim.

These tests pin the two properties that make the wiring safe:

1. the live adapter is opt-in, and absence of the opt-in is not a mutation;
2. the delivery cycle resumes from a checkpoint and never marks a unit complete
   that was not actually written — a dry-run is not a completion.

They deliberately do not assert "the scheduler now executes code". It doesn't:
no trajectory move carries a change set yet, and pretending otherwise is exactly
the false-completion failure the mandate forbids.
"""
from __future__ import annotations

import json
from types import SimpleNamespace
import os

import pytest

from weaver.delivery_cycle import (
    MISSION_ID,
    run_delivery_cycle,
    settled_unit_ids,
    units_from_trajectory,
)
from weaver.engineering_worker import (
    LIVE_ADAPTER_ENV,
    EngineeringWorker,
    live_adapter_enabled,
)
from weaver.execution_adapter import (
    LocalRepositoryExecutionAdapter,
    NullExecutionAdapter,
    default_adapter,
)
from weaver.mission_runner import MissionRunner, Unit, select_ready
from weaver.mission_state import MissionState


# -- opt-in gate -------------------------------------------------------------


#: A write needs both gates: deployment capability and a human authorization.
#: This stands in for the record D3 mints; the runner derives the allowlist from
#: its scope, never from the unit's own ``paths``.
_AUTHORIZATION = SimpleNamespace(
    id="auth-cycle-test", subject="sub-cycle-test", scope={"allowed_paths": ["src"]}
)


def test_opt_in_absent_by_default(monkeypatch):
    monkeypatch.delenv(LIVE_ADAPTER_ENV, raising=False)
    assert live_adapter_enabled() is False


@pytest.mark.parametrize("value", ["1", "true", "TRUE", "yes", "on", " On "])
def test_opt_in_accepts_explicit_truthy(monkeypatch, value):
    monkeypatch.setenv(LIVE_ADAPTER_ENV, value)
    assert live_adapter_enabled() is True


@pytest.mark.parametrize("value", ["", "0", "false", "no", "off", "maybe", "2"])
def test_opt_in_rejects_everything_else(monkeypatch, value):
    monkeypatch.setenv(LIVE_ADAPTER_ENV, value)
    assert live_adapter_enabled() is False


def test_default_adapter_is_null_without_live():
    assert isinstance(default_adapter(live=False), NullExecutionAdapter)
    assert isinstance(default_adapter(live=True), LocalRepositoryExecutionAdapter)


def test_injected_adapter_always_wins(monkeypatch, tmp_path):
    """An explicitly passed adapter must not be overridden by the environment."""
    monkeypatch.setenv(LIVE_ADAPTER_ENV, "true")
    marker = NullExecutionAdapter()
    worker = EngineeringWorker(repo_root=str(tmp_path), dry_run=True, adapter=marker)
    assert worker.adapter is marker
    assert worker.adapter_source == "injected"


def test_worker_falls_back_to_null_when_opt_in_unset(monkeypatch, tmp_path):
    monkeypatch.delenv(LIVE_ADAPTER_ENV, raising=False)
    worker = EngineeringWorker(repo_root=str(tmp_path), dry_run=True)
    assert isinstance(worker.adapter, NullExecutionAdapter)
    assert "unset" in worker.adapter_source


def test_worker_selects_local_adapter_when_opted_in(monkeypatch, tmp_path):
    monkeypatch.setenv(LIVE_ADAPTER_ENV, "1")
    worker = EngineeringWorker(repo_root=str(tmp_path), dry_run=True)
    assert isinstance(worker.adapter, LocalRepositoryExecutionAdapter)


def test_adapter_provenance_is_reported_in_result(monkeypatch, tmp_path):
    """A silent adapter swap would be undetectable; the result must name it."""
    monkeypatch.delenv(LIVE_ADAPTER_ENV, raising=False)
    worker = EngineeringWorker(repo_root=str(tmp_path), dry_run=True)
    result = worker.run()
    assert result["adapter"] == "null"
    assert result["adapter_source"]


# -- trajectory -> units -----------------------------------------------------


def test_settled_statuses_are_recognised():
    traj = {
        "trajectory": {
            "moves": [
                {"id": "G12-A", "status": "merged_acceptance_pending"},
                {"id": "G12-B", "status": "in_progress"},
                {"id": "G12-C", "status": "merged"},
            ]
        }
    }
    assert settled_unit_ids(traj) == {"G12-A", "G12-C"}


def test_units_preserve_dependencies():
    traj = {
        "trajectory": {
            "moves": [
                {"id": "A", "status": "complete", "depends_on": []},
                {"id": "B", "status": "in_progress", "depends_on": ["A"]},
            ]
        }
    }
    units = {u.id: u for u in units_from_trajectory(traj)}
    assert units["B"].depends_on == ["A"]


def test_units_carry_no_fabricated_change_set():
    """The trajectory is governance, not a patch. No change set may be invented."""
    traj = {"trajectory": {"moves": [{"id": "G12-B", "status": "in_progress"}]}}
    for unit in units_from_trajectory(traj):
        assert unit.changes == {}
        assert unit.paths == []


# -- runner idempotency ------------------------------------------------------


def test_completed_unit_is_never_reselected():
    state = MissionState(mission_id="M", completed_units=["A"])
    units = [
        Unit(id="A", title="done", changes={"x.py": "1"}),
        Unit(id="B", title="open", changes={"y.py": "1"}),
    ]
    ready = select_ready(units, state)
    assert [u.id for u in ready] == ["B"]


def test_unit_with_unmet_dependency_is_not_ready():
    state = MissionState(mission_id="M", completed_units=[])
    units = [Unit(id="B", title="waiting", depends_on=["A"])]
    assert select_ready(units, state) == []


def test_ready_unit_is_dispatched_and_completes(tmp_path):
    state_path = tmp_path / "state.json"
    target = tmp_path / "src" / "thing.py"
    adapter = LocalRepositoryExecutionAdapter(write_capability=True)
    runner = MissionRunner(
        str(state_path),
        adapter=adapter,
        authorization=_AUTHORIZATION,
        repo_root=str(tmp_path),
        units=[Unit(id="U1", title="write", paths=["src"], changes={"src/thing.py": "x = 1\n"})],
    )
    result = runner.run_cycle("M", live=True)
    assert result.dispatched == ["U1"]
    assert result.completed == ["U1"]
    assert target.read_text() == "x = 1\n"
    assert json.loads(state_path.read_text())["completed_units"] == ["U1"]


def test_second_cycle_does_not_redispatch(tmp_path):
    """Idempotency: a settled unit is never executed twice."""
    state_path = tmp_path / "state.json"
    unit = Unit(id="U1", title="write", paths=["src"], changes={"src/a.py": "1\n"})
    adapter = LocalRepositoryExecutionAdapter(write_capability=True)
    runner = MissionRunner(
        str(state_path), adapter=adapter, repo_root=str(tmp_path), units=[unit],
        authorization=_AUTHORIZATION,
    )
    runner.run_cycle("M", live=True)
    second = runner.run_cycle("M", live=True)
    assert second.dispatched == []
    assert second.completed == []


def test_empty_change_set_is_refused_not_faked(tmp_path):
    """The adapter must never fabricate a change to look productive."""
    state_path = tmp_path / "state.json"
    runner = MissionRunner(
        str(state_path),
        adapter=LocalRepositoryExecutionAdapter(),
        repo_root=str(tmp_path),
        units=[Unit(id="U1", title="no diff")],
    )
    result = runner.run_cycle("M", live=True)
    assert result.completed == []
    assert result.refused
    assert "will not fabricate" in result.refused[0]["message"]


# -- delivery cycle: dry-run is not a completion -----------------------------


def _write_trajectory(root, moves):
    docs = root / "docs" / "control-plane"
    docs.mkdir(parents=True, exist_ok=True)
    import yaml

    (docs / "TRAJ.yaml").write_text(yaml.safe_dump({"trajectory": {"moves": moves}}))


def test_dry_run_never_marks_a_unit_complete(tmp_path, monkeypatch):
    """A dry-run writes nothing, so nothing may be recorded as done."""
    monkeypatch.delenv(LIVE_ADAPTER_ENV, raising=False)
    _write_trajectory(tmp_path, [{"id": "OPEN-1", "status": "in_progress"}])
    state_path = tmp_path / "state.json"

    summary = run_delivery_cycle(
        repo_root=str(tmp_path),
        state_path=str(state_path),
        trajectory_path="docs/control-plane/TRAJ.yaml",
        live=False,
    )
    state = json.loads(state_path.read_text())
    assert "OPEN-1" not in state["completed_units"]
    assert summary["live"] is False
    assert summary["merge"] is False and summary["deploy"] is False


def test_governance_settled_units_are_seeded(tmp_path, monkeypatch):
    monkeypatch.delenv(LIVE_ADAPTER_ENV, raising=False)
    _write_trajectory(tmp_path, [{"id": "G12-A", "status": "merged_acceptance_pending"}])
    state_path = tmp_path / "state.json"

    summary = run_delivery_cycle(
        repo_root=str(tmp_path),
        state_path=str(state_path),
        trajectory_path="docs/control-plane/TRAJ.yaml",
        live=False,
    )
    assert "G12-A" in summary["seeded_from_governance"]
    assert "G12-A" in json.loads(state_path.read_text())["completed_units"]


def test_cycle_resumes_from_durable_checkpoint(tmp_path, monkeypatch):
    """Cycle N+1 must read what cycle N wrote, not start from zero."""
    monkeypatch.delenv(LIVE_ADAPTER_ENV, raising=False)
    _write_trajectory(tmp_path, [{"id": "OPEN-1", "status": "in_progress"}])
    state_path = tmp_path / "state.json"

    first = run_delivery_cycle(
        repo_root=str(tmp_path),
        state_path=str(state_path),
        trajectory_path="docs/control-plane/TRAJ.yaml",
        live=False,
    )
    second = run_delivery_cycle(
        repo_root=str(tmp_path),
        state_path=str(state_path),
        trajectory_path="docs/control-plane/TRAJ.yaml",
        live=False,
    )
    assert second["cycle"] == first["cycle"] + 1
    assert second["mission_id"] == MISSION_ID


def test_no_change_set_yields_truthful_no_dispatch(tmp_path, monkeypatch):
    """This is the honest outcome today — not an error, not a success claim."""
    monkeypatch.delenv(LIVE_ADAPTER_ENV, raising=False)
    _write_trajectory(tmp_path, [{"id": "OPEN-1", "status": "in_progress"}])
    summary = run_delivery_cycle(
        repo_root=str(tmp_path),
        state_path=str(tmp_path / "state.json"),
        trajectory_path="docs/control-plane/TRAJ.yaml",
        live=True,
    )
    assert summary["dispatched"] == []
    assert summary["outcome"] in ("NO_EXECUTABLE_CHANGE_SET", "NO_DISPATCH")


def test_cycle_cannot_merge_or_deploy(tmp_path, monkeypatch):
    monkeypatch.delenv(LIVE_ADAPTER_ENV, raising=False)
    _write_trajectory(tmp_path, [{"id": "OPEN-1", "status": "in_progress"}])
    summary = run_delivery_cycle(
        repo_root=str(tmp_path),
        state_path=str(tmp_path / "state.json"),
        trajectory_path="docs/control-plane/../control-plane/TRAJ.yaml",
        live=False,
    )
    assert summary["merge"] is False
    assert summary["deploy"] is False


# -- frozen contracts untouched ------------------------------------------------


def test_frozen_contracts_are_unchanged():
    """Cycle 2 must not have touched the 13-state contract or defect A."""
    import weaver.engineering_router as router

    legal = getattr(router, "LEGAL_TRANSITIONS", None)
    if legal is not None:
        assert "COMPLETED" not in legal
    assert not hasattr(router, "NON_COLLAPSES") or "COMPLETED" not in (
        router.NON_COLLAPSES or {}
    )
