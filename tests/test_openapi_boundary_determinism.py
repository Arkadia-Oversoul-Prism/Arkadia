"""Determinism of the OpenAPI auth-boundary oracle.

`api.openapi_security._boundary` classifies 20 operations from their handler's source
text, because those handlers authenticate *inside* the body rather than through a
FastAPI dependency (`/api/forge` reads `X-Sovereign-Key`, the webhooks verify an HMAC
signature, and so on).

That read used to go through `inspect.getsource`, which resolves via the mutable global
`linecache`. An entry carrying the file's real `(size, mtime)` survives
`linecache.checkcache()`, so `getsource` returns *wrong lines with no error*. The
handler then looks unguarded and is silently classified `anonymous_no_auth_guard` —
a false claim about a security boundary, not a missing one. This was observed as an
intermittent failure of `/api/forge` in the production contract gate.

These tests pin the three properties that make the oracle trustworthy:

1. every composed operation keeps the classification it was adjudicated with;
2. poisoning `linecache` cannot change any classification;
3. a handler whose source cannot be read is reported as *unadjudicated*, never as
   anonymous.
"""
import json
import linecache
import os
from pathlib import Path

import pytest

from api import openapi_security
from api.main import app

FIXTURE = Path(__file__).parent / "fixtures" / "openapi_auth_boundaries.json"
METHODS = {"get", "put", "post", "delete", "patch", "options", "head", "trace"}


def _boundary_map(schema):
    return {
        f"{method.upper()} {path}": {
            "security": operation.get("security"),
            "classification": operation.get("x-arkadia-auth-boundary", {}).get("classification"),
        }
        for path, item in schema.get("paths", {}).items()
        for method, operation in item.items()
        if method.lower() in METHODS
    }


@pytest.fixture
def rebuilt_schema():
    """Allow a test to rebuild the cached schema, then restore the original object."""
    cached = app.openapi_schema
    app.openapi_schema = None
    try:
        yield
    finally:
        app.openapi_schema = cached


def test_every_composed_operation_keeps_its_adjudicated_boundary():
    """The whole-app pin: 399 operations, each with its recorded boundary.

    Adding an operation is a deliberate act: regenerate this fixture and review the
    diff. The point is that a *silent* reclassification — the defect this file
    exists for — shows up as a one-line diff instead of a green run.

    The 367 -> 381 step is the Arkadia Platform organisation-workspace slice. All
    fourteen operations are account-authenticated through `require_auth`, so each
    is pinned as `firebase_bearer` with the `FirebaseBearer` scheme; the fixture
    diff for that step is additions only, with no existing boundary reclassified.

    The 381 -> 386 step is the platform product-registry slice (catalogue,
    installation list, installation read, install, revoke). Additions only, all
    `firebase_bearer`.

    The 386 -> 387 step is `GET /api/platform/v1/me` (identity introspection,
    CONTRACT-02 section 5.1), also `require_auth`; again additions only.

    The 387 -> 389 step is the installation suspension lifecycle
    (`.../{installation_id}/suspend` and `/resume`), also `require_auth`;
    additions only.

    The 389 -> 390 step is `DELETE /api/commune/threads/{thread_uuid}` (Arkana
    conversation deletion), `require_auth`; additions only.

    The 390 -> 392 step is the platform audit-trail read surface
    (`.../{workspace_id}/audit` and `.../audit/verification`), `require_auth`
    plus an in-handler OWNER/ADMIN check; additions only, both
    `firebase_bearer`. The in-handler role check is authorization, not
    authentication, so the recorded boundary is unchanged in kind.

    The 392 -> 399 step is the platform Project entity
    (`.../{workspace_id}/projects`): list, read, create, rename and the
    archive / restore / suspend lifecycle, all `require_auth` and therefore
    `firebase_bearer` -- additions only. The same fixture revision also
    **reclassifies four credential-read operations** (`GET /api/keys`,
    `/api/keys/pool`, `/api/provider-keys`, `/api/tts/keys`) from anonymous or
    optional to `firebase_bearer` / `firebase_bearer_sovereign`. That is the
    F-1b repair: a strengthening, recorded here because a reclassification is
    exactly what this pin exists to make visible.
    """
    pinned = json.loads(FIXTURE.read_text(encoding="utf-8"))
    live = _boundary_map(app.openapi())
    #  The count is pinned twice on purpose: `len(live)` catches an operation
    #  added to the app without the fixture, `len(pinned)` catches the reverse --
    #  a fixture regenerated without a reviewed count. With only the first, the
    #  fixture moved to 399 while this literal stayed at 392 and `main` was red
    #  from `3f117dff` onward.
    assert len(live) == 399, f"expected the 399-operation inventory, got {len(live)}"
    assert len(pinned) == 399, (
        f"the fixture carries {len(pinned)} operations, not the pinned 399: "
        "regenerating it is a reviewed act, so bump this literal in the same diff"
    )
    assert set(live) == set(pinned), (
        "operations were added or removed without re-pinning the boundary fixture: "
        f"only live={sorted(set(live) - set(pinned))[:5]} "
        f"only pinned={sorted(set(pinned) - set(live))[:5]}"
    )
    drift = {key: (pinned[key], live[key]) for key in pinned if pinned[key] != live[key]}
    assert not drift, f"{len(drift)} operations changed their auth boundary: {drift}"


def test_a_poisoned_linecache_cannot_change_any_classification(rebuilt_schema, monkeypatch):
    """The negative control for the defect, and the proof of immunity.

    The stale entry is written with the file's *real* stat data so `checkcache()`
    keeps it — which is what makes the old reader return wrong lines silently. The
    test first proves the poison is effective (the old path really is degraded), then
    proves the oracle is unmoved by it.
    """
    import api.main as main_module

    filename = main_module.forge.__code__.co_filename
    before = _boundary_map(app.openapi())

    stat = os.stat(filename)
    monkeypatch.setitem(
        linecache.cache, filename, (stat.st_size, stat.st_mtime, ["# poisoned\n"] * 4000, filename)
    )

    import inspect

    degraded = inspect.getsource(main_module.forge)
    assert "X-Sovereign-Key" not in degraded, (
        "the poison did not take effect, so this control would pass for the wrong reason"
    )

    app.openapi_schema = None
    after = _boundary_map(app.openapi())
    assert after == before, (
        "a poisoned linecache changed an auth classification; the oracle is reading "
        "through a mutable cache again"
    )
    assert after["POST /api/forge"]["classification"] == "sovereign_key_header"


def test_an_unreadable_handler_is_unadjudicated_not_anonymous(monkeypatch):
    """Fail closed: unknown source is not evidence of no guard."""
    def unreadable(endpoint):
        raise OSError("simulated unreadable source")

    monkeypatch.setattr(openapi_security, "_handler_source", unreadable)
    route = next(route for route in app.routes if getattr(route, "path", None) == "/api/forge")

    security, boundary = openapi_security._boundary(route, (), "/api/forge")

    assert boundary["classification"] == "source_unavailable"
    assert boundary["classification"] != "anonymous_no_auth_guard", (
        "an unreadable handler must not be reported as having no auth guard"
    )
    assert boundary["review_required"] is True, (
        "the production contract gate keys on review_required to reject this state"
    )
    assert security == []


def test_every_source_unavailable_boundary_demands_review(monkeypatch):
    """The invariant the gate relies on, stated over every affected operation."""
    def unreadable(endpoint):
        raise OSError("simulated unreadable source")

    monkeypatch.setattr(openapi_security, "_handler_source", unreadable)

    from fastapi.routing import APIRoute

    checked = 0
    for route in app.routes:
        if not isinstance(route, APIRoute):
            continue
        _, boundary = openapi_security._boundary(route, (), route.path)
        if boundary["classification"] == "source_unavailable":
            checked += 1
            assert boundary["review_required"] is True
    assert checked > 0, "no route reached the source reader, so the invariant was not exercised"
