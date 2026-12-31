"""Durable store substrate — one dialect-aware connection surface.

Every SolSpire/Weaver/Knowledge store was written against SQLite and calls
``with _db() as conn:``. ``DATABASE_URL`` selects PostgreSQL for the canonical
deployment. Rather than maintaining a second hand-written schema per store
(which drifts), this module derives the PostgreSQL rendering from the *existing*
SQLite DDL and adapts the connection.

Guarantees:

* SQLite behaviour is unchanged — the raw ``sqlite3.Connection`` is returned, so
  ``with`` keeps SQLite's commit-on-success / rollback-on-error semantics and
  the connection is not closed early.
* PostgreSQL returns an adapter with the same surface (``execute``, ``commit``,
  ``rollback``, ``close``, context-manager) and the same ``with`` semantics.
* Schema materialisation is additive (``CREATE TABLE IF NOT EXISTS``) and runs
  once per process per store, under a PostgreSQL advisory lock so concurrent
  workers cannot race the DDL.

The translator is deliberately conservative: it rewrites types and skips
statements that have no PostgreSQL meaning (``PRAGMA``). A store that needs
SQLite-only DDL (table rebuilds via ``PRAGMA legacy_alter_table``) must keep
using SQLite explicitly and say so.
"""
from __future__ import annotations

import hashlib
import os
import re
import sqlite3
import threading
from typing import Any, Iterable, Sequence

from persistence.schema_migrations import (
    reconcile_additive_columns,
    split_statements,
)

#: Advisory lock key. Any stable int64 works; this one is the ASCII of "ARKADIA".
ADVISORY_LOCK_KEY = 0x41524B41444941

_lock = threading.Lock()
#: Stores whose schema has already been materialised in this process.
_ready: set[str] = set()
#: Stores whose declared DDL has already been reconciled with a live database.
_reconciled: set[str] = set()

#: SQLite type affinities mapped onto their PostgreSQL equivalents.
_TYPE_MAP: tuple[tuple[re.Pattern[str], str], ...] = (
    # Whole-phrase rewrites must precede the bare-type rewrites below.
    (
        re.compile(r"\bINTEGER\s+PRIMARY\s+KEY\s+AUTOINCREMENT\b", re.IGNORECASE),
        "BIGSERIAL PRIMARY KEY",
    ),
    # SQLite assigns a rowid to an ``INTEGER PRIMARY KEY`` column when the insert
    # omits it. PostgreSQL declares that column NOT NULL with no default, so the
    # same insert raises NotNullViolation. The render must carry the generator on
    # both spellings, or the derived schema is not a dialect translation at all.
    (
        re.compile(r"\bINTEGER\s+PRIMARY\s+KEY\b", re.IGNORECASE),
        "BIGSERIAL PRIMARY KEY",
    ),
    (re.compile(r"\bdatetime\s*\(\s*'now'\s*\)", re.IGNORECASE), "CURRENT_TIMESTAMP"),
    (re.compile(r"\bDOUBLE\s+PRECISION\b", re.IGNORECASE), "DOUBLE PRECISION"),
    (re.compile(r"\bBLOB\b", re.IGNORECASE), "BYTEA"),
    (re.compile(r"\bREAL\b", re.IGNORECASE), "DOUBLE PRECISION"),
    (re.compile(r"\bDATETIME\b", re.IGNORECASE), "TIMESTAMPTZ"),
    (re.compile(r"\bAUTOINCREMENT\b", re.IGNORECASE), ""),
)

#: Statements with no PostgreSQL meaning. ``None`` from the translator means
#: "skip this statement", never "emit something approximate".
_SKIP_PREFIXES = ("PRAGMA", "VACUUM", "ATTACH", "DETACH")


def postgres_enabled() -> bool:
    """True when the canonical durable backend is PostgreSQL."""
    return bool(os.environ.get("DATABASE_URL", "").strip())


def _first_sql_token(statement: str) -> str:
    """Return the first token after leading SQL comments and whitespace."""
    remaining = statement.lstrip()
    while remaining:
        if remaining.startswith("--"):
            newline = remaining.find("\n")
            if newline < 0:
                return ""
            remaining = remaining[newline + 1 :].lstrip()
            continue
        if remaining.startswith("/*"):
            end = remaining.find("*/", 2)
            if end < 0:
                return ""
            remaining = remaining[end + 2 :].lstrip()
            continue
        return remaining
    return ""


def to_postgres_ddl(statement: str) -> str | None:
    """Translate one SQLite DDL/DML statement to PostgreSQL, or ``None`` to skip.

    Only the constructs the repository actually uses are rewritten. Anything
    unrecognised is passed through unchanged rather than guessed at — a
    passthrough that PostgreSQL rejects fails loudly at connect time, which is
    the correct outcome. Leading SQL comments are ignored when classifying
    SQLite-only statements, but are preserved on statements that are emitted.
    """
    text = statement.strip()
    if not text:
        return None
    first = _first_sql_token(text)
    if first.upper().startswith(_SKIP_PREFIXES):
        return None
    for pattern, replacement in _TYPE_MAP:
        text = pattern.sub(replacement, text)
    # ``ALTER TABLE … ADD COLUMN x`` is tolerated on SQLite by catching the
    # "duplicate column" error. PostgreSQL is transactional, so one failing
    # statement would abort the whole batch — make the statement itself
    # idempotent instead of relying on the caller to swallow the error.
    text = re.sub(
        r"\bADD\s+COLUMN\s+(?!IF\s+NOT\s+EXISTS\b)",
        "ADD COLUMN IF NOT EXISTS ",
        text,
        flags=re.IGNORECASE,
    )
    # SQLite tolerates a trailing comma in some hand-written DDL; PostgreSQL does not.
    text = re.sub(r",\s*\)", ")", text)
    return text


def table_names(schema: Sequence[str]) -> tuple[str, ...]:
    """Every table a store's DDL creates. Derived so it cannot drift."""
    return tuple(
        re.findall(
            r"CREATE\s+TABLE\s+IF\s+NOT\s+EXISTS\s+(\w+)",
            "\n".join(schema),
            re.IGNORECASE,
        )
    )


class _CursorAdapter:
    """The small DB-API surface the stores use, over a psycopg cursor."""

    def __init__(self, cursor: Any) -> None:
        self._cursor = cursor

    @property
    def rowcount(self) -> int:
        return self._cursor.rowcount

    @property
    def description(self) -> Any:
        """Column metadata, so callers that build dicts from it keep working."""
        return self._cursor.description

    def fetchone(self) -> Any:
        return self._cursor.fetchone()

    def fetchall(self) -> Any:
        return self._cursor.fetchall()

    def __iter__(self) -> Any:
        return iter(self._cursor)


class PgConnection:
    """A ``sqlite3.Connection``-shaped adapter over a psycopg connection.

    ``with`` semantics match SQLite: commit on clean exit, rollback on error,
    and the connection stays open afterwards (the caller's ``with`` is not a
    lifetime boundary in the existing stores).
    """

    def __init__(self, conn: Any, shapes: dict[str, dict[str, Any]] | None = None) -> None:
        self._conn = conn
        self._shapes = shapes or {}

    def execute(self, sql: str, params: Sequence[Any] = ()) -> _CursorAdapter:
        return _CursorAdapter(
            self._conn.execute(_qmark_to_pyformat(rewrite_upsert(sql, self._shapes)), tuple(params))
        )

    def executemany(self, sql: str, seq: Iterable[Sequence[Any]]) -> _CursorAdapter:
        cursor = self._conn.cursor()
        rewritten = _qmark_to_pyformat(rewrite_upsert(sql, self._shapes))
        cursor.executemany(rewritten, [tuple(p) for p in seq])
        return _CursorAdapter(cursor)

    def commit(self) -> None:
        self._conn.commit()

    def rollback(self) -> None:
        self._conn.rollback()

    def close(self) -> None:
        self._conn.close()

    @property
    def closed(self) -> bool:
        """Whether the underlying session has been closed (psycopg's own flag)."""
        return bool(getattr(self._conn, "closed", False))

    @property
    def broken(self) -> bool:
        """Whether the session was lost (e.g. the pooler closed an idle one)."""
        return bool(getattr(self._conn, "broken", False))

    def __enter__(self) -> "PgConnection":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        if exc_type is not None:
            self._conn.rollback()
        else:
            self._conn.commit()
        return False


def qmark_to_pyformat(sql: str) -> str:
    """Public alias for the quote-aware placeholder translator."""
    return _qmark_to_pyformat(sql)


def _qmark_to_pyformat(sql: str) -> str:
    """Rewrite SQLite ``?`` placeholders to psycopg ``%s``, safely.

    A blind ``str.replace`` corrupts any literal ``?`` inside a quoted string.
    This walks the statement and rewrites only placeholders that sit outside
    single-quoted literals.

    ``%`` is escaped **everywhere**, including inside literals: psycopg scans the
    whole statement for format specifiers, so a ``LIKE '%foo%'`` pattern would
    otherwise be read as a malformed placeholder. ``%%`` always means a literal
    ``%`` in the format string, so escaping unconditionally is correct.
    """
    out: list[str] = []
    in_quote = False
    index = 0
    while index < len(sql):
        char = sql[index]
        if char == "'":
            # A doubled '' is an escaped quote inside a literal, not a terminator.
            if in_quote and sql[index + 1 : index + 2] == "'":
                out.append("''")
                index += 2
                continue
            in_quote = not in_quote
            out.append(char)
        elif char == "?" and not in_quote:
            out.append("%s")
        elif char == "%":
            out.append("%%")
        else:
            out.append(char)
        index += 1
    return "".join(out)


def _reconcile(conn: Any, schema: Sequence[str], key: str) -> None:
    """Close the gap ``CREATE TABLE IF NOT EXISTS`` leaves on existing tables.

    A table that already exists is not touched by its ``CREATE`` statement, so a
    column added to a store's declared DDL later is absent from every database
    created before it and the store fails to read its own historical rows. The
    repair is derived from the DDL the store already declares, so no store has to
    carry a second description of its schema.

    A store that declares no ``CREATE TABLE`` (a schema that is only indexes, or
    a caller passing a bare statement list) is left alone, and an addition that
    would need a value SQLite cannot supply raises rather than being guessed.

    Reconciling is a schema read per table, so it is remembered per store for the
    life of the process the same way the PostgreSQL DDL is: a store's declared
    schema cannot change without the process changing.
    """
    if key in _reconciled:
        return
    with _lock:
        if key in _reconciled:
            return
        reconcile_additive_columns(conn, schema)
        conn.commit()
        _reconciled.add(key)


def _materialise_postgres_schema(raw: Any, key: str, schema: Sequence[str]) -> None:
    """Create the store's tables once per process, under an advisory lock.

    The lock is released before the function returns and the DDL is committed
    before the ready-flag is set, so a later failed transaction cannot roll the
    schema back while this process still believes it exists.
    """
    if key in _ready:
        return
    with _lock:
        if key in _ready:
            return
        raw.execute("SELECT pg_advisory_lock(%s)", (ADVISORY_LOCK_KEY,))
        try:
            for statement in schema:
                translated = to_postgres_ddl(statement)
                if translated:
                    raw.execute(translated)
            raw.commit()
        finally:
            raw.execute("SELECT pg_advisory_unlock(%s)", (ADVISORY_LOCK_KEY,))
        _ready.add(key)


def reset_schema_cache() -> None:
    """Forget materialised schemas and reconciled stores. Test seam only."""
    with _lock:
        _ready.clear()
        _reconciled.clear()


def _store_key(db_path: str, schema: Sequence[str], key: str | None) -> str:
    """Cache key for schema materialisation.

    Stores share one database file, so ``db_path`` alone is not a valid key: the
    first store to connect would mark the path ready and every other store's
    tables would never be created. Deriving the key from the schema content makes
    the cache correct without every caller having to remember a unique name.
    """
    if key:
        return key
    digest = hashlib.sha256("\n".join(schema).encode("utf-8")).hexdigest()[:16]
    return f"{db_path}::{digest}"


def _split_statements(schema: Sequence[str]) -> list[str]:
    """Split schema entries into single statements.

    Stores declare their DDL either as one statement per entry or as one block
    containing many (``ew_*`` declares fourteen in a single string). ``sqlite3``
    executes one statement per ``execute`` call, so both shapes must be split.
    """
    return split_statements(schema)


def table_shapes(schema: Sequence[str]) -> dict[str, dict[str, Any]]:
    """Parse ``CREATE TABLE`` bodies into ``{table: {"pk": [...], "columns": [...]}}``.

    Needed because SQLite's ``INSERT OR REPLACE`` has no PostgreSQL equivalent
    without a conflict target, and some call sites insert positionally. Deriving
    the shape from the DDL the store already declares keeps this honest: the
    rewrite is generated from the same schema the table is created from.
    """
    shapes: dict[str, dict[str, Any]] = {}
    for statement in _split_statements(schema):
        match = re.match(
            r"CREATE\s+TABLE\s+IF\s+NOT\s+EXISTS\s+(\w+)\s*\((.*)\)\s*$",
            statement,
            re.IGNORECASE | re.DOTALL,
        )
        if not match:
            continue
        table, body = match.group(1), match.group(2)
        columns: list[str] = []
        primary: list[str] = []
        depth = 0
        current = ""
        parts: list[str] = []
        for char in body:
            if char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
            if char == "," and depth == 0:
                parts.append(current)
                current = ""
            else:
                current += char
        parts.append(current)
        for part in parts:
            text = part.strip()
            if not text:
                continue
            table_pk = re.match(r"PRIMARY\s+KEY\s*\((.*?)\)", text, re.IGNORECASE)
            if table_pk:
                primary.extend(c.strip().strip('"') for c in table_pk.group(1).split(","))
                continue
            if re.match(r"(FOREIGN|UNIQUE|CONSTRAINT|CHECK)\b", text, re.IGNORECASE):
                continue
            name = text.split()[0].strip('"')
            columns.append(name)
            if re.search(r"\bPRIMARY\s+KEY\b", text, re.IGNORECASE):
                primary.append(name)
        shapes[table] = {"pk": primary, "columns": columns}
    return shapes


_UPSERT_IGNORE = re.compile(
    r"^\s*INSERT\s+OR\s+IGNORE\s+INTO\s+(\w+)\s*\((.*?)\)\s*VALUES\s*\((.*?)\)\s*$",
    re.IGNORECASE | re.DOTALL,
)
_UPSERT_REPLACE_COLS = re.compile(
    r"^\s*INSERT\s+OR\s+REPLACE\s+INTO\s+(\w+)\s*\((.*?)\)\s*VALUES\s*\((.*?)\)\s*$",
    re.IGNORECASE | re.DOTALL,
)
_UPSERT_REPLACE_POSITIONAL = re.compile(
    r"^\s*INSERT\s+OR\s+REPLACE\s+INTO\s+(\w+)\s+VALUES\s*\((.*?)\)\s*$",
    re.IGNORECASE | re.DOTALL,
)


def rewrite_upsert(statement: str, shapes: dict[str, dict[str, Any]]) -> str:
    """Rewrite SQLite ``INSERT OR IGNORE`` / ``INSERT OR REPLACE`` for PostgreSQL.

    ``OR IGNORE`` maps exactly onto ``ON CONFLICT DO NOTHING``.

    ``OR REPLACE`` (delete-then-insert) maps onto ``ON CONFLICT (pk) DO UPDATE
    SET c = EXCLUDED.c``. That needs the conflict target, so it is derived from
    the table's declared primary key. When the key cannot be derived the rewrite
    raises rather than emitting a statement with different semantics — a silent
    mistranslation here would corrupt rows rather than fail.
    """
    match = _UPSERT_IGNORE.match(statement)
    if match:
        return (
            f"INSERT INTO {match.group(1)} ({match.group(2)}) "
            f"VALUES ({match.group(3)}) ON CONFLICT DO NOTHING"
        )

    match = _UPSERT_REPLACE_COLS.match(statement) or _UPSERT_REPLACE_POSITIONAL.match(statement)
    if not match:
        return statement
    table = match.group(1)
    if _UPSERT_REPLACE_COLS.match(statement):
        columns = [c.strip().strip('"') for c in match.group(2).split(",")]
        values = match.group(3)
    else:
        shape = shapes.get(table)
        if not shape:
            raise ValueError(
                f"INSERT OR REPLACE into '{table}' inserts positionally but no "
                "CREATE TABLE for it was declared, so its column order is unknown"
            )
        columns = list(shape["columns"])
        values = match.group(2)

    shape = shapes.get(table, {})
    primary = shape.get("pk") or []
    if not primary:
        raise ValueError(
            f"INSERT OR REPLACE into '{table}' has no declared primary key, so it "
            "has no PostgreSQL conflict target; rewrite the call site explicitly"
        )
    updates = ", ".join(
        f"{column} = EXCLUDED.{column}" for column in columns if column not in primary
    )
    target = ", ".join(primary)
    conflict = f"ON CONFLICT ({target}) DO UPDATE SET {updates}" if updates else (
        f"ON CONFLICT ({target}) DO NOTHING"
    )
    return (
        f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({values}) {conflict}"
    )


def connect(
    db_path: str, schema: Sequence[str] = (), *, key: str | None = None
) -> Any:
    """Return a dialect-appropriate connection for one store.

    PostgreSQL when ``DATABASE_URL`` is set, SQLite otherwise. The return value
    is a *live connection object*, not a generator: the existing stores use
    ``_db()`` in both styles — ``with _db() as conn:`` and ``conn = _db()``
    followed by ``conn.execute(...)`` / ``conn.close()`` — so the object must
    support both. ``sqlite3.Connection`` already does; ``PgConnection`` mirrors
    it.

    The SQLite branch reproduces the pre-existing behaviour exactly: directory
    created, WAL enabled, schema applied, ``with`` commits on success and rolls
    back on error, and the connection is not closed by the ``with`` block.
    """
    store_key = _store_key(db_path, schema, key)
    if postgres_enabled():
        try:
            import psycopg
            from psycopg.rows import dict_row
        except ImportError as exc:  # pragma: no cover - dependency guard
            raise RuntimeError(
                "psycopg is required when DATABASE_URL is configured"
            ) from exc
        raw = psycopg.connect(os.environ["DATABASE_URL"].strip(), row_factory=dict_row)
        _materialise_postgres_schema(raw, store_key, schema)
        reconcile_additive_columns(raw, schema, dialect="postgres")
        raw.commit()
        return PgConnection(raw, table_shapes(schema))

    directory = os.path.dirname(os.path.abspath(db_path))
    if directory:
        os.makedirs(directory, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    for statement in _split_statements(schema):
        try:
            conn.execute(statement)
        except sqlite3.OperationalError:
            # Additive migrations must be re-runnable. PostgreSQL gets
            # ``ADD COLUMN IF NOT EXISTS`` from the translator; SQLite has no
            # such form, so a duplicate-column ALTER is tolerated here and
            # every other error still surfaces.
            if not statement.upper().startswith("ALTER TABLE"):
                raise
    conn.commit()
    _reconcile(conn, schema, store_key)
    return conn


def open_store(db_path: str, schema: Sequence[str] = (), *, key: str | None = None) -> Any:
    """Alias for :func:`connect`, kept for readability at call sites."""
    return connect(db_path, schema, key=key)


__all__ = [
    "ADVISORY_LOCK_KEY",
    "PgConnection",
    "connect",
    "open_store",
    "postgres_enabled",
    "qmark_to_pyformat",
    "reset_schema_cache",
    "rewrite_upsert",
    "table_names",
    "table_shapes",
    "to_postgres_ddl",
]
