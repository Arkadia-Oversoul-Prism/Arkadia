import os, sqlite3, tempfile
d = tempfile.mkdtemp(); db = os.path.join(d, "probe.db")
os.environ["SOLSPIRE_PROJECTS_DB"] = db
c = sqlite3.connect(db)
c.executescript("""
CREATE TABLE organisation_workspaces (
  id TEXT PRIMARY KEY, display_name TEXT NOT NULL,
  lifecycle TEXT NOT NULL DEFAULT 'ACTIVE',
  created_by TEXT NOT NULL, created_at REAL NOT NULL, updated_at REAL NOT NULL);
CREATE TABLE workspace_memberships (
  id TEXT PRIMARY KEY, workspace_id TEXT NOT NULL, subject_ref TEXT NOT NULL,
  role TEXT NOT NULL, status TEXT NOT NULL, created_by TEXT NOT NULL,
  created_at REAL NOT NULL, updated_at REAL NOT NULL);
INSERT INTO organisation_workspaces VALUES ('ws1','Legacy Org','ACTIVE','user-a',1.0,1.0);
INSERT INTO workspace_memberships VALUES ('m1','ws1','user-a','OWNER','ACTIVE','user-a',1.0,1.0);
""")
c.commit(); c.close()
from solspire.organisation_workspace_manager import OrganisationWorkspaceManager
mgr = OrganisationWorkspaceManager(); mgr.ensure_schema()
print("columns:", [r[1] for r in sqlite3.connect(db).execute("PRAGMA table_info(organisation_workspaces)")])
for label, fn in [("get_for_subject", lambda: mgr.get_for_subject("ws1","user-a")),
                  ("rename", lambda: mgr.rename("ws1","user-a","Renamed",1))]:
    try:
        print(label, "->", fn())
    except Exception as e:
        print(label, "FAILED:", type(e).__name__, getattr(e,"code",""), str(e)[:200])
