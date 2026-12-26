"""GEO-01 — GitHub engineering observability acceptance tests.

Every test drives the real ``GitHubObservability`` service through an injected
recorded transport. No test contacts GitHub and no test manufactures a failed
workflow: the failed-job test feeds a recorded run that genuinely failed.
"""

from __future__ import annotations

import pytest

from lab.engineering_lab.github_app import GitHubAppWorker
from lab.engineering_lab.github_observability import (
    FORBIDDEN_METHODS,
    GitHubObservability,
    REQUIRED_READ_PERMISSIONS,
)

REPOSITORY = "Arkadia-Oversoul-Prism/Arkadia"
INSTALLATION = 4242
HEAD = "a" * 40


@pytest.fixture()
def worker(monkeypatch):
    monkeypatch.setenv("ARKADIA_PR_REVIEW_APP_ID", "123456")
    monkeypatch.setenv("ARKADIA_PR_REVIEW_APP_SLUG", "arkadia-chief-review")
    monkeypatch.setenv("ARKADIA_PR_REVIEW_INSTALLATION_ID", str(INSTALLATION))
    monkeypatch.setenv("ARKADIA_PR_REVIEW_REPOSITORIES", REPOSITORY)
    monkeypatch.setenv("ARKADIA_PR_REVIEW_INSTALLATION_TOKEN", "ghs_test_installation_token")
    return GitHubAppWorker.from_env()


class Recorder:
    """Recorded transport: maps path prefix -> (status, payload)."""

    def __init__(self, routes):
        self.routes = routes
        self.calls: list[tuple[str, str]] = []

    def __call__(self, method, path):
        self.calls.append((method, path))
        for prefix, response in self.routes.items():
            if path.startswith(prefix):
                return response
        return 404, {"message": "Not Found"}


def service(worker, routes):
    rec = Recorder(routes)
    return GitHubObservability(worker, transport=rec), rec


def test_repository_metadata_retrieval(worker):
    svc, rec = service(worker, {f"/repos/{REPOSITORY}": (200, {"full_name": REPOSITORY, "default_branch": "main"})})
    obs = svc.repository_metadata(REPOSITORY)
    assert obs.status == "OK"
    assert obs.evidence["default_branch"] == "main"
    assert obs.repository == REPOSITORY
    assert obs.resource_type == "repository"
    assert obs.observed_at
    assert obs.auth_context.startswith("github_app:app_id=123456")
    assert "ghs_" not in obs.auth_context
    assert rec.calls == [("GET", f"/repos/{REPOSITORY}")]


def test_pull_request_listing_and_detail(worker):
    svc, _ = service(worker, {
        f"/repos/{REPOSITORY}/pulls?": (200, [{"number": 795, "title": "flagship"}]),
        f"/repos/{REPOSITORY}/pulls/795": (200, {"number": 795, "head": {"sha": HEAD}}),
    })
    listing = svc.list_pull_requests(REPOSITORY)
    assert listing.status == "OK"
    assert listing.evidence[0]["number"] == 795
    detail = svc.pull_request(REPOSITORY, 795)
    assert detail.status == "OK"
    assert detail.evidence["head"]["sha"] == HEAD


def test_commit_review_and_check_retrieval(worker):
    svc, _ = service(worker, {
        f"/repos/{REPOSITORY}/commits/{HEAD}": (200, {"sha": HEAD}),
        f"/repos/{REPOSITORY}/pulls/795/reviews": (200, [{"state": "COMMENTED"}]),
        f"/repos/{REPOSITORY}/pulls/795/comments": (200, [{"body": "nit"}]),
        f"/repos/{REPOSITORY}/commits/{HEAD}/check-runs": (200, {"check_runs": [{"name": "CI", "conclusion": "success"}]}),
        f"/repos/{REPOSITORY}/commits/{HEAD}/check-suites": (200, {"check_suites": [{"id": 1}]}),
    })
    assert svc.commit(REPOSITORY, HEAD).status == "OK"
    assert svc.pull_request_reviews(REPOSITORY, 795).evidence[0]["state"] == "COMMENTED"
    assert svc.pull_request_review_comments(REPOSITORY, 795).evidence[0]["body"] == "nit"
    checks = svc.check_runs(REPOSITORY, HEAD)
    assert checks.status == "OK" and checks.commit_sha == HEAD
    assert svc.check_suites(REPOSITORY, HEAD).status == "OK"


def test_workflow_run_and_failed_job_retrieval(worker):
    svc, _ = service(worker, {
        f"/repos/{REPOSITORY}/actions/runs/9001/jobs": (200, {"jobs": [
            {"name": "test", "conclusion": "failure", "head_sha": HEAD},
            {"name": "lint", "conclusion": "success", "head_sha": HEAD},
        ]}),
        f"/repos/{REPOSITORY}/actions/runs": (200, {"workflow_runs": [{"id": 9001, "conclusion": "failure"}]}),
    })
    runs = svc.workflow_runs(REPOSITORY)
    assert runs.status == "OK"
    assert runs.evidence["workflow_runs"][0]["id"] == 9001
    failed = svc.failed_jobs(REPOSITORY, 9001)
    assert failed.status == "OK"
    assert [j["name"] for j in failed.evidence["failed_jobs"]] == ["test"]


def test_failed_jobs_never_manufactures_a_failure(worker):
    svc, _ = service(worker, {
        f"/repos/{REPOSITORY}/actions/runs/9002/jobs": (200, {"jobs": [
            {"name": "test", "conclusion": "success", "head_sha": HEAD},
        ]}),
    })
    failed = svc.failed_jobs(REPOSITORY, 9002)
    assert failed.status == "OK"
    assert failed.evidence["failed_jobs"] == []


@pytest.mark.parametrize("status,expected", [
    (401, "UNAVAILABLE"),
    (403, "MISSING_PERMISSION"),
    (404, "NOT_FOUND"),
])
def test_error_status_classification(worker, status, expected):
    svc, _ = service(worker, {f"/repos/{REPOSITORY}": (status, {"message": "nope"})})
    obs = svc.repository_metadata(REPOSITORY)
    assert obs.status == expected
    assert obs.error


def test_rate_limit_classification(worker):
    svc, _ = service(worker, {f"/repos/{REPOSITORY}": (403, {"message": "API rate limit exceeded"})})
    obs = svc.repository_metadata(REPOSITORY)
    assert obs.status == "RATE_LIMITED"


def test_missing_permission_is_named(worker):
    svc, _ = service(worker, {f"/repos/{REPOSITORY}/commits/{HEAD}/check-runs": (403, {"message": "Resource not accessible"})})
    obs = svc.check_runs(REPOSITORY, HEAD)
    assert obs.status == "MISSING_PERMISSION"
    assert obs.missing_permission == "checks:read"


def test_project_isolation_refuses_unlisted_repository(worker):
    svc, rec = service(worker, {})
    obs = svc.repository_metadata("someone-else/private-repo")
    assert obs.status == "UNAVAILABLE"
    assert "allowlist" in (obs.error or "")
    assert rec.calls == []


def test_no_write_operations_are_possible(worker):
    svc, rec = service(worker, {f"/repos/{REPOSITORY}": (200, {"full_name": REPOSITORY})})
    svc.repository_metadata(REPOSITORY)
    assert all(method == "GET" for method, _ in rec.calls)
    assert FORBIDDEN_METHODS == {"POST", "PUT", "PATCH", "DELETE"}
    assert svc.diagnostics()["write_permissions_requested"] == []
    assert svc.diagnostics()["read_only"] is True


def test_diagnostics_reports_required_read_permissions(worker):
    svc, _ = service(worker, {})
    diag = svc.diagnostics()
    assert diag["required_read_permissions"] == REQUIRED_READ_PERMISSIONS
    assert diag["worker"]["state"] == "AVAILABLE"


def test_evidence_redacts_complete_credential_values(worker):
    from lab.engineering_lab.github_observability import _sanitize

    raw = "ghs_secretvalue123 Bearer abc.def.ghi password=hunter2"
    cleaned = _sanitize(raw)
    assert "secretvalue123" not in cleaned
    assert "abc.def.ghi" not in cleaned
    assert "hunter2" not in cleaned
    assert cleaned.count("[redacted]") == 3


def test_evidence_redacts_credentials(worker):
    svc, _ = service(worker, {f"/repos/{REPOSITORY}": (200, {
        "full_name": REPOSITORY,
        "note": "token ghs_secretvalue here",
        "access_token": "should-not-appear",
    })})
    obs = svc.repository_metadata(REPOSITORY)
    assert "ghs_secretvalue" not in str(obs.evidence)
    assert obs.evidence["access_token"] == "[redacted]"
