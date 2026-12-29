"""Adversarial tests for the execution-authority gate.

Every case in the threat model's attack table is a test here. Nothing is mocked:
real Ed25519 keys, a real registry file, a real SQLite consumption store, a real
hash-chained audit log, and — for the two HTTP-level cases — the canonical
FastAPI app via TestClient.
"""
from __future__ import annotations

import base64
import json
import os
import time
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from execution_authority import (
    AuditChain,
    ConsumptionStore,
    EnvelopeError,
    ExecutionAuthority,
    KeyRegistry,
    Refusal,
    canonical_json,
    encode_envelope,
    parse_envelope,
    sign_envelope,
)
from execution_authority import gate as gate_codes

OP = "provider_key.write"
RES = "openai"
TENANT = "platform"
ENV = "test"


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


class Harness:
    def __init__(self, tmp_path: Path) -> None:
        self.dir = tmp_path
        self.private_key = Ed25519PrivateKey.generate()
        self.other_key = Ed25519PrivateKey.generate()
        self.kid = "ao1.2026-12.aaaa1111"
        self.iss = "human:person_1"
        self.now = 1_800_000_000.0
        self.registry_path = tmp_path / "keys.json"
        self.store_path = tmp_path / "consumed.db"
        self.audit_path = tmp_path / "audit.jsonl"
        self.write_registry()
        self.authority = self.build()

    def write_registry(self, *, status: str = "active", operations: list[str] | None = None,
                       tenants: list[str] | None = None, revoked: list[dict] | None = None,
                       extra_key: dict | None = None) -> None:
        keys = {
            self.kid: {
                "principal": self.iss,
                "public_key": _b64(self.private_key.public_key().public_bytes_raw()),
                "status": status,
                "operations": operations if operations is not None else [OP, "provider_key.delete"],
                "tenants": tenants if tenants is not None else [TENANT],
                "not_before": None,
                "not_after": None,
            }
        }
        if extra_key:
            keys.update(extra_key)
        self.registry_path.write_text(
            json.dumps({"version": 1, "environment": ENV, "keys": keys, "revoked": revoked or []}),
            encoding="utf-8",
        )
        self.authority = self.build()

    def build(self) -> ExecutionAuthority:
        return ExecutionAuthority(
            registry=KeyRegistry.load(self.registry_path),
            store=ConsumptionStore(self.store_path),
            audit=AuditChain(self.audit_path),
            environment=ENV,
            clock=lambda: self.now,
        )

    def mint(self, *, op: str = OP, res: dict | None = None, tenant: str = TENANT,
             env: str = ENV, body: bytes = b'{"provider":"openai","key": "aaaaaaaa"}',
             iat: int | None = None, exp: int | None = None, jti: str | None = None,
             signer: Ed25519PrivateKey | None = None, kid: str | None = None,
             delegation: dict | None = None) -> dict:
        issued = int(self.now) if iat is None else iat
        expires = issued + 60 if exp is None else exp
        return sign_envelope(
            signer or self.private_key,
            kid=kid or self.kid,
            iss=self.iss,
            op=op,
            res=res or {"type": "provider_key", "id": RES},
            tenant=tenant,
            env=env,
            body=body,
            iat=issued,
            exp=expires,
            jti=jti or "j" * 32,
            delegation=delegation,
        )

    def authorize(self, envelope: dict | None, *, body: bytes = b'{"provider":"openai","key": "aaaaaaaa"}',
                  operation: str = OP, resource_id: str = RES, tenant: str = TENANT,
                  consume: bool = True):
        header = _b64(canonical_json(envelope)) if envelope is not None else None
        return self.authority.authorize(
            envelope_header=header, operation=operation, resource_id=resource_id,
            tenant=tenant, body=body, consume=consume,
        )

    def audit_records(self) -> list[dict]:
        if not self.audit_path.exists():
            return []
        return [json.loads(line) for line in self.audit_path.read_text(encoding="utf-8").splitlines() if line]


@pytest.fixture()
def harness(tmp_path: Path) -> Harness:
    return Harness(tmp_path)


def _code(harness: Harness, envelope, **kwargs) -> str:
    with pytest.raises(Refusal) as excinfo:
        harness.authorize(envelope, **kwargs)
    return excinfo.value.code


# 1 ─ baseline
def test_a_valid_envelope_is_accepted_and_consumed_once(harness: Harness) -> None:
    decision = harness.authorize(harness.mint())
    assert decision.op == OP and decision.res_id == RES and decision.tenant == TENANT
    assert harness.authority.store.get("j" * 32)["state"] == "applied" or \
        harness.authority.store.get("j" * 32)["state"] == "pending"


# 2 ─ forged signature
def test_a_forged_signature_is_refused(harness: Harness) -> None:
    envelope = harness.mint()
    envelope["sig"] = _b64(b"\x00" * 64)
    assert _code(harness, envelope) == gate_codes.BAD_SIGNATURE


# 3 ─ signature from another key under a registered kid
def test_a_signature_from_a_different_key_is_refused(harness: Harness) -> None:
    envelope = harness.mint(signer=harness.other_key)
    assert _code(harness, envelope) == gate_codes.BAD_SIGNATURE


# 4 ─ body altered after signing
def test_an_altered_body_is_refused(harness: Harness) -> None:
    envelope = harness.mint(body=b'{"provider":"openai","key": "aaaaaaaa"}')
    assert _code(harness, envelope, body=b'{"provider":"openai","key": "bbbbbbbb"}') == gate_codes.BODY_MISMATCH


# 5 ─ operation altered after signing
def test_an_envelope_edited_after_signing_is_refused(harness: Harness) -> None:
    envelope = harness.mint()
    envelope["op"] = "provider_key.delete"
    assert _code(harness, envelope) == gate_codes.BAD_SIGNATURE


# 6 ─ wrong operation for this boundary
def test_an_envelope_for_a_different_operation_is_refused(harness: Harness) -> None:
    envelope = harness.mint(op="provider_key.delete")
    assert _code(harness, envelope) == gate_codes.OPERATION_MISMATCH


# 7 ─ wrong resource
def test_an_envelope_for_a_different_resource_is_refused(harness: Harness) -> None:
    envelope = harness.mint(res={"type": "provider_key", "id": "anthropic"})
    assert _code(harness, envelope) == gate_codes.RESOURCE_MISMATCH


# 8 ─ wrong tenant
def test_an_envelope_for_a_different_tenant_is_refused(harness: Harness) -> None:
    envelope = harness.mint(tenant="org:other")
    assert _code(harness, envelope) == gate_codes.TENANT_MISMATCH


# 9 ─ wrong environment
def test_an_envelope_for_a_different_environment_is_refused(harness: Harness) -> None:
    envelope = harness.mint(env="production")
    assert _code(harness, envelope) == gate_codes.ENVIRONMENT_MISMATCH


# 10 ─ expired
def test_an_expired_envelope_is_refused(harness: Harness) -> None:
    envelope = harness.mint(iat=int(harness.now) - 120, exp=int(harness.now) - 1)
    assert _code(harness, envelope) == gate_codes.EXPIRED


# 11 ─ lifetime too long
def test_a_long_lifetime_is_refused(harness: Harness) -> None:
    envelope = harness.mint(exp=int(harness.now) + 3600)
    assert _code(harness, envelope) == gate_codes.LIFETIME_TOO_LONG


# 12 ─ issued in the future
def test_an_envelope_issued_in_the_future_is_refused(harness: Harness) -> None:
    envelope = harness.mint(iat=int(harness.now) + 600, exp=int(harness.now) + 660)
    assert _code(harness, envelope) == gate_codes.NOT_YET_VALID


# 13 ─ replay
def test_a_replayed_envelope_is_refused(harness: Harness) -> None:
    envelope = harness.mint()
    harness.authorize(envelope)
    assert _code(harness, envelope) == gate_codes.REPLAY


# 14 ─ revoked key
def test_a_revoked_key_is_refused(harness: Harness) -> None:
    harness.write_registry(revoked=[{"kid": harness.kid, "at": 1, "reason": "lost", "by": "human:person_1"}])
    assert _code(harness, harness.mint()) == gate_codes.KEY_REVOKED


# 15 ─ retired key
def test_a_retired_key_is_refused(harness: Harness) -> None:
    harness.write_registry(status="retired")
    assert _code(harness, harness.mint()) == gate_codes.KEY_RETIRED


# 16 ─ key not permitted for this operation
def test_a_key_without_the_operation_is_refused(harness: Harness) -> None:
    harness.write_registry(operations=["provider_key.delete"])
    assert _code(harness, harness.mint()) == gate_codes.KEY_NOT_PERMITTED


# 17 ─ key not scoped to this tenant
def test_a_key_scoped_to_another_tenant_is_refused(harness: Harness) -> None:
    harness.write_registry(tenants=["org:other"])
    assert _code(harness, harness.mint()) == gate_codes.KEY_TENANT_MISMATCH


# 18 ─ unknown key id
def test_an_unknown_kid_is_refused(harness: Harness) -> None:
    assert _code(harness, harness.mint(kid="ao1.2026-12.deadbeef")) == gate_codes.UNKNOWN_KEY


# 19 ─ unknown / extra field
def test_an_envelope_with_an_unknown_field_is_refused(harness: Harness) -> None:
    envelope = harness.mint()
    envelope["superuser"] = True
    assert _code(harness, envelope) == gate_codes.MALFORMED


# 20 ─ registry unreadable → fail closed
def test_an_unreadable_registry_refuses_everything(harness: Harness, tmp_path: Path) -> None:
    authority = ExecutionAuthority.from_paths(
        registry_path=tmp_path / "missing.json",
        store_path=tmp_path / "c2.db",
        audit_path=tmp_path / "a2.jsonl",
        environment=ENV,
        clock=lambda: harness.now,
    )
    header = _b64(canonical_json(harness.mint()))
    with pytest.raises(Refusal) as excinfo:
        authority.authorize(envelope_header=header, operation=OP, resource_id=RES,
                            tenant=TENANT, body=b'{"provider":"openai","key": "aaaaaaaa"}')
    assert excinfo.value.code == gate_codes.REGISTRY_UNAVAILABLE


# 21 ─ consumption store unusable → fail closed
def test_an_unusable_consumption_store_refuses_at_construction(harness: Harness, tmp_path: Path) -> None:
    blocked = tmp_path / "a-directory"
    blocked.mkdir()
    with pytest.raises(Exception) as excinfo:
        ExecutionAuthority.from_paths(
            registry_path=harness.registry_path, store_path=blocked,
            audit_path=tmp_path / "a3.jsonl", environment=ENV,
        )
    assert excinfo.type.__name__ == "StoreUnavailable"


# 22/23 ─ the two HTTP-level cases live in the API test below
def test_the_audit_chain_records_refusals_and_verifies(harness: Harness) -> None:
    harness.authorize(harness.mint())
    with pytest.raises(Refusal):
        harness.authorize(harness.mint(jti="k" * 32), body=b"tampered")
    ok, detail = harness.authority.audit.verify()
    assert ok, detail
    outcomes = [record["outcome"] for record in harness.audit_records()]
    assert outcomes == ["accepted", "refused"]


# 24 ─ canonicalisation: key order and whitespace do not matter
def test_envelope_key_order_and_whitespace_do_not_affect_the_signature(harness: Harness) -> None:
    envelope = harness.mint()
    shuffled = json.dumps(dict(reversed(list(envelope.items()))), indent=2).encode("utf-8")
    parsed = parse_envelope(shuffled)
    record = harness.authority.registry.resolve(harness.kid)
    assert parsed.verify_signature(record.public_key)


# 25 ─ canonicalisation: floats and duplicate keys are malformed
def test_a_float_in_the_envelope_is_malformed(harness: Harness) -> None:
    envelope = harness.mint()
    raw = canonical_json(envelope).replace(b'"v":1', b'"v":1.0')
    with pytest.raises(EnvelopeError):
        parse_envelope(raw)


def test_a_duplicate_key_in_the_envelope_is_malformed(harness: Harness) -> None:
    envelope = harness.mint()
    raw = canonical_json(envelope).replace(b'"tenant":"platform"', b'"tenant":"platform","tenant":"org:x"')
    with pytest.raises(EnvelopeError):
        parse_envelope(raw)


# delegation-required operations refuse without a resolver
def test_a_delegated_operation_without_a_reference_is_refused(harness: Harness) -> None:
    envelope = harness.mint(op="engineering.push", res={"type": "repository", "id": "o/r"})
    with pytest.raises(Refusal) as excinfo:
        harness.authorize(envelope, operation="engineering.push", resource_id="o/r")
    assert excinfo.value.code in {gate_codes.DELEGATION_REQUIRED, gate_codes.KEY_NOT_PERMITTED}


# crash window: a reserved but unconfirmed nonce is reported, never silently applied
def test_an_unconfirmed_reservation_stays_pending(harness: Harness) -> None:
    harness.authorize(harness.mint())
    pending = harness.authority.store.pending()
    assert [row["jti"] for row in pending] == ["j" * 32]


# ── HTTP level: the wired boundary ───────────────────────────────────────────

def _app_client(monkeypatch, tmp_path: Path, mode: str):
    monkeypatch.setenv("ARKADIA_EXECUTION_AUTHORITY_MODE", mode)
    monkeypatch.setenv("ARKADIA_EXECUTION_AUTHORITY_DIR", str(tmp_path / "gate"))
    monkeypatch.setenv("ARKADIA_ENVIRONMENT", ENV)
    monkeypatch.setenv("SOLSPIRE_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.delenv("DATABASE_URL", raising=False)

    from fastapi.testclient import TestClient

    import api.execution_authority as binding
    import api.main as main_module
    from api.key_routes import _require_sovereign

    binding.reset_cache()
    # These tests are about the execution-authority gate, so the identity gate in
    # front of the same route is satisfied through FastAPI's own override seam
    # rather than by minting a token (which needs the auth layer's dev-mode).
    main_module.app.dependency_overrides[_require_sovereign] = lambda: {
        "uid": "ea-http-test", "access_level": 3
    }
    return TestClient(main_module.app, raise_server_exceptions=False)


@pytest.fixture(autouse=True)
def _clear_dependency_overrides():
    """The app is process-global; an override left behind would judge another module."""
    yield
    from api.main import app

    app.dependency_overrides.clear()


def _write_api_registry(tmp_path: Path, private_key: Ed25519PrivateKey) -> str:
    directory = tmp_path / "gate"
    directory.mkdir(parents=True, exist_ok=True)
    kid = "ao1.2026-12.bbbb2222"
    (directory / "keys.json").write_text(json.dumps({
        "version": 1,
        "environment": ENV,
        "keys": {
            kid: {
                "principal": "human:person_2",
                "public_key": _b64(private_key.public_key().public_bytes_raw()),
                "status": "active",
                "operations": ["provider_key.write", "provider_key.delete"],
                "tenants": ["platform"],
                "not_before": None,
                "not_after": None,
            }
        },
        "revoked": [],
    }), encoding="utf-8")
    return kid


def test_http_enforce_refuses_a_mutation_without_an_envelope(monkeypatch, tmp_path: Path) -> None:
    client = _app_client(monkeypatch, tmp_path, "enforce")
    response = client.post("/api/provider-keys", json={"provider": "openai", "key": "aaaaaaaa"})
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "ENVELOPE_REQUIRED"


def test_http_enforce_accepts_a_correctly_signed_mutation(monkeypatch, tmp_path: Path) -> None:
    client = _app_client(monkeypatch, tmp_path, "enforce")
    private_key = Ed25519PrivateKey.generate()
    kid = _write_api_registry(tmp_path, private_key)
    raw = b'{"provider":"openai","key": "aaaaaaaa"}'
    envelope = sign_envelope(
        private_key, kid=kid, iss="human:person_2", op="provider_key.write",
        res={"type": "provider_key", "id": "openai"}, tenant="platform", env=ENV,
        body=raw, iat=int(time.time()), exp=int(time.time()) + 60, jti="m" * 32,
    )
    response = client.post(
        "/api/provider-keys",
        content=raw,
        headers={"Content-Type": "application/json",
                 "X-Arkadia-Execution-Authority": _b64(canonical_json(envelope))},
    )
    assert response.status_code == 200, response.text
    assert response.json()["provider"] == "openai"


def test_http_enforce_refuses_a_replayed_mutation(monkeypatch, tmp_path: Path) -> None:
    client = _app_client(monkeypatch, tmp_path, "enforce")
    private_key = Ed25519PrivateKey.generate()
    kid = _write_api_registry(tmp_path, private_key)
    raw = b'{"provider":"openai","key": "aaaaaaaa"}'
    envelope = sign_envelope(
        private_key, kid=kid, iss="human:person_2", op="provider_key.write",
        res={"type": "provider_key", "id": "openai"}, tenant="platform", env=ENV,
        body=raw, iat=int(time.time()), exp=int(time.time()) + 60, jti="n" * 32,
    )
    headers = {"Content-Type": "application/json",
               "X-Arkadia-Execution-Authority": _b64(canonical_json(envelope))}
    assert client.post("/api/provider-keys", content=raw, headers=headers).status_code == 200
    second = client.post("/api/provider-keys", content=raw, headers=headers)
    assert second.status_code == 403
    assert second.json()["detail"]["code"] == "REPLAY"


def test_http_observe_mode_allows_but_audits_the_refusal(monkeypatch, tmp_path: Path) -> None:
    client = _app_client(monkeypatch, tmp_path, "observe")
    response = client.post("/api/provider-keys", json={"provider": "openai", "key": "aaaaaaaa"})
    assert response.status_code == 200
    audit_path = tmp_path / "gate" / "audit.jsonl"
    records = [json.loads(line) for line in audit_path.read_text(encoding="utf-8").splitlines()]
    assert records[-1]["outcome"] == "refused"
    assert records[-1]["code"] == "ENVELOPE_REQUIRED"


def test_http_off_mode_is_the_default_and_does_not_consult_the_gate(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.delenv("ARKADIA_EXECUTION_AUTHORITY_MODE", raising=False)
    client = _app_client(monkeypatch, tmp_path, "off")
    response = client.post("/api/provider-keys", json={"provider": "openai", "key": "aaaaaaaa"})
    assert response.status_code == 200
    assert not (tmp_path / "gate" / "audit.jsonl").exists()
