"""SolSpire conversation archive is scoped to its owning project.

`DELETE /solspire/projects/{project_id}/conversations/{conv_id}` authenticates
the caller and proves they own the project in the path. Before this guard the
store then archived the conversation by its own id alone, so a caller
authorized for one project could archive a conversation belonging to another
project — including a second project owned by the same user.

The store now requires both identifiers, the SQL predicate carries both, and
the API answers 404 for a conversation outside the authorized project without
touching the row or the durable mirror.

Auth seam: the canonical `api.auth.require_auth` dependency. With no
`FIREBASE_SERVICE_ACCOUNT_JSON` configured the layer runs in its documented
dev-mode and resolves the uid from an unsigned JWT, so these tests drive the
real dependency rather than replacing it.
"""
from __future__ import annotations

import base64
import json
import os
import tempfile

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import solspire.project_manager as pm_mod
import solspire.project_store as store_mod
from solspire import project_persistence
from solspire.console_router import router as solspire_router

USER_A = "archive-scope-user-a"
USER_B = "archive-scope-user-b"

_TMPDIR = tempfile.mkdtemp(prefix="arkadia_archive_scope_")
_DB = os.path.join(_TMPDIR, "solspire_projects.db")


def _b64(data: dict) -> str:
    return base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=").decode()


def _token(uid: str) -> str:
    return f"{_b64({'alg': 'none', 'typ': 'JWT'})}.{_b64({'user_id': uid, 'email': f'{uid}@test.dev'})}.sig"


def _headers(uid: str) -> dict:
    return {"Authorization": f"Bearer {_token(uid)}"}


@pytest.fixture(scope="module", autouse=True)
def _sandbox_db():
    old_pm, old_store = pm_mod._DB_PATH, store_mod._DB_PATH
    pm_mod._DB_PATH = store_mod._DB_PATH = _DB
    yield
    pm_mod._DB_PATH, store_mod._DB_PATH = old_pm, old_store


@pytest.fixture(scope="module")
def client():
    app = FastAPI()
    app.include_router(solspire_router)
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def projects(client):
    def create(name: str, uid: str) -> dict:
        r = client.post("/solspire/projects", json={"name": name}, headers=_headers(uid))
        assert r.status_code == 200, r.text
        return r.json()["project"]

    return {
        "a1": create("Archive A1", USER_A),
        "a2": create("Archive A2", USER_A),
        "b1": create("Archive B1", USER_B),
    }


def _create_conversation(client, project_id: str, uid: str, title: str) -> dict:
    r = client.post(
        f"/solspire/projects/{project_id}/conversations",
        json={"title": title},
        headers=_headers(uid),
    )
    assert r.status_code == 200, r.text
    return r.json()


def _conversation(client, project_id: str, conv_id: str, uid: str) -> dict:
    r = client.get(f"/solspire/projects/{project_id}/conversations", headers=_headers(uid))
    assert r.status_code == 200, r.text
    matches = [c for c in r.json()["conversations"] if c["id"] == conv_id]
    assert len(matches) == 1, f"conversation {conv_id} not listed for project {project_id}"
    return matches[0]


# ── Owner archives inside their own project ───────────────────────────────────

def test_owner_archives_a_conversation_in_their_own_project(client, projects):
    pid = projects["a1"]["id"]
    conv = _create_conversation(client, pid, USER_A, "own project conversation")

    r = client.delete(f"/solspire/projects/{pid}/conversations/{conv['id']}", headers=_headers(USER_A))
    assert r.status_code == 200, r.text
    assert r.json() == {"ok": True}

    assert _conversation(client, pid, conv["id"], USER_A)["status"] == "archived"


# ── Cross-project attempts ────────────────────────────────────────────────────

def test_owner_cannot_archive_a_conversation_from_another_of_their_projects(client, projects):
    """Same user, two projects: authorization on A1 must not reach A2's data."""
    a1, a2 = projects["a1"]["id"], projects["a2"]["id"]
    foreign = _create_conversation(client, a2, USER_A, "A2 conversation")

    r = client.delete(f"/solspire/projects/{a1}/conversations/{foreign['id']}", headers=_headers(USER_A))
    assert r.status_code == 404, r.text
    assert r.json() == {"detail": "Conversation not found"}

    assert _conversation(client, a2, foreign["id"], USER_A)["status"] == "active"


def test_cross_user_archive_stays_denied_at_the_project_boundary(client, projects):
    pid = projects["b1"]["id"]
    conv = _create_conversation(client, pid, USER_B, "B1 conversation")

    r = client.delete(f"/solspire/projects/{pid}/conversations/{conv['id']}", headers=_headers(USER_A))
    assert r.status_code == 404, r.text
    assert _conversation(client, pid, conv["id"], USER_B)["status"] == "active"


def test_conversation_is_byte_unchanged_after_a_cross_project_attempt(client, projects):
    a1, a2 = projects["a1"]["id"], projects["a2"]["id"]
    foreign = _create_conversation(client, a2, USER_A, "untouched A2 conversation")
    client.post(
        f"/solspire/projects/{a2}/conversations/{foreign['id']}/messages",
        json={"role": "user", "content": "SCOPE_CANARY_A2"},
        headers=_headers(USER_A),
    )
    before = _conversation(client, a2, foreign["id"], USER_A)

    r = client.delete(f"/solspire/projects/{a1}/conversations/{foreign['id']}", headers=_headers(USER_A))
    assert r.status_code == 404

    after = _conversation(client, a2, foreign["id"], USER_A)
    assert after == before
    assert after["status"] == "active"
    assert after["messages"][0]["content"] == "SCOPE_CANARY_A2"


# ── Absent identifiers ────────────────────────────────────────────────────────

def test_nonexistent_conversation_in_own_project_returns_404(client, projects):
    pid = projects["a1"]["id"]
    r = client.delete(f"/solspire/projects/{pid}/conversations/does-not-exist", headers=_headers(USER_A))
    assert r.status_code == 404, r.text
    assert r.json() == {"detail": "Conversation not found"}


def test_nonexistent_project_returns_404(client):
    r = client.delete(
        "/solspire/projects/does-not-exist/conversations/also-missing",
        headers=_headers(USER_A),
    )
    assert r.status_code == 404, r.text
    assert r.json() == {"detail": "Project not found"}


# ── Durable mirror only after a scoped update ─────────────────────────────────

def test_failed_scope_check_does_not_mirror_the_conversation(client, projects, monkeypatch):
    calls: list[tuple[str, str]] = []

    def record(table: str, child_id: str) -> bool:
        calls.append((table, child_id))
        return True

    monkeypatch.setattr(project_persistence, "mirror_by_child", record)

    a1, a2 = projects["a1"]["id"], projects["a2"]["id"]
    foreign = _create_conversation(client, a2, USER_A, "no mirror on denial")
    calls.clear()

    denied = client.delete(f"/solspire/projects/{a1}/conversations/{foreign['id']}", headers=_headers(USER_A))
    assert denied.status_code == 404
    assert calls == [], "a denied scope check must not mirror"

    own = _create_conversation(client, a1, USER_A, "mirror on success")
    calls.clear()

    accepted = client.delete(f"/solspire/projects/{a1}/conversations/{own['id']}", headers=_headers(USER_A))
    assert accepted.status_code == 200
    assert calls == [("project_conversations", own["id"])], "a scoped update must mirror exactly once"


# ── Store contract ────────────────────────────────────────────────────────────

def test_store_requires_both_project_and_conversation_identifiers():
    """A conversation-only call cannot archive anything; it fails loudly."""
    with pytest.raises(TypeError):
        store_mod.archive_conversation("conversation-id-only")


def test_store_returns_false_and_leaves_the_row_untouched_for_a_cross_project_pair(projects, monkeypatch):
    mirrored: list[tuple[str, str]] = []
    monkeypatch.setattr(store_mod, "_mirror_child", lambda table, child_id: mirrored.append((table, child_id)))

    a1, a2 = projects["a1"]["id"], projects["a2"]["id"]
    conv = store_mod.create_conversation(a2, "store scope conversation")
    before = store_mod.get_conversation(conv["id"], project_id=a2)

    assert store_mod.archive_conversation(a1, conv["id"]) is False

    after = store_mod.get_conversation(conv["id"], project_id=a2)
    assert after == before
    assert after["status"] == "active"
    assert mirrored == []


def test_store_returns_true_and_mirrors_only_after_a_scoped_update(projects, monkeypatch):
    mirrored: list[tuple[str, str]] = []
    monkeypatch.setattr(store_mod, "_mirror_child", lambda table, child_id: mirrored.append((table, child_id)))

    a1 = projects["a1"]["id"]
    conv = store_mod.create_conversation(a1, "store success conversation")

    assert store_mod.archive_conversation(a1, conv["id"]) is True
    assert store_mod.get_conversation(conv["id"], project_id=a1)["status"] == "archived"
    assert mirrored == [("project_conversations", conv["id"])]
