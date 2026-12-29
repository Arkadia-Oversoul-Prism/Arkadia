"""F-1b — no credential-*reading* route may be served to an anonymous caller.

The F-1 repair (`tests/test_credential_route_authorization.py`) authenticated the
credential *writes* and left the reads anonymous on purpose, so that change could
be reviewed on its own. The residual was recorded as finding F-1b: four read
operations answered with no identity at all and disclosed, per provider, a masked
credential (`key[:4] + "****" + key[-4:]`) and the presence of an environment
fallback. That is not a credential, but it is deployment configuration, and
`GET /api/keys` served the *process-global* store to an anonymous caller.

The repaired boundary follows the same ownership rule as the writes, because the
rule is about who owns the rows, not about the HTTP method:

  * a read of a *per-user* store (`api.user_key_store`) requires ``require_auth``
    and returns only the caller's own rows;
  * a read of a *process-global* store (`api.key_manager` via the pool,
    `api.provider_key_store`, `api.tts_key_manager`) requires
    ``require_sovereign``.

What this module does **not** claim:

  * Strength in dev-mode: with no Firebase service account ``api.auth`` decodes
    identity without verifying a signature (finding F-2), so these guards are
    forgeable locally. They are verified as *logic*; their production strength
    depends on F-2, which is open and is an operator/credential decision.
  * That no other route discloses configuration. This module's derived norm is
    scoped to the credential family (`/api/keys`, `/api/provider-keys`,
    `/api/tts/keys`, `/api/keys/pool`, `/solspire/providers/keys`); it says
    nothing about unrelated surfaces.
"""
from __future__ import annotations

import base64
import json

import pytest
from fastapi.testclient import TestClient

import api.auth as auth
from api.main import app

#: The four operations F-1b named, with the boundary each must carry. The
#: literals are the contract under test; the *class-level* norm below is derived
#: from the live route table so a credential read added later is judged too.
CREDENTIAL_READS = [
    ("GET", "/api/keys", "firebase_bearer"),
    ("GET", "/api/provider-keys", "firebase_bearer_sovereign"),
    ("GET", "/api/tts/keys", "firebase_bearer_sovereign"),
    ("GET", "/api/keys/pool", "firebase_bearer_sovereign"),
]

GLOBAL_READS = [entry for entry in CREDENTIAL_READS if entry[2] == "firebase_bearer_sovereign"]

#: A classification in either of these means "an anonymous caller is served",
#: which is what F-1b was. `optional_firebase_bearer` is the subtler shape: auth
#: is attempted and an anonymous caller falls through to a global store.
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


MEMBER = _bearer(user_id="f1b-member", email="member@example.test")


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


# ── The F-1b regression gate ─────────────────────────────────────────────────

@pytest.mark.parametrize("method,path,expected", CREDENTIAL_READS,
                         ids=[f"{m} {p}" for m, p, _ in CREDENTIAL_READS])
def test_a_credential_read_refuses_an_anonymous_caller(client, method, path, expected):
    """The exact requests that answered anonymously before the repair now 401.

    Status matters, not merely non-2xx: a 404 would mean the handler ran and only
    a lookup failed, which is the same defect behind a valid identifier.
    """
    response = client.request(method, path)
    assert response.status_code == 401, (
        f"{method} {path} answered {response.status_code} without an identity: {response.text[:200]}"
    )


def test_the_anonymous_probe_reads_no_credential_metadata(client):
    """Class-level restatement of F-1b over the four named operations."""
    served = [
        (method, path, client.request(method, path).status_code)
        for method, path, _ in CREDENTIAL_READS
        if client.request(method, path).status_code < 400
    ]
    assert served == [], f"credential reads served without credentials: {served}"


# ── Legitimate capability is preserved ───────────────────────────────────────

@needs_identity_tokens
@pytest.mark.parametrize("method,path,_expected", GLOBAL_READS,
                         ids=[f"{m} {p}" for m, p, _ in GLOBAL_READS])
def test_a_member_cannot_read_a_process_global_credential_store(client, method, path, _expected):
    """An authenticated member owns rows, not the deployment's credentials."""
    response = client.request(method, path, headers=MEMBER)
    assert response.status_code == 403, (
        f"{method} {path} let a non-sovereign member read a global store: "
        f"{response.status_code} {response.text[:200]}"
    )


@needs_identity_tokens
def test_a_member_reads_only_their_own_per_user_keys(client):
    """The per-user read stays usable, and stays scoped to its owner."""
    other = _bearer(user_id="f1b-other", email="other@example.test")

    created = client.post("/api/keys", json={"key": "AIza-f1b-member-own", "label": "m"}, headers=MEMBER)
    assert created.status_code == 200, created.text[:200]

    mine = client.get("/api/keys", headers=MEMBER)
    theirs = client.get("/api/keys", headers=other)
    assert mine.status_code == 200 and theirs.status_code == 200

    assert "m" in [entry["label"] for entry in mine.json()["keys"]]
    assert theirs.json()["keys"] == [], (
        f"a member read another principal's keys: {theirs.json()['keys']}"
    )


@needs_identity_tokens
def test_a_sovereign_reads_the_masked_global_stores(client):
    """The repair must not remove the operator's ability to inspect the stores.

    The positive assertion (the masked record is present) is what makes the
    negative one meaningful: an empty list would also contain no full secret.
    """
    node_key = _sovereign_node_key()
    if node_key is None:
        pytest.skip("no sovereign node in the registry")

    from api.provider_key_store import set_key
    from api.tts_key_manager import add_key as add_tts_key

    set_key("openai", "sk-f1b-secret-value", "f1b")
    add_tts_key("tts-f1b-secret-value", "f1b")

    headers = _bearer(user_id="f1b-sov", node_key=node_key)

    providers = client.get("/api/provider-keys", headers=headers)
    assert providers.status_code == 200, providers.text[:200]
    provider_body = providers.text
    assert "sk-f****alue" in provider_body, f"the masked provider key was not readable: {provider_body[:300]}"
    assert "sk-f1b-secret-value" not in provider_body, "the full provider key must never be read back"

    tts = client.get("/api/tts/keys", headers=headers)
    assert tts.status_code == 200, tts.text[:200]
    assert "tts-****alue" in tts.text, f"the masked TTS key was not readable: {tts.text[:300]}"
    assert "tts-f1b-secret-value" not in tts.text, "the full TTS key must never be read back"

    pool = client.get("/api/keys/pool", headers=headers)
    assert pool.status_code == 200, pool.text[:200]
    assert set(pool.json()) >= {"size", "available", "cooled"}, pool.json()


# ── The class-level norm, derived from the live route table ───────────────────

def _credential_reads() -> list[tuple[str, str, dict]]:
    """Every reading operation whose path carries a `keys` segment, from the live app.

    Derived, so a credential read added later is judged by the same rule instead of
    needing the list above to be maintained. `/api/nodes/{node_key}/...` is not in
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
            if method.lower() not in METHODS or method.lower() != "get":
                continue
            boundary = operation.get("x-arkadia-auth-boundary", {})
            found.append((method.upper(), path, boundary))
    return found


def _unauthenticated_reads(boundaries) -> list[str]:
    """The detector. A read is a violation when an anonymous caller is served."""
    return [
        f"{method} {path} ({boundary.get('classification')})"
        for method, path, boundary in boundaries
        if boundary.get("classification") in NO_IDENTITY_REQUIRED
    ]


def test_no_credential_read_is_classified_as_anonymous():
    """The F-1b class, judged over the whole live route table rather than 4 literals."""
    boundaries = _credential_reads()
    assert boundaries, "the derived credential-read family is empty, so this norm is vacuous"
    assert _unauthenticated_reads(boundaries) == []


def test_every_named_read_carries_its_adjudicated_classification():
    """The four literals must still be the operations this module thinks they are."""
    live = {
        f"{method} {path}": boundary.get("classification")
        for method, path, boundary in _credential_reads()
    }
    for method, path, expected in CREDENTIAL_READS:
        assert live.get(f"{method} {path}") == expected, (
            f"{method} {path} is {live.get(f'{method} {path}')!r}, expected {expected!r}"
        )


def test_the_norm_actually_rejects_the_pre_repair_boundaries():
    """Negative control: the detector must report the shapes F-1b was made of.

    Without this, a detector that always returns `[]` would pass the norm above
    and the norm would be decoration.
    """
    pre_repair = [
        ("GET", "/api/provider-keys", {"classification": "anonymous_no_auth_guard"}),
        ("GET", "/api/tts/keys", {"classification": "anonymous_no_auth_guard"}),
        ("GET", "/api/keys/pool", {"classification": "anonymous_no_auth_guard"}),
        ("GET", "/api/keys", {"classification": "optional_firebase_bearer"}),
        ("GET", "/api/keys", {"classification": "firebase_bearer"}),
    ]
    reported = _unauthenticated_reads(pre_repair)
    assert len(reported) == 4, f"the detector missed a violation shape: {reported}"
    assert any("anonymous_no_auth_guard" in item for item in reported)
    assert any("optional_firebase_bearer" in item for item in reported)
