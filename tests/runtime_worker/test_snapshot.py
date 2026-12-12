from __future__ import annotations

import os
import time

import pytest

from runtime_worker.snapshot import SnapshotError, SnapshotWorkspace


def test_materialize_read_list_and_cleanup(tmp_path):
    workspace = SnapshotWorkspace.materialize(
        [
            {"path": "README.md", "content": "hello"},
            {"path": "src/app.py", "content": "print('ok')\n"},
        ],
        work_root=tmp_path,
    )
    try:
        assert workspace.read("README.md")["content"] == "hello"
        assert [item["name"] for item in workspace.list("src")["entries"]] == ["app.py"]
        assert workspace.list(".")["entries"][0]["name"] == "README.md"
    finally:
        workspace.cleanup()
    assert list(tmp_path.iterdir()) == []


def test_symlink_escape_is_refused(tmp_path):
    workspace = SnapshotWorkspace.materialize([{"path": "README.md", "content": "hello"}], work_root=tmp_path)
    try:
        link = workspace.root / "escape"
        os.symlink("/etc/passwd", link)
        with pytest.raises(SnapshotError):
            workspace.read("escape")
    finally:
        workspace.cleanup()


def test_materialize_cleans_up_on_failure(tmp_path):
    with pytest.raises(Exception):
        SnapshotWorkspace.materialize(
            [{"path": "ok.txt", "content": "ok"}, {"path": "bad/../../escape.txt", "content": "x"}],
            work_root=tmp_path,
        )
    assert list(tmp_path.iterdir()) == []


def test_deadline_marks_remaining_operations_blocked(tmp_path):
    workspace = SnapshotWorkspace.materialize([{"path": "README.md", "content": "hello"}], work_root=tmp_path)
    try:
        observations = workspace.observe(
            [{"kind": "read", "target": "README.md"}],
            deadline=time.monotonic() - 1,
        )
        assert observations[0]["ok"] is False
        assert "deadline" in observations[0]["error"]
    finally:
        workspace.cleanup()
