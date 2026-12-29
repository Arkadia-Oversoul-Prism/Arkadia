"""Arkadia One execution authority — Ed25519-signed, single-use mutation authority.

Specification: docs/engineering/security/ARKADIA_EXECUTION_AUTHORITY_SPEC.md
Threat model: docs/engineering/security/ARKADIA_EXECUTION_AUTHORITY_THREAT_MODEL.md

Nothing in this package grants permission; it refuses mutations that cannot be
proved authorized. Coverage is per-boundary and is not claimed globally.
"""
from __future__ import annotations

from .audit import AuditChain, AuditUnavailable
from .canonical import CanonicalisationError, body_digest, canonical_json, envelope_digest, signing_message
from .consumption import AlreadyConsumed, ConsumptionStore, StoreUnavailable
from .envelope import Envelope, EnvelopeError, encode_envelope, parse_envelope, sign_envelope
from .gate import Decision, ExecutionAuthority, Refusal
from .keys import KeyRegistry, RegistryUnavailable

__all__ = [
    "AuditChain",
    "AuditUnavailable",
    "CanonicalisationError",
    "body_digest",
    "canonical_json",
    "envelope_digest",
    "signing_message",
    "AlreadyConsumed",
    "ConsumptionStore",
    "StoreUnavailable",
    "Envelope",
    "EnvelopeError",
    "encode_envelope",
    "parse_envelope",
    "sign_envelope",
    "Decision",
    "ExecutionAuthority",
    "Refusal",
    "KeyRegistry",
    "RegistryUnavailable",
]
