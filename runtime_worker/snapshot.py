"""Disposable snapshot materialization and bounded READ/LIST inspection.

READ/LIST are host-side reads on the dedicated worker VM. They are *not*
containerized operations; the worker VM and the disposable snapshot are the
isolation boundary. The pinned container runtime remains the boundary for
operation classes that execute code (``test``/``run``), which worker v1 does
not enable.
"""
from __future__ import annotations

import os
import shutil
import tempfile
import time
from pathlib import Path
from typing import Any

from .protocol import (
    MAX_FILE_BYTES,
    ProtocolError,
    SKIPPED_SNAPSHOT_NAMES,
    safe_relative_path,
    sha256_hex,
    snapshot_digest,
)


class SnapshotError(RuntimeError):
    """A bounded snapshot operation failed without inventing a result."""


class SnapshotWorkspace:
    """A fresh temporary directory containing only the signed snapshot files."""

    def __init__(self, root: Path):
        self.root = root

    @classmethod
    def materialize(
        cls,
        files: list[dict[str, str]],
        *,
        work_root: str | Path | None = None,
    ) -> "SnapshotWorkspace":
        root = Path(tempfile.mkdtemp(prefix="arkadia-worker-", dir=work_root)).resolve()
        os.chmod(root, 0o700)
        try:
            for item in files:
                rel = safe_relative_path(item["path"])
                destination = (root / rel).resolve()
                if not destination.is_relative_to(root):
                    raise SnapshotError(f"snapshot path escapes the workspace: {rel}")
                destination.parent.mkdir(parents=True, exist_ok=True)
                flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
                if hasattr(os, "O_NOFOLLOW"):
                    flags |= os.O_NOFOLLOW
                fd = os.open(destination, flags, 0o600)
                with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
                    handle.write(item["content"])
            return cls(root)
        except Exception:
            shutil.rmtree(root, ignore_errors=True)
            raise

    def cleanup(self) -> None:
        shutil.rmtree(self.root, ignore_errors=True)

    def _resolve(self, rel: str) -> Path:
        candidate = (self.root / rel).resolve()
        if not candidate.is_relative_to(self.root):
            raise SnapshotError(f"path escapes the snapshot: {rel}")
        return candidate

    def read(self, target: str) -> dict[str, Any]:
        rel = safe_relative_path(target)
        path = self._resolve(rel)
        if not path.is_file():
            raise SnapshotError(f"not a file: {rel}")
        size = path.stat().st_size
        if size > MAX_FILE_BYTES:
            raise SnapshotError(f"file exceeds the bounded snapshot limit: {rel}")
        content = path.read_text(encoding="utf-8", errors="replace")
        return {
            "kind": "read",
            "target": rel,
            "ok": True,
            "content": content,
            "bytes": len(content.encode("utf-8")),
            "sha256": sha256_hex(content),
        }

    def list(self, target: str = ".") -> dict[str, Any]:
        rel = safe_relative_path(target, allow_root=True)
        path = self._resolve(rel)
        if not path.is_dir():
            raise SnapshotError(f"not a directory: {rel}")
        entries: list[dict[str, Any]] = []
        for child in sorted(path.iterdir(), key=lambda item: item.name):
            if child.name in SKIPPED_SNAPSHOT_NAMES:
                continue
            entries.append(
                {
                    "name": child.name,
                    "path": str(child.relative_to(self.root)),
                    "kind": "dir" if child.is_dir() else "file",
                }
            )
        return {"kind": "list", "target": rel, "ok": True, "entries": entries}

    def materialized_digest(self, files: list[dict[str, str]]) -> str:
        """Digest the content actually present on disk, in manifest order."""
        material = []
        for item in files:
            relative = safe_relative_path(item["path"])
            material.append({"path": relative, "content": self.read(relative)["content"]})
        return snapshot_digest(material)

    def observe(self, operations: list[dict[str, str]], *, deadline: float | None = None) -> list[dict[str, Any]]:
        observations: list[dict[str, Any]] = []
        for operation in operations:
            if deadline is not None and time.monotonic() > deadline:
                observations.append(
                    {
                        "kind": operation["kind"],
                        "target": operation["target"],
                        "ok": False,
                        "error": "execution deadline exceeded",
                    }
                )
                continue
            try:
                if operation["kind"] == "read":
                    observations.append(self.read(operation["target"]))
                elif operation["kind"] == "list":
                    observations.append(self.list(operation["target"]))
                else:  # validate_operations already refuses this
                    raise ProtocolError(f"operation '{operation['kind']}' is not permitted")
            except (SnapshotError, ProtocolError, OSError) as exc:
                if isinstance(exc, OSError) and not isinstance(exc, SnapshotError):
                    error = f"{type(exc).__name__}: operation failed"
                else:
                    error = str(exc)[:400]
                observations.append(
                    {
                        "kind": operation["kind"],
                        "target": operation["target"],
                        "ok": False,
                        "error": error,
                    }
                )
        return observations


__all__ = ["SnapshotError", "SnapshotWorkspace"]
