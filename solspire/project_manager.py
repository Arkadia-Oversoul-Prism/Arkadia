"""SolSpire Console — canonical project manager (PostgreSQL in production)."""
from __future__ import annotations
import json, logging, os, sqlite3, time, uuid
from dataclasses import asdict, dataclass, field
from typing import Any

from persistence.schema_migrations import reconcile_additive_columns

logger = logging.getLogger("solspire.project_manager")
_DB_PATH = os.environ.get("SOLSPIRE_PROJECTS_DB") or os.path.join(os.environ.get("SOLSPIRE_DATA_DIR", "data"), "solspire_projects.db")

#: The whole shape of the root table, declared once. Columns added in later
#: revisions belong here rather than in a hand-written ``ALTER``: an ``ALTER``
#: that catches ``OperationalError`` cannot tell "already present" from any
#: other failure, and it is invisible to the currency report because it is not
#: part of the declaration.
_SCHEMA: tuple[str, ...] = (
    """CREATE TABLE IF NOT EXISTS projects (
        id TEXT PRIMARY KEY, name TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'active',
        created_at REAL NOT NULL, updated_at REAL NOT NULL,
        metadata TEXT NOT NULL DEFAULT '{}', conversations TEXT NOT NULL DEFAULT '[]',
        owner_uid TEXT, deleted_at REAL)""",
)

@dataclass
class Project:
    id: str
    name: str
    status: str
    created_at: float
    updated_at: float
    metadata: dict[str, Any] = field(default_factory=dict)
    conversations: list[dict[str, Any]] = field(default_factory=list)
    owner_uid: str | None = None
    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

def ensure_projects_table(conn: sqlite3.Connection) -> None:
    for statement in _SCHEMA:
        conn.execute(statement)
    reconcile_additive_columns(conn, _SCHEMA)


def declared_schema() -> tuple[str, ...]:
    """The projects table as this store declares it, for the currency report."""
    return _SCHEMA

def _db():
    if os.environ.get("DATABASE_URL", "").strip():
        from solspire.project_db import connect
        return connect()
    os.makedirs(os.path.dirname(os.path.abspath(_DB_PATH)), exist_ok=True)
    conn = sqlite3.connect(_DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    ensure_projects_table(conn)
    conn.commit()
    return conn

class ProjectManager:
    def create(self, name: str, metadata: dict[str, Any] | None = None, owner_uid: str | None = None) -> Project:
        if not name or not name.strip(): raise ValueError("Project name must not be empty")
        now = time.time()
        p = Project(str(uuid.uuid4()), name.strip(), "active", now, now, metadata or {}, [], (owner_uid or "").strip() or None)
        with _db() as conn:
            conn.execute("INSERT INTO projects (id,name,status,created_at,updated_at,metadata,conversations,owner_uid) VALUES (?,?,?,?,?,?,?,?)",
                (p.id,p.name,p.status,p.created_at,p.updated_at,json.dumps(p.metadata),json.dumps(p.conversations),p.owner_uid))
        _mirror_project(p.id)
        return p

    def load(self, project_id: str) -> Project:
        with _db() as conn:
            row=conn.execute("SELECT * FROM projects WHERE id=? AND status!='deleted'",(project_id,)).fetchone()
        if not row: raise KeyError(f"Project '{project_id}' not found")
        return self._from_row(row)

    def archive(self, project_id: str) -> None:
        with _db() as conn:
            cur=conn.execute("UPDATE projects SET status='archived',updated_at=? WHERE id=? AND status!='deleted'",(time.time(),project_id))
        if cur.rowcount == 0: raise KeyError(f"Project '{project_id}' not found")
        _mirror_project(project_id)

    def restore(self, project_id: str, owner_uid: str | None = None) -> None:
        # Owner predicate is enforced in SQL so deleted projects can be restored
        # without temporarily exposing them through the ordinary load path.
        with _db() as conn:
            if owner_uid is None:
                cur=conn.execute("UPDATE projects SET status='active',deleted_at=NULL,updated_at=? WHERE id=? AND status IN ('archived','deleted')",(time.time(),project_id))
            else:
                cur=conn.execute("UPDATE projects SET status='active',deleted_at=NULL,updated_at=? WHERE id=? AND owner_uid=? AND status IN ('archived','deleted')",(time.time(),project_id,owner_uid))
        if cur.rowcount == 0: raise KeyError(f"Project '{project_id}' not found")
        _mirror_project(project_id)

    def delete(self, project_id: str) -> None:
        # Soft delete: preserve all project evidence and child records for recovery.
        with _db() as conn:
            cur=conn.execute("UPDATE projects SET status='deleted',deleted_at=?,updated_at=? WHERE id=? AND status!='deleted'",(time.time(),time.time(),project_id))
        if cur.rowcount == 0: raise KeyError(f"Project '{project_id}' not found")
        _mirror_project(project_id)

    def list_projects(self, status: str | None = None, owner_uid: str | None = None) -> list[Project]:
        clauses=["status!='deleted'"]
        params=[]
        if owner_uid is not None: clauses.append("owner_uid=?"); params.append(owner_uid)
        if status: clauses.append("status=?"); params.append(status)
        with _db() as conn:
            rows=conn.execute("SELECT * FROM projects WHERE "+" AND ".join(clauses)+" ORDER BY updated_at DESC",params).fetchall()
        return [self._from_row(r) for r in rows]

    def add_conversation(self, project_id: str, role: str, content: str) -> None:
        p=self.load(project_id); p.conversations.append({"role":role,"content":content,"ts":time.time()})
        with _db() as conn:
            conn.execute("UPDATE projects SET conversations=?,updated_at=? WHERE id=?",(json.dumps(p.conversations),time.time(),project_id))
        _mirror_project(project_id)

    def _from_row(self,row) -> Project:
        return Project(row["id"],row["name"],row["status"],row["created_at"],row["updated_at"],
            json.loads(row["metadata"] or "{}"),json.loads(row["conversations"] or "[]"),row["owner_uid"] if "owner_uid" in row.keys() else None)

    def apply_fields(self, project_id: str, fields: list[str], vals: list[Any]) -> None:
        with _db() as conn: conn.execute(f"UPDATE projects SET {', '.join(fields)} WHERE id=?",vals)
        _mirror_project(project_id)

_GLOBAL_PM=ProjectManager()
def _mirror_project(project_id: str) -> None:
    try:
        from solspire import project_persistence
        project_persistence.mirror_project(project_id)
    except Exception: pass
def get_project_manager() -> ProjectManager: return _GLOBAL_PM
__all__=["Project","ProjectManager","get_project_manager"]
