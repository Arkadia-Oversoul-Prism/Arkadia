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

    from api.source_connections import get_connection

    try:
        config = get_connection(user, "github")
    except Exception as exc:  # vault misconfiguration is a reading, not a crash
        logger.warning("[repo-access] connection lookup failed: %s", exc)
        return _reading(NO_CONNECTION, reason="GitHub connection could not be read")
    token = str((config or {}).get("token") or "").strip()
    if not token:
        return _reading(
            NO_CONNECTION,
            reason="no GitHub connection; connect one before linking a repository",
        )

    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "Authorization": f"Bearer {token}",
    }
    factory = client_factory or (lambda: httpx.Client(timeout=_TIMEOUT))
    try:
        with factory() as client:
            resp = client.get(f"{_API}/repos/{slug}", headers=headers)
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
    "summarize_authorization",
    "AUTHORIZING_STATES",
    "VERIFIED",
    "NO_CONNECTION",
    "NOT_FOUND",
    "FORBIDDEN",
    "CREDENTIAL_REJECTED",
    "UNREACHABLE",
    "INVALID_SLUG",
]
