from __future__ import annotations

import json
import multiprocessing
import tempfile
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from runtime_worker.protocol import (
    REQUEST_SCHEMA,
    canonical_json_bytes,
    sign_request,
    snapshot_digest,
    verify_response_signature,
)
from runtime_worker.server import WorkerApp, WorkerConfig

IMAGE = "registry.example/agent@sha256:" + "b" * 64
SECRET = "test-worker-secret"


def _files():
    return [
        {"path": "README.md", "content": "hello"},
        {"path": "src/app.py", "content": "print('ok')\n"},
    ]


def _request(*, files=None, operations=None, **overrides):
    now = datetime.now(timezone.utc)
    files = files or _files()
    payload = {
        "schema": REQUEST_SCHEMA,
        "request_id": "REQ-abc123",
        "session_id": "SES-abc123",
        "run_id": "RUN-abc123",
        "authorization_ref": "AUTH-abc123",
        "operations": operations
        or [
            {"kind": "read", "target": "README.md"},
            {"kind": "list", "target": "src"},
        ],
        "snapshot": {
            "base_digest": "a" * 64,
            "digest": snapshot_digest(files),
            "files": files,
        },
        "image": IMAGE,
        "limits": {"timeout_seconds": 30, "max_output_bytes": 10000},
        "issued_at": now.isoformat(),
        "expires_at": (now + timedelta(seconds=120)).isoformat(),
        "nonce": "nonce-0123456789abcdef",
    }
    payload.update(overrides)
    return payload


def _app(tmp_path: Path, **overrides) -> WorkerApp:
    config = WorkerConfig(
        worker_id="worker-test",
        signing_key=SECRET,
        key_id="worker-test",
        image_digest=IMAGE,
        work_root=str(tmp_path),
        max_concurrency=2,
        health_cache_seconds=0,
    )
    for key, value in overrides.items():
        object.__setattr__(config, key, value)
    return WorkerApp(
        config,
        readiness=lambda: {
            "runtime_available": True,
            "image_present": True,
            "smoke_test_passed": True,
            "failure_reason": None,
        },
    )


def _post(app: WorkerApp, payload: dict, *, nonce: str | None = None):
    body = canonical_json_bytes(payload)
    timestamp = datetime.now(timezone.utc).isoformat()
    nonce = nonce or payload["nonce"]
    signature = sign_request(SECRET, timestamp=timestamp, nonce=nonce, body=body)
    return app.handle(
        "POST",
        "/v1/execute",
        {
            "Content-Type": "application/json",
            "X-Arkadia-Key-Id": "worker-test",
            "X-Arkadia-Timestamp": timestamp,
            "X-Arkadia-Nonce": nonce,
            "X-Arkadia-Signature": signature,
        },
        body,
    )


def test_output_limit_blocks_without_returning_content(tmp_path):
    app = _app(tmp_path)
    payload = _request()
    payload["limits"]["max_output_bytes"] = 10
    status, _, body = _post(app, payload)
    assert status == 200
    result = json.loads(body)
    assert result["state"] == "BLOCKED"
    assert "output" in result["failure_reason"]
    assert all(not item["ok"] for item in result["observations"])
    assert all("content" not in item and "entries" not in item for item in result["observations"])


def test_health_reports_configured_runtime(tmp_path):
    app = _app(tmp_path)
    status, _, body = app.handle("GET", "/health", {}, b"")
    payload = json.loads(body)
    assert status == 200
    assert payload["ready"] is True
    assert payload["checks"] == {
        "worker_configured": True,
        "signature_configured": True,
        "image_digest_configured": True,
        "runtime_available": True,
        "image_present": True,
        "smoke_test_passed": True,
        "work_root_writable": True,
        "state_store_writable": True,
    }
    assert payload["last_successful_health_check"]


def test_health_reports_missing_signing_key(tmp_path):
    app = _app(tmp_path, signing_key="")
    payload = json.loads(app.handle("GET", "/health", {}, b"")[2])
    assert payload["ready"] is False
    assert payload["checks"]["signature_configured"] is False


def test_valid_request_returns_signed_observations_and_cleans_up(tmp_path):
    app = _app(tmp_path)
    status, headers, body = _post(app, _request())
    payload = json.loads(body)
    assert status == 200
    assert payload["state"] == "COMPLETED"
    assert payload["materialized_digest"] == payload["snapshot_digest"]
    assert payload["observations"][0]["content"] == "hello"
    assert payload["observations"][1]["entries"][0]["name"] == "app.py"
    verify_response_signature(
        SECRET,
        request_id=payload["request_id"],
        timestamp=headers["X-Arkadia-Timestamp"],
        body=body,
        signature=headers["X-Arkadia-Signature"],
    )
    assert not any(path.is_dir() for path in tmp_path.iterdir())
    assert (tmp_path / "state.db").exists()


def test_unsigned_request_is_rejected(tmp_path):
    app = _app(tmp_path)
    status, _, body = app.handle("POST", "/v1/execute", {"Content-Type": "application/json"}, b"{}")
    assert status == 401
    assert json.loads(body)["error"]["code"] == "missing_signature"


def test_invalid_signature_is_rejected(tmp_path):
    app = _app(tmp_path)
    body = canonical_json_bytes(_request())
    status, _, response = app.handle(
        "POST",
        "/v1/execute",
        {
            "X-Arkadia-Key-Id": "worker-test",
            "X-Arkadia-Timestamp": datetime.now(timezone.utc).isoformat(),
            "X-Arkadia-Nonce": "nonce-0123456789abcdef",
            "X-Arkadia-Signature": "0" * 64,
        },
        body,
    )
    assert status == 403
    assert json.loads(response)["error"]["code"] == "invalid_signature"


def test_expired_request_is_rejected(tmp_path):
    app = _app(tmp_path)
    past = datetime.now(timezone.utc) - timedelta(minutes=10)
    payload = _request()
    payload["issued_at"] = (past - timedelta(seconds=30)).isoformat()
    payload["expires_at"] = past.isoformat()
    status, _, body = _post(app, payload)
    assert status == 403
    assert json.loads(body)["error"]["code"] == "request_expired"


def test_replayed_nonce_is_rejected(tmp_path):
    app = _app(tmp_path)
    first = _post(app, _request())
    assert first[0] == 200
    second = _post(app, _request(request_id="REQ-second"), nonce="nonce-0123456789abcdef")
    assert second[0] == 409
    assert json.loads(second[2])["error"]["code"] == "replayed_nonce"


def test_duplicate_request_is_idempotent(tmp_path):
    app = _app(tmp_path)
    payload = _request()
    first = _post(app, payload)
    second = _post(app, payload)
    assert first[0] == 200 and second[0] == 200
    assert first[2] == second[2]


def test_duplicate_request_with_different_body_is_rejected(tmp_path):
    app = _app(tmp_path)
    first = _post(app, _request())
    assert first[0] == 200
    changed = _request(request_id="REQ-abc123", operations=[{"kind": "read", "target": "src/app.py"}])
    changed["nonce"] = "nonce-ffffffffffffffff"
    second = _post(app, changed)
    assert second[0] == 409
    assert json.loads(second[2])["error"]["code"] == "request_id_conflict"


def test_tampered_snapshot_is_rejected(tmp_path):
    app = _app(tmp_path)
    payload = _request()
    payload["snapshot"]["files"][0]["content"] = "tampered"
    status, _, body = _post(app, payload)
    assert status == 409
    assert json.loads(body)["error"]["code"] == "snapshot_digest_mismatch"


def test_wrong_image_is_rejected(tmp_path):
    app = _app(tmp_path)
    status, _, body = _post(app, _request(image="registry.example/agent@sha256:" + "c" * 64))
    assert status == 409
    assert json.loads(body)["error"]["code"] == "image_digest_mismatch"


def test_unsupported_operation_is_rejected(tmp_path):
    app = _app(tmp_path)
    status, _, body = _post(app, _request(operations=[{"kind": "write", "target": "README.md"}]))
    assert status == 400
    assert "not permitted" in json.loads(body)["error"]["message"]


def test_failed_read_is_reported_as_blocked_and_cleans_up(tmp_path):
    app = _app(tmp_path)
    status, _, body = _post(app, _request(operations=[{"kind": "read", "target": "missing.txt"}]))
    payload = json.loads(body)
    assert status == 200
    assert payload["state"] == "BLOCKED"
    assert payload["observations"][0]["ok"] is False
    assert "not a file" in payload["failure_reason"]
    assert not any(path.is_dir() for path in tmp_path.iterdir())
    assert (tmp_path / "state.db").exists()


def test_capacity_exhaustion_fails_closed(tmp_path):
    app = _app(tmp_path, max_concurrency=1)
    started = multiprocessing.Event()
    release = multiprocessing.Event()

    class SlowWorkspace:
        def __init__(self, root):
            self.root = root

        @classmethod
        def materialize(cls, files, *, work_root=None):
            import tempfile as _tempfile

            return cls(Path(_tempfile.mkdtemp(prefix="slow-", dir=work_root)))

        def materialized_digest(self, files):
            return snapshot_digest(files)

        def observe(self, operations, *, deadline=None):
            started.set()
            release.wait(timeout=5)
            return [
                {"kind": op["kind"], "target": op["target"], "ok": True, "content": "", "entries": []}
                for op in operations
            ]

        def cleanup(self):
            import shutil

            shutil.rmtree(self.root, ignore_errors=True)

    app._workspace_factory = SlowWorkspace.materialize
    first_result = {}
    thread = threading.Thread(target=lambda: first_result.setdefault("value", _post(app, _request())))
    thread.start()
    assert started.wait(timeout=5)
    second = _post(app, _request(request_id="REQ-second", nonce="nonce-ffffffffffffffff"))
    assert second[0] == 429
    assert json.loads(second[2])["error"]["code"] == "capacity_unavailable"
    release.set()
    thread.join(timeout=5)
    assert first_result["value"][0] == 200
    app.close()


def test_replayed_nonce_after_restart_is_rejected(tmp_path):
    first_app = _app(tmp_path)
    assert _post(first_app, _request())[0] == 200
    first_app.close()
    second_app = _app(tmp_path)
    second = _post(second_app, _request(request_id="REQ-second"), nonce="nonce-0123456789abcdef")
    assert second[0] == 409
    assert json.loads(second[2])["error"]["code"] == "replayed_nonce"
    second_app.close()


def test_duplicate_request_after_restart_returns_cached_result(tmp_path):
    payload = _request()
    first_app = _app(tmp_path)
    first = _post(first_app, payload)
    assert first[0] == 200
    first_app.close()
    second_app = _app(tmp_path)
    second = _post(second_app, payload)
    assert second[0] == 200
    assert first[2] == second[2]
    second_app.close()


def test_hard_deadline_kills_a_slow_read(tmp_path):
    app = _app(tmp_path)

    class SlowReadWorkspace:
        def __init__(self, root):
            self.root = root

        @classmethod
        def materialize(cls, files, *, work_root=None):
            return cls(Path(work_root))

        def materialized_digest(self, files):
            return snapshot_digest(files)

        def observe(self, operations, *, deadline=None):
            time.sleep(3)
            return [{"kind": op["kind"], "target": op["target"], "ok": True, "content": "late", "bytes": 4} for op in operations]

        def cleanup(self):
            return None

    app._workspace_factory = SlowReadWorkspace.materialize
    payload = _request(operations=[{"kind": "read", "target": "README.md"}])
    payload["limits"]["timeout_seconds"] = 1
    started = time.monotonic()
    status, _, body = _post(app, payload)
    elapsed = time.monotonic() - started
    result = json.loads(body)
    assert status == 200
    assert result["state"] == "BLOCKED"
    assert elapsed < 2.5
    assert result["observations"][0]["ok"] is False
    assert "deadline" in result["failure_reason"]
    assert "content" not in result["observations"][0]
    app.close()


def test_hard_deadline_kills_a_slow_materialize(tmp_path):
    app = _app(tmp_path)

    class SlowMaterializeWorkspace:
        def __init__(self, root):
            self.root = root

        @classmethod
        def materialize(cls, files, *, work_root=None):
            time.sleep(3)
            return cls(Path(work_root))

        def materialized_digest(self, files):
            return snapshot_digest(files)

        def observe(self, operations, *, deadline=None):
            return []

        def cleanup(self):
            return None

    app._workspace_factory = SlowMaterializeWorkspace.materialize
    payload = _request(operations=[{"kind": "read", "target": "README.md"}])
    payload["limits"]["timeout_seconds"] = 1
    started = time.monotonic()
    status, _, body = _post(app, payload)
    elapsed = time.monotonic() - started
    result = json.loads(body)
    assert status == 200
    assert result["state"] == "BLOCKED"
    assert elapsed < 2.5
    assert "deadline" in result["failure_reason"]
    app.close()


@pytest.mark.parametrize("bind", ["0.0.0.0", "::", "::0", "0:0:0:0:0:0:0:0", "", "*", "0"])
def test_public_bind_requires_explicit_override(bind):
    with pytest.raises(ValueError):
        WorkerConfig(
            worker_id="worker-test",
            signing_key=SECRET,
            key_id="worker-test",
            image_digest=IMAGE,
            bind=bind,
        )


def test_large_read_result_is_not_mistaken_for_a_deadline(tmp_path):
    content = "x" * 200_000
    files = [{"path": "large.txt", "content": content}]
    payload = _request(files=files, operations=[{"kind": "read", "target": "large.txt"}])
    payload["limits"]["max_output_bytes"] = 1_000_000
    payload["limits"]["timeout_seconds"] = 5
    app = _app(tmp_path)
    status, _, body = _post(app, payload)
    result = json.loads(body)
    assert status == 200
    assert result["state"] == "COMPLETED"
    assert len(result["observations"][0]["content"]) == len(content)
    app.close()


def test_worker_failure_does_not_leak_host_paths(tmp_path):
    app = _app(tmp_path)

    class LeakyWorkspace:
        @classmethod
        def materialize(cls, files, *, work_root=None):
            raise PermissionError("cannot read '/srv/secret-worker-root/app.py'")

    app._workspace_factory = LeakyWorkspace.materialize
    status, _, body = _post(app, _request(operations=[{"kind": "read", "target": "README.md"}]))
    result = json.loads(body)
    assert status == 200
    assert result["state"] == "BLOCKED"
    assert "/srv/secret-worker-root" not in body.decode("utf-8")
    assert "worker operation failed" in result["failure_reason"]
    app.close()
