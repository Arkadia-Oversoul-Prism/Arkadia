"""Ordered, recorded, additive-only schema migrations.

``CREATE TABLE IF NOT EXISTS`` creates a table and does nothing at all to one
that already exists, so a column added to a store's declared DDL in a later
revision is silently absent from every database created before it. The read
path then fails on its own historical data: ``OrganisationWorkspaceManager``
raises ``IndexError: No item with that key`` for a row whose table predates the
``version`` column, which reaches the caller as a 500 rather than a schema
error.

This module makes that class of drift repairable without ever being able to
lose data:

* :func:`apply_migrations` applies declared migrations in version order and
  records each one in ``schema_migrations``, so a migration runs once per
  database rather than once per process.
* :func:`reconcile_additive_columns` closes the gap that
  ``CREATE TABLE IF NOT EXISTS`` leaves, by deriving the missing columns from
  the DDL the store already declares. No store needs to hand-write an
  ``ALTER TABLE`` for it to be upgraded.
* Every statement either path will execute is classified as additive first.
  ``DROP``, ``RENAM``, ``REPLACE INTO`` and column retypes are refused, so a
  migration that could discard data cannot be expressed here at all - it must
  be a deliberate, separately authorised change.
"""
from __future__ import annotations

import dataclasses
import re
import time
from collections.abc import Mapping
from typing import Any, Iterable, Sequence

__all__ = [
    "ADDITIVE",
    "CURRENT",
    "MIGRATION_TABLE",
    "Migration",
    "MigrationError",
    "NonAdditiveStatement",
    "PENDING",
    "SchemaStatus",
    "UNKNOWN",
    "UnsafeMigration",
    "applied_versions",
    "apply_migrations",
    "declared_columns",
    "missing_columns",
    "pending_versions",
    "recorded_versions",
    "reconcile_additive_columns",
    "schema_status",
    "split_statements",
]

#: Where applied versions are recorded. Created on demand, never dropped.
MIGRATION_TABLE = """CREATE TABLE IF NOT EXISTS schema_migrations (
    store_key TEXT NOT NULL,
    version INTEGER NOT NULL,
    description TEXT NOT NULL,
    applied_at REAL NOT NULL,
    PRIMARY KEY (store_key, version)
)"""

#: Statement forms that add structure and cannot remove or rewrite a value.
_ADDITIVE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"^CREATE\s+TABLE\s+IF\s+NOT\s+EXISTS\b", re.IGNORECASE),
    re.compile(r"^CREATE\s+(?:UNIQUE\s+)?INDEX\s+IF\s+NOT\s+EXISTS\b", re.IGNORECASE),
    re.compile(r"^ALTER\s+TABLE\s+\w+\s+ADD\s+COLUMN\b", re.IGNORECASE),
)

#: Forms that are destructive even though they may parse as a variant of the above.
_DESTRUCTIVE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bDROP\b", re.IGNORECASE),
    re.compile(r"\bRENAM\w*\b", re.IGNORECASE),
    re.compile(r"\bREPLACE\b", re.IGNORECASE),
    re.compile(r"\bDELETE\b", re.IGNORECASE),
    re.compile(r"\bTRUNCATE\b", re.IGNORECASE),
    re.compile(r"\bALTER\s+COLUMN\b", re.IGNORECASE),
)


class MigrationError(Exception):
    """Base for every refusal this module raises."""

    code = "MIGRATION_ERROR"


class NonAdditiveStatement(MigrationError):
    """A statement would remove or rewrite existing data."""

    code = "NON_ADDITIVE_STATEMENT"


class UnsafeMigration(MigrationError):
    """An additive column cannot be added to a table that already holds rows."""

    code = "UNSAFE_MIGRATION"


@dataclasses.dataclass(frozen=True)
class Migration:
    """One ordered, additive step a store applies at most once."""

    version: int
    description: str
    statements: tuple[str, ...]


def split_statements(statements: Iterable[str]) -> list[str]:
    """Split declared DDL into single statements.

    Stores declare their DDL either one statement per entry or as one block
    holding many. ``sqlite3`` executes one statement per ``execute`` call, so
    both shapes must be split.
    """
    out: list[str] = []
    for entry in statements:
        for part in entry.split(";"):
            if part.strip():
                out.append(part.strip())
    return out


def classify(statements: str) -> str:
    """Return ``"ADDITIVE"`` or raise :class:`NonAdditiveStatement`.

    Classification is by form, not by intent: a statement the module does not
    recognise as additive is refused rather than guessed at.
    """
    text = statements.strip()
    for pattern in _DESTRUCTIVE_PATTERNS:
        if pattern.search(text):
            raise NonAdditiveStatement(
                f"refused a migration statement that is not additive: {text[:120]!r}"
            )
    for pattern in _ADDITIVE_PATTERNS:
        if pattern.match(text):
            return "ADDITIVE"
    raise NonAdditiveStatement(
        f"unrecognised migration statement, refused rather than guessed: {text[:120]!r}"
    )


def _normalise(statements: Sequence[str]) -> list[str]:
    out = split_statements(statements)
    for statement in out:
        classify(statement)
    return out


def _scalar(row: Any, index: int, name: str) -> Any:
    """One value from a row that may be positional or mapping-keyed.

    ``persistence.durable`` connects to PostgreSQL with ``row_factory=dict_row``,
    so ``row[0]`` raises ``KeyError: 0`` on that connection while the identical
    query returns a tuple on SQLite. Reading by name with a positional fallback
    keeps every derivation correct in both dialects instead of working in the one
    it was written against.
    """
    if isinstance(row, Mapping):
        return row[name]
    try:
        return row[name]
    except (IndexError, KeyError, TypeError):
        return row[index]


def _ensure_table(conn: Any) -> None:
    conn.execute(MIGRATION_TABLE)


def applied_versions(conn: Any, store_key: str) -> tuple[int, ...]:
    """The versions already recorded for this store, ascending."""
    _ensure_table(conn)
    rows = conn.execute(
        "SELECT version FROM schema_migrations WHERE store_key = ? ORDER BY version",
        (store_key,),
    ).fetchall()
    return tuple(_scalar(row, 0, "version") for row in rows)


def apply_migrations(
    conn: Any, migrations: Sequence[Migration], *, store_key: str
) -> tuple[int, ...]:
    """Apply every migration not yet recorded for ``store_key``, in version order.

    Returns the versions applied by this call, so a caller can report what moved
    rather than inferring it. A migration is recorded only after its statements
    have executed, and each is guarded by :func:`classify`, so the runner cannot
    be used to drop, rename or retype anything.
    """
    ordered = sorted(migrations, key=lambda m: m.version)
    versions = [m.version for m in ordered]
    if len(set(versions)) != len(versions):
        raise MigrationError(f"duplicate migration versions: {versions!r}")

    done = set(applied_versions(conn, store_key))
    applied: list[int] = []
    for migration in ordered:
        if migration.version in done:
            continue
        for statement in _normalise(migration.statements):
            conn.execute(statement)
        conn.execute(
            "INSERT INTO schema_migrations (store_key, version, description, applied_at)"
            " VALUES (?, ?, ?, ?)",
            (store_key, migration.version, migration.description, time.time()),
        )
        applied.append(migration.version)
    return tuple(applied)


# --- additive column reconciliation ---------------------------------------

_CREATE_TABLE = re.compile(
    r"CREATE\s+TABLE\s+IF\s+NOT\s+EXISTS\s+(\w+)\s*\((.*)\)\s*$",
    re.IGNORECASE | re.DOTALL,
)

#: Column definitions start with an identifier; table constraints start with a
#: keyword. Both can appear in the same body, so the head token decides.
_TABLE_CONSTRAINT = re.compile(
    r"^(?:PRIMARY\s+KEY|UNIQUE|CONSTRAINT|FOREIGN\s+KEY|CHECK)\b", re.IGNORECASE
)


def _split_definitions(body: str) -> list[str]:
    """Split a ``CREATE TABLE`` body on its top-level commas.

    A column definition can contain commas of its own (``CHECK(role IN
    ('OWNER','ADMIN'))``), so a plain ``split(",")`` tears the definition apart
    and the repair then emits invalid SQL. Depth counting keeps each definition
    whole.
    """
    out: list[str] = []
    depth = 0
    current: list[str] = []
    in_quote: str | None = None
    for char in body:
        if in_quote:
            current.append(char)
            if char == in_quote:
                in_quote = None
            continue
        if char in ("'", '"', "`"):
            in_quote = char
            current.append(char)
        elif char == "(":
            depth += 1
            current.append(char)
        elif char == ")":
            depth -= 1
            current.append(char)
        elif char == "," and depth == 0:
            out.append("".join(current))
            current = []
        else:
            current.append(char)
    if current:
        out.append("".join(current))
    return [part.strip() for part in out if part.strip()]


def declared_columns(schema: Sequence[str]) -> dict[str, list[tuple[str, str]]]:
    """Every ``(column, definition)`` a store's DDL declares, keyed by table."""
    out: dict[str, list[tuple[str, str]]] = {}
    for statement in split_statements(schema):
        match = _CREATE_TABLE.match(statement)
        if not match:
            continue
        table, body = match.group(1), match.group(2)
        columns: list[tuple[str, str]] = []
        for definition in _split_definitions(body):
            if _TABLE_CONSTRAINT.match(definition):
                continue
            name = definition.split()[0].strip('"`[]')
            columns.append((name, definition))
        out.setdefault(table, columns)
    return out


def _live_columns(conn: Any, table: str, *, dialect: str = "sqlite") -> set[str]:
    """The columns a table actually has, in either dialect."""
    if dialect == "postgres":
        rows = conn.execute(
            "SELECT column_name FROM information_schema.columns"
            " WHERE table_name = %s",
            (table,),
        ).fetchall()
        return {_scalar(row, 0, "column_name") for row in rows}
    rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
    return {_scalar(row, 1, "name") for row in rows}


def _row_count(conn: Any, table: str) -> int:
    row = conn.execute(f"SELECT COUNT(*) AS n FROM {table}").fetchone()
    return int(_scalar(row, 0, "n")) if row else 0


def _is_safe_addition(definition: str, *, rows: int) -> bool:
    """Whether this column can be added to a table that already holds ``rows``.

    An empty table can take any declared shape. A populated one can only take a
    column that is nullable or carries a ``DEFAULT``, because SQLite has no value
    to write into the existing rows otherwise. Anything else is refused rather
    than guessed, which is the difference between a migration and a data loss.
    """
    if rows == 0:
        return True
    upper = definition.upper()
    if "DEFAULT" in upper:
        return True
    return "NOT NULL" not in upper


def missing_columns(
    conn: Any, schema: Sequence[str], *, dialect: str = "sqlite"
) -> dict[str, list[str]]:
    """Columns the DDL declares that the live database does not have."""
    out: dict[str, list[str]] = {}
    for table, columns in declared_columns(schema).items():
        live = _live_columns(conn, table, dialect=dialect)
        if not live:
            continue
        absent = [name for name, _ in columns if name not in live]
        if absent:
            out[table] = absent
    return out


def reconcile_additive_columns(
    conn: Any, schema: Sequence[str], *, dialect: str = "sqlite"
) -> list[str]:
    """Add every declared-but-absent column, or refuse the whole set.

    This is the repair for ``CREATE TABLE IF NOT EXISTS`` being a no-op on an
    existing table. It runs against the DDL the store already declares, so no
    store has to maintain a second description of its own schema.

    Refusal is all-or-nothing: if one absent column cannot be added safely, the
    caller gets :class:`UnsafeMigration` naming it and nothing is altered, so a
    half-migrated database is not a reachable state.
    """
    declared = declared_columns(schema)
    absent = missing_columns(conn, schema, dialect=dialect)
    if not absent:
        return []

    planned: list[str] = []
    for table, names in absent.items():
        rows = _row_count(conn, table)
        definitions = dict(declared[table])
        for name in names:
            definition = definitions[name]
            if not _is_safe_addition(definition, rows=rows):
                raise UnsafeMigration(
                    f"{table}.{name} is declared {definition!r} and cannot be added to a"
                    f" table holding {rows} row(s): it is NOT NULL with no DEFAULT."
                    " Add a DEFAULT, or migrate the values in a separately"
                    " authorised change."
                )
            planned.append(f"ALTER TABLE {table} ADD COLUMN {definition}")

    for statement in planned:
        classify(statement)
    for statement in planned:
        conn.execute(statement)
    return planned


# --- currency reporting -----------------------------------------------------
#
# Everything above repairs a database. This section only reads one, because a
# repair that also reports is a repair you cannot safely run against production
# to find out whether it is needed. The distinction is load-bearing: the report
# must be safe to run against a live database, and it must be able to say
# "I do not know" rather than guess a comfortable answer.

#: Every declared shape is present and every declared migration is recorded.
CURRENT = "CURRENT"
#: At least one declared column or migration has not been applied yet.
PENDING = "PENDING"
#: The report cannot decide, so it abstains instead of reporting parity.
UNKNOWN = "UNKNOWN"

_RECORD_TABLE_NAME = "schema_migrations"


@dataclasses.dataclass(frozen=True)
class SchemaStatus:
    """What a database would still need, without touching it.

    ``record_present`` distinguishes "no migration was ever recorded here" from
    "no migration table exists yet". Both read as an empty version tuple, but
    only the first means the store has a history.
    """

    store_key: str
    state: str
    declared_tables: tuple[str, ...]
    applied_versions: tuple[int, ...]
    pending_versions: tuple[int, ...]
    missing_columns: dict[str, list[str]]
    record_present: bool

    @property
    def is_current(self) -> bool:
        return self.state == CURRENT

    def as_dict(self) -> dict[str, Any]:
        return {
            "store_key": self.store_key,
            "state": self.state,
            "declared_tables": list(self.declared_tables),
            "applied_versions": list(self.applied_versions),
            "pending_versions": list(self.pending_versions),
            "missing_columns": {
                table: list(names) for table, names in self.missing_columns.items()
            },
            "record_present": self.record_present,
        }


def _record_table_present(conn: Any, *, dialect: str) -> bool:
    if dialect == "postgres":
        rows = conn.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_name = %s",
            (_RECORD_TABLE_NAME,),
        ).fetchall()
        return bool(rows)
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name = ?",
        (_RECORD_TABLE_NAME,),
    ).fetchone()
    return row is not None


def recorded_versions(
    conn: Any, store_key: str, *, dialect: str = "sqlite"
) -> tuple[int, ...] | None:
    """Versions recorded for ``store_key``, or ``None`` when no record table exists.

    Unlike :func:`applied_versions` this never creates the record table, so it is
    safe to call against a database this process must not modify.
    """
    if not _record_table_present(conn, dialect=dialect):
        return None
    if dialect == "postgres":
        rows = conn.execute(
            "SELECT version FROM schema_migrations WHERE store_key = %s"
            " ORDER BY version",
            (store_key,),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT version FROM schema_migrations WHERE store_key = ?"
            " ORDER BY version",
            (store_key,),
        ).fetchall()
    return tuple(_scalar(row, 0, "version") for row in rows)


def pending_versions(
    conn: Any,
    migrations: Sequence[Migration],
    *,
    store_key: str,
    dialect: str = "sqlite",
) -> tuple[int, ...]:
    """Declared migration versions this database has not recorded yet."""
    done = set(recorded_versions(conn, store_key, dialect=dialect) or ())
    return tuple(sorted(m.version for m in migrations if m.version not in done))


def schema_status(
    conn: Any,
    schema: Sequence[str],
    *,
    store_key: str = "",
    migrations: Sequence[Migration] = (),
    dialect: str = "sqlite",
) -> SchemaStatus:
    """Report whether this database is current. Never writes.

    The state is derived from two independent sources: the DDL the store already
    declares (via :func:`missing_columns`) and the migrations it declares (via
    :func:`pending_versions`). Neither is a second description of the schema, so
    a store that changes its DDL changes this verdict with it.

    A caller that declares nothing - no tables and no migrations - is reported
    ``UNKNOWN`` rather than ``CURRENT``. Nothing was inspected, so nothing is
    claimed; the alternative is a check that passes because it looked at nothing.
    """
    declared = declared_columns(schema)
    if not declared and not migrations:
        return SchemaStatus(
            store_key=store_key,
            state=UNKNOWN,
            declared_tables=(),
            applied_versions=(),
            pending_versions=(),
            missing_columns={},
            record_present=_record_table_present(conn, dialect=dialect),
        )

    recorded = recorded_versions(conn, store_key, dialect=dialect)
    absent = missing_columns(conn, schema, dialect=dialect)
    outstanding = pending_versions(
        conn, migrations, store_key=store_key, dialect=dialect
    )
    state = PENDING if (absent or outstanding) else CURRENT
    return SchemaStatus(
        store_key=store_key,
        state=state,
        declared_tables=tuple(sorted(declared)),
        applied_versions=recorded or (),
        pending_versions=outstanding,
        missing_columns=absent,
        record_present=recorded is not None,
    )
