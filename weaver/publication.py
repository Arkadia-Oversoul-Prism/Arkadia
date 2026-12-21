"""Whether this deployment may publish at all.

A deployment capability, not an authority: it says the process *can* open a pull
request, never that any particular work *may* be published. An authorization
cannot substitute for it, and it cannot substitute for an authorization.

The check lives here, in the layer both the session kernel and the conversation
transport already depend on, so every path that pushes consults the same rule
instead of one caller remembering to.
"""

from __future__ import annotations

import os

PUBLICATION_CAPABILITY_ENV = "ARKADIA_GITHUB_PUBLICATION_ENABLED"


class PublicationRefused(RuntimeError):
    """The push was refused because this deployment may not publish."""

    code = "PUBLICATION_CAPABILITY_REQUIRED"


def require_publication_capability() -> None:
    """Refuse at the operation itself, so no caller can forget to ask."""
    if not publication_enabled():
        raise PublicationRefused(
            "this deployment is not configured to publish "
            f"({PUBLICATION_CAPABILITY_ENV} is not enabled)"
        )


def publication_enabled() -> bool:
    return str(os.environ.get(PUBLICATION_CAPABILITY_ENV, "")).strip().lower() in {
        "1", "true", "yes", "on",
    }
