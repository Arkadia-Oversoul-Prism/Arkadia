#!/usr/bin/env python3
"""Read-only, queue-wide PR reconciliation packet.

This tool inventories all open PRs with pagination, gathers bounded evidence,
and reports dependency/path-overlap clusters. It never changes PR state, merges,
or grants readiness. Missing/stale/failed evidence is an exception, not a pass.

Usage:
  GH_TOKEN=... python scripts/pr_batch_reconcile.py --json
  GH_TOKEN=... python scripts/pr_batch_reconcile.py --repo owner/name
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone

API = "https://api.github.com"
DEFAULT_REPO = "Arkadia-Oversoul-Prism/Arkadia"
UA = "arkadia-pr-batch-reconcile"
DEPENDENCY = re.compile(
    r"(?i)\b(?:depends on|dependency|blocked by|requires|after)\s+(?:PR\s*)?#(\d+)\b"
)


class EvidenceError(RuntimeError):
    """A required GitHub read failed or returned an unexpected shape."""


def _token() -> str | None:
    return next((os.environ.get(k) for k in ("GH_TOKEN", "GITHUB_TOKEN", "github_token")
                 if os.environ.get(k)), None)


def _get(token: str, url: str) -> tuple[int, object]:
    req = urllib.request.Request(url, headers={
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": UA,
    })
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, None
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise EvidenceError(f"GET failed ({type(exc).__name__})") from exc


def _url(api: str, path: str, **params: object) -> str:
    query = urllib.parse.urlencode(params)
    return f"{api.rstrip('/')}{path}" + (f"?{query}" if query else "")


def get_object(token: str, api: str, path: str) -> dict:
    status, body = _get(token, f"{api.rstrip('/')}{path}")
    if status != 200 or not isinstance(body, dict):
        raise EvidenceError(f"{path}: HTTP {status} or invalid object")
    return body


def get_pages(token: str, api: str, path: str, *, per_page: int = 100) -> list[dict]:
    """Read every page; any missing page invalidates completeness."""
    items: list[dict] = []
    page = 1
    while True:
        status, body = _get(token, _url(api, path, per_page=per_page, page=page))
        if status != 200 or not isinstance(body, list):
            raise EvidenceError(f"{path} page {page}: HTTP {status} or invalid list")
        items.extend(x for x in body if isinstance(x, dict))
        if len(body) < per_page:
            return items
        page += 1


def inventory(token: str, repo: str, api: str = API) -> list[dict]:
    pulls = get_pages(token, api, f"/repos/{repo}/pulls", per_page=100)
    return sorted(pulls, key=lambda p: int(p.get("number", 0)))


def _files(token: str, api: str, repo: str, number: int) -> list[str]:
    rows = get_pages(token, api, f"/repos/{repo}/pulls/{number}/files")
    return sorted({str(x["filename"]) for x in rows if x.get("filename")})


def _reviews(token: str, api: str, repo: str, number: int) -> dict:
    rows = get_pages(token, api, f"/repos/{repo}/pulls/{number}/reviews")
    latest: dict[str, dict] = {}
    for review in sorted(rows, key=lambda x: x.get("submitted_at") or ""):
        user = (review.get("user") or {}).get("login")
        if user and review.get("state") not in ("PENDING",):
            latest[user] = review
    states = [r.get("state") for r in latest.values()]
    return {"effective_approvals": states.count("APPROVED"),
            "changes_requested": states.count("CHANGES_REQUESTED"),
            "reviewers": sorted(latest)}


def _checks(token: str, api: str, repo: str, sha: str) -> dict:
    """GitHub check-runs is an object envelope, not a bare list.

    ``failing`` keeps each non-success run's *name*, not only its conclusion.
    A conclusion list cannot say which job failed, so a queue-wide packet built
    from conclusions alone forces the reviewer back to one manual ``gh run view``
    per head to find out.
    """
    path = f"/repos/{repo}/commits/{sha}/check-runs"
    rows: list[dict] = []
    page = 1
    while True:
        status, body = _get(token, _url(api, path, per_page=100, page=page))
        if status != 200 or not isinstance(body, dict) or not isinstance(body.get("check_runs"), list):
            raise EvidenceError(f"{path} page {page}: HTTP {status} or invalid check-runs envelope")
        batch = body["check_runs"]
        rows.extend(x for x in batch if isinstance(x, dict))
        if len(batch) < 100:
            break
        page += 1
    statuses = [str((r.get("conclusion") or r.get("status") or "UNKNOWN")).upper()
                for r in rows]
    bad = [s for s in statuses if s != "SUCCESS"]
    failing = sorted({str(r.get("name") or "UNNAMED") for r in rows
                      if str((r.get("conclusion") or r.get("status") or "UNKNOWN")).upper()
                      != "SUCCESS"})
    return {"count": len(rows), "conclusions": statuses,
            "all_success": bool(rows) and not bad,
            "unknown_or_non_success": bad,
            "names": sorted({str(r.get("name") or "UNNAMED") for r in rows}),
            "failing": failing}


def _statuses(token: str, api: str, repo: str, sha: str) -> dict:
    """Commit statuses, which are a separate surface from check-runs.

    A head whose only red is a commit status (``Vercel - arkadia-prism`` and
    friends) reads ``all_success`` on check-runs alone. Reading both keeps the
    packet from certifying a green head that a status has already failed.
    Contexts are namespaced so they cannot collide with a check-run name.
    """
    path = f"/repos/{repo}/commits/{sha}/status"
    status, body = _get(token, f"{api.rstrip('/')}{path}")
    if status != 200 or not isinstance(body, dict) or not isinstance(body.get("statuses"), list):
        raise EvidenceError(f"{path}: HTTP {status} or invalid status envelope")
    rows = [x for x in body["statuses"] if isinstance(x, dict)]
    failing = sorted({f"status:{r.get('context') or 'UNNAMED'}" for r in rows
                      if str(r.get("state") or "UNKNOWN").upper() not in ("SUCCESS", "PENDING")})
    pending = sorted({f"status:{r.get('context') or 'UNNAMED'}" for r in rows
                      if str(r.get("state") or "UNKNOWN").upper() == "PENDING"})
    return {"count": len(rows), "failing": failing, "pending": pending}


def _attribute(head: dict | None, base: dict | None) -> dict:
    """Exonerate a red head against its base tree. This is not a cause oracle.

    The join is by check-run *name* (and namespaced status context) across the
    head SHA and the PR's base SHA. A name red on both is base-tree debt: the
    diff did not introduce it, and a reviewer chasing it is chasing ``main``.

    A name red only on the head is ``HEAD_ONLY_NOT_BASE_DEBT`` -- and nothing
    stronger. A base comparison can *exonerate*; it cannot *convict*. Measured
    on the live queue at 2026-11-29T13:13Z, this axis reported 41 green and 24
    head-only across 65 drafts and zero base-debt, while the ledger's own
    cause read of those same heads found one live external-provider failure
    cascading through several jobs. A transient or environmental failure is red
    only on the head too, so "not red on this base" is a reason to read the run,
    not a finding against the diff. The first draft of this function called the
    state HEAD_ATTRIBUTABLE; the measurement is what refuted the name.

    Two absences are deliberately not a pass. Zero check-runs on the head means
    the gate never ran, and zero on the base means there is no baseline to
    exonerate against -- an empty baseline is unprovable, not empty. Both are
    ``ATTRIBUTION_UNPROVABLE`` rather than defaulting to either bucket, because
    guessing the direction is how 23 heads once got reported as 23 independent
    tree defects when one external-provider failure cascaded.
    """
    if head is None:
        return {"state": "ATTRIBUTION_UNPROVABLE", "reason": "head checks could not be read",
                "attributable": [], "inherited": [], "resolved": []}
    if head.get("count", 0) == 0:
        return {"state": "ATTRIBUTION_UNPROVABLE", "reason": "no check-runs on the head",
                "attributable": [], "inherited": [], "resolved": []}
    if base is None:
        return {"state": "ATTRIBUTION_UNPROVABLE", "reason": "base checks could not be read",
                "attributable": [], "inherited": [], "resolved": []}
    if base.get("count", 0) == 0:
        return {"state": "ATTRIBUTION_UNPROVABLE",
                "reason": "no check-runs on the base tree; a missing baseline is not an empty one",
                "attributable": [], "inherited": [], "resolved": []}
    head_failing = set(head.get("failing") or [])
    base_failing = set(base.get("failing") or [])
    attributable = sorted(head_failing - base_failing)
    inherited = sorted(head_failing & base_failing)
    resolved = sorted(base_failing - head_failing)
    if attributable:
        state = "HEAD_ONLY_NOT_BASE_DEBT"
    elif inherited:
        state = "BASE_TREE_DEBT"
    elif head_failing:
        state = "UNKNOWN"
    else:
        state = "GREEN"
    return {"state": state, "reason": "", "attributable": attributable,
            "inherited": inherited, "resolved": resolved}


def _gate(token: str, api: str, repo: str, sha: str, cache: dict[str, dict]) -> dict:
    """Both gate surfaces for one commit, cached by SHA.

    A queue of 65 heads shares only a handful of base SHAs, so caching the base
    read is what makes a per-PR baseline comparison affordable at all.
    """
    if sha in cache:
        return cache[sha]
    entry: dict = {"checks": None, "statuses": None, "error": ""}
    try:
        entry["checks"] = _checks(token, api, repo, sha)
    except EvidenceError as exc:
        entry["error"] = f"checks: {exc}"
    try:
        entry["statuses"] = _statuses(token, api, repo, sha)
    except EvidenceError as exc:
        entry["error"] = (entry["error"] + "; " if entry["error"] else "") + f"statuses: {exc}"
    cache[sha] = entry
    return entry


def _gate_view(entry: dict) -> dict | None:
    """A comparable identity set, or ``None`` when either surface is missing.

    A statuses read that failed could be hiding a red context, so a partial gate
    is not offered as a baseline. Fail closed rather than compare against a
    surface that was never read.
    """
    if entry.get("checks") is None or entry.get("statuses") is None:
        return None
    failing = sorted(set(entry["checks"].get("failing") or [])
                     | set(entry["statuses"].get("failing") or []))
    identities = len(entry["checks"].get("names") or []) + entry["statuses"].get("count", 0)
    return {"count": identities, "failing": failing}


def _dependencies(pr: dict, known: set[int]) -> list[int]:
    text = "\n".join(str(pr.get(k) or "") for k in ("title", "body"))
    number = int(pr.get("number", 0))
    return sorted({int(m.group(1)) for m in DEPENDENCY.finditer(text)
                   if int(m.group(1)) in known and int(m.group(1)) != number})


def build_packet(token: str, repo: str, api: str = API) -> dict:
    prs = inventory(token, repo, api)
    numbers = {int(p["number"]) for p in prs}
    rows, errors = [], []
    gate_cache: dict[str, dict] = {}
    attribution_errors: list[str] = []
    for listed in prs:
        n = int(listed["number"])
        base = listed.get("base") or {}
        head = listed.get("head") or {}
        row = {
            "number": n, "title": listed.get("title", ""),
            "url": listed.get("html_url", ""),
            "draft": bool(listed.get("draft")),
            "state": listed.get("state", "UNKNOWN"),
            "base": base.get("ref", "UNKNOWN"),
            "base_sha": base.get("sha"),
            "head_branch": head.get("ref", "UNKNOWN"),
            "head_sha": head.get("sha"),
            "author": (listed.get("user") or {}).get("login", "UNKNOWN"),
            "labels": sorted(x.get("name", "") for x in listed.get("labels", [])),
            "dependencies": _dependencies(listed, numbers),
            "changed_files": [], "mergeable": "UNKNOWN",
            "checks": {"all_success": False, "reason": "NOT_FETCHED"},
            "statuses": {"failing": [], "pending": [], "reason": "NOT_FETCHED"},
            "attribution": {"state": "ATTRIBUTION_UNPROVABLE",
                            "reason": "NOT_FETCHED", "attributable": [],
                            "inherited": [], "resolved": []},
            "reviews": {"effective_approvals": 0, "changes_requested": 0},
            "evidence_errors": [],
            "classification": "HUMAN_REVIEW_REQUIRED",
        }
        try:
            detail = get_object(token, api, f"/repos/{repo}/pulls/{n}")
            row["mergeable"] = ("UNKNOWN" if detail.get("mergeable") is None else
                               "CLEAN" if detail.get("mergeable") else "CONFLICT")
            row["mergeable_state"] = str(detail.get("mergeable_state") or "UNKNOWN").lower()
        except EvidenceError as exc:
            row["evidence_errors"].append(f"detail: {exc}")
        try:
            row["changed_files"] = _files(token, api, repo, n)
        except EvidenceError as exc:
            row["evidence_errors"].append(f"files: {exc}")
        try:
            row["reviews"] = _reviews(token, api, repo, n)
        except EvidenceError as exc:
            row["evidence_errors"].append(f"reviews: {exc}")
        sha = row.get("head_sha")
        base_sha = row.get("base_sha")
        if sha:
            head_gate = _gate(token, api, repo, sha, gate_cache)
            if head_gate["checks"] is not None:
                row["checks"] = head_gate["checks"]
            if head_gate["statuses"] is not None:
                row["statuses"] = head_gate["statuses"]
            if head_gate["error"]:
                row["evidence_errors"].append(head_gate["error"])
            if base_sha:
                base_gate = _gate(token, api, repo, base_sha, gate_cache)
                if base_gate["error"]:
                    attribution_errors.append(f"#{n} base {base_sha[:10]}: {base_gate['error']}")
                row["attribution"] = _attribute(
                    _gate_view(head_gate), _gate_view(base_gate)
                )
                row["attribution"]["base_sha"] = base_sha
            else:
                row["attribution"] = {
                    "state": "ATTRIBUTION_UNPROVABLE",
                    "reason": "the PR reports no base SHA", "attributable": [],
                    "inherited": [], "resolved": []}
        else:
            row["evidence_errors"].append("checks: missing exact head SHA")
        # Deliberately advisory: this script does not certify M1-M13, branch
        # protection, CODEOWNERS, reserved decisions, or semantic review.
        if row["draft"]:
            row["classification"] = "DRAFT_OWNER_ACTION"
        elif row["evidence_errors"]:
            row["classification"] = "EVIDENCE_INCOMPLETE"
        elif row["dependencies"]:
            row["classification"] = "DEPENDENCY_ORDER_REVIEW"
        elif row["mergeable"] == "CONFLICT" or row.get("mergeable_state") == "dirty":
            row["classification"] = "CONFLICT_REVIEW"
        elif row["mergeable"] != "CLEAN" or row.get("mergeable_state") != "clean":
            row["classification"] = "MERGEABILITY_UNKNOWN"
        elif not row["checks"]["all_success"]:
            row["classification"] = "CHECKS_NOT_GREEN_OR_UNKNOWN"
        elif row["reviews"]["changes_requested"]:
            row["classification"] = "CHANGES_REQUESTED"
        else:
            row["classification"] = "FULL_HUMAN_REVIEW_REQUIRED"
        if row["evidence_errors"]:
            errors.append({"pr": n, "errors": row["evidence_errors"]})
        rows.append(row)

    # Composition is a conservative changed-path overlap map, not a claim of
    # semantic conflict. It makes shared-file clusters visible for reviewer triage.
    owners: dict[str, list[int]] = defaultdict(list)
    for row in rows:
        for path in row["changed_files"]:
            owners[path].append(row["number"])
    overlaps = [{"path": path, "prs": sorted(nums)}
                for path, nums in sorted(owners.items()) if len(nums) > 1]
    adjacency: dict[int, set[int]] = defaultdict(set)
    for item in overlaps:
        for n in item["prs"]:
            adjacency[n].update(x for x in item["prs"] if x != n)
    clusters = []
    seen: set[int] = set()
    for n in sorted(adjacency):
        if n in seen:
            continue
        stack, group = [n], set()
        while stack:
            current = stack.pop()
            if current in group:
                continue
            group.add(current)
            stack.extend(adjacency[current] - group)
        seen.update(group)
        clusters.append(sorted(group))
    attribution_states = sorted({r["attribution"]["state"] for r in rows})
    return {
        "schema": "arkadia.pr-batch-reconciliation.v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "repository": repo,
        "complete_inventory": True,
        "open_pr_count": len(rows),
        "evidence_error_count": len(errors),
        "classification_counts": {k: sum(r["classification"] == k for r in rows)
                                  for k in sorted({r["classification"] for r in rows})},
        # A single ladder cannot carry two independent facts. `classification`
        # short-circuits on `draft`, so on a queue where every PR is a draft it
        # reports DRAFT_OWNER_ACTION for all of them and says nothing about the
        # gate. `attribution` is the orthogonal axis: it answers "is this head
        # red because of its own diff, or because the base tree is red?"
        "attribution_counts": {k: sum(r["attribution"]["state"] == k for r in rows)
                               for k in attribution_states},
        "attribution_errors": attribution_errors,
        "composition": {"overlapping_paths": overlaps, "clusters": clusters},
        "exceptions": errors,
        "pull_requests": rows,
        "authority": {
            "read_only": True,
            "merge_or_mutation_performed": False,
            "ready_for_merge_authorized": False,
            "note": "Packet is triage evidence only. M1-M13, branch protection, reserved-human decisions, and semantic composition require independent review. Never treat a classification as merge authorization.",
            "gate_axis": "attribution.state BASE_TREE_DEBT exonerates a red head (the same check name is red on the PR's base SHA). HEAD_ONLY_NOT_BASE_DEBT is a prompt to read the run, not a verdict on the diff: a transient or external-provider failure is red only on the head too."
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=DEFAULT_REPO)
    parser.add_argument("--api", default=API)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    token = _token()
    if not token:
        print("ERROR: GH_TOKEN/GITHUB_TOKEN is required; no token is printed.", file=sys.stderr)
        return 2
    try:
        packet = build_packet(token, args.repo, args.api)
    except EvidenceError as exc:
        print(f"ERROR: inventory incomplete; no packet emitted: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(packet, indent=2))
    else:
        print(f"{packet['open_pr_count']} open PRs | {packet['evidence_error_count']} evidence errors")
        for status, count in packet["classification_counts"].items():
            print(f"{status:34} {count:>3}")
        for state, count in packet["attribution_counts"].items():
            print(f"  gate {state:29} {count:>3}")
        if packet["attribution_errors"]:
            print(f"  attribution errors: {len(packet['attribution_errors'])}")
        print(f"Composition clusters: {packet['composition']['clusters']}")
        print("READ-ONLY: no PR state or repository mutation performed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
