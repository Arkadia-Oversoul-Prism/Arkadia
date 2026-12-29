"""Canonical serialisation and hashing for the execution-authority envelope.

The rules are deliberately narrow: integers only, sorted keys, no whitespace,
no duplicate keys. Every rule exists because the alternative is a
canonicalisation ambiguity that lets two parties sign "the same" document and
disagree about its bytes.
"""
from __future__ import annotations

import base64
import hashlib
import json
import unicodedata
from typing import Any

SIGNING_DOMAIN = b"AO1-EXEC-AUTH-v1\n"


class CanonicalisationError(ValueError):
    """A value cannot be canonicalised without ambiguity."""


def _check(value: Any, path: str = "$") -> None:
    if isinstance(value, bool) or value is None or isinstance(value, (int, str)):
        return
    if isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            _check(item, f"{path}[{index}]")
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise CanonicalisationError(f"{path}: object keys must be strings")
            _check(item, f"{path}.{key}")
        return
    raise CanonicalisationError(f"{path}: unsupported type {type(value).__name__}")


def canonical_json(value: Any) -> bytes:
    """UTF-8 canonical JSON: sorted keys, no whitespace, integers only."""
    _check(value)
    text = json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    return unicodedata.normalize("NFC", text).encode("utf-8")


def _reject_duplicates(pairs: list[tuple[str, Any]]) -> dict:
    seen: set[str] = set()
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in seen:
            raise CanonicalisationError(f"duplicate key: {key}")
        seen.add(key)
        out[key] = value
    return out


def _reject_float(text: str):
    raise CanonicalisationError(f"float not permitted: {text}")


def parse_canonical(raw: bytes) -> Any:
    """Parse JSON, refusing duplicate keys and floats."""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise CanonicalisationError("not UTF-8") from exc
    try:
        return json.loads(
            text,
            object_pairs_hook=_reject_duplicates,
            parse_float=_reject_float,
            parse_constant=_reject_float,
        )
    except json.JSONDecodeError as exc:
        raise CanonicalisationError(f"invalid JSON: {exc}") from exc


def body_digest(body: bytes) -> str:
    """SHA-256 of the received body bytes — not of a re-serialised parse."""
    return hashlib.sha256(body).hexdigest()


def envelope_digest(envelope: dict[str, Any]) -> str:
    payload = {key: value for key, value in envelope.items() if key != "sig"}
    return hashlib.sha256(canonical_json(payload)).hexdigest()


def signing_message(envelope_without_sig: dict[str, Any]) -> bytes:
    encoded = base64.urlsafe_b64encode(canonical_json(envelope_without_sig)).rstrip(b"=")
    return SIGNING_DOMAIN + encoded
