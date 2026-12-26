"""GEO-01 — GitHub engineering observability (read-only).

Extends the existing ``GitHubAppWorker`` installation identity and the
``HttpGitHubReader`` read boundary. It introduces **no** second authentication
mechanism: every call goes through ``GitHubAppWorker.credential()`` and the
repository allowlist, and no write verb exists in this module.

Every observation is wrapped in an evidence envelope that names the repository,
the resource type and id, the commit SHA where applicable, the observation
timestamp, an authentication *context identifier* (never the token), the result
status, sanitized evidence, and any error or missing permission.

Boundary rules:

    READ_ONLY            != WRITE_PERMISSION
    OBSERVED             != ACCEPTED
    MISSING_PERMISSION   != EMPTY_RESULT
    RATE_LIMITED         != FAILURE
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping

from .contracts import utc_now
from .github_app import (
    GitHubAppError,
    GitHubAppWorker,
    GitHubUnavailable,
    RateLimited,
    WorkerUnavailable,
)

SCHEMA = "arkadia.lab.github_observability/1"

#: Read-only permission set this stage requires. No write scope is requested.
REQUIRED_READ_PERMISSIONS: dict[str, str] = {
    "metadata": "read",
    "contents": "read",
    "pull_requests": "read",
    "checks": "read",
    "actions": "read",
    "statuses": "read",
    "deployments": "read",
    "releases": "read",
}

#: Verbs this module will never issue. Asserted by tests.
FORBIDDEN_METHODS: frozenset[str] = frozenset({"POST", "PUT", "PATCH", "DELETE"})


class ObservabilityError(GitHubAppError):
    """A read could not be performed; carries a classified reason."""

    def __init__(self, message: str, *, reason: str, status: int | None = None) -> None:
        super().__init__(message)
        self.reason = reason
        self.status = status


@dataclass(frozen=True)
class Observation:
    """One read-only observation with provenance."""

    repository: str
    resource_type: str
    resource_id: str
    commit_sha: str | None
    observed_at: str
    auth_context: str
    status: str  # OK | MISSING_PERMISSION | NOT_FOUND | RATE_LIMITED | UNAVAILABLE
    evidence: Any
    error: str | None = None
    missing_permission: str | None = None
    schema: str = SCHEMA

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": self.schema,
            "repository": self.repository,
            "resource_type": self.resource_type,
            "resource_id": self.resource_id,
            "commit_sha": self.commit_sha,
            "observed_at": self.observed_at,
            "auth_context": self.auth_context,
            "status": self.status,
            "evidence": self.evidence,
            "error": self.error,
            "missing_permission": self.missing_permission,
        }


def _auth_context(worker: GitHubAppWorker) -> str:
    """A stable identifier for the auth context — never the token value."""
    return (
        f"github_app:app_id={worker.app_id or 'unset'}"
        f":installation={worker.installation_id if worker.installation_id is not None else 'unset'}"
    )


def _sanitize(value: Any, *, limit: int = 4000) -> Any:
    """Trim and redact anything that looks like a credential."""
    if isinstance(value, str):
        text = value
        # Remove the complete credential, not just its recognizable prefix.
        text = re.sub(
            r"(?i)\\b(?:gh[pousr]_[A-Za-z0-9_]+|github_pat_[A-Za-z0-9_]+)\\b",
            "[redacted]", text,
        )
        text = re.sub(
            r"(?i)(\\bBearer\\s+)[A-Za-z0-9._~+/-]+=*",
            r"\\1[redacted]", text,
        )
        text = re.sub(
            r"(?i)(\\b(?:token|password|secret|api[_-]?key)\\s*[:=]\\s*)[^\\s,;]+",
            r"\\1[redacted]", text,
        )
        return text[:limit]
    if isinstance(value, list):
        return [_sanitize(v, limit=limit) for v in value[:200]]
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for k, v in value.items():
            if any(s in str(k).lower() for s in ("token", "secret", "password", "authorization")):
                out[k] = "[redacted]"
            else:
                out[k] = _sanitize(v, limit=limit)
        return out
    return value


class GitHubObservability:
    """Read-only, project-scoped GitHub observation service.

    ``transport`` is an injectable ``(method, path) -> (status, payload)``
    callable. The default transport performs a real HTTPS GET with the worker's
    installation token. Tests inject a recorded transport; no test hits GitHub.
    """

    def __init__(
        self,
        worker: GitHubAppWorker,
        *,
        transport: Callable[[str, str], tuple[int, Any]] | None = None,
        api_root: str = "https://api.github.com",
        timeout: float = 20.0,
    ) -> None:
        self._worker = worker
        self._transport = transport
        self._api_root = api_root.rstrip("/")
        self._timeout = timeout

    # -- transport ---------------------------------------------------------

    def _default_transport(self, method: str, path: str) -> tuple[int, Any]:
        if method in FORBIDDEN_METHODS:
            raise ObservabilityError(
                f"method {method} is not permitted: this service is read-only",
                reason="write_forbidden",
            )
        token = self._worker.credential()
        request = urllib.request.Request(
            f"{self._api_root}{path}",
            method="GET",
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as response:
                return int(response.status), json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body: Any = None
            try:
                body = json.loads(exc.read().decode("utf-8"))
            except Exception:
                body = None
            return int(exc.code), body
        except urllib.error.URLError as exc:
            raise ObservabilityError(
                f"GitHub read {path} failed: {exc.reason}", reason="unavailable"
            ) from exc

    def _get(self, path: str) -> tuple[int, Any]:
        if self._transport is not None:
            return self._transport("GET", path)
        return self._default_transport("GET", path)

    # -- core observation --------------------------------------------------

    def _observe(
        self,
        repository: str,
        resource_type: str,
        resource_id: str,
        path: str,
        *,
        commit_sha: str | None = None,
        missing_permission: str | None = None,
    ) -> Observation:
        observed_at = utc_now()
        auth = _auth_context(self._worker)
        try:
            self._worker.verify_binding(repository, self._worker.installation_id)
        except WorkerUnavailable as exc:
            return Observation(
                repository=repository,
                resource_type=resource_type,
                resource_id=resource_id,
                commit_sha=commit_sha,
                observed_at=observed_at,
                auth_context=auth,
                status="UNAVAILABLE",
                evidence=None,
                error=str(exc),
            )
        try:
            status, payload = self._get(path)
        except RateLimited as exc:
            return Observation(
                repository=repository,
                resource_type=resource_type,
                resource_id=resource_id,
                commit_sha=commit_sha,
                observed_at=observed_at,
                auth_context=auth,
                status="RATE_LIMITED",
                evidence={"retry_after_seconds": exc.retry_after_seconds},
                error=str(exc),
            )
        except ObservabilityError as exc:
            return Observation(
                repository=repository,
                resource_type=resource_type,
                resource_id=resource_id,
                commit_sha=commit_sha,
                observed_at=observed_at,
                auth_context=auth,
                status="UNAVAILABLE",
                evidence=None,
                error=str(exc),
            )
        except GitHubUnavailable as exc:
            return Observation(
                repository=repository,
                resource_type=resource_type,
                resource_id=resource_id,
                commit_sha=commit_sha,
                observed_at=observed_at,
                auth_context=auth,
                status="UNAVAILABLE",
                evidence=None,
                error=str(exc),
            )

        if status == 200:
            return Observation(
                repository=repository,
                resource_type=resource_type,
                resource_id=resource_id,
                commit_sha=commit_sha,
                observed_at=observed_at,
                auth_context=auth,
                status="OK",
                evidence=_sanitize(payload),
            )
        if status == 401:
            return Observation(
                repository=repository,
                resource_type=resource_type,
                resource_id=resource_id,
                commit_sha=commit_sha,
                observed_at=observed_at,
                auth_context=auth,
                status="UNAVAILABLE",
                evidence=None,
                error="authentication failed (401): installation token invalid or expired",
            )
        if status == 403:
            message = ""
            if isinstance(payload, Mapping):
                message = str(payload.get("message") or "")
            if "rate limit" in message.lower():
                return Observation(
                    repository=repository,
                    resource_type=resource_type,
                    resource_id=resource_id,
                    commit_sha=commit_sha,
                    observed_at=observed_at,
                    auth_context=auth,
                    status="RATE_LIMITED",
                    evidence={"message": message},
                    error="GitHub rate limit (403)",
                )
            return Observation(
                repository=repository,
                resource_type=resource_type,
                resource_id=resource_id,
                commit_sha=commit_sha,
                observed_at=observed_at,
                auth_context=auth,
                status="MISSING_PERMISSION",
                evidence=None,
                error="permission denied (403)",
                missing_permission=missing_permission or "unknown",
            )
        if status == 404:
            return Observation(
                repository=repository,
                resource_type=resource_type,
                resource_id=resource_id,
                commit_sha=commit_sha,
                observed_at=observed_at,
                auth_context=auth,
                status="NOT_FOUND",
                evidence=None,
                error="resource not found or not accessible (404)",
            )
        return Observation(
            repository=repository,
            resource_type=resource_type,
            resource_id=resource_id,
            commit_sha=commit_sha,
            observed_at=observed_at,
            auth_context=auth,
            status="UNAVAILABLE",
            evidence=None,
            error=f"unexpected GitHub status {status}",
        )

    # -- read capabilities -------------------------------------------------

    def repository_metadata(self, repository: str) -> Observation:
        return self._observe(
            repository, "repository", repository, f"/repos/{repository}",
            missing_permission="metadata:read",
        )

    def repository_contents(self, repository: str, path: str = "", ref: str | None = None) -> Observation:
        suffix = f"/contents/{path.lstrip('/')}" if path else "/contents"
        query = f"?ref={ref}" if ref else ""
        return self._observe(
            repository, "contents", path or "/", f"/repos/{repository}{suffix}{query}",
            commit_sha=ref, missing_permission="contents:read",
        )

    def list_pull_requests(self, repository: str, state: str = "open") -> Observation:
        return self._observe(
            repository, "pull_request_list", state,
            f"/repos/{repository}/pulls?state={state}&per_page=50",
            missing_permission="pull_requests:read",
        )

    def pull_request(self, repository: str, number: int) -> Observation:
        return self._observe(
            repository, "pull_request", str(number),
            f"/repos/{repository}/pulls/{number}",
            missing_permission="pull_requests:read",
        )

    def pull_request_commits(self, repository: str, number: int) -> Observation:
        return self._observe(
            repository, "pull_request_commits", str(number),
            f"/repos/{repository}/pulls/{number}/commits?per_page=100",
            missing_permission="pull_requests:read",
        )

    def pull_request_files(self, repository: str, number: int) -> Observation:
        return self._observe(
            repository, "pull_request_files", str(number),
            f"/repos/{repository}/pulls/{number}/files?per_page=100",
            missing_permission="pull_requests:read",
        )

    def pull_request_reviews(self, repository: str, number: int) -> Observation:
        return self._observe(
            repository, "pull_request_reviews", str(number),
            f"/repos/{repository}/pulls/{number}/reviews?per_page=100",
            missing_permission="pull_requests:read",
        )

    def pull_request_review_comments(self, repository: str, number: int) -> Observation:
        return self._observe(
            repository, "pull_request_review_comments", str(number),
            f"/repos/{repository}/pulls/{number}/comments?per_page=100",
            missing_permission="pull_requests:read",
        )

    def commit(self, repository: str, sha: str) -> Observation:
        return self._observe(
            repository, "commit", sha, f"/repos/{repository}/commits/{sha}",
            commit_sha=sha, missing_permission="contents:read",
        )

    def commit_statuses(self, repository: str, sha: str) -> Observation:
        return self._observe(
            repository, "commit_statuses", sha,
            f"/repos/{repository}/commits/{sha}/status",
            commit_sha=sha, missing_permission="statuses:read",
        )

    def check_runs(self, repository: str, sha: str) -> Observation:
        return self._observe(
            repository, "check_runs", sha,
            f"/repos/{repository}/commits/{sha}/check-runs?per_page=100",
            commit_sha=sha, missing_permission="checks:read",
        )

    def check_suites(self, repository: str, sha: str) -> Observation:
        return self._observe(
            repository, "check_suites", sha,
            f"/repos/{repository}/commits/{sha}/check-suites?per_page=100",
            commit_sha=sha, missing_permission="checks:read",
        )

    def workflow_runs(self, repository: str, *, branch: str | None = None) -> Observation:
        query = f"?branch={branch}&per_page=50" if branch else "?per_page=50"
        return self._observe(
            repository, "workflow_runs", branch or "all",
            f"/repos/{repository}/actions/runs{query}",
            missing_permission="actions:read",
        )

    def workflow_run_jobs(self, repository: str, run_id: int) -> Observation:
        return self._observe(
            repository, "workflow_run_jobs", str(run_id),
            f"/repos/{repository}/actions/runs/{run_id}/jobs?per_page=100",
            missing_permission="actions:read",
        )

    def failed_jobs(self, repository: str, run_id: int) -> Observation:
        """Failed jobs of a real workflow run. Never manufactures a failure."""
        jobs = self.workflow_run_jobs(repository, run_id)
        if jobs.status != "OK":
            return jobs
        failed = [
            j for j in (jobs.evidence or {}).get("jobs", [])
            if str(j.get("conclusion") or "") in ("failure", "timed_out", "cancelled")
        ]
        return Observation(
            repository=repository,
            resource_type="failed_jobs",
            resource_id=str(run_id),
            commit_sha=(failed[0].get("head_sha") if failed else None),
            observed_at=utc_now(),
            auth_context=_auth_context(self._worker),
            status="OK",
            evidence={"run_id": run_id, "failed_jobs": _sanitize(failed)},
        )

    def deployments(self, repository: str) -> Observation:
        return self._observe(
            repository, "deployments", "recent",
            f"/repos/{repository}/deployments?per_page=20",
            missing_permission="deployments:read",
        )

    def releases(self, repository: str) -> Observation:
        return self._observe(
            repository, "releases", "recent",
            f"/repos/{repository}/releases?per_page=20",
            missing_permission="contents:read",
        )

    # -- diagnostics -------------------------------------------------------

    def diagnostics(self) -> dict[str, Any]:
        status = self._worker.status()
        return {
            "schema": SCHEMA,
            "worker": status,
            "auth_context": _auth_context(self._worker),
            "required_read_permissions": dict(REQUIRED_READ_PERMISSIONS),
            "write_permissions_requested": [],
            "read_only": True,
        }


__all__ = [
    "FORBIDDEN_METHODS",
    "GitHubObservability",
    "Observation",
    "ObservabilityError",
    "REQUIRED_READ_PERMISSIONS",
    "SCHEMA",
]
