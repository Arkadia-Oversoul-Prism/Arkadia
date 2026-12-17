#!/usr/bin/env python3
"""Non-destructive import of the Engineering Lab SQLite store into PostgreSQL.

The Lab store writes to PostgreSQL when ``DATABASE_URL`` is set (see
``lab/engineering_lab/pg.py``). Records that accumulated in the SQLite store
before that switch still live in that file, and this script carries them across
without discarding anything:

* the SQLite source is opened ``mode=ro``, so this tool cannot mutate it;
* rows are inserted with ``ON CONFLICT DO NOTHING``, so an existing canonical
  row always wins and nothing is overwritten;
* nothing is deleted from either store;
* ``--inventory`` and ``--dry-run`` write nothing at all.

It cannot reach the SQLite file inside a running container. Export that file
first, then point ``--sqlite`` at the copy.

Usage::

    python scripts/lab_store_migration.py --inventory
    python scripts/lab_store_migration.py --dry-run --sqlite /tmp/export.db
    python scripts/lab_store_migration.py --apply   --sqlite /tmp/export.db
    python scripts/lab_store_migration.py --verify  --sqlite /tmp/export.db
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
import urllib.parse
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lab.engineering_lab import pg as lab_pg  # noqa: E402

DEFAULT_SQLITE = os.environ.get("SOLSPIRE_PROJECTS_DB") or os.path.join(
    os.environ.get("SOLSPIRE_DATA_DIR", "data"), "solspire_projects.db"
)


def open_source(path: str) -> sqlite3.Connection:
    """Open the SQLite store read-only. A missing file is a hard error."""
    if not os.path.isfile(path):
        raise SystemExit(f"sqlite store not found: {path}")
    uri = "file:" + urllib.parse.quote(os.path.abspath(path)) + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def source_tables(conn: sqlite3.Connection) -> list[str]:
    names = {
        row["name"]
        for row in conn.execute(
            "select name from sqlite_master where type='table'"
        ).fetchall()
    }
    return [t for t in lab_pg.table_names() if t in names]


def table_columns(conn: sqlite3.Connection, table: str) -> list[str]:
    return [row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()]


def inventory(conn: sqlite3.Connection) -> dict[str, Any]:
    report: dict[str, Any] = {"tables": {}, "totals": {"rows": 0, "tables": 0}}
    for table in source_tables(conn):
        rows = conn.execute(f"select * from {table}").fetchall()
        digest = hashlib.sha256()
        for row in rows:
            digest.update(json.dumps(dict(row), sort_keys=True, default=str).encode())
        report["tables"][table] = {
            "rows": len(rows),
            "columns": table_columns(conn, table),
            "content_sha256": digest.hexdigest(),
        }
        report["totals"]["rows"] += len(rows)
        report["totals"]["tables"] += 1
    return report


def _connect_target() -> Any:
    import psycopg

    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        raise SystemExit("DATABASE_URL is not configured; nothing to import into")
    return psycopg.connect(url)


def _target_keys(cur: Any, table: str, pk: str) -> set[tuple]:
    """Primary keys already present in the target, for conflict reporting."""
    cur.execute(f"select {pk} from {table}")
    return {(r[0],) for r in cur.fetchall()}


def plan(conn: sqlite3.Connection, cur: Any) -> dict[str, Any]:
    result: dict[str, Any] = {"insert": 0, "already_present": 0, "per_table": {}}
    for table in source_tables(conn):
        columns = table_columns(conn, table)
        rows = conn.execute(f"select * from {table}").fetchall()
        present = _target_keys(cur, table, columns[0])
        missing = [r for r in rows if (r[columns[0]],) not in present]
        result["per_table"][table] = {
            "source_rows": len(rows),
            "already_present": len(rows) - len(missing),
            "to_insert": len(missing),
        }
        result["insert"] += len(missing)
        result["already_present"] += len(rows) - len(missing)
    return result


def apply_import(conn: sqlite3.Connection, target: Any) -> dict[str, Any]:
    """Insert-if-absent, in one transaction. Never updates, never deletes."""
    result: dict[str, Any] = {"inserted": 0, "skipped": 0, "per_table": {}}
    with target as pg_conn:
        with pg_conn.transaction():
            cur = pg_conn.cursor()
            for statement in lab_pg.SCHEMA_STATEMENTS:
                cur.execute(statement)
            for table in source_tables(conn):
                columns = table_columns(conn, table)
                rows = conn.execute(f"select * from {table}").fetchall()
                placeholders = ", ".join(["%s"] * len(columns))
                sql = (
                    f"INSERT INTO {table} ({', '.join(columns)}) "
                    f"VALUES ({placeholders}) ON CONFLICT DO NOTHING"
                )
                inserted = 0
                for row in rows:
                    cur.execute(sql, tuple(row[c] for c in columns))
                    inserted += max(cur.rowcount, 0)
                result["per_table"][table] = {
                    "source_rows": len(rows),
                    "inserted": inserted,
                    "skipped": len(rows) - inserted,
                }
                result["inserted"] += inserted
                result["skipped"] += len(rows) - inserted
    return result


def verify(conn: sqlite3.Connection, target: Any) -> dict[str, Any]:
    """Every source primary key must exist in the target. No source row lost."""
    report: dict[str, Any] = {"missing": {}, "ok": True}
    with target as pg_conn:
        cur = pg_conn.cursor()
        for table in source_tables(conn):
            columns = table_columns(conn, table)
            pk = columns[0]
            source_keys = {r[pk] for r in conn.execute(f"select {pk} from {table}").fetchall()}
            cur.execute(f"select {pk} from {table}")
            target_keys = {r[0] for r in cur.fetchall()}
            absent = sorted(source_keys - target_keys, key=str)
            report[table] = {"source": len(source_keys), "target": len(target_keys),
                             "missing": len(absent)}
            if absent:
                report["ok"] = False
                report["missing"][table] = absent[:20]
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sqlite", default=DEFAULT_SQLITE)
    parser.add_argument("--inventory", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--manifest", default=None)
    args = parser.parse_args(argv)

    if not any((args.inventory, args.dry_run, args.apply, args.verify)):
        parser.error("choose at least one of --inventory/--dry-run/--apply/--verify")

    conn = open_source(args.sqlite)
    try:
        if args.inventory:
            report = inventory(conn)
            print(json.dumps(report, indent=2, sort_keys=True))
            if args.manifest:
                with open(args.manifest, "w", encoding="utf-8") as handle:
                    json.dump(report, handle, indent=2, sort_keys=True)
                print(f"\nmanifest written: {args.manifest}", file=sys.stderr)
            if report["totals"]["rows"] == 0:
                print("\nsource holds no Lab rows; nothing to migrate", file=sys.stderr)
        if args.dry_run:
            with _connect_target() as target:
                print(json.dumps(plan(conn, target.cursor()), indent=2, sort_keys=True))
        if args.apply:
            with _connect_target() as target:
                print(json.dumps(apply_import(conn, target), indent=2, sort_keys=True))
        if args.verify:
            with _connect_target() as target:
                result = verify(conn, target)
                print(json.dumps(result, indent=2, sort_keys=True))
                if not result["ok"]:
                    return 1
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
