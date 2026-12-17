"""PostgreSQL backend for the Engineering Lab store.

The Lab store was written against SQLite. ``DATABASE_URL`` now selects
PostgreSQL for the canonical corpus, so this module gives the same store a
durable backend without forking its query layer: the store keeps emitting
SQLite ``?`` placeholders and this adapter rewrites them to ``%s``, exactly as
``solspire/project_db.py`` does for the project corpus.

SQLite stays the local-development fallback. Nothing here deletes, truncates or
rewrites an existing row at connect time — schema materialization is additive
(``CREATE TABLE IF NOT EXISTS`` / ``ADD COLUMN IF NOT EXISTS``).
"""
from __future__ import annotations

import os
import re
import threading
from contextlib import contextmanager
from typing import Any, Iterator

_lock = threading.Lock()
_ready = False


class CursorAdapter:
    """The small DB-API surface the store uses, over a psycopg cursor."""

    def __init__(self, cursor: Any):
        self._cursor = cursor

    @property
    def rowcount(self) -> int:
        return self._cursor.rowcount

    def fetchone(self) -> Any:
        return self._cursor.fetchone()

    def fetchall(self) -> Any:
        return self._cursor.fetchall()

    def __iter__(self) -> Any:
        return iter(self._cursor)


class ConnectionAdapter:
    """Translate the store's qmark SQL to psycopg's named placeholder."""

    def __init__(self, conn: Any):
        self._conn = conn

    def execute(self, sql: str, params: tuple = ()) -> CursorAdapter:
        return CursorAdapter(self._conn.execute(sql.replace("?", "%s"), params))

    def commit(self) -> None:
        self._conn.commit()

    def rollback(self) -> None:
        self._conn.rollback()

    def close(self) -> None:
        self._conn.close()


#: Postgres rendering of the Lab schema. Column names, nullability, defaults
#: and indexes mirror ``store.py``'s SQLite script; ``REAL`` becomes
#: ``DOUBLE PRECISION`` because that is the type the SQLite affinity maps to.
#: ``tests/test_lab_store_postgres_backend.py`` asserts the two table sets are
#: equal, so a table added to one dialect and not the other fails CI.
SCHEMA_STATEMENTS: tuple[str, ...] = (
    """CREATE TABLE IF NOT EXISTS el_agents (
        agent_id TEXT PRIMARY KEY,
        subject_ref TEXT NOT NULL,
        role TEXT NOT NULL,
        payload TEXT NOT NULL,
        created_at TEXT NOT NULL
    )""",
    "CREATE INDEX IF NOT EXISTS idx_el_agents_subject ON el_agents (subject_ref)",
    """CREATE TABLE IF NOT EXISTS el_sessions (
        session_id TEXT PRIMARY KEY,
        subject_ref TEXT NOT NULL,
        workspace_ref TEXT NOT NULL,
        agent_id TEXT NOT NULL,
        state TEXT NOT NULL,
        objective TEXT NOT NULL DEFAULT '',
        repository_ref TEXT,
        project_ref TEXT,
        authorization_ref TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )""",
    "CREATE INDEX IF NOT EXISTS idx_el_sessions_subject ON el_sessions (subject_ref, updated_at)",
    """CREATE TABLE IF NOT EXISTS el_runs (
        run_id TEXT PRIMARY KEY,
        session_id TEXT NOT NULL,
        subject_ref TEXT NOT NULL,
        agent_id TEXT NOT NULL,
        state TEXT NOT NULL,
        result_state TEXT,
        idempotency_key TEXT,
        payload TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )""",
    "CREATE INDEX IF NOT EXISTS idx_el_runs_session ON el_runs (session_id)",
    """CREATE TABLE IF NOT EXISTS el_events (
        event_id TEXT PRIMARY KEY,
        session_id TEXT NOT NULL,
        subject_ref TEXT NOT NULL,
        run_id TEXT,
        event_type TEXT NOT NULL,
        sequence INTEGER NOT NULL,
        payload TEXT NOT NULL,
        timestamp_utc TEXT NOT NULL
    )""",
    "CREATE INDEX IF NOT EXISTS idx_el_events_session ON el_events (session_id, sequence)",
    """CREATE TABLE IF NOT EXISTS el_artifacts (
        artifact_id TEXT PRIMARY KEY,
        subject_ref TEXT NOT NULL,
        session_id TEXT NOT NULL,
        run_id TEXT,
        kind TEXT NOT NULL,
        title TEXT NOT NULL,
        payload TEXT NOT NULL,
        created_at TEXT NOT NULL
    )""",
    "CREATE INDEX IF NOT EXISTS idx_el_artifacts_session ON el_artifacts (session_id)",
    """CREATE TABLE IF NOT EXISTS el_evidence (
        evidence_id TEXT PRIMARY KEY,
        subject_ref TEXT NOT NULL,
        workspace_ref TEXT NOT NULL,
        run_ref TEXT NOT NULL,
        state TEXT NOT NULL,
        summary TEXT NOT NULL,
        payload TEXT NOT NULL,
        timestamp_utc TEXT NOT NULL
    )""",
    "CREATE INDEX IF NOT EXISTS idx_el_evidence_run ON el_evidence (run_ref)",
    """CREATE TABLE IF NOT EXISTS el_automations (
        automation_id TEXT PRIMARY KEY,
        subject_ref TEXT NOT NULL,
        name TEXT NOT NULL,
        state TEXT NOT NULL,
        payload TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )""",
    "CREATE INDEX IF NOT EXISTS idx_el_automations_subject ON el_automations (subject_ref)",
    """CREATE TABLE IF NOT EXISTS el_automation_runs (
        automation_run_id TEXT PRIMARY KEY,
        automation_id TEXT NOT NULL,
        subject_ref TEXT NOT NULL,
        state TEXT NOT NULL,
        session_id TEXT,
        payload TEXT NOT NULL,
        created_at TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS el_authorizations (
        authorization_id TEXT PRIMARY KEY,
        subject_ref TEXT NOT NULL,
        scope_ref TEXT NOT NULL,
        payload TEXT NOT NULL,
        created_at TEXT NOT NULL
    )""",
    "CREATE INDEX IF NOT EXISTS idx_el_authorizations_scope ON el_authorizations (scope_ref)",
    """CREATE TABLE IF NOT EXISTS el_pr_review_jobs (
        job_id TEXT PRIMARY KEY,
        subject_ref TEXT NOT NULL,
        idempotency_key TEXT NOT NULL UNIQUE,
        repository_ref TEXT NOT NULL,
        pr_number INTEGER NOT NULL,
        base_sha TEXT,
        head_sha TEXT NOT NULL,
        action TEXT NOT NULL,
        state TEXT NOT NULL,
        attempts INTEGER NOT NULL DEFAULT 0,
        payload TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )""",
    "CREATE INDEX IF NOT EXISTS idx_el_pr_review_jobs_subject ON el_pr_review_jobs (subject_ref, updated_at)",
    """CREATE TABLE IF NOT EXISTS el_pr_review_deliveries (
        delivery_id TEXT PRIMARY KEY,
        installation_id INTEGER,
        repository_ref TEXT,
        payload_digest TEXT NOT NULL,
        state TEXT NOT NULL,
        first_seen_epoch DOUBLE PRECISION NOT NULL,
        first_seen_at TEXT NOT NULL
    )""",
)


def table_names() -> tuple[str, ...]:
    """Every Lab table, derived from the DDL so it cannot drift from the schema."""
    return tuple(
        re.findall(
            r"CREATE TABLE IF NOT EXISTS (\w+)", "\n".join(SCHEMA_STATEMENTS)
        )
    )


#: Additive migrations for databases created by an earlier revision. PostgreSQL
#: supports ``ADD COLUMN IF NOT EXISTS``, so these are idempotent. They run before
#: ``POST_MIGRATION_STATEMENTS`` because an index over a column that does not yet
#: exist fails.
ADDITIVE_COLUMNS: tuple[str, ...] = (
    "ALTER TABLE el_sessions ADD COLUMN IF NOT EXISTS project_ref TEXT",
    "ALTER TABLE el_runs ADD COLUMN IF NOT EXISTS idempotency_key TEXT",
)

#: Statements that depend on an additive column existing.
POST_MIGRATION_STATEMENTS: tuple[str, ...] = (
    # Partial unique: a mission identifier maps to at most one run per subject,
    # while legacy runs (NULL) never collide with each other.
    """CREATE UNIQUE INDEX IF NOT EXISTS idx_el_runs_idempotency
        ON el_runs (subject_ref, idempotency_key)
        WHERE idempotency_key IS NOT NULL""",
)


def _ensure_schema(raw: Any) -> None:
    """Materialize the Lab schema once per process.

    The DDL is committed before the flag is set, so a later failed transaction
    cannot roll the schema back while ``_ready`` still claims it exists.
    """
    global _ready
    if _ready:
        return
    with _lock:
        if _ready:
            return
        for statement in SCHEMA_STATEMENTS:
            raw.execute(statement)
        for statement in ADDITIVE_COLUMNS:
            raw.execute(statement)
        for statement in POST_MIGRATION_STATEMENTS:
            raw.execute(statement)
        raw.commit()
        _ready = True


@contextmanager
def connect() -> Iterator[ConnectionAdapter]:
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        raise RuntimeError("DATABASE_URL is not configured")
    try:
        import psycopg
        from psycopg.rows import dict_row
    except ImportError as exc:  # pragma: no cover - dependency guard
        raise RuntimeError("psycopg is required when DATABASE_URL is configured") from exc
    with psycopg.connect(url, row_factory=dict_row) as raw:
        _ensure_schema(raw)
        yield ConnectionAdapter(raw)


def reset_schema_cache() -> None:
    """Forget that the schema was materialized. Test seam only."""
    global _ready
    with _lock:
        _ready = False
