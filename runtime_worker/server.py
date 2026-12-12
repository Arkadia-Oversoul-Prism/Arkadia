"""Standalone isolated runtime worker.

The worker listens on loopback by default. A private tunnel or mTLS reverse
proxy is expected to sit in front of it; the worker itself never opens a public
Docker API and never receives canonical database or user credentials.
"""
from __future__ import annotations

import hashlib
import ipaddress
import json
import logging
import os
import tempfile
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable

from . import __version__
from .execution import run_bounded
from .protocol import (
    CLOCK_SKEW_SECONDS,
    HEALTH_SCHEMA,
    IDEMPOTENCY_TTL_SECONDS,
    MAX_REQUEST_BYTES,
    NONCE_TTL_SECONDS,
    ProtocolError,
    RESULT_SCHEMA,
    canonical_json_bytes,
    iso_now,
    parse_iso,
    result_digest,
    sign_response,
    validate_request,
    verify_request_signature,
)
from .snapshot import SnapshotWorkspace
from .state import WorkerState

logger = logging.getLogger("arkadia.runtime_worker")


def _is_unspecified_bind(bind: str) -> bool:
    if bind in {"", "*", "0"}:
        return True
    try:
        return ipaddress.ip_address(bind).is_unspecified
    except ValueError:
        return False


@dataclass(frozen=True)
class WorkerConfig:
    worker_id: str
    signing_key: str
    key_id: str
    image_digest: str
    runtime: str = "docker"
    bind: str = "127.0.0.1"
    port: int = 8081
    work_root: str | None = None
    state_path: str | None = None
    max_concurrency: int = 2
    health_cache_seconds: float = 30.0

    def __post_init__(self) -> None:
        if _is_unspecified_bind(self.bind) and os.environ.get("ARKADIA_WORKER_ALLOW_PUBLIC_BIND") != "1":
            raise ValueError(
                "worker bind must be loopback or an explicit private interface; "
                "set ARKADIA_WORKER_ALLOW_PUBLIC_BIND=1 only for an intentional public bind"
            )

    @classmethod
    def from_env(cls) -> "WorkerConfig":
        work_root = os.environ.get("ARKADIA_WORKER_WORK_ROOT") or None
        return cls(
            worker_id=os.environ.get("ARKADIA_WORKER_ID", "worker-01"),
            signing_key=os.environ.get("ARKADIA_WORKER_SIGNING_KEY", ""),
            key_id=os.environ.get("ARKADIA_WORKER_KEY_ID", "worker-01"),
            image_digest=os.environ.get("ARKADIA_WORKER_IMAGE_DIGEST", ""),
            runtime=os.environ.get("ARKADIA_WORKER_RUNTIME", "docker"),
            bind=os.environ.get("ARKADIA_WORKER_BIND", "127.0.0.1"),
            port=int(os.environ.get("ARKADIA_WORKER_PORT", "8081")),
            work_root=work_root,
            state_path=os.environ.get("ARKADIA_WORKER_STATE_PATH") or None,
            max_concurrency=max(1, int(os.environ.get("ARKADIA_WORKER_MAX_CONCURRENCY", "2"))),
            health_cache_seconds=max(0.0, float(os.environ.get("ARKADIA_WORKER_HEALTH_CACHE_SECONDS", "30"))),
        )


def _safe_reason(exc: BaseException) -> str:
    """Return a bounded reason that cannot leak host paths or secrets."""
    text = f"{type(exc).__name__}: {exc}"
    return text.replace("\n", " ")[:400]


class WorkerApp:
    """Testable request handler with no HTTP socket dependency."""

    def __init__(
        self,
        config: WorkerConfig,
        *,
        readiness: Callable[[], dict[str, Any]] | None = None,
        workspace_factory: Callable[..., SnapshotWorkspace] = SnapshotWorkspace.materialize,
    ):
        self.config = config
        self._readiness = readiness or self._probe_runtime
        self._workspace_factory = workspace_factory
        self._lock = threading.Lock()
        state_path = config.state_path or (
            str(Path(config.work_root) / "state.db")
            if config.work_root
            else str(Path(tempfile.gettempdir()) / "arkadia-runtime-worker-state" / "state.db")
        )
        self._state = WorkerState(state_path)
        self._semaphore = threading.BoundedSemaphore(config.max_concurrency)
        self._health_cached: dict[str, Any] | None = None
        self._health_cached_at = 0.0
        self._last_success: str | None = None

    def close(self) -> None:
        self._state.close()

    # -- health -------------------------------------------------------------

    def _probe_runtime(self) -> dict[str, Any]:
        from solspire.project_execution_service import assert_container_runtime_ready

        try:
            detail = assert_container_runtime_ready(image=self.config.image_digest, runtime=self.config.runtime)
            return {
                "runtime_available": True,
                "image_present": True,
                "smoke_test_passed": True,
                "failure_reason": None,
                "runtime": detail.get("runtime"),
            }
        except Exception as exc:
            return {
                "runtime_available": False,
                "image_present": False,
                "smoke_test_passed": False,
                "failure_reason": _safe_reason(exc),
                "runtime": None,
            }

    def _probe_work_root(self) -> dict[str, Any]:
        try:
            root = Path(self.config.work_root) if self.config.work_root else None
            if root is not None:
                root.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=root):
                pass
            return {"work_root_writable": True, "failure_reason": None}
        except Exception as exc:
            return {"work_root_writable": False, "failure_reason": f"work root: {_safe_reason(exc)}"}

    def health(self) -> dict[str, Any]:
        now = time.monotonic()
        with self._lock:
            cached = self._health_cached
            cached_at = self._health_cached_at
        if cached is None or now - cached_at > self.config.health_cache_seconds:
            probe = self._readiness()
            work_root = self._probe_work_root()
            state_store_writable = self._state.health()
            checks = {
                "worker_configured": bool(self.config.worker_id),
                "signature_configured": bool(self.config.signing_key),
                "image_digest_configured": bool(self.config.image_digest),
                "runtime_available": bool(probe.get("runtime_available")),
                "image_present": bool(probe.get("image_present")),
                "smoke_test_passed": bool(probe.get("smoke_test_passed")),
                "work_root_writable": bool(work_root.get("work_root_writable")),
                "state_store_writable": bool(state_store_writable),
            }
            ready = all(checks.values())
            if ready:
                self._last_success = iso_now()
            cached = {
                "schema": HEALTH_SCHEMA,
                "worker_id": self.config.worker_id,
                "worker_version": __version__,
                "key_id": self.config.key_id,
                "image_digest": self.config.image_digest,
                "ready": ready,
                "checks": checks,
                "last_successful_health_check": self._last_success,
                "failure_reason": None if ready else (
                    probe.get("failure_reason")
                    or work_root.get("failure_reason")
                    or (None if state_store_writable else "worker state store is not writable")
                    or "worker readiness probe failed"
                ),
            }
            with self._lock:
                self._health_cached = cached
                self._health_cached_at = now
        return cached

    # -- request handling ---------------------------------------------------

    def handle(
        self,
        method: str,
        path: str,
        headers: dict[str, str],
        body: bytes,
    ) -> tuple[int, dict[str, str], bytes]:
        if method == "GET" and path == "/health":
            return self._json_response(200, self.health())

        if method != "POST" or path != "/v1/execute":
            return self._error_response(ProtocolError("route not found", code="not_found", status=404))

        if len(body) > MAX_REQUEST_BYTES:
            return self._error_response(ProtocolError("request body exceeds the maximum", code="request_too_large", status=413))

        lowered = {key.lower(): value for key, value in headers.items()}
        timestamp = lowered.get("x-arkadia-timestamp", "")
        nonce = lowered.get("x-arkadia-nonce", "")
        signature = lowered.get("x-arkadia-signature", "")
        if not timestamp or not nonce or not signature:
            return self._error_response(ProtocolError("missing request signature headers", code="missing_signature", status=401))
        if lowered.get("x-arkadia-key-id", "") != self.config.key_id:
            return self._error_response(ProtocolError("unknown worker key id", code="unknown_key_id", status=403))
        try:
            signed_at = parse_iso(timestamp, field="X-Arkadia-Timestamp")
            if abs((datetime.now(timezone.utc) - signed_at).total_seconds()) > CLOCK_SKEW_SECONDS:
                raise ProtocolError("request timestamp is outside the allowed skew", code="stale_timestamp", status=403)
            verify_request_signature(
                self.config.signing_key,
                timestamp=timestamp,
                nonce=nonce,
                body=body,
                signature=signature,
            )
        except ProtocolError as exc:
            return self._error_response(exc)

        try:
            payload = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return self._error_response(ProtocolError("request body is not valid JSON", code="invalid_json", status=400))

        try:
            request = validate_request(
                payload,
                allowed_image_digest=self.config.image_digest or None,
            )
        except ProtocolError as exc:
            return self._error_response(exc)

        body_digest = "sha256:" + hashlib.sha256(body).hexdigest()
        try:
            cached = self._state.reserve(
                request_id=request["request_id"],
                nonce=request["nonce"],
                body_digest=body_digest,
                nonce_expires_at=time.time() + NONCE_TTL_SECONDS,
                idempotency_expires_at=time.time() + IDEMPOTENCY_TTL_SECONDS,
            )
            if cached is not None:
                return self._signed_result(cached, request["request_id"])
        except ProtocolError as exc:
            return self._error_response(exc)
        except Exception:
            logger.exception("runtime worker state store failed")
            return self._error_response(ProtocolError("worker state store is unavailable", code="state_error", status=503))

        if not self._semaphore.acquire(blocking=False):
            return self._error_response(ProtocolError("worker execution capacity is exhausted", code="capacity_unavailable", status=429))

        started = datetime.now(timezone.utc)
        started_monotonic = time.monotonic()
        try:
            if not self.config.signing_key:
                raise ProtocolError("worker signing key is not configured", code="signature_not_configured", status=503)
            if not self.config.image_digest:
                raise ProtocolError("worker image digest is not configured", code="image_not_configured", status=503)
            outcome = run_bounded(
                workspace_factory=self._workspace_factory,
                files=request["snapshot"]["files"],
                operations=request["operations"],
                work_root=self.config.work_root,
                timeout_seconds=float(request["limits"]["timeout_seconds"]),
                deadline=started_monotonic + request["limits"]["timeout_seconds"],
            )
            observations = outcome.observations
            output_limit = request["limits"]["max_output_bytes"]
            if len(canonical_json_bytes(observations)) > output_limit:
                observations = [
                    {
                        "kind": operation["kind"],
                        "target": operation["target"],
                        "ok": False,
                        "error": "observation output exceeded the bounded limit",
                    }
                    for operation in request["operations"]
                ]
            finished = datetime.now(timezone.utc)
            failed = [item for item in observations if not item.get("ok")]
            state = "COMPLETED" if not failed and len(observations) == len(request["operations"]) else "BLOCKED"
            failure_reason = None
            if state == "BLOCKED":
                failure_reason = str(
                    failed[0].get("error") if failed else outcome.error or "execution did not complete"
                )[:400]
            result = {
                "schema": RESULT_SCHEMA,
                "request_id": request["request_id"],
                "session_id": request["session_id"],
                "run_id": request["run_id"],
                "state": state,
                "observations": observations,
                "snapshot_digest": request["snapshot"]["digest"],
                "materialized_digest": outcome.materialized_digest,
                "base_digest": request["snapshot"]["base_digest"],
                "image": request["image"],
                "worker": {"id": self.config.worker_id, "version": __version__},
                "started_at": started.isoformat(),
                "finished_at": finished.isoformat(),
                "duration_ms": int((time.monotonic() - started_monotonic) * 1000),
                "failure_reason": failure_reason,
            }
            result["result_digest"] = result_digest(result)
            encoded = canonical_json_bytes(result)
            self._state.store_result(request["request_id"], encoded)
            return self._signed_result(encoded, request["request_id"])
        except ProtocolError as exc:
            return self._error_response(exc)
        except Exception:
            logger.exception("runtime worker execution failed")
            return self._error_response(ProtocolError("worker execution failed", code="worker_internal_error", status=500))
        finally:
            self._semaphore.release()

    # -- response helpers ---------------------------------------------------

    def _json_response(self, status: int, payload: dict[str, Any]) -> tuple[int, dict[str, str], bytes]:
        return status, {"Content-Type": "application/json", "Cache-Control": "no-store"}, canonical_json_bytes(payload)

    def _error_response(self, exc: ProtocolError) -> tuple[int, dict[str, str], bytes]:
        return self._json_response(exc.status, {"error": exc.to_dict()})

    def _signed_result(self, body: bytes, request_id: str) -> tuple[int, dict[str, str], bytes]:
        timestamp = iso_now()
        signature = sign_response(
            self.config.signing_key,
            request_id=request_id,
            timestamp=timestamp,
            body=body,
        )
        return 200, {
            "Content-Type": "application/json",
            "Cache-Control": "no-store",
            "X-Arkadia-Request-Id": request_id,
            "X-Arkadia-Timestamp": timestamp,
            "X-Arkadia-Key-Id": self.config.key_id,
            "X-Arkadia-Signature": signature,
        }, body


class _Handler(BaseHTTPRequestHandler):
    server_version = "ArkadiaRuntimeWorker/1"
    sys_version = ""

    def _app(self) -> WorkerApp:
        return self.server.app  # type: ignore[attr-defined]

    def _write(self, status: int, headers: dict[str, str], body: bytes) -> None:
        self.send_response(status)
        for key, value in headers.items():
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        status, headers, body = self._app().handle("GET", self.path, dict(self.headers), b"")
        self._write(status, headers, body)

    def do_POST(self) -> None:  # noqa: N802
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            self._write(411, {"Content-Type": "application/json"}, b'{"error":{"code":"length_required","message":"Content-Length is required"}}')
            return
        try:
            length = int(raw_length)
        except ValueError:
            self._write(400, {"Content-Type": "application/json"}, b'{"error":{"code":"invalid_length","message":"Content-Length is invalid"}}')
            return
        if length < 0:
            self._write(400, {"Content-Type": "application/json"}, b'{"error":{"code":"invalid_length","message":"Content-Length is invalid"}}')
            return
        if length > MAX_REQUEST_BYTES:
            self._write(413, {"Content-Type": "application/json"}, b'{"error":{"code":"request_too_large","message":"request body exceeds the maximum"}}')
            return
        body = self.rfile.read(length)
        status, headers, response = self._app().handle("POST", self.path, dict(self.headers), body)
        self._write(status, headers, response)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
        logger.info("%s %s", self.address_string(), format % args)


class WorkerHTTPServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address: tuple[str, int], app: WorkerApp):
        super().__init__(address, _Handler)
        self.app = app


def serve(config: WorkerConfig) -> None:
    app = WorkerApp(config)
    server = WorkerHTTPServer((config.bind, config.port), app)
    logger.info("runtime worker %s listening on %s:%s", config.worker_id, config.bind, config.port)
    server.serve_forever()


__all__ = ["WorkerApp", "WorkerConfig", "WorkerHTTPServer", "serve"]


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    serve(WorkerConfig.from_env())
