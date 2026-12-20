"""Phase 4 — project-scoped repository resolution.

A project repository link is a *declaration*. Authorization is a separate,
verified reading taken with the caller's own GitHub connection. These tests
prove the declaration never becomes a grant, that the reading is scoped to the
caller and the project, and that the platform's own credential is never used
to authorize a user's repository.

Transport is stubbed (``httpx.Client``), so the real verification logic runs
without network access. Nothing under test is replaced.
"""
from __future__ import annotations

import base64
import json
import os
import tempfile

import pytest

_tmpdir = tempfile.mkdtemp(prefix="arkadia_repo_auth_")
_SOL_DB = os.path.join(_tmpdir, "solspire_projects.db")

from fastapi import FastAPI
from fastapi.testclient import TestClient

import api.source_connections as source_connections
import solspire.project_manager as pm_mod
import solspire.project_store as store_mod
import solspire.repository_access as repo_access
from solspire.console_router import router as solspire_router

USER_A = "repo-user-a"
USER_B = "repo-user-b"


# ── transport stub ────────────────────────────────────────────────────────────

class _Response:
    def __init__(self, status_code: int, body: dict | None = None):
        self.status_code = status_code
        self._body = body or {}

    def json(self) -> dict:
        return self._body


class _RecordingClient:
    """Records every request so a test can assert no call was made at all."""

    calls: list[tuple[str, dict]] = []
    response: _Response = _Response(200, {})

    def __init__(self, *args, **kwargs):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def get(self, url, headers=None):
        type(self).calls.append((url, headers or {}))
        return type(self).response


@pytest.fixture(autouse=True)
def isolated_vault(monkeypatch):
    """Point the credential vault at a temp file and reset transport state.

    The credential resolver is injected here exactly as the composition root
    injects it in ``api/main.py``: the real vault, reached through the real
    seam. Only the wiring is supplied, so the verification logic under test is
    the production one.
    """
    monkeypatch.setenv("SOVEREIGN_KEY", "phase4-test-sovereign-key")
    vault = source_connections.Path(_tmpdir) / "source_connections.json"
    if vault.exists():
        vault.unlink()
    monkeypatch.setattr(source_connections, "_PATH", vault)
    repo_access.configure_credential_source(lambda user: source_connections.get_connection(user, "github"))
    _RecordingClient.calls = []
    _RecordingClient.response = _Response(200, {})
    monkeypatch.setattr(repo_access.httpx, "Client", _RecordingClient)
    yield
    repo_access.configure_credential_source(None)


def _connect_github(uid: str, token: str = "ghp_user_token_value", repository: str = "o/r") -> None:
    source_connections.connect({"uid": uid}, "github", {"token": token, "repository": repository})


# ── A. The adapter must address the repository the caller selected ────────────

def test_selected_repository_reaches_the_adapter():
    """Regression guard: the builder set ``obj.repository`` while the adapter
    read ``self.repo``, so a selected repository was silently discarded."""
    from api.source_connections import build_corpus_source

    adapter = build_corpus_source("github", {"token": "t", "repository": "Personal-Writer/novel"})
    assert adapter.repo == "Personal-Writer/novel"
    assert adapter._api_base == "https://api.github.com/repos/Personal-Writer/novel"
    assert adapter._raw_base == "https://raw.githubusercontent.com/Personal-Writer/novel/main"


def test_absent_selection_is_unconfigured_not_arkadia(monkeypatch):
    """No implicit attachment of Arkadia's own repository."""
    monkeypatch.delenv("CORPUS_GITHUB_REPO", raising=False)
    from api.source_connections import build_corpus_source

    adapter = build_corpus_source("github", {"token": "t"})
    assert adapter.repo == ""
    assert adapter.is_configured() is False
    assert "Arkadia-Oversoul-Prism/Arkadia" not in adapter._api_base


@pytest.mark.parametrize("bad", ["../../etc/passwd", "https://evil.example/x", "o/r?x=1", "no-slash"])
def test_malformed_repository_is_refused(bad):
    from api.source_connections import build_corpus_source

    with pytest.raises(ValueError):
        build_corpus_source("github", {"token": "t", "repository": bad})
    with pytest.raises(ValueError):
        source_connections.connect({"uid": USER_A}, "github", {"token": "t", "repository": bad})


# ── B. Verification semantics ─────────────────────────────────────────────────

def test_an_unwired_credential_source_authorizes_nothing():
    """Fail closed: no resolver means no connection, not ambient credentials."""
    repo_access.configure_credential_source(None)
    try:
        assert repo_access.connection_present({"uid": USER_A}) is False
        reading = repo_access.verify_repository_access({"uid": USER_A}, "o", "r")
        assert reading["state"] == repo_access.NO_CONNECTION
        assert reading["authorized"] is False
        assert _RecordingClient.calls == []
    finally:
        repo_access.configure_credential_source(
            lambda user: source_connections.get_connection(user, "github")
        )


def test_a_failing_resolver_is_a_reading_not_a_crash():
    def explode(user):
        raise RuntimeError("vault unavailable")

    repo_access.configure_credential_source(explode)
    try:
        reading = repo_access.verify_repository_access({"uid": USER_A}, "o", "r")
        assert reading["state"] == repo_access.NO_CONNECTION
        assert reading["authorized"] is False
    finally:
        repo_access.configure_credential_source(
            lambda user: source_connections.get_connection(user, "github")
        )


def test_the_composition_root_wires_the_credential_source():
    """The seam is only useful if api/main.py actually injects it."""
    from pathlib import Path

    text = (Path(__file__).resolve().parents[1] / "api" / "main.py").read_text(encoding="utf-8")
    assert "configure_credential_source" in text, (
        "api/main.py does not wire the repository credential source, so every "
        "repository reading would be no_connection in production"
    )


def test_no_connection_is_reported_without_calling_github():
    reading = repo_access.verify_repository_access({"uid": USER_A}, "o", "r")
    assert reading["state"] == repo_access.NO_CONNECTION
    assert reading["authorized"] is False
    assert _RecordingClient.calls == []


def test_platform_token_never_authorizes_a_user_without_a_connection(monkeypatch):
    """The deployment's own GITHUB_TOKEN is not the caller's authority."""
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_platform_owned_token")
    reading = repo_access.verify_repository_access({"uid": USER_B}, "o", "r")
    assert reading["state"] == repo_access.NO_CONNECTION
    assert reading["authorized"] is False
    assert _RecordingClient.calls == [], "the platform credential was used to authorize a user"


def test_verified_reading_records_permissions_and_uses_the_caller_token():
    _connect_github(USER_A, token="ghp_alice_secret")
    _RecordingClient.response = _Response(200, {
        "full_name": "o/r", "default_branch": "trunk",
        "permissions": {"pull": True, "push": True, "admin": False},
    })
    reading = repo_access.verify_repository_access({"uid": USER_A}, "o", "r")
    assert reading["state"] == repo_access.VERIFIED
    assert reading["authorized"] is True
    assert reading["default_branch"] == "trunk"
    assert reading["permissions"] == {"pull": True, "push": True, "admin": False}
    assert reading["can_write_observed"] is True
    # The caller's token was presented...
    assert _RecordingClient.calls[0][1]["Authorization"] == "Bearer ghp_alice_secret"
    # ...and never returned in the reading.
    assert "ghp_alice_secret" not in json.dumps(reading)


@pytest.mark.parametrize("status,state", [
    (404, repo_access.NOT_FOUND),
    (403, repo_access.FORBIDDEN),
    (401, repo_access.CREDENTIAL_REJECTED),
    (500, repo_access.UNREACHABLE),
])
def test_http_failures_are_readings_not_grants(status, state):
    _connect_github(USER_A)
    _RecordingClient.response = _Response(status)
    reading = repo_access.verify_repository_access({"uid": USER_A}, "o", "r")
    assert reading["state"] == state
    assert reading["authorized"] is False


def test_invalid_slug_is_refused_before_any_request():
    _connect_github(USER_A)
    reading = repo_access.verify_repository_access({"uid": USER_A}, "..", "r")
    assert reading["state"] == repo_access.INVALID_SLUG
    assert _RecordingClient.calls == []


# ── C. Routes: declaration, isolation, re-verification ───────────────────────

def _b64(data: dict) -> str:
    return base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=").decode()


def _headers(uid: str) -> dict:
    token = f"{_b64({'alg': 'none', 'typ': 'JWT'})}.{_b64({'user_id': uid})}.sig"
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module")
def client():
    old_pm, old_store = pm_mod._DB_PATH, store_mod._DB_PATH
    pm_mod._DB_PATH = store_mod._DB_PATH = _SOL_DB
    app = FastAPI()
    app.include_router(solspire_router)
    with TestClient(app) as c:
        yield c
    pm_mod._DB_PATH, store_mod._DB_PATH = old_pm, old_store


@pytest.fixture(scope="module")
def project_a(client):
    return client.post("/solspire/projects", json={"name": "Writer"}, headers=_headers(USER_A)).json()["project"]


@pytest.fixture(scope="module")
def project_b(client):
    return client.post("/solspire/projects", json={"name": "Other"}, headers=_headers(USER_B)).json()["project"]


def test_link_without_connection_is_a_declaration_only(client, project_a):
    r = client.post(f"/solspire/projects/{project_a['id']}/repositories",
                    json={"owner": "octo", "repo": "secret-repo"}, headers=_headers(USER_A))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["verified_state"] == repo_access.NO_CONNECTION
    assert body["authorization"]["authorized"] is False
    assert body["authorization"]["connection_present"] is False


def test_verified_link_reports_authorization(client, project_a):
    _connect_github(USER_A)
    _RecordingClient.response = _Response(200, {
        "full_name": "Personal-Writer/novel", "default_branch": "main",
        "permissions": {"pull": True, "push": False},
    })
    r = client.post(f"/solspire/projects/{project_a['id']}/repositories",
                    json={"owner": "Personal-Writer", "repo": "novel"}, headers=_headers(USER_A))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["authorization"]["state"] == repo_access.VERIFIED
    assert body["authorization"]["authorized"] is True
    assert body["authorization"]["default_branch"] == "main"

    listing = client.get(f"/solspire/projects/{project_a['id']}/repositories", headers=_headers(USER_A)).json()
    assert listing["github_connection"] is True
    verified = [x for x in listing["repositories"] if x["repo"] == "novel"]
    assert verified and verified[0]["authorization"]["authorized"] is True


def test_invalid_slug_is_refused_by_the_route(client, project_a):
    r = client.post(f"/solspire/projects/{project_a['id']}/repositories",
                    json={"owner": "..", "repo": "etc"}, headers=_headers(USER_A))
    assert r.status_code == 400


def test_another_user_cannot_see_or_touch_the_link(client, project_a, project_b):
    """Project scoping: B's project never lists A's repository, and B cannot
    verify or unlink it even holding its id."""
    repo_id = client.post(f"/solspire/projects/{project_a['id']}/repositories",
                          json={"owner": "octo", "repo": "private-work"},
                          headers=_headers(USER_A)).json()["id"]

    listing_b = client.get(f"/solspire/projects/{project_b['id']}/repositories", headers=_headers(USER_B)).json()
    assert [x for x in listing_b["repositories"] if x["id"] == repo_id] == []

    # B cannot reach A's project at all (existence is not leaked).
    assert client.get(f"/solspire/projects/{project_a['id']}/repositories",
                      headers=_headers(USER_B)).status_code == 404
    assert client.post(f"/solspire/projects/{project_a['id']}/repositories/{repo_id}/verify",
                       headers=_headers(USER_B)).status_code == 404
    assert client.delete(f"/solspire/projects/{project_a['id']}/repositories/{repo_id}",
                         headers=_headers(USER_B)).status_code == 404

    # The link survives B's attempts.
    still_there = client.get(f"/solspire/projects/{project_a['id']}/repositories",
                             headers=_headers(USER_A)).json()["repositories"]
    assert any(x["id"] == repo_id for x in still_there)


def test_verification_is_per_caller_not_per_repository(client, project_a):
    """A repository A verified is still unverified for B, who has no connection."""
    _connect_github(USER_A)
    _RecordingClient.response = _Response(200, {"full_name": "o/shared", "default_branch": "main",
                                                "permissions": {"pull": True}})
    a_row = client.post(f"/solspire/projects/{project_a['id']}/repositories",
                        json={"owner": "o", "repo": "shared"}, headers=_headers(USER_A)).json()
    assert a_row["authorization"]["authorized"] is True

    source_connections.disconnect({"uid": USER_A}, "github")
    reading_b = repo_access.verify_repository_access({"uid": USER_B}, "o", "shared")
    assert reading_b["state"] == repo_access.NO_CONNECTION
    assert reading_b["authorized"] is False


def test_verify_refreshes_a_stored_reading(client, project_a):
    _connect_github(USER_A)
    _RecordingClient.response = _Response(200, {"full_name": "o/refresh", "default_branch": "main",
                                                "permissions": {"pull": True}})
    row = client.post(f"/solspire/projects/{project_a['id']}/repositories",
                      json={"owner": "o", "repo": "refresh"}, headers=_headers(USER_A)).json()
    assert row["authorization"]["state"] == repo_access.VERIFIED

    # Access is later withdrawn at the provider.
    _RecordingClient.response = _Response(404)
    refreshed = client.post(f"/solspire/projects/{project_a['id']}/repositories/{row['id']}/verify",
                            headers=_headers(USER_A)).json()
    assert refreshed["authorization"]["state"] == repo_access.NOT_FOUND
    assert refreshed["authorization"]["authorized"] is False


def test_link_survives_a_lost_connection_but_loses_authorization(client, project_a):
    _connect_github(USER_A)
    _RecordingClient.response = _Response(200, {"full_name": "o/keep", "default_branch": "main",
                                                "permissions": {"pull": True}})
    client.post(f"/solspire/projects/{project_a['id']}/repositories",
                json={"owner": "o", "repo": "keep"}, headers=_headers(USER_A))
    source_connections.disconnect({"uid": USER_A}, "github")

    listing = client.get(f"/solspire/projects/{project_a['id']}/repositories", headers=_headers(USER_A)).json()
    assert listing["github_connection"] is False
    row = next(x for x in listing["repositories"] if x["repo"] == "keep")
    # The declaration remains; it is not silently upgraded to authorized.
    assert row["authorization"]["connection_present"] is False
    assert row["authorization"]["authorized"] is False


# ── D. Resolution: authorize and read, per project ───────────────────────────

def test_resolution_reports_authorized_branch_head(client):
    from solspire.project_store import link_repository

    project = client.post("/solspire/projects", json={"name": "Resolver"},
                          headers=_headers(USER_A)).json()["project"]
    link_repository(project["id"], "Personal-Writer", "novel", branch="main")
    _connect_github(USER_A)

    # First call: repo metadata. Second call: the branch.
    _RecordingClient.response = _Response(200, {
        "full_name": "Personal-Writer/novel", "default_branch": "main",
        "permissions": {"pull": True, "push": False},
    })
    original_get = _RecordingClient.get
    branch_body = {"name": "main", "protected": True, "commit": {"sha": "a" * 40}}

    def get(self, url, headers=None):
        type(self).calls.append((url, headers or {}))
        if "/branches/" in url:
            return _Response(200, branch_body)
        return type(self).response

    _RecordingClient.get = get
    try:
        res = client.get(f"/solspire/projects/{project['id']}/repository-resolution",
                         headers=_headers(USER_A)).json()
    finally:
        _RecordingClient.get = original_get

    assert res["declared_count"] == 1
    assert res["authorized_count"] == 1
    assert res["observed_count"] == 1
    assert res["resolved"] is True
    entry = res["repositories"][0]
    assert entry["authorization"]["state"] == repo_access.VERIFIED
    assert entry["observation"]["state"] == "observed"
    assert entry["observation"]["head_short"] == "a" * 12
    assert entry["observation"]["protected"] is True


def test_resolution_does_not_read_an_unauthorized_repository(client):
    from solspire.project_store import link_repository

    project = client.post("/solspire/projects", json={"name": "NoConn"},
                          headers=_headers(USER_A)).json()["project"]
    link_repository(project["id"], "o", "unreachable", branch="main")

    _RecordingClient.calls = []
    res = client.get(f"/solspire/projects/{project['id']}/repository-resolution",
                     headers=_headers(USER_A)).json()
    assert res["resolved"] is False
    assert res["authorized_count"] == 0
    entry = res["repositories"][0]
    assert entry["authorization"]["state"] == repo_access.NO_CONNECTION
    assert entry["observation"]["state"] == "unavailable"
    assert entry["observation"]["reason"]
    assert _RecordingClient.calls == [], "an unauthorized repository was read anyway"


def test_resolution_is_project_scoped(client, project_b):
    _connect_github(USER_A)
    res_b = client.get(f"/solspire/projects/{project_b['id']}/repository-resolution",
                       headers=_headers(USER_B)).json()
    # B sees only B's declarations — never A's.
    assert all(r["owner"] != "Personal-Writer" for r in res_b["repositories"])
    assert client.get(f"/solspire/projects/{project_b['id']}/repository-resolution",
                      headers=_headers(USER_A)).status_code == 404
