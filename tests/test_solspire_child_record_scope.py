"""Per-record scope for SolSpire child operations (IDOR sweep, step 1).

Every project child operation authorizes the *project* in the path and then
mutates or reads the *child* by id. `archive_conversation` was the measured
defect (repaired in #789): the route proved ownership of project A and the
store then archived a conversation belonging to project B by its own id.

This guard closes the remaining conversation pair — the read and the message
append — at the store, so the parent identifier is part of every SQL predicate
rather than a check that a caller might omit. It also pins the enterprise task
update, whose SQL write previously carried only the task id after the lookup
had been scoped by enterprise.

Auth seam: the canonical `api.auth.require_auth` dependency. With no
`FIREBASE_SERVICE_ACCOUNT_JSON` configured the layer runs in its documented
dev-mode and resolves the uid from an unsigned JWT, so the route tests drive
the real dependency rather than replacing it.

Each scoped refusal is paired with a positive control on the same store call
with the correct parent: a guard that refuses everything would satisfy the
negative cases alone and prove nothing.
"""
from __future__ import annotations

import base64
import json
import os
import tempfile
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import solspire.project_manager as pm_mod
import solspire.project_store as store_mod
from solspire import eden_ops_02 as e02
from solspire.conversation_bridge import ConversationBridgeError, append_conversation_turn
from solspire.console_router import router as solspire_router

USER_A = "child-scope-user-a"
USER_B = "child-scope-user-b"

_TMPDIR = tempfile.mkdtemp(prefix="arkadia_child_scope_")
_DB = os.path.join(_TMPDIR, "solspire_projects.db")

ROOT = Path(__file__).resolve().parents[1]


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
        "a1": create("Scope A1", USER_A),
        "a2": create("Scope A2", USER_A),
        "b1": create("Scope B1", USER_B),
    }


def _mirror_spy(monkeypatch) -> list[str]:
    calls: list[str] = []
    monkeypatch.setattr(store_mod, "_mirror_project", lambda project_id: calls.append(project_id))
    monkeypatch.setattr(store_mod, "_mirror_child", lambda table, child_id: calls.append(table))
    return calls


# ── store: read and append carry the parent ──────────────────────────────────

def test_owner_appends_to_their_own_project_conversation(projects, monkeypatch):
    pid = projects["a1"]["id"]
    conv = store_mod.create_conversation(pid, "own conversation")
    mirrored = _mirror_spy(monkeypatch)

    assert store_mod.append_message(conv["id"], "user", "hello", project_id=pid) == {"ok": True}

    stored = store_mod.get_conversation(conv["id"], project_id=pid)
    assert [m["content"] for m in stored["messages"]] == ["hello"]
    assert mirrored == [pid]


def test_cross_project_append_is_refused_and_leaves_the_row_unchanged(projects, monkeypatch):
    a1, a2 = projects["a1"]["id"], projects["a2"]["id"]
    conv = store_mod.create_conversation(a1, "A1 conversation")
    store_mod.append_message(conv["id"], "user", "first turn", project_id=a1)
    before = store_mod.get_conversation(conv["id"], project_id=a1)
    mirrored = _mirror_spy(monkeypatch)

    with pytest.raises(KeyError):
        store_mod.append_message(conv["id"], "user", "cross-project turn", project_id=a2)

    after = store_mod.get_conversation(conv["id"], project_id=a1)
    assert after == before
    assert [m["content"] for m in after["messages"]] == ["first turn"]
    assert mirrored == []


def test_cross_project_read_returns_nothing(projects):
    a1, a2 = projects["a1"]["id"], projects["a2"]["id"]
    conv = store_mod.create_conversation(a1, "A1 readable")

    assert store_mod.get_conversation(conv["id"], project_id=a2) is None
    # Positive control: the same read succeeds with the owning project.
    assert store_mod.get_conversation(conv["id"], project_id=a1)["id"] == conv["id"]


def test_nonexistent_conversation_is_refused(projects, monkeypatch):
    mirrored = _mirror_spy(monkeypatch)
    pid = projects["a1"]["id"]

    assert store_mod.get_conversation("no-such-conversation", project_id=pid) is None
    with pytest.raises(KeyError):
        store_mod.append_message("no-such-conversation", "user", "x", project_id=pid)
    assert mirrored == []


# ── route: the HTTP contract answers 404 and touches nothing ─────────────────

def test_route_appends_to_the_owning_project_and_404s_for_a_foreign_one(client, projects):
    a1, a2 = projects["a1"]["id"], projects["a2"]["id"]
    conv = store_mod.create_conversation(a1, "route conversation")

    own = client.post(
        f"/solspire/projects/{a1}/conversations/{conv['id']}/messages",
        json={"role": "user", "content": "own turn"},
        headers=_headers(USER_A),
    )
    assert own.status_code == 200, own.text

    foreign = client.post(
        f"/solspire/projects/{a2}/conversations/{conv['id']}/messages",
        json={"role": "user", "content": "foreign turn"},
        headers=_headers(USER_A),
    )
    assert foreign.status_code == 404, foreign.text
    assert foreign.json() == {"detail": "Conversation not found"}

    stored = store_mod.get_conversation(conv["id"], project_id=a1)
    assert [m["content"] for m in stored["messages"]] == ["own turn"]


def test_route_archives_the_owning_project_and_404s_for_a_foreign_one(client, projects, monkeypatch):
    a1, a2 = projects["a1"]["id"], projects["a2"]["id"]
    foreign_conv = store_mod.create_conversation(a2, "A2 conversation")
    before = store_mod.get_conversation(foreign_conv["id"], project_id=a2)
    mirrored = _mirror_spy(monkeypatch)

    denied = client.delete(
        f"/solspire/projects/{a1}/conversations/{foreign_conv['id']}", headers=_headers(USER_A)
    )
    assert denied.status_code == 404, denied.text
    assert store_mod.get_conversation(foreign_conv["id"], project_id=a2) == before
    assert mirrored == []

    own_conv = store_mod.create_conversation(a1, "A1 conversation")
    allowed = client.delete(
        f"/solspire/projects/{a1}/conversations/{own_conv['id']}", headers=_headers(USER_A)
    )
    assert allowed.status_code == 200, allowed.text
    assert store_mod.get_conversation(own_conv["id"], project_id=a1)["status"] == "archived"


def test_bridge_refuses_a_conversation_from_another_project(projects):
    a1, a2 = projects["a1"]["id"], projects["a2"]["id"]
    conv = store_mod.create_conversation(a1, "bridge conversation")
    before = store_mod.get_conversation(conv["id"], project_id=a1)

    with pytest.raises(ConversationBridgeError):
        append_conversation_turn(
            project_id=a2,
            conv_id=conv["id"],
            role="user",
            content="cross-project bridge turn",
            user_id=USER_A,
        )

    assert store_mod.get_conversation(conv["id"], project_id=a1) == before


# ── enterprise task update carries the enterprise ────────────────────────────

@pytest.fixture()
def eden_db(tmp_path, monkeypatch):
    db = str(tmp_path / "eden_ops_02.db")
    monkeypatch.setattr(e02, "_DB_PATH", db)
    import solspire.eden_ops as eden_mod
    import weaver.enterprise_orchestration as ew_mod
    monkeypatch.setattr(eden_mod, "_DB_PATH", db)
    monkeypatch.setattr(ew_mod, "_DB_PATH", db)
    assert e02.seed_tasks(enterprise_id="ENT-A") > 0
    assert e02.seed_tasks(enterprise_id="ENT-B") > 0
    return db


def test_task_update_is_scoped_to_the_enterprise(eden_db):
    task = e02.list_tasks(enterprise_id="ENT-A")[0]
    before = task.to_dict() if hasattr(task, "to_dict") else task.__dict__

    with pytest.raises(LookupError):
        e02.update_task(
            enterprise_id="ENT-B",
            task_id=task.task_id,
            caller_uid="owner",
            owner_uid="owner",
            status="DONE",
            evidence_note="cross-enterprise attempt",
        )

    after = next(t for t in e02.list_tasks(enterprise_id="ENT-A") if t.task_id == task.task_id)
    assert (after.status, after.evidence_note, after.title) == (
        before["status"], before["evidence_note"], before["title"]
    )

    # Positive control: the same update succeeds under the owning enterprise.
    updated = e02.update_task(
        enterprise_id="ENT-A",
        task_id=task.task_id,
        caller_uid="owner",
        owner_uid="owner",
        status="DONE",
        evidence_note="owner evidence",
    )
    assert updated.status == "DONE"
    assert updated.evidence_note == "owner evidence"


def test_task_update_with_an_unknown_id_is_refused(eden_db):
    with pytest.raises(LookupError):
        e02.update_task(
            enterprise_id="ENT-A",
            task_id="no-such-task",
            caller_uid="owner",
            owner_uid="owner",
            status="DONE",
            evidence_note="x",
        )


def test_task_update_statement_carries_both_identifiers():
    """Structural pin: the SQL write is conditional on enterprise *and* task.

    The task id is a primary key, so a cross-enterprise collision cannot be
    constructed through the public API; this assertion holds the predicate
    itself so a later edit cannot silently drop the parent again.
    """
    source = (ROOT / "solspire" / "eden_ops_02.py").read_text(encoding="utf-8")
    update = source[source.index("UPDATE enterprise_tasks SET status=?") :]
    statement = update[: update.index(")")]
    assert "WHERE enterprise_id=? AND task_id=?" in statement
