"""KOR-02 — Knowledge OS reliability: durable ingestion ledger, retries, DLQ.

Extends the existing Knowledge OS rather than replacing it:

  * PostgreSQL/SQLite ``notes`` remains the authoritative relational record.
  * ``knowledge.pipeline.ingest`` remains the single ingestion entry point.
  * ``knowledge.embedding_queue`` remains the embedding worker.

What this module adds is the *durability* around those calls: an idempotency
key, a content hash, a version counter, an ingestion status, a retry counter,
an error classification, dead-letter routing, manual replay, and re-indexing
state — all persisted in ``knowledge_ingestion_jobs`` so a worker restart or a
failed embedding never silently discards an ingestion.

Boundary rules:

    ACCEPTED   != EMBEDDED
    FAILED     != DISCARDED
    REPLAY     != DUPLICATE
    VECTOR     != AUTHORITATIVE
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from typing import Any, Callable, Optional

from knowledge.db import execute, execute_one
from persistence import durable

SCHEMA = "arkadia.knowledge.reliability/1"

#: Terminal and non-terminal job states.
JOB_STATES = (
    "PENDING", "INGESTED", "EMBEDDED", "FAILED", "DEAD_LETTER", "REINDEX_PENDING",
)

#: Error classes used to decide retry vs dead-letter.
TRANSIENT_ERRORS = ("timeout", "connection", "rate_limit", "unavailable")
PERMANENT_ERRORS = ("validation", "permission", "schema", "duplicate_conflict")

MAX_ATTEMPTS = 5

_DDL = """
CREATE TABLE IF NOT EXISTS knowledge_ingestion_jobs (
    id                TEXT PRIMARY KEY,
    idempotency_key   TEXT NOT NULL UNIQUE,
    content_hash      TEXT NOT NULL,
    title             TEXT NOT NULL DEFAULT '',
    content           TEXT NOT NULL DEFAULT '',
    note_id           INTEGER,
    note_uuid         TEXT,
    project_id        INTEGER,
    user_id           TEXT,
    status            TEXT NOT NULL DEFAULT 'PENDING',
    attempts          INTEGER NOT NULL DEFAULT 0,
    max_attempts      INTEGER NOT NULL DEFAULT 5,
    error_class       TEXT,
    error_message     TEXT,
    version           INTEGER NOT NULL DEFAULT 1,
    source_provider   TEXT,
    created_at        TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at        TEXT NOT NULL DEFAULT (datetime('now'))
)
"""


def _ensure_table() -> None:
    execute(_DDL)
    # Upgrade ledgers created by the first KOR-02 schema without discarding jobs.
    # Keep metadata discovery dialect-aware: PRAGMA is SQLite-only and would
    # abort a PostgreSQL transaction during the first reliability call.
    if durable.postgres_enabled():
        rows = execute(
            "SELECT column_name AS name FROM information_schema.columns "
            "WHERE table_schema = current_schema() AND table_name = ?",
            ("knowledge_ingestion_jobs",),
        )
    else:
        rows = execute("PRAGMA table_info(knowledge_ingestion_jobs)")
    columns = {str(row.get("name")) for row in rows}
    for name, declaration in (("title", "TEXT NOT NULL DEFAULT ''"), ("content", "TEXT NOT NULL DEFAULT ''")):
        if name not in columns:
            execute(f"ALTER TABLE knowledge_ingestion_jobs ADD COLUMN {name} {declaration}")


def content_hash(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def classify_error(exc: BaseException | str) -> str:
    """Classify an ingestion failure into a retryable or permanent class."""
    text = str(exc).lower()
    if any(k in text for k in ("timeout", "timed out")):
        return "timeout"
    if any(k in text for k in ("connection", "refused", "reset", "closed")):
        return "connection"
    if any(k in text for k in ("rate limit", "429", "too many")):
        return "rate_limit"
    if any(k in text for k in ("unavailable", "503", "502")):
        return "unavailable"
    if any(k in text for k in ("permission", "forbidden", "403", "unauthorized", "401")):
        return "permission"
    if any(k in text for k in ("validation", "invalid", "required")):
        return "validation"
    if any(k in text for k in ("schema", "column", "constraint")):
        return "schema"
    return "unknown"


def is_transient(error_class: str) -> bool:
    return error_class in TRANSIENT_ERRORS


@dataclass
class IngestionJob:
    id: str
    idempotency_key: str
    content_hash: str
    status: str
    attempts: int
    max_attempts: int
    note_id: Optional[int]
    note_uuid: Optional[str]
    project_id: Optional[int]
    user_id: Optional[str]
    error_class: Optional[str]
    error_message: Optional[str]
    version: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "idempotency_key": self.idempotency_key,
            "content_hash": self.content_hash,
            "status": self.status,
            "attempts": self.attempts,
            "max_attempts": self.max_attempts,
            "note_id": self.note_id,
            "note_uuid": self.note_uuid,
            "project_id": self.project_id,
            "user_id": self.user_id,
            "error_class": self.error_class,
            "error_message": self.error_message,
            "version": self.version,
        }


def _row_to_job(row: dict[str, Any]) -> IngestionJob:
    return IngestionJob(
        id=str(row["id"]),
        idempotency_key=str(row["idempotency_key"]),
        content_hash=str(row["content_hash"]),
        status=str(row["status"]),
        attempts=int(row["attempts"] or 0),
        max_attempts=int(row["max_attempts"] or MAX_ATTEMPTS),
        note_id=row.get("note_id"),
        note_uuid=row.get("note_uuid"),
        project_id=row.get("project_id"),
        user_id=row.get("user_id"),
        error_class=row.get("error_class"),
        error_message=row.get("error_message"),
        version=int(row["version"] or 1),
    )


def get_job(idempotency_key: str) -> Optional[IngestionJob]:
    _ensure_table()
    row = execute_one(
        "SELECT * FROM knowledge_ingestion_jobs WHERE idempotency_key = ?",
        (idempotency_key,),
    )
    return _row_to_job(row) if row else None


def _update(job_id: str, **fields: Any) -> None:
    cols = ", ".join(f"{k} = ?" for k in fields)
    execute(
        f"UPDATE knowledge_ingestion_jobs SET {cols}, updated_at = datetime('now') WHERE id = ?",
        tuple(fields.values()) + (job_id,),
    )


def ingest_with_ledger(
    title: str,
    content: str,
    *,
    idempotency_key: str | None = None,
    project_id: Optional[int] = None,
    user_id: Optional[str] = None,
    source_provider: Optional[str] = None,
    ingest_fn: Callable[..., dict] | None = None,
    embed_fn: Callable[[int], bool] | None = None,
) -> dict[str, Any]:
    """Ingest through the canonical pipeline with a durable ledger.

    Idempotent: the same ``idempotency_key`` (or the same content hash for the
    same project) returns the existing job and never creates a second note.
    A failure is recorded, classified, retried up to ``max_attempts`` and then
    routed to ``DEAD_LETTER`` — never silently discarded.
    """
    _ensure_table()
    key = idempotency_key or f"auto:{content_hash(content)}:{project_id or 'none'}"
    existing = get_job(key)
    if existing is not None:
        if existing.status in ("FAILED", "PENDING") and existing.attempts < existing.max_attempts:
            # A retry of a non-terminal job: re-run under the same key, never a
            # second note. The attempt counter is incremented by _record_failure.
            return _retry_existing(existing, title, content, ingest_fn, embed_fn)
        return {"duplicate": True, "job": existing.to_dict()}

    job_id = f"KJ-{uuid.uuid4().hex[:12]}"
    chash = content_hash(content)
    try:
        execute(
            "INSERT INTO knowledge_ingestion_jobs "
            "(id, idempotency_key, content_hash, title, content, project_id, user_id, status, attempts, max_attempts, source_provider) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, 'PENDING', 0, ?, ?)",
            (job_id, key, chash, title, content, project_id, user_id, MAX_ATTEMPTS, source_provider),
        )
    except Exception:
        # The UNIQUE idempotency key is the cross-worker arbitration point.
        # If another worker won the insert race, return its canonical job;
        # otherwise preserve the original database error.
        concurrent = get_job(key)
        if concurrent is not None:
            return {"duplicate": True, "job": concurrent.to_dict()}
        raise

    if ingest_fn is None:
        from knowledge.pipeline import ingest as ingest_fn  # canonical entry point
    if embed_fn is None:
        from knowledge.pipeline import embed_note_chunks as embed_fn

    try:
        note = ingest_fn(
            title=title,
            content=content,
            project_id=project_id,
            user_id=user_id,
            source_provider=source_provider,
            auto_embed=False,
        )
    except Exception as exc:  # noqa: BLE001 - classified, never swallowed
        return _record_failure(job_id, exc)

    if note.get("duplicate"):
        existing_note = note.get("existing") or {}
        _update(
            job_id,
            status="INGESTED",
            note_id=existing_note.get("id"),
            note_uuid=existing_note.get("uuid"),
            attempts=1,
        )
        return {"duplicate": True, "job": get_job(key).to_dict(), "note": existing_note}

    note_id = note.get("id")
    _update(job_id, status="INGESTED", note_id=note_id, note_uuid=note.get("uuid"), attempts=1)

    try:
        ok = bool(embed_fn(note_id)) if note_id else False
    except Exception as exc:  # noqa: BLE001
        return _record_failure(job_id, exc, note=note)

    if ok:
        _update(job_id, status="EMBEDDED")
    else:
        _update(job_id, status="FAILED", error_class="embedding", error_message="embedding returned false")
    return {"duplicate": False, "job": get_job(key).to_dict(), "note": note}


def _retry_existing(
    job: IngestionJob,
    title: str,
    content: str,
    ingest_fn: Callable[..., dict] | None,
    embed_fn: Callable[[int], bool] | None,
) -> dict[str, Any]:
    """Retry a non-terminal job under the same idempotency key."""
    if embed_fn is None:
        from knowledge.pipeline import embed_note_chunks as embed_fn

    # If the relational note already exists, a retry must resume at the
    # derived-index boundary. Re-ingesting here would hit duplicate detection
    # and lose the existing note id, leaving the ledger stuck in FAILED.
    if job.note_id:
        try:
            ok = bool(embed_fn(job.note_id))
        except Exception as exc:  # noqa: BLE001
            return _record_failure(job.id, exc)
        _update(
            job.id,
            status="EMBEDDED" if ok else "FAILED",
            error_class=None if ok else "embedding",
            error_message=None if ok else "embedding returned false",
        )
        return {
            "duplicate": False,
            "job": get_job(job.idempotency_key).to_dict(),
            "note": {"id": job.note_id, "uuid": job.note_uuid},
        }

    if ingest_fn is None:
        from knowledge.pipeline import ingest as ingest_fn
    row = execute_one("SELECT * FROM knowledge_ingestion_jobs WHERE id = ?", (job.id,))
    payload = row or {}
    try:
        note = ingest_fn(
            title=str(payload.get("title") or title),
            content=str(payload.get("content") or content),
            project_id=job.project_id,
            user_id=job.user_id,
            source_provider=payload.get("source_provider"),
            auto_embed=False,
        )
    except Exception as exc:  # noqa: BLE001
        return _record_failure(job.id, exc)
    note_id = note.get("id")
    _update(job.id, status="INGESTED", note_id=note_id, note_uuid=note.get("uuid"))
    try:
        ok = bool(embed_fn(note_id)) if note_id else False
    except Exception as exc:  # noqa: BLE001
        return _record_failure(job.id, exc, note=note)
    _update(job.id, status="EMBEDDED" if ok else "FAILED")
    return {"duplicate": False, "job": get_job(job.idempotency_key).to_dict(), "note": note}


def _record_failure(job_id: str, exc: BaseException, *, note: dict | None = None) -> dict[str, Any]:
    row = execute_one("SELECT * FROM knowledge_ingestion_jobs WHERE id = ?", (job_id,))
    attempts = int((row or {}).get("attempts") or 0) + 1
    max_attempts = int((row or {}).get("max_attempts") or MAX_ATTEMPTS)
    error_class = classify_error(exc)
    status = "DEAD_LETTER" if (not is_transient(error_class) or attempts >= max_attempts) else "FAILED"
    _update(
        job_id,
        status=status,
        attempts=attempts,
        error_class=error_class,
        error_message=str(exc)[:500],
    )
    job = execute_one("SELECT * FROM knowledge_ingestion_jobs WHERE id = ?", (job_id,))
    return {"duplicate": False, "job": _row_to_job(job).to_dict(), "note": note, "error": str(exc)}


def replay_dead_letter(
    idempotency_key: str,
    *,
    ingest_fn: Callable[..., dict] | None = None,
    embed_fn: Callable[[int], bool] | None = None,
) -> dict[str, Any]:
    """Manually replay a dead-lettered job without creating a duplicate note."""
    _ensure_table()
    job = get_job(idempotency_key)
    if job is None:
        return {"ok": False, "error": "job not found"}
    if job.status not in ("DEAD_LETTER", "FAILED"):
        return {"ok": False, "error": f"job is {job.status}, not replayable"}

    if ingest_fn is None:
        from knowledge.pipeline import ingest as ingest_fn
    if embed_fn is None:
        from knowledge.pipeline import embed_note_chunks as embed_fn

    if job.note_id:
        # The note already exists: replay only the derived embedding index.
        try:
            ok = bool(embed_fn(job.note_id))
        except Exception as exc:  # noqa: BLE001
            return _record_failure(job.id, exc)
        _update(job.id, status="EMBEDDED" if ok else "FAILED", error_class=None, error_message=None)
        return {"ok": ok, "job": get_job(idempotency_key).to_dict()}

    # No note was ever created: re-run the canonical ingest under the same key.
    row = execute_one("SELECT * FROM knowledge_ingestion_jobs WHERE id = ?", (job.id,))
    _update(job.id, status="PENDING", attempts=0, error_class=None, error_message=None)
    try:
        note = ingest_fn(
            title=str((row or {}).get("title") or "replayed"),
            content=str((row or {}).get("content") or ""),
            project_id=(row or {}).get("project_id"),
            user_id=(row or {}).get("user_id"),
            source_provider=(row or {}).get("source_provider"),
            auto_embed=False,
        )
    except Exception as exc:  # noqa: BLE001
        return _record_failure(job.id, exc)
    note_id = note.get("id")
    _update(job.id, status="INGESTED", note_id=note_id, note_uuid=note.get("uuid"), attempts=1)
    try:
        ok = bool(embed_fn(note_id)) if note_id else False
    except Exception as exc:  # noqa: BLE001
        return _record_failure(job.id, exc, note=note)
    _update(job.id, status="EMBEDDED" if ok else "FAILED")
    return {"ok": ok, "job": get_job(idempotency_key).to_dict(), "replayed": True}


def mark_reindex_pending(note_id: int) -> None:
    """Flag a note's derived index for rebuild; the relational record is untouched."""
    _ensure_table()
    execute(
        "UPDATE knowledge_ingestion_jobs SET status = 'REINDEX_PENDING', updated_at = datetime('now') "
        "WHERE note_id = ?",
        (note_id,),
    )


def queue_status() -> dict[str, Any]:
    """Read-only summary of the ingestion ledger."""
    _ensure_table()
    rows = execute("SELECT status, COUNT(*) AS n FROM knowledge_ingestion_jobs GROUP BY status")
    counts = {str(r["status"]): int(r["n"]) for r in rows}
    return {
        "schema": SCHEMA,
        "counts": counts,
        "dead_letter": counts.get("DEAD_LETTER", 0),
        "failed": counts.get("FAILED", 0),
        "pending": counts.get("PENDING", 0),
        "embedded": counts.get("EMBEDDED", 0),
    }


__all__ = [
    "IngestionJob",
    "JOB_STATES",
    "MAX_ATTEMPTS",
    "SCHEMA",
    "classify_error",
    "content_hash",
    "get_job",
    "ingest_with_ledger",
    "is_transient",
    "mark_reindex_pending",
    "queue_status",
    "replay_dead_letter",
]
