"""Arkadia One vertical slice — backend boundary tests.

These exercise the real FastAPI routes with a test identity. They pin the
server-side facts the Arkadia One surface depends on:

* a project-bound session cannot execute before a human authorization;
* GIT_STATUS is not a bounded-task operation for a project session;
* the read-only repository observation requires a session-scoped grant that
  names ``git_status`` when a session id is supplied;
* the authorization is recorded as human-originated and merge/deploy prohibited.

Authentication is overridden with the same ``dependency_overrides`` pattern the
repository's own Lab boundary tests use. This is a test identity, not a
production credential.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

SUBJECT = "test-subject-arkadia-one"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    from api import auth as auth_mod
    from api import lab_routes
    from api.main import app
    from lab.engineering_lab import store as lab_store
    from solspire import project_manager, project_store, workspace_manager

    db = tmp_path / "solspire_projects.db"
    monkeypatch.setattr(project_manager, "_DB_PATH", str(db))
    monkeypatch.setattr(project_store, "_DB_PATH", str(db))
    monkeypatch.setattr(workspace_manager, "_DB_PATH", str(db))
    monkeypatch.setattr(lab_store, "_DB_PATH", str(db))

    app.dependency_overrides[auth_mod.require_auth] = lambda: {"uid": SUBJECT}
    app.dependency_overrides[lab_routes.require_lab_auth] = lambda: None
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(auth_mod.require_auth, None)
        app.dependency_overrides.pop(lab_routes.require_lab_auth, None)


def _project(client: TestClient, name: str) -> str:
    response = client.post("/solspire/projects", json={"name": name})
    assert response.status_code == 200, response.text
    return response.json()["project"]["id"]


def _workspace(client: TestClient) -> str:
    response = client.get("/solspire/workspace")
    assert response.status_code == 200, response.text
    return response.json()["workspace"]["id"]


def _agent(client: TestClient) -> str:
    response = client.post(
        "/api/lab/engineering/agents",
        json={"role": "SENTINEL", "display_name": "Arkadia One test agent"},
    )
    assert response.status_code == 200, response.text
    return response.json()["agent_id"]


def _session(client: TestClient) -> str:
    response = client.post(
        "/api/lab/engineering/sessions",
        json={
            "workspace_ref": _workspace(client),
            "agent_id": _agent(client),
            "objective": "read-only project inspection",
            "project_ref": _project(client, "Arkadia One project"),
        },
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["state"] == "PROPOSED"
    assert payload["project_ref"]
    return payload["session_id"]


def _authorize(client: TestClient, session_id: str, operations: list[str]) -> dict:
    response = client.post(
        f"/api/lab/engineering/sessions/{session_id}/authorize",
        json={"operations_allowed": operations, "duration_minutes": 60},
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_protected_mission_routes_reject_unauthenticated_callers():
    """No test-identity override: the real auth dependency must refuse."""
    from api.main import app

    bare = TestClient(app)
    repository = bare.get(
        "/api/lab/engineering/repository", params={"session_id": "SES-1"}
    )
    assert repository.status_code in (401, 403), repository.text

    create = bare.post(
        "/api/lab/engineering/sessions",
        json={
            "workspace_ref": "WS-1",
            "agent_id": "AGT-1",
            "objective": "unauthenticated",
            "project_ref": "PRJ-1",
        },
    )
    assert create.status_code in (401, 403), create.text


def test_project_session_cannot_execute_before_authorization(client):
    session_id = _session(client)
    response = client.post(
        f"/api/lab/engineering/sessions/{session_id}/execute",
        json={
            "objective": "read README",
            "operations": [{"kind": "read", "target": "README.md"}],
            "acceptance": ["read succeeds"],
            "requires_write": False,
        },
    )
    assert response.status_code == 403, response.text
    assert "explicit session-scoped human authorization" in response.json()["detail"]


def _execute_git_status(client: TestClient, session_id: str) -> dict:
    response = client.post(
        f"/api/lab/engineering/sessions/{session_id}/execute",
        json={
            "objective": "observe git status",
            "operations": [{"kind": "git_status", "target": ""}],
            "acceptance": ["status is observed"],
            "requires_write": False,
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_git_status_execution_persists_a_run_and_evidence(client):
    session_id = _session(client)
    _authorize(client, session_id, ["read", "list", "git_status"])

    result = _execute_git_status(client, session_id)
    assert result["state"] == "VERIFYING"
    assert result["result_state"] == "IMPLEMENTED"
    assert result["human_decision_required"] is True
    assert result["merge"] is False and result["deploy"] is False
    assert result["self_authorized"] is False

    observation = result["observations"][0]
    assert observation["kind"] == "git_status"
    assert observation["ok"] is True
    assert observation["observation"]["schema"] == "arkadia.lab.repository/1"
    assert observation["observation"]["scope"] == {
        "kind": "canonical_workspace_repository",
        "project_binding_role": "authorization_and_provenance_only",
        "selected_project_files_inspected": False,
    }
    assert "canonical workspace repository" in observation["observation"]["boundary"]
    assert "selected-project files are not inspected" in observation["observation"]["boundary"]

    view = client.get(f"/api/lab/engineering/sessions/{session_id}").json()
    assert view["session"]["state"] == "READY_FOR_REVIEW"
    assert view["session"]["project_ref"]
    assert view["session"]["workspace_ref"] == _workspace(client)
    assert [run["run_id"] for run in view["runs"]] == [result["run_id"]]
    assert view["runs"][0]["state"] == "VERIFYING"
    assert view["runs"][0]["result_state"] == "IMPLEMENTED"

    evidence = view["evidence"][-1]
    assert evidence["run_ref"] == result["run_id"]
    assert evidence["state"] == "IMPLEMENTED"
    assert evidence["provenance"]["project_ref"] == view["session"]["project_ref"]
    assert evidence["provenance"]["session_id"] == session_id
    assert evidence["detail"]["observations"][0]["kind"] == "git_status"
    assert evidence["detail"]["observations"][0]["observation"]["schema"] == (
        "arkadia.lab.repository/1"
    )


def test_git_status_execution_is_refused_before_authorization(client):
    session_id = _session(client)
    response = client.post(
        f"/api/lab/engineering/sessions/{session_id}/execute",
        json={
            "objective": "observe git status",
            "operations": [{"kind": "git_status", "target": ""}],
            "acceptance": ["status is observed"],
            "requires_write": False,
        },
    )
    assert response.status_code == 403, response.text
    assert "explicit session-scoped human authorization" in response.json()["detail"]


def test_git_status_execution_requires_a_grant_that_names_it(client):
    session_id = _session(client)
    _authorize(client, session_id, ["read", "list"])
    response = client.post(
        f"/api/lab/engineering/sessions/{session_id}/execute",
        json={
            "objective": "observe git status",
            "operations": [{"kind": "git_status", "target": ""}],
            "acceptance": ["status is observed"],
            "requires_write": False,
        },
    )
    assert response.status_code == 403, response.text
    assert "does not permit 'git_status'" in response.json()["detail"]


def test_git_status_execution_does_not_consult_the_isolated_worker(client, monkeypatch):
    session_id = _session(client)
    _authorize(client, session_id, ["git_status"])

    def _unexpected_worker():
        raise AssertionError("GIT_STATUS must not consult the isolated worker")

    monkeypatch.setattr("api.runtime_client.get_runtime_client", _unexpected_worker)
    result = _execute_git_status(client, session_id)
    assert result["observations"][0]["ok"] is True


def test_git_status_execution_is_not_repeatable_after_review_boundary(client):
    session_id = _session(client)
    _authorize(client, session_id, ["git_status"])
    _execute_git_status(client, session_id)

    response = client.post(
        f"/api/lab/engineering/sessions/{session_id}/execute",
        json={
            "objective": "observe git status again",
            "operations": [{"kind": "git_status", "target": ""}],
            "acceptance": ["status is observed"],
            "requires_write": False,
        },
    )
    assert response.status_code in (400, 403), response.text
    assert "must be AUTHORIZED or QUEUED" in response.json()["detail"]


def test_repository_git_status_requires_a_session_scoped_grant(client):
    session_id = _session(client)

    refused = client.get(
        "/api/lab/engineering/repository", params={"session_id": session_id}
    )
    assert refused.status_code == 403, refused.text
    assert "requires a linked human authorization" in refused.json()["detail"]

    _authorize(client, session_id, ["read", "list", "git_status"])
    observed = client.get(
        "/api/lab/engineering/repository", params={"session_id": session_id}
    )
    assert observed.status_code == 200, observed.text
    payload = observed.json()
    assert payload["schema"] == "arkadia.lab.repository/1"
    assert "canonical workspace repository" in payload["boundary"]
    assert "selected-project files are not inspected" in payload["boundary"]
    assert "repository" in payload and "changes" in payload and "diff" in payload


def test_repository_git_status_refuses_a_grant_that_does_not_name_it(client):
    session_id = _session(client)
    _authorize(client, session_id, ["read", "list"])
    refused = client.get(
        "/api/lab/engineering/repository", params={"session_id": session_id}
    )
    assert refused.status_code == 403, refused.text
    assert "does not permit 'git_status'" in refused.json()["detail"]


def test_repository_git_status_refuses_an_unknown_session(client):
    response = client.get(
        "/api/lab/engineering/repository", params={"session_id": "SES-does-not-exist"}
    )
    assert response.status_code == 404, response.text
    assert response.json()["detail"] == "session not found"


def test_repository_git_status_refuses_a_foreign_session(client):
    session_id = _session(client)
    _authorize(client, session_id, ["read", "list", "git_status"])
    from api import auth as auth_mod
    from api.main import app

    app.dependency_overrides[auth_mod.require_auth] = lambda: {"uid": "another-subject"}
    try:
        response = client.get(
            "/api/lab/engineering/repository", params={"session_id": session_id}
        )
    finally:
        app.dependency_overrides[auth_mod.require_auth] = lambda: {"uid": SUBJECT}
    assert response.status_code == 404, response.text
    assert response.json()["detail"] == "session not found"


def test_authorization_is_human_originated_and_merge_prohibited(client):
    session_id = _session(client)
    payload = _authorize(client, session_id, ["read", "list", "git_status"])
    authorization = payload["authorization"]
    assert authorization["originated_by"] == "human"
    assert authorization["scope_ref"] == session_id
    assert authorization["operations_allowed"] == ["read", "list", "git_status"]
    assert authorization["merge"] is False
    assert authorization["production"] is False
    assert authorization["merge_prohibited"] is True
    assert authorization["production_prohibited"] is True
    assert payload["session"]["state"] == "AUTHORIZED"
    assert payload["session"]["authorization_ref"] == authorization["authorization_id"]


def test_project_binding_refuses_a_non_canonical_workspace(client):
    response = client.post(
        "/api/lab/engineering/sessions",
        json={
            "workspace_ref": "workspace:engineering-lab-mission",
            "agent_id": _agent(client),
            "objective": "read-only project inspection",
            "project_ref": _project(client, "Mismatch project"),
        },
    )
    assert response.status_code == 409, response.text
    assert "Canonical workspace binding mismatch" in response.json()["detail"]
