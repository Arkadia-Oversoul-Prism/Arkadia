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


def publication_enabled() -> bool:
    return str(os.environ.get(PUBLICATION_CAPABILITY_ENV, "")).strip().lower() in {
        "1", "true", "yes", "on",
    }
