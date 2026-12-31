"""SolSpire — Project Sub-Resource Store.

Adds per-project tables: files, repositories, tasks, memory, events, conversations.
All tables live in the same SQLite DB as projects (data/solspire_projects.db).
"""
from __future__ import annotations

import contextlib
import json
import logging
import os
import sqlite3
import time
import uuid
from typing import Any, Iterator

from persistence.schema_migrations import reconcile_additive_columns

logger = logging.getLogger("solspire.project_store")

_DB_PATH = os.environ.get("SOLSPIRE_PROJECTS_DB") or os.path.join(
    os.environ.get("SOLSPIRE_DATA_DIR", "data"), "solspire_projects.db"
)


# ── DB init ───────────────────────────────────────────────────────────────────

@contextlib.contextmanager
def _db():
    """Use PostgreSQL in production; retain SQLite for local development."""
    if os.environ.get("DATABASE_URL", "").strip():
        from solspire.project_db import connect
        with connect() as conn:
            yield conn
        return
    os.makedirs(os.path.dirname(os.path.abspath(_DB_PATH)), exist_ok=True)
    conn = sqlite3.connect(_DB_PATH)
    try:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        _migrate(conn)
        conn.commit()
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


#: The store's own tables, declared once. A column added in a later revision
#: belongs in this declaration: ``CREATE TABLE IF NOT EXISTS`` is a no-op on an
#: existing table, so :func:`reconcile_additive_columns` derives what is absent
#: and adds it. A hand-written ``ALTER`` here would be invisible to the currency
#: report, because the report reads declarations and nothing else.
_SCHEMA: tuple[str, ...] = (
    """
        CREATE TABLE IF NOT EXISTS project_conversations (
            id          TEXT PRIMARY KEY,
            project_id  TEXT NOT NULL,
            title       TEXT NOT NULL DEFAULT 'Untitled',
            status      TEXT NOT NULL DEFAULT 'active',
            messages    TEXT NOT NULL DEFAULT '[]',
            created_at  REAL NOT NULL,
            updated_at  REAL NOT NULL
        )
    """,
    """
        CREATE TABLE IF NOT EXISTS project_files (
            id          TEXT PRIMARY KEY,
            project_id  TEXT NOT NULL,
            name        TEXT NOT NULL,
            content     TEXT NOT NULL DEFAULT '',
            mime_type   TEXT NOT NULL DEFAULT 'text/plain',
            created_at  REAL NOT NULL,
            updated_at  REAL NOT NULL
        )
    """,
    """
        CREATE TABLE IF NOT EXISTS project_repositories (
            id          TEXT PRIMARY KEY,
            project_id  TEXT NOT NULL,
            owner       TEXT NOT NULL,
            repo        TEXT NOT NULL,
            branch      TEXT NOT NULL DEFAULT 'main',
            label       TEXT NOT NULL DEFAULT '',
            created_at  REAL NOT NULL,
            verified_state TEXT,
            verified_at REAL,
            verified_permissions TEXT,
            default_branch TEXT
        )
    """,
    """
        CREATE TABLE IF NOT EXISTS project_tasks (
            id          TEXT PRIMARY KEY,
            project_id  TEXT NOT NULL,
            title       TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            status      TEXT NOT NULL DEFAULT 'open',
            assigned_to TEXT NOT NULL DEFAULT '',
            priority    TEXT NOT NULL DEFAULT 'normal',
            created_at  REAL NOT NULL,
            updated_at  REAL NOT NULL
        )
    """,
    """
        CREATE TABLE IF NOT EXISTS project_memory (
            id          TEXT PRIMARY KEY,
            project_id  TEXT NOT NULL,
            title       TEXT NOT NULL,
            content     TEXT NOT NULL DEFAULT '',
            tags        TEXT NOT NULL DEFAULT '[]',
            created_at  REAL NOT NULL,
            updated_at  REAL NOT NULL
        )
    """,
    """
        CREATE TABLE IF NOT EXISTS project_events (
            id          TEXT PRIMARY KEY,
            project_id  TEXT NOT NULL,
            event_type  TEXT NOT NULL,
            summary     TEXT NOT NULL,
            data        TEXT NOT NULL DEFAULT '{}',
            created_at  REAL NOT NULL
        )
    """,
)


def declared_schema() -> tuple[str, ...]:
    """This store's tables plus the root table it depends on, for the report."""
    from solspire.project_manager import declared_schema as projects_schema

    return (*projects_schema(), *_SCHEMA)


def _migrate(conn: sqlite3.Connection) -> None:
    # Root table first: the manager owns its DDL, and the corpus must be
    # restorable on a cold start where only the store has been touched.
    from solspire.project_manager import ensure_projects_table
    ensure_projects_table(conn)
    for statement in _SCHEMA:
        conn.execute(statement)
    reconcile_additive_columns(conn, _SCHEMA)


# ── Durable-corpus mirror hooks (M01) ─────────────────────────────────────────
#
# Every mutation refreshes the durable mirror for its project. Imported lazily
# to keep the dependency one-way (persistence → store) and make mirroring
# strictly best-effort: a durable-store failure never fails the mutation.

def _mirror_project(project_id: str) -> None:
    try:
        from solspire import project_persistence
    except Exception:
        return
    project_persistence.mirror_project(project_id)


def _mirror_child(table: str, child_id: str) -> None:
    try:
        from solspire import project_persistence
    except Exception:
        return
    project_persistence.mirror_by_child(table, child_id)


def _child_project_id(table: str, child_id: str) -> str:
    """Resolve the owning project before a delete removes the row."""
    with _db() as conn:
        row = conn.execute(
            f"SELECT project_id FROM {table} WHERE id=?", (child_id,)
        ).fetchone()
    return str(row["project_id"]) if row else ""


def export_project_rows(project_id: str) -> dict[str, list[dict]]:
    """Full-fidelity snapshot of a project's sub-resources, keyed by table.

    Used only by the durability bridge. Reads the raw tables (not the trimmed
    list_* projections) so a restore is lossless.
    """
    out: dict[str, list[dict]] = {}
    with _db() as conn:
        for table in (
            "project_conversations", "project_files", "project_repositories",
            "project_tasks", "project_memory", "project_events",
        ):
            rows = conn.execute(f"SELECT * FROM {table} WHERE project_id=?", (project_id,)).fetchall()
            out[table] = [dict(r) for r in rows]
    return out


def project_id_for_child(table: str, child_id: str) -> str:
    """Owning project for a sub-resource row; empty string when absent."""
    if table not in {
        "project_conversations", "project_files", "project_repositories",
        "project_tasks", "project_memory", "project_events",
    }:
        return ""
    return _child_project_id(table, child_id)


# ── Event helper ──────────────────────────────────────────────────────────────

def log_event(project_id: str, event_type: str, summary: str, data: dict | None = None) -> None:
    with _db() as conn:
        conn.execute(
            "INSERT INTO project_events (id, project_id, event_type, summary, data, created_at) VALUES (?,?,?,?,?,?)",
            (str(uuid.uuid4()), project_id, event_type, summary, json.dumps(data or {}), time.time()),
        )
    _mirror_project(project_id)


# ── Conversations ─────────────────────────────────────────────────────────────

def list_conversations(project_id: str) -> list[dict]:
    with _db() as conn:
        rows = conn.execute(
            "SELECT * FROM project_conversations WHERE project_id=? ORDER BY updated_at DESC",
            (project_id,)
        ).fetchall()
    return [_conv_row(r) for r in rows]


def create_conversation(project_id: str, title: str) -> dict:
    cid = str(uuid.uuid4())
    now = time.time()
    with _db() as conn:
        conn.execute(
            "INSERT INTO project_conversations (id,project_id,title,status,messages,created_at,updated_at) VALUES (?,?,?,?,?,?,?)",
            (cid, project_id, title or "Untitled", "active", "[]", now, now)
        )
    log_event(project_id, "conversation_created", f"New conversation: {title}")
    _mirror_project(project_id)
    return {"id": cid, "project_id": project_id, "title": title, "status": "active", "messages": [], "created_at": now, "updated_at": now}


def get_conversation(conv_id: str, *, project_id: str) -> dict | None:
    """Read one conversation, scoped to the project that must own it.

    A conversation id alone is not authority: the caller's authorization is
    over a project, so the project identifier is part of the SQL predicate.
    """
    with _db() as conn:
        row = conn.execute(
            "SELECT * FROM project_conversations WHERE id=? AND project_id=?",
            (conv_id, project_id),
        ).fetchone()
    return _conv_row(row) if row else None


def append_message(conv_id: str, role: str, content: str, *, project_id: str) -> dict:
    """Append one turn, scoped to the project that must own the conversation.

    Both the read and the write carry ``project_id``, so a conversation that
    belongs to another project is indistinguishable from a missing one and is
    never mutated. The mirror runs only for a successful, scoped update.
    """
    with _db() as conn:
        row = conn.execute(
            "SELECT * FROM project_conversations WHERE id=? AND project_id=?",
            (conv_id, project_id),
        ).fetchone()
        if not row:
            raise KeyError(f"Conversation {conv_id} not found")
        msgs = _ensure_message_ids(json.loads(row["messages"] or "[]"))
        msgs.append({"id": uuid.uuid4().hex, "role": role, "content": content, "ts": time.time()})
        cursor = conn.execute(
            "UPDATE project_conversations SET messages=?,updated_at=? WHERE id=? AND project_id=?",
            (json.dumps(msgs), time.time(), conv_id, project_id),
        )
        if cursor.rowcount != 1:
            raise KeyError(f"Conversation {conv_id} not found")
    _mirror_project(project_id)
    return {"ok": True}


def rename_conversation(project_id: str, conv_id: str, title: str) -> dict | None:
    """Rename one conversation, scoped to its owning project.

    Returns the updated conversation, or None when no row matched both
    identifiers — a conversation belonging to another project is reported
    exactly as a missing one.
    """
    title = (title or "").strip()
    if not title:
        raise ValueError("A conversation needs a title")
    with _db() as conn:
        cursor = conn.execute(
            "UPDATE project_conversations SET title=?,updated_at=? WHERE id=? AND project_id=?",
            (title, time.time(), conv_id, project_id),
        )
        if cursor.rowcount != 1:
            return None
        row = conn.execute(
            "SELECT * FROM project_conversations WHERE id=? AND project_id=?",
            (conv_id, project_id),
        ).fetchone()
    _mirror_project(project_id)
    return _conv_row(row) if row else None


def clear_conversation(project_id: str, conv_id: str) -> dict | None:
    """Drop every message while keeping the conversation's identity.

    The row survives — id, title and creation time are untouched — so clearing
    is not a delete and the conversation keeps its place in the project. Only
    the turns are removed.
    """
    with _db() as conn:
        cursor = conn.execute(
            "UPDATE project_conversations SET messages='[]',updated_at=? WHERE id=? AND project_id=?",
            (time.time(), conv_id, project_id),
        )
        if cursor.rowcount != 1:
            return None
        row = conn.execute(
            "SELECT * FROM project_conversations WHERE id=? AND project_id=?",
            (conv_id, project_id),
        ).fetchone()
    log_event(project_id, "conversation_cleared", f"Cleared conversation {conv_id}")
    _mirror_project(project_id)
    return _conv_row(row) if row else None


def update_message(project_id: str, conv_id: str, message_id: str, content: str) -> dict | None:
    """Edit one message in place.

    Editing an earlier turn changes what later assistant replies were written
    against, but it does not rewrite them: the stored history is a record of
    what was said, and silently regenerating answers would fabricate turns the
    model never produced. The caller decides whether to regenerate; this
    operation only changes the one message it names.
    """
    with _db() as conn:
        row = conn.execute(
            "SELECT * FROM project_conversations WHERE id=? AND project_id=?",
            (conv_id, project_id),
        ).fetchone()
        if not row:
            return None
        msgs = _ensure_message_ids(json.loads(row["messages"] or "[]"))
        for message in msgs:
            if message.get("id") == message_id:
                message["content"] = content
                message["edited_at"] = time.time()
                break
        else:
            return None
        conn.execute(
            "UPDATE project_conversations SET messages=?,updated_at=? WHERE id=? AND project_id=?",
            (json.dumps(msgs), time.time(), conv_id, project_id),
        )
        updated = conn.execute(
            "SELECT * FROM project_conversations WHERE id=? AND project_id=?",
            (conv_id, project_id),
        ).fetchone()
    _mirror_project(project_id)
    return _conv_row(updated) if updated else None


def delete_message(project_id: str, conv_id: str, message_id: str) -> dict | None:
    """Remove one message from a conversation, keeping the rest intact."""
    with _db() as conn:
        row = conn.execute(
            "SELECT * FROM project_conversations WHERE id=? AND project_id=?",
            (conv_id, project_id),
        ).fetchone()
        if not row:
            return None
        msgs = _ensure_message_ids(json.loads(row["messages"] or "[]"))
        remaining = [message for message in msgs if message.get("id") != message_id]
        if len(remaining) == len(msgs):
            return None
        conn.execute(
            "UPDATE project_conversations SET messages=?,updated_at=? WHERE id=? AND project_id=?",
            (json.dumps(remaining), time.time(), conv_id, project_id),
        )
        updated = conn.execute(
            "SELECT * FROM project_conversations WHERE id=? AND project_id=?",
            (conv_id, project_id),
        ).fetchone()
    _mirror_project(project_id)
    return _conv_row(updated) if updated else None


def archive_conversation(project_id: str, conv_id: str) -> bool:
    """Archive one conversation, scoped to the project that owns it.

    The project identifier is part of the SQL predicate, so a caller authorized
    for one project cannot archive a conversation that belongs to another.
    Returns True only when a row matched both identifiers; the mirror runs only
    for that successful, scoped update.
    """
    with _db() as conn:
        cursor = conn.execute(
            "UPDATE project_conversations SET status='archived',updated_at=? "
            "WHERE id=? AND project_id=?",
            (time.time(), conv_id, project_id),
        )
        archived = cursor.rowcount > 0
    if archived:
        _mirror_child("project_conversations", conv_id)
    return archived


def _conv_row(r) -> dict:
    return {"id": r["id"], "project_id": r["project_id"], "title": r["title"],
            "status": r["status"], "messages": _ensure_message_ids(json.loads(r["messages"] or "[]")),
            "created_at": r["created_at"], "updated_at": r["updated_at"]}


def _ensure_message_ids(msgs: list[dict]) -> list[dict]:
    """Give every message a stable id, deterministically and without a write.

    Messages were historically stored as ``{role, content, ts}`` with no
    identifier, so "edit *this* message" had no address to name. A positional
    index is not that address: it silently retargets when a turn is appended.

    Legacy messages derive ``legacy-<index>`` — a pure function of the stored
    order, so the same row always yields the same ids and a client may round-trip
    one. New messages carry a generated id. Ids are assigned on read so the
    migration is a no-op: nothing is rewritten until a mutation actually needs to
    persist the list.
    """
    for index, message in enumerate(msgs):
        if not isinstance(message, dict):
            continue
        if not message.get("id"):
            message["id"] = f"legacy-{index}"
    return msgs



# ── Files ─────────────────────────────────────────────────────────────────────

def list_files(project_id: str) -> list[dict]:
    with _db() as conn:
        rows = conn.execute(
            "SELECT id,project_id,name,mime_type,length(content) as size,created_at,updated_at FROM project_files WHERE project_id=? ORDER BY updated_at DESC",
            (project_id,)
        ).fetchall()
    files = [dict(r) for r in rows]
    # PDFs are stored as a prefixed base64 payload so their original bytes
    # survive database persistence and can be rendered by the browser.
    import base64
    for item in files:
        if item["mime_type"] == "application/pdf":
            full = get_file(item["id"])
            payload = (full or {}).get("content", "")
            if payload.startswith("ARKADIA_PDF_BASE64:"):
                try:
                    item["size"] = len(base64.b64decode(payload.split(":", 1)[1], validate=True))
                except Exception:
                    pass
    return files


def create_file(project_id: str, name: str, content: str, mime_type: str = "text/plain") -> dict:
    fid = str(uuid.uuid4())
    now = time.time()
    with _db() as conn:
        conn.execute(
            "INSERT INTO project_files (id,project_id,name,content,mime_type,created_at,updated_at) VALUES (?,?,?,?,?,?,?)",
            (fid, project_id, name, content, mime_type, now, now)
        )
    log_event(project_id, "file_created", f"New file: {name}")
    _mirror_project(project_id)
    return {"id": fid, "project_id": project_id, "name": name, "size": len(content), "mime_type": mime_type, "created_at": now, "updated_at": now}


def get_file(file_id: str) -> dict | None:
    with _db() as conn:
        row = conn.execute("SELECT * FROM project_files WHERE id=?", (file_id,)).fetchone()
    if not row:
        return None
    content = row["content"] or ""
    size = len(content.encode("utf-8"))
    if row["mime_type"] == "application/pdf" and content.startswith("ARKADIA_PDF_BASE64:"):
        import base64
        try:
            size = len(base64.b64decode(content.split(":", 1)[1], validate=True))
        except Exception:
            pass
    return {"id": row["id"], "project_id": row["project_id"], "name": row["name"],
            "content": content, "mime_type": row["mime_type"], "size": size,
            "created_at": row["created_at"], "updated_at": row["updated_at"]}


def update_file(project_id: str, file_id: str, content: str, name: str | None = None) -> dict:
    """Update one file, scoped to the project it must belong to."""
    with _db() as conn:
        if name:
            c = conn.execute(
                "UPDATE project_files SET content=?,name=?,updated_at=? WHERE id=? AND project_id=?",
                (content, name, time.time(), file_id, project_id))
        else:
            c = conn.execute(
                "UPDATE project_files SET content=?,updated_at=? WHERE id=? AND project_id=?",
                (content, time.time(), file_id, project_id))
    if c.rowcount == 0:
        return {"ok": False, "error": "File not found"}
    _mirror_child("project_files", file_id)
    return {"ok": True}


def apply_reviewed_file_patch(project_id: str, updates: list[dict[str, str]]) -> dict[str, Any]:
    """Atomically update existing canonical files after upstream review gates pass.

    This is a canonical project_store operation: every file must already belong
    to project_id, paths must be unique, and the entire update set commits or
    rolls back as one SQLite transaction. It never creates or deletes files.
    """
    project_id = str(project_id or "").strip()
    if not project_id or not updates:
        raise ValueError("project_id and a non-empty patch are required")
    seen_ids: set[str] = set()
    seen_names: set[str] = set()
    normalized: list[tuple[str, str, str]] = []
    for update in updates:
        file_id = str(update.get("id") or "").strip()
        name = str(update.get("name") or "").strip()
        content = update.get("content")
        if not file_id or not name or not isinstance(content, str):
            raise ValueError("each patch update requires an existing file id, name and text content")
        if file_id in seen_ids or name in seen_names:
            raise ValueError("patch contains duplicate file IDs or paths")
        seen_ids.add(file_id); seen_names.add(name)
        normalized.append((file_id, name, content))
    now = time.time()
    with _db() as conn:
        for file_id, name, _ in normalized:
            row = conn.execute(
                "SELECT project_id,name FROM project_files WHERE id=?", (file_id,)
            ).fetchone()
            if not row or row["project_id"] != project_id or row["name"] != name:
                raise ValueError(f"canonical file binding changed for {name}; refresh review")
        for file_id, name, content in normalized:
            cursor = conn.execute(
                "UPDATE project_files SET content=?,updated_at=? WHERE id=? AND project_id=? AND name=?",
                (content, now, file_id, project_id, name),
            )
            if cursor.rowcount != 1:
                raise ValueError(f"canonical file update did not apply uniquely: {name}")
    log_event(project_id, "reviewed_patch_applied",
              f"Reviewed patch applied to {len(normalized)} canonical file(s)",
              {"paths": [name for _, name, _ in normalized]})
    _mirror_project(project_id)
    return {"ok": True, "project_id": project_id,
            "changed_paths": [name for _, name, _ in normalized],
            "updated_at": now}


def copy_file(file_id: str, new_name: str | None = None) -> dict:
    """Duplicate a file within the same project corpus (no parallel store)."""
    src = get_file(file_id)
    if not src:
        raise ValueError("file not found")
    name = new_name or f"{src['name']} (copy)"
    return create_file(src["project_id"], name, src.get("content") or "", src.get("mime_type") or "text/plain")


def delete_file(project_id: str, file_id: str) -> bool:
    """Delete one file, scoped to the project it must belong to."""
    with _db() as conn:
        c = conn.execute(
            "DELETE FROM project_files WHERE id=? AND project_id=?", (file_id, project_id)
        )
    if c.rowcount > 0:
        _mirror_project(project_id)
    return c.rowcount > 0


# ── Repositories ──────────────────────────────────────────────────────────────

def list_repositories(project_id: str) -> list[dict]:
    with _db() as conn:
        rows = conn.execute(
            "SELECT * FROM project_repositories WHERE project_id=? ORDER BY created_at DESC",
            (project_id,)
        ).fetchall()
    return [dict(r) for r in rows]


def link_repository(project_id: str, owner: str, repo: str, branch: str = "main", label: str = "",
                    verification: dict | None = None) -> dict:
    """Declare that this project is about ``owner/repo``.

    A link is a declaration, not a grant. ``verification`` carries the
    authorization reading taken at link time (see ``solspire.repository_access``);
    when it is absent the link is stored unverified and no authority is implied.
    """
    import json as _json

    rid = str(uuid.uuid4())
    now = time.time()
    v = verification or {}
    state = str(v.get("state") or "unverified")
    perms = v.get("permissions")
    with _db() as conn:
        conn.execute(
            "INSERT INTO project_repositories "
            "(id,project_id,owner,repo,branch,label,created_at,verified_state,verified_at,verified_permissions,default_branch) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (rid, project_id, owner, repo, branch, label or f"{owner}/{repo}", now,
             state,
             now if v.get("observed_at") else None,
             _json.dumps(perms) if perms is not None else None,
             v.get("default_branch")),
        )
    log_event(project_id, "repo_linked", f"Linked repo: {owner}/{repo}@{branch} ({state})")
    _mirror_project(project_id)
    return {"id": rid, "project_id": project_id, "owner": owner, "repo": repo, "branch": branch,
            "label": label, "created_at": now, "verified_state": state,
            "verified_at": now if v.get("observed_at") else None,
            "verified_permissions": perms, "default_branch": v.get("default_branch")}


def record_repository_verification(project_id: str, repo_id: str, verification: dict) -> dict | None:
    """Persist a fresh authorization reading for one linked repository.

    Scoped by ``project_id`` so a reading can never be written onto another
    project's row by id alone.
    """
    import json as _json

    state = str(verification.get("state") or "unverified")
    perms = verification.get("permissions")
    now = time.time()
    with _db() as conn:
        row = conn.execute(
            "SELECT * FROM project_repositories WHERE id=? AND project_id=?", (repo_id, project_id)
        ).fetchone()
        if row is None:
            return None
        conn.execute(
            "UPDATE project_repositories SET verified_state=?, verified_at=?, "
            "verified_permissions=?, default_branch=? WHERE id=? AND project_id=?",
            (state, now if verification.get("observed_at") else None,
             _json.dumps(perms) if perms is not None else None,
             verification.get("default_branch"), repo_id, project_id),
        )
    return dict(row) | {"verified_state": state, "verified_at": now,
                        "verified_permissions": perms,
                        "default_branch": verification.get("default_branch")}


def unlink_repository(project_id: str, repo_id: str) -> bool:
    """Unlink one repository, scoped to the project it must belong to."""
    with _db() as conn:
        c = conn.execute(
            "DELETE FROM project_repositories WHERE id=? AND project_id=?", (repo_id, project_id)
        )
    if c.rowcount > 0:
        _mirror_project(project_id)
    return c.rowcount > 0


# ── Tasks ─────────────────────────────────────────────────────────────────────

def list_tasks(project_id: str, status: str | None = None) -> list[dict]:
    with _db() as conn:
        if status:
            rows = conn.execute(
                "SELECT * FROM project_tasks WHERE project_id=? AND status=? ORDER BY created_at DESC",
                (project_id, status)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM project_tasks WHERE project_id=? ORDER BY created_at DESC",
                (project_id,)
            ).fetchall()
    return [dict(r) for r in rows]


def create_task(project_id: str, title: str, description: str = "",
                assigned_to: str = "", priority: str = "normal") -> dict:
    tid = str(uuid.uuid4())
    now = time.time()
    with _db() as conn:
        conn.execute(
            "INSERT INTO project_tasks (id,project_id,title,description,status,assigned_to,priority,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
            (tid, project_id, title, description, "open", assigned_to, priority, now, now)
        )
    log_event(project_id, "task_created", f"Task: {title}")
    _mirror_project(project_id)
    return {"id": tid, "project_id": project_id, "title": title, "description": description,
            "status": "open", "assigned_to": assigned_to, "priority": priority,
            "created_at": now, "updated_at": now}


def update_task(project_id: str, task_id: str, **kwargs) -> dict:
    """Update one task, scoped to the project it must belong to.

    The `project_id` predicate is not decoration: the route authorizes the
    *project* in the URL, so without it a caller who owns project B could pass
    project A's task id and mutate a row they have no authority over. The
    update matches only when the row is in `project_id`, and a miss is reported
    as `ok: False` so the route can answer with the same existence-hiding 404
    it uses for an unknown id.
    """
    allowed = {"title", "description", "status", "assigned_to", "priority"}
    fields = {k: v for k, v in kwargs.items() if k in allowed and v is not None}
    if not fields:
        return {"ok": False, "error": "No valid fields"}
    fields["updated_at"] = time.time()
    sets = ", ".join(f"{k}=?" for k in fields)
    vals = list(fields.values()) + [task_id, project_id]
    with _db() as conn:
        c = conn.execute(
            f"UPDATE project_tasks SET {sets} WHERE id=? AND project_id=?", vals
        )
    if c.rowcount == 0:
        return {"ok": False, "error": "Task not found"}
    _mirror_child("project_tasks", task_id)
    return {"ok": True}


def delete_task(project_id: str, task_id: str) -> bool:
    """Delete one task, scoped to the project it must belong to.

    Same reasoning as `update_task`: the project in the URL is the authority
    boundary, so the delete must match on it too. Returns False when no row in
    `project_id` has that id, which the route turns into a 404.
    """
    with _db() as conn:
        c = conn.execute(
            "DELETE FROM project_tasks WHERE id=? AND project_id=?", (task_id, project_id)
        )
    if c.rowcount > 0:
        _mirror_project(project_id)
    return c.rowcount > 0


# ── Memory ────────────────────────────────────────────────────────────────────

def list_memory(project_id: str, q: str = "") -> list[dict]:
    with _db() as conn:
        if q:
            rows = conn.execute(
                "SELECT * FROM project_memory WHERE project_id=? AND (title LIKE ? OR content LIKE ?) ORDER BY updated_at DESC",
                (project_id, f"%{q}%", f"%{q}%")
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM project_memory WHERE project_id=? ORDER BY updated_at DESC",
                (project_id,)
            ).fetchall()
    return [_mem_row(r) for r in rows]


def add_memory(project_id: str, title: str, content: str, tags: list[str] | None = None) -> dict:
    mid = str(uuid.uuid4())
    now = time.time()
    with _db() as conn:
        conn.execute(
            "INSERT INTO project_memory (id,project_id,title,content,tags,created_at,updated_at) VALUES (?,?,?,?,?,?,?)",
            (mid, project_id, title, content, json.dumps(tags or []), now, now)
        )
    log_event(project_id, "memory_added", f"Memory: {title}")
    _mirror_project(project_id)
    return {"id": mid, "project_id": project_id, "title": title, "content": content,
            "tags": tags or [], "created_at": now, "updated_at": now}


def update_memory(project_id: str, mem_id: str, title: str | None = None,
                  content: str | None = None, tags: list[str] | None = None) -> dict:
    """Update one memory entry, scoped to the project it must belong to."""
    with _db() as conn:
        row = conn.execute(
            "SELECT * FROM project_memory WHERE id=? AND project_id=?", (mem_id, project_id)
        ).fetchone()
        if not row:
            return {"ok": False}
        conn.execute(
            "UPDATE project_memory SET title=?,content=?,tags=?,updated_at=? WHERE id=? AND project_id=?",
            (title or row["title"], content or row["content"],
             json.dumps(tags) if tags is not None else row["tags"], time.time(), mem_id, project_id)
        )
    _mirror_child("project_memory", mem_id)
    return {"ok": True}


def delete_memory(project_id: str, mem_id: str) -> bool:
    """Delete one memory entry, scoped to the project it must belong to."""
    with _db() as conn:
        c = conn.execute(
            "DELETE FROM project_memory WHERE id=? AND project_id=?", (mem_id, project_id)
        )
    if c.rowcount > 0:
        _mirror_project(project_id)
    return c.rowcount > 0


def _mem_row(r) -> dict:
    return {"id": r["id"], "project_id": r["project_id"], "title": r["title"],
            "content": r["content"], "tags": json.loads(r["tags"] or "[]"),
            "created_at": r["created_at"], "updated_at": r["updated_at"]}


# ── Events ────────────────────────────────────────────────────────────────────

def list_events(project_id: str, event_type: str | None = None, limit: int = 100) -> list[dict]:
    with _db() as conn:
        if event_type:
            rows = conn.execute(
                "SELECT * FROM project_events WHERE project_id=? AND event_type=? ORDER BY created_at DESC LIMIT ?",
                (project_id, event_type, limit)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM project_events WHERE project_id=? ORDER BY created_at DESC LIMIT ?",
                (project_id, limit)
            ).fetchall()
    return [_evt_row(r) for r in rows]


def _evt_row(r) -> dict:
    return {"id": r["id"], "project_id": r["project_id"], "event_type": r["event_type"],
            "summary": r["summary"], "data": json.loads(r["data"] or "{}"),
            "created_at": r["created_at"]}


__all__ = [
    "export_project_rows",
    "project_id_for_child",
    "log_event",
    "list_conversations", "create_conversation", "get_conversation", "append_message", "archive_conversation",
    "list_files", "create_file", "get_file", "update_file", "delete_file",
    "list_repositories", "link_repository", "unlink_repository",
    "list_tasks", "create_task", "update_task", "delete_task",
    "list_memory", "add_memory", "update_memory", "delete_memory",
    "list_events",
]
