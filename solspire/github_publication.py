"""Publish an authorized branch as a pull request — and nothing else.

This is the only module that opens a pull request. It refuses rather than
degrades, and it returns a URL only when GitHub returned one, so a caller can
never display a link that does not exist.

What it deliberately cannot do:

* push to a protected branch — the head must be a working branch, never the base
* merge — merge stays human-only, and this module has no merge call
* deploy — it holds no deployment credential
* act without an authorization — the caller passes the authorization reference
  that K15 already validated, and it is recorded in the evidence
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any, Callable

API = "https://api.github.com"

#: A pull request may target these; it may never be opened *from* them.
PROTECTED_BRANCHES = frozenset({"main", "master", "trunk", "production"})


class PublicationError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _default_transport(request: urllib.request.Request, timeout: float) -> tuple[int, dict[str, Any]]:
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8")
            return response.status, json.loads(body or "{}")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        try:
            payload = json.loads(body or "{}")
        except json.JSONDecodeError:
            payload = {"message": body[:400]}
        return exc.code, payload


def create_pull_request(
    *,
    owner: str,
    repo: str,
    head: str,
    base: str,
    title: str,
    body: str,
    authorization_ref: str,
    token: str | None = None,
    transport: Callable[[urllib.request.Request, float], tuple[int, dict[str, Any]]] | None = None,
    timeout: float = 20.0,
) -> dict[str, Any]:
    """Open a pull request from ``head`` into ``base``.

    Returns ``{"url", "number", "head", "base", "authorization_ref"}`` only when
    GitHub created the pull request. Every refusal raises ``PublicationError``
    with a code naming the reason.
    """
    owner, repo, head, base = (str(x or "").strip() for x in (owner, repo, head, base))
    for name, value in (("owner", owner), ("repo", repo), ("head", head), ("base", base)):
        if not value:
            raise PublicationError("PUBLICATION_TARGET_INVALID", f"{name} is required")
    if not str(authorization_ref or "").strip():
        raise PublicationError(
            "AUTHORIZATION_REQUIRED",
            "a pull request is a consequential write; it needs the authorization "
            "reference that K15 validated",
        )
    if head.lower() in PROTECTED_BRANCHES:
        raise PublicationError(
            "PROTECTED_BRANCH_HEAD",
            f"refusing to open a pull request from protected branch '{head}'; "
            "work must happen on a working branch",
        )
    if head.lower() == base.lower():
        raise PublicationError(
            "PUBLICATION_HEAD_IS_BASE", f"head and base are both '{head}'"
        )

    token = token or os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        raise PublicationError(
            "PUBLICATION_CREDENTIAL_MISSING",
            "no GitHub credential is configured; a pull request was not attempted",
        )

    payload = json.dumps(
        {"title": title, "head": head, "base": base, "body": body}
    ).encode("utf-8")
    request = urllib.request.Request(
        f"{API}/repos/{owner}/{repo}/pulls",
        data=payload,
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
            "User-Agent": "arkadia-publication",
        },
    )
    status, response = (transport or _default_transport)(request, timeout)

    if status not in (200, 201):
        message = str(response.get("message") or "")[:300]
        raise PublicationError(
            "PUBLICATION_REJECTED",
            f"GitHub refused the pull request (HTTP {status}): {message}",
        )
    url = str(response.get("html_url") or "")
    if not url:
        # A 2xx without a URL is not a publication; do not invent a link.
        raise PublicationError(
            "PUBLICATION_NO_URL",
            "GitHub accepted the request but returned no pull-request URL",
        )
    return {
        "url": url,
        "number": response.get("number"),
        "head": head,
        "base": base,
        "authorization_ref": authorization_ref,
    }


__all__ = ["PublicationError", "PROTECTED_BRANCHES", "create_pull_request"]
