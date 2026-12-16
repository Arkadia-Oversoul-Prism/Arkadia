"""Authenticated, durable human review of Engineering Lab evidence."""

from __future__ import annotations

import pytest

from lab.engineering_lab.contracts import BoundaryViolation, EvidenceRecord
from lab.engineering_lab.runtime import EngineeringLabRuntime
from lab.engineering_lab.store import EngineeringLabStore


def test_evidence_review_is_persisted_with_an_audit_event(tmp_path, monkeypatch):
    import lab.engineering_lab.store as store_module

    monkeypatch.setattr(store_module, "_DB_PATH", str(tmp_path / "lab.db"))
    store = EngineeringLabStore()
    evidence = EvidenceRecord(
        evidence_id="EVD-1",
        subject_ref="uid-1",
        workspace_ref="WS-1",
        run_ref="RUN-1",
        state="IMPLEMENTED",
        summary="read-only observation",
        detail={"observations": [{"kind": "git_status", "ok": True}]},
        timestamp_utc="2026-12-16T18:00:00+00:00",
        provenance={"session_id": "SES-1"},
    )
    store.save_evidence(evidence)

    reviewed = store.record_evidence_review(
        evidence_id="EVD-1",
        subject_ref="uid-1",
        session_id="SES-1",
        decision="APPROVED",
        rationale="Observed result matches the stated objective.",
    )

    assert reviewed["state"] == "IMPLEMENTED"  # result classification is not overwritten
    assert reviewed["review"]["decision"] == "APPROVED"
    assert reviewed["review"]["reviewer_ref"] == "uid-1"
    assert reviewed["review"]["reviewed_at"]
    assert reviewed["review"]["rationale"].startswith("Observed result")
    events = store.list_events("SES-1", "uid-1")
    assert len(events) == 1
    assert events[0]["event_type"] == "EVIDENCE_REVIEWED"
    assert events[0]["run_id"] == "RUN-1"
    assert events[0]["payload"]["evidence_id"] == "EVD-1"
    assert events[0]["payload"]["decision"] == "APPROVED"

    with pytest.raises(ValueError, match="already has"):
        store.record_evidence_review(
            evidence_id="EVD-1",
            subject_ref="uid-1",
            session_id="SES-1",
            decision="REJECTED",
        )


def test_runtime_review_requires_ready_session_and_session_linked_evidence():
    class FakeStore:
        def __init__(self):
            self.session = {"session_id": "SES-1", "state": "READY_FOR_REVIEW"}
            self.runs = [{"run_id": "RUN-1"}]
            self.evidence = [{"evidence_id": "EVD-1", "run_ref": "RUN-1"}]
            self.recorded = None

        def get_session(self, session_id, subject_ref):
            return self.session if session_id == "SES-1" and subject_ref == "uid-1" else None

        def list_runs(self, session_id, subject_ref):
            return self.runs

        def list_evidence(self, subject_ref):
            return self.evidence

        def record_evidence_review(self, **kwargs):
            self.recorded = kwargs
            return {"evidence_id": kwargs["evidence_id"], "review": {"decision": kwargs["decision"]}}

    store = FakeStore()
    runtime = EngineeringLabRuntime(store=store)
    result = runtime.review_evidence("SES-1", "EVD-1", "uid-1", "REJECTED", "insufficient")
    assert result["review"]["decision"] == "REJECTED"
    assert store.recorded["session_id"] == "SES-1"

    store.session["state"] = "AUTHORIZED"
    with pytest.raises(BoundaryViolation, match="READY_FOR_REVIEW"):
        runtime.review_evidence("SES-1", "EVD-1", "uid-1", "APPROVED")

    store.session["state"] = "READY_FOR_REVIEW"
    with pytest.raises(KeyError, match="not found in this session"):
        runtime.review_evidence("SES-1", "EVD-OTHER", "uid-1", "APPROVED")
