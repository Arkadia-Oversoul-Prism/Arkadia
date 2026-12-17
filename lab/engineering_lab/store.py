"""EL-01 / EL-03 — durable Engineering Lab store.

Persistence reuses the *canonical shared* SolSpire SQLite database
(``SOLSPIRE_PROJECTS_DB`` / ``data/solspire_projects.db``) exactly as every
other owned primitive does. This is deliberate: the directive forbids a second
database or a parallel persistence system.

Ownership is enforced in every read: rows are scoped by ``subject_ref`` (the
verified Firebase uid). A missing row for a different subject is reported as
absent, not as a leak.

Authority is never persisted as an implication: an authorization row records
what a *human* authorized; no row in this store can be created by the substrate
to grant itself authority.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from typing import Any, Iterator

from .contracts import assert_transition_allowed, utc_now

_DB_PATH = os.environ.get("SOLSPIRE_PROJECTS_DB") or os.path.join(
    os.environ.get("SOLSPIRE_DATA_DIR", "data"), "solspire_projects.db"
)


def _using_postgres() -> bool:
    """PostgreSQL is canonical when DATABASE_URL is set; SQLite is local-only."""
    return bool(os.environ.get("DATABASE_URL", "").strip())


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(_DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


@contextmanager
def _db() -> Iterator[Any]:
    if _using_postgres():
        from .pg import connect as _pg_connect
        # psycopg's connection context commits on clean exit and rolls back on
        # an exception, so a failed governed write never leaves a partial row.
        with _pg_connect() as conn:
            yield conn
        return
    conn = _connect()
    try:
        _migrate(conn)
        yield conn
        conn.commit()
    finally:
        conn.close()


def _upsert_sql(table: str, columns: tuple[str, ...], primary_key: str) -> str:
    """Full-row upsert in the active dialect's syntax.

    SQLite's ``INSERT OR REPLACE`` and PostgreSQL's ``ON CONFLICT ... DO UPDATE``
    are not interchangeable spellings of the same statement, so the statement is
    emitted per dialect rather than rewritten after the fact.
    """
    placeholders = ", ".join("?" for _ in columns)
    if not _using_postgres():
        return (
            f"INSERT OR REPLACE INTO {table} ({', '.join(columns)}) "
            f"VALUES ({placeholders})"
        )
    updates = ", ".join(f"{c} = EXCLUDED.{c}" for c in columns if c != primary_key)
    return (
        f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders}) "
        f"ON CONFLICT ({primary_key}) DO UPDATE SET {updates}"
    )


_MIGRATION_LOCK = threading.Lock()


def _migrate(conn: sqlite3.Connection) -> None:
    with _MIGRATION_LOCK:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS el_agents (
                agent_id TEXT PRIMARY KEY,
                subject_ref TEXT NOT NULL,
                role TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_el_agents_subject
                ON el_agents (subject_ref);

            CREATE TABLE IF NOT EXISTS el_sessions (
                session_id TEXT PRIMARY KEY,
                subject_ref TEXT NOT NULL,
                workspace_ref TEXT NOT NULL,
                agent_id TEXT NOT NULL,
                state TEXT NOT NULL,
                objective TEXT NOT NULL DEFAULT '',
                repository_ref TEXT,
                project_ref TEXT,
                authorization_ref TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_el_sessions_subject
                ON el_sessions (subject_ref, updated_at);

            CREATE TABLE IF NOT EXISTS el_runs (
                run_id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                subject_ref TEXT NOT NULL,
                agent_id TEXT NOT NULL,
                state TEXT NOT NULL,
                result_state TEXT,
                idempotency_key TEXT,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_el_runs_session
                ON el_runs (session_id);
            -- The idempotency index is created after the additive column
            -- migration below, because an older database has the table but not
            -- the column and the index would fail before the ALTER runs.

            CREATE TABLE IF NOT EXISTS el_events (
                event_id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                subject_ref TEXT NOT NULL,
                run_id TEXT,
                event_type TEXT NOT NULL,
                sequence INTEGER NOT NULL,
                payload TEXT NOT NULL,
                timestamp_utc TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_el_events_session
                ON el_events (session_id, sequence);

            CREATE TABLE IF NOT EXISTS el_artifacts (
                artifact_id TEXT PRIMARY KEY,
                subject_ref TEXT NOT NULL,
                session_id TEXT NOT NULL,
                run_id TEXT,
                kind TEXT NOT NULL,
                title TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_el_artifacts_session
                ON el_artifacts (session_id);

            CREATE TABLE IF NOT EXISTS el_evidence (
                evidence_id TEXT PRIMARY KEY,
                subject_ref TEXT NOT NULL,
                workspace_ref TEXT NOT NULL,
                run_ref TEXT NOT NULL,
                state TEXT NOT NULL,
                summary TEXT NOT NULL,
                payload TEXT NOT NULL,
                timestamp_utc TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_el_evidence_run
                ON el_evidence (run_ref);

            CREATE TABLE IF NOT EXISTS el_automations (
                automation_id TEXT PRIMARY KEY,
                subject_ref TEXT NOT NULL,
                name TEXT NOT NULL,
                state TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_el_automations_subject
                ON el_automations (subject_ref);

            CREATE TABLE IF NOT EXISTS el_automation_runs (
                automation_run_id TEXT PRIMARY KEY,
                automation_id TEXT NOT NULL,
                subject_ref TEXT NOT NULL,
                state TEXT NOT NULL,
                session_id TEXT,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS el_authorizations (
                authorization_id TEXT PRIMARY KEY,
                subject_ref TEXT NOT NULL,
                scope_ref TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_el_authorizations_scope
                ON el_authorizations (scope_ref);

            -- ARKADIA-CHIEF-PR-REVIEW-001: durable job ledger. The unique
            -- idempotency key is the deduplication contract
            -- (installation|repository|pr|head|event|action), so a repeated
            -- delivery or a retried request converges on one job rather than
            -- producing a second review of the same head.
            CREATE TABLE IF NOT EXISTS el_pr_review_jobs (
                job_id TEXT PRIMARY KEY,
                subject_ref TEXT NOT NULL,
                idempotency_key TEXT NOT NULL UNIQUE,
                repository_ref TEXT NOT NULL,
                pr_number INTEGER NOT NULL,
                base_sha TEXT,
                head_sha TEXT NOT NULL,
                action TEXT NOT NULL,
                state TEXT NOT NULL,
                attempts INTEGER NOT NULL DEFAULT 0,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_el_pr_review_jobs_subject
                ON el_pr_review_jobs (subject_ref, updated_at);

            -- Webhook delivery ledger: replay protection that survives restart.
            -- A delivery id is claimed exactly once; a later presentation inside
            -- the window is a duplicate, outside it a replay.
            CREATE TABLE IF NOT EXISTS el_pr_review_deliveries (
                delivery_id TEXT PRIMARY KEY,
                installation_id INTEGER,
                repository_ref TEXT,
                payload_digest TEXT NOT NULL,
                state TEXT NOT NULL,
                first_seen_epoch REAL NOT NULL,
                first_seen_at TEXT NOT NULL
            );
            """
        )
        # Additive migration for sessions created before project-scoped canvas.
        try:
            conn.execute("ALTER TABLE el_sessions ADD COLUMN project_ref TEXT")
        except sqlite3.OperationalError as exc:
            if "duplicate column name: project_ref" not in str(exc).lower():
                raise
        # Additive migration for runs created before governed execution dispatch.
        try:
            conn.execute("ALTER TABLE el_runs ADD COLUMN idempotency_key TEXT")
        except sqlite3.OperationalError as exc:
            if "duplicate column name: idempotency_key" not in str(exc).lower():
                raise
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_el_runs_idempotency"
            " ON el_runs (subject_ref, idempotency_key)"
            " WHERE idempotency_key IS NOT NULL"
        )


class EngineeringLabStore:
    """Owned, append-oriented persistence for the Engineering Lab substrate."""

    # -- agents ---------------------------------------------------------------

    def save_agent(self, agent: Any) -> dict[str, Any]:
        payload = agent.to_dict() if hasattr(agent, "to_dict") else dict(agent)
        with _db() as conn:
            conn.execute(
                _upsert_sql(
                    "el_agents",
                    ("agent_id", "subject_ref", "role", "payload", "created_at"),
                    "agent_id",
                ),
                (
                    payload["agent_id"],
                    payload.get("subject_ref", ""),
                    payload["role"],
                    json.dumps(payload),
                    payload["created_at"],
                ),
            )
        return payload

    def list_agents(self, subject_ref: str) -> list[dict[str, Any]]:
        with _db() as conn:
            rows = conn.execute(
                "SELECT payload FROM el_agents WHERE subject_ref = ?"
                " ORDER BY created_at DESC",
                (subject_ref,),
            ).fetchall()
        return [json.loads(r["payload"]) for r in rows]

    # -- sessions -------------------------------------------------------------

    def create_session(self, session: Any) -> dict[str, Any]:
        payload = session.to_dict()
        self._require_state(payload["state"])
        with _db() as conn:
            conn.execute(
                "INSERT INTO el_sessions"
                " (session_id, subject_ref, workspace_ref, agent_id, state,"
                "  objective, repository_ref, project_ref, authorization_ref, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    payload["session_id"],
                    payload["subject_ref"],
                    payload["workspace_ref"],
                    payload["agent_id"],
                    payload["state"],
                    payload.get("objective", ""),
                    payload.get("repository_ref"),
                    payload.get("project_ref"),
                    payload.get("authorization_ref"),
                    payload["created_at"],
                    payload["updated_at"],
                ),
            )
        return payload

    def get_session(self, session_id: str, subject_ref: str) -> dict[str, Any] | None:
        with _db() as conn:
            row = conn.execute(
                "SELECT * FROM el_sessions WHERE session_id = ? AND subject_ref = ?",
                (session_id, subject_ref),
            ).fetchone()
        return dict(row) if row else None

    def list_sessions(self, subject_ref: str, limit: int = 50) -> list[dict[str, Any]]:
        with _db() as conn:
            rows = conn.execute(
                "SELECT * FROM el_sessions WHERE subject_ref = ?"
                " ORDER BY updated_at DESC LIMIT ?",
                (subject_ref, limit),
            ).fetchall()
        return [dict(r) for r in rows]

    def attach_authorization(
        self, session_id: str, subject_ref: str, authorization_ref: str
    ) -> dict[str, Any]:
        """Bind a same-subject, session-scoped human authorization to a proposed session."""
        session = self.get_session(session_id, subject_ref)
        if session is None:
            raise KeyError(f"session '{session_id}' not found for subject")
        if session["state"] != "PROPOSED":
            raise ValueError("authorization can only be attached to a PROPOSED session")
        authorization = self.get_authorization(authorization_ref, subject_ref)
        if authorization is None:
            raise ValueError("authorization not found for subject")
        if authorization.get("scope_ref") != session_id:
            raise ValueError("authorization scope does not match session")
        now = utc_now()
        with _db() as conn:
            conn.execute(
                "UPDATE el_sessions SET authorization_ref = ?, updated_at = ?"
                " WHERE session_id = ? AND subject_ref = ? AND state = 'PROPOSED'",
                (authorization_ref, now, session_id, subject_ref),
            )
        updated = self.get_session(session_id, subject_ref)
        assert updated is not None
        return updated

    def transition_session(
        self, session_id: str, subject_ref: str, target: str
    ) -> dict[str, Any]:
        """Move a session to *target*, enforcing AEAS section 5 legal transitions."""
        current = self.get_session(session_id, subject_ref)
        if current is None:
            raise KeyError(f"session '{session_id}' not found for subject")
        assert_transition_allowed(current["state"], target)
        now = utc_now()
        with _db() as conn:
            conn.execute(
                "UPDATE el_sessions SET state = ?, updated_at = ?"
                " WHERE session_id = ? AND subject_ref = ?",
                (target, now, session_id, subject_ref),
            )
        updated = self.get_session(session_id, subject_ref)
        assert updated is not None
        return updated

    # -- runs -----------------------------------------------------------------

    def create_run(self, run: Any) -> dict[str, Any]:
        payload = run.to_dict()
        idempotency_key = payload.get("idempotency_key") or None
        with _db() as conn:
            conn.execute(
                "INSERT INTO el_runs"
                " (run_id, session_id, subject_ref, agent_id, state, result_state,"
                "  idempotency_key, payload, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    payload["run_id"],
                    payload["session_id"],
                    run.subject_ref,
                    payload["agent_id"],
                    payload["state"],
                    payload.get("result_state"),
                    idempotency_key,
                    json.dumps(payload),
                    payload["created_at"],
                    payload["updated_at"],
                ),
            )
        return payload

    def update_run(self, run_id: str, subject_ref: str, **fields: Any) -> dict[str, Any]:
        with _db() as conn:
            row = conn.execute(
                "SELECT payload FROM el_runs WHERE run_id = ? AND subject_ref = ?",
                (run_id, subject_ref),
            ).fetchone()
            if row is None:
                raise KeyError(f"run '{run_id}' not found for subject")
            payload = json.loads(row["payload"])
            payload.update(fields)
            payload["updated_at"] = utc_now()
            if "idempotency_key" in fields:
                conn.execute(
                    "UPDATE el_runs SET state = ?, result_state = ?, idempotency_key = ?,"
                    " payload = ?, updated_at = ? WHERE run_id = ? AND subject_ref = ?",
                    (
                        payload.get("state"),
                        payload.get("result_state"),
                        fields.get("idempotency_key") or None,
                        json.dumps(payload),
                        payload["updated_at"],
                        run_id,
                        subject_ref,
                    ),
                )
            else:
                conn.execute(
                    "UPDATE el_runs SET state = ?, result_state = ?, payload = ?, updated_at = ?"
                    " WHERE run_id = ? AND subject_ref = ?",
                    (
                        payload.get("state"),
                        payload.get("result_state"),
                        json.dumps(payload),
                        payload["updated_at"],
                        run_id,
                        subject_ref,
                    ),
                )
        return payload

    def find_run_by_idempotency_key(
        self, idempotency_key: str, subject_ref: str
    ) -> dict[str, Any] | None:
        """The run a mission identifier already produced, if any.

        The partial unique index makes "one mission, one run" a database
        guarantee rather than a check the caller could race past.
        """
        if not idempotency_key:
            return None
        with _db() as conn:
            row = conn.execute(
                "SELECT payload FROM el_runs WHERE idempotency_key = ? AND subject_ref = ?",
                (idempotency_key, subject_ref),
            ).fetchone()
        return json.loads(row["payload"]) if row is not None else None

    def list_runs(self, session_id: str, subject_ref: str) -> list[dict[str, Any]]:
        with _db() as conn:
            rows = conn.execute(
                "SELECT payload FROM el_runs WHERE session_id = ? AND subject_ref = ?"
                " ORDER BY created_at ASC",
                (session_id, subject_ref),
            ).fetchall()
        return [json.loads(r["payload"]) for r in rows]

    # -- events ---------------------------------------------------------------

    def append_event(self, record: dict[str, Any], subject_ref: str) -> None:
        with _db() as conn:
            conn.execute(
                _upsert_sql(
                    "el_events",
                    ("event_id", "session_id", "subject_ref", "run_id",
                     "event_type", "sequence", "payload", "timestamp_utc"),
                    "event_id",
                ),
                (
                    record["event_id"],
                    record["session_id"],
                    subject_ref,
                    record.get("run_id"),
                    record["event_type"],
                    record.get("sequence", 0),
                    json.dumps(record.get("payload", {})),
                    record["timestamp_utc"],
                ),
            )

    def list_events(
        self, session_id: str, subject_ref: str, limit: int = 500
    ) -> list[dict[str, Any]]:
        with _db() as conn:
            rows = conn.execute(
                "SELECT * FROM el_events WHERE session_id = ? AND subject_ref = ?"
                " ORDER BY sequence ASC LIMIT ?",
                (session_id, subject_ref, limit),
            ).fetchall()
        out: list[dict[str, Any]] = []
        for r in rows:
            out.append(
                {
                    "event_id": r["event_id"],
                    "session_id": r["session_id"],
                    "run_id": r["run_id"],
                    "event_type": r["event_type"],
                    "sequence": r["sequence"],
                    "payload": json.loads(r["payload"]),
                    "timestamp_utc": r["timestamp_utc"],
                }
            )
        return out

    # -- artifacts ------------------------------------------------------------

    def save_artifact(self, artifact: dict[str, Any], subject_ref: str) -> dict[str, Any]:
        with _db() as conn:
            conn.execute(
                _upsert_sql(
                    "el_artifacts",
                    ("artifact_id", "subject_ref", "session_id", "run_id",
                     "kind", "title", "payload", "created_at"),
                    "artifact_id",
                ),
                (
                    artifact["artifact_id"],
                    subject_ref,
                    artifact["session_id"],
                    artifact.get("run_id"),
                    artifact["kind"],
                    artifact["title"],
                    json.dumps(artifact),
                    artifact["created_at"],
                ),
            )
        return artifact

    def get_artifact(self, artifact_id: str, subject_ref: str) -> dict[str, Any] | None:
        with _db() as conn:
            row = conn.execute(
                "SELECT payload FROM el_artifacts WHERE artifact_id = ? AND subject_ref = ?",
                (artifact_id, subject_ref),
            ).fetchone()
        return json.loads(row["payload"]) if row else None

    def list_artifacts(
        self, subject_ref: str, session_id: str | None = None
    ) -> list[dict[str, Any]]:
        with _db() as conn:
            if session_id:
                rows = conn.execute(
                    "SELECT payload FROM el_artifacts WHERE subject_ref = ?"
                    " AND session_id = ? ORDER BY created_at ASC",
                    (subject_ref, session_id),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT payload FROM el_artifacts WHERE subject_ref = ?"
                    " ORDER BY created_at ASC",
                    (subject_ref,),
                ).fetchall()
        return [json.loads(r["payload"]) for r in rows]

    # -- evidence -------------------------------------------------------------

    def save_evidence(self, record: Any) -> dict[str, Any]:
        payload = record.to_dict()
        with _db() as conn:
            conn.execute(
                _upsert_sql(
                    "el_evidence",
                    ("evidence_id", "subject_ref", "workspace_ref", "run_ref",
                     "state", "summary", "payload", "timestamp_utc"),
                    "evidence_id",
                ),
                (
                    payload["evidence_id"],
                    payload["subject_ref"],
                    payload["workspace_ref"],
                    payload["run_ref"],
                    payload["state"],
                    payload["summary"],
                    json.dumps(payload),
                    payload["timestamp_utc"],
                ),
            )
        return payload

    def record_evidence_review(
        self,
        evidence_id: str,
        subject_ref: str,
        session_id: str,
        decision: str,
        rationale: str = "",
    ) -> dict[str, Any]:
        """Atomically persist one human evidence decision and its audit event."""
        if decision not in {"APPROVED", "REJECTED"}:
            raise ValueError("decision must be APPROVED or REJECTED")
        now = utc_now()
        with _db() as conn:
            row = conn.execute(
                "SELECT payload, run_ref FROM el_evidence WHERE evidence_id = ? AND subject_ref = ?",
                (evidence_id, subject_ref),
            ).fetchone()
            if row is None:
                raise KeyError(f"evidence '{evidence_id}' not found for subject")
            payload = json.loads(row["payload"])
            if payload.get("review"):
                raise ValueError("evidence already has a recorded human review decision")
            review = {
                "decision": decision,
                "reviewer_ref": subject_ref,
                "reviewed_at": now,
                "rationale": rationale.strip(),
            }
            payload["review"] = review
            conn.execute(
                "UPDATE el_evidence SET payload = ? WHERE evidence_id = ? AND subject_ref = ?",
                (json.dumps(payload), evidence_id, subject_ref),
            )
            sequence = conn.execute(
                "SELECT COALESCE(MAX(sequence), 0) + 1 AS next_sequence FROM el_events WHERE session_id = ? AND subject_ref = ?",
                (session_id, subject_ref),
            ).fetchone()["next_sequence"]
            event = {
                "event_id": f"EVT-{uuid.uuid4().hex[:12]}",
                "session_id": session_id,
                "run_id": row["run_ref"],
                "event_type": "EVIDENCE_REVIEWED",
                "sequence": sequence,
                "payload": {"evidence_id": evidence_id, **review},
                "timestamp_utc": now,
            }
            conn.execute(
                "INSERT INTO el_events (event_id, session_id, subject_ref, run_id, event_type, sequence, payload, timestamp_utc)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (event["event_id"], session_id, subject_ref, row["run_ref"], event["event_type"],
                 sequence, json.dumps(event["payload"]), now),
            )
        return payload

    def list_evidence(self, subject_ref: str, run_ref: str | None = None) -> list[dict[str, Any]]:
        with _db() as conn:
            if run_ref:
                rows = conn.execute(
                    "SELECT payload FROM el_evidence WHERE subject_ref = ? AND run_ref = ?"
                    " ORDER BY timestamp_utc ASC",
                    (subject_ref, run_ref),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT payload FROM el_evidence WHERE subject_ref = ?"
                    " ORDER BY timestamp_utc ASC",
                    (subject_ref,),
                ).fetchall()
        return [json.loads(r["payload"]) for r in rows]

    # -- automations (EL-03) --------------------------------------------------

    def create_automation(self, automation: dict[str, Any], subject_ref: str) -> dict[str, Any]:
        now = utc_now()
        with _db() as conn:
            conn.execute(
                "INSERT INTO el_automations"
                " (automation_id, subject_ref, name, state, payload, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    automation["automation_id"],
                    subject_ref,
                    automation["name"],
                    automation["state"],
                    json.dumps(automation),
                    now,
                    now,
                ),
            )
        return automation

    def get_automation(self, automation_id: str, subject_ref: str) -> dict[str, Any] | None:
        with _db() as conn:
            row = conn.execute(
                "SELECT payload FROM el_automations WHERE automation_id = ? AND subject_ref = ?",
                (automation_id, subject_ref),
            ).fetchone()
        return json.loads(row["payload"]) if row else None

    def list_automations(self, subject_ref: str) -> list[dict[str, Any]]:
        with _db() as conn:
            rows = conn.execute(
                "SELECT payload FROM el_automations WHERE subject_ref = ?"
                " ORDER BY created_at DESC",
                (subject_ref,),
            ).fetchall()
        return [json.loads(r["payload"]) for r in rows]

    def set_automation_state(
        self, automation_id: str, subject_ref: str, state: str
    ) -> dict[str, Any]:
        automation = self.get_automation(automation_id, subject_ref)
        if automation is None:
            raise KeyError(f"automation '{automation_id}' not found for subject")
        automation["state"] = state
        now = utc_now()
        with _db() as conn:
            conn.execute(
                "UPDATE el_automations SET state = ?, payload = ?, updated_at = ?"
                " WHERE automation_id = ? AND subject_ref = ?",
                (state, json.dumps(automation), now, automation_id, subject_ref),
            )
        return automation

    def record_automation_run(self, record: dict[str, Any], subject_ref: str) -> dict[str, Any]:
        record.setdefault("automation_run_id", f"EAR-{uuid.uuid4().hex[:12]}")
        record.setdefault("created_at", utc_now())
        with _db() as conn:
            conn.execute(
                "INSERT INTO el_automation_runs"
                " (automation_run_id, automation_id, subject_ref, state, session_id,"
                "  payload, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    record["automation_run_id"],
                    record["automation_id"],
                    subject_ref,
                    record["state"],
                    record.get("session_id"),
                    json.dumps(record),
                    record["created_at"],
                ),
            )
        return record

    def list_automation_runs(
        self, automation_id: str, subject_ref: str
    ) -> list[dict[str, Any]]:
        with _db() as conn:
            rows = conn.execute(
                "SELECT payload FROM el_automation_runs"
                " WHERE automation_id = ? AND subject_ref = ? ORDER BY created_at DESC",
                (automation_id, subject_ref),
            ).fetchall()
        return [json.loads(r["payload"]) for r in rows]

    # -- authorizations -------------------------------------------------------

    def record_authorization(self, record: dict[str, Any], subject_ref: str) -> dict[str, Any]:
        """Record a *human-originated* authorization. Never self-created."""
        if record.get("originated_by") != "human":
            raise ValueError(
                "authorizations must be human-originated; the substrate may not "
                "originate authority"
            )
        with _db() as conn:
            conn.execute(
                "INSERT INTO el_authorizations"
                " (authorization_id, subject_ref, scope_ref, payload, created_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (
                    record["authorization_id"],
                    subject_ref,
                    record["scope_ref"],
                    json.dumps(record),
                    record.get("created_at", utc_now()),
                ),
            )
        return record

    def get_authorization(self, authorization_id: str, subject_ref: str) -> dict[str, Any] | None:
        with _db() as conn:
            row = conn.execute(
                "SELECT payload FROM el_authorizations"
                " WHERE authorization_id = ? AND subject_ref = ?",
                (authorization_id, subject_ref),
            ).fetchone()
        return json.loads(row["payload"]) if row else None

    def find_authorization_for_scope(
        self, scope_ref: str, subject_ref: str
    ) -> dict[str, Any] | None:
        with _db() as conn:
            row = conn.execute(
                "SELECT payload FROM el_authorizations"
                " WHERE scope_ref = ? AND subject_ref = ? ORDER BY created_at DESC LIMIT 1",
                (scope_ref, subject_ref),
            ).fetchone()
        return json.loads(row["payload"]) if row else None

    def revoke_authorization(
        self, authorization_id: str, subject_ref: str, *, reason: str = ""
    ) -> dict[str, Any] | None:
        """Mark an authorization revoked. Revocation is durable and terminal."""
        with _db() as conn:
            row = conn.execute(
                "SELECT payload FROM el_authorizations"
                " WHERE authorization_id = ? AND subject_ref = ?",
                (authorization_id, subject_ref),
            ).fetchone()
            if row is None:
                return None
            record = json.loads(row["payload"])
            record["revoked_at"] = utc_now()
            record["revoked_reason"] = reason
            conn.execute(
                "UPDATE el_authorizations SET payload = ?"
                " WHERE authorization_id = ? AND subject_ref = ?",
                (json.dumps(record), authorization_id, subject_ref),
            )
        return record

    def consume_authorization(
        self, authorization_id: str, subject_ref: str
    ) -> dict[str, Any] | None:
        """Atomically consume a single-use authorization.

        The read-modify-write runs inside one transaction guarded by a
        conditional UPDATE, so two concurrent callers cannot both observe
        ``consumed_at`` as unset. Returns the consumed record, or ``None`` if
        the authorization is absent, already consumed, or revoked.
        """
        with _db() as conn:
            row = conn.execute(
                "SELECT payload FROM el_authorizations"
                " WHERE authorization_id = ? AND subject_ref = ?",
                (authorization_id, subject_ref),
            ).fetchone()
            if row is None:
                return None
            record = json.loads(row["payload"])
            if record.get("consumed_at") or record.get("revoked_at"):
                return None
            record["consumed_at"] = utc_now()
            cursor = conn.execute(
                "UPDATE el_authorizations SET payload = ?"
                " WHERE authorization_id = ? AND subject_ref = ?"
                " AND json_extract(payload, '$.consumed_at') IS NULL"
                " AND json_extract(payload, '$.revoked_at') IS NULL",
                (json.dumps(record), authorization_id, subject_ref),
            )
            if cursor.rowcount != 1:
                return None
        return record

    def revoke_for_delegation(
        self, delegation_id: str, *, reason: str = ""
    ) -> int:
        """Revoke every outstanding authorization issued under a delegation.

        Gate 2: the executive revocation cascade must withdraw Lab grants too,
        not only Weaver's. Without this, revoking a delegation would leave an
        ``el_authorizations`` row usable — the Lab's dispatch gate would then
        have to catch it purely by re-reading the delegation. It does (that is
        the belt), but the cascade is the braces: a withdrawn grant is not
        merely refused, it is recorded as revoked.

        Idempotent: an already-revoked row is not stamped twice. Returns the
        number newly revoked.
        """
        if not delegation_id:
            return 0
        count = 0
        with _db() as conn:
            rows = conn.execute(
                "SELECT authorization_id, payload FROM el_authorizations"
            ).fetchall()
            for row in rows:
                record = json.loads(row["payload"])
                if record.get("delegation_id") != delegation_id:
                    continue
                if record.get("revoked_at"):
                    continue
                record["revoked_at"] = utc_now()
                record["revoked_reason"] = reason
                conn.execute(
                    "UPDATE el_authorizations SET payload = ?"
                    " WHERE authorization_id = ?",
                    (json.dumps(record), row["authorization_id"]),
                )
                count += 1
        return count

    # -- ARKADIA-CHIEF-PR-REVIEW-001: durable jobs and delivery ledger ---------

    def claim_pr_review_job(
        self, record: dict[str, Any], subject_ref: str
    ) -> dict[str, Any]:
        """Insert a job, or return the existing job for the same idempotency key.

        The unique index is the deduplication contract. ``deduplicated`` is
        reported truthfully so a caller can distinguish "I created this" from
        "this already existed" instead of inferring it.
        """
        key = str(record.get("idempotency_key") or "").strip()
        if not key:
            raise ValueError("a review job requires an idempotency key")
        payload = dict(record)
        payload["subject_ref"] = subject_ref
        now = utc_now()
        payload.setdefault("created_at", now)
        payload["updated_at"] = now
        with _db() as conn:
            try:
                conn.execute(
                    "INSERT INTO el_pr_review_jobs"
                    " (job_id, subject_ref, idempotency_key, repository_ref, pr_number,"
                    "  base_sha, head_sha, action, state, attempts, payload,"
                    "  created_at, updated_at)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        payload["job_id"],
                        subject_ref,
                        key,
                        payload["repository_ref"],
                        int(payload["pr_number"]),
                        payload.get("base_sha"),
                        payload["head_sha"],
                        payload["action"],
                        payload["state"],
                        int(payload.get("attempts") or 0),
                        json.dumps(payload),
                        payload["created_at"],
                        payload["updated_at"],
                    ),
                )
            except sqlite3.IntegrityError:
                row = conn.execute(
                    "SELECT payload FROM el_pr_review_jobs"
                    " WHERE idempotency_key = ? AND subject_ref = ?",
                    (key, subject_ref),
                ).fetchone()
                if row is None:
                    # Another subject owns the key. That is not a dedup hit; it is
                    # a refusal, because a job is never shared across subjects.
                    raise ValueError(
                        "the idempotency key is already claimed by another subject"
                    )
                existing = json.loads(row["payload"])
                existing["deduplicated"] = True
                return existing
        payload["deduplicated"] = False
        return payload

    def get_pr_review_job(self, job_id: str, subject_ref: str) -> dict[str, Any] | None:
        with _db() as conn:
            row = conn.execute(
                "SELECT payload FROM el_pr_review_jobs"
                " WHERE job_id = ? AND subject_ref = ?",
                (job_id, subject_ref),
            ).fetchone()
        return json.loads(row["payload"]) if row else None

    def update_pr_review_job(
        self, job_id: str, subject_ref: str, **fields: Any
    ) -> dict[str, Any] | None:
        with _db() as conn:
            row = conn.execute(
                "SELECT payload FROM el_pr_review_jobs"
                " WHERE job_id = ? AND subject_ref = ?",
                (job_id, subject_ref),
            ).fetchone()
            if row is None:
                return None
            payload = json.loads(row["payload"])
            payload.update(fields)
            payload["updated_at"] = utc_now()
            conn.execute(
                "UPDATE el_pr_review_jobs"
                " SET payload = ?, state = ?, attempts = ?, updated_at = ?"
                " WHERE job_id = ? AND subject_ref = ?",
                (
                    json.dumps(payload),
                    payload.get("state") or "QUEUED",
                    int(payload.get("attempts") or 0),
                    payload["updated_at"],
                    job_id,
                    subject_ref,
                ),
            )
        return payload

    def list_pr_review_jobs(
        self, subject_ref: str, *, state: str | None = None, limit: int = 50
    ) -> list[dict[str, Any]]:
        query = "SELECT payload FROM el_pr_review_jobs WHERE subject_ref = ?"
        params: list[Any] = [subject_ref]
        if state:
            query += " AND state = ?"
            params.append(state)
        query += " ORDER BY updated_at DESC LIMIT ?"
        params.append(int(limit))
        with _db() as conn:
            rows = conn.execute(query, tuple(params)).fetchall()
        return [json.loads(row["payload"]) for row in rows]

    def claim_pr_review_delivery(
        self,
        delivery_id: str,
        *,
        installation_id: int | None,
        repository_ref: str | None,
        payload_digest: str,
        window_seconds: int,
        now_epoch: float,
    ) -> str:
        """Claim a webhook delivery. Returns ``new``, ``duplicate`` or ``replay``.

        The distinction matters: a duplicate is the provider redelivering (safe
        to acknowledge idempotently), while a replay is the same delivery id
        presented long after its window, which is refused rather than absorbed.
        """
        with _db() as conn:
            row = conn.execute(
                "SELECT first_seen_epoch, payload_digest FROM el_pr_review_deliveries"
                " WHERE delivery_id = ?",
                (delivery_id,),
            ).fetchone()
            if row is not None:
                age = float(now_epoch) - float(row["first_seen_epoch"])
                if age <= max(0, int(window_seconds)):
                    return "duplicate"
                return "replay"
            conn.execute(
                "INSERT INTO el_pr_review_deliveries"
                " (delivery_id, installation_id, repository_ref, payload_digest,"
                "  state, first_seen_epoch, first_seen_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    delivery_id,
                    installation_id,
                    repository_ref,
                    payload_digest,
                    "ACCEPTED",
                    float(now_epoch),
                    utc_now(),
                ),
            )
        return "new"

    # -- helpers --------------------------------------------------------------

    @staticmethod
    def _require_state(state: str) -> None:
        from .contracts import CHECKPOINT_STATES

        if state not in CHECKPOINT_STATES:
            raise ValueError(f"unknown session state '{state}'")


_GLOBAL_STORE: EngineeringLabStore | None = None
_GLOBAL_STORE_LOCK = threading.Lock()


def get_store() -> EngineeringLabStore:
    global _GLOBAL_STORE
    with _GLOBAL_STORE_LOCK:
        if _GLOBAL_STORE is None:
            _GLOBAL_STORE = EngineeringLabStore()
        return _GLOBAL_STORE
