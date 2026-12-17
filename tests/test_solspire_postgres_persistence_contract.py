"""Focused persistence contract tests for SolSpire project storage.

SQLite tests always run in CI. PostgreSQL tests run only when
ARKADIA_TEST_DATABASE_URL points at a disposable test database/Neon branch.
Never point that variable at production: schema bootstrap performs migrations.
"""
from __future__ import annotations

import asyncio
import os

import pytest

from solspire import project_manager as pm
from solspire import project_store as store
from solspire import project_db


@pytest.fixture
def sqlite_store(tmp_path, monkeypatch):
    db_path = str(tmp_path / "solspire-test.db")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(pm, "_DB_PATH", db_path)
    monkeypatch.setattr(store, "_DB_PATH", db_path)
    monkeypatch.setattr(pm, "_mirror_project", lambda _project_id: None)
    monkeypatch.setattr(store, "_mirror_project", lambda _project_id: None)
    monkeypatch.setattr(store, "_mirror_child", lambda _table, _child_id: None)
    return pm.ProjectManager()


def _exercise_project_contract(manager):
    project = manager.create("Persistence contract", {"source": "test"}, owner_uid="firebase-user-a")

    file_row = store.create_file(project.id, "notes.txt", "durable payload")
    task_row = store.create_task(project.id, "Verify restart", "reload from database")
    conv_row = store.create_conversation(project.id, "Session")
    store.append_message(conv_row["id"], "user", "survive a new connection", project_id=project.id)
    memory_row = store.add_memory(project.id, "Anchor", "preserve this", ["test"])
    store.log_event(project.id, "test_event", "created", {"verified": True})

    assert store.get_file(file_row["id"])["content"] == "durable payload"
    assert store.list_tasks(project.id)[0]["id"] == task_row["id"]
    assert store.get_conversation(conv_row["id"], project_id=project.id)["messages"][0]["content"] == "survive a new connection"
    assert store.list_memory(project.id)[0]["tags"] == ["test"]
    assert store.list_events(project.id, "test_event")[0]["data"] == {"verified": True}

    # The archive predicate is scoped on both dialects: the owning project
    # matches, a foreign project identifier does not touch the row.
    assert store.archive_conversation(project.id, conv_row["id"]) is True
    assert store.get_conversation(conv_row["id"], project_id=project.id)["status"] == "archived"
    assert store.archive_conversation("not-this-project", conv_row["id"]) is False

    # A fresh manager and fresh DB connections model process restart/refresh.
    reloaded = pm.ProjectManager().load(project.id)
    assert reloaded.owner_uid == "firebase-user-a"
    assert reloaded.metadata == {"source": "test"}
    assert store.get_file(file_row["id"])["content"] == "durable payload"

    return project


def test_sqlite_project_child_crud_and_restart(sqlite_store):
    project = _exercise_project_contract(sqlite_store)
    assert sqlite_store.list_projects(owner_uid="firebase-user-a")[0].id == project.id


def test_firebase_uid_isolation_and_lifecycle(sqlite_store):
    project = sqlite_store.create("Owned", owner_uid="firebase-user-a")

    from solspire.console_router import require_project_owner

    assert asyncio.run(require_project_owner(project.id, user={"uid": "firebase-user-a"}))["uid"] == "firebase-user-a"
    with pytest.raises(Exception) as denied:
        asyncio.run(require_project_owner(project.id, user={"uid": "firebase-user-b"}))
    assert getattr(denied.value, "status_code", None) == 404

    sqlite_store.archive(project.id)
    assert sqlite_store.load(project.id).status == "archived"

    with pytest.raises(KeyError):
        sqlite_store.restore(project.id, owner_uid="firebase-user-b")
    sqlite_store.restore(project.id, owner_uid="firebase-user-a")
    assert sqlite_store.load(project.id).status == "active"

    sqlite_store.delete(project.id)
    with pytest.raises(KeyError):
        sqlite_store.load(project.id)

    with pytest.raises(KeyError):
        sqlite_store.restore(project.id, owner_uid="firebase-user-b")
    sqlite_store.restore(project.id, owner_uid="firebase-user-a")
    assert sqlite_store.load(project.id).status == "active"


def test_postgres_project_child_crud_restart_and_lifecycle(monkeypatch):
    test_url = os.environ.get("ARKADIA_TEST_DATABASE_URL", "").strip()
    if not test_url:
        pytest.skip("Set ARKADIA_TEST_DATABASE_URL to a disposable PostgreSQL test database/Neon branch")

    monkeypatch.setenv("DATABASE_URL", test_url)
    monkeypatch.setattr(pm, "_mirror_project", lambda _project_id: None)
    monkeypatch.setattr(store, "_mirror_project", lambda _project_id: None)
    monkeypatch.setattr(store, "_mirror_child", lambda _table, _child_id: None)
    monkeypatch.setattr(project_db, "_ready", False)

    manager = pm.ProjectManager()
    project = _exercise_project_contract(manager)

    from solspire.console_router import require_project_owner

    assert asyncio.run(require_project_owner(project.id, user={"uid": "firebase-user-a"}))["uid"] == "firebase-user-a"
    with pytest.raises(Exception) as denied:
        asyncio.run(require_project_owner(project.id, user={"uid": "firebase-user-b"}))
    assert getattr(denied.value, "status_code", None) == 404

    manager.archive(project.id)
    assert pm.ProjectManager().load(project.id).status == "archived"
    manager.restore(project.id, owner_uid="firebase-user-a")
    manager.delete(project.id)
    with pytest.raises(KeyError):
        pm.ProjectManager().load(project.id)
    manager.restore(project.id, owner_uid="firebase-user-a")
    assert pm.ProjectManager().load(project.id).status == "active"


def test_postgres_startup_does_not_replay_legacy_firestore(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://test.invalid/db")
    from solspire import project_persistence

    result = project_persistence.startup_restore()
    assert result == {"available": True, "source": "postgresql", "projects": 0, "children": 0}
