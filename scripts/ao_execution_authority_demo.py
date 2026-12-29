#!/usr/bin/env python3
"""End-to-end demonstration of the execution-authority gate.

Mints a real Ed25519 key, a real registry, a real SQLite consumption store and a
real audit chain in a disposable directory, then runs the acceptance case and
every attack from the threat model. Writes a machine-readable record so the
claim "these refusals happen" is reproducible rather than asserted.

    python3 scripts/ao_execution_authority_demo.py --json evidence.json

This uses only the public API of `execution_authority`; it is not a test double.
"""
from __future__ import annotations

import argparse
import base64
import json
import tempfile
import time
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey  # noqa: E402

from execution_authority import (  # noqa: E402
    AuditChain,
    ConsumptionStore,
    ExecutionAuthority,
    KeyRegistry,
    Refusal,
    canonical_json,
    sign_envelope,
)

OP = "provider_key.write"
RES = {"type": "provider_key", "id": "openai"}
TENANT = "platform"
ENV = "demo"
BODY = b'{"provider":"openai","key": "aaaaaaaa"}'


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", default="")
    args = parser.parse_args()

    workdir = Path(tempfile.mkdtemp(prefix="ao-exec-auth-demo-"))
    private_key = Ed25519PrivateKey.generate()
    other_key = Ed25519PrivateKey.generate()
    kid = "ao1.2026-12.demo0001"
    now = int(time.time())

    registry_path = workdir / "keys.json"
    registry_path.write_text(json.dumps({
        "version": 1,
        "environment": ENV,
        "keys": {
            kid: {
                "principal": "human:person_demo",
                "public_key": _b64(private_key.public_key().public_bytes_raw()),
                "status": "active",
                "operations": [OP, "provider_key.delete"],
                "tenants": [TENANT],
                "not_before": None,
                "not_after": None,
            }
        },
        "revoked": [],
    }), encoding="utf-8")

    def build() -> ExecutionAuthority:
        return ExecutionAuthority(
            registry=KeyRegistry.load(registry_path),
            store=ConsumptionStore(workdir / "consumed.db"),
            audit=AuditChain(workdir / "audit.jsonl"),
            environment=ENV,
            clock=lambda: float(now),
        )

    authority = build()

    def mint(**overrides) -> dict:
        params = dict(
            private_key=private_key, kid=kid, iss="human:person_demo", op=OP, res=RES,
            tenant=TENANT, env=ENV, body=BODY, iat=now, exp=now + 60, jti="d" * 32,
        )
        params.update(overrides)
        return sign_envelope(**params)

    def attempt(label: str, envelope: dict | None, *, body: bytes = BODY,
                operation: str = OP, resource_id: str = "openai", tenant: str = TENANT,
                consume: bool = True) -> dict:
        header = _b64(canonical_json(envelope)) if envelope is not None else None
        try:
            decision = authority.authorize(
                envelope_header=header, operation=operation, resource_id=resource_id,
                tenant=tenant, body=body, consume=consume,
            )
            return {"case": label, "outcome": "accepted", "jti": decision.jti}
        except Refusal as refusal:
            return {"case": label, "outcome": "refused", "code": refusal.code}

    results = []

    # Acceptance
    results.append(attempt("valid envelope", mint(jti="a" * 32)))

    # Attacks
    forged = mint(jti="b" * 32)
    forged["sig"] = _b64(b"\x00" * 64)
    results.append(attempt("forged signature", forged))

    results.append(attempt("signed by a different key", mint(private_key=other_key, jti="c" * 32)))
    results.append(attempt("altered body", mint(jti="e" * 32), body=b'{"provider":"openai","key": "bbbbbbbb"}'))
    edited = mint(jti="f" * 32)
    edited["op"] = "provider_key.delete"
    results.append(attempt("operation edited after signing", edited))
    results.append(attempt("wrong operation", mint(op="provider_key.delete", jti="g" * 32)))
    results.append(attempt("wrong resource", mint(res={"type": "provider_key", "id": "anthropic"}, jti="h" * 32)))
    results.append(attempt("wrong tenant", mint(tenant="org:other", jti="i" * 32)))
    results.append(attempt("wrong environment", mint(env="production", jti="k" * 32)))
    results.append(attempt("expired", mint(iat=now - 120, exp=now - 1, jti="l" * 32)))
    results.append(attempt("lifetime over 300s", mint(exp=now + 3600, jti="m" * 32)))
    results.append(attempt("issued in the future", mint(iat=now + 600, exp=now + 660, jti="n" * 32)))

    replay_envelope = mint(jti="p" * 32)
    results.append(attempt("first use of replay target", replay_envelope))
    results.append(attempt("replay of an accepted envelope", replay_envelope))

    results.append(attempt("no envelope at all", None))

    # Key lifecycle: revoke, then try the same key again
    registry_path.write_text(json.dumps({
        "version": 1,
        "environment": ENV,
        "keys": {
            kid: {
                "principal": "human:person_demo",
                "public_key": _b64(private_key.public_key().public_bytes_raw()),
                "status": "active",
                "operations": [OP],
                "tenants": [TENANT],
            }
        },
        "revoked": [{"kid": kid, "at": now, "reason": "demo revocation", "by": "human:person_demo"}],
    }), encoding="utf-8")
    authority = build()
    results.append(attempt("revoked key", mint(jti="q" * 32)))

    audit_ok, audit_detail = AuditChain(workdir / "audit.jsonl").verify()
    summary = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "protocol": "AO1-EXEC-AUTH-v1",
        "algorithm": "Ed25519",
        "workdir": str(workdir),
        "cases": results,
        "accepted": [r["case"] for r in results if r["outcome"] == "accepted"],
        "refused": {r["case"]: r["code"] for r in results if r["outcome"] == "refused"},
        "audit_chain": {"ok": audit_ok, "detail": audit_detail},
    }
    print(json.dumps(summary, indent=2))
    if args.json:
        Path(args.json).write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
