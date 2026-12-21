"""PostgreSQL connection adapter for the canonical SolSpire project corpus.

DATABASE_URL selects PostgreSQL. SQLite remains a local-development fallback.
The adapter preserves the small DB-API surface used by the existing stores.
"""
from __future__ import annotations

import os
import threading
from contextlib import contextmanager

_lock = threading.Lock()
_ready = False


class CursorAdapter:
    def __init__(self, cursor):
        self._cursor = cursor
    @property
    def rowcount(self):
        return self._cursor.rowcount
    def fetchone(self):
        return self._cursor.fetchone()
    def fetchall(self):
        return self._cursor.fetchall()


class ConnectionAdapter:
    def __init__(self, conn):
        self._conn = conn
    def execute(self, sql, params=()):
        # Existing project-store statements use SQLite's qmark placeholders.
        # Use the shared quote-aware translator rather than a blind
        # ``replace("?", "%s")``, which corrupts a literal ``?`` and turns a
        # ``%`` inside a quoted string into a format specifier.
        from persistence.durable import qmark_to_pyformat

        return CursorAdapter(self._conn.execute(qmark_to_pyformat(sql), params))


def _ensure_schema(conn):
    global _ready
    if _ready:
        return
    with _lock:
        if _ready:
            return
        statements = [
            """CREATE TABLE IF NOT EXISTS projects (
                id TEXT PRIMARY KEY, owner_uid TEXT, name TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'active', created_at DOUBLE PRECISION NOT NULL,
                updated_at DOUBLE PRECISION NOT NULL, deleted_at DOUBLE PRECISION,
                metadata TEXT NOT NULL DEFAULT '{}', conversations TEXT NOT NULL DEFAULT '[]'
            )""",
            """CREATE TABLE IF NOT EXISTS project_conversations (
                id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                title TEXT NOT NULL DEFAULT 'Untitled', status TEXT NOT NULL DEFAULT 'active',
                messages TEXT NOT NULL DEFAULT '[]', created_at DOUBLE PRECISION NOT NULL,
                updated_at DOUBLE PRECISION NOT NULL
            )""",
            """CREATE TABLE IF NOT EXISTS project_files (
                id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                name TEXT NOT NULL, content TEXT NOT NULL DEFAULT '', mime_type TEXT NOT NULL DEFAULT 'text/plain',
                created_at DOUBLE PRECISION NOT NULL, updated_at DOUBLE PRECISION NOT NULL
            )""",
            """CREATE TABLE IF NOT EXISTS project_repositories (
                id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                owner TEXT NOT NULL, repo TEXT NOT NULL, branch TEXT NOT NULL DEFAULT 'main',
                label TEXT NOT NULL DEFAULT '', created_at DOUBLE PRECISION NOT NULL
            )""",
            """CREATE TABLE IF NOT EXISTS project_tasks (
                id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                title TEXT NOT NULL, description TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'open',
                assigned_to TEXT NOT NULL DEFAULT '', priority TEXT NOT NULL DEFAULT 'normal',
                created_at DOUBLE PRECISION NOT NULL, updated_at DOUBLE PRECISION NOT NULL
            )""",
            """CREATE TABLE IF NOT EXISTS project_memory (
                id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                title TEXT NOT NULL, content TEXT NOT NULL DEFAULT '', tags TEXT NOT NULL DEFAULT '[]',
                created_at DOUBLE PRECISION NOT NULL, updated_at DOUBLE PRECISION NOT NULL
            )""",
            """CREATE TABLE IF NOT EXISTS project_events (
                id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                event_type TEXT NOT NULL, summary TEXT NOT NULL, data TEXT NOT NULL DEFAULT '{}',
                created_at DOUBLE PRECISION NOT NULL
            )""",
            "ALTER TABLE projects ADD COLUMN IF NOT EXISTS owner_uid TEXT",
            "ALTER TABLE projects ADD COLUMN IF NOT EXISTS deleted_at DOUBLE PRECISION",
            "ALTER TABLE project_repositories ADD COLUMN IF NOT EXISTS verified_state TEXT",
            "ALTER TABLE project_repositories ADD COLUMN IF NOT EXISTS verified_at DOUBLE PRECISION",
            "ALTER TABLE project_repositories ADD COLUMN IF NOT EXISTS verified_permissions TEXT",
            "ALTER TABLE project_repositories ADD COLUMN IF NOT EXISTS default_branch TEXT",
            "CREATE INDEX IF NOT EXISTS idx_projects_owner_status_updated ON projects(owner_uid,status,updated_at DESC)",
            "CREATE INDEX IF NOT EXISTS idx_project_children_project ON project_tasks(project_id,created_at DESC)",
            "CREATE INDEX IF NOT EXISTS idx_project_events_project ON project_events(project_id,created_at DESC)",
        ]
        for statement in statements:
            conn.execute(statement)
        # Store JSON as text, matching the existing SQLite contract exactly.
        defaults = {
            ("projects", "metadata"): "'{}'",
            ("projects", "conversations"): "'[]'",
            ("project_conversations", "messages"): "'[]'",
            ("project_memory", "tags"): "'[]'",
            ("project_events", "data"): "'{}'",
        }
        for table, columns in {
            "projects": ("metadata", "conversations"),
            "project_conversations": ("messages",),
            "project_memory": ("tags",),
            "project_events": ("data",),
        }.items():
            for column in columns:
                conn.execute(f"ALTER TABLE {table} ALTER COLUMN {column} DROP DEFAULT")
                conn.execute(
                    f"ALTER TABLE {table} ALTER COLUMN {column} TYPE TEXT USING {column}::text"
                )
                conn.execute(
                    f"ALTER TABLE {table} ALTER COLUMN {column} SET DEFAULT {defaults[(table, column)]}"
                )
        conn.commit()
        _ready = True


@contextmanager
def connect():
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        raise RuntimeError("DATABASE_URL is not configured")
    try:
        import psycopg
        from psycopg.rows import dict_row
    except ImportError as exc:
        raise RuntimeError("psycopg is required when DATABASE_URL is configured") from exc
    with psycopg.connect(url, row_factory=dict_row) as raw:
        _ensure_schema(raw)
        yield ConnectionAdapter(raw)
