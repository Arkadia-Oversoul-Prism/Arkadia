"""Append-only, hash-chained audit records.

Every verification attempt is recorded, including refusals. `prev`/`hash` make
deletion or edits detectable; they are evidence of sequence, not of truth — an
attacker with write access can rewrite the whole chain, so the log must also be
shipped off-box in any real deployment.
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from pathlib import Path
from typing import Any

from .canonical import canonical_json


class AuditUnavailable(RuntimeError):
    """The audit log could not be written; the caller must refuse the mutation."""


class AuditChain:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def _head(self) -> str:
        if not self.path.exists():
            return "genesis"
        last = ""
        with self.path.open("r", encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    last = line
        if not last:
            return "genesis"
        try:
            return str(json.loads(last)["hash"])
        except (json.JSONDecodeError, KeyError):
            return "unreadable"

    def append(self, record: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            try:
                entry = {"at": int(time.time() * 1_000_000), **record, "prev": self._head()}
                digest = hashlib.sha256(canonical_json(entry)).hexdigest()
                entry["hash"] = digest
                with self.path.open("a", encoding="utf-8") as handle:
                    handle.write(json.dumps(entry, sort_keys=True) + "\n")
                    handle.flush()
                    os.fsync(handle.fileno())
                return entry
            except OSError as exc:
                raise AuditUnavailable(f"cannot append audit record: {exc}") from exc

    def verify(self) -> tuple[bool, str]:
        """Re-walk the chain; returns (ok, detail)."""
        if not self.path.exists():
            return True, "empty"
        previous = "genesis"
        count = 0
        with self.path.open("r", encoding="utf-8") as handle:
            for number, line in enumerate(handle, 1):
                if not line.strip():
                    continue
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError:
                    return False, f"line {number} is not JSON"
                claimed = entry.pop("hash", None)
                if entry.get("prev") != previous:
                    return False, f"line {number} prev mismatch"
                digest = hashlib.sha256(canonical_json(entry)).hexdigest()
                if digest != claimed:
                    return False, f"line {number} hash mismatch"
                previous = claimed
                count += 1
        return True, f"{count} records"
