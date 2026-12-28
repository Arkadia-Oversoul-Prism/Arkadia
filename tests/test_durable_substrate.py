"""Contract tests for the durable store substrate.

The load-bearing property is that the PostgreSQL rendering is *derived* from the
SQLite DDL, so the two dialects cannot drift. The negative controls below prove
the translator and the placeholder rewriter can actually detect the defect they
claim to detect: a blind ``str.replace`` and an unskipped ``PRAGMA`` both fail.
"""
from __future__ import annotations

import os
import sqlite3

import pytest

from persistence import durable
from persistence.durable import (
    PgConnection,
    _qmark_to_pyformat,
    table_names,
    to_postgres_ddl,
)


# ── DDL translation ──────────────────────────────────────────────────────────


def test_real_becomes_double_precision():
    sql = "CREATE TABLE IF NOT EXISTS t (created_at REAL NOT NULL)"
    assert to_postgres_ddl(sql) == "CREATE TABLE IF NOT EXISTS t (created_at DOUBLE PRECISION NOT NULL)"


def test_double_precision_is_not_double_rewritten():
    sql = "CREATE TABLE IF NOT EXISTS t (x DOUBLE PRECISION NOT NULL)"
    assert to_postgres_ddl(sql) == sql


def test_blob_becomes_bytea():
    sql = "CREATE TABLE IF NOT EXISTS t (audio_bytes BLOB)"
    assert "BYTEA" in to_postgres_ddl(sql)
    assert "BLOB" not in to_postgres_ddl(sql)


def test_text_and_integer_are_preserved():
    sql = "CREATE TABLE IF NOT EXISTS t (id TEXT PRIMARY KEY, n INTEGER NOT NULL)"
    assert to_postgres_ddl(sql) == sql


def test_pragma_is_skipped_entirely():
    assert to_postgres_ddl("PRAGMA journal_mode=WAL") is None
    assert to_postgres_ddl("  PRAGMA foreign_keys=ON  ") is None


@pytest.mark.parametrize(
    "sql",
    [
        "-- SQLite-only connection setting\nPRAGMA journal_mode=WAL",
        "/* SQLite-only connection setting */ PRAGMA foreign_keys=ON",
        "-- schema header\n/* generated */\n  PRAGMA foreign_keys=ON",
    ],
)
def test_pragma_with_leading_sql_comments_is_skipped(sql):
    """Schema headers must not hide SQLite-only statements from the dialect gate."""
    assert to_postgres_ddl(sql) is None


def test_leading_comments_are_preserved_for_postgres_ddl():
    sql = "-- schema header\nCREATE TABLE IF NOT EXISTS t (id INTEGER PRIMARY KEY)"
    translated = to_postgres_ddl(sql)
    assert translated.startswith("-- schema header\nCREATE TABLE")
    assert "BIGSERIAL PRIMARY KEY" in translated


def test_empty_statement_is_skipped():
    assert to_postgres_ddl("   ") is None


def test_trailing_comma_before_close_paren_is_removed():
    sql = "CREATE TABLE IF NOT EXISTS t (a TEXT, b TEXT,)"
    assert to_postgres_ddl(sql) == "CREATE TABLE IF NOT EXISTS t (a TEXT, b TEXT)"


def test_translation_is_idempotent():
    sql = "CREATE TABLE IF NOT EXISTS t (created_at REAL, payload BLOB)"
    once = to_postgres_ddl(sql)
    assert to_postgres_ddl(once) == once


def test_negative_control_untranslated_real_is_rejected_by_assertion():
    """If the translator were a no-op, the rendered DDL would still say REAL.

    This control fails against a translator that returns its input unchanged,
    so it cannot be satisfied by an inert implementation.
    """
    sql = "CREATE TABLE IF NOT EXISTS t (created_at REAL NOT NULL)"
    assert "REAL" not in to_postgres_ddl(sql)


# ── Rowid parity: SQLite generates the key, so PostgreSQL must too ──────────

_ROWID_DDL = "CREATE TABLE IF NOT EXISTS parity (id INTEGER PRIMARY KEY, note TEXT NOT NULL)"


def test_integer_primary_key_renders_with_a_generator():
    """SQLite supplies a rowid when the insert omits ``id``; PostgreSQL must too.

    Left as ``INTEGER PRIMARY KEY`` the PostgreSQL column is NOT NULL with no
    default, so the insert SQLite accepts raises NotNullViolation.
    """
    assert to_postgres_ddl(_ROWID_DDL) == (
        "CREATE TABLE IF NOT EXISTS parity (id BIGSERIAL PRIMARY KEY, note TEXT NOT NULL)"
    )


def test_rowid_and_autoincrement_render_identically():
    auto = "CREATE TABLE IF NOT EXISTS t (id INTEGER PRIMARY KEY AUTOINCREMENT)"
    plain = "CREATE TABLE IF NOT EXISTS t (id INTEGER PRIMARY KEY)"
    assert to_postgres_ddl(auto) == to_postgres_ddl(plain)
    assert to_postgres_ddl(plain) == "CREATE TABLE IF NOT EXISTS t (id BIGSERIAL PRIMARY KEY)"


def test_rowid_render_is_idempotent():
    once = to_postgres_ddl(_ROWID_DDL)
    assert to_postgres_ddl(once) == once


def test_rowid_with_a_check_constraint_keeps_the_constraint():
    """The singleton-row shape (``id INTEGER PRIMARY KEY CHECK (id = 1)``).

    An explicit-``id`` write must stay legal, so the constraint has to survive the
    render rather than being swallowed by the generator.
    """
    sql = "CREATE TABLE IF NOT EXISTS probe (id INTEGER PRIMARY KEY CHECK (id = 1), touched REAL NOT NULL)"
    assert to_postgres_ddl(sql) == (
        "CREATE TABLE IF NOT EXISTS probe (id BIGSERIAL PRIMARY KEY CHECK (id = 1), touched DOUBLE PRECISION NOT NULL)"
    )


def test_negative_control_untranslated_rowid_primary_key_is_not_a_translation():
    """A no-op translator leaves the statement PostgreSQL cannot accept additions on.

    Against the pre-repair render this fails, so the guard above cannot be
    satisfied by an inert implementation.
    """
    translated = to_postgres_ddl(_ROWID_DDL)
    assert "INTEGER PRIMARY KEY" not in translated
    assert "BIGSERIAL PRIMARY KEY" in translated


def test_postgres_and_sqlite_accept_the_same_idless_insert():
    """The defect end to end: one DDL, one id-less insert, both dialects.

    Skipped unless a disposable PostgreSQL is configured, following
    ``tests/test_solspire_postgres_persistence_contract.py``. The negative control
    inside this node executes the *untranslated* SQLite DDL on the same server, so
    the assertion distinguishes a working render from a server that accepts
    anything.
    """
    url = os.environ.get("ARKADIA_TEST_DATABASE_URL", "").strip()
    if not url:
        pytest.skip("Set ARKADIA_TEST_DATABASE_URL to a disposable PostgreSQL test database")
    psycopg = pytest.importorskip("psycopg")

    table = "durable_parity_probe"
    sq = sqlite3.connect(":memory:")
    sq.execute(_ROWID_DDL.replace("parity", table))
    sq.execute(f"INSERT INTO {table} (note) VALUES ('x')")
    assert sq.execute(f"SELECT id FROM {table}").fetchall() == [(1,)]

    with psycopg.connect(url, autocommit=True) as conn:
        try:
            conn.execute(f"DROP TABLE IF EXISTS {table}")
            conn.execute(to_postgres_ddl(_ROWID_DDL.replace("parity", table)))
            conn.execute(f"INSERT INTO {table} (note) VALUES ('x')")
            assert conn.execute(f"SELECT id FROM {table}").fetchall() == [(1,)]

            conn.execute(f"DROP TABLE IF EXISTS {table}")
            conn.execute(_ROWID_DDL.replace("parity", table))
            with pytest.raises(Exception) as rejected:
                conn.execute(f"INSERT INTO {table} (note) VALUES ('x')")
            assert type(rejected.value).__name__ == "NotNullViolation"

            conn.execute(f"DROP TABLE IF EXISTS {table}")
            conn.execute(
                "CREATE TABLE IF NOT EXISTS durable_singleton_probe "
                "(id BIGSERIAL PRIMARY KEY CHECK (id = 1), touched DOUBLE PRECISION NOT NULL)"
            )
            conn.execute("INSERT INTO durable_singleton_probe (id, touched) VALUES (1, 1.0)")
        finally:
            conn.execute(f"DROP TABLE IF EXISTS {table}")
            conn.execute("DROP TABLE IF EXISTS durable_singleton_probe")


# ── Placeholder rewriting ────────────────────────────────────────────────────


def test_qmark_becomes_pyformat():
    assert _qmark_to_pyformat("SELECT * FROM t WHERE id=? AND x=?") == (
        "SELECT * FROM t WHERE id=%s AND x=%s"
    )


def test_qmark_inside_string_literal_is_preserved():
    sql = "SELECT * FROM t WHERE note='what?'"
    assert _qmark_to_pyformat(sql) == "SELECT * FROM t WHERE note='what?'"


def test_percent_inside_like_pattern_is_escaped():
    sql = "SELECT * FROM t WHERE name LIKE '%foo%'"
    assert _qmark_to_pyformat(sql) == "SELECT * FROM t WHERE name LIKE '%%foo%%'"


def test_percent_outside_literal_is_escaped():
    assert _qmark_to_pyformat("SELECT 1 % 2") == "SELECT 1 %% 2"


def test_escaped_quote_inside_literal_keeps_placeholder_literal():
    sql = "SELECT 'it''s ? here', ? "
    assert _qmark_to_pyformat(sql) == "SELECT 'it''s ? here', %s "


def test_negative_control_blind_replace_corrupts_a_literal():
    """The pre-repair shape was ``sql.replace("?", "%s")``.

    This control demonstrates that shape corrupts a quoted literal, so the
    tokenizer above is not merely cosmetic.
    """
    sql = "SELECT * FROM t WHERE note='what?' AND id=?"
    blind = sql.replace("?", "%s")
    assert blind == "SELECT * FROM t WHERE note='what%s' AND id=%s"
    assert _qmark_to_pyformat(sql) == "SELECT * FROM t WHERE note='what?' AND id=%s"


# ── Schema derivation ────────────────────────────────────────────────────────


def test_table_names_derived_from_ddl():
    schema = (
        "CREATE TABLE IF NOT EXISTS alpha (id TEXT)",
        "CREATE INDEX IF NOT EXISTS i ON alpha (id)",
        "create table if not exists beta (id TEXT)",
    )
    assert table_names(schema) == ("alpha", "beta")


def test_table_names_ignores_indexes():
    schema = ("CREATE INDEX IF NOT EXISTS idx ON t (a)",)
    assert table_names(schema) == ()


# ── SQLite branch preserves prior behaviour ──────────────────────────────────


def test_sqlite_branch_returns_a_real_sqlite_connection(tmp_path):
    db = tmp_path / "s.db"
    with durable.connect(str(db), ("CREATE TABLE IF NOT EXISTS t (id TEXT)",)) as conn:
        assert isinstance(conn, sqlite3.Connection)
        conn.execute("INSERT INTO t (id) VALUES (?)", ("a",))
        conn.commit()
    with durable.connect(str(db), ()) as conn:
        assert conn.execute("SELECT id FROM t").fetchone()["id"] == "a"


def test_sqlite_branch_commits_writes_made_inside_the_with_block(tmp_path):
    """Regression: yielding through a generator replaces the connection's own
    context manager, whose exit commits. Without reproducing that, every write
    inside ``with _db() as conn`` is silently discarded.

    The negative control is the shape this replaced: a plain ``yield conn`` with
    no commit — the second connection then sees no rows.
    """
    db = tmp_path / "s.db"
    with durable.connect(str(db), ("CREATE TABLE IF NOT EXISTS t (id TEXT)",)) as conn:
        conn.execute("INSERT INTO t (id) VALUES ('a')")
    with durable.connect(str(db), ()) as conn:
        assert conn.execute("SELECT COUNT(*) AS c FROM t").fetchone()["c"] == 1


def test_sqlite_branch_rolls_back_on_error(tmp_path):
    db = tmp_path / "s.db"
    with pytest.raises(RuntimeError):
        with durable.connect(str(db), ("CREATE TABLE IF NOT EXISTS t (id TEXT)",)) as conn:
            conn.execute("INSERT INTO t (id) VALUES ('a')")
            raise RuntimeError("boom")
    with durable.connect(str(db), ()) as conn:
        assert conn.execute("SELECT COUNT(*) AS c FROM t").fetchone()["c"] == 0


def test_sqlite_branch_keeps_the_connection_open_after_the_with_block(tmp_path):
    """The existing stores rely on SQLite's ``with`` being commit-only."""
    db = tmp_path / "s.db"
    with durable.connect(str(db), ("CREATE TABLE IF NOT EXISTS t (id TEXT)",)) as conn:
        pass
    conn.execute("INSERT INTO t (id) VALUES ('still-open')")
    conn.commit()
    assert conn.execute("SELECT COUNT(*) AS c FROM t").fetchone()["c"] == 1


def test_sqlite_branch_enables_wal(tmp_path):
    db = tmp_path / "s.db"
    with durable.connect(str(db), ()) as conn:
        mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
    assert mode.lower() == "wal"


# ── PostgreSQL adapter semantics (no server required) ────────────────────────


class _FakeCursor:
    def __init__(self, rowcount: int = 1, rows: list | None = None) -> None:
        self.rowcount = rowcount
        self._rows = rows or []

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows)

    def __iter__(self):
        return iter(self._rows)


class _FakeRaw:
    """Records calls so the adapter's semantics can be asserted without a server."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple]] = []
        self.commits = 0
        self.rollbacks = 0
        self.closed = False

    def execute(self, sql, params=()):
        self.calls.append((sql, tuple(params)))
        return _FakeCursor()

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def close(self):
        self.closed = True


def test_pg_adapter_rewrites_placeholders():
    raw = _FakeRaw()
    PgConnection(raw).execute("SELECT * FROM t WHERE id=?", ("x",))
    assert raw.calls[-1] == ("SELECT * FROM t WHERE id=%s", ("x",))


def test_pg_adapter_commits_on_clean_exit():
    raw = _FakeRaw()
    with PgConnection(raw):
        pass
    assert raw.commits == 1
    assert raw.rollbacks == 0


def test_pg_adapter_rolls_back_on_error():
    raw = _FakeRaw()
    with pytest.raises(RuntimeError):
        with PgConnection(raw):
            raise RuntimeError("boom")
    assert raw.rollbacks == 1
    assert raw.commits == 0


def test_pg_adapter_does_not_close_on_exit():
    """SQLite's ``with`` does not close; the adapter must match, not improve."""
    raw = _FakeRaw()
    with PgConnection(raw):
        pass
    assert raw.closed is False


def test_pg_adapter_exposes_rowcount():
    raw = _FakeRaw()
    assert PgConnection(raw).execute("UPDATE t SET a=?", ("b",)).rowcount == 1


# ── Upsert rewriting (SQLite-only DML) ───────────────────────────────────────


WORK_EVENTS_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS work_events (
        work_event_id TEXT PRIMARY KEY,
        event_type TEXT NOT NULL,
        status TEXT NOT NULL
    )""",
)

OBSERVATIONS_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS observations (
        id TEXT PRIMARY KEY,
        source_id TEXT,
        url TEXT,
        excerpt TEXT
    )""",
)


def test_insert_or_ignore_becomes_on_conflict_do_nothing():
    sql = "INSERT OR IGNORE INTO tags (name) VALUES (?)"
    assert durable.rewrite_upsert(sql, {}) == (
        "INSERT INTO tags (name) VALUES (?) ON CONFLICT DO NOTHING"
    )


def test_insert_or_replace_with_columns_uses_the_declared_pk():
    shapes = durable.table_shapes(WORK_EVENTS_SCHEMA)
    sql = "INSERT OR REPLACE INTO work_events (work_event_id, event_type, status) VALUES (?,?,?)"
    rewritten = durable.rewrite_upsert(sql, shapes)
    assert rewritten == (
        "INSERT INTO work_events (work_event_id, event_type, status) VALUES (?,?,?) "
        "ON CONFLICT (work_event_id) DO UPDATE SET "
        "event_type = EXCLUDED.event_type, status = EXCLUDED.status"
    )


def test_insert_or_replace_positional_expands_the_column_list():
    shapes = durable.table_shapes(OBSERVATIONS_SCHEMA)
    sql = "INSERT OR REPLACE INTO observations VALUES (?,?,?,?)"
    rewritten = durable.rewrite_upsert(sql, shapes)
    assert rewritten.startswith(
        "INSERT INTO observations (id, source_id, url, excerpt) VALUES (?,?,?,?)"
    )
    assert "ON CONFLICT (id) DO UPDATE SET" in rewritten


def test_plain_insert_is_untouched():
    sql = "INSERT INTO t (a) VALUES (?)"
    assert durable.rewrite_upsert(sql, {}) == sql


def test_negative_control_replace_without_a_primary_key_raises():
    """Fail closed: no conflict target means no faithful rewrite.

    Emitting ``ON CONFLICT DO NOTHING`` here would silently change
    delete-then-insert into insert-if-absent, so the rewrite must refuse.
    """
    shapes = durable.table_shapes(
        ("CREATE TABLE IF NOT EXISTS nokey (a TEXT, b TEXT)",)
    )
    with pytest.raises(ValueError, match="no declared primary key"):
        durable.rewrite_upsert("INSERT OR REPLACE INTO nokey (a, b) VALUES (?,?)", shapes)


def test_negative_control_positional_replace_without_schema_raises():
    with pytest.raises(ValueError, match="column order is unknown"):
        durable.rewrite_upsert("INSERT OR REPLACE INTO unknown_table VALUES (?,?)", {})


def test_table_shapes_parses_inline_and_table_level_primary_keys():
    shapes = durable.table_shapes(
        (
            "CREATE TABLE IF NOT EXISTS a (id TEXT PRIMARY KEY, x TEXT)",
            "CREATE TABLE IF NOT EXISTS b (p TEXT, q TEXT, PRIMARY KEY (p, q))",
        )
    )
    assert shapes["a"]["pk"] == ["id"]
    assert shapes["a"]["columns"] == ["id", "x"]
    assert shapes["b"]["pk"] == ["p", "q"]


def test_table_shapes_skips_table_constraints_from_the_column_list():
    shapes = durable.table_shapes(
        (
            """CREATE TABLE IF NOT EXISTS c (
                id TEXT PRIMARY KEY,
                other TEXT,
                FOREIGN KEY(other) REFERENCES a(id)
            )""",
        )
    )
    assert shapes["c"]["columns"] == ["id", "other"]


def test_pg_adapter_rewrites_upsert_end_to_end():
    raw = _FakeRaw()
    adapter = PgConnection(raw, durable.table_shapes(WORK_EVENTS_SCHEMA))
    adapter.execute(
        "INSERT OR REPLACE INTO work_events (work_event_id, event_type, status) VALUES (?,?,?)",
        ("w1", "t", "s"),
    )
    sql, params = raw.calls[-1]
    assert "ON CONFLICT (work_event_id) DO UPDATE SET" in sql
    assert "%s" in sql and "?" not in sql
    assert params == ("w1", "t", "s")


# ── Environment gating ───────────────────────────────────────────────────────


def test_store_key_is_derived_from_schema_content():
    """Stores share one database file, so the key must not be the path alone.

    Negative control for the defect this prevents: two different schemas against
    the same path must not collapse onto one cache entry.
    """
    a = durable._store_key("/data/x.db", ("CREATE TABLE IF NOT EXISTS a (id TEXT)",), None)
    b = durable._store_key("/data/x.db", ("CREATE TABLE IF NOT EXISTS b (id TEXT)",), None)
    assert a != b
    assert a == durable._store_key(
        "/data/x.db", ("CREATE TABLE IF NOT EXISTS a (id TEXT)",), None
    )


def test_explicit_key_wins():
    assert durable._store_key("/data/x.db", ("anything",), "named") == "named"


def test_postgres_enabled_reads_database_url(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert durable.postgres_enabled() is False
    monkeypatch.setenv("DATABASE_URL", "  ")
    assert durable.postgres_enabled() is False
    monkeypatch.setenv("DATABASE_URL", "postgresql://example/db")
    assert durable.postgres_enabled() is True
