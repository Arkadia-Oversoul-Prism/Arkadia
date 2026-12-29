"""The gate: verify an execution-authority envelope against one boundary.

Order is part of the contract. Structure, key state, time, signature, binding,
payload, delegation, then consumption — and an audit record for every outcome,
including refusals. A refusal is an exception with a stable code; callers must
not catch it and proceed.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from . import operations as operation_registry
from .audit import AuditChain, AuditUnavailable
from .canonical import body_digest, envelope_digest
from .consumption import AlreadyConsumed, ConsumptionStore, StoreUnavailable
from .envelope import Envelope, EnvelopeError, MAX_LIFETIME_SECONDS, FUTURE_SKEW_SECONDS, parse_envelope
from .keys import STATUS_ACTIVE, STATUS_RETIRED, KeyRegistry, RegistryUnavailable

OK = "OK"
MALFORMED = "MALFORMED"
UNKNOWN_KEY = "UNKNOWN_KEY"
KEY_REVOKED = "KEY_REVOKED"
KEY_RETIRED = "KEY_RETIRED"
KEY_NOT_YET_VALID = "KEY_NOT_YET_VALID"
KEY_EXPIRED = "KEY_EXPIRED"
KEY_PRINCIPAL_MISMATCH = "KEY_PRINCIPAL_MISMATCH"
KEY_NOT_PERMITTED = "KEY_NOT_PERMITTED"
KEY_TENANT_MISMATCH = "KEY_TENANT_MISMATCH"
BAD_SIGNATURE = "BAD_SIGNATURE"
EXPIRED = "EXPIRED"
NOT_YET_VALID = "NOT_YET_VALID"
LIFETIME_TOO_LONG = "LIFETIME_TOO_LONG"
OPERATION_MISMATCH = "OPERATION_MISMATCH"
RESOURCE_MISMATCH = "RESOURCE_MISMATCH"
TENANT_MISMATCH = "TENANT_MISMATCH"
ENVIRONMENT_MISMATCH = "ENVIRONMENT_MISMATCH"
BODY_MISMATCH = "BODY_MISMATCH"
UNKNOWN_OPERATION = "UNKNOWN_OPERATION"
DELEGATION_REQUIRED = "DELEGATION_REQUIRED"
DELEGATION_INVALID = "DELEGATION_INVALID"
REPLAY = "REPLAY"
REGISTRY_UNAVAILABLE = "REGISTRY_UNAVAILABLE"
STORE_UNAVAILABLE = "STORE_UNAVAILABLE"
AUDIT_UNAVAILABLE = "AUDIT_UNAVAILABLE"
ENVELOPE_REQUIRED = "ENVELOPE_REQUIRED"

DelegationChecker = Callable[[dict[str, Any], str, str, str], None]


class Refusal(Exception):
    """A mutation was refused. `code` is stable and part of the API contract."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.detail = detail


@dataclass(frozen=True)
class Decision:
    op: str
    res_type: str
    res_id: str
    tenant: str
    env: str
    kid: str
    iss: str
    jti: str
    envelope_sha256: str
    audit: dict[str, Any] = field(default_factory=dict)


def decode_header(value: str | bytes | None) -> bytes:
    if value is None:
        raise Refusal(ENVELOPE_REQUIRED, "no execution-authority envelope presented")
    raw = value.encode("ascii") if isinstance(value, str) else value
    try:
        return base64.urlsafe_b64decode(raw + b"=" * (-len(raw) % 4))
    except (binascii.Error, ValueError) as exc:
        raise Refusal(MALFORMED, "envelope is not base64url") from exc


class ExecutionAuthority:
    def __init__(self, *, registry: KeyRegistry, store: ConsumptionStore, audit: AuditChain,
                 environment: str, delegation_checker: DelegationChecker | None = None,
                 clock: Callable[[], float] = time.time) -> None:
        self.registry = registry
        self.store = store
        self.audit = audit
        self.environment = environment
        self.delegation_checker = delegation_checker
        self.clock = clock

    @classmethod
    def from_paths(cls, *, registry_path, store_path, audit_path, environment: str,
                   delegation_checker: DelegationChecker | None = None,
                   clock: Callable[[], float] = time.time) -> "ExecutionAuthority":
        try:
            registry = KeyRegistry.load(registry_path)
        except RegistryUnavailable:
            registry = None  # type: ignore[assignment]
        return cls(
            registry=registry,  # type: ignore[arg-type]
            store=ConsumptionStore(store_path),
            audit=AuditChain(audit_path),
            environment=environment,
            delegation_checker=delegation_checker,
            clock=clock,
        )

    def authorize(self, *, envelope_header: str | bytes | None, operation: str, resource_id: str,
                  tenant: str, body: bytes, consume: bool = True) -> Decision:
        """Verify and (by default) consume. Raises `Refusal` on any failure."""
        try:
            decision = self._verify(
                envelope_header=envelope_header, operation=operation, resource_id=resource_id,
                tenant=tenant, body=body, consume=consume,
            )
        except Refusal as refusal:
            self._record(operation=operation, resource_id=resource_id, tenant=tenant,
                         envelope=None, outcome="refused", code=refusal.code, detail=refusal.detail)
            raise
        self._record(operation=operation, resource_id=resource_id, tenant=tenant,
                     envelope=decision, outcome="accepted", code=OK, detail="")
        return decision

    # ── internals ────────────────────────────────────────────────────────────

    def _verify(self, *, envelope_header, operation: str, resource_id: str, tenant: str,
                body: bytes, consume: bool) -> Decision:
        spec = operation_registry.get(operation)
        if spec is None:
            raise Refusal(UNKNOWN_OPERATION, f"{operation} is not a declared operation")

        envelope = self._parse(envelope_header)

        if self.registry is None:
            raise Refusal(REGISTRY_UNAVAILABLE, "key registry could not be read")

        record = self.registry.resolve(envelope.kid)
        if record is None:
            raise Refusal(UNKNOWN_KEY, envelope.kid)

        state = self.registry.state(record, self.clock())
        if state != STATUS_ACTIVE:
            code = {STATUS_RETIRED: KEY_RETIRED, "expired": KEY_EXPIRED,
                    "not_yet_valid": KEY_NOT_YET_VALID}.get(state, KEY_REVOKED)
            raise Refusal(code, f"{envelope.kid} is {state}")

        if record.principal != envelope.iss:
            raise Refusal(KEY_PRINCIPAL_MISMATCH, f"{envelope.iss} is not {record.principal}")

        now = self.clock()
        if envelope.exp <= now:
            raise Refusal(EXPIRED, f"expired at {envelope.exp}")
        if envelope.iat > now + FUTURE_SKEW_SECONDS:
            raise Refusal(NOT_YET_VALID, f"issued in the future: {envelope.iat}")
        if envelope.exp - envelope.iat > MAX_LIFETIME_SECONDS:
            raise Refusal(LIFETIME_TOO_LONG, f"{envelope.exp - envelope.iat}s")

        if not envelope.verify_signature(record.public_key):
            raise Refusal(BAD_SIGNATURE, "signature does not verify")

        if envelope.op != operation:
            raise Refusal(OPERATION_MISMATCH, f"envelope authorises {envelope.op}")
        if envelope.res_type != spec.resource_type:
            raise Refusal(RESOURCE_MISMATCH, f"envelope resource type {envelope.res_type}")
        if envelope.res_id != resource_id:
            raise Refusal(RESOURCE_MISMATCH, f"envelope resource {envelope.res_id}")
        if envelope.tenant != tenant:
            raise Refusal(TENANT_MISMATCH, f"envelope tenant {envelope.tenant}")
        if envelope.env != self.environment:
            raise Refusal(ENVIRONMENT_MISMATCH, f"envelope env {envelope.env}")

        if operation not in record.operations:
            raise Refusal(KEY_NOT_PERMITTED, f"{envelope.kid} may not perform {operation}")
        if record.tenants and tenant not in record.tenants:
            raise Refusal(KEY_TENANT_MISMATCH, f"{envelope.kid} is not scoped to {tenant}")

        if envelope.body_sha256 != body_digest(body):
            raise Refusal(BODY_MISMATCH, "request body does not match body_sha256")

        if spec.delegation_required:
            self._check_delegation(envelope, operation, resource_id, tenant)

        if consume:
            try:
                self.store.reserve(
                    jti=envelope.jti, kid=envelope.kid, iss=envelope.iss, op=envelope.op,
                    res_type=envelope.res_type, res_id=envelope.res_id, tenant=envelope.tenant,
                    env=envelope.env, body_sha256=envelope.body_sha256,
                )
            except AlreadyConsumed as exc:
                raise Refusal(REPLAY, f"jti {envelope.jti} has been consumed") from exc
            except StoreUnavailable as exc:
                raise Refusal(STORE_UNAVAILABLE, str(exc)) from exc

        return Decision(
            op=envelope.op, res_type=envelope.res_type, res_id=envelope.res_id,
            tenant=envelope.tenant, env=envelope.env, kid=envelope.kid, iss=envelope.iss,
            jti=envelope.jti, envelope_sha256=envelope_digest(envelope.raw),
        )

    def _parse(self, envelope_header) -> Envelope:
        try:
            return parse_envelope(decode_header(envelope_header))
        except EnvelopeError as exc:
            raise Refusal(MALFORMED, str(exc)) from exc

    def _check_delegation(self, envelope: Envelope, operation: str, resource_id: str, tenant: str) -> None:
        if envelope.delegation is None:
            raise Refusal(DELEGATION_REQUIRED, f"{operation} requires a human authorization reference")
        if self.delegation_checker is None:
            raise Refusal(DELEGATION_INVALID, "no delegation resolver is configured")
        try:
            self.delegation_checker(envelope.delegation, operation, resource_id, tenant)
        except Refusal:
            raise
        except Exception as exc:  # noqa: BLE001 - any resolver failure is a refusal
            raise Refusal(DELEGATION_INVALID, str(exc)) from exc

    def _record(self, *, operation: str, resource_id: str, tenant: str, envelope: Decision | None,
                outcome: str, code: str, detail: str) -> None:
        try:
            self.audit.append({
                "outcome": outcome,
                "code": code,
                "detail": detail,
                "op": operation,
                "res": {"type": envelope.res_type if envelope else "", "id": resource_id},
                "tenant": tenant,
                "env": self.environment,
                "kid": envelope.kid if envelope else "",
                "iss": envelope.iss if envelope else "",
                "jti": envelope.jti if envelope else "",
                "envelope_sha256": envelope.envelope_sha256 if envelope else "",
            })
        except AuditUnavailable as exc:
            # An unauditable decision is not a decision: refuse rather than allow.
            raise Refusal(AUDIT_UNAVAILABLE, str(exc)) from exc


def outcome_digest(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()
