from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest

from runtime_worker import protocol
from runtime_worker.protocol import (
    MAX_FILES,
    MAX_FILE_BYTES,
    MAX_TOTAL_BYTES,
    ProtocolError,
    REQUEST_SCHEMA,
    canonical_json_bytes,
    normalize_target,
    result_digest,
    sha256_hex,
    sign_request,
    sign_response,
    snapshot_digest,
    validate_operations,
    validate_request,
    validate_result,
    verify_request_signature,
    verify_response_signature,
)


def _files() -> list[dict[str, str]]:
    return [
        {"path": "README.md", "content": "hello"},
        {"path": "src/app.py", "content": "print('ok')\n"},
    ]


def _request(*, files: list[dict[str, str]] | None = None, **overrides):
    now = datetime.now(timezone.utc)
    payload = {
        "schema": REQUEST_SCHEMA,
        "request_id": "REQ-abc123",
        "session_id": "SES-abc123",
        "run_id": "RUN-abc123",
        "authorization_ref": "AUTH-abc123",
        "operations": [
            {"kind": "read", "target": "README.md"},
            {"kind": "list", "target": "src"},
        ],
        "snapshot": {
            "base_digest": "a" * 64,
            "digest": snapshot_digest(files or _files()),
            "files": files or _files(),
        },
        "image": "registry.example/agent@sha256:" + "b" * 64,
        "limits": {"timeout_seconds": 30, "max_output_bytes": 10000},
        "issued_at": now.isoformat(),
        "expires_at": (now + timedelta(seconds=120)).isoformat(),
        "nonce": "nonce-0123456789abcdef",
    }
    payload.update(overrides)
    return payload


def test_snapshot_limits_match_the_canonical_project_canvas():
    from solspire import project_canvas

    assert (MAX_FILES, MAX_FILE_BYTES, MAX_TOTAL_BYTES) == (
        project_canvas._MAX_FILES,
        project_canvas._MAX_FILE_BYTES,
        project_canvas._MAX_TOTAL_BYTES,
    )


def test_valid_request_is_normalized():
    normalized = validate_request(_request())
    assert normalized["snapshot"]["base_digest"] == "sha256:" + "a" * 64
    assert normalized["snapshot"]["digest"].startswith("sha256:")
    assert normalized["operations"][1] == {"kind": "list", "target": "src"}


def test_unknown_schema_is_rejected():
    with pytest.raises(ProtocolError) as caught:
        validate_request(_request(schema="arkadia.isolated-execution.request/999"))
    assert caught.value.code == "unsupported_schema"


def test_expired_request_is_rejected():
    past = datetime.now(timezone.utc) - timedelta(minutes=10)
    payload = _request()
    payload["issued_at"] = (past - timedelta(seconds=30)).isoformat()
    payload["expires_at"] = past.isoformat()
    with pytest.raises(ProtocolError) as caught:
        validate_request(payload)
    assert caught.value.code == "request_expired"


def test_tampered_snapshot_digest_is_rejected():
    payload = _request()
    payload["snapshot"]["files"][0]["content"] = "tampered"
    with pytest.raises(ProtocolError) as caught:
        validate_request(payload)
    assert caught.value.code == "snapshot_digest_mismatch"


def test_wrong_image_digest_is_rejected():
    with pytest.raises(ProtocolError) as caught:
        validate_request(_request(), allowed_image_digest="registry.example/agent@sha256:" + "c" * 64)
    assert caught.value.code == "image_digest_mismatch"


@pytest.mark.parametrize("path", ["/etc/passwd", "../secret", "src/../../secret", "src\\app.py", "src//app.py", ".git/config"])
def test_unsafe_snapshot_paths_are_rejected(path):
    files = [{"path": path, "content": "x"}]
    with pytest.raises(ProtocolError):
        validate_request(_request(files=files))


def test_duplicate_snapshot_paths_are_rejected():
    files = [{"path": "README.md", "content": "a"}, {"path": "README.md", "content": "b"}]
    with pytest.raises(ProtocolError):
        validate_request(_request(files=files))


def test_oversized_file_is_rejected():
    files = [{"path": "README.md", "content": "x" * (MAX_FILE_BYTES + 1)}]
    with pytest.raises(ProtocolError):
        validate_request(_request(files=files))


def test_excessive_file_count_is_rejected():
    files = [{"path": f"f{i}.txt", "content": "x"} for i in range(MAX_FILES + 1)]
    with pytest.raises(ProtocolError):
        validate_request(_request(files=files))


def test_unsupported_operation_is_rejected():
    with pytest.raises(ProtocolError):
        validate_request(_request(operations=[{"kind": "write", "target": "README.md"}]))


def test_request_signature_round_trip_and_tamper():
    body = canonical_json_bytes(_request())
    timestamp = datetime.now(timezone.utc).isoformat()
    nonce = "nonce-0123456789abcdef"
    signature = sign_request("secret", timestamp=timestamp, nonce=nonce, body=body)
    verify_request_signature("secret", timestamp=timestamp, nonce=nonce, body=body, signature=signature)
    with pytest.raises(ProtocolError) as caught:
        verify_request_signature("secret", timestamp=timestamp, nonce=nonce, body=body + b" ", signature=signature)
    assert caught.value.code == "invalid_signature"


def test_response_signature_round_trip():
    body = b'{"ok":true}'
    timestamp = datetime.now(timezone.utc).isoformat()
    signature = sign_response("secret", request_id="REQ-abc123", timestamp=timestamp, body=body)
    verify_response_signature("secret", request_id="REQ-abc123", timestamp=timestamp, body=body, signature=signature)
    with pytest.raises(ProtocolError):
        verify_response_signature("secret", request_id="REQ-other", timestamp=timestamp, body=body, signature=signature)


def _result(request: dict, **overrides):
    now = datetime.now(timezone.utc).isoformat()
    payload = {
        "schema": protocol.RESULT_SCHEMA,
        "request_id": request["request_id"],
        "session_id": request["session_id"],
        "run_id": request["run_id"],
        "state": "COMPLETED",
        "observations": [
            {
                "kind": "read", "target": "README.md", "ok": True,
                "content": "hello", "bytes": 5, "sha256": sha256_hex("hello"),
            },
            {
                "kind": "list", "target": "src", "ok": True,
                "entries": [{"name": "app.py", "path": "src/app.py", "kind": "file"}],
            },
        ],
        "snapshot_digest": request["snapshot"]["digest"],
        "materialized_digest": request["snapshot"]["digest"],
        "base_digest": request["snapshot"]["base_digest"],
        "image": request["image"],
        "worker": {"id": "worker-01", "version": "1.0.0"},
        "started_at": now,
        "finished_at": now,
        "duration_ms": 3,
        "failure_reason": None,
    }
    payload.update(overrides)
    payload["result_digest"] = result_digest(payload)
    return payload


def test_targets_are_normalized_before_the_strict_path_guard():
    assert normalize_target("src/") == "src"
    assert normalize_target("./README.md") == "README.md"
    assert normalize_target("a//b") == "a/b"
    assert normalize_target("docs/my file.md") == "docs/my file.md"
    assert normalize_target(".", allow_root=True) == "."
    assert validate_operations([{"kind": "list", "target": "src/"}]) == [
        {"kind": "list", "target": "src"}
    ]
    with pytest.raises(ProtocolError):
        normalize_target("../escape")
    with pytest.raises(ProtocolError):
        normalize_target("/etc/passwd")
    with pytest.raises(ProtocolError):
        normalize_target(".")


def test_valid_result_is_accepted():
    request = validate_request(_request())
    assert validate_result(_result(request), request=request)["state"] == "COMPLETED"


def test_result_correlation_mismatch_is_rejected():
    request = validate_request(_request())
    with pytest.raises(ProtocolError) as caught:
        validate_result(_result(request, run_id="RUN-other"), request=request)
    assert caught.value.code == "result_correlation_mismatch"


def test_result_digest_mismatch_is_rejected():
    request = validate_request(_request())
    payload = _result(request)
    payload["duration_ms"] += 1
    with pytest.raises(ProtocolError) as caught:
        validate_result(payload, request=request)
    assert caught.value.code == "result_digest_mismatch"


def test_tampered_read_content_with_recomputed_digest_is_rejected():
    request = validate_request(_request())
    payload = _result(request)
    payload["observations"][0]["content"] = "tampered"
    payload["observations"][0]["bytes"] = len("tampered")
    payload["observations"][0]["sha256"] = sha256_hex("tampered")
    payload["result_digest"] = result_digest(payload)
    with pytest.raises(ProtocolError) as caught:
        validate_result(payload, request=request)
    assert caught.value.code == "result_content_mismatch"


def test_read_sha256_mismatch_is_rejected():
    request = validate_request(_request())
    payload = _result(request)
    payload["observations"][0]["sha256"] = "0" * 64
    payload["result_digest"] = result_digest(payload)
    with pytest.raises(ProtocolError) as caught:
        validate_result(payload, request=request)
    assert caught.value.code == "result_content_mismatch"


def test_read_byte_count_mismatch_is_rejected():
    request = validate_request(_request())
    payload = _result(request)
    payload["observations"][0]["bytes"] = 99
    payload["result_digest"] = result_digest(payload)
    with pytest.raises(ProtocolError) as caught:
        validate_result(payload, request=request)
    assert caught.value.code == "result_content_mismatch"


def test_list_extra_entry_is_rejected():
    request = validate_request(_request())
    payload = _result(request)
    payload["observations"][1]["entries"].append({"name": "evil.py", "path": "src/evil.py", "kind": "file"})
    payload["result_digest"] = result_digest(payload)
    with pytest.raises(ProtocolError) as caught:
        validate_result(payload, request=request)
    assert caught.value.code == "result_content_mismatch"


def test_list_missing_entry_is_rejected():
    request = validate_request(_request())
    payload = _result(request)
    payload["observations"][1]["entries"] = []
    payload["result_digest"] = result_digest(payload)
    with pytest.raises(ProtocolError) as caught:
        validate_result(payload, request=request)
    assert caught.value.code == "result_content_mismatch"


def test_materialized_digest_mismatch_is_rejected():
    request = validate_request(_request())
    payload = _result(request)
    payload["materialized_digest"] = "sha256:" + "0" * 64
    payload["result_digest"] = result_digest(payload)
    with pytest.raises(ProtocolError) as caught:
        validate_result(payload, request=request)
    assert caught.value.code == "materialized_digest_mismatch"


def test_completed_result_with_failed_observation_is_rejected():
    request = validate_request(_request())
    payload = _result(request)
    payload["observations"][0]["ok"] = False
    payload["result_digest"] = result_digest(payload)
    with pytest.raises(ProtocolError):
        validate_result(payload, request=request)


def test_result_json_is_canonical():
    request = validate_request(_request())
    first = canonical_json_bytes(_result(request))
    second = canonical_json_bytes(json.loads(first.decode()))
    assert first == second


def test_replay_ttl_covers_the_full_request_acceptance_window():
    assert protocol.NONCE_TTL_SECONDS >= protocol.MAX_REQUEST_LIFETIME_SECONDS + 2 * protocol.CLOCK_SKEW_SECONDS
    assert protocol.IDEMPOTENCY_TTL_SECONDS == protocol.NONCE_TTL_SECONDS
