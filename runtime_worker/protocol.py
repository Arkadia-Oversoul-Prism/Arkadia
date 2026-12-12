"""Versioned protocol and validation for the isolated runtime worker.

The wire contract is deliberately small and standard-library only. HMAC-SHA256
is the signing primitive because the repository already uses it for its other
signed ingress paths (``api/auth.py``, ``lab/engineering_lab/github_app.py``,
``api/main.py``); adding Ed25519 would add a second key-management system
without improving this narrow, single-peer transport.

Nothing in this module reads environment variables, files, or a database. It is
safe to import from both the canonical API and the worker.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import re
from datetime import datetime, timezone
from typing import Any, Iterable

REQUEST_SCHEMA = "arkadia.isolated-execution.request/1"
RESULT_SCHEMA = "arkadia.isolated-execution.result/1"
HEALTH_SCHEMA = "arkadia.isolated-execution.health/1"

# These mirror solspire/project_canvas.py. tests/runtime_worker/test_protocol.py
# asserts the two definitions stay equal so the worker cannot silently widen
# the canonical snapshot envelope.
MAX_FILES = 100
MAX_FILE_BYTES = 2_000_000
MAX_TOTAL_BYTES = 10_000_000

MAX_OPERATIONS = 200
MAX_REQUEST_BYTES = 12_000_000
MAX_OUTPUT_BYTES = 2_000_000
MAX_TIMEOUT_SECONDS = 120
MIN_TIMEOUT_SECONDS = 1
CLOCK_SKEW_SECONDS = 60
MAX_REQUEST_LIFETIME_SECONDS = 600
# Cover the full acceptance window (expires_at plus clock skew) so a future-dated
# request cannot become replayable after its nonce row expires.
NONCE_TTL_SECONDS = MAX_REQUEST_LIFETIME_SECONDS + 2 * CLOCK_SKEW_SECONDS
IDEMPOTENCY_TTL_SECONDS = NONCE_TTL_SECONDS

ALLOWED_OPERATIONS = frozenset({"read", "list"})
SKIPPED_SNAPSHOT_NAMES = frozenset({".git", "__pycache__", "node_modules", ".DS_Store"})

_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_NONCE_RE = re.compile(r"^[A-Za-z0-9_-]{16,128}$")
_DIGEST_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
_IMAGE_RE = re.compile(r"^.+@sha256:[0-9a-fA-F]{64}$")
_PATH_PART_RE = re.compile(r"^[^/\\:\x00-\x1f\x7f]+$")


class ProtocolError(ValueError):
    """A request/result that the worker or API must refuse."""

    def __init__(self, message: str, *, code: str = "invalid_request", status: int = 400):
        super().__init__(message)
        self.code = code
        self.status = status

    def to_dict(self) -> dict[str, Any]:
        return {"code": self.code, "message": str(self)}


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso_now() -> str:
    return utc_now().isoformat()


def parse_iso(value: Any, *, field: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ProtocolError(f"{field} must be an ISO-8601 timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ProtocolError(f"{field} must be an ISO-8601 timestamp") from exc
    if parsed.tzinfo is None:
        raise ProtocolError(f"{field} must include a timezone")
    return parsed.astimezone(timezone.utc)


def canonical_json_bytes(payload: Any) -> bytes:
    return json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def sha256_hex(data: bytes | str) -> str:
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def _require_str(payload: dict[str, Any], key: str, *, max_len: int = 4096) -> str:
    value = payload.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ProtocolError(f"{key} must be a non-empty string")
    if len(value) > max_len:
        raise ProtocolError(f"{key} exceeds the maximum length")
    return value


def _require_id(payload: dict[str, Any], key: str) -> str:
    value = _require_str(payload, key, max_len=128)
    if not _ID_RE.fullmatch(value):
        raise ProtocolError(f"{key} contains unsupported characters")
    return value


def _require_digest(value: Any, *, field: str) -> str:
    """Accept the canonical store's bare hex or an explicit sha256: prefix."""
    if not isinstance(value, str):
        raise ProtocolError(f"{field} must be a SHA-256 digest")
    if _DIGEST_RE.fullmatch(value):
        return value
    if re.fullmatch(r"[0-9a-f]{64}", value):
        return "sha256:" + value
    raise ProtocolError(f"{field} must be a SHA-256 digest")


def safe_relative_path(value: Any, *, allow_root: bool = False) -> str:
    """Return a normalized relative path or raise.

    Rejects absolute paths, drive letters, backslashes, empty/duplicate parts,
    ``..`` traversal, and ``.git``. ``allow_root`` admits exactly ``"."`` for a
    LIST of the snapshot root.
    """
    if not isinstance(value, str) or not value:
        raise ProtocolError("path must be a non-empty string")
    if allow_root and value == ".":
        return "."
    if value.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", value):
        raise ProtocolError(f"absolute path refused: {value!r}")
    if "\\" in value:
        raise ProtocolError(f"backslash path refused: {value!r}")
    parts = value.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise ProtocolError(f"non-normalized path refused: {value!r}")
    if any(part == ".git" for part in parts):
        raise ProtocolError(f"reserved path refused: {value!r}")
    if any(not _PATH_PART_RE.fullmatch(part) for part in parts):
        raise ProtocolError(f"unsupported path characters: {value!r}")
    return "/".join(parts)


def normalize_target(value: Any, *, allow_root: bool = False) -> str:
    """Normalize a user-supplied relative target, then apply the strict path guard."""
    if not isinstance(value, str) or not value.strip():
        raise ProtocolError("path must be a non-empty string")
    raw = value.replace("\\", "/").strip()
    if raw.startswith("/") or re.match(r"^[A-Za-z]:", raw):
        raise ProtocolError(f"absolute path refused: {value!r}")
    parts = [part for part in raw.split("/") if part not in ("", ".")]
    if not parts:
        if allow_root:
            return "."
        raise ProtocolError(f"path must name a file: {value!r}")
    return safe_relative_path("/".join(parts), allow_root=allow_root)


def validate_files(files: Any) -> list[dict[str, str]]:
    if not isinstance(files, list):
        raise ProtocolError("snapshot.files must be a list")
    if len(files) > MAX_FILES:
        raise ProtocolError(f"snapshot exceeds {MAX_FILES} files")
    normalized: list[dict[str, str]] = []
    seen: set[str] = set()
    total = 0
    for index, item in enumerate(files):
        if not isinstance(item, dict) or set(item) != {"path", "content"}:
            raise ProtocolError(f"snapshot.files[{index}] must contain only path and content")
        path = safe_relative_path(item.get("path"))
        if path in seen:
            raise ProtocolError(f"duplicate snapshot path: {path}")
        content = item.get("content")
        if not isinstance(content, str):
            raise ProtocolError(f"snapshot content for {path} must be a string")
        size = len(content.encode("utf-8"))
        if size > MAX_FILE_BYTES:
            raise ProtocolError(f"snapshot file exceeds {MAX_FILE_BYTES} bytes: {path}")
        total += size
        if total > MAX_TOTAL_BYTES:
            raise ProtocolError(f"snapshot exceeds {MAX_TOTAL_BYTES} total bytes")
        seen.add(path)
        normalized.append({"path": path, "content": content})
    return normalized


def snapshot_digest(files: Iterable[dict[str, str]]) -> str:
    material = [{"path": f["path"], "content": f["content"]} for f in files]
    return "sha256:" + sha256_hex(canonical_json_bytes(material))


def validate_operations(operations: Any) -> list[dict[str, str]]:
    if not isinstance(operations, list) or not operations:
        raise ProtocolError("operations must be a non-empty list")
    if len(operations) > MAX_OPERATIONS:
        raise ProtocolError(f"operations exceed {MAX_OPERATIONS} entries")
    normalized: list[dict[str, str]] = []
    for index, item in enumerate(operations):
        if not isinstance(item, dict) or set(item) != {"kind", "target"}:
            raise ProtocolError(f"operations[{index}] must contain only kind and target")
        kind = item.get("kind")
        if kind not in ALLOWED_OPERATIONS:
            raise ProtocolError(f"operation '{kind}' is not permitted by worker v1")
        target = normalize_target(item.get("target"), allow_root=kind == "list")
        normalized.append({"kind": kind, "target": target})
    return normalized


def validate_request(
    payload: Any,
    *,
    now: datetime | None = None,
    allowed_image_digest: str | None = None,
) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ProtocolError("request body must be a JSON object")
    if payload.get("schema") != REQUEST_SCHEMA:
        raise ProtocolError(f"unsupported request schema: {payload.get('schema')!r}", code="unsupported_schema")
    request_id = _require_id(payload, "request_id")
    session_id = _require_id(payload, "session_id")
    run_id = _require_id(payload, "run_id")
    authorization_ref = _require_id(payload, "authorization_ref")
    nonce = payload.get("nonce")
    if not isinstance(nonce, str) or not _NONCE_RE.fullmatch(nonce):
        raise ProtocolError("nonce must be 16-128 URL-safe characters")

    operations = validate_operations(payload.get("operations"))
    snapshot = payload.get("snapshot")
    if not isinstance(snapshot, dict):
        raise ProtocolError("snapshot must be an object")
    if set(snapshot) != {"base_digest", "digest", "files"}:
        raise ProtocolError("snapshot must contain base_digest, digest, and files")
    base_digest = _require_digest(snapshot.get("base_digest"), field="snapshot.base_digest")
    files = validate_files(snapshot.get("files"))
    computed = snapshot_digest(files)
    if snapshot.get("digest") != computed:
        raise ProtocolError("snapshot digest does not match its contents", code="snapshot_digest_mismatch", status=409)

    image = _require_str(payload, "image", max_len=512)
    if not _IMAGE_RE.fullmatch(image):
        raise ProtocolError("image must be pinned by immutable sha256 digest", code="image_not_pinned", status=409)
    if allowed_image_digest and image != allowed_image_digest:
        raise ProtocolError("image does not match the worker's configured digest", code="image_digest_mismatch", status=409)

    limits = payload.get("limits")
    if not isinstance(limits, dict) or set(limits) != {"timeout_seconds", "max_output_bytes"}:
        raise ProtocolError("limits must contain timeout_seconds and max_output_bytes")
    timeout = limits.get("timeout_seconds")
    max_output = limits.get("max_output_bytes")
    if not isinstance(timeout, int) or isinstance(timeout, bool) or not (MIN_TIMEOUT_SECONDS <= timeout <= MAX_TIMEOUT_SECONDS):
        raise ProtocolError(f"limits.timeout_seconds must be {MIN_TIMEOUT_SECONDS}-{MAX_TIMEOUT_SECONDS}")
    if not isinstance(max_output, int) or isinstance(max_output, bool) or not (1 <= max_output <= MAX_OUTPUT_BYTES):
        raise ProtocolError(f"limits.max_output_bytes must be 1-{MAX_OUTPUT_BYTES}")

    issued_at = parse_iso(payload.get("issued_at"), field="issued_at")
    expires_at = parse_iso(payload.get("expires_at"), field="expires_at")
    if expires_at <= issued_at:
        raise ProtocolError("expires_at must be after issued_at")
    if (expires_at - issued_at).total_seconds() > MAX_REQUEST_LIFETIME_SECONDS:
        raise ProtocolError("request lifetime exceeds the maximum")
    current = (now or utc_now()).astimezone(timezone.utc)
    if issued_at.timestamp() - CLOCK_SKEW_SECONDS > current.timestamp():
        raise ProtocolError("issued_at is too far in the future", code="request_not_yet_valid", status=403)
    if expires_at.timestamp() + CLOCK_SKEW_SECONDS < current.timestamp():
        raise ProtocolError("request has expired", code="request_expired", status=403)

    return {
        "schema": REQUEST_SCHEMA,
        "request_id": request_id,
        "session_id": session_id,
        "run_id": run_id,
        "authorization_ref": authorization_ref,
        "operations": operations,
        "snapshot": {"base_digest": base_digest, "digest": computed, "files": files},
        "image": image,
        "limits": {"timeout_seconds": timeout, "max_output_bytes": max_output},
        "issued_at": issued_at.isoformat(),
        "expires_at": expires_at.isoformat(),
        "nonce": nonce,
    }


def _signature_message(timestamp: str, nonce: str, body: bytes) -> bytes:
    return timestamp.encode("ascii") + b"\n" + nonce.encode("ascii") + b"\n" + body


def sign_request(secret: str, *, timestamp: str, nonce: str, body: bytes) -> str:
    if not secret:
        raise ProtocolError("signing secret is not configured", code="signature_not_configured", status=503)
    return hmac.new(secret.encode("utf-8"), _signature_message(timestamp, nonce, body), hashlib.sha256).hexdigest()


def verify_request_signature(
    secret: str,
    *,
    timestamp: str,
    nonce: str,
    body: bytes,
    signature: str,
) -> None:
    if not secret:
        raise ProtocolError("signing secret is not configured", code="signature_not_configured", status=503)
    expected = sign_request(secret, timestamp=timestamp, nonce=nonce, body=body)
    if not hmac.compare_digest(expected, signature or ""):
        raise ProtocolError("invalid request signature", code="invalid_signature", status=403)


def _response_message(request_id: str, timestamp: str, body: bytes) -> bytes:
    return request_id.encode("ascii") + b"\n" + timestamp.encode("ascii") + b"\n" + body


def sign_response(secret: str, *, request_id: str, timestamp: str, body: bytes) -> str:
    if not secret:
        raise ProtocolError("signing secret is not configured", code="signature_not_configured", status=503)
    return hmac.new(secret.encode("utf-8"), _response_message(request_id, timestamp, body), hashlib.sha256).hexdigest()


def verify_response_signature(
    secret: str,
    *,
    request_id: str,
    timestamp: str,
    body: bytes,
    signature: str,
) -> None:
    if not secret:
        raise ProtocolError("signing secret is not configured", code="signature_not_configured", status=503)
    expected = sign_response(secret, request_id=request_id, timestamp=timestamp, body=body)
    if not hmac.compare_digest(expected, signature or ""):
        raise ProtocolError("invalid worker response signature", code="invalid_response_signature", status=502)


def result_digest(payload: dict[str, Any]) -> str:
    material = {key: value for key, value in payload.items() if key != "result_digest"}
    return "sha256:" + sha256_hex(canonical_json_bytes(material))


def snapshot_listing(files: Iterable[dict[str, str]], target: str) -> list[dict[str, str]] | None:
    """Return the exact LIST result implied by a signed snapshot manifest.

    ``None`` means the target is not a directory in the snapshot, so a
    successful LIST observation for it is invalid.
    """
    paths = [str(item.get("path") or "") for item in files]
    directories = {"."}
    for path in paths:
        parts = path.split("/")
        for index in range(1, len(parts)):
            directories.add("/".join(parts[:index]))
    if target not in directories:
        return None
    prefix = "" if target == "." else target + "/"
    entries: dict[str, dict[str, str]] = {}
    for path in paths:
        if not path.startswith(prefix):
            continue
        rest = path[len(prefix):]
        if not rest:
            continue
        name, separator, _ = rest.partition("/")
        if name in SKIPPED_SNAPSHOT_NAMES:
            continue
        entry_path = name if target == "." else f"{target}/{name}"
        entries[name] = {
            "name": name,
            "path": entry_path,
            "kind": "dir" if separator else "file",
        }
    return sorted(entries.values(), key=lambda item: item["name"])


def _validate_read_observation(observation: dict[str, Any], *, request: dict[str, Any], target: str) -> None:
    content = observation.get("content")
    if not isinstance(content, str):
        raise ProtocolError("worker read observation content must be a string", code="invalid_result", status=502)
    expected = next(
        (str(item.get("content") or "") for item in request["snapshot"]["files"] if item.get("path") == target),
        None,
    )
    if expected is None:
        raise ProtocolError(
            "worker read target is not in the signed snapshot",
            code="result_content_mismatch",
            status=502,
        )
    if content != expected:
        raise ProtocolError(
            "worker read content does not match the signed snapshot",
            code="result_content_mismatch",
            status=502,
        )
    if not isinstance(observation.get("bytes"), int) or observation["bytes"] < 0:
        raise ProtocolError("worker read observation bytes must be a non-negative integer", code="invalid_result", status=502)
    if observation["bytes"] != len(content.encode("utf-8")):
        raise ProtocolError(
            "worker read observation bytes do not match its content",
            code="result_content_mismatch",
            status=502,
        )
    digest = observation.get("sha256")
    if not isinstance(digest, str) or digest != sha256_hex(content):
        raise ProtocolError(
            "worker read observation sha256 does not match its content",
            code="result_content_mismatch",
            status=502,
        )


def _validate_list_observation(observation: dict[str, Any], *, request: dict[str, Any], target: str) -> None:
    entries = observation.get("entries")
    if not isinstance(entries, list):
        raise ProtocolError("worker list observation entries are malformed", code="invalid_result", status=502)
    expected = snapshot_listing(request["snapshot"]["files"], target)
    if expected is None:
        raise ProtocolError(
            "worker list target is not a directory in the signed snapshot",
            code="result_content_mismatch",
            status=502,
        )
    actual: list[dict[str, str]] = []
    for entry in entries:
        if not (
            isinstance(entry, dict)
            and isinstance(entry.get("name"), str)
            and isinstance(entry.get("path"), str)
            and isinstance(entry.get("kind"), str)
        ):
            raise ProtocolError("worker list observation entries are malformed", code="invalid_result", status=502)
        actual.append({"name": entry["name"], "path": entry["path"], "kind": entry["kind"]})
    if actual != expected:
        raise ProtocolError(
            "worker list observation does not match the signed snapshot",
            code="result_content_mismatch",
            status=502,
        )


def validate_result(payload: Any, *, request: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ProtocolError("worker result must be a JSON object", code="invalid_result", status=502)
    if payload.get("schema") != RESULT_SCHEMA:
        raise ProtocolError("worker result schema is not supported", code="invalid_result", status=502)
    for key in ("request_id", "session_id", "run_id"):
        if payload.get(key) != request.get(key):
            raise ProtocolError(f"worker result {key} does not match the request", code="result_correlation_mismatch", status=502)
    if payload.get("snapshot_digest") != request["snapshot"]["digest"]:
        raise ProtocolError("worker result snapshot digest does not match the request", code="result_digest_mismatch", status=502)
    if payload.get("base_digest") != request["snapshot"]["base_digest"]:
        raise ProtocolError("worker result base digest does not match the request", code="result_digest_mismatch", status=502)
    if payload.get("image") != request["image"]:
        raise ProtocolError("worker result image does not match the request", code="result_digest_mismatch", status=502)

    state = payload.get("state")
    if state not in {"COMPLETED", "BLOCKED"}:
        raise ProtocolError("worker result state must be COMPLETED or BLOCKED", code="invalid_result", status=502)
    materialized_digest = payload.get("materialized_digest")
    if state == "COMPLETED":
        if materialized_digest != request["snapshot"]["digest"]:
            raise ProtocolError(
                "worker materialized digest does not match the signed snapshot",
                code="materialized_digest_mismatch",
                status=502,
            )
    elif materialized_digest is not None and materialized_digest != request["snapshot"]["digest"]:
        raise ProtocolError(
            "worker materialized digest does not match the signed snapshot",
            code="materialized_digest_mismatch",
            status=502,
        )
    observations = payload.get("observations")
    if not isinstance(observations, list) or len(observations) > len(request["operations"]):
        raise ProtocolError("worker result observations are malformed", code="invalid_result", status=502)
    all_ok = True
    for index, observation in enumerate(observations):
        if not isinstance(observation, dict):
            raise ProtocolError("worker observation must be an object", code="invalid_result", status=502)
        kind = observation.get("kind")
        if kind not in ALLOWED_OPERATIONS:
            raise ProtocolError(f"worker returned unsupported operation '{kind}'", code="invalid_result", status=502)
        target = observation.get("target")
        expected = request["operations"][index] if index < len(request["operations"]) else None
        if expected is None or kind != expected["kind"] or target != expected["target"]:
            raise ProtocolError("worker observations do not match the requested operations", code="result_correlation_mismatch", status=502)
        if not isinstance(observation.get("ok"), bool):
            raise ProtocolError("worker observation ok must be a boolean", code="invalid_result", status=502)
        if not observation["ok"]:
            if not isinstance(observation.get("error"), str):
                raise ProtocolError("failed worker observation must carry an error", code="invalid_result", status=502)
        elif kind == "read":
            _validate_read_observation(observation, request=request, target=target)
        elif kind == "list":
            _validate_list_observation(observation, request=request, target=target)
        all_ok = all_ok and observation["ok"]
    if state == "COMPLETED" and (not all_ok or len(observations) != len(request["operations"])):
        raise ProtocolError("worker reported COMPLETED without complete successful observations", code="invalid_result", status=502)
    if state == "BLOCKED" and not isinstance(payload.get("failure_reason"), str):
        raise ProtocolError("worker BLOCKED result must carry a failure_reason", code="invalid_result", status=502)

    worker = payload.get("worker")
    if not isinstance(worker, dict):
        raise ProtocolError("worker identity is missing", code="invalid_result", status=502)
    for key in ("id", "version"):
        if not isinstance(worker.get(key), str) or not worker[key].strip():
            raise ProtocolError("worker identity is malformed", code="invalid_result", status=502)
    for key in ("started_at", "finished_at"):
        parse_iso(payload.get(key), field=key)
    if not isinstance(payload.get("duration_ms"), int) or payload["duration_ms"] < 0:
        raise ProtocolError("worker duration_ms is malformed", code="invalid_result", status=502)
    if payload.get("result_digest") != result_digest(payload):
        raise ProtocolError("worker result digest does not match its contents", code="result_digest_mismatch", status=502)
    return payload


__all__ = [
    "ALLOWED_OPERATIONS",
    "CLOCK_SKEW_SECONDS",
    "HEALTH_SCHEMA",
    "IDEMPOTENCY_TTL_SECONDS",
    "MAX_FILES",
    "MAX_FILE_BYTES",
    "MAX_OPERATIONS",
    "MAX_OUTPUT_BYTES",
    "MAX_REQUEST_BYTES",
    "MAX_TIMEOUT_SECONDS",
    "MAX_TOTAL_BYTES",
    "normalize_target",
    "NONCE_TTL_SECONDS",
    "ProtocolError",
    "SKIPPED_SNAPSHOT_NAMES",
    "snapshot_listing",
    "REQUEST_SCHEMA",
    "RESULT_SCHEMA",
    "canonical_json_bytes",
    "iso_now",
    "parse_iso",
    "result_digest",
    "safe_relative_path",
    "sha256_hex",
    "sign_request",
    "sign_response",
    "snapshot_digest",
    "utc_now",
    "validate_files",
    "validate_operations",
    "validate_request",
    "validate_result",
    "verify_request_signature",
    "verify_response_signature",
]
