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
    """The whole-app pin: every composed operation, each with its recorded boundary.

    Adding an operation is a deliberate act: regenerate this fixture and review the
    diff. The point is that a *silent* reclassification — the defect this file
    exists for — shows up as a one-line diff instead of a green run.

    The inventory size is the fixture's length and is not restated here. Two gates
    carried a literal `392` while the fixture held `399` after the platform-projects
    slice (`3f117dff`), so both gates were red on `main` from that commit onward and
    neither could tell that the pin it disagreed with was its own duplicate count.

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

    The 399 -> 411 step is the universal Task entity and its approval checkpoint
    (directive D.1 items 12 and 13): twelve operations, all `require_auth`, all
    pinned `firebase_bearer` with the `FirebaseBearer` scheme. Additions only,
    with no existing boundary reclassified (measured: 12 added, 0 changed).

    The count literal was **stale before that step**: it read 392 while the
    fixture already carried 399 entries, because the seven universal-Project
    operations were added to the fixture without moving the literal. So this pin
    was red on `main` `3716ef77` for a reason that had nothing to do with the
    tree it judged, and a red pin is a pin that cannot detect the next silent
    reclassification. The literal now states the inventory the fixture holds.

    The 411 -> 423 step restores the universal Production entity's eight
    operations, which the fixture already adjudicated while no live route served
    them, and adjudicates the three Organisation operations that the merged
    queue left unadjudicated. The literal read 411 while the composed
    application served 415, so it was stale by four before this change.

    The 423 -> 431 step is the composition of two entities that were merged
    separately and never served together. PR #908 landed the Deliverable entity,
    its guard and a fixture that adjudicated eight Deliverable operations while
    removing the eight Production ones, because its base predated the Production
    routes. Its router diff was `1+ 0-`, so no Deliverable route was ever
    mounted: `main` served the eight Production operations the fixture no longer
    pinned while pinning eight Deliverable operations it did not serve. Both
    families are now mounted, the fixture is derived from the composed schema
    (measured: 8 added, 0 removed, 0 reclassified, all `firebase_bearer`), and
    the count is no longer restated.

    **The count literal is no longer restated here.** It read 392 while the
    fixture held 399, then 411 while the fixture held 420 and the application
    served 415, then 423 while the application served 431 - three times red on
    `main` for a reason unrelated to the tree it judged, because it was a
    hand-maintained duplicate of a number the fixture already carries. The
    assertion below derives the expected size from the fixture, so the pin cannot
    disagree with its own inventory. Adding an operation still fails loudly:
    `set(live) == set(pinned)` names the operation served without being
    adjudicated, and deleting an entry reddens it with that entry named.
    """
    pinned = json.loads(FIXTURE.read_text(encoding="utf-8"))
    live = _boundary_map(app.openapi())
    assert len(live) == len(pinned), (
        f"the composed application serves {len(live)} operations while the "
        f"boundary fixture pins {len(pinned)}: regenerate the fixture from the "
        "live schema and review the diff"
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
