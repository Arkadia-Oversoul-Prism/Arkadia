"""Conversation lifecycle — the canonical handlers, exercised end to end.

The conversation model stored turns as `{role, content, ts}` with no identifier,
so "edit *this* message" and "delete *this* message" had no address to name. A
positional index is not that address: it silently retargets the moment a turn is
appended. Messages now carry a stable id, assigned deterministically on read for
legacy rows (`legacy-<index>`) and generated on append.

These tests pin the behaviour the conversation surface depends on:

* a conversation can be renamed, cleared, and deleted as distinct operations;
* clearing preserves the conversation's identity — it is not a delete;
* a single message can be edited or deleted by id, leaving the rest intact;
* every operation is scoped to the owning project, so a conversation belonging
  to another project is indistinguishable from a missing one;
* editing an earlier turn does not rewrite later assistant replies.

Authentication is a test identity via `dependency_overrides`, the pattern the
repository's own Lab and vertical-slice boundary tests use.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

SUBJECT = "test-subject-conversation-lifecycle"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    from api import auth as auth_mod
    from api.main import app
    from solspire import project_manager, project_store, workspace_manager

    db = tmp_path / "solspire_projects.db"
    monkeypatch.setattr(project_manager, "_DB_PATH", str(db))
    monkeypatch.setattr(project_store, "_DB_PATH", str(db))
    monkeypatch.setattr(workspace_manager, "_DB_PATH", str(db))
    monkeypatch.delenv("DATABASE_URL", raising=False)

    app.dependency_overrides[auth_mod.require_auth] = lambda: {"uid": SUBJECT}
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(auth_mod.require_auth, None)


def _project(client: TestClient, name: str = "Personal Writer") -> str:
    response = client.post("/solspire/projects", json={"name": name})
    assert response.status_code == 200, response.text
    return response.json()["project"]["id"]


def _conversation(client: TestClient, project_id: str, title: str = "Auth bug") -> str:
    response = client.post(
        f"/solspire/projects/{project_id}/conversations", json={"title": title}
    )
    assert response.status_code == 200, response.text
    return response.json()["id"]


def _say(client: TestClient, project_id: str, conv_id: str, role: str, content: str) -> dict:
    response = client.post(
        f"/solspire/projects/{project_id}/conversations/{conv_id}/messages",
        json={"role": role, "content": content},
    )
    assert response.status_code == 200, response.text
    return response.json()


def _read(client: TestClient, project_id: str, conv_id: str) -> dict:
    response = client.get(f"/solspire/projects/{project_id}/conversations")
    assert response.status_code == 200, response.text
    for row in response.json()["conversations"]:
        if row["id"] == conv_id:
            return row
    raise AssertionError(f"conversation {conv_id} not in the project's list")


# ---------------------------------------------------------------------------
# Identity and creation
# ---------------------------------------------------------------------------


def test_a_new_conversation_is_created_under_its_project(client: TestClient):
    project_id = _project(client)
    conv_id = _conversation(client, project_id, "Fix session refresh")

    row = _read(client, project_id, conv_id)
    assert row["project_id"] == project_id
    assert row["title"] == "Fix session refresh"
    assert row["status"] == "active"
    assert row["messages"] == []


def test_a_conversation_can_be_renamed(client: TestClient):
    project_id = _project(client)
    conv_id = _conversation(client, project_id)

    response = client.patch(
        f"/solspire/projects/{project_id}/conversations/{conv_id}",
        json={"title": "Renamed thread"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["title"] == "Renamed thread"
    assert _read(client, project_id, conv_id)["title"] == "Renamed thread"


def test_an_empty_title_is_rejected(client: TestClient):
    project_id = _project(client)
    conv_id = _conversation(client, project_id)
    response = client.patch(
        f"/solspire/projects/{project_id}/conversations/{conv_id}", json={"title": "   "}
    )
    assert response.status_code == 400, response.text


# ---------------------------------------------------------------------------
# Clear is not delete
# ---------------------------------------------------------------------------


def test_clearing_removes_turns_and_preserves_identity(client: TestClient):
    project_id = _project(client)
    conv_id = _conversation(client, project_id, "Keep my title")
    _say(client, project_id, conv_id, "user", "first")
    _say(client, project_id, conv_id, "assistant", "reply")

    response = client.post(f"/solspire/projects/{project_id}/conversations/{conv_id}/clear")
    assert response.status_code == 200, response.text
    cleared = response.json()
    assert cleared["messages"] == []
    # The identity survives, which is what distinguishes clearing from deleting.
    assert cleared["id"] == conv_id
    assert cleared["title"] == "Keep my title"
    assert cleared["status"] == "active"
    assert _read(client, project_id, conv_id)["messages"] == []


def test_clearing_one_conversation_leaves_a_sibling_intact(client: TestClient):
    project_id = _project(client)
    keeper = _conversation(client, project_id, "Keeper")
    cleared = _conversation(client, project_id, "Cleared")
    _say(client, project_id, keeper, "user", "keep me")
    _say(client, project_id, cleared, "user", "drop me")

    assert client.post(
        f"/solspire/projects/{project_id}/conversations/{cleared}/clear"
    ).status_code == 200

    assert [m["content"] for m in _read(client, project_id, keeper)["messages"]] == ["keep me"]


def test_delete_archives_the_conversation(client: TestClient):
    project_id = _project(client)
    conv_id = _conversation(client, project_id)
    response = client.delete(f"/solspire/projects/{project_id}/conversations/{conv_id}")
    assert response.status_code == 200, response.text
    assert _read(client, project_id, conv_id)["status"] == "archived"


# ---------------------------------------------------------------------------
# Message addressing, editing, deleting
# ---------------------------------------------------------------------------


def test_appended_messages_carry_a_stable_id(client: TestClient):
    project_id = _project(client)
    conv_id = _conversation(client, project_id)
    _say(client, project_id, conv_id, "user", "first")
    _say(client, project_id, conv_id, "assistant", "reply")

    messages = _read(client, project_id, conv_id)["messages"]
    ids = [m["id"] for m in messages]
    assert all(ids), "every message must carry an id to be addressable"
    assert len(set(ids)) == len(ids), "message ids must be unique"
    # The id survives a second read: it is persisted, not re-derived per request.
    assert [m["id"] for m in _read(client, project_id, conv_id)["messages"]] == ids


def test_a_message_can_be_edited_in_place(client: TestClient):
    project_id = _project(client)
    conv_id = _conversation(client, project_id)
    _say(client, project_id, conv_id, "user", "typo here")
    _say(client, project_id, conv_id, "assistant", "reply")
    messages = _read(client, project_id, conv_id)["messages"]
    target = messages[0]["id"]

    response = client.patch(
        f"/solspire/projects/{project_id}/conversations/{conv_id}/messages/{target}",
        json={"content": "corrected"},
    )
    assert response.status_code == 200, response.text

    after = _read(client, project_id, conv_id)["messages"]
    assert [m["content"] for m in after] == ["corrected", "reply"]
    assert after[0]["id"] == target
    assert after[0].get("edited_at") is not None


def test_editing_an_earlier_turn_does_not_rewrite_later_replies(client: TestClient):
    """History records what was said. Regeneration is the caller's decision."""
    project_id = _project(client)
    conv_id = _conversation(client, project_id)
    _say(client, project_id, conv_id, "user", "original question")
    _say(client, project_id, conv_id, "assistant", "original answer")
    target = _read(client, project_id, conv_id)["messages"][0]["id"]

    client.patch(
        f"/solspire/projects/{project_id}/conversations/{conv_id}/messages/{target}",
        json={"content": "different question"},
    )

    after = _read(client, project_id, conv_id)["messages"]
    assert after[1]["content"] == "original answer", (
        "editing a user turn silently rewrote the assistant reply; a fabricated "
        "turn the model never produced must not be presented as history"
    )


def test_a_single_message_can_be_deleted(client: TestClient):
    project_id = _project(client)
    conv_id = _conversation(client, project_id)
    _say(client, project_id, conv_id, "user", "keep")
    _say(client, project_id, conv_id, "assistant", "drop")
    _say(client, project_id, conv_id, "user", "also keep")
    messages = _read(client, project_id, conv_id)["messages"]
    target = messages[1]["id"]

    response = client.delete(
        f"/solspire/projects/{project_id}/conversations/{conv_id}/messages/{target}"
    )
    assert response.status_code == 200, response.text

    remaining = [m["content"] for m in _read(client, project_id, conv_id)["messages"]]
    assert remaining == ["keep", "also keep"]


def test_deleting_an_unknown_message_is_a_404(client: TestClient):
    project_id = _project(client)
    conv_id = _conversation(client, project_id)
    _say(client, project_id, conv_id, "user", "present")

    response = client.delete(
        f"/solspire/projects/{project_id}/conversations/{conv_id}/messages/not-a-message"
    )
    assert response.status_code == 404, response.text


def test_a_legacy_message_without_an_id_is_still_addressable(client: TestClient, tmp_path):
    """Rows written before ids existed must not become uneditable."""
    project_id = _project(client)
    conv_id = _conversation(client, project_id)

    # Write a message the way the pre-id schema did.
    import json
    import sqlite3

    from solspire import project_store

    legacy = [{"role": "user", "content": "written before ids", "ts": 1.0}]
    with sqlite3.connect(project_store._DB_PATH) as conn:
        conn.execute(
            "UPDATE project_conversations SET messages=? WHERE id=?",
            (json.dumps(legacy), conv_id),
        )

    messages = _read(client, project_id, conv_id)["messages"]
    assert messages[0]["id"] == "legacy-0"

    response = client.patch(
        f"/solspire/projects/{project_id}/conversations/{conv_id}/messages/legacy-0",
        json={"content": "edited after the fact"},
    )
    assert response.status_code == 200, response.text
    assert _read(client, project_id, conv_id)["messages"][0]["content"] == "edited after the fact"


# ---------------------------------------------------------------------------
# Project scoping
# ---------------------------------------------------------------------------


def test_a_conversation_is_invisible_from_another_project(client: TestClient):
    """Project scoping is in the SQL predicate, not in the caller's good faith."""
    owner_project = _project(client, "Owner Project")
    other_project = _project(client, "Other Project")
    conv_id = _conversation(client, owner_project)
    _say(client, owner_project, conv_id, "user", "private")

    listed = client.get(f"/solspire/projects/{other_project}/conversations")
    assert listed.status_code == 200, listed.text
    assert conv_id not in {row["id"] for row in listed.json()["conversations"]}

    # Mutations addressed through the wrong project are refused, not redirected.
    for method, path, body in (
        ("patch", f"/solspire/projects/{other_project}/conversations/{conv_id}", {"title": "x"}),
        ("post", f"/solspire/projects/{other_project}/conversations/{conv_id}/clear", None),
        (
            "patch",
            f"/solspire/projects/{other_project}/conversations/{conv_id}/messages/legacy-0",
            {"content": "hijacked"},
        ),
        (
            "delete",
            f"/solspire/projects/{other_project}/conversations/{conv_id}/messages/legacy-0",
            None,
        ),
    ):
        call = getattr(client, method)
        response = call(path, json=body) if body is not None else call(path)
        assert response.status_code == 404, (
            f"{method.upper()} {path} was not refused across projects: "
            f"{response.status_code} {response.text}"
        )

    # And the original is untouched.
    assert [m["content"] for m in _read(client, owner_project, conv_id)["messages"]] == ["private"]
