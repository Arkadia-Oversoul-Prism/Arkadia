"""A Knowledge OS session that the server closed must be replaced, not reused.

`knowledge.db` caches one connection per thread in `_local.conn`. PostgreSQL
sessions do not live forever: a managed pooler (Neon) closes idle ones, and a
server restart or failover closes all of them. psycopg marks such a handle
`closed`/`broken`, and every later statement raises

    OperationalError: the connection is closed

The cache used to hand that dead handle out for the life of the worker thread,
so one closed session disabled every Knowledge-backed read — which is exactly
what the deployed ``GET /api/knowledge/graph/health`` reported as
``{"overall": "error", "error": "the connection is closed"}`` while
``/api/knowledge/graph``, ``/notes`` and ``/timeline`` returned 500.

These tests pin the repair at three levels: the cache contract (no database),
the retry boundary (a stub that loses the session mid-statement), and — behind
``ARKADIA_TEST_POSTGRES_URL`` — a real PostgreSQL session killed with
``pg_terminate_backend``, with a negative control that restores the defect.
"""
from __future__ import annotations

import os

import pytest

from knowledge import db as kdb
from persistence.durable import PgConnection


class _FakeHandle:
    """Stands in for a psycopg connection with an observable liveness flag."""

    def __init__(self, closed: bool = False, broken: bool = False) -> None:
        self.closed = closed
        self.broken = broken
        self.rows = [{"ok": 1}]
        self.statements: list[str] = []
        self.close_called = False
        self.fail_next: str | None = None

    def execute(self, sql, params=()):  # noqa: ANN001, ANN201
        self.statements.append(sql)
        if self.fail_next:
            message, self.fail_next = self.fail_next, None
            raise RuntimeError(message)
        return self

    def fetchall(self):
        return list(self.rows)

    @property
    def description(self):
        return [("ok",)]

    def commit(self) -> None:
        pass

    def close(self) -> None:
        self.close_called = True
        self.closed = True


@pytest.fixture()
def knowledge_slot(monkeypatch):
    """Isolate the thread-local connection slot around a test.

    ``DATABASE_URL`` is set so the store takes its PostgreSQL path; the tests
    replace ``_postgres_connection`` with a fake, so nothing dials out.
    """
    monkeypatch.setenv("DATABASE_URL", "postgresql://unused/unused")
    previous = getattr(kdb._local, "conn", None)
    kdb._local.conn = None
    yield kdb._local
    kdb._local.conn = None
    if previous is not None:
        try:
            previous.close()
        except Exception:
            pass


def test_a_closed_session_is_not_handed_out_again(knowledge_slot, monkeypatch):
    dead = _FakeHandle(closed=True)
    knowledge_slot.conn = dead
    fresh = _FakeHandle()

    calls: list[int] = []

    def _connect():
        calls.append(1)
        return fresh

    monkeypatch.setattr(kdb, "_postgres_connection", _connect)

    assert kdb.get_connection() is fresh
    assert len(calls) == 1
    assert knowledge_slot.conn is fresh


def test_a_broken_session_is_not_handed_out_again(knowledge_slot, monkeypatch):
    broken = _FakeHandle(broken=True)
    knowledge_slot.conn = broken
    fresh = _FakeHandle()
    monkeypatch.setattr(kdb, "_postgres_connection", lambda: fresh)

    assert kdb.get_connection() is fresh


def test_a_healthy_session_is_reused(knowledge_slot, monkeypatch):
    """Negative control: the check must not reconnect on every call."""
    healthy = _FakeHandle()
    knowledge_slot.conn = healthy
    monkeypatch.setattr(
        kdb, "_postgres_connection", lambda: pytest.fail("reconnected a live session")
    )

    assert kdb.get_connection() is healthy
    assert kdb.get_connection() is healthy


def test_execute_retries_once_when_the_session_is_lost_mid_statement(
    knowledge_slot, monkeypatch
):
    dead = _FakeHandle()
    dead.fail_next = "the connection is closed"
    fresh = _FakeHandle()
    knowledge_slot.conn = dead
    monkeypatch.setattr(kdb, "_postgres_connection", lambda: fresh)

    assert kdb.execute("SELECT 1") == [{"ok": 1}]
    assert fresh.statements == ["SELECT 1"]


def test_execute_does_not_retry_an_ordinary_statement_error(knowledge_slot, monkeypatch):
    handle = _FakeHandle()
    handle.fail_next = "column \"nope\" does not exist"
    knowledge_slot.conn = handle
    monkeypatch.setattr(
        kdb, "_postgres_connection", lambda: pytest.fail("reconnected for a SQL error")
    )

    with pytest.raises(RuntimeError, match="does not exist"):
        kdb.execute("SELECT nope FROM notes")


def test_execute_does_not_retry_when_the_commit_fails(knowledge_slot, monkeypatch):
    """A lost COMMIT has an unknown outcome, so it must not be replayed."""
    handle = _FakeHandle()
    knowledge_slot.conn = handle
    monkeypatch.setattr(kdb, "_postgres_connection", lambda: pytest.fail("retried a write"))

    def _commit():
        raise RuntimeError("the connection is lost")

    handle.commit = _commit  # type: ignore[method-assign]

    with pytest.raises(RuntimeError, match="connection is lost"):
        kdb.execute("INSERT INTO notes (uuid) VALUES ('x')")


def test_the_postgres_adapter_reports_session_liveness():
    live = _FakeHandle()
    assert PgConnection(live).closed is False
    assert PgConnection(live).broken is False
    assert PgConnection(_FakeHandle(closed=True)).closed is True
    assert PgConnection(_FakeHandle(broken=True)).broken is True


def test_discarding_a_dead_session_does_not_raise(knowledge_slot):
    knowledge_slot.conn = _FakeHandle(closed=True)
    kdb._discard_connection()
    assert knowledge_slot.conn is None


# ─────────────────────────────────────────────────────────────────────────────
# Integration: a real session, killed server-side
# ─────────────────────────────────────────────────────────────────────────────

requires_postgres = pytest.mark.skipif(
    not os.environ.get("ARKADIA_TEST_POSTGRES_URL"),
    reason="ARKADIA_TEST_POSTGRES_URL is not set",
)


@pytest.fixture()
def postgres_knowledge(monkeypatch, knowledge_slot):
    monkeypatch.setenv("DATABASE_URL", os.environ["ARKADIA_TEST_POSTGRES_URL"])
    monkeypatch.setenv("ARKADIA_DB_PATH", "/tmp/knowledge-connection-recovery.db")
    yield kdb
    knowledge_slot.conn = None


def _kill_own_session(conn) -> None:
    raw = conn._conn
    try:
        raw.execute("SELECT pg_terminate_backend(pg_backend_pid())")
        raw.commit()
    except Exception:
        pass


@requires_postgres
def test_a_session_killed_by_the_server_is_replaced_on_the_next_query(postgres_knowledge):
    conn = postgres_knowledge.get_connection()
    assert postgres_knowledge.execute("SELECT 1 AS n")[0]["n"] == 1

    _kill_own_session(conn)
    assert conn.closed or conn.broken, "the simulation did not actually kill the session"

    # The repaired cache replaces the dead handle instead of raising forever.
    assert postgres_knowledge.execute("SELECT 1 AS n")[0]["n"] == 1
    assert postgres_knowledge.execute("SELECT current_schema() AS s")[0]["s"] == "knowledge_os"


@requires_postgres
def test_negative_control_without_the_repair_the_query_fails(postgres_knowledge, monkeypatch):
    """Disable both halves of the repair and the production failure returns."""
    conn = postgres_knowledge.get_connection()
    postgres_knowledge.execute("SELECT 1 AS n")
    _kill_own_session(conn)

    monkeypatch.setattr(kdb, "_connection_is_dead", lambda _conn: False)
    monkeypatch.setattr(kdb, "_looks_like_connection_loss", lambda _exc: False)

    with pytest.raises(Exception, match="closed|lost"):
        postgres_knowledge.execute("SELECT 1 AS n")
