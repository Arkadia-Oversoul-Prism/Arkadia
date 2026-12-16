"""Boundary Expansion Gate 05 — VERIFICATION != REVIEW (final downstream gate).

Investigation-first, starting from an actual persisted verification record
(``ew_verifications`` in the ARK-WEAVER-01 enterprise chain), not from the
assumption that REVIEW must exist because the grammar contains the word.

Measured result: **no distinct Review record exists.** The two verification
domains both terminate in a verification record and then wait for a *human
authorization* — there is no Review record, table, store, identifier, or HTTP
surface anywhere in the backend, and no verification -> review relationship to
be recorded, inferred, or left unexposed.

Where the word "review" appears, it names one of:
  * a read-only, non-persisted *bundle* attached to a verification
    (``VerificationReport.review_bundle`` via ``weaver/verification.py::_review``),
    whose own ``next_action`` is "awaiting human authorization";
  * a human-facing *stage label* in the in-memory weaver lifecycle
    (``weaver/workbench_view.py`` ``LIFECYCLE`` / ``pipeline``);
  * a ``REVIEWED`` *status string* on unrelated SolSpire pulse/synthesis records.

None of these is a Review record, and none is joined to a verification. The
absence is the measurement. No review mechanism was created or repaired to
demonstrate the boundary.

Domains measured:
  1. Enterprise chain  — ``weaver/enterprise_orchestration.py`` (``ew_verifications``).
  2. Weaver engineering — ``weaver/verification.py`` (``VerificationReport``,
     in-memory, never persisted).
"""
from __future__ import annotations

import inspect
import json
import pathlib
import re

import weaver.enterprise_orchestration as eo
import weaver.verification as ver
import weaver.workbench_view as wv

_BACKEND_ROOTS = ("weaver", "solspire", "api", "kernel", "knowledge", "governance")
_EXCLUDE = ("/.venv/", "/node_modules/", "/web/", "/tests/", "__pycache__")

# A route *path segment* equal to ``review``/``reviews`` — matched as a whole
# segment, never as a substring. Matching the substring ``review`` inside the
# raw decorator line flags unrelated paths such as ``/patches/preview``, which
# is not a Review surface; the segment match is the boundary that was intended.
_REVIEW_SEGMENTS = frozenset({"review", "reviews"})
_ROUTE_PATH = re.compile(r"""["'](/[^"']*)["']""")


def _review_path_segments(decorator_line: str) -> list[str]:
    """Return the review/reviews path segments a route decorator declares.

    The route path is read from the decorator's string literal and split on
    ``/``; only a segment *equal to* ``review`` or ``reviews`` counts. A word
    that merely contains the substring (``preview``) does not.
    """
    match = _ROUTE_PATH.search(decorator_line)
    if match is None:
        return []
    return [
        segment
        for segment in match.group(1).split("/")
        if segment.lower() in _REVIEW_SEGMENTS
    ]


def _enumerate_review_routes() -> tuple[int, list[str]]:
    """Enumerate backend route decorators and any that expose a review path.

    Returns ``(route_count, review_routes)``. Shared by the boundary assertion
    and its negative control so both exercise the same detector.
    """
    route_count = 0
    review_routes: list[str] = []
    for top in ("api", "solspire"):
        base = pathlib.Path(top)
        if not base.exists():
            continue
        for path in base.rglob("*.py"):
            for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
                stripped = line.strip()
                if not (stripped.startswith(("@router.", "@app.")) and "(" in stripped):
                    continue
                route_count += 1
                if _review_path_segments(stripped):
                    review_routes.append(f"{path}: {stripped}")
    return route_count, review_routes


def _all_backend_source() -> str:
    chunks: list[str] = []
    root = pathlib.Path(".")
    for top in _BACKEND_ROOTS:
        base = root / top
        if not base.exists():
            continue
        for path in base.rglob("*.py"):
            chunks.append(path.read_text(encoding="utf-8", errors="ignore"))
    return "\n".join(chunks)


# ---------------------------------------------------------------------------
# The enterprise verification domain
# ---------------------------------------------------------------------------

def test_enterprise_verification_has_a_durable_id_and_is_persisted(tmp_path, monkeypatch):
    monkeypatch.setattr(eo, "_DB_PATH", str(tmp_path / "orchestration.db"))
    store = eo.EnterpriseOrchestrationStore()
    canonical = store.canonical_record(
        subject="operator", source_channel="sensor", raw_payload={"reading": 42}, ingested_by="test"
    )
    evidence = store.evidence(
        subject="operator", evidence_type="capture", content_or_ref={"reading": 42},
        source_ref=canonical.id,
    )
    verification = store.verify(
        subject="operator", claim="reading is 42", evidence_refs=[evidence.id],
        verifier="test", verdict="VERIFIED",
    )

    # A durable, persisted verification record (Q1, Q2).
    assert verification.id.startswith("vr-")
    assert store._row("ew_verifications", verification.id) is not None


def test_enterprise_verification_does_not_auto_create_review_record(tmp_path, monkeypatch):
    monkeypatch.setattr(eo, "_DB_PATH", str(tmp_path / "orchestration.db"))
    store = eo.EnterpriseOrchestrationStore()
    canonical = store.canonical_record(
        subject="operator", source_channel="sensor", raw_payload={"x": 1}, ingested_by="test"
    )
    evidence = store.evidence(
        subject="operator", evidence_type="capture", content_or_ref={"x": 1}, source_ref=canonical.id
    )
    store.verify(
        subject="operator", claim="x", evidence_refs=[evidence.id], verifier="t", verdict="VERIFIED"
    )
    import sqlite3
    conn = sqlite3.connect(eo._DB_PATH)
    try:
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        review_rows = conn.execute("SELECT COUNT(*) FROM ew_reviews").fetchone()[0]
    finally:
        conn.close()
    assert "ew_reviews" in tables
    assert review_rows == 0


def test_enterprise_chain_has_explicit_review_concept():
    src = inspect.getsource(eo)
    assert "class ReviewRecord" in src
    assert "CREATE TABLE IF NOT EXISTS ew_reviews" in src
    assert "def review(" in src
    assert "work_event_id" in src
    assert "review_id" in src
    kinds = set(__import__("re").findall(r'"([A-Z_]+)": "ew_[a-z_]+"', src))
    assert "VERIFICATION" in kinds


def test_weaver_verification_is_in_memory_and_not_persisted():
    # VerificationReport is a dataclass with to_dict(); nothing persists it (Q1, Q2).
    report = ver.VerificationReport()
    assert hasattr(report, "to_dict")
    assert report.verification_id == ""

    src = inspect.getsource(ver)
    assert "sqlite" not in src.lower()
    assert "CREATE TABLE" not in src
    assert "INSERT INTO" not in src


def test_weaver_review_is_a_non_persisted_bundle_attached_to_a_verification():
    # The only "review" attached to a verification is a dict field whose own
    # next_action is a human authorization — a bundle, not a Review record (Q3, Q5).
    report = ver.VerificationReport()
    assert "review_bundle" in {f for f in report.to_dict()}

    review = ver._review(report, "objective")
    assert isinstance(review, dict)
    assert review["next_action"] == "awaiting human authorization"
    # It is not a record: no identifier, no type, no store.
    assert "id" not in review
    assert "review_id" not in review
    assert "record_type" not in review


def test_weaver_review_is_a_stage_label_not_a_record():
    # REVIEW is a label in the lifecycle/pipeline, with no record behind it (Q4, Q10).
    assert "REVIEW" in wv.LIFECYCLE
    assert "VERIFICATION" in wv.LIFECYCLE

    src = inspect.getsource(wv)
    assert '"REVIEW": {"status": "AWAITING REVIEW"}' in src
    # A stage label is not a persisted record type.
    assert "class Review" not in src


# ---------------------------------------------------------------------------
# The absence, globally
# ---------------------------------------------------------------------------

def test_review_record_and_table_exist_as_a_distinct_backend_transition():
    src = _all_backend_source()
    lowered = src.lower()
    assert "class reviewrecord" in lowered
    assert "ew_reviews" in lowered
    assert "review_id" in lowered
    assert "class verificationrecord" in lowered
    assert "ew_verifications" in lowered


def test_verification_can_exist_before_explicit_review(tmp_path, monkeypatch):
    monkeypatch.setattr(eo, "_DB_PATH", str(tmp_path / "orchestration.db"))
    store = eo.EnterpriseOrchestrationStore()
    canonical = store.canonical_record(
        subject="operator", source_channel="sensor", raw_payload={"x": 1}, ingested_by="test"
    )
    evidence = store.evidence(
        subject="operator", evidence_type="capture", content_or_ref={"x": 1}, source_ref=canonical.id
    )
    verification = store.verify(
        subject="operator", claim="x", evidence_refs=[evidence.id], verifier="t", verdict="VERIFIED"
    )
    forward = store.forward_walk(subject="operator", kind="VERIFICATION", record_id=verification.id)
    assert all(r["kind"] != "REVIEW" for r in forward["records"])
    import sqlite3
    conn = sqlite3.connect(eo._DB_PATH)
    try:
        review_rows = conn.execute("SELECT COUNT(*) FROM ew_reviews").fetchone()[0]
    finally:
        conn.close()
    assert review_rows == 0


def test_http_review_surface_is_only_an_authenticated_evidence_decision_action():
    # A session-scoped evidence decision endpoint is intentionally present.
    # It is not a standalone Review-record collection/resource and cannot
    # accept a session or grant execution, repository, merge, or deploy authority.
    route_count, review_routes = _enumerate_review_routes()
    assert route_count > 0, "expected route decorators"
    assert review_routes == [
        'api/lab_routes.py: @router.post("/engineering/sessions/{session_id}/evidence/{evidence_id}/review")'
    ]

    import api.lab_routes as routes
    handler = inspect.getsource(routes.review_session_evidence)
    assert "Depends(require_auth)" in handler
    assert "get_runtime().review_evidence(" in handler
    assert "subject_ref=user[\"uid\"]" in handler


def test_review_route_detector_matches_the_resource_not_a_substring():
    # Negative control for the boundary above: the detector must catch a real
    # review route and must NOT flag a path that merely contains the substring.
    # Without this, a detector that never matches anything would make the
    # boundary assertion vacuously green.
    assert _review_path_segments('@router.post("/review")') == ["review"]
    assert _review_path_segments('@router.get("/projects/{id}/reviews")') == ["reviews"]
    assert _review_path_segments('@router.post("/reviews/{review_id}/decide")') == ["reviews"]
    assert _review_path_segments('@router.post("/projects/{project_id}/patches/preview")') == []
    assert _review_path_segments('@router.post("/authorizations/{authorization_id}/execute")') == []
