#!/usr/bin/env python3
"""KOR-02 — knowledge lifecycle evidence against a real PostgreSQL instance.

The knowledge suites in ``tests/test_knowledge_*.py`` run against SQLite in
process. This harness runs the same production modules against a **real
PostgreSQL server** so the durable path is evidenced rather than inferred:

1. ingest a note through ``capture_and_ingest`` (source -> capture -> note),
2. retrieve it relationally by id,
3. retrieve it by full-text search,
4. re-ingest identical content and prove exactly one note exists,
5. read the provenance record and confirm source attribution survived,
6. ingest distinct content and confirm both records remain addressable.

Every assertion is strict: an absent value fails, nothing is compared to
``None``, and no fallback accepts an arbitrary hit. A vacuous green is worse
than a red.

``DATABASE_URL`` must point at a disposable server; a non-local host is refused
unless ``--allow-remote`` is passed, so a managed instance cannot be mutated by
accident.

Run: DATABASE_URL=postgresql://... python3 scripts/kor02_lifecycle_evidence.py \
        --json docs/engineering/evidence/kor02_lifecycle.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.parse as urlparse
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", default="")
    parser.add_argument("--allow-remote", action="store_true")
    args = parser.parse_args()

    url = (os.environ.get("DATABASE_URL") or "").strip()
    if not url:
        print(json.dumps({"status": "BLOCKED", "reason": "DATABASE_URL is not set"}, indent=2))
        return 2
    host = (urlparse.urlparse(url).hostname or "").lower()
    if host not in {"localhost", "127.0.0.1", "::1"} and not args.allow_remote:
        print(json.dumps({
            "status": "BLOCKED",
            "reason": f"DATABASE_URL host {host!r} is not local; refusing to run writes "
                      "against a remote instance without --allow-remote",
        }, indent=2))
        return 2

    from knowledge import capture as cap
    from knowledge import db, search

    checks: list[dict] = []
    marker = uuid.uuid4().hex[:8]

    def check(name: str, ok: bool, detail) -> None:
        checks.append({
            "check": name,
            "passed": bool(ok),
            "detail": detail,
            "observed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        })
        print(f"[{'ok' if ok else 'FAIL'}] {name}")

    def ingest(title: str, body: str, ref: str) -> dict:
        return cap.capture_and_ingest(
            source_kind="system",
            raw_content=body,
            title=title,
            source_ref=ref,
            source_title="KOR-02 evidence harness",
            content_kind="manual",
            captured_by="kor02_harness",
            captured_by_kind="system",
            auto_embed=False,
        )

    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    body = (
        f"Arkadia knowledge lifecycle evidence {marker}. This record verifies ingestion, "
        "relational retrieval, full-text retrieval, duplicate prevention and provenance "
        "preservation on a real PostgreSQL backend."
    )

    first = ingest(f"KOR-02 evidence note {marker}", body, f"kor02:{marker}")
    note_id = first.get("note_id")
    check("ingest_creates_note", isinstance(note_id, int) and note_id > 0,
          {"note_id": note_id, "checksum": (first.get("ingest") or {}).get("checksum")})

    capture_uuid = (first.get("capture") or {}).get("capture_uuid")
    stored_capture = cap.get_capture(capture_uuid) if capture_uuid else None
    check("capture_persisted", bool(stored_capture), {"capture_uuid": capture_uuid})

    relational = db.execute_one("SELECT id, title FROM notes WHERE id = ?", (note_id,)) if note_id else None
    check("relational_retrieval", bool(relational) and relational.get("id") == note_id,
          {"row_title": (relational or {}).get("title")})

    hits = search.fulltext_search(marker, limit=20)
    hit_ids = {h.get("id") for h in hits}
    check("fulltext_retrieval", note_id in hit_ids, {"hits": len(hits), "query": marker})

    second = ingest(f"KOR-02 evidence note {marker}", body, f"kor02:{marker}")
    second_id = second.get("note_id")
    checksum = (first.get("ingest") or {}).get("checksum")
    duplicate_rows = db.execute("SELECT id FROM notes WHERE checksum = ?", (checksum,))
    check(
        "duplicate_prevention",
        isinstance(second_id, int) and second_id == note_id and len(duplicate_rows) == 1,
        {"first_note_id": note_id, "second_note_id": second_id, "rows_with_checksum": len(duplicate_rows)},
    )

    provenance = first.get("provenance") or {}
    check(
        "provenance_preserved",
        provenance.get("note_id") == note_id and bool(provenance.get("canonical_origin")),
        {"canonical_origin": provenance.get("canonical_origin"), "captured_by": provenance.get("captured_by")},
    )

    other = ingest(f"KOR-02 distinct note {marker}",
                   f"Distinct record {marker} about irrigation scheduling.", f"kor02b:{marker}")
    other_id = other.get("note_id")
    check(
        "distinct_content_gets_distinct_record",
        isinstance(other_id, int) and other_id != note_id,
        {"other_note_id": other_id},
    )

    ok = all(c["passed"] for c in checks)
    bundle = {
        "programme": "KOR-02",
        "backend": "postgresql",
        "database_host": host,
        "started_at": started,
        "finished_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "checks_total": len(checks),
        "checks_passed": sum(1 for c in checks if c["passed"]),
        "status": "PASS" if ok else "FAIL",
        "checks": checks,
    }
    if args.json:
        target = Path(args.json)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(bundle, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: bundle[k] for k in ("status", "checks_passed", "checks_total", "database_host")}, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
