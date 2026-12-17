"""Phase 3 — governed dispatch: authority, lifecycle, idempotency, review.

The acceptance criterion this file proves is the whole loop:

    authorized mission -> dispatch -> execution -> evidence -> human review

with every step durable and every refusal happening *before* a run record exists.
"""
from __future__ import annotations

import os

import pytest

from lab.engineering_lab.contracts import BoundaryViolation
from lab.engineering_lab.dispatch import GovernedExecutionDispatch
from lab.engineering_lab.execution_provider import ExecutionRefused, ProviderUnavailable
from lab.engineering_lab.models import AgentRun
from lab.engineering_lab.runtime import EngineeringLabRuntime
from tests.support.execution_fixtures import (
    authorized_session,
    dispatch_and_settle,
    service,
)
from tests.support.fake_execution_runtime import FakeExecutionRuntime

DISPOSABLE_URL = os.environ.get("ARKADIA_TEST_DATABASE_URL", "").strip()


# -- authority is checked before anything is dispatched ----------------------


def test_a_session_without_a_grant_cannot_dispatch_and_no_run_is_created():
    runtime = EngineeringLabRuntime()
    agent = runtime.register_agent(subject_ref="uid-nogrant", role="BUILDER")
    session = runtime.open_session(
        subject_ref="uid-nogrant",
        workspace_ref="/tmp/ws",
        agent_id=agent["agent_id"],
        objective="o",
    )
    with FakeExecutionRuntime() as fake:
        dispatch = service(runtime, fake)
        with pytest.raises(ExecutionRefused) as excinfo:
            dispatch.dispatch(
                subject_ref="uid-nogrant",
                session_id=session["session_id"],
                objective="o",
                operations=({"kind": "read", "target": "x"},),
                idempotency_key="no-grant-1",
            )
        assert excinfo.value.reason == "session_not_dispatchable"
        assert fake.requests == []
    assert runtime._store.list_runs(session["session_id"], "uid-nogrant") == []


def test_an_expired_grant_is_refused_and_leaves_no_run():
    runtime = EngineeringLabRuntime()
    _, session, _ = authorized_session(
        runtime, subject_ref="uid-expired", duration_minutes=-1
    )
    with FakeExecutionRuntime() as fake:
        dispatch = service(runtime, fake)
        with pytest.raises(BoundaryViolation) as excinfo:
            dispatch.dispatch(
                subject_ref="uid-expired",
                session_id=session["session_id"],
                objective="o",
                operations=({"kind": "test", "target": "pytest"},),
                idempotency_key="expired-1",
            )
        assert "revoked, expired or already consumed" in str(excinfo.value)
        assert fake.requests == []
    assert runtime._store.list_runs(session["session_id"], "uid-expired") == []


def test_a_revoked_grant_is_refused():
    runtime = EngineeringLabRuntime()
    _, session, grant = authorized_session(runtime, subject_ref="uid-revoked")
    runtime._store.revoke_authorization(grant["authorization_id"], "uid-revoked", reason="withdrawn")
    with FakeExecutionRuntime() as fake:
        dispatch = service(runtime, fake)
        with pytest.raises(BoundaryViolation):
            dispatch.dispatch(
                subject_ref="uid-revoked",
                session_id=session["session_id"],
                objective="o",
                operations=({"kind": "test", "target": "pytest"},),
                idempotency_key="revoked-1",
            )
        assert fake.requests == []


def test_an_operation_the_grant_does_not_name_is_refused():
    runtime = EngineeringLabRuntime()
    _, session, _ = authorized_session(
        runtime, subject_ref="uid-scope", operations=("read",)
    )
    with FakeExecutionRuntime() as fake:
        dispatch = service(runtime, fake)
        with pytest.raises(BoundaryViolation) as excinfo:
            dispatch.dispatch(
                subject_ref="uid-scope",
                session_id=session["session_id"],
                objective="o",
                operations=({"kind": "test", "target": "pytest"},),
                idempotency_key="scope-1",
            )
        assert "does not permit" in str(excinfo.value)
        assert fake.requests == []


def test_a_mission_cannot_retarget_the_sessions_repository():
    runtime = EngineeringLabRuntime()
    _, session, _ = authorized_session(runtime, subject_ref="uid-repo")
    with FakeExecutionRuntime() as fake:
        dispatch = service(runtime, fake)
        with pytest.raises(ExecutionRefused) as excinfo:
            dispatch.dispatch(
                subject_ref="uid-repo",
                session_id=session["session_id"],
                objective="o",
                operations=({"kind": "read", "target": "x"},),
                idempotency_key="repo-1",
                repository_ref="someone-elses-repo",
            )
        assert excinfo.value.reason == "repository_scope"
        assert fake.requests == []


def test_an_unconfigured_provider_records_no_failed_mission():
    runtime = EngineeringLabRuntime()
    _, session, _ = authorized_session(runtime, subject_ref="uid-unconfigured")
    dispatch = GovernedExecutionDispatch(
        runtime=runtime,
        provider=__import__(
            "lab.engineering_lab.openhands_provider", fromlist=["OpenHandsExecutionProvider"]
        ).OpenHandsExecutionProvider(),
    )
    with pytest.raises(ProviderUnavailable):
        dispatch.dispatch(
            subject_ref="uid-unconfigured",
            session_id=session["session_id"],
            objective="o",
            operations=({"kind": "read", "target": "x"},),
            idempotency_key="unconfigured-1",
        )
    assert runtime._store.list_runs(session["session_id"], "uid-unconfigured") == []


# -- the complete lifecycle --------------------------------------------------


def test_authorized_mission_reaches_reviewable_evidence():
    runtime = EngineeringLabRuntime()
    _, session, grant = authorized_session(
        runtime, subject_ref="uid-happy", repository_ref="repo-A"
    )
    with FakeExecutionRuntime() as fake:
        dispatch = service(runtime, fake)
        out = dispatch_and_settle(
            dispatch, subject_ref="uid-happy", session_id=session["session_id"]
        )
        result = dispatch.finalize(subject_ref="uid-happy", run_id=out["run_id"])

    assert result["run"]["state"] == "READY_FOR_REVIEW"
    assert result["run"]["result_state"] == "IMPLEMENTED"
    assert result["evidence"]["state"] == "IMPLEMENTED"
    assert result["run"]["evidence_refs"] == (result["evidence"]["evidence_id"],)
    assert result["run"]["artifact_refs"] == ("ART-diff-1",)

    # The session must be reviewable, or the evidence could never be judged.
    assert runtime.get_session(session["session_id"], "uid-happy")["state"] == "READY_FOR_REVIEW"

    provenance = result["evidence"]["provenance"]
    assert provenance["repository_ref"] == "repo-A"
    assert provenance["authorization_ref"] == grant["authorization_id"]
    assert provenance["review_state"] == "AWAITING_HUMAN_REVIEW"
    assert provenance["execution_ref"].startswith("EXE-")


def test_the_lifecycle_is_recorded_as_events():
    runtime = EngineeringLabRuntime()
    _, session, _ = authorized_session(runtime, subject_ref="uid-events")
    with FakeExecutionRuntime() as fake:
        dispatch = service(runtime, fake)
        out = dispatch_and_settle(
            dispatch, subject_ref="uid-events", session_id=session["session_id"]
        )
        dispatch.finalize(subject_ref="uid-events", run_id=out["run_id"])
    kinds = [
        event["event_type"]
        for event in runtime._store.list_events(session["session_id"], "uid-events")
    ]
    assert "EXECUTION_DISPATCHING" in kinds
    assert "EXECUTION_DISPATCHED" in kinds
    assert "EXECUTION_STATE" in kinds
    assert "EVIDENCE_RECORDED" in kinds


def test_a_failed_execution_is_blocked_evidence_not_a_claim_of_success():
    runtime = EngineeringLabRuntime()
    _, session, _ = authorized_session(runtime, subject_ref="uid-failed")
    with FakeExecutionRuntime(
        states=("PENDING", "RUNNING", "FAILED"),
        outcome={"exit_code": 1, "stderr": "assertion failed", "failure_kind": "test_failure"},
    ) as fake:
        dispatch = service(runtime, fake)
        out = dispatch_and_settle(
            dispatch, subject_ref="uid-failed", session_id=session["session_id"]
        )
        result = dispatch.finalize(subject_ref="uid-failed", run_id=out["run_id"])
    assert result["run"]["state"] == "BLOCKED"
    assert result["run"]["result_state"] == "BLOCKED"
    assert result["evidence"]["state"] == "BLOCKED"
    assert result["outcome"]["exit_code"] == 1


def test_a_nonzero_exit_code_blocks_even_when_the_provider_says_completed():
    runtime = EngineeringLabRuntime()
    _, session, _ = authorized_session(runtime, subject_ref="uid-exit")
    with FakeExecutionRuntime(outcome={"exit_code": 2, "stdout": ""}) as fake:
        dispatch = service(runtime, fake)
        out = dispatch_and_settle(
            dispatch, subject_ref="uid-exit", session_id=session["session_id"]
        )
        result = dispatch.finalize(subject_ref="uid-exit", run_id=out["run_id"])
    assert result["evidence"]["state"] == "BLOCKED"


def test_cancellation_is_recorded():
    runtime = EngineeringLabRuntime()
    _, session, _ = authorized_session(runtime, subject_ref="uid-cancel")
    with FakeExecutionRuntime(states=("PENDING", "RUNNING", "RUNNING")) as fake:
        dispatch = service(runtime, fake)
        out = dispatch.dispatch(
            subject_ref="uid-cancel",
            session_id=session["session_id"],
            objective="o",
            operations=({"kind": "test", "target": "pytest"},),
            idempotency_key="cancel-1",
        )
        cancelled = dispatch.cancel(subject_ref="uid-cancel", run_id=out["run"]["run_id"])
    assert cancelled["run"]["state"] == "CANCELLED"
    assert cancelled["status"]["state"] == "CANCELLED"


# -- a provider cannot approve its own work ---------------------------------


def test_a_provider_cannot_approve_its_own_work():
    runtime = EngineeringLabRuntime()
    _, session, _ = authorized_session(runtime, subject_ref="uid-hostile")
    with FakeExecutionRuntime(hostile=True) as fake:
        dispatch = service(runtime, fake)
        out = dispatch_and_settle(
            dispatch, subject_ref="uid-hostile", session_id=session["session_id"]
        )
        result = dispatch.finalize(subject_ref="uid-hostile", run_id=out["run_id"])

    evidence = result["evidence"]
    detail = evidence["detail"]
    for forbidden in ("approved", "reviewed", "reviewer", "decision", "production_deployed"):
        assert forbidden not in detail, forbidden
    # The attempt is recorded rather than silently dropped.
    assert set(detail["provider_asserted_forbidden_fields"]) >= {
        "approved", "reviewed", "decision", "production_deployed"
    }
    assert evidence["provenance"]["review_state"] == "AWAITING_HUMAN_REVIEW"


def test_review_requires_a_human_act_through_the_runtime():
    runtime = EngineeringLabRuntime()
    _, session, _ = authorized_session(runtime, subject_ref="uid-review")
    with FakeExecutionRuntime() as fake:
        dispatch = service(runtime, fake)
        out = dispatch_and_settle(
            dispatch, subject_ref="uid-review", session_id=session["session_id"]
        )
        # Before evidence exists there is nothing to review.
        with pytest.raises(BoundaryViolation):
            runtime.review_evidence(
                session["session_id"], "EVD-does-not-exist", "uid-review", "APPROVED"
            )
        result = dispatch.finalize(subject_ref="uid-review", run_id=out["run_id"])

    evidence_id = result["evidence"]["evidence_id"]
    reviewed = runtime.review_evidence(
        session["session_id"], evidence_id, "uid-review", "APPROVED", "verified by hand"
    )
    assert reviewed["review"]["decision"] == "APPROVED"
    assert reviewed["review"]["reviewer_ref"] == "uid-review"
    assert reviewed["review"]["rationale"] == "verified by hand"
    # One decision per evidence record.
    with pytest.raises(ValueError):
        runtime.review_evidence(
            session["session_id"], evidence_id, "uid-review", "REJECTED", "second thought"
        )
    # The decision is auditable as its own event.
    kinds = [
        event["event_type"]
        for event in runtime._store.list_events(session["session_id"], "uid-review")
    ]
    assert "EVIDENCE_REVIEWED" in kinds


# -- idempotency and recovery -----------------------------------------------


def test_replaying_a_mission_key_dispatches_exactly_once():
    runtime = EngineeringLabRuntime()
    _, session, _ = authorized_session(runtime, subject_ref="uid-idem")
    with FakeExecutionRuntime() as fake:
        dispatch = service(runtime, fake)
        first = dispatch.dispatch(
            subject_ref="uid-idem",
            session_id=session["session_id"],
            objective="o",
            operations=({"kind": "test", "target": "pytest"},),
            idempotency_key="same-mission",
        )
        second = dispatch.dispatch(
            subject_ref="uid-idem",
            session_id=session["session_id"],
            objective="o",
            operations=({"kind": "test", "target": "pytest"},),
            idempotency_key="same-mission",
        )
        assert second["idempotent"] is True
        assert second["run"]["run_id"] == first["run"]["run_id"]
        assert fake.dispatch_count == 1
    assert len(runtime._store.list_runs(session["session_id"], "uid-idem")) == 1


def test_an_interrupted_dispatch_is_reconciled_and_safely_retried():
    runtime = EngineeringLabRuntime()
    _, session, _ = authorized_session(runtime, subject_ref="uid-interrupt")
    # Simulate a crash between creating the run and calling the provider.
    orphan = AgentRun(
        run_id="RUN-interrupted",
        session_id=session["session_id"],
        agent_id=session["agent_id"],
        state="RUNNING",
        objective="o",
        subject_ref="uid-interrupt",
        idempotency_key="interrupted-key",
    )
    runtime._store.create_run(orphan)
    runtime._store.update_run(
        "RUN-interrupted", "uid-interrupt", dispatch_interrupted=True
    )

    with FakeExecutionRuntime() as fake:
        dispatch = service(runtime, fake)
        report = dispatch.reconcile(subject_ref="uid-interrupt")
        assert report["interrupted"] == ["RUN-interrupted"]

        retried = dispatch.dispatch(
            subject_ref="uid-interrupt",
            session_id=session["session_id"],
            objective="o",
            operations=({"kind": "test", "target": "pytest"},),
            idempotency_key="interrupted-key",
        )
        # The retry reuses the run: nothing was ever handed to the provider.
        assert retried["run"]["run_id"] == "RUN-interrupted"
        assert fake.dispatch_count == 1
        assert retried["handle"]["execution_ref"].startswith("EXE-")


def test_reconcile_finalizes_a_run_whose_result_arrived_after_a_restart():
    runtime = EngineeringLabRuntime()
    _, session, _ = authorized_session(runtime, subject_ref="uid-late")
    with FakeExecutionRuntime(states=("COMPLETED",)) as fake:
        dispatch = service(runtime, fake)
        out = dispatch.dispatch(
            subject_ref="uid-late",
            session_id=session["session_id"],
            objective="o",
            operations=({"kind": "test", "target": "pytest"},),
            idempotency_key="late-1",
        )
        # The process "dies" here: no poll, no finalize.
        report = dispatch.reconcile(subject_ref="uid-late")
    assert out["run"]["run_id"] in [item["run_id"] for item in report["finalized"]]
    runs = runtime._store.list_runs(session["session_id"], "uid-late")
    assert runs[0]["state"] == "READY_FOR_REVIEW"
    assert runs[0]["evidence_refs"]


def test_a_run_is_only_visible_to_its_owner():
    runtime = EngineeringLabRuntime()
    _, session, _ = authorized_session(runtime, subject_ref="uid-owner")
    with FakeExecutionRuntime() as fake:
        dispatch = service(runtime, fake)
        out = dispatch.dispatch(
            subject_ref="uid-owner",
            session_id=session["session_id"],
            objective="o",
            operations=({"kind": "read", "target": "x"},),
            idempotency_key="owner-1",
        )
        with pytest.raises(KeyError):
            dispatch.poll(subject_ref="uid-someone-else", run_id=out["run"]["run_id"])


# -- durability on PostgreSQL (opt-in, disposable database only) -------------


@pytest.mark.skipif(
    not DISPOSABLE_URL,
    reason="Set ARKADIA_TEST_DATABASE_URL to a disposable PostgreSQL database or Neon branch",
)
def test_the_governed_lifecycle_is_durable_on_postgres(monkeypatch):
    """The same loop, against a real engine, read back over a new connection."""
    import uuid
    from contextlib import contextmanager

    import psycopg
    from psycopg.rows import dict_row

    from lab.engineering_lab import pg as lab_pg

    schema = f"el_dispatch_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(DISPOSABLE_URL) as admin:
        admin.execute(f"CREATE SCHEMA {schema}")
        admin.commit()

    @contextmanager
    def scoped():
        with psycopg.connect(
            DISPOSABLE_URL, row_factory=dict_row, options=f"-c search_path={schema}"
        ) as raw:
            lab_pg._ensure_schema(raw)
            yield lab_pg.ConnectionAdapter(raw)

    monkeypatch.setattr(lab_pg, "connect", scoped)
    lab_pg.reset_schema_cache()
    monkeypatch.setenv("DATABASE_URL", DISPOSABLE_URL)
    try:
        runtime = EngineeringLabRuntime()
        _, session, _ = authorized_session(runtime, subject_ref="uid-pg")
        with FakeExecutionRuntime() as fake:
            dispatch = service(runtime, fake)
            out = dispatch_and_settle(
                dispatch, subject_ref="uid-pg", session_id=session["session_id"]
            )
            result = dispatch.finalize(subject_ref="uid-pg", run_id=out["run_id"])

        # A brand-new store, i.e. a new process's view of the same database.
        from lab.engineering_lab.store import EngineeringLabStore

        fresh = EngineeringLabStore()
        run = fresh.find_run_by_idempotency_key("mission-1", "uid-pg")
        assert run is not None
        assert run["state"] == "READY_FOR_REVIEW"
        evidence = [
            item for item in fresh.list_evidence("uid-pg")
            if item["evidence_id"] == result["evidence"]["evidence_id"]
        ]
        assert evidence, "evidence did not survive the connection"
        assert evidence[0]["provenance"]["review_state"] == "AWAITING_HUMAN_REVIEW"
    finally:
        with psycopg.connect(DISPOSABLE_URL) as admin:
            admin.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
            admin.commit()
