"""
Arkadia Knowledge OS — SQLite Database Layer
============================================
Thread-safe per-thread connection pool via threading.local().
Each OS thread gets its own SQLite connection — no shared-state race conditions.
LAW I: One capability. One implementation. One canonical home.
"""

import sqlite3
import threading
import os
from pathlib import Path

from persistence import durable

_DB_PATH = Path(os.environ.get("ARKADIA_DB_PATH", "knowledge/arkadia.db"))
_SCHEMA_PATH = Path(__file__).parent / "schema.sql"

#: PostgreSQL schema owned by the Knowledge OS.
#:
#: Every Arkadia store shares one database (ADR-016). ``projects`` and ``threads``
#: are not unique to this schema: ``solspire.project_db`` owns ``projects`` with a
#: ``TEXT`` id. Materialising ``schema.sql`` into ``public`` therefore collided —
#: ``threads.project_id INTEGER REFERENCES projects(id)`` against ``projects.id
#: TEXT`` is rejected by PostgreSQL, the exception aborted the whole bootstrap,
#: and every Knowledge-backed read (``/api/knowledge/*``, ``/api/commune/threads``,
#: ``/api/canvas``) became a 500. A dedicated schema gives every unqualified name
#: in ``schema.sql`` — and in the Knowledge SQL that runs on this connection — one
#: owner, so two stores can each own a ``projects`` table.
KNOWLEDGE_SCHEMA = "knowledge_os"

# Per-thread connection storage — each thread gets its own connection
_local = threading.local()

#: Additive migrations for databases created before these columns existed.
#: ``CREATE TABLE IF NOT EXISTS`` does not alter an existing table.
_ALTERATIONS: tuple[str, ...] = (
    "ALTER TABLE threads ADD COLUMN user_id TEXT",
    "ALTER TABLE notes ADD COLUMN user_id TEXT",
    "ALTER TABLE projects ADD COLUMN user_id TEXT",
    "ALTER TABLE timeline ADD COLUMN user_id TEXT",
    "CREATE INDEX IF NOT EXISTS idx_notes_user ON notes(user_id)",
    "CREATE INDEX IF NOT EXISTS idx_threads_user ON threads(user_id)",
    "CREATE INDEX IF NOT EXISTS idx_projects_user ON projects(user_id)",
    "CREATE INDEX IF NOT EXISTS idx_timeline_user ON timeline(user_id)",
)


def _connection_is_dead(conn) -> bool:
    """True when a cached handle can no longer carry a query.

    A PostgreSQL connection outlives nothing: the server, the pooler in front of
    it, or a network path can close it at any time (Neon closes idle sessions).
    psycopg marks the handle ``closed``/``broken`` when that happens, and every
    later statement raises ``OperationalError: the connection is closed``. The
    thread-local slot used to be returned as-is, so one closed session disabled
    every Knowledge read for the life of that worker thread.
    """
    return bool(getattr(conn, "closed", False) or getattr(conn, "broken", False))


def _discard_connection() -> None:
    conn = getattr(_local, "conn", None)
    _local.conn = None
    if conn is not None and not _connection_is_dead(conn):
        try:
            conn.close()
        except Exception:
            pass


def get_connection():
    """
    Return the per-thread connection.

    PostgreSQL when ``DATABASE_URL`` is set (the canonical durable backend),
    otherwise the thread-local SQLite connection. Each thread owns its own
    connection in both dialects, so no shared-state race is introduced.

    A cached handle is re-validated on every call: a session the server or its
    pooler has closed is replaced instead of being handed out again.
    """
    cached = getattr(_local, "conn", None)
    if cached is not None and _connection_is_dead(cached):
        _discard_connection()
        cached = None
    if cached is None:
        if durable.postgres_enabled():
            _local.conn = _postgres_connection()
        else:
            _DB_PATH.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(str(_DB_PATH), timeout=30.0, check_same_thread=True)
            conn.row_factory = sqlite3.Row
            # Static ingestion, API requests, and background workers each own a
            # thread-local connection but still contend for SQLite’s single writer.
            # Wait for the writer lock instead of failing after sqlite3’s 5s default.
            conn.execute("PRAGMA busy_timeout=30000")
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA foreign_keys=ON")
            _apply_schema(conn)
            _local.conn = conn
    return _local.conn


def _strip_leading_comments(statement: str) -> str:
    """Drop leading blank/``--`` lines so a statement classifies by its verb.

    ``schema.sql`` annotates seeds with banner comments ("SEED: default
    providers") above the statement, and the whole comment block arrives as part
    of the split chunk. The PostgreSQL translator classifies ``INSERT OR IGNORE``
    from the statement's first token, so the comment has to go first — otherwise
    the seed is emitted untranslated and PostgreSQL rejects ``OR IGNORE``.
    """
    lines = statement.splitlines()
    while lines and (not lines[0].strip() or lines[0].lstrip().startswith("--")):
        lines.pop(0)
    return "\n".join(lines).strip()


#: PostgreSQL advisory-lock key that serialises schema materialisation across
#: processes. Arbitrary but stable; the value spells "ARKDIA".
SCHEMA_ADVISORY_LOCK_KEY = 0x41524B444941

_schema_lock = threading.Lock()
_materialised_for: set[str] = set()


def _postgres_connection():
    """Open one PostgreSQL connection; materialise the schema once per process.

    The schema is materialised into :data:`KNOWLEDGE_SCHEMA`, never into
    ``public``: the shared database already carries other stores' tables, and
    two of their names (``projects``) collide with this schema's own.

    Materialisation used to run on *every* connection. Each pass issues
    ``ALTER TABLE … ADD COLUMN`` and ``CREATE INDEX``, which need ACCESS
    EXCLUSIVE locks, so the API threadpool, the embedding queue and the
    enrichment pass queued behind each other and every new session blocked for
    as long as the queue took — measured as a 90 s first-request hang on
    ``/api/knowledge/graph`` and ``/api/canvas``. Schema state is a property of
    the database, not of a connection, so one successful pass per process per
    database is sufficient. ``pg_advisory_lock`` keeps a second *process*
    starting at the same time from racing the first.
    """
    import psycopg
    from psycopg.rows import dict_row

    from persistence.durable import PgConnection, rewrite_upsert, to_postgres_ddl

    dsn = os.environ["DATABASE_URL"].strip()
    # Autocommit: every statement is its own transaction. This is what keeps a
    # read from parking the session in "idle in transaction" with ACCESS SHARE
    # locks held (see ``execute``), without paying an extra COMMIT round-trip
    # per statement — measured: /api/knowledge/graph 37 ms vs 57 ms.
    raw = psycopg.connect(dsn, row_factory=dict_row, autocommit=True)
    conn = PgConnection(raw)
    _materialise_schema_once(raw, dsn, rewrite_upsert, to_postgres_ddl)
    # Session-scoped and required on every connection: every unqualified name in
    # the Knowledge queries that later run here must resolve to this schema.
    # Committed immediately because ``SET`` is transactional — a later ROLLBACK
    # that ends a read transaction would otherwise revert it.
    raw.execute(f'SET search_path TO "{KNOWLEDGE_SCHEMA}"')
    raw.commit()
    return conn


def _materialise_schema_once(raw, dsn: str, rewrite_upsert, to_postgres_ddl) -> None:
    if dsn in _materialised_for:
        return
    with _schema_lock:
        if dsn in _materialised_for:
            return
        raw.execute(f'CREATE SCHEMA IF NOT EXISTS "{KNOWLEDGE_SCHEMA}"')
        raw.execute(f'SET search_path TO "{KNOWLEDGE_SCHEMA}"')
        raw.execute("SELECT pg_advisory_lock(%s)", (SCHEMA_ADVISORY_LOCK_KEY,))
        try:
            schema = _SCHEMA_PATH.read_text()
            for statement in [s.strip() for s in schema.split(";") if s.strip()]:
                translated = to_postgres_ddl(_strip_leading_comments(statement))
                if translated:
                    # ``schema.sql`` seeds rows with SQLite's ``INSERT OR IGNORE``;
                    # the bootstrap executes through psycopg directly, so it needs
                    # the same rewrite the stores get from ``PgConnection.execute``.
                    raw.execute(rewrite_upsert(translated, {}))
            for alteration in _ALTERATIONS:
                translated = to_postgres_ddl(alteration)
                if translated:
                    raw.execute(translated)
            raw.commit()
        finally:
            raw.execute("SELECT pg_advisory_unlock(%s)", (SCHEMA_ADVISORY_LOCK_KEY,))
            raw.commit()
        _materialised_for.add(dsn)


def _apply_schema(conn: sqlite3.Connection) -> None:
    schema = _SCHEMA_PATH.read_text()
    statements = [s.strip() for s in schema.split(";") if s.strip()]
    for stmt in statements:
        try:
            conn.execute(stmt)
        except sqlite3.OperationalError:
            pass  # e.g. duplicate INSERT OR IGNORE on re-initialise
    for alter in _ALTERATIONS:
        try:
            conn.execute(alter)
        except sqlite3.OperationalError:
            pass  # column/index already present
    conn.commit()


#: Substrings psycopg/psycopg2 and sqlite3 use when the session itself is gone,
#: as opposed to a statement error. A retry is only sound for these: the server
#: discards the session's uncommitted work, so the statement did not take effect.
_CONNECTION_LOSS_MARKERS = (
    "the connection is closed",
    "the connection is lost",
    "connection already closed",
    "server closed the connection",
    "terminating connection",
    "ssl connection has been closed",
)


def _looks_like_connection_loss(exc: BaseException) -> bool:
    message = str(exc).lower()
    return any(marker in message for marker in _CONNECTION_LOSS_MARKERS)


def execute(sql: str, params: tuple = ()) -> list[dict]:
    """
    Execute a query on this thread's connection and return rows as dicts.
    Every statement is committed, including reads, so no session is left
    holding locks between calls.

    A session lost mid-statement is replaced and the statement is retried once.
    The retry is confined to the statement itself — a failure while committing
    propagates, because the server's outcome for that transaction is unknown.
    """
    conn = get_connection()
    try:
        cur = conn.execute(sql, params)
    except Exception as exc:
        if not _looks_like_connection_loss(exc):
            raise
        _discard_connection()
        conn = get_connection()
        cur = conn.execute(sql, params)
    # ``conn.commit()`` is a no-op on the PostgreSQL path (the session is
    # autocommit) and ends the implicit transaction on the SQLite path. Either
    # way no session is left "idle in transaction": such a session keeps ACCESS
    # SHARE locks on everything it read, and those block schema changes and
    # autovacuum — measured as the Knowledge bootstrap's ``ALTER TABLE`` waiting
    # indefinitely behind a parked read session.
    if cur.description:
        rows = cur.fetchall()
        conn.commit()
        # psycopg's dict_row already yields dicts; SQLite yields Row/sequences.
        if rows and isinstance(rows[0], dict):
            return [dict(row) for row in rows]
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, row)) for row in rows]
    conn.commit()
    return []


def execute_one(sql: str, params: tuple = ()) -> dict | None:
    rows = execute(sql, params)
    return rows[0] if rows else None


def last_insert_id() -> int:
    """
    Return the last identifier inserted by THIS thread's connection.
    Safe because each thread owns its own connection.
    """
    conn = get_connection()
    if durable.postgres_enabled():
        # ``lastval()`` is the per-session equivalent of ``last_insert_rowid()``.
        cur = conn.execute("SELECT lastval() AS id")
        row = cur.fetchone()
        return row["id"] if isinstance(row, dict) else row[0]
    cur = conn.execute("SELECT last_insert_rowid()")
    return cur.fetchone()[0]
