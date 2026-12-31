"""Durable organisation workspace and membership authority.

This store shares the existing SolSpire durable database selected by
DATABASE_URL / SOLSPIRE_PROJECTS_DB. It does not replace personal workspaces
or product-owned memberships and domain records.
"""
from __future__ import annotations

import hashlib
import json
import os
import secrets
import sqlite3
import time
import uuid
from dataclasses import asdict, dataclass
from typing import Any

from persistence import durable
from solspire.platform_entity_envelope import attach

_DB_PATH = os.environ.get("SOLSPIRE_PROJECTS_DB") or os.path.join(
    os.environ.get("SOLSPIRE_DATA_DIR", "data"), "solspire_projects.db"
)
_ROLES = {"OWNER", "ADMIN", "MEMBER", "GUEST"}
_STATUSES = {"ACTIVE", "SUSPENDED", "REVOKED", "LEFT"}

_SCHEMA: tuple[str, ...] = (
    """CREATE TABLE IF NOT EXISTS organisation_workspaces (
        id TEXT PRIMARY KEY,
        display_name TEXT NOT NULL,
        lifecycle TEXT NOT NULL DEFAULT 'ACTIVE',
        created_by TEXT NOT NULL,
        created_at REAL NOT NULL,
        updated_at REAL NOT NULL,
        version INTEGER NOT NULL DEFAULT 1
    )""",
    """CREATE TABLE IF NOT EXISTS workspace_memberships (
        id TEXT PRIMARY KEY,
        workspace_id TEXT NOT NULL,
        subject_ref TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('OWNER','ADMIN','MEMBER','GUEST')),
        status TEXT NOT NULL CHECK(status IN ('ACTIVE','SUSPENDED','REVOKED','LEFT')),
        created_by TEXT NOT NULL,
        created_at REAL NOT NULL,
        updated_at REAL NOT NULL,
        version INTEGER NOT NULL DEFAULT 1
    )""",
    """CREATE UNIQUE INDEX IF NOT EXISTS uq_workspace_active_membership
        ON workspace_memberships(workspace_id, subject_ref) WHERE status='ACTIVE'""",
    """CREATE INDEX IF NOT EXISTS idx_workspace_memberships_subject
        ON workspace_memberships(subject_ref, status)""",
    """CREATE INDEX IF NOT EXISTS idx_workspace_memberships_workspace
        ON workspace_memberships(workspace_id, status, role)""",
    """CREATE TABLE IF NOT EXISTS workspace_invitations (
        id TEXT PRIMARY KEY,
        workspace_id TEXT NOT NULL,
        email_normalized TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('ADMIN','MEMBER','GUEST')),
        token_hash TEXT NOT NULL UNIQUE,
        status TEXT NOT NULL DEFAULT 'PENDING',
        invited_by TEXT NOT NULL,
        created_at REAL NOT NULL,
        expires_at REAL NOT NULL,
        accepted_by TEXT,
        accepted_at REAL,
        version INTEGER NOT NULL DEFAULT 1
    )""",
    """CREATE INDEX IF NOT EXISTS idx_workspace_invitations_workspace
        ON workspace_invitations(workspace_id, status, expires_at)""",
    """CREATE UNIQUE INDEX IF NOT EXISTS uq_workspace_pending_invitation_email
        ON workspace_invitations(workspace_id, email_normalized) WHERE status='PENDING'""",
    """CREATE TABLE IF NOT EXISTS workspace_ownership_transfers (
        id TEXT PRIMARY KEY,
        workspace_id TEXT NOT NULL,
        from_membership_id TEXT NOT NULL,
        to_membership_id TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'PENDING',
        created_at REAL NOT NULL,
        expires_at REAL NOT NULL,
        accepted_at REAL,
        version INTEGER NOT NULL DEFAULT 1
    )""",
    """CREATE UNIQUE INDEX IF NOT EXISTS uq_workspace_pending_transfer
        ON workspace_ownership_transfers(workspace_id) WHERE status='PENDING'""",
    """CREATE TABLE IF NOT EXISTS workspace_audit_events (
        id TEXT PRIMARY KEY,
        workspace_id TEXT NOT NULL,
        actor_subject_ref TEXT NOT NULL,
        event_type TEXT NOT NULL,
        target_ref TEXT,
        details_json TEXT NOT NULL DEFAULT '{}',
        request_id TEXT,
        created_at REAL NOT NULL
    )""",
    """CREATE INDEX IF NOT EXISTS idx_workspace_audit_workspace
        ON workspace_audit_events(workspace_id, created_at)""",
    """CREATE TABLE IF NOT EXISTS workspace_audit_chain (
        workspace_id TEXT NOT NULL,
        seq INTEGER NOT NULL,
        event_id TEXT NOT NULL,
        prev_hash TEXT,
        entry_hash TEXT NOT NULL,
        PRIMARY KEY (workspace_id, seq)
    )""",
    """CREATE UNIQUE INDEX IF NOT EXISTS uq_workspace_audit_chain_event
        ON workspace_audit_chain(event_id)""",
)

class WorkspaceError(Exception):
    code = "WORKSPACE_ERROR"

class WorkspaceNotFound(WorkspaceError):
    code = "WORKSPACE_NOT_FOUND"

class WorkspaceForbidden(WorkspaceError):
    code = "WORKSPACE_FORBIDDEN"

class WorkspaceConflict(WorkspaceError):
    code = "WORKSPACE_CONFLICT"

class WorkspaceInvalid(WorkspaceError):
    code = "WORKSPACE_INVALID"

@dataclass(frozen=True)
class OrganisationWorkspace:
    id: str
    display_name: str
    lifecycle: str
    created_by: str
    created_at: float
    updated_at: float
    version: int

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        # CONTRACT-02 §5.2 requires every `GET /me/workspaces` item to declare its
        # workspace class and to expose `workspace_id`. An organisation workspace
        # that omitted the discriminator was indistinguishable from an unknown
        # class, so a consumer had to guess (and one product guessed the other way,
        # reading "not bound" where the product was installed). `id` is retained
        # because existing consumers read it.
        payload["workspace_type"] = "ORGANISATION"
        payload["workspace_id"] = self.id
        return attach(
            payload, "WORKSPACE",
            entity_id=self.id, workspace_id=self.id, lifecycle=self.lifecycle,
            revision=self.version, created_by=self.created_by, source="PLATFORM",
        )

@dataclass(frozen=True)
class WorkspaceMembership:
    id: str
    workspace_id: str
    subject_ref: str
    role: str
    status: str
    created_by: str
    created_at: float
    updated_at: float
    version: int

    def to_dict(self) -> dict[str, Any]:
        return attach(
            asdict(self), "MEMBERSHIP",
            entity_id=self.id, workspace_id=self.workspace_id,
            lifecycle=self.status, revision=self.version,
            created_by=self.created_by, source="PLATFORM",
        )

def _now() -> float:
    return time.time()

def _normalise_email(email: str) -> str:
    value = (email or "").strip().casefold()
    if not value or len(value) > 320 or "@" not in value or value.startswith("@") or value.endswith("@"):
        raise WorkspaceInvalid("A valid invitation email is required")
    return value

def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

def record_audit_event(conn: Any, workspace_id: str, actor: str, event: str,
                       target: str | None = None, details: dict[str, Any] | None = None,
                       request_id: str | None = None) -> None:
    """Append one workspace audit event and its tamper-evident chain entry.

    Module-level so every platform store writes the shared audit table through a
    single implementation instead of duplicating the insert. The chain entry is
    written here rather than by each caller for the same reason: a writer that
    could opt out of chaining would make the chain's coverage unprovable.
    """
    event_id = str(uuid.uuid4())
    created_at = _now()
    details_json = json.dumps(details or {}, sort_keys=True)
    conn.execute(
        """INSERT INTO workspace_audit_events
           (id,workspace_id,actor_subject_ref,event_type,target_ref,details_json,request_id,created_at)
           VALUES (?,?,?,?,?,?,?,?)""",
        (event_id, workspace_id, actor, event, target, details_json, request_id, created_at),
    )
    _append_audit_chain(conn, workspace_id, event_id, actor, event, target,
                        details_json, request_id, created_at)


def _audit_entry_hash(prev_hash: str | None, workspace_id: str, seq: int, event_id: str,
                      actor: str, event: str, target: str | None, details_json: str,
                      request_id: str | None, created_at: float) -> str:
    """Digest of one event plus its predecessor, so any edit breaks the chain."""
    material = json.dumps({
        "prev_hash": prev_hash,
        "workspace_id": workspace_id,
        "seq": seq,
        "event_id": event_id,
        "actor": actor,
        "event": event,
        "target": target,
        "details": details_json,
        "request_id": request_id,
        "created_at": created_at,
    }, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def _append_audit_chain(conn: Any, workspace_id: str, event_id: str, actor: str, event: str,
                        target: str | None, details_json: str, request_id: str | None,
                        created_at: float) -> None:
    previous = conn.execute(
        """SELECT seq, entry_hash FROM workspace_audit_chain
           WHERE workspace_id=? ORDER BY seq DESC LIMIT 1""",
        (workspace_id,),
    ).fetchone()
    prev_hash = previous["entry_hash"] if previous else None
    seq = int(previous["seq"]) + 1 if previous else 1
    conn.execute(
        """INSERT INTO workspace_audit_chain
           (workspace_id,seq,event_id,prev_hash,entry_hash) VALUES (?,?,?,?,?)""",
        (workspace_id, seq, event_id, prev_hash,
         _audit_entry_hash(prev_hash, workspace_id, seq, event_id, actor, event,
                           target, details_json, request_id, created_at)),
    )


def read_audit_trail(conn: Any, workspace_id: str, *, limit: int = 50,
                     before_seq: int | None = None, event_type: str | None = None) -> dict[str, Any]:
    """One page of the chained trail, newest first.

    ``before_seq`` is a sequence cursor rather than an offset so a concurrent
    append cannot make a reader skip or repeat an event. Events written before
    the chain existed carry no sequence and are counted, never silently merged
    into the chained page: an operator must be able to see how much of the
    trail is provable.
    """
    clauses = ["c.workspace_id=?"]
    params: list[Any] = [workspace_id]
    if before_seq is not None:
        clauses.append("c.seq<?")
        params.append(int(before_seq))
    if event_type:
        clauses.append("e.event_type=?")
        params.append(event_type)
    params.append(int(limit))
    rows = conn.execute(
        f"""SELECT c.seq, c.event_id, c.prev_hash, c.entry_hash, e.actor_subject_ref,
                   e.event_type, e.target_ref, e.details_json, e.request_id, e.created_at
            FROM workspace_audit_chain c
            JOIN workspace_audit_events e ON e.id=c.event_id
            WHERE {' AND '.join(clauses)}
            ORDER BY c.seq DESC LIMIT ?""",
        tuple(params),
    ).fetchall()
    events = []
    for row in rows:
        try:
            details = json.loads(row["details_json"])
        except (TypeError, ValueError):
            details = {"unparsed": True}
        events.append({
            "seq": int(row["seq"]),
            "event_id": row["event_id"],
            "event_type": row["event_type"],
            "actor_subject_ref": row["actor_subject_ref"],
            "target_ref": row["target_ref"],
            "request_id": row["request_id"],
            "details": details,
            "created_at": row["created_at"],
            "prev_hash": row["prev_hash"],
            "entry_hash": row["entry_hash"],
        })
    return {
        "workspace_id": workspace_id,
        "events": events,
        # A full page starting above seq 1 has older entries; a full page that
        # reaches seq 1 does not, so the cursor is exhausted rather than
        # forcing one more empty round trip.
        "next_before_seq": (events[-1]["seq"]
                            if len(events) == int(limit) and events[-1]["seq"] > 1
                            else None),
        "unchained_events": _unchained_event_count(conn, workspace_id),
    }


def _unchained_event_count(conn: Any, workspace_id: str) -> int:
    row = conn.execute(
        """SELECT COUNT(*) AS n FROM workspace_audit_events e
           WHERE e.workspace_id=?
             AND NOT EXISTS (SELECT 1 FROM workspace_audit_chain c WHERE c.event_id=e.id)""",
        (workspace_id,),
    ).fetchone()
    return int(row["n"])


def verify_audit_chain(conn: Any, workspace_id: str) -> dict[str, Any]:
    """Walk the chain and report the first inconsistency.

    Four failure modes are distinguished because they mean different things to
    an operator: a chain entry whose event row is gone (deletion), a recomputed
    digest that disagrees with the stored one (edit), a ``prev_hash`` that does
    not match its predecessor (reordering or a removed link), and a sequence gap
    (an entry removed from the middle).
    """
    rows = conn.execute(
        """SELECT c.seq, c.event_id, c.prev_hash, c.entry_hash, e.workspace_id AS event_workspace,
                  e.actor_subject_ref, e.event_type, e.target_ref, e.details_json,
                  e.request_id, e.created_at
           FROM workspace_audit_chain c
           LEFT JOIN workspace_audit_events e ON e.id=c.event_id
           WHERE c.workspace_id=? ORDER BY c.seq ASC""",
        (workspace_id,),
    ).fetchall()
    expected_seq = 1
    prev_hash: str | None = None
    for row in rows:
        seq = int(row["seq"])
        if seq != expected_seq:
            return _chain_verdict(workspace_id, expected_seq - 1, {
                "seq": seq, "reason": "SEQUENCE_GAP", "expected_seq": expected_seq,
            }, conn)
        if row["event_workspace"] is None:
            return _chain_verdict(workspace_id, seq - 1, {
                "seq": seq, "reason": "EVENT_MISSING", "event_id": row["event_id"],
            }, conn)
        if row["event_workspace"] != workspace_id:
            return _chain_verdict(workspace_id, seq - 1, {
                "seq": seq, "reason": "EVENT_FOREIGN_WORKSPACE", "event_id": row["event_id"],
            }, conn)
        if (row["prev_hash"] or None) != prev_hash:
            return _chain_verdict(workspace_id, seq - 1, {
                "seq": seq, "reason": "LINK_MISMATCH", "event_id": row["event_id"],
            }, conn)
        recomputed = _audit_entry_hash(
            row["prev_hash"], workspace_id, seq, row["event_id"], row["actor_subject_ref"],
            row["event_type"], row["target_ref"], row["details_json"], row["request_id"],
            row["created_at"],
        )
        if recomputed != row["entry_hash"]:
            return _chain_verdict(workspace_id, seq - 1, {
                "seq": seq, "reason": "ENTRY_MISMATCH", "event_id": row["event_id"],
            }, conn)
        prev_hash = row["entry_hash"]
        expected_seq += 1
    return _chain_verdict(workspace_id, len(rows), None, conn)


def _chain_verdict(workspace_id: str, verified: int, first_break: dict | None,
                   conn: Any) -> dict[str, Any]:
    if first_break is not None:
        status = "BROKEN"
    elif verified == 0:
        status = "EMPTY"
    else:
        status = "INTACT"
    return {
        "workspace_id": workspace_id,
        "status": status,
        "verified_entries": verified,
        "first_break": first_break,
        "unchained_events": _unchained_event_count(conn, workspace_id),
    }


def lock_workspace(conn: Any, workspace_id: str) -> None:
    """Acquire the parent-row write lock without changing its version.

    PostgreSQL holds a row lock until transaction completion; SQLite obtains
    its writer lock. Authority checks must happen after this call so a
    concurrent ownership transfer cannot leave a stale role decision.
    """
    cur = conn.execute(
        "UPDATE organisation_workspaces SET updated_at=updated_at WHERE id=?",
        (workspace_id,),
    )
    if cur.rowcount != 1:
        raise WorkspaceNotFound("Organisation workspace not found")


def lock_active_workspace(conn: Any, workspace_id: str) -> None:
    """Lock an ACTIVE workspace and advance its aggregate version."""
    cur = conn.execute(
        """UPDATE organisation_workspaces
           SET version=version+1, updated_at=?
           WHERE id=? AND lifecycle='ACTIVE'""",
        (_now(), workspace_id),
    )
    if cur.rowcount != 1:
        raise WorkspaceNotFound("Organisation workspace not found or unavailable")


def workspace_membership_role(conn: Any, workspace_id: str, actor: str) -> str:
    """Resolve active membership or conceal the workspace with a 404.

    An existing active member who lacks the required role is handled
    separately by require_workspace_admin and receives a 403.
    """
    row = conn.execute(
        """SELECT role FROM workspace_memberships
           WHERE workspace_id=? AND subject_ref=? AND status='ACTIVE'""",
        (workspace_id, actor),
    ).fetchone()
    if not row:
        raise WorkspaceNotFound("Organisation workspace not found")
    return row["role"]


def active_workspace_role(conn: Any, workspace_id: str, actor: str) -> str:
    """Role for read paths: active membership in an ACTIVE workspace, else concealed.

    Unlike ``workspace_membership_role`` this also requires the workspace to be
    ACTIVE, because a suspended workspace must fail closed for normal product
    access while still being restorable by its OWNER.
    """
    row = conn.execute(
        """SELECT m.role AS role
           FROM workspace_memberships m
           JOIN organisation_workspaces w ON w.id=m.workspace_id
           WHERE m.workspace_id=? AND m.subject_ref=? AND m.status='ACTIVE'
                 AND w.lifecycle='ACTIVE'""",
        (workspace_id, actor),
    ).fetchone()
    if not row:
        raise WorkspaceNotFound("Organisation workspace not found")
    return row["role"]


def require_workspace_admin(role: str) -> None:
    if role not in {"OWNER", "ADMIN"}:
        raise WorkspaceForbidden("Workspace administrator permission required")


def _workspace(row: Any) -> OrganisationWorkspace:
    return OrganisationWorkspace(
        id=row["id"], display_name=row["display_name"], lifecycle=row["lifecycle"],
        created_by=row["created_by"], created_at=row["created_at"],
        updated_at=row["updated_at"], version=row["version"],
    )

def canonical_subject_ref(subject: str | None) -> str:
    """The one platform serialization of an authenticated subject.

    ``workspace_memberships.subject_ref`` is keyed on exactly this string, so
    identity introspection and membership lookups must derive it here. A second
    normalisation would let ``/me`` hand a caller a reference that does not
    resolve that caller's own memberships.
    """
    return (subject or "").strip()


def _membership(row: Any) -> WorkspaceMembership:
    return WorkspaceMembership(
        id=row["id"], workspace_id=row["workspace_id"], subject_ref=row["subject_ref"],
        role=row["role"], status=row["status"], created_by=row["created_by"],
        created_at=row["created_at"], updated_at=row["updated_at"], version=row["version"],
    )

class OrganisationWorkspaceManager:
    """All organisation authority is derived from rows in this canonical store."""

    def _db(self):
        return durable.connect(_DB_PATH, _SCHEMA, key="organisation_workspaces_v1")

    def ensure_schema(self) -> None:
        """Materialise additive platform tables during application startup."""
        with self._db() as conn:
            conn.execute("SELECT 1")

    @staticmethod
    def _audit(conn: Any, workspace_id: str, actor: str, event: str,
               target: str | None = None, details: dict[str, Any] | None = None,
               request_id: str | None = None) -> None:
        record_audit_event(conn, workspace_id, actor, event, target, details, request_id)

    @staticmethod
    def _lock_workspace(conn: Any, workspace_id: str) -> None:
        lock_workspace(conn, workspace_id)

    @staticmethod
    def _bump_workspace(conn: Any, workspace_id: str) -> None:
        lock_active_workspace(conn, workspace_id)

    @staticmethod
    def _actor_role(conn: Any, workspace_id: str, actor: str) -> str:
        return workspace_membership_role(conn, workspace_id, actor)

    @staticmethod
    def _require_admin(role: str) -> None:
        require_workspace_admin(role)

    def create(self, creator_subject: str, display_name: str, request_id: str | None = None) -> OrganisationWorkspace:
        creator = canonical_subject_ref(creator_subject)
        name = (display_name or "").strip()
        if not creator:
            raise WorkspaceInvalid("Authenticated subject is required")
        if not name or len(name) > 160:
            raise WorkspaceInvalid("Workspace name must contain 1–160 characters")
        now = _now()
        workspace_id = str(uuid.uuid4())
        membership_id = str(uuid.uuid4())
        with self._db() as conn:
            conn.execute(
                """INSERT INTO organisation_workspaces
                   (id,display_name,lifecycle,created_by,created_at,updated_at,version)
                   VALUES (?,?, 'ACTIVE',?,?,?,1)""",
                (workspace_id, name, creator, now, now),
            )
            conn.execute(
                """INSERT INTO workspace_memberships
                   (id,workspace_id,subject_ref,role,status,created_by,created_at,updated_at,version)
                   VALUES (?,?,?,'OWNER','ACTIVE',?,?,?,1)""",
                (membership_id, workspace_id, creator, creator, now, now),
            )
            self._audit(conn, workspace_id, creator, "WORKSPACE_CREATED", workspace_id,
                        {"display_name": name, "initial_role": "OWNER"}, request_id)
            row = conn.execute("SELECT * FROM organisation_workspaces WHERE id=?", (workspace_id,)).fetchone()
        return _workspace(row)

    def list_for_subject(self, subject: str) -> list[dict[str, Any]]:
        with self._db() as conn:
            rows = conn.execute(
                """SELECT w.*, m.role AS membership_role, m.id AS membership_id
                   FROM organisation_workspaces w
                   JOIN workspace_memberships m ON m.workspace_id=w.id
                   WHERE m.subject_ref=? AND m.status='ACTIVE' AND w.lifecycle='ACTIVE'
                   ORDER BY w.created_at ASC""",
                (canonical_subject_ref(subject),),
            ).fetchall()
        return [
            {**_workspace(row).to_dict(),
             "membership": {"id": row["membership_id"], "role": row["membership_role"], "status": "ACTIVE"}}
            for row in rows
        ]

    def get_for_subject(self, workspace_id: str, subject: str) -> dict[str, Any]:
        with self._db() as conn:
            row = conn.execute(
                """SELECT w.*, m.id AS membership_id, m.role AS membership_role,
                          m.status AS membership_status
                   FROM organisation_workspaces w
                   JOIN workspace_memberships m ON m.workspace_id=w.id
                   WHERE w.id=? AND m.subject_ref=? AND m.status='ACTIVE' AND w.lifecycle='ACTIVE'""",
                (workspace_id, canonical_subject_ref(subject)),
            ).fetchone()
        if not row:
            raise WorkspaceNotFound("Organisation workspace not found")
        return {**_workspace(row).to_dict(),
                "membership": {"id": row["membership_id"], "role": row["membership_role"],
                               "status": row["membership_status"]}}

    def list_members(self, workspace_id: str, actor: str,
                     status: str = "ACTIVE") -> list[dict[str, Any]]:
        """Enumerate memberships in a chosen state; ACTIVE stays the default.

        Suspension removes a row from the ACTIVE listing, which was the only
        listing surface, so an administrator could suspend a member and then have
        no way to name the membership to restore it. The filter defaults to
        ACTIVE so the existing contract is unchanged.
        """
        wanted = (status or "ACTIVE").strip().upper()
        if wanted != "ALL" and wanted not in _STATUSES:
            raise WorkspaceInvalid(
                "Membership status filter must be ALL or one of "
                + ", ".join(sorted(_STATUSES))
            )
        with self._db() as conn:
            role = self._actor_role(conn, workspace_id, actor)
            self._require_admin(role)
            if wanted == "ALL":
                rows = conn.execute(
                    """SELECT id,workspace_id,subject_ref,role,status,created_by,
                              created_at,updated_at,version
                       FROM workspace_memberships WHERE workspace_id=?
                       ORDER BY CASE role WHEN 'OWNER' THEN 0 WHEN 'ADMIN' THEN 1 WHEN 'MEMBER' THEN 2 ELSE 3 END,
                                created_at ASC""",
                    (workspace_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """SELECT id,workspace_id,subject_ref,role,status,created_by,
                              created_at,updated_at,version
                       FROM workspace_memberships WHERE workspace_id=? AND status=?
                       ORDER BY CASE role WHEN 'OWNER' THEN 0 WHEN 'ADMIN' THEN 1 WHEN 'MEMBER' THEN 2 ELSE 3 END,
                                created_at ASC""",
                    (workspace_id, wanted),
                ).fetchall()
        return [_membership(row).to_dict() for row in rows]

    def restore_membership(self, workspace_id: str, membership_id: str, actor: str,
                           request_id: str | None = None) -> WorkspaceMembership:
        """Return a SUSPENDED membership to ACTIVE, keeping its identity.

        Suspension is the reversible half of the membership lifecycle, mirroring
        workspace restore and installation resume. Without it the only recovery
        was re-invitation, which mints a new row and splits one person's audit
        trail across two membership ids.

        ``REVOKED`` is terminal: revocation withdraws access deliberately, and
        the platform already reinstates a revoked product installation as a *new*
        installation rather than reviving it. Reviving a revocation would void
        the act.
        """
        with self._db() as conn:
            self._bump_workspace(conn, workspace_id)
            actor_role = self._actor_role(conn, workspace_id, actor)
            self._require_admin(actor_role)
            target = conn.execute(
                """SELECT * FROM workspace_memberships WHERE id=? AND workspace_id=?""",
                (membership_id, workspace_id),
            ).fetchone()
            if not target:
                raise WorkspaceNotFound("Membership not found")
            if target["status"] == "REVOKED":
                raise WorkspaceConflict(
                    "A revoked membership is terminal; re-invite to restore access"
                )
            if target["status"] != "SUSPENDED":
                raise WorkspaceConflict("Membership is not suspended")
            if actor_role == "ADMIN" and target["role"] == "ADMIN":
                raise WorkspaceForbidden("Only the OWNER may restore an ADMIN")
            #  workspace_memberships admits one ACTIVE row per (workspace, subject)
            #  through a partial unique index. A re-invitation after suspension
            #  mints a second row, so restoring the first would either violate the
            #  index (IntegrityError) or, if the index were ever dropped, leave one
            #  person with two live memberships. Refuse as a typed conflict.
            already_active = conn.execute(
                """SELECT id FROM workspace_memberships
                   WHERE workspace_id=? AND subject_ref=? AND status='ACTIVE'""",
                (workspace_id, target["subject_ref"]),
            ).fetchone()
            if already_active:
                raise WorkspaceConflict(
                    "The subject already holds an active membership in this workspace"
                )
            changed = conn.execute(
                """UPDATE workspace_memberships SET status='ACTIVE',updated_at=?,version=version+1
                   WHERE id=? AND workspace_id=? AND status='SUSPENDED'""",
                (_now(), membership_id, workspace_id),
            )
            if changed.rowcount != 1:
                raise WorkspaceConflict("Membership changed concurrently; reload and retry")
            self._audit(conn, workspace_id, actor, "MEMBERSHIP_RESTORED", membership_id,
                        {"subject_ref": target["subject_ref"], "role": target["role"],
                         "previous_status": target["status"]}, request_id)
            row = conn.execute(
                "SELECT * FROM workspace_memberships WHERE id=?", (membership_id,)
            ).fetchone()
        return _membership(row)

    def audit_trail(self, workspace_id: str, actor: str, *, limit: int = 50,
                    before_seq: int | None = None,
                    event_type: str | None = None) -> dict[str, Any]:
        """One page of the workspace's chained audit trail.

        Reading the trail is an administrative capability: the records name
        other members' subjects and the details of their changes. A plain
        member is refused (403), and a non-member or a suspended workspace is
        concealed (404) exactly as every other read path conceals it.
        """
        with self._db() as conn:
            role = active_workspace_role(conn, workspace_id, canonical_subject_ref(actor))
            require_workspace_admin(role)
            return read_audit_trail(conn, workspace_id, limit=limit,
                                    before_seq=before_seq, event_type=event_type)

    def audit_verification(self, workspace_id: str, actor: str) -> dict[str, Any]:
        """Integrity verdict for the workspace's audit chain."""
        with self._db() as conn:
            role = active_workspace_role(conn, workspace_id, canonical_subject_ref(actor))
            require_workspace_admin(role)
            return verify_audit_chain(conn, workspace_id)

    def invite(self, workspace_id: str, actor: str, email: str, role_to_grant: str,
               request_id: str | None = None, expires_in_seconds: int = 604800) -> dict[str, Any]:
        role_to_grant = (role_to_grant or "").upper()
        if role_to_grant not in {"ADMIN", "MEMBER", "GUEST"}:
            raise WorkspaceInvalid("Invitations may grant ADMIN, MEMBER or GUEST only")
        if expires_in_seconds < 300 or expires_in_seconds > 1209600:
            raise WorkspaceInvalid("Invitation expiry must be between 5 minutes and 14 days")
        email_value = _normalise_email(email)
        token = secrets.token_urlsafe(32)
        now = _now()
        invitation_id = str(uuid.uuid4())
        with self._db() as conn:
            self._bump_workspace(conn, workspace_id)
            actor_role = self._actor_role(conn, workspace_id, actor)
            self._require_admin(actor_role)
            if actor_role == "ADMIN" and role_to_grant == "ADMIN":
                raise WorkspaceForbidden("Only the OWNER may invite another ADMIN")
            conn.execute(
                """UPDATE workspace_invitations SET status='EXPIRED',version=version+1
                   WHERE workspace_id=? AND status='PENDING' AND expires_at<=?""",
                (workspace_id, now),
            )
            pending = conn.execute(
                """SELECT id FROM workspace_invitations
                   WHERE workspace_id=? AND email_normalized=? AND status='PENDING' AND expires_at>?""",
                (workspace_id, email_value, now),
            ).fetchone()
            if pending:
                raise WorkspaceConflict("A pending invitation already exists for this email")
            try:
                conn.execute(
                    """INSERT INTO workspace_invitations
                       (id,workspace_id,email_normalized,role,token_hash,status,invited_by,created_at,expires_at,version)
                       VALUES (?,?,?,?,?,'PENDING',?,?,?,1)""",
                    (invitation_id, workspace_id, email_value, role_to_grant, _hash_token(token),
                     actor, now, now + expires_in_seconds),
                )
            except Exception as exc:
                if exc.__class__.__name__ not in {"IntegrityError", "UniqueViolation"}:
                    raise
                raise WorkspaceConflict("A pending invitation already exists for this email") from exc
            self._audit(conn, workspace_id, actor, "INVITATION_CREATED", invitation_id,
                        {"email": email_value, "role": role_to_grant, "expires_at": now + expires_in_seconds},
                        request_id)
        # The secret is returned once to the authorized inviter for secure out-of-band delivery.
        # It is never persisted in plaintext or returned by list/read endpoints.
        return {"id": invitation_id, "workspace_id": workspace_id, "email": email_value,
                "role": role_to_grant, "status": "PENDING", "expires_at": now + expires_in_seconds,
                "acceptance_token": token}

    def accept_invitation(self, invitation_id: str, token: str, subject: str,
                          verified_email: str | None, email_verified: bool,
                          request_id: str | None = None) -> WorkspaceMembership:
        if not subject or not token:
            raise WorkspaceInvalid("Invitation token and authenticated subject are required")
        with self._db() as conn:
            invite = conn.execute(
                "SELECT * FROM workspace_invitations WHERE id=?",
                (invitation_id,),
            ).fetchone()
            if not invite:
                raise WorkspaceNotFound("Invitation not found")
            if invite["status"] != "PENDING" or invite["expires_at"] <= _now():
                raise WorkspaceConflict("Invitation is no longer valid")
            if not secrets.compare_digest(invite["token_hash"], _hash_token(token)):
                raise WorkspaceForbidden("Invitation token is invalid")
            if not email_verified or not verified_email:
                raise WorkspaceForbidden("A provider-verified email is required to accept this invitation")
            if _normalise_email(verified_email) != invite["email_normalized"]:
                raise WorkspaceForbidden("Verified account email does not match the invitation")
            self._bump_workspace(conn, invite["workspace_id"])
            fresh = conn.execute("SELECT * FROM workspace_invitations WHERE id=?", (invitation_id,)).fetchone()
            if fresh["status"] != "PENDING" or fresh["expires_at"] <= _now():
                raise WorkspaceConflict("Invitation was already used or expired")
            now = _now()
            membership = WorkspaceMembership(
                id=str(uuid.uuid4()), workspace_id=invite["workspace_id"], subject_ref=subject,
                role=invite["role"], status="ACTIVE", created_by=invite["invited_by"],
                created_at=now, updated_at=now, version=1,
            )
            try:
                conn.execute(
                    """INSERT INTO workspace_memberships
                       (id,workspace_id,subject_ref,role,status,created_by,created_at,updated_at,version)
                       VALUES (?,?,?,?,?,?,?,?,1)""",
                    (membership.id, membership.workspace_id, membership.subject_ref, membership.role,
                     membership.status, membership.created_by, now, now),
                )
            except Exception as exc:
                if exc.__class__.__name__ not in {"IntegrityError", "UniqueViolation"}:
                    raise
                raise WorkspaceConflict("This subject already has an active workspace membership") from exc
            cur = conn.execute(
                """UPDATE workspace_invitations SET status='ACCEPTED',accepted_by=?,accepted_at=?,version=version+1
                   WHERE id=? AND status='PENDING'""",
                (subject, now, invitation_id),
            )
            if cur.rowcount != 1:
                raise WorkspaceConflict("Invitation was already accepted")
            self._audit(conn, invite["workspace_id"], subject, "INVITATION_ACCEPTED", invitation_id,
                        {"membership_id": membership.id, "role": membership.role}, request_id)
        return membership

    def revoke_invitation(self, workspace_id: str, invitation_id: str, actor: str,
                          request_id: str | None = None) -> None:
        """Revoke a pending invitation; workspace lock serializes this with acceptance."""
        with self._db() as conn:
            self._bump_workspace(conn, workspace_id)
            actor_role = self._actor_role(conn, workspace_id, actor)
            self._require_admin(actor_role)
            invitation = conn.execute(
                """SELECT * FROM workspace_invitations
                   WHERE id=? AND workspace_id=? AND status='PENDING'""",
                (invitation_id, workspace_id),
            ).fetchone()
            if not invitation:
                raise WorkspaceNotFound("Pending invitation not found")
            if actor_role == "ADMIN" and invitation["role"] == "ADMIN":
                raise WorkspaceForbidden("Only the OWNER may revoke an ADMIN invitation")
            now = _now()
            cur = conn.execute(
                """UPDATE workspace_invitations SET status='REVOKED',version=version+1
                   WHERE id=? AND workspace_id=? AND status='PENDING'""",
                (invitation_id, workspace_id),
            )
            if cur.rowcount != 1:
                raise WorkspaceConflict("Invitation was already accepted, revoked or expired")
            self._audit(conn, workspace_id, actor, "INVITATION_REVOKED", invitation_id,
                        {"email": invitation["email_normalized"], "role": invitation["role"]},
                        request_id)

    def change_membership_status(self, workspace_id: str, membership_id: str, actor: str,
                                 new_status: str, request_id: str | None = None) -> None:
        new_status = (new_status or "").upper()
        if new_status not in {"SUSPENDED", "REVOKED"}:
            raise WorkspaceInvalid("Membership transition must be SUSPENDED or REVOKED")
        with self._db() as conn:
            self._bump_workspace(conn, workspace_id)
            actor_role = self._actor_role(conn, workspace_id, actor)
            self._require_admin(actor_role)
            target = conn.execute(
                """SELECT * FROM workspace_memberships
                   WHERE id=? AND workspace_id=? AND status='ACTIVE'""",
                (membership_id, workspace_id),
            ).fetchone()
            if not target:
                raise WorkspaceNotFound("Active membership not found")
            if target["role"] == "OWNER":
                raise WorkspaceForbidden("Owner removal requires an explicit ownership transfer")
            if actor_role == "ADMIN" and target["role"] == "ADMIN":
                raise WorkspaceForbidden("Only the OWNER may suspend or revoke an ADMIN")
            changed = conn.execute(
                """UPDATE workspace_memberships SET status=?,updated_at=?,version=version+1
                   WHERE id=? AND workspace_id=? AND status='ACTIVE'""",
                (new_status, _now(), membership_id, workspace_id),
            )
            if changed.rowcount != 1:
                raise WorkspaceConflict("Membership changed concurrently; reload and retry")
            self._audit(conn, workspace_id, actor, f"MEMBERSHIP_{new_status}", membership_id,
                        {"subject_ref": target["subject_ref"], "role": target["role"]}, request_id)

    def transfer_ownership(self, workspace_id: str, actor: str, target_membership_id: str,
                           request_id: str | None = None) -> dict[str, Any]:
        """Create a transfer request; recipient acceptance is serialized by workspace row."""
        with self._db() as conn:
            self._bump_workspace(conn, workspace_id)
            if self._actor_role(conn, workspace_id, actor) != "OWNER":
                raise WorkspaceForbidden("Only the current OWNER may initiate ownership transfer")
            current = conn.execute(
                """SELECT id FROM workspace_memberships
                   WHERE workspace_id=? AND subject_ref=? AND role='OWNER' AND status='ACTIVE'""",
                (workspace_id, actor),
            ).fetchone()
            target = conn.execute(
                """SELECT * FROM workspace_memberships
                   WHERE id=? AND workspace_id=? AND status='ACTIVE'""",
                (target_membership_id, workspace_id),
            ).fetchone()
            if not current or not target or target["role"] == "OWNER" or target["subject_ref"] == actor:
                raise WorkspaceInvalid("Target must be another active workspace member")
            now = _now()
            transfer_id = str(uuid.uuid4())
            conn.execute(
                """UPDATE workspace_ownership_transfers SET status='EXPIRED',version=version+1
                   WHERE workspace_id=? AND status='PENDING' AND expires_at<=?""",
                (workspace_id, now),
            )
            conn.execute(
                """UPDATE workspace_ownership_transfers SET status='CANCELLED',version=version+1
                   WHERE workspace_id=? AND status='PENDING'""",
                (workspace_id,),
            )
            conn.execute(
                """INSERT INTO workspace_ownership_transfers
                   (id,workspace_id,from_membership_id,to_membership_id,status,created_at,expires_at,version)
                   VALUES (?,?,?,?,'PENDING',?,?,1)""",
                (transfer_id, workspace_id, current["id"], target_membership_id, now, now + 604800),
            )
            self._audit(conn, workspace_id, actor, "OWNERSHIP_TRANSFER_REQUESTED", transfer_id,
                        {"target_subject_ref": target["subject_ref"], "expires_at": now + 604800},
                        request_id)
        return {"id": transfer_id, "workspace_id": workspace_id,
                "target_membership_id": target_membership_id, "status": "PENDING",
                "expires_at": now + 604800}

    def accept_ownership_transfer(self, transfer_id: str, accepting_subject: str,
                                  request_id: str | None = None) -> None:
        with self._db() as conn:
            transfer = conn.execute(
                "SELECT * FROM workspace_ownership_transfers WHERE id=?",
                (transfer_id,),
            ).fetchone()
            if not transfer:
                raise WorkspaceNotFound("Ownership transfer request not found")
            # Every mutation first updates the parent workspace row. This obtains a
            # row-level lock in PostgreSQL and serializes writers in SQLite.
            self._bump_workspace(conn, transfer["workspace_id"])
            fresh = conn.execute(
                "SELECT * FROM workspace_ownership_transfers WHERE id=?",
                (transfer_id,),
            ).fetchone()
            if not fresh or fresh["status"] != "PENDING" or fresh["expires_at"] <= _now():
                raise WorkspaceConflict("Ownership transfer request is no longer valid")
            target = conn.execute(
                """SELECT * FROM workspace_memberships
                   WHERE id=? AND workspace_id=? AND status='ACTIVE'""",
                (fresh["to_membership_id"], fresh["workspace_id"]),
            ).fetchone()
            if not target or target["subject_ref"] != accepting_subject:
                raise WorkspaceForbidden("Only the designated recipient may accept ownership")
            current = conn.execute(
                """SELECT * FROM workspace_memberships
                   WHERE id=? AND workspace_id=? AND status='ACTIVE' AND role='OWNER'""",
                (fresh["from_membership_id"], fresh["workspace_id"]),
            ).fetchone()
            if not current or target["role"] == "OWNER":
                raise WorkspaceConflict("Workspace ownership changed; request a new transfer")
            now = _now()
            demote = conn.execute(
                """UPDATE workspace_memberships SET role='ADMIN',updated_at=?,version=version+1
                   WHERE id=? AND status='ACTIVE' AND role='OWNER'""",
                (now, current["id"]),
            )
            promote = conn.execute(
                """UPDATE workspace_memberships SET role='OWNER',updated_at=?,version=version+1
                   WHERE id=? AND status='ACTIVE' AND role<>'OWNER'""",
                (now, target["id"]),
            )
            if demote.rowcount != 1 or promote.rowcount != 1:
                raise WorkspaceConflict("Ownership changed concurrently; request a new transfer")
            completed = conn.execute(
                """UPDATE workspace_ownership_transfers
                   SET status='ACCEPTED',accepted_at=?,version=version+1
                   WHERE id=? AND status='PENDING' AND expires_at>?""",
                (now, transfer_id, now),
            )
            if completed.rowcount != 1:
                raise WorkspaceConflict("Ownership transfer was already completed or expired")
            self._audit(conn, fresh["workspace_id"], accepting_subject,
                        "OWNERSHIP_TRANSFER_ACCEPTED", transfer_id,
                        {"previous_owner_subject_ref": current["subject_ref"],
                         "new_owner_subject_ref": accepting_subject}, request_id)

    def update_display_name(self, workspace_id: str, actor: str, display_name: str,
                            expected_version: int, request_id: str | None = None) -> OrganisationWorkspace:
        name = (display_name or "").strip()
        if not name or len(name) > 160:
            raise WorkspaceInvalid("Workspace name must contain 1–160 characters")
        if expected_version < 1:
            raise WorkspaceInvalid("If-Match workspace version must be a positive integer")
        with self._db() as conn:
            self._lock_workspace(conn, workspace_id)
            actor_role = self._actor_role(conn, workspace_id, actor)
            self._require_admin(actor_role)
            cur = conn.execute(
                """UPDATE organisation_workspaces
                   SET display_name=?,version=version+1,updated_at=?
                   WHERE id=? AND lifecycle='ACTIVE' AND version=?""",
                (name, _now(), workspace_id, expected_version),
            )
            if cur.rowcount != 1:
                raise WorkspaceConflict("Workspace version is stale; reload before updating")
            self._audit(conn, workspace_id, actor, "WORKSPACE_UPDATED", workspace_id,
                        {"display_name": name, "previous_version": expected_version}, request_id)
            row = conn.execute("SELECT * FROM organisation_workspaces WHERE id=?", (workspace_id,)).fetchone()
        return _workspace(row)

    def restore_workspace(self, workspace_id: str, actor: str, request_id: str | None = None) -> None:
        """Restore a suspended workspace through its still-active OWNER membership.

        Missing membership is intentionally 404 (concealed resource); an active
        non-owner member is 403 (known resource, insufficient authority).
        """
        with self._db() as conn:
            self._lock_workspace(conn, workspace_id)
            if self._actor_role(conn, workspace_id, actor) != "OWNER":
                raise WorkspaceForbidden("Only the OWNER may restore the workspace")
            cur = conn.execute(
                """UPDATE organisation_workspaces
                   SET lifecycle='ACTIVE',version=version+1,updated_at=?
                   WHERE id=? AND lifecycle='SUSPENDED'""",
                (_now(), workspace_id),
            )
            if cur.rowcount != 1:
                raise WorkspaceConflict("Workspace is not suspended or cannot be restored")
            self._audit(conn, workspace_id, actor, "WORKSPACE_RESTORED", workspace_id, {}, request_id)

    def suspend_workspace(self, workspace_id: str, actor: str, request_id: str | None = None) -> None:
        with self._db() as conn:
            self._lock_workspace(conn, workspace_id)
            if self._actor_role(conn, workspace_id, actor) != "OWNER":
                raise WorkspaceForbidden("Only the OWNER may suspend the workspace")
            cur = conn.execute(
                """UPDATE organisation_workspaces SET lifecycle='SUSPENDED',version=version+1,updated_at=?
                   WHERE id=? AND lifecycle='ACTIVE'""",
                (_now(), workspace_id),
            )
            if cur.rowcount != 1:
                raise WorkspaceConflict("Workspace is already unavailable")
            self._audit(conn, workspace_id, actor, "WORKSPACE_SUSPENDED", workspace_id, {}, request_id)

_MANAGER = OrganisationWorkspaceManager()

def get_organisation_workspace_manager() -> OrganisationWorkspaceManager:
    return _MANAGER

__all__ = [
    "OrganisationWorkspaceManager", "OrganisationWorkspace", "WorkspaceMembership",
    "WorkspaceError", "WorkspaceNotFound", "WorkspaceForbidden", "WorkspaceConflict",
    "WorkspaceInvalid", "get_organisation_workspace_manager",
    "record_audit_event", "lock_workspace", "lock_active_workspace",
    "workspace_membership_role", "active_workspace_role", "require_workspace_admin",
    "read_audit_trail", "verify_audit_chain",
]
