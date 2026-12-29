"""Public-key registry: who may authorize what, and in what state.

Only public keys live here. The registry is trusted as read; writing it is
itself a sovereign operation. Every read failure is a refusal: a verifier that
cannot see the registry cannot know whether a key was revoked.
"""
from __future__ import annotations

import base64
import binascii
import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

STATUS_ACTIVE = "active"
STATUS_RETIRED = "retired"
STATUS_REVOKED = "revoked"


class RegistryUnavailable(RuntimeError):
    """The registry could not be read; the caller must refuse."""


@dataclass(frozen=True)
class KeyRecord:
    kid: str
    principal: str
    public_key: Ed25519PublicKey
    status: str
    operations: frozenset[str]
    tenants: frozenset[str]
    not_before: int | None
    not_after: int | None


class KeyRegistry:
    def __init__(self, keys: dict[str, KeyRecord], environment: str, revoked: list[dict[str, Any]]) -> None:
        self._keys = keys
        self.environment = environment
        self.revoked = revoked

    @classmethod
    def load(cls, path: str | Path) -> "KeyRegistry":
        path = Path(path)
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RegistryUnavailable(f"registry unreadable: {exc}") from exc
        if not isinstance(document, dict) or not isinstance(document.get("keys"), dict):
            raise RegistryUnavailable("registry has no keys object")

        keys: dict[str, KeyRecord] = {}
        for kid, entry in document["keys"].items():
            if not isinstance(entry, dict):
                raise RegistryUnavailable(f"registry entry {kid} is not an object")
            try:
                raw = base64.urlsafe_b64decode(entry["public_key"] + "=" * (-len(entry["public_key"]) % 4))
                public_key = Ed25519PublicKey.from_public_bytes(raw)
            except (KeyError, binascii.Error, ValueError) as exc:
                raise RegistryUnavailable(f"registry entry {kid} has an invalid public key") from exc
            status = str(entry.get("status", STATUS_REVOKED))
            keys[kid] = KeyRecord(
                kid=kid,
                principal=str(entry.get("principal", "")),
                public_key=public_key,
                status=status,
                operations=frozenset(entry.get("operations") or ()),
                tenants=frozenset(entry.get("tenants") or ()),
                not_before=entry.get("not_before"),
                not_after=entry.get("not_after"),
            )
        revoked = document.get("revoked") or []
        if not isinstance(revoked, list):
            raise RegistryUnavailable("revoked must be a list")
        return cls(keys, str(document.get("environment", "")), revoked)

    def resolve(self, kid: str) -> KeyRecord | None:
        return self._keys.get(kid)

    def is_revoked(self, kid: str) -> bool:
        return any(entry.get("kid") == kid for entry in self.revoked if isinstance(entry, dict))

    def state(self, record: KeyRecord, now: float | None = None) -> str:
        """Effective status, folding revocation list and validity window into `status`."""
        now = time.time() if now is None else now
        if self.is_revoked(record.kid) or record.status == STATUS_REVOKED:
            return STATUS_REVOKED
        if record.status == STATUS_RETIRED:
            return STATUS_RETIRED
        if record.status != STATUS_ACTIVE:
            return STATUS_REVOKED
        if record.not_before is not None and now < float(record.not_before):
            return "not_yet_valid"
        if record.not_after is not None and now > float(record.not_after):
            return "expired"
        return STATUS_ACTIVE
