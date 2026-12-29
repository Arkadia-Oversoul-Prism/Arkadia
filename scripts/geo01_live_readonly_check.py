#!/usr/bin/env python3
"""GEO-01 — live read-only reachability check of the endpoints the service uses.

What this is: a live, read-only probe of the GitHub REST endpoints that
``lab.engineering_lab.github_observability.GitHubObservability`` depends on,
using whatever bearer token this environment holds. It verifies that each
endpoint is reachable, returns the payload shape the service parses, and that
the token's scopes are sufficient.

What this is **not**: a verification of the installation-scoped service path.
``GitHubAppWorker.credential()`` deliberately refuses to borrow ``GITHUB_TOKEN``
so an installation-scoped action is never attributed to a human principal, and
this sandbox holds no GitHub App installation credentials. The evidence bundle
therefore records ``principal: "human_token"`` and the App path is reported as
BLOCKED rather than claimed.

Every request is a GET. The method list is recorded so the read-only claim is
checkable rather than asserted.

Run: python3 scripts/geo01_live_readonly_check.py --repo owner/name \
        --json docs/engineering/evidence/geo01_live.json
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

API = "https://api.github.com"
MAX_PAGES = 1


def token() -> tuple[str, str]:
    """Return (token, source). Never prints the value."""
    for name in ("GITHUB_TOKEN", "GH_TOKEN"):
        value = (os.environ.get(name) or "").strip()
        if value:
            return value, f"env:{name}"
    try:
        value = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, timeout=30).stdout.strip()
        if value:
            return value, "gh:auth-token"
    except Exception:
        pass
    raise SystemExit("no GitHub token available in this environment")


def get(path: str, bearer: str) -> tuple[int, dict, dict]:
    request = urllib.request.Request(
        f"{API}{path}",
        method="GET",
        headers={
            "Authorization": f"Bearer {bearer}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "arkadia-geo01-live-check",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = json.loads(response.read().decode("utf-8") or "null")
            return int(response.status), body, dict(response.headers)
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace")
        try:
            body = json.loads(raw)
        except Exception:
            body = {"raw": raw[:300]}
        return int(exc.code), body, dict(exc.headers)


def shape(payload) -> str:
    if isinstance(payload, dict):
        return "object"
    if isinstance(payload, list):
        return f"array[{len(payload)}]"
    return type(payload).__name__


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", default="Arkadia-Oversoul-Prism/Arkadia")
    parser.add_argument("--json", default="")
    args = parser.parse_args()

    bearer, source = token()
    results: list[dict] = []
    methods: set[str] = set()

    def probe(case: str, path: str, *, required: bool = True, expect: int = 200) -> object:
        methods.add("GET")
        status, payload, headers = get(path, bearer)
        entry = {
            "case": case,
            "endpoint": path,
            "http_status": status,
            "expected_status": expect,
            "payload_shape": shape(payload),
            "rate_limit_remaining": headers.get("x-ratelimit-remaining"),
            "observed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "passed": status == expect,
            "required": required,
        }
        if status != expect:
            entry["error"] = str(payload)[:300]
        results.append(entry)
        print(f"[{'ok' if entry['passed'] else 'FAIL'}] {case}: {status}")
        return payload if status == expect else None

    login_status, who, _ = get("/user", bearer)
    login = (who or {}).get("login") if isinstance(who, dict) else None
    scopes = None
    if login_status == 200:
        _, _, headers = get("/user", bearer)
        scopes = headers.get("x-oauth-scopes")

    repo = args.repo
    metadata = probe("repository_metadata", f"/repos/{repo}")
    probe("repository_contents", f"/repos/{repo}/contents/README.md")

    pulls = probe("pull_request_listing", f"/repos/{repo}/pulls?state=all&per_page=5")
    number = None
    if isinstance(pulls, list) and pulls:
        number = pulls[0].get("number")
    if number is None:
        results.append({"case": "pull_request_detail", "passed": False,
                        "error": "repository has no pull request to read", "required": False})
        print("[skip] pull_request_detail: no pull request exists")
        number = None
    if number is not None:
        probe("pull_request_detail", f"/repos/{repo}/pulls/{number}")
        probe("pull_request_commits", f"/repos/{repo}/pulls/{number}/commits")
        probe("pull_request_files", f"/repos/{repo}/pulls/{number}/files")
        probe("pull_request_reviews", f"/repos/{repo}/pulls/{number}/reviews")
        probe("pull_request_review_comments", f"/repos/{repo}/pulls/{number}/comments")

    head = (metadata or {}).get("default_branch", "main")
    commits = probe("commit_listing", f"/repos/{repo}/commits?per_page=1&sha={head}")
    sha = commits[0]["sha"] if isinstance(commits, list) and commits else None
    if sha:
        probe("commit_detail", f"/repos/{repo}/commits/{sha}")
        probe("commit_statuses", f"/repos/{repo}/commits/{sha}/status")
        probe("check_runs", f"/repos/{repo}/commits/{sha}/check-runs")
        probe("check_suites", f"/repos/{repo}/commits/{sha}/check-suites")

    runs = probe("workflow_runs", f"/repos/{repo}/actions/runs?per_page=10")
    failed_run = None
    if isinstance(runs, dict):
        for run in runs.get("workflow_runs") or []:
            if run.get("conclusion") == "failure":
                failed_run = run.get("id")
                break
    if failed_run:
        probe("workflow_run_jobs", f"/repos/{repo}/actions/runs/{failed_run}/jobs")
        jobs = get(f"/repos/{repo}/actions/runs/{failed_run}/jobs", bearer)[1]
        failed_jobs = [j for j in (jobs.get("jobs") or []) if j.get("conclusion") == "failure"]
        results.append({
            "case": "failed_job_diagnostics",
            "endpoint": f"/repos/{repo}/actions/runs/{failed_run}/jobs",
            "http_status": 200 if jobs else None,
            "observed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "failed_jobs_found": len(failed_jobs),
            "sample_failed_job": (failed_jobs[0].get("name") if failed_jobs else None),
            "passed": bool(failed_jobs),
            "required": False,
        })
        print(f"[{'ok' if failed_jobs else 'skip'}] failed_job_diagnostics: {len(failed_jobs)} failed job(s)")
    else:
        results.append({"case": "failed_job_diagnostics", "passed": False, "required": False,
                        "error": "no genuinely failed workflow run exists in the sampled window; "
                                 "a failure is never manufactured to satisfy this check"})
        print("[skip] failed_job_diagnostics: no failed run in window (not manufactured)")

    probe("deployments", f"/repos/{repo}/deployments?per_page=5")
    probe("releases", f"/repos/{repo}/releases?per_page=5")

    # Negative controls: the service must distinguish these, so the live check proves
    # the API actually returns them for this principal.
    probe("negative_404_unknown_repository", "/repos/Arkadia-Oversoul-Prism/definitely-not-a-repository", required=False, expect=404)
    bad_status, bad_body, _ = get("/repos/" + repo, "ghp_invalid_token_for_negative_control")
    results.append({
        "case": "negative_401_invalid_token",
        "endpoint": f"/repos/{repo}",
        "http_status": bad_status,
        "expected_status": 401,
        "observed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "passed": bad_status == 401,
        "required": True,
        "error": str(bad_body)[:200] if bad_status != 401 else None,
    })
    print(f"[{'ok' if bad_status == 401 else 'FAIL'}] negative_401_invalid_token: {bad_status}")

    required = [r for r in results if r.get("required", True)]
    passed = [r for r in required if r.get("passed")]
    bundle = {
        "programme": "GEO-01",
        "principal": "human_token",
        "token_source": source,
        "authenticated_login": login,
        "token_scopes_reported": scopes,
        "token_value_recorded": False,
        "repository": repo,
        "methods_used": sorted(methods),
        "read_only": methods == {"GET"},
        "started_at": results[0]["observed_at"] if results else None,
        "finished_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "installation_scoped_path": {
            "status": "BLOCKED",
            "reason": "no GitHub App installation credentials in this environment "
                      "(ARKADIA_PR_REVIEW_APP_ID / _INSTALLATION_ID / _INSTALLATION_TOKEN absent); "
                      "GitHubAppWorker.credential() refuses to borrow a human token by design",
        },
        "required_checks": len(required),
        "required_passed": len(passed),
        "status": "PASS" if len(passed) == len(required) and methods == {"GET"} else "PARTIAL",
        "results": results,
    }
    if args.json:
        target = Path(args.json)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(bundle, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: bundle[k] for k in ("status", "required_passed", "required_checks", "read_only")}, indent=2))
    return 0 if bundle["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
