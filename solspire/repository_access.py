"""Project-scoped repository authorization.

Linking a repository to a project is a *declaration*: it says which external
repository the project is about. It grants nothing.

Authorization is a separate, verified reading taken with the **caller's own**
GitHub connection. The deployment's process-global ``GITHUB_TOKEN`` is
deliberately not consulted: using it would attribute the platform's authority
to a user who never granted it, and would make every repository the platform
can see look authorized.

The reading records what was observed (permissions, default branch) without
turning observation into write authority — ``can_write_observed`` reports what
GitHub said, not a grant. Consequential writes remain behind the Engineering
Lab's authorization sequence.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Callable

import httpx

from corpus.github import valid_repository

logger = logging.getLogger("solspire.repository_access")

_API = "https://api.github.com"
_TIMEOUT = 15.0

#: Terminal states of a repository authorization reading.
VERIFIED = "verified"
NO_CONNECTION = "no_connection"
NOT_FOUND = "not_found"
FORBIDDEN = "forbidden"
CREDENTIAL_REJECTED = "credential_rejected"
UNREACHABLE = "unreachable"
INVALID_SLUG = "invalid_slug"

#: States in which the caller has demonstrated access to the repository.
AUTHORIZING_STATES = frozenset({VERIFIED})


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _reading(state: str, *, reason: str | None = None, **extra: Any) -> dict[str, Any]:
    reading = {
        "state": state,
        "authorized": state in AUTHORIZING_STATES,
        "observed_at": _now(),
        "reason": reason,
        "full_name": None,
        "default_branch": None,
        "permissions": None,
        "can_read": False,
        "can_write_observed": False,
    }
    reading.update(extra)
    return reading


#: Credential access is injected by the composition root, exactly as the
#: router composition and tools counter are (ADR-014 Decision 4). SolSpire is
#: layer 2 and ``api.source_connections`` is layer 1, so this module must not
#: import it — the dependency points the other way.
_CREDENTIAL_SOURCE: Callable[[dict], dict | None] | None = None


def configure_credential_source(resolver: Callable[[dict], dict | None] | None) -> None:
    """Inject the resolver that returns a caller's decrypted GitHub connection.

    Unwired is the safe state: every reading is ``no_connection``, so nothing
    is authorized until the composition root supplies real credential access.
    """
    global _CREDENTIAL_SOURCE
    _CREDENTIAL_SOURCE = resolver


def _github_connection(user: dict) -> dict | None:
    if _CREDENTIAL_SOURCE is None:
        return None
    try:
        return _CREDENTIAL_SOURCE(user) or None
    except Exception as exc:  # vault misconfiguration is a reading, not a crash
        logger.warning("[repo-access] connection lookup failed: %s", exc)
        return None


def connection_present(user: dict) -> bool:
    """True when the caller has a usable GitHub connection configured."""
    return bool(str((_github_connection(user) or {}).get("token") or "").strip())


def _token_for(user: dict) -> str | None:
    """The caller's GitHub token, or None.

    Only the caller's own connection is consulted. ``GITHUB_TOKEN`` in the
    environment is the deployment's identity, not the caller's authority.
    """
    return str((_github_connection(user) or {}).get("token") or "").strip() or None


def _headers(token: str) -> dict[str, str]:
    return {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "Authorization": f"Bearer {token}",
    }


def verify_repository_access(
    user: dict,
    owner: str,
    repo: str,
    *,
    client_factory: Callable[[], httpx.Client] | None = None,
) -> dict[str, Any]:
    """Read whether *user* can reach ``owner/repo`` with their own connection.

    Never raises for an environmental failure: an unreachable provider is a
    reading, not an exception, so a caller can render it rather than guess.
    """
    slug = f"{str(owner).strip()}/{str(repo).strip()}"
    if not valid_repository(slug):
        return _reading(INVALID_SLUG, reason="repository must be an 'owner/name' slug")

    token = _token_for(user)
    if not token:
        return _reading(
            NO_CONNECTION,
            reason="no GitHub connection; connect one before linking a repository",
        )

    factory = client_factory or (lambda: httpx.Client(timeout=_TIMEOUT))
    try:
        with factory() as client:
            resp = client.get(f"{_API}/repos/{slug}", headers=_headers(token))
    except Exception as exc:
        # The provider being unreachable says nothing about the caller's rights.
        logger.warning("[repo-access] provider unreachable for %s: %s", slug, exc)
        return _reading(UNREACHABLE, reason="GitHub could not be reached")

    if resp.status_code == 404:
        return _reading(NOT_FOUND, reason="repository not found or not visible to this connection")
    if resp.status_code in (401,):
        return _reading(CREDENTIAL_REJECTED, reason="the GitHub connection was rejected")
    if resp.status_code == 403:
        return _reading(FORBIDDEN, reason="the connection is not permitted to read this repository")
    if resp.status_code != 200:
        return _reading(UNREACHABLE, reason=f"GitHub returned HTTP {resp.status_code}")

    try:
        body = resp.json()
    except Exception:
        return _reading(UNREACHABLE, reason="GitHub returned an unreadable body")

    perms = body.get("permissions") if isinstance(body.get("permissions"), dict) else {}
    can_read = bool(perms.get("pull")) or bool(body.get("private") is False)
    can_write = bool(perms.get("push")) or bool(perms.get("admin"))
    return _reading(
        VERIFIED,
        reason=None,
        full_name=body.get("full_name") or slug,
        default_branch=body.get("default_branch"),
        permissions={k: bool(v) for k, v in perms.items()} or None,
        can_read=can_read,
        can_write_observed=can_write,
    )


def observe_branch_access(
    user: dict,
    owner: str,
    repo: str,
    branch: str,
    *,
    client_factory: Callable[[], httpx.Client] | None = None,
) -> dict[str, Any]:
    """Read one branch's head with the caller's connection.

    Read-only, and only meaningful after authorization: an unreadable branch is
    a reading, never an empty one.
    """
    slug = f"{str(owner).strip()}/{str(repo).strip()}"
    reading = {
        "state": "unavailable",
        "branch": branch,
        "head": None,
        "head_short": None,
        "protected": None,
        "reason": None,
        "observed_at": _now(),
    }
    if not valid_repository(slug):
        reading["reason"] = "repository must be an 'owner/name' slug"
        return reading
    token = _token_for(user)
    if not token:
        reading["reason"] = "no GitHub connection"
        return reading

    factory = client_factory or (lambda: httpx.Client(timeout=_TIMEOUT))
    try:
        with factory() as client:
            resp = client.get(f"{_API}/repos/{slug}/branches/{branch}", headers=_headers(token))
    except Exception as exc:
        logger.warning("[repo-access] branch read failed for %s@%s: %s", slug, branch, exc)
        reading["reason"] = "GitHub could not be reached"
        return reading

    if resp.status_code != 200:
        reading["reason"] = f"GitHub returned HTTP {resp.status_code}"
        return reading
    try:
        body = resp.json()
    except Exception:
        reading["reason"] = "GitHub returned an unreadable body"
        return reading
    head = str(((body.get("commit") or {}).get("sha")) or "")
    reading.update(
        state="observed",
        head=head or None,
        head_short=head[:12] or None,
        protected=bool(body.get("protected")),
    )
    return reading


#: A resolution request reads at most this many repositories. The cap is stated
#: in the response rather than applied silently.
RESOLUTION_LIMIT = 10


def resolve_project_repositories(
    user: dict,
    repositories: list[dict[str, Any]],
    *,
    client_factory: Callable[[], httpx.Client] | None = None,
) -> dict[str, Any]:
    """Authorize and read every repository a project has declared.

    This is the reading Phase 6 may depend on: per repository, whether the
    caller is authorized right now, and what the provider currently reports for
    the selected branch. Nothing here mutates the provider.
    """
    bounded = repositories[:RESOLUTION_LIMIT]
    resolved: list[dict[str, Any]] = []
    for row in bounded:
        owner, repo = row.get("owner", ""), row.get("repo", "")
        branch = (row.get("branch") or "main").strip() or "main"
        verification = verify_repository_access(user, owner, repo, client_factory=client_factory)
        entry: dict[str, Any] = {
            "id": row.get("id"),
            "owner": owner,
            "repo": repo,
            "branch": branch,
            "label": row.get("label"),
            "authorization": verification,
            "observation": None,
        }
        if verification["authorized"]:
            entry["observation"] = observe_branch_access(
                user, owner, repo, branch, client_factory=client_factory
            )
        else:
            entry["observation"] = {
                "state": "unavailable",
                "branch": branch,
                "head": None,
                "head_short": None,
                "protected": None,
                "observed_at": _now(),
                "reason": verification.get("reason") or f"not authorized ({verification['state']})",
            }
        resolved.append(entry)

    authorized = [r for r in resolved if r["authorization"]["authorized"]]
    observed = [r for r in authorized if (r["observation"] or {}).get("state") == "observed"]
    return {
        "repositories": resolved,
        "declared_count": len(repositories),
        "resolved_count": len(resolved),
        "truncated": len(repositories) > len(bounded),
        "authorized_count": len(authorized),
        "observed_count": len(observed),
        # "resolved" means at least one repository is authorized *and* readable.
        "resolved": bool(observed),
        "scope": "project_declared_repositories_via_callers_github_connection",
    }


def summarize_authorization(row: dict[str, Any], *, has_connection: bool) -> dict[str, Any]:
    """Render a stored verification for a linked repository row.

    A stored reading is reported with the instant it was taken. It is never
    upgraded, and it stops authorizing the moment the connection that produced
    it is gone: a reading records what was once observed, not a standing grant.
    """
    stored = str(row.get("verified_state") or "").strip()
    if not has_connection:
        # No connection exists now, so nothing authorizes this repository now.
        # The stored reading survives as history in ``verified_at``.
        state = NO_CONNECTION
    else:
        state = stored or "unverified"
    perms = row.get("verified_permissions")
    if isinstance(perms, str):
        try:
            import json

            perms = json.loads(perms)
        except Exception:
            perms = None
    return {
        "state": state,
        "authorized": state in AUTHORIZING_STATES,
        "verified_at": row.get("verified_at"),
        "permissions": perms,
        "default_branch": row.get("default_branch"),
        "connection_present": has_connection,
    }


__all__ = [
    "verify_repository_access",
    "observe_branch_access",
    "resolve_project_repositories",
    "summarize_authorization",
    "RESOLUTION_LIMIT",
    "AUTHORIZING_STATES",
    "VERIFIED",
    "NO_CONNECTION",
    "NOT_FOUND",
    "FORBIDDEN",
    "CREDENTIAL_REJECTED",
    "UNREACHABLE",
    "INVALID_SLUG",
]
