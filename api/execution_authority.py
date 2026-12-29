"""HTTP binding for the execution-authority gate.

Modes (``ARKADIA_EXECUTION_AUTHORITY_MODE``):

  off      — the gate is not consulted at all. Default, so this change alters no
             live behaviour until an operator opts in.
  observe  — every mutation is verified and audited, refusals are recorded, and
             the request is still allowed. Use to measure before enforcing.
  enforce  — an unverifiable mutation is refused with 403.

The envelope travels in ``X-Arkadia-Execution-Authority`` as base64url JSON.
Tenant is resolved by the server for each boundary; it is never read from the
request. Provider keys are platform-scoped, so their tenant is the constant
``platform``.
"""
from __future__ import annotations

import logging
import os
import threading
from typing import Any

from fastapi import HTTPException, Request

from execution_authority import ExecutionAuthority, Refusal

logger = logging.getLogger("arkadia.execution_authority")

HEADER = "X-Arkadia-Execution-Authority"
MODE_OFF, MODE_OBSERVE, MODE_ENFORCE = "off", "observe", "enforce"
PLATFORM_TENANT = "platform"

_lock = threading.Lock()
_cached: ExecutionAuthority | None = None
_cached_key: tuple[str, str, str, str] | None = None


def mode() -> str:
    value = (os.environ.get("ARKADIA_EXECUTION_AUTHORITY_MODE") or MODE_OFF).strip().lower()
    return value if value in {MODE_OFF, MODE_OBSERVE, MODE_ENFORCE} else MODE_OFF


def _paths() -> tuple[str, str, str, str]:
    base = os.environ.get("ARKADIA_EXECUTION_AUTHORITY_DIR") or os.path.join(
        os.environ.get("SOLSPIRE_DATA_DIR", "data"), "execution_authority"
    )
    return (
        os.environ.get("ARKADIA_EXECUTION_AUTHORITY_REGISTRY") or os.path.join(base, "keys.json"),
        os.path.join(base, "consumed.db"),
        os.path.join(base, "audit.jsonl"),
        os.environ.get("ARKADIA_ENVIRONMENT", "development"),
    )


def authority() -> ExecutionAuthority:
    """Process-wide gate. Rebuilt only when its paths or environment change."""
    global _cached, _cached_key
    registry_path, store_path, audit_path, environment = _paths()
    key = (registry_path, store_path, audit_path, environment)
    with _lock:
        if _cached is None or _cached_key != key:
            _cached = ExecutionAuthority.from_paths(
                registry_path=registry_path,
                store_path=store_path,
                audit_path=audit_path,
                environment=environment,
            )
            _cached_key = key
        return _cached


def reset_cache() -> None:
    """Drop the cached gate (tests change paths and environment)."""
    global _cached, _cached_key
    with _lock:
        _cached = None
        _cached_key = None


def require_authority(*, request: Request, operation: str, resource_id: str,
                      tenant: str = PLATFORM_TENANT, body: bytes = b"") -> Any:
    """Gate one mutation. Returns the decision, or None when not enforcing."""
    current = mode()
    if current == MODE_OFF:
        return None
    header = request.headers.get(HEADER)
    try:
        return authority().authorize(
            envelope_header=header,
            operation=operation,
            resource_id=resource_id,
            tenant=tenant,
            body=body,
            consume=(current == MODE_ENFORCE),
        )
    except Refusal as refusal:
        if current == MODE_ENFORCE:
            logger.warning("[exec-auth] refused %s on %s: %s", operation, resource_id, refusal.code)
            raise HTTPException(
                status_code=403,
                detail={"code": refusal.code, "operation": operation, "resource": resource_id},
            ) from refusal
        logger.info("[exec-auth] observe: %s on %s would be refused (%s)",
                    operation, resource_id, refusal.code)
        return None
