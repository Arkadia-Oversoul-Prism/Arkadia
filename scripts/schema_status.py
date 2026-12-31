#!/usr/bin/env python
"""Report whether a database's schema is current. Read-only.

The repair path (``persistence.schema_migrations``) upgrades a database when a
store connects. Nothing could answer the prior question - *does this database
need upgrading?* - so there was no way to check a database before deploying
against it, and no way to tell "already current" from "the repair silently did
nothing".

This is that check. It opens the database read-only (``mode=ro``), so it cannot
alter the thing it inspects, and it derives the expected shape from the stores'
own declarations rather than from a second description kept here.

Exit codes are the interface a deployment check consumes:

===  ==========================================================
0    every requested store is CURRENT
1    at least one store is PENDING (a migration would do work)
2    at least one store is UNKNOWN (nothing was inspected, so
     nothing is claimed)
3    the report itself could not run (bad arguments, IO error)
===  ==========================================================
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from typing import Any, Callable

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from persistence.schema_migrations import (  # noqa: E402
    CURRENT,
    PENDING,
    UNKNOWN,
    schema_status,
)

#: ``name -> (db path, declared schema, store key)``. The *names* are declared
#: here because a report has to be asked about something; the *shapes* are
#: imported from the stores, so a store that changes its DDL changes the verdict.
StoreResolver = Callable[[], tuple[str, tuple[str, ...], str]]


def _resolve(name: str) -> StoreResolver:
    def resolve() -> tuple[str, tuple[str, ...], str]:
        if name == "organisation_workspaces":
            from solspire import organisation_workspace_manager as store

            return store._DB_PATH, store._SCHEMA, "organisation_workspaces_v1"
        if name == "work_events":
            from solspire import workevent_manager as store

            return store._DB_PATH, store._SCHEMA, "work_events"
        if name == "projects":
            from solspire import project_manager as store

            return store._DB_PATH, store.declared_schema(), "projects"
        if name == "project_store":
            from solspire import project_store as store

            return store._DB_PATH, store.declared_schema(), "project_store"
        raise KeyError(name)

    return resolve


STORES: dict[str, StoreResolver] = {
    name: _resolve(name)
    for name in ("organisation_workspaces", "work_events", "projects", "project_store")
}


def _open_read_only(path: str) -> Any:
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def report_one(name: str, *, db_path: str | None = None) -> dict[str, Any]:
    """Status for one store, never mutating the database."""
    path, schema, store_key = STORES[name]()
    if db_path:
        path = db_path
    if not os.path.exists(path):
        return {
            "store": name,
            "database": path,
            "store_key": store_key,
            "state": UNKNOWN,
            "reason": "database_not_present",
        }
    conn = _open_read_only(path)
    try:
        status = schema_status(conn, schema, store_key=store_key)
    finally:
        conn.close()
    payload = {"store": name, "database": path, **status.as_dict()}
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--store",
        action="append",
        choices=sorted(STORES),
        help="store to report; repeatable; defaults to every registered store",
    )
    parser.add_argument(
        "--db",
        help="inspect this database file instead of the store's configured path"
        " (only meaningful with a single --store)",
    )
    parser.add_argument("--json", action="store_true", help="emit machine-readable output")
    args = parser.parse_args(argv)

    names = args.store or sorted(STORES)
    if args.db and len(names) != 1:
        print("--db requires exactly one --store", file=sys.stderr)
        return 3

    try:
        reports = [report_one(name, db_path=args.db) for name in names]
    except KeyError as exc:  # pragma: no cover - argparse choices prevent this
        print(f"unknown store: {exc}", file=sys.stderr)
        return 3
    except Exception as exc:
        print(f"schema status could not run: {exc}", file=sys.stderr)
        return 3

    states = {r["state"] for r in reports}
    if args.json:
        print(json.dumps({"stores": reports}, indent=2, sort_keys=True))
    else:
        for entry in reports:
            detail = entry.get("reason", "")
            if entry["state"] == PENDING:
                detail = f"missing_columns={entry['missing_columns']}"
            print(f"{entry['state']:<8} {entry['store']:<24} {entry['database']} {detail}".rstrip())

    if UNKNOWN in states:
        return 2
    if PENDING in states:
        return 1
    assert states <= {CURRENT}
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
