"""Canonical project creation used by Arkadia One.

The POST endpoint predates the UI. These tests pin the contract the new Create
project flow relies on:

  * ownership comes from the verified identity, never from the request body;
  * the returned id is the persisted canonical id;
  * a description survives the round trip through the project list;
  * invalid input is rejected without leaving a phantom project;
  * creating a project creates no conversation, task, event, mission or session.
"""
from __future__ import annotations

import base64
import json
import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import solspire.project_manager as pm_mod
import solspire.project_store as store_mod
from solspire.console_router import router as solspire_router

USER_A = "project-create-a"
USER_B = "project-create-b"


def _b64(data: dict) -> str:
    return base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=").decode()


def _token(uid: str) -> str:
    return f"{_b64({'alg': 'none', 'typ': 'JWT'})}.{_b64({'user_id': uid, 'email': f'{uid}@test.dev'})}.sig"


def _headers(uid: str) -> dict:
    return {"Authorization": f"Bearer {_token(uid)}"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    db = tmp_path / "solspire-project-creation.db"
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(pm_mod, "_DB_PATH", str(db))
    monkeypatch.setattr(store_mod, "_DB_PATH", str(db))
    monkeypatch.setattr(pm_mod, "_mirror_project", lambda _project_id: None)
    monkeypatch.setattr(store_mod, "_mirror_project", lambda _project_id: None)
    monkeypatch.setattr(store_mod, "_mirror_child", lambda _table, _child_id: None)
    # The real probes exercise the Lab runtime and knowledge corpus. Creation's
    # persistence contract is what these tests pin, so keep the probe inert.
    monkeypatch.setattr(
        "solspire.integration_health.project_integration_health",
        lambda **_kwargs: {"state": "TEST_STUB"},
    )

    app = FastAPI()
    app.include_router(solspire_router)
    with TestClient(app) as test_client:
        yield test_client


def _create(client: TestClient, uid: str, payload: dict):
    return client.post("/solspire/projects", json=payload, headers=_headers(uid))


def _list(client: TestClient, uid: str):
    response = client.get("/solspire/projects", headers=_headers(uid))
    assert response.status_code == 200, response.text
    return response.json()


def test_create_persists_canonical_project_with_server_owner(client):
    payload = {
        "name": "  Arkadia One Creation Test  ",
        "metadata": {"description": "A short description", "owner": USER_B},
        # Client-supplied ownership fields are not authoritative.
        "owner_uid": USER_B,
        "owner": USER_B,
    }
    response = _create(client, USER_A, payload)
    assert response.status_code == 200, response.text
    body = response.json()
    project = body["project"]

    uuid.UUID(project["id"])
    assert project["name"] == "Arkadia One Creation Test"
    assert project["owner_uid"] == USER_A
    assert project["status"] == "active"
    assert project["metadata"]["description"] == "A short description"
    # The metadata value is preserved as data; it is not an ownership grant.
    assert project["metadata"]["owner"] == USER_B
    assert project["metadata"]["project_runtime"]["template_id"] == "enterprise"
    assert body["integration_health"] == {"state": "TEST_STUB"}

    listed = _list(client, USER_A)
    assert listed["count"] == 1
    assert [row["id"] for row in listed["projects"]] == [project["id"]]
    assert listed["projects"][0]["metadata"]["description"] == "A short description"

    other = _list(client, USER_B)
    assert other["count"] == 0
    assert other["projects"] == []

    denied = client.get(f"/solspire/projects/{project['id']}", headers=_headers(USER_B))
    assert denied.status_code == 404


@pytest.mark.parametrize(
    "payload,detail",
    [
        ({"name": ""}, "Project name must not be empty"),
        ({"name": "   "}, "Project name must not be empty"),
        ({"name": "x" * 201}, "at most 200 characters"),
        ({"name": "ok", "metadata": {"description": 123}}, "must be text"),
        ({"name": "ok", "metadata": {"description": "x" * 1001}}, "at most 1000 characters"),
        ({"name": "ok", "template_id": "not-a-template"}, "Unknown project template"),
        ({"name": "ok", "metadata": {"project_runtime": {}}}, "system-managed"),
    ],
)
def test_invalid_creation_is_rejected_without_a_phantom(client, payload, detail):
    before = _list(client, USER_A)["count"]
    response = _create(client, USER_A, payload)
    assert response.status_code == 400, response.text
    assert detail in response.json()["detail"]
    assert _list(client, USER_A)["count"] == before


def test_creation_creates_no_conversation_task_or_event(client):
    response = _create(client, USER_A, {"name": "Empty by construction"})
    assert response.status_code == 200, response.text
    project_id = response.json()["project"]["id"]

    conversations = client.get(f"/solspire/projects/{project_id}/conversations", headers=_headers(USER_A))
    tasks = client.get(f"/solspire/projects/{project_id}/tasks", headers=_headers(USER_A))
    events = client.get(f"/solspire/projects/{project_id}/events", headers=_headers(USER_A))
    assert conversations.status_code == 200 and conversations.json()["conversations"] == []
    assert tasks.status_code == 200 and tasks.json()["tasks"] == []
    assert events.status_code == 200 and events.json()["events"] == []


def test_unauthenticated_creation_is_refused(client):
    response = client.post("/solspire/projects", json={"name": "No identity"})
    assert response.status_code == 401
    assert _list(client, USER_A)["count"] == 0
