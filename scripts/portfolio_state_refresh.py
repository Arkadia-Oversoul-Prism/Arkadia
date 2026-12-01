#!/usr/bin/env python3
"""Derive the portfolio ledger from live GitHub state.

``portfolio-state.json`` must be measured, never typed. This is the only thing
allowed to write it, so a row can always be traced to the request that produced
it -- the failure mode ``scripts/lane_state_refresh.py`` exists to prevent, in
the portfolio's shape.

Two properties are load-bearing and each has a test:

1. **The default branch is read, not assumed.** Measured 2026-11-26:
   ``Arkadia-Oversoul-Prism/sonata`` has ``default_branch ==
   "feature/sonata-tts-app"``, and ``GET /repos/.../commits/main`` answers
   ``422 No commit found for SHA: main``. A portfolio tool that hardcodes
   ``main`` therefore records no head for Sonata -- a repository silently
   dropped from the ledger while the tool reports success.
2. **A failed observation is recorded, not omitted.** The directive requires
   that a permission or access failure never cause a repository to disappear
   from the ledger. A row that could not be measured is written with
   ``observation: "UNKNOWN"`` and a ``detail``, and ``select_next`` refuses to
   choose it.

Read-only: ``GET`` only, no mutation, and the token is never printed or
included in any output field. Writes exactly one file, and only with
``--write``; the default invocation is a dry run.

Cross-repository access needs a token that can read all three repositories. A
repository-scoped ``GITHUB_TOKEN`` in CI cannot, so CI runs the offline guard
(``scripts/portfolio_state.py --check``) and this refresh stays an operator
command. That limitation is recorded rather than papered over with a gate that
would be permanently red.

Usage:
    python scripts/portfolio_state_refresh.py            # dry run
    python scripts/portfolio_state_refresh.py --write    # rewrite the ledger
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from portfolio_state import (
    CANONICAL_REPOS,
    CURSOR_PATH,
    REPO as REPO_ROOT,
    STATE_PATH,
    STATE_SCHEMA,
    classify_pull,
    last_progress_at,
    select_next,
)

API = "https://api.github.com"

# A full page is a page, not a count. One page of 100 answers "at least 100",
# so the open-pull scan walks forward until a short page. The ceiling bounds the
# work one pulse can do on a pathological repository; a repository that exceeds
# it is recorded as truncated and is not claimed VERIFIED, because a floor
# presented as a measurement is the false-absence class the gates already know.
PULL_SCAN_PAGES = 5


def _token() -> str | None:
    return os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")


def _get(url: str, token: str | None, timeout: float = 30.0):
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "arkadia-portfolio-state",
            **({"Authorization": f"Bearer {token}"} if token else {}),
        },
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _scan_open_list(stem: str, get, token: str | None) -> tuple[list, bool]:
    """Every item of an open list, or the bounded prefix plus a truncation flag.

    ``page`` is omitted for the first request so the URL is byte-identical to
    the single-page request this module used before it paged.
    """
    collected: list = []
    for page in range(1, PULL_SCAN_PAGES + 1):
        batch = get(stem + ("" if page == 1 else f"&page={page}"), token)
        collected.extend(batch)
        if len(batch) < 100:
            return collected, False
    return collected, True


def observe(repository: str, get=_get, token: str | None = None) -> dict:
    """Measure one repository, or record why it could not be measured."""
    row = {
        "repository": repository,
        "default_branch": None,
        "head_sha": None,
        "head_committed_at": None,
        "pushed_at": None,
        "open_pulls": 0,
        "open_issues": 0,
        "latest_open_pull": None,
        "last_progress_at": None,
        "observation": "UNKNOWN",
        "detail": "",
    }
    try:
        meta = get(f"{API}/repos/{repository}", token)
        branch = meta["default_branch"]
        row["default_branch"] = branch
        # The fairness clock. Push-bearing only -- see last_progress_at().
        row["pushed_at"] = meta.get("pushed_at")
        commit = get(f"{API}/repos/{repository}/commits/{urllib.parse.quote(branch)}", token)
        row["head_sha"] = commit["sha"]
        row["head_committed_at"] = commit["commit"]["committer"]["date"]

        pulls, pulls_truncated = _scan_open_list(
            f"{API}/repos/{repository}/pulls?state=open&per_page=100", get, token
        )
        row["open_pulls"] = len(pulls)
        if pulls:
            # Descriptive only. `updated_at` advances on a comment, so it is
            # recorded for review but is not a progress input.
            newest = max(pulls, key=lambda pull: pull["updated_at"])
            row["latest_open_pull"] = {
                "number": newest["number"],
                "updated_at": newest["updated_at"],
            }
        notes = []
        if pulls_truncated:
            notes.append(
                f"open pulls truncated at {PULL_SCAN_PAGES * 100}; "
                f"{row['open_pulls']} is a floor, not a count"
            )
        # One page of 100. A repository with more open issues than that would be
        # undercounted silently, so the truncation is recorded instead.
        issues = get(f"{API}/repos/{repository}/issues?state=open&per_page=100", token)
        row["open_issues"] = sum(1 for issue in issues if "pull_request" not in issue)
        if len(issues) == 100:
            notes.append("open issues truncated at the first 100")
        row["detail"] = "; ".join(notes)
        # A truncated pull count cannot support a fairness decision: the
        # selection would be made on a number nobody measured. It is recorded as
        # PARTIAL, not UNKNOWN, because the repository *was* reached and every
        # other field on the row is a measurement -- the count is the only floor.
        # Reporting it as UNKNOWN made a too-long list indistinguishable from a
        # credential failure, and the two need opposite remedies.
        row["observation"] = "PARTIAL" if pulls_truncated else "VERIFIED"
    except (urllib.error.HTTPError, urllib.error.URLError, OSError, KeyError, ValueError) as exc:
        # The status, not the body: a response body can echo request context.
        status = getattr(exc, "code", None)
        row["detail"] = f"{type(exc).__name__}" + (f" (HTTP {status})" if status else "")
    row["last_progress_at"] = last_progress_at(row)
    return row


def _run_id(details_url: str | None) -> str | None:
    """The Actions run id inside a check's ``details_url``, or ``None``.

    ``https://github.com/o/r/actions/runs/<id>/job/<id>`` -> ``<id>``. A check
    that is not an Actions job (a legacy commit status, an external app) has no
    run and therefore no resolvable workflow: it stays UNKNOWN rather than being
    guessed into a class.
    """
    match = re.search(r"/actions/runs/(\d+)", details_url or "")
    return match.group(1) if match else None


def pull_checks(repository: str, head_sha: str, get=_get, token: str | None = None,
                _run_paths: dict | None = None) -> list[dict]:
    """Every check on a commit, with the workflow file each one belongs to.

    ``conclusion`` is taken from the check-run API; legacy commit statuses use
    ``state`` and are mapped onto the same vocabulary so a repository that still
    reports through statuses is not silently read as green. ``workflow_path`` is
    resolved from the run behind the check, cached per run id because a workflow
    contributes several jobs and one run answers for all of them.
    """
    paths = {} if _run_paths is None else _run_paths
    checks: list[dict] = []
    runs = get(f"{API}/repos/{repository}/commits/{head_sha}/check-runs?per_page=100", token)
    for check in runs.get("check_runs", []):
        run_id = _run_id(check.get("details_url"))
        if run_id and run_id not in paths:
            try:
                paths[run_id] = get(f"{API}/repos/{repository}/actions/runs/{run_id}", token).get("path")
            except (urllib.error.HTTPError, urllib.error.URLError, OSError, KeyError, ValueError):
                paths[run_id] = None
        checks.append({
            "name": check.get("name"),
            "conclusion": check.get("conclusion") or check.get("status"),
            "workflow_path": paths.get(run_id) if run_id else None,
        })
    combined = get(f"{API}/repos/{repository}/commits/{head_sha}/status", token)
    for status in combined.get("statuses", []):
        checks.append({
            "name": status.get("context"),
            "conclusion": status.get("state"),
            "workflow_path": None,
        })
    return checks


def queue(repository: str, get=_get, token: str | None = None) -> list[dict]:
    """Classify every open pull's checks into an attributable verdict.

    Read-only and bounded: one list scan, one check-run read per pull, and one
    run read per distinct failing run. Returns rows sorted by verdict precedence
    so the actionable ones (REPOSITORY_GATE, UNKNOWN) are first.
    """
    pulls, truncated = _scan_open_list(
        f"{API}/repos/{repository}/pulls?state=open&per_page=100", get, token
    )
    paths: dict = {}
    rows = []
    for pull in pulls:
        checks = pull_checks(repository, pull["head"]["sha"], get, token, paths)
        verdict = classify_pull(checks)
        rows.append({
            "number": pull["number"],
            "title": pull.get("title", ""),
            "head_sha": pull["head"]["sha"],
            "draft": bool(pull.get("draft")),
            **verdict,
        })
    order = {name: index for index, name in enumerate(
        ("REPOSITORY_GATE", "UNKNOWN", "EXTERNAL_PROVIDER", "INCONCLUSIVE", "NOT_A_FAILURE", "PASSED", "NO_CHECKS")
    )}
    rows.sort(key=lambda row: (order.get(row["verdict"], 99), row["number"]))
    if truncated:
        # A floor is not a queue. Say so rather than printing a tidy list that
        # silently omits pulls past the scan ceiling.
        rows.append({"number": None, "verdict": "UNKNOWN", "truncated": True,
                     "detail": f"open pulls truncated at {PULL_SCAN_PAGES * 100}"})
    return rows


def build(rows: list[dict], cursor: dict, now: datetime.datetime | None = None) -> dict:
    stamp = (now or datetime.datetime.now(datetime.timezone.utc)).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    state = {
        "schema": STATE_SCHEMA,
        "derived_at": stamp,
        "authority": (
            "read-only observation; GET only. Not a merge, deployment or acceptance record."
        ),
        "repositories": rows,
    }
    state["selection"] = select_next(state, cursor)
    return state


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="rewrite the ledger")
    parser.add_argument("--state", type=Path, default=STATE_PATH)
    parser.add_argument("--cursor", type=Path, default=CURSOR_PATH)
    parser.add_argument(
        "--queue",
        metavar="REPOSITORY",
        help="classify every open pull's checks (read-only); no ledger write",
    )
    args = parser.parse_args(argv)

    token = _token()
    if not token:
        print("NO TOKEN: set GH_TOKEN or GITHUB_TOKEN", file=sys.stderr)
        return 2

    if args.queue:
        rows = queue(args.queue, token=token)
        for row in rows:
            if row.get("truncated"):
                print(f"TRUNCATED: {row['detail']}")
                continue
            print(
                f"#{row['number']} {row['verdict']:<18} "
                f"head={row['head_sha'][:8]} counts={row['counts']} "
                f":: {row['title'][:60]}"
            )
        return 0

    try:
        cursor = json.loads(args.cursor.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"UNREADABLE cursor: {exc}", file=sys.stderr)
        return 2

    rows = [observe(name, token=token) for name in CANONICAL_REPOS]
    state = build(rows, cursor)

    for row in rows:
        print(
            f"{row['repository']}: {row['observation']} "
            f"branch={row['default_branch']} head={(row['head_sha'] or '')[:12]} "
            f"pulls={row['open_pulls']} issues={row['open_issues']} "
            f"progress={row['last_progress_at']}"
            + (f" detail={row['detail']}" if row["detail"] else "")
        )
    print(f"next: {state['selection']['repository']} -- {state['selection']['reason']}")

    if not args.write:
        return 0
    args.state.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    try:
        shown = args.state.resolve().relative_to(REPO_ROOT)
    except ValueError:
        shown = args.state
    print(f"wrote {shown}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
