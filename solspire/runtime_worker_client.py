"""Narrow transport to the isolated runtime worker.

The canonical API remains the authority. This module only builds a signed
execution request, dispatches it to the worker, verifies the signed response,
and returns validated observations. It never creates evidence or transitions a
session.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import ssl
import urllib.error
import urllib.request
from urllib.parse import urlsplit
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from runtime_worker.protocol import (
    CLOCK_SKEW_SECONDS,
    HEALTH_SCHEMA,
    MAX_OUTPUT_BYTES,
    MAX_TIMEOUT_SECONDS,
    ProtocolError,
    REQUEST_SCHEMA,
    canonical_json_bytes,
    parse_iso,
    sign_request,
    snapshot_digest,
    validate_operations,
    validate_result,
    verify_response_signature,
)

REQUIRED_WORKER_CHECKS = (
    "worker_configured",
    "signature_configured",
    "image_digest_configured",
    "runtime_available",
    "image_present",
    "smoke_test_passed",
    "work_root_writable",
    "state_store_writable",
)

_IMAGE_DIGEST_RE = re.compile(r"^.+@sha256:[0-9a-fA-F]{64}$")
_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1", "localhost"})


class RuntimeWorkerError(RuntimeError):
    """A worker failure with a safe, UI-displayable classification."""

    def __init__(self, message: str, *, failure_kind: str = "worker_unavailable", code: str | None = None):
        super().__init__(message)
        self.failure_kind = failure_kind
        self.code = code

    def to_detail(self) -> dict[str, Any]:
        return {"failure_kind": self.failure_kind, "code": self.code, "message": str(self)[:400]}


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


def _normalize_digest(value: str) -> str:
    text = (value or "").strip()
    if text.startswith("sha256:"):
        return text
    if len(text) == 64 and all(ch in "0123456789abcdef" for ch in text.lower()):
        return "sha256:" + text.lower()
    return text


@dataclass(frozen=True)
class RuntimeClient:
    base_url: str
    signing_key: str
    key_id: str
    image: str
    timeout_seconds: float = 30.0
    health_timeout_seconds: float = 5.0
    ca_file: str | None = None
    cert_file: str | None = None
    key_file: str | None = None

    @classmethod
    def from_env(cls) -> "RuntimeClient":
        return cls(
            base_url=os.environ.get("ARKADIA_RUNTIME_WORKER_URL", "").rstrip("/"),
            signing_key=os.environ.get("ARKADIA_RUNTIME_WORKER_SIGNING_KEY", ""),
            key_id=os.environ.get("ARKADIA_RUNTIME_WORKER_KEY_ID", "worker-01"),
            image=os.environ.get("SOLSPIRE_AGENT_IMAGE", ""),
            timeout_seconds=_env_float("ARKADIA_RUNTIME_WORKER_TIMEOUT_SECONDS", 30.0),
            health_timeout_seconds=_env_float("ARKADIA_RUNTIME_WORKER_HEALTH_TIMEOUT_SECONDS", 5.0),
            ca_file=os.environ.get("ARKADIA_RUNTIME_WORKER_CA_FILE") or None,
            cert_file=os.environ.get("ARKADIA_RUNTIME_WORKER_CERT_FILE") or None,
            key_file=os.environ.get("ARKADIA_RUNTIME_WORKER_KEY_FILE") or None,
        )

    def is_configured(self) -> bool:
        return bool(self.base_url)

    def _ssl_context(self) -> ssl.SSLContext | None:
        if not (self.ca_file or self.cert_file or self.key_file):
            return None
        context = ssl.create_default_context(cafile=self.ca_file)
        if self.cert_file:
            context.load_cert_chain(self.cert_file, self.key_file)
        return context

    def configuration_problems(self) -> list[str]:
        problems: list[str] = []
        if not self.base_url:
            problems.append("worker URL is not configured")
        else:
            parsed = urlsplit(self.base_url)
            if parsed.scheme not in {"http", "https"} or not parsed.hostname:
                problems.append("worker URL must be an http(s) URL with a host")
            elif (
                parsed.scheme == "http"
                and parsed.hostname not in _LOOPBACK_HOSTS
                and os.environ.get("ARKADIA_RUNTIME_WORKER_ALLOW_INSECURE_HTTP") != "1"
            ):
                problems.append(
                    "worker URL must use https for non-loopback hosts; "
                    "set ARKADIA_RUNTIME_WORKER_ALLOW_INSECURE_HTTP=1 only for a controlled test"
                )
        if not self.signing_key:
            problems.append("worker signing key is not configured")
        if not self.image or not _IMAGE_DIGEST_RE.fullmatch(self.image):
            problems.append("SOLSPIRE_AGENT_IMAGE is not pinned by a full sha256 digest")
        return problems

    # -- health -------------------------------------------------------------

    def readiness_problems(self) -> list[str]:
        """Fail-closed readiness verdict from the worker health document."""
        health = self.health()
        if not isinstance(health, dict):
            return ["worker health response is not an object"]
        checks = health.get("checks") if isinstance(health.get("checks"), dict) else {}
        problems: list[str] = []
        if not health.get("ready"):
            problems.append(str(health.get("failure_reason") or "worker is not ready"))
        for name in REQUIRED_WORKER_CHECKS:
            if not checks.get(name):
                problems.append(f"worker check '{name}' is not satisfied")
        if health.get("image_digest") != self.image:
            problems.append("worker image digest does not match SOLSPIRE_AGENT_IMAGE")
        if health.get("key_id") != self.key_id:
            problems.append("worker key id does not match ARKADIA_RUNTIME_WORKER_KEY_ID")
        return problems

    def health(self) -> dict[str, Any]:
        if not self.base_url:
            return {
                "schema": HEALTH_SCHEMA,
                "ready": False,
                "checks": {
                    "worker_configured": False,
                    "signature_configured": bool(self.signing_key),
                    "image_digest_configured": bool(self.image and "@sha256:" in self.image),
                    "runtime_available": False,
                    "image_present": False,
                    "smoke_test_passed": False,
                    "state_store_writable": False,
                },
                "image_digest": None,
                "key_id": None,
                "last_successful_health_check": None,
                "failure_reason": "worker URL is not configured",
            }
        request = urllib.request.Request(f"{self.base_url}/health", method="GET")
        try:
            with urllib.request.urlopen(
                request, timeout=self.health_timeout_seconds, context=self._ssl_context()
            ) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except Exception as exc:
            return {
                "schema": HEALTH_SCHEMA,
                "ready": False,
                "checks": {
                    "worker_configured": True,
                    "signature_configured": bool(self.signing_key),
                    "image_digest_configured": bool(self.image and "@sha256:" in self.image),
                    "runtime_available": False,
                    "image_present": False,
                    "smoke_test_passed": False,
                    "state_store_writable": False,
                },
                "image_digest": None,
                "key_id": None,
                "last_successful_health_check": None,
                "failure_reason": f"worker health request failed: {type(exc).__name__}",
            }
        if not isinstance(payload, dict) or payload.get("schema") != HEALTH_SCHEMA:
            return {
                "schema": HEALTH_SCHEMA,
                "ready": False,
                "checks": {},
                "last_successful_health_check": None,
                "failure_reason": "worker health response has an unsupported schema",
            }
        return payload

    # -- execution ----------------------------------------------------------

    def build_request(
        self,
        *,
        request_id: str,
        session_id: str,
        run_id: str,
        authorization_ref: str,
        operations: list[dict[str, str]],
        snapshot: dict[str, Any],
        timeout_seconds: int = 60,
        max_output_bytes: int = 200_000,
    ) -> dict[str, Any]:
        problems = self.configuration_problems()
        if problems:
            raise RuntimeWorkerError(
                "isolated runtime worker is not configured: " + "; ".join(problems),
                failure_kind="worker_misconfigured",
                code="worker_misconfigured",
            )
        normalized_operations = validate_operations(operations)
        files = snapshot.get("files")
        if not isinstance(files, list):
            raise RuntimeWorkerError("project snapshot is missing files", failure_kind="snapshot_invalid", code="snapshot_invalid")
        digest = snapshot_digest(files)
        now = datetime.now(timezone.utc)
        timeout = max(1, min(int(timeout_seconds), MAX_TIMEOUT_SECONDS))
        output = max(1, min(int(max_output_bytes), MAX_OUTPUT_BYTES))
        return {
            "schema": REQUEST_SCHEMA,
            "request_id": request_id,
            "session_id": session_id,
            "run_id": run_id,
            "authorization_ref": authorization_ref,
            "operations": normalized_operations,
            "snapshot": {
                "base_digest": _normalize_digest(str(snapshot.get("base_digest") or "")),
                "digest": digest,
                "files": files,
            },
            "image": self.image,
            "limits": {"timeout_seconds": timeout, "max_output_bytes": output},
            "issued_at": now.isoformat(),
            "expires_at": (now + timedelta(seconds=120)).isoformat(),
            "nonce": secrets.token_urlsafe(24),
        }

    def execute_snapshot(
        self,
        *,
        request_id: str,
        session_id: str,
        run_id: str,
        authorization_ref: str,
        operations: list[dict[str, str]],
        snapshot: dict[str, Any],
        timeout_seconds: int = 60,
        max_output_bytes: int = 200_000,
    ) -> dict[str, Any]:
        request = self.build_request(
            request_id=request_id,
            session_id=session_id,
            run_id=run_id,
            authorization_ref=authorization_ref,
            operations=operations,
            snapshot=snapshot,
            timeout_seconds=timeout_seconds,
            max_output_bytes=max_output_bytes,
        )
        body = canonical_json_bytes(request)
        timestamp = datetime.now(timezone.utc).isoformat()
        signature = sign_request(
            self.signing_key,
            timestamp=timestamp,
            nonce=request["nonce"],
            body=body,
        )
        http_request = urllib.request.Request(
            f"{self.base_url}/v1/execute",
            data=body,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "X-Arkadia-Key-Id": self.key_id,
                "X-Arkadia-Timestamp": timestamp,
                "X-Arkadia-Nonce": request["nonce"],
                "X-Arkadia-Signature": signature,
            },
        )
        try:
            with urllib.request.urlopen(
                http_request,
                timeout=max(self.timeout_seconds, float(timeout_seconds) + 5.0),
                context=self._ssl_context(),
            ) as response:
                raw = response.read()
                response_headers = {key.lower(): value for key, value in response.headers.items()}
        except urllib.error.HTTPError as exc:
            raw = exc.read()
            code, message = _worker_error(raw)
            if exc.code in (401, 403):
                raise RuntimeWorkerError(
                    f"isolated runtime worker rejected the request: {message}",
                    failure_kind="worker_auth_rejected",
                    code=code,
                ) from exc
            if exc.code == 429:
                raise RuntimeWorkerError(
                    "isolated runtime worker has no available execution capacity",
                    failure_kind="worker_capacity_unavailable",
                    code=code,
                ) from exc
            if exc.code == 503:
                raise RuntimeWorkerError(
                    f"isolated runtime worker is unavailable: {message}",
                    failure_kind="worker_unavailable",
                    code=code,
                ) from exc
            raise RuntimeWorkerError(
                f"isolated runtime worker refused the request: {message}",
                failure_kind="worker_rejected",
                code=code,
            ) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise RuntimeWorkerError(
                "isolated runtime worker is unreachable",
                failure_kind="worker_unreachable",
                code=type(exc).__name__,
            ) from exc

        response_signature = response_headers.get("x-arkadia-signature", "")
        response_timestamp = response_headers.get("x-arkadia-timestamp", "")
        response_request_id = response_headers.get("x-arkadia-request-id", "")
        if not response_signature or not response_timestamp or response_request_id != request["request_id"]:
            raise RuntimeWorkerError(
                "isolated runtime worker response is missing its correlation or signature",
                failure_kind="worker_response_invalid",
                code="response_signature_missing",
            )
        try:
            response_time = parse_iso(response_timestamp, field="X-Arkadia-Timestamp")
            if abs((datetime.now(timezone.utc) - response_time).total_seconds()) > CLOCK_SKEW_SECONDS:
                raise ProtocolError("worker response timestamp is stale", code="stale_response", status=502)
            verify_response_signature(
                self.signing_key,
                request_id=request["request_id"],
                timestamp=response_timestamp,
                body=raw,
                signature=response_signature,
            )
        except ProtocolError as exc:
            raise RuntimeWorkerError(
                "isolated runtime worker response signature is invalid",
                failure_kind="worker_response_invalid",
                code=exc.code,
            ) from exc
        try:
            payload = json.loads(raw.decode("utf-8"))
            return validate_result(payload, request=request)
        except (UnicodeDecodeError, json.JSONDecodeError, ProtocolError) as exc:
            code = getattr(exc, "code", "response_invalid")
            raise RuntimeWorkerError(
                "isolated runtime worker response is invalid",
                failure_kind="worker_response_invalid",
                code=code,
            ) from exc


def _worker_error(raw: bytes) -> tuple[str, str]:
    try:
        payload = json.loads(raw.decode("utf-8"))
        error = payload.get("error") if isinstance(payload, dict) else None
        if isinstance(error, dict):
            return str(error.get("code") or "worker_error"), str(error.get("message") or "worker refused the request")[:400]
    except Exception:
        pass
    return "worker_error", "worker refused the request"


_GLOBAL_CLIENT: RuntimeClient | None = None


def get_runtime_client() -> RuntimeClient:
    global _GLOBAL_CLIENT
    if _GLOBAL_CLIENT is None:
        _GLOBAL_CLIENT = RuntimeClient.from_env()
    return _GLOBAL_CLIENT


def reset_runtime_client() -> None:
    """Test seam: re-read the environment on the next call."""
    global _GLOBAL_CLIENT
    _GLOBAL_CLIENT = None


__all__ = [
    "REQUIRED_WORKER_CHECKS",
    "RuntimeClient",
    "RuntimeWorkerError",
    "get_runtime_client",
    "reset_runtime_client",
]
