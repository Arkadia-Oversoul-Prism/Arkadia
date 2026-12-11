"""Explicit CORS origin policy for the Arkadia API.

Wildcards and origin reflection are banned. The canonical Arkadia One frontend
is a fixed first-party origin and is always admitted; ``CORS_ALLOWED_ORIGINS``
adds origins but cannot remove it.
"""
from __future__ import annotations

import os

ARKADIA_ONE_ORIGIN = "https://arkadia-one.vercel.app"
CANONICAL_API_ORIGIN = "https://arkadia-qzu4.onrender.com"


def resolve_cors_origins(
    configured: str | None = None, *, production: bool | None = None
) -> list[str]:
    """Return the explicit CORS origin allowlist.

    ``configured`` defaults to ``CORS_ALLOWED_ORIGINS``. The canonical Arkadia
    One origin is always present, so a production env override cannot silently
    lock the first-party frontend out; configured origins are preserved.
    """
    if production is None:
        production = os.environ.get("ENVIRONMENT", "").strip().lower() == "production"
    if configured is None:
        configured = os.environ.get("CORS_ALLOWED_ORIGINS", "")

    origins = [
        origin.strip()
        for origin in configured.split(",")
        if origin.strip() and origin.strip() != "*"
    ]
    if not origins:
        if production:
            # Canonical single-origin production runtime: frontend and API share
            # this origin. Localhost must never appear in production defaults.
            origins = [CANONICAL_API_ORIGIN]
        else:
            origins = [
                "http://localhost:5000",
                "http://localhost:5173",
                "http://localhost:3000",
                CANONICAL_API_ORIGIN,
            ]

    if ARKADIA_ONE_ORIGIN not in origins:
        origins.append(ARKADIA_ONE_ORIGIN)
    return origins
