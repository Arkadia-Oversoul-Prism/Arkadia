"""The Engineering Lab store must survive a deploy.

The Lab store was SQLite-only, so missions, runs, evidence and human
authorizations lived on the container filesystem and were lost on every
redeploy. ``DATABASE_URL`` now selects PostgreSQL. These tests pin the parts of
that switch that can be judged without a server: dialect emission, the DB-API
adapter, backend selection, schema parity between the two dialects, and the
read-only guarantee of the migration tool.

The Postgres DDL itself is validated against a live engine out of band (it is
executed inside a transaction that is rolled back), because a mocked connection
cannot tell you whether ``DOUBLE PRECISION`` or ``ON CONFLICT`` is valid.
"""
from __future__ import annotations

import importlib.util
import os
import sqlite3
import sys

import pytest

from lab.engineering_lab import pg as lab_pg
from lab.engineering_lab import store as lab_store

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load_migration_module():
    path = os.path.join(REPO_ROOT, "scripts", "lab_store_migration.py")
    spec = importlib.util.spec_from_file_location("lab_store_migration", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


# ── dialect emission ──────────────────────────────────────────────────────────

def test_upsert_emits_postgres_conflict_clause(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://example/db")
    sql = lab_store._upsert_sql(
        "el_agents", ("agent_id", "subject_ref", "payload"), "agent_id"
    )
    assert "ON CONFLICT (agent_id) DO UPDATE SET" in sql
    assert "INSERT OR REPLACE" not in sql


def test_upsert_emits_sqlite_replace_when_no_database_url(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    sql = lab_store._upsert_sql(
        "el_agents", ("agent_id", "subject_ref", "payload"), "agent_id"
    )
    assert sql.startswith("INSERT OR REPLACE INTO el_agents")
    assert "ON CONFLICT" not in sql


def test_upsert_never_assigns_the_primary_key_to_itself(monkeypatch):
    """``agent_id = EXCLUDED.agent_id`` is a no-op write that hides a real bug."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://example/db")
    sql = lab_store._upsert_sql(
        "el_events", ("event_id", "sequence", "payload"), "event_id"
    )
    assert "event_id = EXCLUDED.event_id" not in sql
    assert "sequence = EXCLUDED.sequence" in sql


def test_upsert_placeholder_count_matches_column_count(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    columns = ("agent_id", "subject_ref", "role", "payload", "created_at")
    sql = lab_store._upsert_sql("el_agents", columns, "agent_id")
    values = sql.split("VALUES", 1)[1]
    assert values.count("?") == len(columns)


# ── backend selection ─────────────────────────────────────────────────────────

def test_postgres_is_selected_only_when_configured(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://example/db")
    assert lab_store._using_postgres() is True
    monkeypatch.setenv("DATABASE_URL", "   ")
    assert lab_store._using_postgres() is False
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert lab_store._using_postgres() is False


# ── DB-API adapter ────────────────────────────────────────────────────────────

class _FakeCursor:
    def __init__(self):
        self.rowcount = 1

    def fetchone(self):
        return {"ok": True}

    def fetchall(self):
        return [{"ok": True}]


class _FakeConn:
    def __init__(self):
        self.calls = []
        self.commits = 0

    def execute(self, sql, params=()):
        self.calls.append((sql, params))
        return _FakeCursor()

    def commit(self):
        self.commits += 1


def test_connection_adapter_rewrites_qmark_placeholders():
    fake = _FakeConn()
    adapter = lab_pg.ConnectionAdapter(fake)
    adapter.execute("select * from el_runs where run_id = ? and state = ?", ("r1", "READY"))
    sql, params = fake.calls[0]
    assert sql == "select * from el_runs where run_id = %s and state = %s"
    assert params == ("r1", "READY")


def test_connection_adapter_exposes_rowcount():
    """``consume_authorization`` refuses a grant unless rowcount == 1."""
    adapter = lab_pg.ConnectionAdapter(_FakeConn())
    cursor = adapter.execute("update el_authorizations set payload = ? where authorization_id = ?", ("{}", "a1"))
    assert cursor.rowcount == 1


def test_connection_adapter_requires_database_url(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        with lab_pg.connect():
            pass


# ── schema parity between dialects ────────────────────────────────────────────

def _sqlite_schema() -> dict[str, dict[str, str]]:
    conn = sqlite3.connect(":memory:")
    try:
        lab_store._migrate(conn)
        tables = [
            row[0]
            for row in conn.execute(
                "select name from sqlite_master where type='table' and name GLOB 'el_*'"
            ).fetchall()
        ]
        schema = {}
        for table in tables:
            columns = {}
            for row in conn.execute(f"PRAGMA table_info({table})").fetchall():
                columns[row[1]] = str(row[2]).lower()
            schema[table] = columns
        return schema
    finally:
        conn.close()


def _postgres_schema() -> dict[str, dict[str, str]]:
    schema: dict[str, dict[str, str]] = {}
    for statement in lab_pg.SCHEMA_STATEMENTS:
        if "CREATE TABLE" not in statement:
            continue
        table = statement.split("EXISTS", 1)[1].split("(", 1)[0].strip()
        body = statement[statement.index("(") + 1 : statement.rindex(")")]
        columns = {}
        for line in body.splitlines():
            line = line.strip().rstrip(",")
            if not line:
                continue
            parts = line.split()
            columns[parts[0]] = " ".join(parts[1:]).lower()
        schema[table] = columns
    return schema


def _normalised(sqlite_type: str, pg_type: str) -> tuple[str, str]:
    mapping = {"text": "text", "integer": "integer", "real": "double precision"}
    return mapping.get(sqlite_type, sqlite_type), pg_type


def test_both_dialects_declare_the_same_tables():
    sqlite_schema = _sqlite_schema()
    pg_schema = _postgres_schema()
    assert set(sqlite_schema) == set(pg_schema), (
        "a Lab table exists in one dialect and not the other: "
        f"sqlite-only={sorted(set(sqlite_schema) - set(pg_schema))} "
        f"postgres-only={sorted(set(pg_schema) - set(sqlite_schema))}"
    )


def test_both_dialects_declare_the_same_columns_and_types():
    sqlite_schema = _sqlite_schema()
    pg_schema = _postgres_schema()
    problems = []
    for table, sqlite_columns in sqlite_schema.items():
        pg_columns = pg_schema.get(table, {})
        if set(sqlite_columns) != set(pg_columns):
            problems.append(
                f"{table}: columns differ sqlite-only="
                f"{sorted(set(sqlite_columns) - set(pg_columns))} postgres-only="
                f"{sorted(set(pg_columns) - set(sqlite_columns))}"
            )
            continue
        for column, sqlite_type in sqlite_columns.items():
            want, got = _normalised(sqlite_type, pg_columns[column])
            if not got.startswith(want):
                problems.append(f"{table}.{column}: sqlite={sqlite_type} postgres={got}")
    assert problems == [], "; ".join(problems)


def test_table_names_helper_agrees_with_the_ddl():
    assert set(lab_pg.table_names()) == set(_postgres_schema())
    assert len(lab_pg.table_names()) == 11


def test_parity_detector_flags_a_missing_table():
    """Negative control: the parity check must fail when a dialect loses a table."""
    sqlite_schema = _sqlite_schema()
    pg_schema = _postgres_schema()
    pg_schema.pop("el_evidence")
    assert set(sqlite_schema) != set(pg_schema)


def test_parity_detector_flags_a_missing_column():
    """Negative control: a column added to one dialect must be reported."""
    sqlite_schema = _sqlite_schema()
    pg_schema = _postgres_schema()
    pg_schema["el_evidence"].pop("summary")
    assert set(sqlite_schema["el_evidence"]) != set(pg_schema["el_evidence"])


# ── migration tool safety ─────────────────────────────────────────────────────

def _make_sqlite_store(path, *, rows: int = 2):
    conn = sqlite3.connect(path)
    lab_store._migrate(conn)
    for index in range(rows):
        conn.execute(
            "INSERT OR REPLACE INTO el_evidence"
            " (evidence_id, subject_ref, workspace_ref, run_ref, state, summary,"
            "  payload, timestamp_utc) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (f"EVD-{index}", "uid-1", "ws-1", f"RUN-{index}", "READY_FOR_REVIEW",
             "summary", "{}", "2026-12-17T00:00:00Z"),
        )
    conn.commit()
    conn.close()


def test_migration_source_cannot_be_written(tmp_path):
    path = tmp_path / "store.db"
    _make_sqlite_store(path)
    module = _load_migration_module()
    source = module.open_source(str(path))
    try:
        with pytest.raises(sqlite3.OperationalError, match="readonly|read-only"):
            source.execute("delete from el_evidence")
    finally:
        source.close()


def test_migration_refuses_a_missing_source(tmp_path):
    module = _load_migration_module()
    with pytest.raises(SystemExit, match="not found"):
        module.open_source(str(tmp_path / "absent.db"))


def test_inventory_reports_rows_without_mutating_the_source(tmp_path):
    path = tmp_path / "store.db"
    _make_sqlite_store(path, rows=3)
    before = path.read_bytes()
    module = _load_migration_module()
    source = module.open_source(str(path))
    try:
        first = module.inventory(source)
        second = module.inventory(source)
    finally:
        source.close()
    assert path.read_bytes() == before
    assert first["tables"]["el_evidence"]["rows"] == 3
    assert first["totals"]["rows"] == 3
    assert first == second, "inventory must be deterministic"
    assert first["tables"]["el_evidence"]["content_sha256"] == second["tables"]["el_evidence"]["content_sha256"]


def test_inventory_ignores_tables_the_lab_does_not_own(tmp_path):
    path = tmp_path / "store.db"
    _make_sqlite_store(path, rows=1)
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE unrelated (id TEXT PRIMARY KEY)")
    conn.execute("INSERT INTO unrelated (id) VALUES ('x')")
    conn.commit()
    conn.close()
    module = _load_migration_module()
    source = module.open_source(str(path))
    try:
        report = module.inventory(source)
    finally:
        source.close()
    assert "unrelated" not in report["tables"]
    assert set(report["tables"]) <= set(lab_pg.table_names())


# ── hermeticity ───────────────────────────────────────────────────────────────

def test_the_suite_cannot_reach_a_real_database():
    """conftest removes DATABASE_URL; without that, a stray value is a real write.

    Measured the hard way: a pytest run in a shell that carried another
    application's DATABASE_URL created the whole ``el_*`` schema and wrote a
    session row into that database. The fixture is the guard.
    """
    assert not os.environ.get("DATABASE_URL"), (
        "conftest must remove DATABASE_URL; otherwise this suite writes Lab "
        "schema and governed records into whatever database the environment names"
    )


# ── real-engine durability (opt-in, disposable database only) ─────────────────

DISPOSABLE_URL = os.environ.get("ARKADIA_TEST_DATABASE_URL", "").strip()


@pytest.mark.skipif(
    not DISPOSABLE_URL,
    reason="Set ARKADIA_TEST_DATABASE_URL to a disposable PostgreSQL database or Neon branch",
)
def test_governed_records_survive_a_new_connection(monkeypatch):
    """The property the whole change exists for: evidence outlives the process.

    Runs against a throwaway schema and drops it, so a disposable database is
    enough. ``lab_pg.connect`` is rebound to scope ``search_path`` to that
    schema rather than trusting the target's default namespace.
    """
    import uuid
    from contextlib import contextmanager

    import psycopg
    from psycopg.rows import dict_row

    from lab.engineering_lab.models import AgentSession

    schema = f"el_test_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(DISPOSABLE_URL) as admin:
        admin.execute(f"CREATE SCHEMA {schema}")
        admin.commit()

    @contextmanager
    def scoped():
        with psycopg.connect(
            DISPOSABLE_URL, row_factory=dict_row,
            options=f"-c search_path={schema}",
        ) as raw:
            lab_pg._ensure_schema(raw)
            yield lab_pg.ConnectionAdapter(raw)

    monkeypatch.setattr(lab_pg, "connect", scoped)
    lab_pg.reset_schema_cache()

    class _Record:
        def __init__(self, payload):
            self._payload = payload

        def to_dict(self):
            return self._payload

    uid = "uid-durability"
    evidence = {
        "evidence_id": "EVD-durability", "subject_ref": uid, "workspace_ref": "ws-1",
        "run_ref": "RUN-durability", "state": "READY_FOR_REVIEW", "summary": "first",
        "payload": "{}", "timestamp_utc": "2026-12-17T00:00:00Z",
    }
    try:
        first = lab_store.EngineeringLabStore()
        first.create_session(AgentSession(
            session_id="SES-durability", subject_ref=uid, workspace_ref="ws-1",
            agent_id="AGT-1", state="AUTHORIZED", objective="durability probe"))
        first.record_authorization(
            {"authorization_id": "AUTH-durability", "scope_ref": "SES-durability",
             "originated_by": "human", "created_at": "2026-12-17T00:00:00Z"}, uid)
        first.save_evidence(_Record(evidence))
        first.save_evidence(_Record(dict(evidence, summary="reviewed")))

        # A new store instance over a new connection: nothing cached, nothing shared.
        fresh = lab_store.EngineeringLabStore()
        session = fresh.get_session("SES-durability", uid)
        authorization = fresh.get_authorization("AUTH-durability", uid)
        rows = [e for e in fresh.list_evidence(uid) if e["evidence_id"] == "EVD-durability"]

        assert session is not None and session["state"] == "AUTHORIZED"
        assert authorization is not None and authorization["originated_by"] == "human"
        assert len(rows) == 1, "upsert must update in place, not append a second row"
        assert rows[0]["summary"] == "reviewed"
    finally:
        lab_pg.reset_schema_cache()
        with psycopg.connect(DISPOSABLE_URL) as admin:
            admin.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
            admin.commit()
