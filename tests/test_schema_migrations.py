"""Directive capability 15: backward-compatible migrations.

``CREATE TABLE IF NOT EXISTS`` creates a table and does nothing to one that
already exists, so a column added to a store's declared DDL later is absent from
every database created before it. Nothing in this repository measured that, and
the platform store - the one holding organisations, memberships and the audit
chain - had no migration path at all.

The tests below drive the real substrate. The first group proves the defect and
its repair against ``OrganisationWorkspaceManager``'s own schema and read path,
so a legacy database is upgraded and its rows become readable. The remaining
groups pin the guarantees that make the repair safe to run automatically:
additive-only, all-or-nothing refusal, ordered recording, and a parser that does
not tear a column definition apart at a comma inside ``CHECK(...)``.
"""
from __future__ import annotations

import sqlite3

import pytest

from persistence import durable
from persistence.schema_migrations import (
    MIGRATION_TABLE,
    Migration,
    MigrationError,
    NonAdditiveStatement,
    UnsafeMigration,
    applied_versions,
    apply_migrations,
    classify,
    declared_columns,
    missing_columns,
    reconcile_additive_columns,
    split_statements,
)
from solspire import organisation_workspace_manager as owm


@pytest.fixture(autouse=True)
def _fresh_process_cache():
    """Reconciliation is remembered per store per process; tests need it cleared."""
    durable.reset_schema_cache()
    yield
    durable.reset_schema_cache()


def _legacy_platform_db(path) -> None:
    """A platform database as an earlier revision created it: no ``version``."""
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE organisation_workspaces (
            id TEXT PRIMARY KEY,
            display_name TEXT NOT NULL,
            lifecycle TEXT NOT NULL DEFAULT 'ACTIVE',
            created_by TEXT NOT NULL,
            created_at REAL NOT NULL,
            updated_at REAL NOT NULL
        );
        CREATE TABLE workspace_memberships (
            id TEXT PRIMARY KEY,
            workspace_id TEXT NOT NULL,
            subject_ref TEXT NOT NULL,
            role TEXT NOT NULL,
            status TEXT NOT NULL,
            created_by TEXT NOT NULL,
            created_at REAL NOT NULL,
            updated_at REAL NOT NULL
        );
        INSERT INTO organisation_workspaces
            VALUES ('ws-legacy', 'Legacy Org', 'ACTIVE', 'user-a', 1.0, 2.0);
        INSERT INTO workspace_memberships
            VALUES ('m-legacy', 'ws-legacy', 'user-a', 'OWNER', 'ACTIVE',
                    'user-a', 1.0, 2.0);
        """
    )
    conn.commit()
    conn.close()


def _manager(monkeypatch, path) -> owm.OrganisationWorkspaceManager:
    monkeypatch.setattr(owm, "_DB_PATH", str(path))
    return owm.OrganisationWorkspaceManager()


# --- the defect, and its repair, on the real platform store ----------------


def test_the_legacy_table_really_is_missing_the_declared_column(tmp_path):
    """The premise: a legacy database does not carry a later-declared column."""
    db = tmp_path / "platform.db"
    _legacy_platform_db(db)

    conn = sqlite3.connect(db)
    try:
        live = {row[1] for row in conn.execute("PRAGMA table_info(organisation_workspaces)")}
    finally:
        conn.close()

    declared = {name for name, _ in declared_columns(owm._SCHEMA)["organisation_workspaces"]}
    assert "version" in declared
    assert "version" not in live


def test_a_legacy_database_is_upgraded_in_place(tmp_path, monkeypatch):
    db = tmp_path / "platform.db"
    _legacy_platform_db(db)
    manager = _manager(monkeypatch, db)

    with manager._db() as conn:
        live = {row[1] for row in conn.execute("PRAGMA table_info(organisation_workspaces)")}

    assert "version" in live


def test_legacy_rows_are_readable_after_the_repair(tmp_path, monkeypatch):
    """The read path that failed on its own history now succeeds."""
    db = tmp_path / "platform.db"
    _legacy_platform_db(db)
    manager = _manager(monkeypatch, db)

    workspace = manager.get_for_subject("ws-legacy", "user-a")

    assert workspace["id"] == "ws-legacy"
    assert workspace["display_name"] == "Legacy Org"
    assert workspace["membership"]["role"] == "OWNER"


def test_the_repair_preserves_every_existing_row(tmp_path, monkeypatch):
    db = tmp_path / "platform.db"
    _legacy_platform_db(db)
    manager = _manager(monkeypatch, db)

    with manager._db() as conn:
        rows = conn.execute(
            "SELECT id, display_name, created_by FROM organisation_workspaces"
        ).fetchall()

    assert [tuple(row) for row in rows] == [("ws-legacy", "Legacy Org", "user-a")]


def test_a_migrated_legacy_database_converges_on_a_fresh_one(tmp_path, monkeypatch):
    """Upgrading in place must reach the same shape as creating from scratch."""
    legacy = tmp_path / "legacy.db"
    _legacy_platform_db(legacy)
    _manager(monkeypatch, legacy)._db().close()

    fresh = tmp_path / "fresh.db"
    _manager(monkeypatch, fresh)._db().close()

    def shape(path):
        conn = sqlite3.connect(path)
        try:
            return {
                table: sorted(row[1] for row in conn.execute(f"PRAGMA table_info({table})"))
                for (table,) in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                    " AND name NOT LIKE 'sqlite_%'"
                )
            }
        finally:
            conn.close()

    assert shape(legacy) == shape(fresh)


def test_reconciling_is_idempotent(tmp_path, monkeypatch):
    db = tmp_path / "platform.db"
    _legacy_platform_db(db)
    manager = _manager(monkeypatch, db)

    for _ in range(3):
        manager._db().close()

    with manager._db() as conn:
        columns = [row[1] for row in conn.execute("PRAGMA table_info(organisation_workspaces)")]

    assert columns.count("version") == 1


def test_without_reconciliation_the_legacy_read_fails(tmp_path, monkeypatch):
    """Negative control: the repair is what makes the read succeed.

    With reconciliation disabled at its definition, the same database and the
    same call fail exactly as measured before the change. A guard that passed
    here would be measuring nothing.
    """
    db = tmp_path / "platform.db"
    _legacy_platform_db(db)
    monkeypatch.setattr(durable, "reconcile_additive_columns", lambda *a, **k: [])
    manager = _manager(monkeypatch, db)

    with pytest.raises(IndexError):
        manager.get_for_subject("ws-legacy", "user-a")


# --- fail-closed: a value SQLite cannot supply is refused -------------------


def _populated_table(path, ddl: str, rows: str = "INSERT INTO t (id) VALUES ('a')"):
    conn = sqlite3.connect(path)
    conn.executescript(ddl + ";" + rows + ";")
    conn.commit()
    return conn


def test_a_not_null_column_without_default_is_refused_on_a_populated_table(tmp_path):
    conn = _populated_table(tmp_path / "t.db", "CREATE TABLE t (id TEXT PRIMARY KEY)")
    schema = (
        "CREATE TABLE IF NOT EXISTS t (id TEXT PRIMARY KEY, must_have TEXT NOT NULL)",
    )

    with pytest.raises(UnsafeMigration) as excinfo:
        reconcile_additive_columns(conn, schema)

    assert "must_have" in str(excinfo.value)
    assert excinfo.value.code == "UNSAFE_MIGRATION"
    conn.close()


def test_the_refusal_alters_nothing(tmp_path):
    """All-or-nothing: a refused migration leaves the database untouched."""
    conn = _populated_table(tmp_path / "t.db", "CREATE TABLE t (id TEXT PRIMARY KEY)")
    schema = (
        "CREATE TABLE IF NOT EXISTS t ("
        " id TEXT PRIMARY KEY, ok TEXT, must_have TEXT NOT NULL)",
    )

    with pytest.raises(UnsafeMigration):
        reconcile_additive_columns(conn, schema)

    live = {row[1] for row in conn.execute("PRAGMA table_info(t)")}
    assert live == {"id"}
    conn.close()


def test_a_not_null_column_without_default_is_allowed_on_an_empty_table(tmp_path):
    conn = _populated_table(
        tmp_path / "t.db", "CREATE TABLE t (id TEXT PRIMARY KEY)", rows="SELECT 1"
    )
    schema = (
        "CREATE TABLE IF NOT EXISTS t (id TEXT PRIMARY KEY, must_have TEXT NOT NULL)",
    )

    assert reconcile_additive_columns(conn, schema)
    live = {row[1] for row in conn.execute("PRAGMA table_info(t)")}
    assert "must_have" in live
    conn.close()


def test_a_nullable_column_is_added_to_a_populated_table(tmp_path):
    conn = _populated_table(tmp_path / "t.db", "CREATE TABLE t (id TEXT PRIMARY KEY)")
    schema = ("CREATE TABLE IF NOT EXISTS t (id TEXT PRIMARY KEY, note TEXT)",)

    assert reconcile_additive_columns(conn, schema)
    conn.close()


def test_a_defaulted_column_is_added_to_a_populated_table(tmp_path):
    conn = _populated_table(tmp_path / "t.db", "CREATE TABLE t (id TEXT PRIMARY KEY)")
    schema = (
        "CREATE TABLE IF NOT EXISTS t (id TEXT PRIMARY KEY, version INTEGER NOT NULL DEFAULT 1)",
    )

    reconcile_additive_columns(conn, schema)
    value = conn.execute("SELECT version FROM t").fetchone()[0]
    assert value == 1
    conn.close()


# --- additive-only: the runner cannot discard data -------------------------


@pytest.mark.parametrize(
    "statement",
    [
        "DROP TABLE t",
        "ALTER TABLE t RENAME TO u",
        "ALTER TABLE t ALTER COLUMN c TYPE TEXT",
        "DELETE FROM t",
        "REPLACE INTO t (id) VALUES ('a')",
    ],
)
def test_a_destructive_statement_is_refused(statement):
    with pytest.raises(NonAdditiveStatement):
        classify(statement)


@pytest.mark.parametrize(
    "statement",
    [
        "CREATE TABLE IF NOT EXISTS t (id TEXT)",
        "CREATE UNIQUE INDEX IF NOT EXISTS i ON t (id)",
        "ALTER TABLE t ADD COLUMN c TEXT",
    ],
)
def test_an_additive_statement_is_admitted(statement):
    assert classify(statement) == "ADDITIVE"


def test_an_unrecognised_statement_is_refused_rather_than_guessed():
    with pytest.raises(NonAdditiveStatement):
        classify("VACUUM INTO 'copy.db'")


def test_apply_migrations_refuses_a_non_additive_step(tmp_path):
    conn = sqlite3.connect(tmp_path / "m.db")
    conn.row_factory = sqlite3.Row
    migrations = [Migration(1, "drop it", ("DROP TABLE t",))]

    with pytest.raises(NonAdditiveStatement):
        apply_migrations(conn, migrations, store_key="s")
    conn.close()


# --- ordered, recorded, at most once --------------------------------------


def _migration_conn(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def test_migrations_apply_in_version_order(tmp_path):
    conn = _migration_conn(tmp_path / "m.db")
    migrations = [
        Migration(2, "second", ("CREATE TABLE IF NOT EXISTS b (id TEXT)",)),
        Migration(1, "first", ("CREATE TABLE IF NOT EXISTS a (id TEXT)",)),
    ]

    assert apply_migrations(conn, migrations, store_key="s") == (1, 2)
    conn.close()


def test_an_applied_migration_is_not_reapplied(tmp_path):
    conn = _migration_conn(tmp_path / "m.db")
    migrations = [Migration(1, "only", ("CREATE TABLE IF NOT EXISTS a (id TEXT)",))]

    assert apply_migrations(conn, migrations, store_key="s") == (1,)
    assert apply_migrations(conn, migrations, store_key="s") == ()
    conn.close()


def test_applied_versions_are_recorded_per_store(tmp_path):
    conn = _migration_conn(tmp_path / "m.db")
    migrations = [Migration(1, "only", ("CREATE TABLE IF NOT EXISTS a (id TEXT)",))]

    apply_migrations(conn, migrations, store_key="store-a")

    assert applied_versions(conn, "store-a") == (1,)
    assert applied_versions(conn, "store-b") == ()
    conn.close()


def test_a_duplicate_version_is_refused(tmp_path):
    conn = _migration_conn(tmp_path / "m.db")
    migrations = [
        Migration(1, "a", ("CREATE TABLE IF NOT EXISTS a (id TEXT)",)),
        Migration(1, "b", ("CREATE TABLE IF NOT EXISTS b (id TEXT)",)),
    ]

    with pytest.raises(MigrationError):
        apply_migrations(conn, migrations, store_key="s")
    conn.close()


def test_the_recording_table_is_created_on_demand(tmp_path):
    conn = _migration_conn(tmp_path / "m.db")
    apply_migrations(conn, [], store_key="s")

    tables = {row[0] for row in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}
    assert "schema_migrations" in tables
    conn.close()


# --- the parser keeps a definition whole ----------------------------------


def test_a_check_constraint_with_commas_does_not_split_the_column(tmp_path):
    """A plain ``split(",")`` tears ``CHECK(role IN ('A','B'))`` in two."""
    schema = (
        "CREATE TABLE IF NOT EXISTS t (id TEXT PRIMARY KEY,"
        " role TEXT NOT NULL CHECK(role IN ('OWNER','ADMIN','MEMBER')))",
    )

    columns = declared_columns(schema)["t"]

    assert [name for name, _ in columns] == ["id", "role"]
    assert "('OWNER','ADMIN','MEMBER')" in dict(columns)["role"]


def test_table_constraints_are_not_read_as_columns(tmp_path):
    schema = (
        "CREATE TABLE IF NOT EXISTS t (a TEXT NOT NULL, b TEXT NOT NULL,"
        " PRIMARY KEY (a, b), UNIQUE (b))",
    )

    assert [name for name, _ in declared_columns(schema)["t"]] == ["a", "b"]


def test_missing_columns_ignores_tables_that_do_not_exist_yet(tmp_path):
    conn = sqlite3.connect(tmp_path / "m.db")
    conn.execute("CREATE TABLE IF NOT EXISTS present (id TEXT)")
    conn.commit()
    schema = (
        "CREATE TABLE IF NOT EXISTS present (id TEXT, extra TEXT)",
        "CREATE TABLE IF NOT EXISTS absent (id TEXT)",
    )

    assert missing_columns(conn, schema) == {"present": ["extra"]}
    conn.close()


def test_split_statements_splits_blocks_into_single_statements():
    block = "CREATE TABLE IF NOT EXISTS a (id TEXT); CREATE INDEX IF NOT EXISTS i ON a (id);"

    assert split_statements([block]) == [
        "CREATE TABLE IF NOT EXISTS a (id TEXT)",
        "CREATE INDEX IF NOT EXISTS i ON a (id)",
    ]


def test_the_migration_table_constant_is_additive():
    assert classify(MIGRATION_TABLE) == "ADDITIVE"


# ── row shape: the migration engine reads both dialects' rows ────────────────
#
# `durable.connect` opens psycopg with `row_factory=dict_row`, so an identical
# SELECT yields a mapping under PostgreSQL and a sequence under SQLite. Measured
# on `main` @ `f604495d`, every read site here was positional, so every
# PostgreSQL store connection raised `KeyError: 0` inside
# `reconcile_additive_columns` and the `persistence-contract` gate could not run
# a single node. The wrapper below is the row shape that produced that defect,
# reproduced over SQLite so the guard does not need a live server.


class _MappingCursor:
    """A cursor whose rows are mappings, as psycopg's ``dict_row`` yields."""

    def __init__(self, cursor) -> None:
        self._cursor = cursor

    def _reshape(self, row):
        if row is None:
            return None
        return {column[0]: row[index] for index, column in enumerate(self._cursor.description)}

    def fetchone(self):
        return self._reshape(self._cursor.fetchone())

    def fetchall(self):
        return [self._reshape(row) for row in self._cursor.fetchall()]


class _MappingConnection:
    """The connection surface the migration engine uses, with mapping rows."""

    def __init__(self, conn) -> None:
        self._conn = conn

    def execute(self, sql, params=()):
        return _MappingCursor(self._conn.execute(sql, params))


def test_the_reconciler_reads_mapping_rows_as_well_as_positional_ones(tmp_path):
    mapping_path = tmp_path / "mapping.db"
    positional_path = tmp_path / "positional.db"
    for path in (mapping_path, positional_path):
        _legacy_platform_db(path)

    positional_conn = sqlite3.connect(positional_path)
    mapping_conn = _MappingConnection(sqlite3.connect(mapping_path))

    expected = missing_columns(positional_conn, owm._SCHEMA)
    assert expected, "the fixture must be missing a declared column for parity to mean anything"
    assert missing_columns(mapping_conn, owm._SCHEMA) == expected

    assert reconcile_additive_columns(mapping_conn, owm._SCHEMA) == reconcile_additive_columns(
        positional_conn, owm._SCHEMA
    )
    assert missing_columns(mapping_conn, owm._SCHEMA) == {}


def test_recorded_versions_are_read_from_mapping_rows(tmp_path):
    conn = sqlite3.connect(tmp_path / "versions.db")
    store_key = "mapping_rows"

    applied = apply_migrations(
        conn,
        [Migration(1, "first", ("CREATE TABLE IF NOT EXISTS m (id TEXT)",))],
        store_key=store_key,
    )

    assert applied == (1,)
    assert applied_versions(_MappingConnection(conn), store_key) == (1,)
    conn.close()


def test_a_positional_read_would_raise_the_defect_this_guard_exists_for(tmp_path, monkeypatch):
    """Negative control: the pre-repair access shape must fail on these rows.

    Without this, the two nodes above could pass on an accessor that ignores the
    row shape entirely, and the guard would agree with itself rather than with
    the defect.
    """
    from persistence import schema_migrations

    path = tmp_path / "control.db"
    _legacy_platform_db(path)
    conn = sqlite3.connect(path)
    monkeypatch.setattr(schema_migrations, "_cell", lambda row, position, column: row[position])

    with pytest.raises(KeyError):
        missing_columns(_MappingConnection(conn), owm._SCHEMA)
    conn.close()

