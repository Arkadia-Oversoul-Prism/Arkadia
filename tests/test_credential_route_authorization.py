"""F-1 — no credential-mutating route may be reachable without an identity.

Finding F-1 (`docs/engineering/evidence/mutation_auth_probe.json`, pulse
AO-EXEC-AUTH-01) proved that an unauthenticated caller could store, replace and
delete the provider and TTS credentials this deployment spends on every user's
behalf. This module holds the repaired boundary.

The boundary has two rules, both enforced as FastAPI dependencies so the OpenAPI
auth-boundary oracle can classify them from the route's dependency tree:

  * a write to a *process-global* credential store
    (`api.key_manager`, `api.key_pool`, `api.provider_key_store`,
    `api.tts_key_manager`) requires ``require_sovereign``;
  * a write to a *per-user* store (`api.user_key_store`) requires
    ``require_auth``, and the caller owns the rows it writes.

What this module deliberately does **not** claim:

  * The credential *reads* are not covered here. They were left anonymous by this
    change on purpose, so it could be reviewed on its own, and were then repaired
    under the same ownership rule in `tests/test_credential_read_authorization.py`
    (finding F-1b). The norm below stays scoped to mutations so that the two
    boundaries are judged by two detectors rather than one that pretends to cover
    both.
  * Strength in dev-mode: with no Firebase service account ``api.auth`` decodes
    identity without verifying a signature (finding F-2), so the guards below are
    forgeable locally. They are verified as *logic* here; their production
    strength depends on F-2, which is open.
"""
from __future__ import annotations

import base64
import json

import pytest
from fastapi.testclient import TestClient

import api.auth as auth
from api.main import app

# Every state-changing operation on a process-global or per-user credential
# store. The paths are literals because they are the contract under test; the
# *class-level* norm below is derived from the live route table instead.
CREDENTIAL_WRITES = [
    ("POST", "/api/provider-keys", {"provider": "openai", "key": "k-f1", "label": "t"}),
    ("DELETE", "/api/provider-keys/openai", None),
    ("PATCH", "/api/provider-keys/openai/reset-quota", None),
    ("POST", "/api/tts/keys", {"key": "k-f1", "label": "t"}),
    ("DELETE", "/api/tts/keys/nope", None),
    ("PATCH", "/api/tts/keys/nope/activate", None),
    ("PATCH", "/api/tts/keys/nope/reset-quota", None),
    ("POST", "/api/keys/pool/reset", None),
    ("POST", "/api/keys", {"key": "k-f1", "label": "t"}),
    ("DELETE", "/api/keys/nope", None),
    ("PATCH", "/api/keys/nope/activate", None),
    ("PATCH", "/api/keys/nope/reset-quota", None),
]

# A classification in either of these two means "an anonymous caller is served",
# which is what F-1 was. `optional_firebase_bearer` is the second shape: auth is
# attempted, and an anonymous caller falls through to a process-global store.
NO_IDENTITY_REQUIRED = {"anonymous_no_auth_guard", "optional_firebase_bearer"}

METHODS = {"get", "put", "post", "delete", "patch", "options", "head", "trace"}

needs_identity_tokens = pytest.mark.skipif(
    not auth._dev_mode,
    reason="identity tokens require the auth layer's dev-mode (no Firebase service account)",
)


def _bearer(**claims) -> dict[str, str]:
    payload = base64.urlsafe_b64encode(json.dumps(claims).encode()).rstrip(b"=").decode()
    return {"Authorization": f"Bearer header.{payload}.signature"}


def _sovereign_node_key() -> str | None:
    """Derive a sovereign identity from the node registry rather than naming one."""
    for node_key, node in auth._nodes_by_key.items():
        if node.get("access_level", 0) >= 3:
            return node_key
    return None


MEMBER = _bearer(user_id="f1-member", email="member@example.test")


@pytest.fixture(autouse=True)
def _sandbox_key_stores(tmp_path, monkeypatch):
    """Point every credential store at a temp dir, so a test cannot write data/."""
    from api import key_manager, provider_key_store, tts_key_manager

    monkeypatch.setattr(provider_key_store, "_PATH", tmp_path / "provider_keys.json")
    monkeypatch.setattr(tts_key_manager, "_KEYS_PATH", tmp_path / "tts_keys.json")
    monkeypatch.setattr(key_manager, "_KEYS_PATH", tmp_path / "api_keys.json")
    yield


@pytest.fixture(scope="module")
def client():
    return TestClient(app, raise_server_exceptions=False)


# ── The F-1 regression gate ──────────────────────────────────────────────────

@pytest.mark.parametrize("method,path,body", CREDENTIAL_WRITES,
                         ids=[f"{m} {p}" for m, p, _ in CREDENTIAL_WRITES])
def test_a_credential_write_refuses_an_anonymous_caller(client, method, path, body):
    """The exact requests that succeeded anonymously before the repair now 401.

    Status matters, not merely non-2xx: a 404 or 400 would mean the handler ran
    and only the lookup failed, which is the same defect with a valid identifier.
    """
    response = client.request(method, path, json=body)
    assert response.status_code == 401, (
        f"{method} {path} answered {response.status_code} without an identity: {response.text[:200]}"
    )


def test_the_anonymous_probe_accepts_no_mutation(client):
    """Class-level restatement of F-1: no credential write is accepted anonymously."""
    accepted = []
    for method, path, body in CREDENTIAL_WRITES:
        response = client.request(method, path, json=body)
        if response.status_code < 400:
            accepted.append((method, path, response.status_code))
    assert accepted == [], f"credential writes accepted without credentials: {accepted}"


# ── Legitimate capability is preserved ───────────────────────────────────────

@needs_identity_tokens
@pytest.mark.parametrize("method,path,body", [
    ("POST", "/api/provider-keys", {"provider": "openai", "key": "sk-sovereign", "label": "s"}),
    ("POST", "/api/tts/keys", {"key": "tts-sovereign", "label": "s"}),
    ("POST", "/api/keys/pool/reset", None),
])
def test_a_sovereign_can_still_configure_a_global_credential_store(client, method, path, body):
    """The repair must not remove the operator's ability to configure the system."""
    node_key = _sovereign_node_key()
    if node_key is None:
        pytest.skip("no sovereign node in the registry")
    response = client.request(method, path, json=body, headers=_bearer(user_id="f1-sov", node_key=node_key))
    assert response.status_code == 200, f"{method} {path} refused a sovereign: {response.text[:200]}"


@needs_identity_tokens
def test_a_sovereign_provider_write_is_actually_stored(client):
    """Status 200 is not the claim: the credential must land in the store."""
    node_key = _sovereign_node_key()
    if node_key is None:
        pytest.skip("no sovereign node in the registry")
    from api.provider_key_store import list_keys

    response = client.post(
        "/api/provider-keys",
        json={"provider": "openai", "key": "sk-sovereign-stored", "label": "s"},
        headers=_bearer(user_id="f1-sov", node_key=node_key),
    )
    assert response.status_code == 200, response.text[:200]
    stored = {entry["provider"]: entry for entry in list_keys()}
    assert "openai" in stored, f"provider key not persisted: {stored}"
    assert "sk-sovereign-stored" not in json.dumps(stored), "the full key must never be read back"


@needs_identity_tokens
@pytest.mark.parametrize("method,path,body", [
    ("POST", "/api/provider-keys", {"provider": "openai", "key": "sk-member", "label": "m"}),
    ("POST", "/api/tts/keys", {"key": "tts-member", "label": "m"}),
    ("POST", "/api/keys/pool/reset", None),
    ("DELETE", "/api/provider-keys/gemini", None),
])
def test_a_member_cannot_write_a_process_global_credential_store(client, method, path, body):
    """An authenticated member owns rows, not the deployment's credentials."""
    response = client.request(method, path, json=body, headers=MEMBER)
    assert response.status_code == 403, (
        f"{method} {path} let a non-sovereign member write a global store: "
        f"{response.status_code} {response.text[:200]}"
    )


@needs_identity_tokens
def test_a_member_writes_only_their_own_per_user_rows(client):
    """The per-user store stays usable, and stays scoped to its owner."""
    other = _bearer(user_id="f1-other", email="other@example.test")

    created = client.post("/api/keys", json={"key": "AIza-member-own", "label": "m"}, headers=MEMBER)
    assert created.status_code == 200, created.text[:200]

    mine = client.get("/api/keys", headers=MEMBER)
    theirs = client.get("/api/keys", headers=other)
    assert mine.status_code == 200 and theirs.status_code == 200

    mine_labels = [entry["label"] for entry in mine.json()["keys"]]
    theirs_labels = [entry["label"] for entry in theirs.json()["keys"]]
    assert "m" in mine_labels
    assert theirs_labels == [], f"a member read another principal's keys: {theirs_labels}"


# ── The class-level norm, derived from the live route table ───────────────────

def _credential_mutations() -> list[tuple[str, str, dict]]:
    """Every mutating operation whose path carries a `keys` segment, from the live app.

    Derived, so a credential route added later is judged by the same rule instead
    of needing this list to be maintained. `/api/nodes/{node_key}/...` is not in
    the family: its segment is `{node_key}`, a node identifier, not a credential.
    """
    app.openapi_schema = None
    paths = app.openapi().get("paths", {})
    found = []
    for path, item in paths.items():
        segments = [segment for segment in path.split("/") if segment]
        if not any(segment == "keys" or segment.endswith("-keys") for segment in segments):
            continue
        for method, operation in item.items():
            if method.lower() not in METHODS or method.lower() == "get":
                continue
            boundary = operation.get("x-arkadia-auth-boundary", {})
            found.append((method.upper(), path, boundary))
    return found


def _unauthenticated_mutations(boundaries) -> list[str]:
    """The detector. A mutation is a violation when an anonymous caller is served."""
    return [
        f"{method} {path} ({boundary.get('classification')})"
        for method, path, boundary in boundaries
        if boundary.get("classification") in NO_IDENTITY_REQUIRED
    ]


def test_no_credential_mutation_is_classified_as_anonymous():
    """The F-1 class, judged over the whole live route table rather than 12 literals."""
    boundaries = _credential_mutations()
    assert boundaries, "the derived credential family is empty, so this norm is vacuous"
    assert _unauthenticated_mutations(boundaries) == []


def test_the_norm_actually_rejects_the_pre_repair_boundaries():
    """Negative control: the detector must report the shapes F-1 was made of.

    Without this, a detector that always returns `[]` would pass the norm above
    and the norm would be decoration. Both pre-repair classifications are fed in,
    and the detector is required to name both.
    """
    pre_repair = [
        ("POST", "/api/provider-keys", {"classification": "anonymous_no_auth_guard"}),
        ("POST", "/api/keys", {"classification": "optional_firebase_bearer"}),
        ("GET", "/api/provider-keys", {"classification": "anonymous_no_auth_guard"}),
    ]
    reported = _unauthenticated_mutations(
        [entry for entry in pre_repair if entry[0] != "GET"]
    )
    assert len(reported) == 2, f"the detector missed a violation shape: {reported}"
    assert any("anonymous_no_auth_guard" in item for item in reported)
    assert any("optional_firebase_bearer" in item for item in reported)
