"""Fail-closed contracts for the read-only PR batch reconciliation packet."""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "pr_batch_reconcile", ROOT / "scripts" / "pr_batch_reconcile.py"
)
assert SPEC and SPEC.loader
mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mod)


def test_dependency_parser_only_records_explicit_known_pr_dependencies():
    pr = {"number": 8, "title": "cleanup", "body": "Depends on #3; after PR #5"}
    assert mod._dependencies(pr, {3, 5, 8, 12}) == [3, 5]
    assert mod._dependencies({"number": 8, "body": "see #12"}, {12, 8}) == []


def test_check_runs_envelope_is_paginated_and_pending_fails_closed(monkeypatch):
    calls = []

    def fake_get(token, url):
        calls.append(url)
        if "page=1" in url:
            return 200, {"total_count": 2, "check_runs": [
                {"status": "completed", "conclusion": "success"},
                {"status": "in_progress", "conclusion": None},
            ]}
        return 200, {"total_count": 2, "check_runs": []}

    monkeypatch.setattr(mod, "_get", fake_get)
    result = mod._checks("token", "https://api.test", "owner/repo", "abc")
    assert result["count"] == 2
    assert result["all_success"] is False
    assert result["unknown_or_non_success"] == ["IN_PROGRESS"]
    assert len(calls) == 1  # short page terminates; no phantom second page


def test_check_runs_empty_is_not_a_pass(monkeypatch):
    monkeypatch.setattr(mod, "_get", lambda *args: (200, {"total_count": 0, "check_runs": []}))
    result = mod._checks("token", "https://api.test", "owner/repo", "abc")
    assert result["count"] == 0
    assert result["all_success"] is False


def test_inventory_pagination_failure_is_fatal_and_incomplete(monkeypatch):
    monkeypatch.setattr(mod, "_get", lambda *args: (502, {"message": "upstream"}))
    try:
        mod.inventory("token", "owner/repo", "https://api.test")
    except mod.EvidenceError as exc:
        assert "page 1" in str(exc)
    else:
        raise AssertionError("partial inventory must not be emitted as complete")


def test_merge_authority_is_never_granted_by_packet_schema():
    # The public packet has an explicit no-mutation/no-authorization contract.
    source = (ROOT / "scripts" / "pr_batch_reconcile.py").read_text()
    assert '"ready_for_merge_authorized": False' in source
    assert '"merge_or_mutation_performed": False' in source


def _run(name, conclusion):
    return {"name": name, "status": "completed", "conclusion": conclusion}


def test_attribution_separates_head_only_failure_from_base_tree_debt():
    head = {"count": 2, "failing": ["gate-a", "external-beta"]}
    base = {"count": 2, "failing": ["external-beta"]}
    result = mod._attribute(head, base)
    assert result["state"] == "HEAD_ONLY_NOT_BASE_DEBT"
    assert result["attributable"] == ["gate-a"]
    assert result["inherited"] == ["external-beta"]
    assert result["resolved"] == []


def test_attribution_calls_a_failure_present_on_both_trees_base_debt():
    head = {"count": 2, "failing": ["external-beta"]}
    base = {"count": 2, "failing": ["external-beta"]}
    result = mod._attribute(head, base)
    assert result["state"] == "BASE_TREE_DEBT"
    assert result["attributable"] == []
    assert result["inherited"] == ["external-beta"]


def test_attribution_reports_a_green_head_as_green():
    result = mod._attribute({"count": 2, "failing": []}, {"count": 2, "failing": []})
    assert result["state"] == "GREEN"


def test_attribution_refuses_an_empty_base_baseline():
    """Negative control: a missing baseline must not become a bucket.

    The pre-repair shape had no baseline at all and reported a red head as a
    tree defect. An empty baseline is the same mistake one step later, so it has
    to be unprovable rather than 'nothing inherited'.
    """
    head = {"count": 3, "failing": ["gate-a"]}
    assert mod._attribute(head, {"count": 0, "failing": []})["state"] == "ATTRIBUTION_UNPROVABLE"
    assert mod._attribute(head, None)["state"] == "ATTRIBUTION_UNPROVABLE"
    assert mod._attribute(None, {"count": 3, "failing": []})["state"] == "ATTRIBUTION_UNPROVABLE"
    assert mod._attribute({"count": 0, "failing": []}, {"count": 3, "failing": []})["state"] \
        == "ATTRIBUTION_UNPROVABLE"


def test_status_contexts_cannot_collide_with_a_check_run_name(monkeypatch):
    def fake_get(token, url):
        assert url.endswith("/status")
        return 200, {"state": "failure", "statuses": [
            {"context": "Vercel", "state": "failure"},
            {"context": "Vercel", "state": "success"},
            {"context": "ci", "state": "pending"},
        ]}

    monkeypatch.setattr(mod, "_get", fake_get)
    result = mod._statuses("token", "https://api.test", "owner/repo", "abc")
    assert result["failing"] == ["status:Vercel"]
    assert result["pending"] == ["status:ci"]


def test_gate_view_fails_closed_when_either_surface_is_missing():
    checks = {"count": 1, "names": ["gate-a"], "failing": ["gate-a"]}
    statuses = {"count": 0, "failing": [], "pending": []}
    assert mod._gate_view({"checks": checks, "statuses": None, "error": "statuses: 502"}) is None
    assert mod._gate_view({"checks": None, "statuses": statuses, "error": "checks: 502"}) is None
    merged = mod._gate_view({"checks": checks, "statuses": statuses, "error": ""})
    assert merged["failing"] == ["gate-a"]


def _fake_api(pulls, gates, detail_mergeable=True):
    """A tiny GitHub stand-in: pulls, detail, files, reviews, gates."""
    calls: list[str] = []

    def fake_get(token, url):
        calls.append(url)
        if "/pulls?" in url:
            return 200, pulls
        for number, pr in enumerate(pulls, start=1):
            if f"/pulls/{pr['number']}/files" in url:
                return 200, []
            if f"/pulls/{pr['number']}/reviews" in url:
                return 200, []
            if url.endswith(f"/pulls/{pr['number']}"):
                return 200, {"mergeable": detail_mergeable, "mergeable_state": "clean"}
        for sha, (runs, statuses) in gates.items():
            if f"/commits/{sha}/check-runs" in url:
                return 200, {"total_count": len(runs), "check_runs": runs}
            if f"/commits/{sha}/status" in url:
                return 200, {"state": "success", "statuses": statuses}
        return 404, {"message": "not found"}

    return fake_get, calls


def _pull(number, head_sha, base_sha, draft=True):
    return {
        "number": number, "title": f"pr {number}", "body": "",
        "html_url": f"https://example.test/pull/{number}",
        "draft": draft, "state": "open",
        "base": {"ref": "main", "sha": base_sha},
        "head": {"ref": f"b{number}", "sha": head_sha},
        "user": {"login": "owner"}, "labels": [],
    }


def test_packet_exposes_the_gate_axis_that_the_classification_ladder_collapses(monkeypatch):
    """Both PRs are drafts, so `classification` cannot tell them apart.

    This is the measured shape of the live queue: 65 open PRs, all drafts, so
    the ladder reports DRAFT_OWNER_ACTION 65 times and the gate state -- the
    thing a reviewer needs -- is not in the packet at all.
    """
    pulls = [_pull(1, "head1", "base1"), _pull(2, "head2", "base1")]
    gates = {
        "head1": ([_run("gate-a", "failure"), _run("beta", "failure")], []),
        "head2": ([_run("gate-a", "success"), _run("beta", "failure")], []),
        "base1": ([_run("gate-a", "success"), _run("beta", "failure")], []),
    }
    fake_get, _ = _fake_api(pulls, gates)
    monkeypatch.setattr(mod, "_get", fake_get)
    packet = mod.build_packet("token", "owner/repo", "https://api.test")

    by_number = {row["number"]: row for row in packet["pull_requests"]}
    assert by_number[1]["classification"] == "DRAFT_OWNER_ACTION"
    assert by_number[2]["classification"] == "DRAFT_OWNER_ACTION"
    assert by_number[1]["attribution"]["state"] == "HEAD_ONLY_NOT_BASE_DEBT"
    assert by_number[1]["attribution"]["attributable"] == ["gate-a"]
    assert by_number[2]["attribution"]["state"] == "BASE_TREE_DEBT"
    assert by_number[2]["attribution"]["inherited"] == ["beta"]
    assert packet["attribution_counts"] == {"BASE_TREE_DEBT": 1, "HEAD_ONLY_NOT_BASE_DEBT": 1}


def test_base_gate_is_read_once_per_distinct_base_sha(monkeypatch):
    pulls = [_pull(1, "head1", "base1"), _pull(2, "head2", "base1"), _pull(3, "head3", "base2")]
    gates = {sha: ([_run("gate-a", "success")], []) for sha in
             ("head1", "head2", "head3", "base1", "base2")}
    fake_get, calls = _fake_api(pulls, gates)
    monkeypatch.setattr(mod, "_get", fake_get)
    mod.build_packet("token", "owner/repo", "https://api.test")
    assert sum("/commits/base1/check-runs" in url for url in calls) == 1
    assert sum("/commits/base2/check-runs" in url for url in calls) == 1
    assert sum("/commits/head1/check-runs" in url for url in calls) == 1


def test_packet_never_reads_the_head_sha_as_its_own_baseline(monkeypatch):
    """A head equal to its base must not be compared with itself."""
    pulls = [_pull(1, "same", "same")]
    gates = {"same": ([_run("gate-a", "failure")], [])}
    fake_get, _ = _fake_api(pulls, gates)
    monkeypatch.setattr(mod, "_get", fake_get)
    packet = mod.build_packet("token", "owner/repo", "https://api.test")
    row = packet["pull_requests"][0]
    assert row["attribution"]["state"] == "BASE_TREE_DEBT"
    assert row["attribution"]["base_sha"] == "same"


def test_a_head_only_failure_is_never_reported_as_attribution_to_the_diff():
    """The name is the contract: exonerate, do not convict.

    Measured on the live queue, 24 of 65 heads were red only on the head while
    the ledger's cause read of the same heads found one external-provider
    failure. A base comparison cannot tell a transient failure from a
    diff-caused one, so the state must not read as a verdict against the diff.
    """
    result = mod._attribute({"count": 2, "failing": ["external-beta"]},
                            {"count": 2, "failing": []})
    assert result["state"] == "HEAD_ONLY_NOT_BASE_DEBT"
    assert "ATTRIBUTABLE" not in result["state"].replace("NOT_BASE_DEBT", "")
    source = (ROOT / "scripts" / "pr_batch_reconcile.py").read_text()
    assert "HEAD_ATTRIBUTABLE" not in source.replace("HEAD_ATTRIBUTABLE; the measurement", "")
    assert "cannot *convict*" in source
