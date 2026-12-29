"""Envelope structure, signing and signature verification.

Signing lives here so tests and the demo can mint envelopes. Production signers
are human devices holding private keys; this module never sees a private key on
a verification path.
"""
from __future__ import annotations

import base64
import binascii
from dataclasses import dataclass
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

from .canonical import CanonicalisationError, parse_canonical, signing_message

MAX_ENVELOPE_BYTES = 8 * 1024
MAX_LIFETIME_SECONDS = 300
FUTURE_SKEW_SECONDS = 60

REQUIRED_FIELDS = frozenset({
    "v", "alg", "kid", "iss", "iat", "exp", "jti", "op", "res", "tenant", "env",
    "body_sha256", "sig",
})
OPTIONAL_FIELDS = frozenset({"delegation"})


class EnvelopeError(ValueError):
    """The envelope is malformed before any cryptographic question is asked."""


@dataclass(frozen=True)
class Envelope:
    v: int
    alg: str
    kid: str
    iss: str
    iat: int
    exp: int
    jti: str
    op: str
    res_type: str
    res_id: str
    tenant: str
    env: str
    body_sha256: str
    delegation: dict[str, Any] | None
    signature: bytes
    raw: dict[str, Any]

    @property
    def signed_payload(self) -> dict[str, Any]:
        return {key: value for key, value in self.raw.items() if key != "sig"}

    def verify_signature(self, public_key: Ed25519PublicKey) -> bool:
        try:
            public_key.verify(self.signature, signing_message(self.signed_payload))
            return True
        except (InvalidSignature, ValueError):
            return False


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise EnvelopeError(message)


def _b64url_decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    try:
        return base64.urlsafe_b64decode(value + padding)
    except (binascii.Error, ValueError) as exc:
        raise EnvelopeError("signature is not base64url") from exc


def parse_envelope(raw_bytes: bytes) -> Envelope:
    """Parse and structurally validate an envelope. Never verifies the signature."""
    _require(len(raw_bytes) <= MAX_ENVELOPE_BYTES, "envelope too large")
    try:
        payload = parse_canonical(raw_bytes)
    except CanonicalisationError as exc:
        raise EnvelopeError(str(exc)) from exc
    _require(isinstance(payload, dict), "envelope must be a JSON object")

    keys = set(payload)
    unknown = keys - REQUIRED_FIELDS - OPTIONAL_FIELDS
    _require(not unknown, f"unknown fields: {sorted(unknown)}")
    missing = REQUIRED_FIELDS - keys
    _require(not missing, f"missing fields: {sorted(missing)}")

    _require(payload["v"] == 1, "unsupported version")
    _require(payload["alg"] == "Ed25519", "unsupported algorithm")
    for field in ("kid", "iss", "jti", "op", "tenant", "env", "body_sha256"):
        _require(isinstance(payload[field], str) and payload[field], f"{field} must be a non-empty string")
    for field in ("iat", "exp"):
        _require(isinstance(payload[field], int) and not isinstance(payload[field], bool),
                 f"{field} must be an integer")
    _require(32 <= len(payload["jti"]) <= 64, "jti must be 32-64 characters")
    _require(all(ch.isalnum() or ch in "-_" for ch in payload["jti"]), "jti must be URL-safe")
    _require(len(payload["body_sha256"]) == 64, "body_sha256 must be 64 hex characters")

    res = payload["res"]
    _require(isinstance(res, dict) and set(res) == {"type", "id"}, "res must be {type, id}")
    _require(isinstance(res["type"], str) and isinstance(res["id"], str) and res["type"] and res["id"],
             "res.type and res.id must be non-empty strings")

    delegation = payload.get("delegation")
    if delegation is not None:
        _require(isinstance(delegation, dict), "delegation must be an object")
        _require(set(delegation) == {"authorization_id", "epoch"}, "delegation must be {authorization_id, epoch}")
        _require(isinstance(delegation["authorization_id"], str) and delegation["authorization_id"],
                 "delegation.authorization_id must be a string")
        _require(isinstance(delegation["epoch"], int), "delegation.epoch must be an integer")

    signature = _b64url_decode(payload["sig"])
    _require(len(signature) == 64, "signature must be 64 bytes")

    return Envelope(
        v=payload["v"],
        alg=payload["alg"],
        kid=payload["kid"],
        iss=payload["iss"],
        iat=payload["iat"],
        exp=payload["exp"],
        jti=payload["jti"],
        op=payload["op"],
        res_type=res["type"],
        res_id=res["id"],
        tenant=payload["tenant"],
        env=payload["env"],
        body_sha256=payload["body_sha256"],
        delegation=delegation,
        signature=signature,
        raw=payload,
    )


def encode_envelope(envelope: dict[str, Any]) -> bytes:
    from .canonical import canonical_json

    return canonical_json(envelope)


def sign_envelope(private_key: Ed25519PrivateKey, *, kid: str, iss: str, op: str,
                  res: dict[str, str], tenant: str, env: str, body: bytes, iat: int, exp: int,
                  jti: str, delegation: dict[str, Any] | None = None) -> dict[str, Any]:
    """Mint a signed envelope. For tests, the demo and human-side tooling only."""
    from .canonical import body_digest

    payload: dict[str, Any] = {
        "v": 1,
        "alg": "Ed25519",
        "kid": kid,
        "iss": iss,
        "iat": int(iat),
        "exp": int(exp),
        "jti": jti,
        "op": op,
        "res": {"type": res["type"], "id": res["id"]},
        "tenant": tenant,
        "env": env,
        "body_sha256": body_digest(body),
    }
    if delegation is not None:
        payload["delegation"] = delegation
    signature = private_key.sign(signing_message(payload))
    payload["sig"] = base64.urlsafe_b64encode(signature).rstrip(b"=").decode("ascii")
    return payload
