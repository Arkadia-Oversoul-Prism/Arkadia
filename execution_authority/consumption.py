"""Durable, atomic single-use consumption of envelope nonces.

`jti` is a primary key, so the database — not application logic — decides which
concurrent verifier wins. A row is reserved before the effect and confirmed
after it; a crash between the two leaves `pending` for reconciliation rather
than silently re-applying or silently dropping the work.
"""
from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

STATE_PENDING = "pending"
STATE_APPLIED = "applied"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS consumed (
    jti TEXT PRIMARY KEY,
    kid TEXT NOT NULL,
    iss TEXT NOT NULL,
    op TEXT NOT NULL,
    res_type TEXT NOT NULL,
    res_id TEXT NOT NULL,
    tenant TEXT NOT NULL,
    env TEXT NOT NULL,
    body_sha256 TEXT NOT NULL,
    state TEXT NOT NULL,
    reserved_at REAL NOT NULL,
    applied_at REAL,
    outcome_hash TEXT
);
CREATE INDEX IF NOT EXISTS idx_consumed_kid ON consumed(kid);
CREATE INDEX IF NOT EXISTS idx_consumed_state ON consumed(state);
"""


class StoreUnavailable(RuntimeError):
    """The consumption store could not be used; the caller must refuse."""


class AlreadyConsumed(RuntimeError):
    """This `jti` has been presented before — a replay, or a client retry."""


@dataclass(frozen=True)
class Reservation:
    jti: str
    state: str


class ConsumptionStore:
    def __init__(self, path: str | Path) -> None:
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        try:
            with self._connect() as conn:
                conn.executescript(_SCHEMA)
        except sqlite3.Error as exc:
            raise StoreUnavailable(f"cannot initialise store: {exc}") from exc

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=5.0, isolation_level=None)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        return conn

    def reserve(self, *, jti: str, kid: str, iss: str, op: str, res_type: str, res_id: str,
                tenant: str, env: str, body_sha256: str) -> Reservation:
        try:
            conn = self._connect()
            try:
                conn.execute(
                    "INSERT INTO consumed (jti, kid, iss, op, res_type, res_id, tenant, env, "
                    "body_sha256, state, reserved_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (jti, kid, iss, op, res_type, res_id, tenant, env, body_sha256, STATE_PENDING, time.time()),
                )
            finally:
                conn.close()
        except sqlite3.IntegrityError as exc:
            raise AlreadyConsumed(jti) from exc
        except sqlite3.Error as exc:
            raise StoreUnavailable(f"cannot reserve nonce: {exc}") from exc
        return Reservation(jti=jti, state=STATE_PENDING)

    def confirm(self, jti: str, outcome_hash: str) -> None:
        try:
            conn = self._connect()
            try:
                cursor = conn.execute(
                    "UPDATE consumed SET state=?, applied_at=?, outcome_hash=? "
                    "WHERE jti=? AND state=?",
                    (STATE_APPLIED, time.time(), outcome_hash, jti, STATE_PENDING),
                )
                if cursor.rowcount != 1:
                    raise StoreUnavailable(f"reservation {jti} was not pending")
            finally:
                conn.close()
        except sqlite3.Error as exc:
            raise StoreUnavailable(f"cannot confirm nonce: {exc}") from exc

    def get(self, jti: str) -> dict | None:
        conn = self._connect()
        try:
            conn.row_factory = sqlite3.Row
            row = conn.execute("SELECT * FROM consumed WHERE jti=?", (jti,)).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    def pending(self) -> list[dict]:
        conn = self._connect()
        try:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM consumed WHERE state=? ORDER BY reserved_at", (STATE_PENDING,)
            ).fetchall()
            return [dict(row) for row in rows]
        finally:
            conn.close()
