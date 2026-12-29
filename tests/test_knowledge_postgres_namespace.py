"""The Knowledge OS owns its PostgreSQL namespace.

Every Arkadia store shares one database (ADR-016), and two of them name a table
``projects``: ``solspire.project_db`` creates it with a ``TEXT`` id, while
``knowledge/schema.sql`` declares ``threads.project_id INTEGER REFERENCES
projects(id)``. Materialised into ``public`` the second store's bootstrap is
rejected by PostgreSQL — and because the exception aborted the loop, the whole
Knowledge OS was absent: ``/api/knowledge/*``, ``/api/commune/threads`` and
``/api/canvas`` all returned 500 in production.

These tests pin the repair at two levels:

* a source-level contract test (no database) that the bootstrap creates and
  enters its own schema *before* emitting any table DDL, with a negative control
  that the detector notices when it does not;
* an integration test, enabled by ``ARKADIA_TEST_POSTGRES_URL``, that replays the
  production precondition and asserts both the collision and its resolution.
"""
from __future__ import annotations

import sys
import types

import pytest

from knowledge import db as kdb
from persistence.durable import to_postgres_ddl


class _RecordingConnection:
    """Minimal psycopg connection that records every statement it is given."""

    def __init__(self) -> None:
        self.statements: list[str] = []
        self.committed = False
        self.closed = False

    def execute(self, sql: str, params=()):  # noqa: ANN001, ANN201
        self.statements.append(sql)
        return None

    def commit(self) -> None:
        self.committed = True

    def close(self) -> None:
        self.closed = True


@pytest.fixture()
def recorded_bootstrap(monkeypatch, tmp_path):
    """Run ``_postgres_connection`` against a fake psycopg and return its SQL."""
    conn = _RecordingConnection()
    fake = types.ModuleType("psycopg")
    fake.connect = lambda *a, **k: conn  # noqa: ARG005
    rows = types.ModuleType("psycopg.rows")
    rows.dict_row = object()
    monkeypatch.setitem(sys.modules, "psycopg", fake)
    monkeypatch.setitem(sys.modules, "psycopg.rows", rows)
    monkeypatch.setenv("DATABASE_URL", "postgresql://unused/unused")
    # Schema materialisation is process-wide state; each test must observe the
    # first-connection behaviour it is asserting.
    monkeypatch.setattr(kdb, "_materialised_for", set())
    kdb._postgres_connection()
    return conn


def _namespace_precedes_ddl(statements: list[str], schema: str) -> bool:
    """True when the schema is created and entered before any table DDL."""
    create_at = enter_at = None
    first_ddl = None
    for index, sql in enumerate(statements):
        upper = sql.upper()
        if create_at is None and upper.startswith("CREATE SCHEMA") and schema in sql:
            create_at = index
        elif enter_at is None and upper.startswith("SET SEARCH_PATH"):
            enter_at = index
        elif first_ddl is None and upper.startswith("CREATE TABLE"):
            first_ddl = index
    if create_at is None or enter_at is None:
        return False
    if first_ddl is None:
        return False
    return create_at < enter_at < first_ddl


def test_bootstrap_creates_and_enters_its_own_schema_before_any_ddl(recorded_bootstrap):
    statements = recorded_bootstrap.statements
    assert _namespace_precedes_ddl(statements, kdb.KNOWLEDGE_SCHEMA)
    assert recorded_bootstrap.committed


def test_detector_flags_a_bootstrap_that_skips_its_namespace(recorded_bootstrap):
    """Negative control: the detector must notice the pre-repair shape.

    Without this, the assertion above would pass on a bootstrap that emitted the
    same SQL in an order that leaves ``public`` unresolved.
    """
    statements = [s for s in recorded_bootstrap.statements if not s.upper().startswith(("CREATE SCHEMA", "SET SEARCH_PATH"))]
    assert statements, "the bootstrap must emit table DDL"
    assert not _namespace_precedes_ddl(statements, kdb.KNOWLEDGE_SCHEMA)


def test_seed_rows_are_translated_for_postgres(recorded_bootstrap):
    """``INSERT OR IGNORE`` must not reach PostgreSQL untranslated."""
    seed = [s for s in recorded_bootstrap.statements if "INSERT" in s.upper()]
    assert seed, "schema.sql seeds the provider registry"
    for statement in seed:
        assert "OR IGNORE" not in statement.upper()
        assert "ON CONFLICT DO NOTHING" in statement.upper()


def test_leading_banner_comments_do_not_hide_the_statement_verb():
    """A ``--`` banner above a seed must not defeat the translation."""
    from persistence.durable import rewrite_upsert

    raw = "-- SEED: default providers\nINSERT OR IGNORE INTO providers (name) VALUES ('gemini')"
    translated = to_postgres_ddl(kdb._strip_leading_comments(raw))
    assert translated is not None
    rewritten = rewrite_upsert(translated, {})
    assert rewritten.upper().startswith("INSERT INTO")
    assert rewritten.upper().endswith("ON CONFLICT DO NOTHING")
    # Negative control: without the strip the translator cannot classify the
    # statement, so the rewrite has nothing to key on and ``OR IGNORE`` survives.
    assert "OR IGNORE" in to_postgres_ddl(raw).upper()


def test_the_two_projects_declarations_really_are_incompatible():
    """One namespace cannot hold both ``projects`` tables.

    Stated as a fact about the two declarations rather than about a run, so it
    needs no database: Knowledge declares ``project_id INTEGER`` referencing
    ``projects(id)``, and SolSpire declares ``projects.id TEXT``.
    """
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    knowledge_schema = (root / "knowledge" / "schema.sql").read_text()
    solspire_schema = (root / "solspire" / "project_db.py").read_text()
    assert "project_id  INTEGER REFERENCES projects(id)" in knowledge_schema
    assert "id TEXT PRIMARY KEY" in solspire_schema


# --------------------------------------------------------------------------- #
# Integration: replay the production precondition against a real PostgreSQL
# --------------------------------------------------------------------------- #

def _test_url() -> str:
    import os

    return os.environ.get("ARKADIA_TEST_POSTGRES_URL", "").strip()


requires_postgres = pytest.mark.skipif(
    not _test_url(),
    reason="set ARKADIA_TEST_POSTGRES_URL to a disposable database to run this",
)


@pytest.fixture()
def knowledge_database(monkeypatch):
    """Point the Knowledge connection at the integration database."""
    monkeypatch.setenv("DATABASE_URL", _test_url())
    monkeypatch.setattr(kdb, "_local", __import__("threading").local())
    return _test_url()


@requires_postgres
def test_postgres_rejects_an_integer_project_id_against_a_text_projects_id(knowledge_database):
    """Negative control for the defect class: the collision is PostgreSQL's rule.

    Reproduced in a scratch schema so the assertion cannot depend on whatever the
    caller's ``public`` schema happens to contain.
    """
    import psycopg

    scratch = "arkadia_collision_probe"
    with psycopg.connect(knowledge_database, autocommit=True) as conn:
        conn.execute(f'DROP SCHEMA IF EXISTS "{scratch}" CASCADE')
        conn.execute(f'CREATE SCHEMA "{scratch}"')
        conn.execute(f'SET search_path TO "{scratch}"')
        conn.execute("CREATE TABLE projects (id TEXT PRIMARY KEY, name TEXT NOT NULL)")
        with pytest.raises(psycopg.errors.DatatypeMismatch):
            conn.execute(
                "CREATE TABLE threads (id BIGSERIAL PRIMARY KEY, "
                "project_id INTEGER REFERENCES projects(id) ON DELETE SET NULL)"
            )
        conn.execute(f'DROP SCHEMA "{scratch}" CASCADE')


@requires_postgres
def test_knowledge_bootstrap_owns_its_schema_alongside_the_solspire_projects_table(knowledge_database):
    """The production precondition, then the repair, on one real database."""
    import psycopg

    with psycopg.connect(knowledge_database, autocommit=True) as conn:
        # SolSpire's own table, exactly as the shared database carries it.
        conn.execute(
            "CREATE TABLE IF NOT EXISTS public.projects ("
            "id TEXT PRIMARY KEY, owner_uid TEXT, name TEXT NOT NULL)"
        )
        solspire_id = conn.execute(
            "select data_type from information_schema.columns "
            "where table_schema='public' and table_name='projects' and column_name='id'"
        ).fetchone()[0]
    assert solspire_id == "text"

    kdb._postgres_connection()  # must not raise

    with psycopg.connect(knowledge_database, autocommit=True) as conn:
        knowledge_id = conn.execute(
            "select data_type from information_schema.columns "
            "where table_schema=%s and table_name='projects' and column_name='id'",
            (kdb.KNOWLEDGE_SCHEMA,),
        ).fetchone()[0]
        assert knowledge_id in {"bigint", "integer"}
        targets = conn.execute(
            "select ccu.table_schema from information_schema.table_constraints tc "
            "join information_schema.constraint_column_usage ccu "
            "  on ccu.constraint_name = tc.constraint_name "
            "where tc.table_schema=%s and tc.table_name='threads' "
            "  and tc.constraint_type='FOREIGN KEY'",
            (kdb.KNOWLEDGE_SCHEMA,),
        ).fetchall()
    assert targets, "threads must keep its project reference"
    assert {row[0] for row in targets} == {kdb.KNOWLEDGE_SCHEMA}


# --------------------------------------------------------------------------- #
# Regression: schema materialisation and session hygiene (AO-PERFORMANCE-01)
# --------------------------------------------------------------------------- #

def _bootstrap_statements(monkeypatch, recorder):
    """Run one ``_postgres_connection`` against a recording connection."""
    fake = types.ModuleType("psycopg")
    fake.connect = lambda *a, **k: recorder  # noqa: ARG005
    rows = types.ModuleType("psycopg.rows")
    rows.dict_row = object()
    monkeypatch.setitem(sys.modules, "psycopg", fake)
    monkeypatch.setitem(sys.modules, "psycopg.rows", rows)
    kdb._postgres_connection()


def _ddl(statements: list[str]) -> list[str]:
    return [s for s in statements if s.upper().lstrip().startswith(("CREATE TABLE", "ALTER TABLE", "CREATE INDEX"))]


def test_schema_ddl_runs_once_per_database_and_not_on_every_connection(monkeypatch):
    """A second connection must not re-issue table DDL.

    Materialising on every connection put ``ALTER TABLE``/``CREATE INDEX``
    (ACCESS EXCLUSIVE) in the path of every new session, so concurrent
    connections queued behind each other and requests blocked for minutes.
    """
    monkeypatch.setenv("DATABASE_URL", "postgresql://unused/perf-guard")
    monkeypatch.setattr(kdb, "_materialised_for", set())
    recorder = _RecordingConnection()

    _bootstrap_statements(monkeypatch, recorder)
    first = list(recorder.statements)
    assert _ddl(first), "the first connection must materialise the schema"

    recorder.statements.clear()
    _bootstrap_statements(monkeypatch, recorder)
    second = list(recorder.statements)
    assert _ddl(second) == [], "a later connection must not re-issue DDL"
    assert any(s.upper().startswith("SET SEARCH_PATH") for s in second), (
        "every connection still needs its session search_path"
    )


def test_a_different_database_is_materialised_separately(monkeypatch):
    """The guard is keyed by database, not by process lifetime."""
    monkeypatch.setattr(kdb, "_materialised_for", set())
    recorder = _RecordingConnection()

    monkeypatch.setenv("DATABASE_URL", "postgresql://unused/db-one")
    _bootstrap_statements(monkeypatch, recorder)
    recorder.statements.clear()

    monkeypatch.setenv("DATABASE_URL", "postgresql://unused/db-two")
    _bootstrap_statements(monkeypatch, recorder)
    assert _ddl(recorder.statements), "a different database must be materialised"


def test_bootstrap_takes_the_advisory_lock_around_ddl(monkeypatch):
    """Two processes starting together must not race the DDL."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://unused/perf-lock")
    monkeypatch.setattr(kdb, "_materialised_for", set())
    recorder = _RecordingConnection()
    _bootstrap_statements(monkeypatch, recorder)

    lock_at = next(i for i, s in enumerate(recorder.statements) if "pg_advisory_lock" in s)
    unlock_at = next(i for i, s in enumerate(recorder.statements) if "pg_advisory_unlock" in s)
    first_ddl = next(i for i, s in enumerate(recorder.statements) if s.upper().lstrip().startswith(("CREATE TABLE", "ALTER TABLE")))
    assert lock_at < first_ddl < unlock_at


def test_a_read_releases_its_transaction(monkeypatch, tmp_path):
    """A parked read session holds ACCESS SHARE locks that block DDL.

    Measured: an ``idle in transaction`` session blocked the Knowledge
    bootstrap's ``ALTER TABLE`` for the length of the client's idle time.
    """
    from persistence import durable

    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(durable, "postgres_enabled", lambda: False)
    monkeypatch.setattr(kdb, "_DB_PATH", tmp_path / "knowledge.db")
    monkeypatch.setattr(kdb, "_local", __import__("threading").local())

    assert kdb.execute("SELECT 1 AS one") == [{"one": 1}]
    conn = kdb.get_connection()
    assert conn.in_transaction is False, "a read must not leave the session in a transaction"


@requires_postgres
def test_a_read_leaves_the_session_idle_and_still_resolves_its_schema(knowledge_database):
    """The defect class, on a real server: a read must not park the session.

    An ``idle in transaction`` session holds ACCESS SHARE locks on everything it
    read, which blocks ``ALTER TABLE``/``CREATE INDEX`` and autovacuum behind it.
    ``SET search_path`` is transactional, so closing the transaction must not
    silently revert it either.
    """
    import psycopg

    kdb._postgres_connection()
    assert kdb.execute("SELECT count(*) AS n FROM notes")[0]["n"] >= 0, (
        "unqualified table names must still resolve after the read"
    )
    pid = kdb.execute("SELECT pg_backend_pid() AS pid")[0]["pid"]

    with psycopg.connect(knowledge_database, autocommit=True) as probe:
        state = probe.execute(
            "select state from pg_stat_activity where pid = %s", (pid,)
        ).fetchone()[0]
    assert state == "idle", f"a read must not leave the session {state!r}"
