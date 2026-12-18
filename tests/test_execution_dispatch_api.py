"""EL-11 dispatch transport guards.

The dispatch routes are transport only: they must not become an authority path.
These guards assert the properties that would be lost if the transport grew a
lifecycle of its own — authentication, subject scoping, refusal before a run
exists, and a finalize that stops at human review instead of approving.
"""
from __future__ import annotations

import base64
import json
import os
import tempfile

import pytest

_STATE = tempfile.mkdtemp(prefix="exec_dispatch_api_")
os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("SOLSPIRE_DATA_DIR", _STATE)
os.environ.setdefault("ARKADIA_DB_PATH", os.path.join(_STATE, "knowledge.db"))

from api import execution_providers  # noqa: E402
from lab.engineering_lab.openhands_provider import OpenHandsExecutionProvider  # noqa: E402
from lab.engineering_lab.runtime import get_runtime  # noqa: E402
from lab.engineering_lab.store import get_store  # noqa: E402
from tests.support.execution_fixtures import authorized_session  # noqa: E402
from tests.support.fake_execution_runtime import FakeExecutionRuntime  # noqa: E402

OWNER = "uid-dispatch-owner"
OTHER = "uid-dispatch-other"


def _headers(uid: str) -> dict[str, str]:
    payload = base64.urlsafe_b64encode(
        json.dumps({"uid": uid, "user_id": uid, "email": f"{uid}@example.test"}).encode()
    ).decode().rstrip("=")
    return {"Authorization": f"Bearer header.{payload}.signature"}


@pytest.fixture()
def client():
    from fastapi.testclient import TestClient

    from api.main import app

    return TestClient(app)


@pytest.fixture()
def unconfigured_provider():
    """The real composition root, with no runtime configured."""
    execution_providers.reset_execution_provider()
    yield
    execution_providers.reset_execution_provider()


def test_dispatch_requires_authentication(client, unconfigured_provider):
    response = client.post(
        "/api/lab/engineering/sessions/SES-unknown/dispatch", json={"objective": "x"}
    )
    assert response.status_code == 401


def test_an_unconfigured_provider_refuses_before_a_run_exists(
    client, unconfigured_provider
):
    _, session, _ = authorized_session(get_runtime(), subject_ref=OWNER)
    response = client.post(
        f"/api/lab/engineering/sessions/{session['session_id']}/dispatch",
        json={
            "objective": "ship it",
            "operations": [{"kind": "test", "target": "pytest"}],
            "idempotency_key": "mission-unconfigured",
        },
        headers=_headers(OWNER),
    )
    assert response.status_code == 503, response.text
    assert get_store().list_runs(session["session_id"], OWNER) == []


def test_dispatch_is_subject_scoped(client, unconfigured_provider):
    _, session, _ = authorized_session(get_runtime(), subject_ref=OWNER)
    response = client.post(
        f"/api/lab/engineering/sessions/{session['session_id']}/dispatch",
        json={
            "objective": "ship it",
            "operations": [{"kind": "test", "target": "pytest"}],
            "idempotency_key": "mission-other",
        },
        headers=_headers(OTHER),
    )
    # Another subject cannot even see the session, so it cannot dispatch it.
    assert response.status_code == 404, response.text
    assert get_store().list_runs(session["session_id"], OWNER) == []


def test_the_governed_loop_stops_at_human_review(client):
    with FakeExecutionRuntime() as fake:
        execution_providers.register_execution_provider(
            OpenHandsExecutionProvider(base_url=fake.base_url, token=fake.token)
        )
        try:
            _, session, _ = authorized_session(get_runtime(), subject_ref=OWNER)
            session_id = session["session_id"]

            dispatched = client.post(
                f"/api/lab/engineering/sessions/{session_id}/dispatch",
                json={
                    "objective": "ship the feature",
                    "operations": [{"kind": "test", "target": "pytest"}],
                    "idempotency_key": "mission-http",
                },
                headers=_headers(OWNER),
            )
            assert dispatched.status_code == 200, dispatched.text
            run_id = dispatched.json()["run"]["run_id"]

            # Poll until the provider reports a terminal state; a single poll
            # reads an in-flight run and finalizing it would record BLOCKED.
            for _ in range(8):
                polled = client.get(
                    f"/api/lab/engineering/runs/{run_id}", headers=_headers(OWNER)
                )
                assert polled.status_code == 200, polled.text
                if polled.json()["status"]["state"] in ("COMPLETED", "FAILED", "CANCELLED"):
                    break

            finalized = client.post(
                f"/api/lab/engineering/runs/{run_id}/finalize", headers=_headers(OWNER)
            )
            assert finalized.status_code == 200, finalized.text
            body = finalized.json()
            assert body["run"]["state"] == "READY_FOR_REVIEW"
            evidence = body["evidence"]
            # Finalizing records the outcome. It never approves it.
            assert "review" not in evidence
            assert evidence["provenance"]["review_state"] == "AWAITING_HUMAN_REVIEW"

            # Another subject cannot read the run at all.
            hidden = client.get(
                f"/api/lab/engineering/runs/{run_id}", headers=_headers(OTHER)
            )
            assert hidden.status_code == 404, hidden.text
        finally:
            execution_providers.reset_execution_provider()


def test_the_routes_cannot_approve_anything():
    """A transport that could approve would duplicate the human review route."""
    import api.lab_routes as lab_routes

    source = lab_routes.__loader__.get_source(lab_routes.__name__)
    dispatch_block = source[source.index("class DispatchBody") :]
    dispatch_block = dispatch_block[: dispatch_block.index("class NAtlasRunBody")]
    for forbidden in ("review_evidence", "APPROVED", "record_evidence_review"):
        assert forbidden not in dispatch_block, (
            f"the dispatch transport must not reach {forbidden}"
        )
