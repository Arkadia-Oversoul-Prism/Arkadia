"""Project lifecycle — the canonical handlers, exercised end to end.

`tests/test_console_project_lifecycle_contract.py` pins the console surface
against the served contract. This file pins the handlers themselves, because the
console was not the only thing missing: the *behaviour* of archive, restore and
delete has to hold for the UI to describe it honestly.

The specific claim under test is that deletion is a **soft** delete. The handler
answers `{"ok": true, "status": "deleted", "recoverable": true}`, and the record
must survive with a deletion marker rather than disappear. If that ever becomes a
hard delete, the console copy becomes a lie — so it is asserted here rather than
trusted from a docstring.

Authentication is a test identity via `dependency_overrides`, the pattern the
repository's own Lab and vertical-slice boundary tests use. It is not a
production credential.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

SUBJECT = "test-subject-project-lifecycle"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    from api import auth as auth_mod
    from api.main import app
    from solspire import project_manager, project_store, workspace_manager

    db = tmp_path / "solspire_projects.db"
    monkeypatch.setattr(project_manager, "_DB_PATH", str(db))
    monkeypatch.setattr(project_store, "_DB_PATH", str(db))
    monkeypatch.setattr(workspace_manager, "_DB_PATH", str(db))
    # The corpus must not fall through to a PostgreSQL URL from the ambient env.
    monkeypatch.delenv("DATABASE_URL", raising=False)

    app.dependency_overrides[auth_mod.require_auth] = lambda: {"uid": SUBJECT}
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(auth_mod.require_auth, None)


def _create(client: TestClient, name: str = "Personal Writer") -> dict:
    response = client.post("/solspire/projects", json={"name": name})
    assert response.status_code == 200, response.text
    return response.json()["project"]


def _read(client: TestClient, project_id: str) -> dict:
    """Read one project through the handler's `{"project": {...}}` envelope."""
    response = client.get(f"/solspire/projects/{project_id}")
    assert response.status_code == 200, response.text
    return response.json()["project"]


def test_a_project_can_be_renamed(client: TestClient):
    project = _create(client)
    response = client.put(f"/solspire/projects/{project['id']}", json={"name": "Personal Writer 2"})
    assert response.status_code == 200, response.text
    assert response.json()["ok"] is True

    assert _read(client, project["id"])["name"] == "Personal Writer 2"


def test_a_project_description_is_stored_and_read_back(client: TestClient):
    project = _create(client)
    response = client.put(
        f"/solspire/projects/{project['id']}",
        json={"description": "Fix the session refresh bug in the auth flow."},
    )
    assert response.status_code == 200, response.text

    record = _read(client, project["id"])
    # The canonical record keeps the description inside `metadata`, which is
    # what the console's shared reader resolves.
    assert record["metadata"]["description"] == "Fix the session refresh bug in the auth flow."


def test_an_empty_name_is_rejected(client: TestClient):
    """A project without a name cannot be identified in a list or a picker."""
    project = _create(client)
    response = client.put(f"/solspire/projects/{project['id']}", json={"name": ""})
    assert response.status_code == 400, response.text


def test_archive_and_restore_round_trip(client: TestClient):
    project = _create(client)

    archived = client.post(f"/solspire/projects/{project['id']}/archive")
    assert archived.status_code == 200, archived.text
    assert _read(client, project["id"])["status"] == "archived"

    restored = client.post(f"/solspire/projects/{project['id']}/restore")
    assert restored.status_code == 200, restored.text
    assert restored.json()["status"] == "active"
    assert _read(client, project["id"])["status"] == "active"


def test_delete_is_a_soft_delete_that_keeps_the_record(client: TestClient):
    """The console tells the reader the record is kept. Prove it is."""
    project = _create(client)

    deleted = client.delete(f"/solspire/projects/{project['id']}")
    assert deleted.status_code == 200, deleted.text
    body = deleted.json()
    assert body["status"] == "deleted"
    assert body["recoverable"] is True, (
        "the delete handler no longer reports the record as recoverable, so the "
        "console copy that says it is kept is no longer true"
    )

    # The record leaves ordinary reads: `load()` excludes deleted rows, so a
    # deleted project is not addressable as working context.
    assert client.get(f"/solspire/projects/{project['id']}").status_code == 404

    # It is nonetheless recoverable, which is what makes "kept" true rather
    # than decorative. Restore is the documented recovery path and it accepts a
    # deleted project (`status IN ('archived','deleted')`).
    restored = client.post(f"/solspire/projects/{project['id']}/restore")
    assert restored.status_code == 200, restored.text
    record = _read(client, project["id"])
    assert record["status"] == "active"
    assert record.get("deleted_at") is None


def test_a_deleted_project_leaves_the_working_list(client: TestClient):
    """Soft-deleted projects must not be offered as working context."""
    project = _create(client, "Retired Project")
    assert client.delete(f"/solspire/projects/{project['id']}").status_code == 200

    listed = client.get("/solspire/projects")
    assert listed.status_code == 200, listed.text
    payload = listed.json()
    rows = payload.get("projects") if isinstance(payload, dict) else payload
    names = {row.get("name") for row in rows or []}
    assert "Retired Project" not in names


def test_deleting_one_project_leaves_another_untouched(client: TestClient):
    """Project scoping: a lifecycle action is scoped to one project."""
    keeper = _create(client, "Keeper")
    doomed = _create(client, "Doomed")

    assert client.delete(f"/solspire/projects/{doomed['id']}").status_code == 200

    survivor = _read(client, keeper["id"])
    assert survivor["status"] == "active"
    assert survivor["name"] == "Keeper"


def test_another_identity_cannot_mutate_the_project(tmp_path, monkeypatch):
    """Ownership is enforced by `require_project_owner`, not by the console."""
    from api import auth as auth_mod
    from api.main import app
    from solspire import project_manager, project_store, workspace_manager

    db = tmp_path / "solspire_projects.db"
    monkeypatch.setattr(project_manager, "_DB_PATH", str(db))
    monkeypatch.setattr(project_store, "_DB_PATH", str(db))
    monkeypatch.setattr(workspace_manager, "_DB_PATH", str(db))
    monkeypatch.delenv("DATABASE_URL", raising=False)

    app.dependency_overrides[auth_mod.require_auth] = lambda: {"uid": "owner-subject"}
    try:
        with TestClient(app) as owner:
            project = _create(owner, "Owned")

        app.dependency_overrides[auth_mod.require_auth] = lambda: {"uid": "intruder-subject"}
        with TestClient(app) as intruder:
            for method, path, body in (
                ("put", f"/solspire/projects/{project['id']}", {"name": "hijacked"}),
                ("post", f"/solspire/projects/{project['id']}/archive", None),
                ("delete", f"/solspire/projects/{project['id']}", None),
            ):
                call = getattr(intruder, method)
                response = call(path, json=body) if body is not None else call(path)
                assert response.status_code in (403, 404), (
                    f"{method.upper()} {path} was not refused for a non-owner: "
                    f"{response.status_code} {response.text}"
                )
    finally:
        app.dependency_overrides.pop(auth_mod.require_auth, None)
