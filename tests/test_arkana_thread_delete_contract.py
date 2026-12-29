"""Arkana conversation deletion — measured against the live handler.

``DELETE /api/commune/threads/{uuid}`` completes the conversation lifecycle the
Arkana surface offers. This file is the backend oracle for it: the real
``api.commune_threads`` router is composed over an isolated Knowledge OS
database and driven with a real identity seam, so the owner scoping, the
knowledge-preservation refusal and the idempotency behaviour are measured
rather than inferred.

Verified contract:

  | method | path                          | identity | outcome                       |
  |--------|-------------------------------|----------|-------------------------------|
  | DELETE | /api/commune/threads/{uuid}   | absent   | 401                           |
  | DELETE | /api/commune/threads/{uuid}   | owner    | 200 {"deleted": true, ...}    |
  | DELETE | /api/commune/threads/{uuid}   | other    | 404 {"detail": "Thread not found"} |
  | DELETE | /api/commune/threads/{uuid}   | unknown  | 404 (same body)               |
  | DELETE | /api/commune/threads/{uuid}   | owner, thread holds knowledge | 409 |

The 404 for a foreign thread and the 404 for an unknown thread are deliberately
indistinguishable: a caller must not learn that another tenant's thread exists.
"""
from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import knowledge
from knowledge import db as kdb
from knowledge import vault
from api import auth
from api.commune_threads import router as commune_threads_router

OWNER = "subject-owner"
OTHER = "subject-other"


@pytest.fixture()
def app(tmp_path, monkeypatch):
    monkeypatch.setattr(kdb, "_DB_PATH", tmp_path / "knowledge.db")
    monkeypatch.setattr(knowledge, "_DB_PATH", kdb._DB_PATH)
    monkeypatch.setattr(vault, "VAULT_ROOT", tmp_path / "vault")
    monkeypatch.setattr(knowledge, "VAULT_ROOT", vault.VAULT_ROOT)
    kdb._local.conn = None
    application = FastAPI()
    application.include_router(commune_threads_router)
    yield application
    kdb._local.conn = None


@pytest.fixture()
def auth_as(app, monkeypatch):
    def _factory(uid: str | None) -> TestClient:
        async def _identify(request):  # noqa: ANN001 - mirrors the real dependency
            return {"uid": uid} if uid else None

        monkeypatch.setattr(auth, "get_current_user", _identify)
        return TestClient(app, raise_server_exceptions=False)

    return _factory


def _seed_thread(uid: str, title: str) -> dict:
    return vault.create_thread(title, user_id=uid)


def _seed_turn(thread_id: int, uid: str, prompt: str, answer: str, note_type: str = "conversation") -> str:
    note_uuid = f"note-{uid}-{prompt[:8]}"
    kdb.execute(
        "INSERT INTO notes (uuid, title, content, vault_path, note_type, thread_id, user_id) VALUES (?,?,?,?,?,?,?)",
        (
            note_uuid,
            "turn",
            f"## Prompt\n\n{prompt}\n\n## Response\n\n{answer}",
            "Projects/n.md",
            note_type,
            thread_id,
            uid,
        ),
    )
    return note_uuid


def _note_count() -> int:
    return int(kdb.execute_one("SELECT COUNT(*) AS n FROM notes")["n"])


def test_deletion_requires_an_identity(app, auth_as):
    thread = _seed_thread(OWNER, "My convo")
    response = auth_as(None).delete(f"/api/commune/threads/{thread['uuid']}")
    assert response.status_code == 401
    assert response.json()["detail"] == "Authentication required"
    assert _note_count() == 0


def test_owner_deletes_a_conversation_and_its_turns(app, auth_as):
    thread = _seed_thread(OWNER, "My convo")
    _seed_turn(thread["id"], OWNER, "first question", "first answer")
    _seed_turn(thread["id"], OWNER, "second question", "second answer")

    response = auth_as(OWNER).delete(f"/api/commune/threads/{thread['uuid']}")

    assert response.status_code == 200
    assert response.json() == {"deleted": True, "deleted_notes": 2}
    assert _note_count() == 0
    # The conversation is gone from every read surface, not only from the list.
    assert auth_as(OWNER).get("/api/commune/threads").json()["threads"] == []
    assert auth_as(OWNER).get(f"/api/commune/threads/{thread['uuid']}").status_code == 404
    assert auth_as(OWNER).get(f"/api/commune/threads/{thread['uuid']}/messages").status_code == 404


def test_a_foreign_thread_is_indistinguishable_from_an_unknown_one(app, auth_as):
    thread = _seed_thread(OWNER, "Owner convo")
    _seed_turn(thread["id"], OWNER, "owner question", "owner answer")

    foreign = auth_as(OTHER).delete(f"/api/commune/threads/{thread['uuid']}")
    unknown = auth_as(OTHER).delete("/api/commune/threads/does-not-exist")

    assert foreign.status_code == unknown.status_code == 404
    assert foreign.json() == unknown.json()
    # The refusal is real: the owner's conversation and its turn survive.
    assert _note_count() == 1
    assert len(auth_as(OWNER).get("/api/commune/threads").json()["threads"]) == 1


def test_a_thread_holding_knowledge_is_refused_rather_than_deleted(app, auth_as):
    thread = _seed_thread(OWNER, "Research convo")
    _seed_turn(thread["id"], OWNER, "question", "answer")
    _seed_turn(thread["id"], OWNER, "decision record", "body", note_type="decision")

    response = auth_as(OWNER).delete(f"/api/commune/threads/{thread['uuid']}")

    assert response.status_code == 409
    assert "Knowledge OS" in response.json()["detail"]
    # Nothing was deleted, including the conversation turns beside the knowledge.
    assert _note_count() == 2
    assert auth_as(OWNER).get(f"/api/commune/threads/{thread['uuid']}").status_code == 200


def test_deleting_twice_reports_not_found_the_second_time(app, auth_as):
    """The server is not idempotent; the client treats 404 as already deleted."""
    thread = _seed_thread(OWNER, "My convo")
    _seed_turn(thread["id"], OWNER, "question", "answer")
    client = auth_as(OWNER)

    assert client.delete(f"/api/commune/threads/{thread['uuid']}").status_code == 200
    second = client.delete(f"/api/commune/threads/{thread['uuid']}")
    assert second.status_code == 404
    assert second.json()["detail"] == "Thread not found"


def test_an_empty_conversation_deletes_without_touching_other_threads(app, auth_as):
    empty = _seed_thread(OWNER, "Empty convo")
    other = _seed_thread(OWNER, "Other convo")
    _seed_turn(other["id"], OWNER, "keep me", "kept")

    response = auth_as(OWNER).delete(f"/api/commune/threads/{empty['uuid']}")

    assert response.status_code == 200
    assert response.json() == {"deleted": True, "deleted_notes": 0}
    remaining = auth_as(OWNER).get("/api/commune/threads").json()["threads"]
    assert [row["uuid"] for row in remaining] == [other["uuid"]]
    assert _note_count() == 1
