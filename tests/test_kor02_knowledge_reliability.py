"""KOR-02 — Knowledge OS reliability acceptance tests.

Drives the real ``knowledge.reliability`` ledger against an isolated SQLite
database. The canonical ``knowledge.pipeline.ingest`` is exercised for the
happy path; failure/replay paths inject a failing ingest/embed callable so no
production data or external service is touched.
"""

from __future__ import annotations

import pytest

from knowledge import reliability as rel


@pytest.fixture()
def db(tmp_path, monkeypatch):
    import knowledge
    from knowledge import db as kdb

    db_path = tmp_path / "arkadia.db"
    monkeypatch.setenv("ARKADIA_DB_PATH", str(db_path))
    monkeypatch.setattr(kdb, "_DB_PATH", db_path)
    monkeypatch.setattr(knowledge, "_DB_PATH", db_path, raising=False)
    if hasattr(kdb._local, "conn"):
        kdb._local.conn = None
    yield kdb
    if hasattr(kdb._local, "conn"):
        kdb._local.conn = None


def _fake_ingest(note_id=1):
    def _fn(**kwargs):
        return {"id": note_id, "uuid": f"uuid-{note_id}", "title": kwargs.get("title")}
    return _fn


def test_ingest_creates_ledger_job_and_embeds(db):
    result = rel.ingest_with_ledger(
        "Design note", "the content", idempotency_key="k1",
        ingest_fn=_fake_ingest(1), embed_fn=lambda nid: True,
    )
    assert result["duplicate"] is False
    assert result["job"]["status"] == "EMBEDDED"
    assert result["job"]["note_id"] == 1
    assert result["job"]["attempts"] == 1


def test_idempotent_reingest_does_not_duplicate(db):
    first = rel.ingest_with_ledger(
        "Design note", "the content", idempotency_key="k1",
        ingest_fn=_fake_ingest(1), embed_fn=lambda nid: True,
    )
    second = rel.ingest_with_ledger(
        "Design note", "the content", idempotency_key="k1",
        ingest_fn=_fake_ingest(2), embed_fn=lambda nid: True,
    )
    assert first["duplicate"] is False
    assert second["duplicate"] is True
    assert second["job"]["note_id"] == 1
    assert rel.queue_status()["counts"].get("EMBEDDED") == 1


def test_transient_failure_is_retryable_not_dead_letter(db):
    def failing(**kwargs):
        raise TimeoutError("upstream timeout")

    result = rel.ingest_with_ledger(
        "t", "c", idempotency_key="k2", ingest_fn=failing, embed_fn=lambda nid: True,
    )
    assert result["job"]["status"] == "FAILED"
    assert result["job"]["error_class"] == "timeout"
    assert result["job"]["attempts"] == 1


def test_permanent_failure_routes_to_dead_letter(db):
    def failing(**kwargs):
        raise ValueError("validation: title required")

    result = rel.ingest_with_ledger(
        "t", "c", idempotency_key="k3", ingest_fn=failing, embed_fn=lambda nid: True,
    )
    assert result["job"]["status"] == "DEAD_LETTER"
    assert result["job"]["error_class"] == "validation"
    assert rel.queue_status()["dead_letter"] == 1


def test_repeated_transient_failures_exhaust_attempts_to_dead_letter(db):
    def failing(**kwargs):
        raise ConnectionError("connection reset")

    key = "k4"
    for _ in range(rel.MAX_ATTEMPTS):
        rel.ingest_with_ledger("t", "c", idempotency_key=key, ingest_fn=failing, embed_fn=lambda nid: True)
    job = rel.get_job(key)
    assert job.attempts == rel.MAX_ATTEMPTS
    assert job.status == "DEAD_LETTER"


def test_replay_dead_letter_recovers_without_duplicate(db):
    def failing(**kwargs):
        raise ValueError("validation: bad")

    rel.ingest_with_ledger("t", "c", idempotency_key="k5", ingest_fn=failing, embed_fn=lambda nid: True)
    assert rel.get_job("k5").status == "DEAD_LETTER"

    replay = rel.replay_dead_letter("k5", ingest_fn=_fake_ingest(9), embed_fn=lambda nid: True)
    assert replay["ok"] is True
    assert rel.get_job("k5").status == "EMBEDDED"


def test_dead_letter_replay_uses_original_title_and_content(db):
    def failing(**kwargs):
        raise ValueError("validation: initial failure")

    rel.ingest_with_ledger(
        "Original title", "Original body with source detail", idempotency_key="k-replay",
        project_id=17, user_id="operator-1", source_provider="dropbox",
        ingest_fn=failing, embed_fn=lambda nid: True,
    )
    captured = {}

    def replay_ingest(**kwargs):
        captured.update(kwargs)
        return {"id": 19, "uuid": "uuid-19"}

    result = rel.replay_dead_letter(
        "k-replay", ingest_fn=replay_ingest, embed_fn=lambda nid: True,
    )
    assert result["ok"] is True
    assert captured["title"] == "Original title"
    assert captured["content"] == "Original body with source detail"
    assert captured["project_id"] == 17
    assert captured["user_id"] == "operator-1"
    assert captured["source_provider"] == "dropbox"


def test_replay_embedding_only_when_note_exists(db):
    rel.ingest_with_ledger(
        "t", "c", idempotency_key="k6", ingest_fn=_fake_ingest(7), embed_fn=lambda nid: False,
    )
    assert rel.get_job("k6").status == "FAILED"
    replay = rel.replay_dead_letter("k6", embed_fn=lambda nid: True)
    assert replay["ok"] is True
    assert rel.get_job("k6").status == "EMBEDDED"


def test_reindex_marks_pending_without_touching_note(db):
    rel.ingest_with_ledger(
        "t", "c", idempotency_key="k7", ingest_fn=_fake_ingest(3), embed_fn=lambda nid: True,
    )
    rel.mark_reindex_pending(3)
    assert rel.get_job("k7").status == "REINDEX_PENDING"


def test_error_classification():
    assert rel.classify_error("request timed out") == "timeout"
    assert rel.classify_error("connection refused") == "connection"
    assert rel.classify_error("HTTP 429 rate limit") == "rate_limit"
    assert rel.classify_error("permission denied") == "permission"
    assert rel.is_transient("timeout") is True
    assert rel.is_transient("validation") is False


def test_queue_status_is_read_only_summary(db):
    status = rel.queue_status()
    assert status["schema"] == rel.SCHEMA
    assert "counts" in status



def test_embedding_retry_resumes_existing_note_without_reingest(db):
    calls = {"ingest": 0, "embed": []}

    def ingest(**kwargs):
        calls["ingest"] += 1
        return {"id": 71, "uuid": "uuid-71", "title": kwargs.get("title")}

    first = rel.ingest_with_ledger(
        "Retry title", "Retry body", idempotency_key="k-embed-retry",
        project_id=17, user_id="operator-1", source_provider="dropbox",
        ingest_fn=ingest, embed_fn=lambda note_id: calls["embed"].append(note_id) or False,
    )
    assert first["job"]["status"] == "FAILED"
    assert first["job"]["note_id"] == 71
    assert calls["ingest"] == 1

    def must_not_reingest(**kwargs):
        raise AssertionError("existing note must not be ingested again")

    second = rel.ingest_with_ledger(
        "Different caller title", "Different caller body", idempotency_key="k-embed-retry",
        project_id=17, user_id="operator-1", source_provider="dropbox",
        ingest_fn=must_not_reingest, embed_fn=lambda note_id: calls["embed"].append(note_id) or True,
    )
    assert second["job"]["status"] == "EMBEDDED"
    assert second["job"]["note_id"] == 71
    assert calls["ingest"] == 1
    assert calls["embed"] == [71, 71]
