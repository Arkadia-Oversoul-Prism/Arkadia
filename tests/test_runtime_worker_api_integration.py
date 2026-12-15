from __future__ import annotations

import base64
import json
import os
import tempfile
import threading
import uuid

import pytest

_STATE = tempfile.mkdtemp(prefix="runtime_worker_api_")
os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("SOLSPIRE_DATA_DIR", _STATE)
os.environ.setdefault("ARKADIA_DB_PATH", os.path.join(_STATE, "knowledge.db"))

from api.runtime_client import RuntimeClient  # noqa: E402
from runtime_worker.server import WorkerApp, WorkerConfig, WorkerHTTPServer  # noqa: E402

IMAGE = "registry.example/agent@sha256:" + "b" * 64
SECRET = "api-worker-secret"


def _token(uid: str) -> str:
    payload = base64.urlsafe_b64encode(
        json.dumps({"uid": uid, "user_id": uid, "email": f"{uid}@example.test"}).encode()
    ).decode().rstrip("=")
    return f"header.{payload}.signature"


def _headers(uid: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {_token(uid)}"}


@pytest.fixture()
def client():
    from fastapi.testclient import TestClient

    from api.main import app

    return TestClient(app)


@pytest.fixture()
def worker(tmp_path):
    config = WorkerConfig(
        worker_id="worker-test",
        signing_key=SECRET,
        key_id="worker-test",
        image_digest=IMAGE,
        work_root=str(tmp_path),
        health_cache_seconds=0,
    )
    app = WorkerApp(
        config,
        readiness=lambda: {
            "runtime_available": True,
            "image_present": True,
            "smoke_test_passed": True,
            "failure_reason": None,
        },
    )
    server = WorkerHTTPServer(("127.0.0.1", 0), app)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield RuntimeClient(
            base_url=f"http://127.0.0.1:{server.server_address[1]}",
            signing_key=SECRET,
            key_id="worker-test",
            image=IMAGE,
            timeout_seconds=5,
            health_timeout_seconds=5,
        )
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _project_and_session(client, *, authorize: bool = True, operations=("read", "list", "git_status")):
    from solspire.project_manager import get_project_manager
    from solspire.project_store import create_file

    uid = "worker-api-" + uuid.uuid4().hex[:8]
    project = get_project_manager().create("Worker API Project", owner_uid=uid)
    create_file(project.id, "README.md", "hello from the project\n")
    create_file(project.id, "src/app.py", "print('ok')\n")
    headers = _headers(uid)
    workspace = client.get("/solspire/workspace", headers=headers).json()["workspace"]["id"]
    agent = client.post("/api/lab/engineering/agents", headers=headers, json={"role": "SENTINEL"}).json()
    session = client.post(
        "/api/lab/engineering/sessions",
        headers=headers,
        json={
            "workspace_ref": workspace,
            "agent_id": agent["agent_id"],
            "objective": "worker integration probe",
            "project_ref": project.id,
        },
    ).json()
    if authorize:
        response = client.post(
            f"/api/lab/engineering/sessions/{session['session_id']}/authorize",
            headers=headers,
            json={"operations_allowed": list(operations)},
        )
        assert response.status_code == 200, response.text
    return uid, project.id, headers, session["session_id"]


def test_unauthenticated_execute_remains_401(client, worker, monkeypatch):
    monkeypatch.setattr("api.runtime_client.get_runtime_client", lambda: worker)
    response = client.post("/api/lab/engineering/sessions/SES-nope/execute", json={"operations": []})
    assert response.status_code == 401


def test_project_execution_without_authorization_remains_403(client, worker, monkeypatch):
    monkeypatch.setattr("api.runtime_client.get_runtime_client", lambda: worker)
    _, _, headers, session_id = _project_and_session(client, authorize=False)
    response = client.post(
        f"/api/lab/engineering/sessions/{session_id}/execute",
        headers=headers,
        json={
            "objective": "pre-auth refusal",
            "operations": [{"kind": "read", "target": "README.md"}],
        },
    )
    assert response.status_code == 403
    assert "authorization" in response.json()["detail"].lower()


def test_execute_without_a_bounded_operation_is_rejected(client, worker, monkeypatch):
    monkeypatch.setattr("api.runtime_client.get_runtime_client", lambda: worker)
    _, _, headers, session_id = _project_and_session(client)
    response = client.post(
        f"/api/lab/engineering/sessions/{session_id}/execute",
        headers=headers,
        json={"objective": "no bounded operation", "operations": []},
    )
    assert response.status_code == 400
    assert "READ, LIST or GIT_STATUS" in response.json()["detail"]


def test_worker_misconfiguration_returns_503_without_a_run(client, monkeypatch):
    from solspire.runtime_worker_client import RuntimeClient

    misconfigured = RuntimeClient(
        base_url="http://127.0.0.1:1",
        signing_key="",
        key_id="worker-test",
        image="",
    )
    monkeypatch.setattr("api.runtime_client.get_runtime_client", lambda: misconfigured)
    _, _, headers, session_id = _project_and_session(client)
    response = client.post(
        f"/api/lab/engineering/sessions/{session_id}/execute",
        headers=headers,
        json={"objective": "misconfigured", "operations": [{"kind": "read", "target": "README.md"}]},
    )
    assert response.status_code == 503
    assert "not configured" in response.json()["detail"]
    view = client.get(f"/api/lab/engineering/sessions/{session_id}", headers=headers).json()
    assert view["runs"] == []


def test_worker_rejects_traversal_target_before_creating_a_run(client, worker, monkeypatch):
    monkeypatch.setattr("api.runtime_client.get_runtime_client", lambda: worker)
    _, _, headers, session_id = _project_and_session(client)
    response = client.post(
        f"/api/lab/engineering/sessions/{session_id}/execute",
        headers=headers,
        json={"objective": "traversal", "operations": [{"kind": "read", "target": "../secret"}]},
    )
    assert response.status_code == 400
    assert "invalid operation target" in response.json()["detail"]
    view = client.get(f"/api/lab/engineering/sessions/{session_id}", headers=headers).json()
    assert view["runs"] == []


def test_worker_execution_records_observations_and_provenance(client, worker, monkeypatch):
    monkeypatch.setattr("api.runtime_client.get_runtime_client", lambda: worker)
    _, project_id, headers, session_id = _project_and_session(client)
    response = client.post(
        f"/api/lab/engineering/sessions/{session_id}/execute",
        headers=headers,
        json={
            "objective": "read the project snapshot",
            "operations": [
                {"kind": "read", "target": "README.md"},
                {"kind": "list", "target": "src/"},
            ],
            "acceptance": ["the bounded read-only operation is recorded"],
        },
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["state"] == "VERIFYING"
    assert result["result_state"] == "IMPLEMENTED"
    assert result["observations"][0]["content"].startswith("hello from the project")
    assert result["observations"][1]["entries"][0]["name"] == "app.py"
    assert result["human_decision_required"] is True
    assert result["merge"] is False and result["deploy"] is False

    view = client.get(f"/api/lab/engineering/sessions/{session_id}", headers=headers).json()
    assert view["session"]["state"] == "READY_FOR_REVIEW"
    evidence = view["evidence"][-1]
    assert evidence["state"] == "IMPLEMENTED"
    assert evidence["provenance"]["isolated_runtime"]["transport"] == "worker"
    assert evidence["provenance"]["isolated_runtime"]["worker_id"] == "worker-test"
    assert evidence["provenance"]["isolated_runtime"]["request_id"].startswith("REQ-")
    assert evidence["provenance"]["isolated_runtime"]["snapshot_digest"].startswith("sha256:")
    assert (
        evidence["provenance"]["isolated_runtime"]["materialized_digest"]
        == evidence["provenance"]["isolated_runtime"]["snapshot_digest"]
    )


def test_git_status_remains_on_the_canonical_api(client, worker, monkeypatch):
    monkeypatch.setattr("api.runtime_client.get_runtime_client", lambda: worker)
    _, _, headers, session_id = _project_and_session(client)
    response = client.get(
        f"/api/lab/engineering/repository?session_id={session_id}",
        headers=headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert "read-only" in body["boundary"]
    assert body["repository"]["status"] in {"observed", "empty", "unavailable"}


def test_out_of_scope_operations_are_rejected(client, worker, monkeypatch):
    monkeypatch.setattr("api.runtime_client.get_runtime_client", lambda: worker)
    _, _, headers, session_id = _project_and_session(client)
    response = client.post(
        f"/api/lab/engineering/sessions/{session_id}/execute",
        headers=headers,
        json={
            "objective": "write refused",
            "operations": [{"kind": "write", "target": "README.md", "content": "x"}],
            "requires_write": True,
        },
    )
    assert response.status_code == 409
    assert "read-only" in response.json()["detail"].lower()


def test_worker_outage_is_refused_before_a_run_and_preserves_the_session(client, monkeypatch):
    from api.runtime_client import RuntimeClient

    unreachable = RuntimeClient(
        base_url="http://127.0.0.1:1",
        signing_key=SECRET,
        key_id="worker-test",
        image=IMAGE,
        timeout_seconds=0.2,
        health_timeout_seconds=0.2,
    )
    monkeypatch.setattr("api.runtime_client.get_runtime_client", lambda: unreachable)
    _, _, headers, session_id = _project_and_session(client)
    response = client.post(
        f"/api/lab/engineering/sessions/{session_id}/execute",
        headers=headers,
        json={
            "objective": "worker outage probe",
            "operations": [{"kind": "read", "target": "README.md"}],
        },
    )
    assert response.status_code == 503, response.text
    assert "not ready" in response.json()["detail"].lower()

    view = client.get(f"/api/lab/engineering/sessions/{session_id}", headers=headers).json()
    assert view["session"]["state"] == "AUTHORIZED", "a worker outage must not consume the authorization"
    assert view["runs"] == []


def test_execution_time_worker_failure_records_blocked_evidence(client, worker, monkeypatch):
    from api.runtime_client import RuntimeClient, RuntimeWorkerError

    monkeypatch.setattr("api.runtime_client.get_runtime_client", lambda: worker)
    monkeypatch.setattr(
        RuntimeClient,
        "execute_snapshot",
        lambda self, **kwargs: (_ for _ in ()).throw(
            RuntimeWorkerError("worker dropped after readiness", failure_kind="worker_unavailable")
        ),
    )
    _, _, headers, session_id = _project_and_session(client)
    response = client.post(
        f"/api/lab/engineering/sessions/{session_id}/execute",
        headers=headers,
        json={"objective": "execution race", "operations": [{"kind": "read", "target": "README.md"}]},
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["state"] == "BLOCKED"
    assert result["result_state"] == "BLOCKED"
    assert result["failure_kind"] == "worker_unavailable"
    view = client.get(f"/api/lab/engineering/sessions/{session_id}", headers=headers).json()
    assert view["session"]["state"] == "AUTHORIZED"
    assert view["runs"][-1]["failure_kind"] == "worker_unavailable"
    assert view["evidence"][-1]["state"] == "BLOCKED"
    assert view["evidence"][-1]["detail"]["observations"] == []


def test_worker_recovery_allows_the_same_session_to_execute(client, worker, monkeypatch):
    monkeypatch.setattr("api.runtime_client.get_runtime_client", lambda: worker)
    _, _, headers, session_id = _project_and_session(client)

    from api.runtime_client import RuntimeClient

    unreachable = RuntimeClient(
        base_url="http://127.0.0.1:1",
        signing_key=SECRET,
        key_id="worker-test",
        image=IMAGE,
        timeout_seconds=0.2,
        health_timeout_seconds=0.2,
    )
    monkeypatch.setattr("api.runtime_client.get_runtime_client", lambda: unreachable)
    first = client.post(
        f"/api/lab/engineering/sessions/{session_id}/execute",
        headers=headers,
        json={"objective": "outage", "operations": [{"kind": "read", "target": "README.md"}]},
    )
    assert first.status_code == 503, first.text

    monkeypatch.setattr("api.runtime_client.get_runtime_client", lambda: worker)
    second = client.post(
        f"/api/lab/engineering/sessions/{session_id}/execute",
        headers=headers,
        json={"objective": "recovery", "operations": [{"kind": "read", "target": "README.md"}]},
    )
    assert second.status_code == 200, second.text
    assert second.json()["state"] == "VERIFYING"
    assert second.json()["result_state"] == "IMPLEMENTED"


def test_worker_not_ready_is_refused_before_a_run(client, worker, monkeypatch):
    monkeypatch.setattr("api.runtime_client.get_runtime_client", lambda: worker)
    monkeypatch.setattr(
        "solspire.runtime_worker_client.RuntimeClient.readiness_problems",
        lambda self: ["worker check 'work_root_writable' is not satisfied"],
    )
    _, _, headers, session_id = _project_and_session(client)
    response = client.post(
        f"/api/lab/engineering/sessions/{session_id}/execute",
        headers=headers,
        json={"objective": "not ready", "operations": [{"kind": "read", "target": "README.md"}]},
    )
    assert response.status_code == 503, response.text
    assert "work_root_writable" in response.json()["detail"]
    view = client.get(f"/api/lab/engineering/sessions/{session_id}", headers=headers).json()
    assert view["runs"] == []
    assert view["session"]["state"] == "AUTHORIZED"
