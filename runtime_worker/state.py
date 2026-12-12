"""Durable worker-local replay and idempotency state.

The worker is not a canonical store. This database only remembers recently
consumed nonces and recently completed request results so replay protection and
idempotency survive a worker restart. It is bounded by TTL and lives under the
worker's own work root.
"""
from __future__ import annotations

import os
import sqlite3
import threading
import time
from pathlib import Path

from .protocol import ProtocolError


class WorkerState:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._memory = str(path) == ":memory:"
        self._lock = threading.Lock()
        if not self._memory:
            parent = self.path.parent
            if parent.is_symlink():
                raise PermissionError("worker state directory must not be a symlink")
            created_parent = not parent.exists()
            parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            parent_stat = parent.stat()
            if parent_stat.st_mode & 0o022:
                raise PermissionError("worker state directory must not be group or world writable")
            if created_parent:
                try:
                    os.chmod(parent, 0o700)
                except OSError:
                    pass
            flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_CLOEXEC", 0)
            flags |= getattr(os, "O_NOFOLLOW", 0)
            fd = os.open(self.path, flags, 0o600)
            try:
                os.fchmod(fd, 0o600)
            finally:
                os.close(fd)
        self._conn = sqlite3.connect(
            ":memory:" if self._memory else str(self.path),
            check_same_thread=False,
            timeout=5.0,
        )
        self._conn.execute("PRAGMA synchronous=FULL")
        self._conn.execute("PRAGMA busy_timeout=5000")
        with self._conn:
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS nonces ("
                "nonce TEXT PRIMARY KEY, request_id TEXT NOT NULL, expires_at REAL NOT NULL)"
            )
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS requests ("
                "request_id TEXT PRIMARY KEY, body_digest TEXT NOT NULL, "
                "result BLOB, expires_at REAL NOT NULL)"
            )
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS health_probe ("
                "id INTEGER PRIMARY KEY CHECK (id = 1), touched REAL NOT NULL)"
            )

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def health(self) -> bool:
        try:
            with self._lock:
                with self._conn:
                    self._conn.execute(
                        "INSERT OR REPLACE INTO health_probe (id, touched) VALUES (1, ?)",
                        (time.time(),),
                    )
            return True
        except Exception:
            return False

    def _cleanup(self, now: float) -> None:
        self._conn.execute("DELETE FROM nonces WHERE expires_at <= ?", (now,))
        self._conn.execute("DELETE FROM requests WHERE expires_at <= ?", (now,))

    def reserve(
        self,
        *,
        request_id: str,
        nonce: str,
        body_digest: str,
        nonce_expires_at: float,
        idempotency_expires_at: float,
    ) -> bytes | None:
        """Reserve a request or return its cached result.

        A nonce is inserted before execution, in the same transaction as the
        in-progress request row. A crash therefore leaves a durable in-progress
        record rather than reopening the replay window.
        """
        now = time.time()
        with self._lock:
            with self._conn:
                self._cleanup(now)
                row = self._conn.execute(
                    "SELECT body_digest, result FROM requests WHERE request_id = ?",
                    (request_id,),
                ).fetchone()
                if row is not None:
                    stored_digest, result = row
                    if stored_digest != body_digest:
                        raise ProtocolError(
                            "request_id was reused with a different request body",
                            code="request_id_conflict",
                            status=409,
                        )
                    if result is not None:
                        return bytes(result)
                    raise ProtocolError(
                        "request_id is already in progress",
                        code="request_in_progress",
                        status=409,
                    )
                if self._conn.execute(
                    "SELECT 1 FROM nonces WHERE nonce = ?", (nonce,)
                ).fetchone():
                    raise ProtocolError(
                        "nonce has already been used",
                        code="replayed_nonce",
                        status=409,
                    )
                self._conn.execute(
                    "INSERT INTO nonces (nonce, request_id, expires_at) VALUES (?, ?, ?)",
                    (nonce, request_id, nonce_expires_at),
                )
                self._conn.execute(
                    "INSERT INTO requests (request_id, body_digest, result, expires_at) "
                    "VALUES (?, ?, NULL, ?)",
                    (request_id, body_digest, idempotency_expires_at),
                )
        return None

    def store_result(self, request_id: str, result: bytes) -> None:
        with self._lock:
            with self._conn:
                cursor = self._conn.execute(
                    "UPDATE requests SET result = ? WHERE request_id = ?",
                    (sqlite3.Binary(result), request_id),
                )
                if cursor.rowcount != 1:
                    raise ProtocolError(
                        "request state is missing",
                        code="state_error",
                        status=500,
                    )


__all__ = ["WorkerState"]
