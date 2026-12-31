"""Directive capability 15, second slice: a database can report its currency.

The migration repair (``persistence.schema_migrations``) upgrades a database when
a store connects. That left the prior question unanswerable: *does this database
need upgrading?* Without it there is no deployment-time migration check, and no
way to distinguish "already current" from "the repair silently did nothing".

Two properties are load-bearing and each has a negative control below:

* the report **never writes**, proven against a file made read-only on disk and
  by comparing the database's bytes across the call;
* the report **abstains** rather than reporting parity when it was given nothing
  to inspect, because a check that passes on an empty input is not a check.

The defect this slice repairs is also pinned directly: two stores hand-wrote
``ALTER TABLE`` for columns that were missing from their own ``CREATE TABLE``
declaration, so no derived report could see them. The declaration is now the
single description, and a re-introduced hand-written ``ALTER`` reddens
``test_the_stores_declare_every_column_they_read``.
"""
from __future__ import annotations

import hashlib
import os
import re
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))

from persistence.schema_migrations import (  # noqa: E402
    CURRENT,
    MIGRATION_TABLE,
    PENDING,
    UNKNOWN,
    Migration,
    apply_migrations,
    declared_columns,
    pending_versions,
    recorded_versions,
    schema_status,
)
from solspire import project_manager, project_store  # noqa: E402

import schema_status as cli  # noqa: E402

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _digest(path: str) -> str:
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


@pytest.fixture()
def legacy_db(tmp_path):
    """A database as an earlier revision of this repository would have left it.

    ``project_repositories`` predates the four authorization columns and
    ``projects`` predates ``owner_uid``/``deleted_at`` - the exact shapes the two
    stores used to repair with a hand-written ``ALTER``.
    """
    path = str(tmp_path / "legacy.db")
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE projects (id TEXT PRIMARY KEY, name TEXT NOT NULL,"
        " status TEXT NOT NULL DEFAULT 'active', created_at REAL NOT NULL,"
        " updated_at REAL NOT NULL, metadata TEXT NOT NULL DEFAULT '{}',"
        " conversations TEXT NOT NULL DEFAULT '[]')"
    )
    conn.execute(
        "INSERT INTO projects (id, name, status, created_at, updated_at)"
        " VALUES ('p1', 'Legacy', 'active', 1.0, 2.0)"
    )
    conn.execute(
        "CREATE TABLE project_repositories (id TEXT PRIMARY KEY,"
        " project_id TEXT NOT NULL, owner TEXT NOT NULL, repo TEXT NOT NULL,"
        " branch TEXT NOT NULL DEFAULT 'main', label TEXT NOT NULL DEFAULT '',"
        " created_at REAL NOT NULL)"
    )
    conn.execute(
        "INSERT INTO project_repositories (id, project_id, owner, repo, created_at)"
        " VALUES ('r1', 'p1', 'Arkadia-Oversoul-Prism', 'Arkadia', 3.0)"
    )
    conn.commit()
    conn.close()
    return path


# --- the defect, and its repair ---------------------------------------------


def test_a_legacy_database_is_reported_pending_with_the_columns_it_lacks(legacy_db):
    conn = sqlite3.connect(legacy_db)
    try:
        status = schema_status(
            conn, project_store.declared_schema(), store_key="project_store"
        )
    finally:
        conn.close()

    assert status.state == PENDING
    assert set(status.missing_columns["project_repositories"]) == {
        "verified_state",
        "verified_at",
        "verified_permissions",
        "default_branch",
    }
    assert set(status.missing_columns["projects"]) == {"owner_uid", "deleted_at"}


def test_the_report_does_not_change_one_byte_of_the_database_it_inspects(legacy_db):
    before = _digest(legacy_db)
    conn = sqlite3.connect(legacy_db)
    try:
        schema_status(conn, project_store.declared_schema(), store_key="project_store")
    finally:
        conn.close()
    assert _digest(legacy_db) == before

    # The record table is created by the repair path, never by the report. A
    # report that created it would be a write dressed as a read.
    conn = sqlite3.connect(legacy_db)
    try:
        assert recorded_versions(conn, "project_store") is None
        row = conn.execute(
            "SELECT name FROM sqlite_master WHERE name = 'schema_migrations'"
        ).fetchone()
    finally:
        conn.close()
    assert row is None


def test_the_report_runs_against_a_read_only_file_and_still_reaches_a_verdict(legacy_db):
    """Structural proof that the report cannot write: the file is not writable."""
    os.chmod(legacy_db, 0o444)
    try:
        conn = sqlite3.connect(f"file:{legacy_db}?mode=ro", uri=True)
        try:
            status = schema_status(
                conn, project_store.declared_schema(), store_key="project_store"
            )
        finally:
            conn.close()
    finally:
        os.chmod(legacy_db, 0o644)
    assert status.state == PENDING


def test_the_real_store_migrates_the_legacy_database_and_then_reports_current(legacy_db):
    conn = sqlite3.connect(legacy_db)
    try:
        project_store._migrate(conn)
        conn.commit()
        status = schema_status(
            conn, project_store.declared_schema(), store_key="project_store"
        )
        rows = conn.execute("SELECT id, name FROM projects").fetchall()
        repos = conn.execute("SELECT id, owner FROM project_repositories").fetchall()
    finally:
        conn.close()

    assert status.state == CURRENT, status.missing_columns
    assert rows == [("p1", "Legacy")]
    assert repos == [("r1", "Arkadia-Oversoul-Prism")]


def test_ensure_projects_table_alone_brings_the_root_table_current(legacy_db):
    conn = sqlite3.connect(legacy_db)
    try:
        project_manager.ensure_projects_table(conn)
        conn.commit()
        status = schema_status(
            conn, project_manager.declared_schema(), store_key="projects"
        )
        columns = {row[1] for row in conn.execute("PRAGMA table_info(projects)")}
    finally:
        conn.close()

    assert status.state == CURRENT
    assert {"owner_uid", "deleted_at"} <= columns


# --- abstention and the two independent sources ------------------------------


def test_an_empty_declaration_is_unknown_rather_than_current(tmp_path):
    conn = sqlite3.connect(str(tmp_path / "empty.db"))
    try:
        status = schema_status(conn, [], store_key="nothing")
    finally:
        conn.close()
    assert status.state == UNKNOWN
    assert status.state != CURRENT
    assert status.declared_tables == ()


def test_a_declared_migration_that_was_never_applied_is_pending(tmp_path):
    schema = ("CREATE TABLE IF NOT EXISTS things (id TEXT PRIMARY KEY, note TEXT)",)
    migrations = (
        Migration(1, "create things", schema),
        Migration(2, "note column", ("ALTER TABLE things ADD COLUMN colour TEXT",)),
    )
    conn = sqlite3.connect(str(tmp_path / "m.db"))
    try:
        for statement in schema:
            conn.execute(statement)
        conn.commit()

        before = schema_status(
            conn, schema, store_key="things", migrations=migrations
        )
        assert before.state == PENDING
        assert before.pending_versions == (1, 2)
        assert before.record_present is False

        applied = apply_migrations(conn, migrations, store_key="things")
        conn.commit()
        after = schema_status(
            conn, schema, store_key="things", migrations=migrations
        )
    finally:
        conn.close()

    assert applied == (1, 2)
    assert after.state == CURRENT
    assert after.pending_versions == ()
    assert after.record_present is True
    assert after.applied_versions == (1, 2)


def test_pending_versions_is_scoped_to_its_own_store(tmp_path):
    schema = ("CREATE TABLE IF NOT EXISTS things (id TEXT PRIMARY KEY)",)
    migrations = (Migration(1, "create things", schema),)
    conn = sqlite3.connect(str(tmp_path / "scope.db"))
    try:
        for statement in schema:
            conn.execute(statement)
        apply_migrations(conn, migrations, store_key="store_a")
        conn.commit()
        assert pending_versions(conn, migrations, store_key="store_a") == ()
        assert pending_versions(conn, migrations, store_key="store_b") == (1,)
    finally:
        conn.close()


# --- the declaration is the single description -------------------------------


def test_the_stores_declare_every_column_they_read():
    """No hand-written ``ALTER`` may carry a column the declaration omits.

    A column added by hand is invisible to every derived verdict, so the store
    would report CURRENT while failing to read its own rows. This is the guard
    for that class, and it is a negative control for the two repairs above: put
    either ``ALTER`` back and this reddens.
    """
    declared = declared_columns(project_store.declared_schema())
    assert {"owner_uid", "deleted_at"} <= {
        name for name, _ in declared["projects"]
    }
    assert {
        "verified_state",
        "verified_at",
        "verified_permissions",
        "default_branch",
    } <= {name for name, _ in declared["project_repositories"]}

    for module in (project_store, project_manager):
        with open(module.__file__, encoding="utf-8") as handle:
            source = handle.read()
        hand_written = re.findall(r"ALTER\s+TABLE\s+\w+\s+ADD\s+COLUMN", source)
        assert hand_written == [], (
            f"{module.__name__} hand-writes {hand_written!r}; declare the column in"
            " _SCHEMA so the currency report can see it"
        )


# --- the CLI, which is what a deployment check consumes ----------------------


def test_cli_reports_current_for_a_migrated_database(legacy_db, capsys):
    conn = sqlite3.connect(legacy_db)
    try:
        project_store._migrate(conn)
        conn.commit()
    finally:
        conn.close()

    code = cli.main(["--store", "project_store", "--db", legacy_db, "--json"])
    payload = capsys.readouterr().out
    assert code == 0
    assert '"state": "CURRENT"' in payload


def test_cli_exits_one_for_a_pending_database(legacy_db, capsys):
    code = cli.main(["--store", "project_store", "--db", legacy_db])
    assert code == 1
    assert "PENDING" in capsys.readouterr().out


def test_cli_exits_two_when_the_database_is_absent(tmp_path, capsys):
    code = cli.main(["--store", "projects", "--db", str(tmp_path / "absent.db")])
    out = capsys.readouterr().out
    assert code == 2
    assert "UNKNOWN" in out


def test_cli_exits_three_for_a_usage_error(tmp_path):
    code = cli.main(["--db", str(tmp_path / "x.db")])
    assert code == 3


def test_the_cli_derives_each_shape_from_its_store_instead_of_restating_it():
    """A second description of a schema drifts, and a drifted check is vacuous."""
    assert cli.STORES["project_store"]()[1] == project_store.declared_schema()
    assert cli.STORES["projects"]()[1] == project_manager.declared_schema()

    with open(
        os.path.join(REPO_ROOT, "scripts", "schema_status.py"), encoding="utf-8"
    ) as handle:
        source = handle.read()
    assert "CREATE TABLE" not in source, "the report must not declare a schema"
    assert MIGRATION_TABLE.split("(")[0].split()[-1] not in source.replace(
        "persistence.schema_migrations", ""
    ), "the record table name belongs to the substrate, not to the report"


# --- the report must be correct on the row factory the deployment uses -------


class _MappingRowCursor:
    """A cursor whose rows are keyed, like psycopg's ``dict_row``."""

    def __init__(self, cursor):
        self._cursor = cursor

    def _names(self):
        return [description[0] for description in self._cursor.description or ()]

    def fetchall(self):
        names = self._names()
        return [dict(zip(names, row)) for row in self._cursor.fetchall()]

    def fetchone(self):
        row = self._cursor.fetchone()
        return None if row is None else dict(zip(self._names(), row))


class _MappingRowConnection:
    """A SQLite connection that reports rows the way PostgreSQL is connected."""

    def __init__(self, connection):
        self._connection = connection

    def execute(self, statement, parameters=()):
        return _MappingRowCursor(self._connection.execute(statement, parameters))


def test_the_report_reads_rows_by_name_because_the_deployment_does_not_use_tuples():
    """``persistence.durable`` connects to PostgreSQL with ``row_factory=dict_row``.

    Every SQLite test in this file passed while ``_live_columns`` raised
    ``KeyError: 0`` on that connection, because ``row[0]`` is a positional read
    and a ``dict_row`` row has no key ``0``. The failure was found by CI's
    PostgreSQL job, not by anything here, so the shape is now pinned: the whole
    derivation runs against a mapping-row connection and must agree with the
    tuple-row one.
    """
    connection = sqlite3.connect(":memory:")
    project_store._migrate(connection)

    tuple_status = schema_status(connection, project_store.declared_schema(), store_key="project_store")
    mapped_status = schema_status(
        _MappingRowConnection(connection),
        project_store.declared_schema(),
        store_key="project_store",
    )

    assert tuple_status.state == CURRENT
    assert mapped_status.state == tuple_status.state
    assert mapped_status.missing_columns == tuple_status.missing_columns
    assert mapped_status.applied_versions == tuple_status.applied_versions
    assert recorded_versions(
        _MappingRowConnection(connection), "project_store"
    ) == recorded_versions(connection, "project_store")


def test_a_mapping_row_connection_reports_a_pending_database_pending(legacy_db):
    """The same property on the state that matters: a real verdict, not a crash."""
    connection = sqlite3.connect(legacy_db)
    status = schema_status(
        _MappingRowConnection(connection),
        project_store.declared_schema(),
        store_key="project_store",
    )
    assert status.state == PENDING
    assert "verified_state" in status.missing_columns["project_repositories"]
    assert status.pending_versions == ()
