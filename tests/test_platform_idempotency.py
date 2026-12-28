"""Idempotency keys for platform mutations (CONTRACT-02 section 7).

These tests exercise the real router through ``TestClient`` with the
repository's own ``dependency_overrides`` auth pattern — a test identity, not a
production credential. They pin the properties section 7 actually promises:
subject-binding, replay of the original result, 409 on a different digest, and
safe handling of a concurrent/in-progress claim. They also fail if a future
mutating route is added without the decorator.
"""
from __future__ import annotations

import os
import uuid

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

PLATFORM = "/api/platform/v1"
CREATE = f"{PLATFORM}/organisation-workspaces"
KEY_HEADER = "Idempotency-Key"

_MUTATING = {"POST", "PUT", "PATCH", "DELETE"}


def _identity() -> dict:
    return {"uid": f"idem-{uuid.uuid4()}", "email": "person@example.com", "email_verified": True}


@pytest.fixture()
def make_client():
    """Build TestClients bound to a specific identity, cleaning up overrides."""
    from api import auth as auth_mod
    from api.main import app

    created_overrides = False

    def _make(identity: dict) -> TestClient:
        nonlocal created_overrides
        app.dependency_overrides[auth_mod.require_auth] = lambda: dict(identity)
        created_overrides = True
        return TestClient(app)

    yield _make
    if created_overrides:
        app.dependency_overrides.pop(auth_mod.require_auth, None)


def _refusal(response) -> dict:
    """The published failure envelope, asserted rather than assumed.

    CONTRACT-02 section 6 fixes ``{"error": {"code", "message", "request_id"}}``
    for every failure on ``/api/platform/v1``. These tests used to read the
    pre-contract ``{"detail": {"code": ...}}`` body, so when the envelope landed
    they raised ``KeyError`` instead of checking the refusal code — a red node
    that verified nothing. Reading only the contract shape, and refusing the
    retired one, makes a regression back to it a failure here.
    """
    body = response.json()
    assert "detail" not in body, f"legacy failure shape on a platform path: {body}"
    error = body.get("error")
    assert isinstance(error, dict), f"no contract envelope in failure body: {body}"
    assert error.get("request_id"), f"failure envelope without a correlation id: {body}"
    assert response.headers.get("X-Request-Id") == error["request_id"], (
        "the correlation id must be the same value the response header carries")
    return error


def _org_workspaces(uid: str) -> list:
    from solspire.organisation_workspace_manager import get_organisation_workspace_manager

    return get_organisation_workspace_manager().list_for_subject(uid)


# --- backward compatibility -------------------------------------------------

def test_keyless_mutations_are_not_deduplicated(make_client):
    """The header is optional; without it two identical calls are two actions."""
    identity = _identity()
    client = make_client(identity)

    first = client.post(CREATE, json={"display_name": "No key"})
    second = client.post(CREATE, json={"display_name": "No key"})
    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text
    assert first.json()["workspace"]["id"] != second.json()["workspace"]["id"]
    assert len(_org_workspaces(identity["uid"])) == 2


def test_non_mutating_read_ignores_the_key(make_client):
    identity = _identity()
    client = make_client(identity)
    client.post(CREATE, json={"display_name": "Read org"})
    response = client.get(f"{PLATFORM}/me/workspaces", headers={KEY_HEADER: "read-key"})
    assert response.status_code == 200, response.text
    assert "X-Idempotency-Replay" not in response.headers


# --- replay -----------------------------------------------------------------

def test_replay_returns_original_result_without_a_new_side_effect(make_client):
    identity = _identity()
    client = make_client(identity)
    key = f"key-{uuid.uuid4()}"

    first = client.post(CREATE, json={"display_name": "Idempotent org"}, headers={KEY_HEADER: key})
    assert first.status_code == 201, first.text

    replay = client.post(CREATE, json={"display_name": "Idempotent org"}, headers={KEY_HEADER: key})
    assert replay.status_code == 201, replay.text
    assert replay.headers.get("X-Idempotency-Replay") == "true"
    assert replay.json()["workspace"]["id"] == first.json()["workspace"]["id"]
    # Exactly one workspace: the replay did not execute the handler again.
    assert len(_org_workspaces(identity["uid"])) == 1


# --- different digest -------------------------------------------------------

def test_same_key_different_digest_is_a_conflict(make_client):
    identity = _identity()
    client = make_client(identity)
    key = f"key-{uuid.uuid4()}"

    first = client.post(CREATE, json={"display_name": "Original"}, headers={KEY_HEADER: key})
    assert first.status_code == 201, first.text

    conflict = client.post(CREATE, json={"display_name": "Different"}, headers={KEY_HEADER: key})
    assert conflict.status_code == 409, conflict.text
    assert _refusal(conflict)["code"] == "idempotency_key_conflict"
    assert len(_org_workspaces(identity["uid"])) == 1


# --- subject isolation ------------------------------------------------------

def test_a_different_subject_cannot_replay_another_tenants_result(make_client, monkeypatch):
    """The key is scoped by subject. Same key + operation must not leak across tenants."""
    alice = _identity()
    bob = _identity()

    # Same key and same operation, different authenticated subjects.
    missing_key = f"shared-{uuid.uuid4()}"

    a = make_client(alice)
    first = a.post(CREATE, json={"display_name": "Alice org"}, headers={KEY_HEADER: missing_key})
    assert first.status_code == 201, first.text
    alice_workspace = first.json()["workspace"]["id"]

    b = make_client(bob)
    second = b.post(CREATE, json={"display_name": "Alice org"}, headers={KEY_HEADER: missing_key})
    # Bob is a *new* execution under his own subject, never Alice's cached result.
    assert second.status_code == 201, second.text
    assert second.headers.get("X-Idempotency-Replay") is None
    assert second.json()["workspace"]["id"] != alice_workspace

    # Alice still owns exactly her one workspace; Bob owns only his own.
    assert [w["id"] for w in _org_workspaces(alice["uid"])] == [alice_workspace]
    assert len(_org_workspaces(bob["uid"])) == 1


# --- concurrent / in-progress ----------------------------------------------

def test_in_progress_claim_is_rejected_then_retryable(make_client, monkeypatch):
    """While a claim is IN_PROGRESS a second attempt is refused, not double-applied."""
    import solspire.platform_idempotency as idem

    identity = _identity()
    client = make_client(identity)
    key = f"key-{uuid.uuid4()}"

    # Simulate a request that has not finished: the completion write is a no-op,
    # so the claim stays IN_PROGRESS after the first call returns.
    monkeypatch.setattr(idem.get_idempotency_store(), "complete", lambda *a, **k: None)

    first = client.post(CREATE, json={"display_name": "Stuck org"}, headers={KEY_HEADER: key})
    assert first.status_code == 201, first.text

    again = client.post(CREATE, json={"display_name": "Stuck org"}, headers={KEY_HEADER: key})
    assert again.status_code == 409, again.text
    assert _refusal(again)["code"] == "idempotency_in_progress"
    assert len(_org_workspaces(identity["uid"])) == 1


def test_handler_failure_releases_the_key_for_a_clean_retry(make_client):
    """A domain error must not poison the key: it is released so the retry can run."""
    identity = _identity()
    client = make_client(identity)
    key = f"key-{uuid.uuid4()}"

    created = client.post(CREATE, json={"display_name": "Before"}, headers={KEY_HEADER: key + "-c"})
    assert created.status_code == 201, created.text
    workspace = created.json()["workspace"]
    path = f"{CREATE}/{workspace['id']}"

    # Stale version -> the handler raises a domain 409. The key is released.
    stale = client.patch(
        path, json={"display_name": "After"}, headers={KEY_HEADER: key, "If-Match": "999"},
    )
    assert stale.status_code == 409, stale.text

    # Same key, now with the correct version: executes (no lingering IN_PROGRESS claim).
    ok = client.patch(
        path, json={"display_name": "After"},
        headers={KEY_HEADER: key, "If-Match": str(workspace["version"])},
    )
    assert ok.status_code == 200, ok.text
    assert ok.headers.get("X-Idempotency-Replay") is None
    assert ok.json()["workspace"]["display_name"] == "After"


# --- identity guard ---------------------------------------------------------

def test_key_without_resolvable_subject_is_rejected(monkeypatch):
    from api import auth as auth_mod
    from api.main import app

    app.dependency_overrides[auth_mod.require_auth] = lambda: {"uid": ""}
    try:
        client = TestClient(app)
        response = client.post(CREATE, json={"display_name": "x"}, headers={KEY_HEADER: "k"})
    finally:
        app.dependency_overrides.pop(auth_mod.require_auth, None)
    assert response.status_code == 401, response.text
    assert _refusal(response)["code"] == "subject_unresolved"


# --- store state machine (unit) --------------------------------------------

def test_store_state_machine_new_in_progress_execute_replay_conflict():
    from solspire.platform_idempotency import get_idempotency_store

    store = get_idempotency_store()
    subject, op, key, digest = f"s-{uuid.uuid4()}", "POST /op", "k", "d1"

    assert store.begin(subject, op, key, digest)["state"] == "new"
    # Same digest, not yet completed -> still in progress.
    assert store.begin(subject, op, key, digest)["state"] == "in_progress"
    # Different digest -> conflict, regardless of completion state.
    assert store.begin(subject, op, key, "d2")["state"] == "conflict_digest"

    store.complete(subject, op, key, digest, 201, '{"ok": true}')
    replay = store.begin(subject, op, key, digest)
    assert replay["state"] == "replay"
    assert replay["response_status"] == 201
    assert replay["response_body"] == '{"ok": true}'


def test_store_scopes_keys_by_subject():
    """The unique scope includes the subject: two tenants may reuse the same key."""
    from solspire.platform_idempotency import get_idempotency_store

    store = get_idempotency_store()
    op, key, digest = "POST /shared", f"k-{uuid.uuid4()}", "d"
    alice, bob = f"s-{uuid.uuid4()}", f"s-{uuid.uuid4()}"
    assert store.begin(alice, op, key, digest)["state"] == "new"
    # Bob's claim is independent because the subject is part of the scope. If the
    # subject were dropped from the key, this would be "in_progress", not "new".
    assert store.begin(bob, op, key, digest)["state"] == "new"


def test_abort_removes_an_unfinished_claim():
    from solspire.platform_idempotency import get_idempotency_store

    store = get_idempotency_store()
    subject, op, key, digest = f"s-{uuid.uuid4()}", "POST /op2", "k", "d1"
    assert store.begin(subject, op, key, digest)["state"] == "new"
    store.abort(subject, op, key)
    # After abort the key is free again.
    assert store.begin(subject, op, key, digest)["state"] == "new"


# --- PostgreSQL parity ------------------------------------------------------

def test_store_state_machine_under_postgresql_when_available(monkeypatch):
    """Same state machine against real PostgreSQL, when a disposable DB is configured.

    The SQLite path always runs above. This proves the DDL and the dialect-aware
    DML (unique-scope insert/conflict, UPDATE, replay) behave identically on the
    canonical production backend. It is skipped unless ARKADIA_TEST_DATABASE_URL
    points at a disposable database, matching the persistence-contract suite.
    """
    test_url = os.environ.get("ARKADIA_TEST_DATABASE_URL", "").strip()
    if not test_url:
        pytest.skip("Set ARKADIA_TEST_DATABASE_URL to a disposable PostgreSQL database")

    from persistence import durable

    monkeypatch.setenv("DATABASE_URL", test_url)
    durable.reset_schema_cache()

    from solspire.platform_idempotency import IdempotencyStore

    store = IdempotencyStore()
    subject, op, key, digest = f"s-{uuid.uuid4()}", "POST /pg", f"k-{uuid.uuid4()}", "d1"

    assert store.begin(subject, op, key, digest)["state"] == "new"
    assert store.begin(subject, op, key, digest)["state"] == "in_progress"
    assert store.begin(subject, op, key, "d2")["state"] == "conflict_digest"

    store.complete(subject, op, key, digest, 201, '{"ok": true}')
    replay = store.begin(subject, op, key, digest)
    assert replay["state"] == "replay"
    assert replay["response_status"] == 201
    assert replay["response_body"] == '{"ok": true}'

    # A fresh key aborts cleanly and is reusable.
    key2 = f"k-{uuid.uuid4()}"
    assert store.begin(subject, op, key2, digest)["state"] == "new"
    store.abort(subject, op, key2)
    assert store.begin(subject, op, key2, digest)["state"] == "new"


# --- class guard: no mutating route may be left unwrapped -------------------

def test_every_mutating_route_is_idempotent_wrapped():
    from solspire.platform_workspace_router import router

    mutating = []
    for route in router.routes:
        if isinstance(route, APIRoute) and (set(route.methods) & _MUTATING):
            mutating.append(route)

    # Not vacuous: the platform router owns many mutating routes.
    assert len(mutating) >= 13, f"expected >=13 mutating routes, found {len(mutating)}"
    unwrapped = [r.path for r in mutating if not getattr(r.endpoint, "__idempotent__", False)]
    assert not unwrapped, f"mutating routes missing @idempotent: {unwrapped}"
