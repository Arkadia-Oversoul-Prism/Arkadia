from __future__ import annotations

import os
import sqlite3
import stat
import time

import pytest

from runtime_worker.protocol import ProtocolError
from runtime_worker.state import WorkerState


def _reserve(state: WorkerState, *, request_id="REQ-1", nonce="nonce-0123456789abcdef", body="sha256:" + "a" * 64):
    now = time.time()
    return state.reserve(
        request_id=request_id,
        nonce=nonce,
        body_digest=body,
        nonce_expires_at=now + 600,
        idempotency_expires_at=now + 600,
    )


def test_nonce_and_result_survive_reopen(tmp_path):
    path = tmp_path / "state.db"
    first = WorkerState(path)
    assert _reserve(first) is None
    first.store_result("REQ-1", b"cached-result")
    first.close()

    second = WorkerState(path)
    assert _reserve(second) == b"cached-result"
    with pytest.raises(ProtocolError) as caught:
        _reserve(second, request_id="REQ-2")
    assert caught.value.code == "replayed_nonce"
    second.close()


def test_interrupted_request_is_not_reexecuted_after_reopen(tmp_path):
    path = tmp_path / "state.db"
    first = WorkerState(path)
    assert _reserve(first) is None
    first.close()

    second = WorkerState(path)
    with pytest.raises(ProtocolError) as caught:
        _reserve(second)
    assert caught.value.code == "request_in_progress"
    second.close()


def test_request_id_conflict_survives_reopen(tmp_path):
    path = tmp_path / "state.db"
    first = WorkerState(path)
    assert _reserve(first) is None
    first.close()

    second = WorkerState(path)
    with pytest.raises(ProtocolError) as caught:
        _reserve(second, body="sha256:" + "b" * 64)
    assert caught.value.code == "request_id_conflict"
    second.close()


def test_expired_nonce_is_removed(tmp_path):
    path = tmp_path / "state.db"
    first = WorkerState(path)
    now = time.time()
    assert first.reserve(
        request_id="REQ-OLD",
        nonce="nonce-old-0123456789",
        body_digest="sha256:" + "a" * 64,
        nonce_expires_at=now - 1,
        idempotency_expires_at=now - 1,
    ) is None
    first.close()

    second = WorkerState(path)
    assert _reserve(second, nonce="nonce-old-0123456789") is None
    second.close()


def test_state_database_and_parent_are_private(tmp_path):
    path = tmp_path / "state.db"
    state = WorkerState(path)
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(tmp_path.stat().st_mode) == 0o700
    assert state.health() is True
    state.close()


def test_state_does_not_change_an_existing_parent_mode(tmp_path):
    parent = tmp_path / "shared"
    parent.mkdir(mode=0o755)
    os.chmod(parent, 0o755)
    state = WorkerState(parent / "state.db")
    assert stat.S_IMODE(parent.stat().st_mode) == 0o755
    assert stat.S_IMODE((parent / "state.db").stat().st_mode) == 0o600
    state.close()


def test_state_refuses_a_symlinked_database_file(tmp_path):
    target = tmp_path / "victim"
    target.write_text("do not touch")
    link = tmp_path / "state.db"
    link.symlink_to(target)
    with pytest.raises(OSError):
        WorkerState(link)
    assert target.read_text() == "do not touch"


def test_state_refuses_a_group_or_world_writable_parent(tmp_path):
    parent = tmp_path / "shared"
    parent.mkdir()
    os.chmod(parent, 0o777)
    with pytest.raises(PermissionError):
        WorkerState(parent / "state.db")


def test_health_performs_a_real_write(tmp_path):
    state = WorkerState(tmp_path / "state.db")
    assert state.health() is True
    state.close()
    with sqlite3.connect(tmp_path / "state.db") as conn:
        assert conn.execute("SELECT COUNT(*) FROM health_probe").fetchone()[0] == 1
