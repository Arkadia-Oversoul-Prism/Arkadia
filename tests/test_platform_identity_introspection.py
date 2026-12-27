"""Identity introspection at `GET /api/platform/v1/me` (CONTRACT-02 section 5.1).

The subject reference this route returns is load-bearing. A product adapter maps
its own identity onto the platform by it, and the platform resolves organisation
memberships by the same key. These tests pin the properties that make it usable —
it is the membership key, it asserts nothing the caller has not proved, and it
fails closed — rather than one happy-path payload.

Authentication is overridden with the repository's own `dependency_overrides`
pattern. That is a test identity, not a production credential.
"""
from __future__ import annotations

import json
import uuid

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

ME = "/api/platform/v1/me"


@pytest.fixture()
def identity():
    """A per-test identity, so a shared session store cannot leak between tests."""
    return {"uid": f"identity-{uuid.uuid4()}", "email": "person@example.com", "email_verified": True}


@pytest.fixture()
def client(identity):
    from api import auth as auth_mod
    from api.main import app

    app.dependency_overrides[auth_mod.require_auth] = lambda: dict(identity)
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(auth_mod.require_auth, None)


def _me(client: TestClient) -> dict:
    response = client.get(ME)
    assert response.status_code == 200, response.text
    return response.json()


def test_subject_ref_is_the_key_that_resolves_the_callers_own_memberships(client, identity):
    """The contract asks for one frozen serialization; this is what "frozen" must mean.

    A reference a caller cannot use to find its own workspace would satisfy the
    example payload and fail the purpose.
    """
    from solspire.organisation_workspace_manager import get_organisation_workspace_manager

    created = client.post(
        "/api/platform/v1/organisation-workspaces", json={"display_name": "Identity org"}
    )
    assert created.status_code == 201, created.text
    workspace_id = created.json()["workspace"]["id"]

    subject = _me(client)["subject"]
    assert subject["subject_ref"] == identity["uid"]

    resolved = get_organisation_workspace_manager().list_for_subject(subject["subject_ref"])
    assert workspace_id in {row["id"] for row in resolved}

    listed = client.get("/api/platform/v1/me/workspaces").json()["items"]
    assert workspace_id in {item["id"] for item in listed}


def test_a_divergent_serialization_would_break_membership_resolution(client, identity, monkeypatch):
    """Negative control: proves the invariant above can fail, so it is not vacuous."""
    import solspire.platform_workspace_router as platform_router
    from solspire.organisation_workspace_manager import get_organisation_workspace_manager

    created = client.post(
        "/api/platform/v1/organisation-workspaces", json={"display_name": "Divergent org"}
    )
    assert created.status_code == 201, created.text
    workspace_id = created.json()["workspace"]["id"]

    manager = get_organisation_workspace_manager()
    assert workspace_id in {row["id"] for row in manager.list_for_subject(identity["uid"])}

    monkeypatch.setattr(platform_router, "canonical_subject_ref", lambda subject: f"other:{subject}")
    diverged = _me(client)["subject"]["subject_ref"]

    assert diverged == f"other:{identity['uid']}"
    assert manager.list_for_subject(diverged) == []


def test_identity_asserts_no_authorization_the_caller_has_not_proved(client, identity):
    """Profile or token claims are not platform authorization.

    `user` also carries the platform's own authorization fields. Echoing them
    here would publish an entitlement the platform never granted.
    """
    identity.update({
        "role": "Sovereign",
        "access_level": 3,
        "status": "active",
        "tester_scope": "platform:admin",
        "workspace_memberships": ["forged"],
    })

    body = _me(client)
    assert set(body) == {"subject", "contract_version"}
    assert set(body["subject"]) == {"subject_ref", "provider", "email", "email_verified"}

    serialized = json.dumps(body)
    for claim in ("Sovereign", "access_level", "platform:admin", "workspace_memberships"):
        assert claim not in serialized, f"identity introspection leaked {claim!r}"


@pytest.mark.parametrize(
    "claims, expected_verified, expected_email",
    [
        ({"email": "person@example.com", "email_verified": True}, True, "person@example.com"),
        ({"email": "person@example.com", "email_verified": False}, False, "person@example.com"),
        ({"email": "person@example.com"}, False, "person@example.com"),
        ({"email": "  person@example.com  "}, False, "person@example.com"),
        ({}, False, None),
        # Only the boolean True proves verification: a string that reads "false"
        # must not be coerced to a verified address.
        ({"email": "person@example.com", "email_verified": "false"}, False, "person@example.com"),
    ],
)
def test_email_verification_is_reported_from_the_verified_claims_only(
    client, identity, claims, expected_verified, expected_email
):
    identity.pop("email", None)
    identity.pop("email_verified", None)
    identity.update(claims)

    subject = _me(client)["subject"]
    assert subject["email_verified"] is expected_verified
    assert subject["email"] == expected_email
    assert subject["provider"] == "firebase"


def test_an_unresolvable_subject_fails_closed(client, identity):
    """A blank subject must not be defaulted to a placeholder identity."""
    identity["uid"] = "   "

    response = client.get(ME)
    assert response.status_code == 401, response.text
    # CONTRACT-02 section 6 envelope; the pre-envelope form was detail.code.
    assert response.json()["error"]["code"] == "subject_unresolved"


def test_authentication_is_a_declared_dependency_not_a_handler_body_check():
    """Pins the guard's shape so a body-level check cannot silently replace it.

    Routes are flattened with the platform's own composer, because FastAPI keeps
    included routers in lazy wrappers.
    """
    from api.main import app
    from api.openapi_security import _route_bindings

    _, route, inherited = next(
        binding
        for binding in _route_bindings(app.routes)
        if binding[0] == ME and "GET" in binding[1].methods
    )
    declared = {getattr(dependency.call, "__name__", "") for dependency in route.dependant.dependencies}
    declared |= {getattr(dependency, "__name__", "") for dependency in inherited}
    assert "require_auth" in declared


def test_an_unauthenticated_request_is_rejected(identity):
    """Behaviour of the same guard, exercised without the test identity."""
    from api.main import app

    response = TestClient(app).get(ME)
    assert response.status_code == 401


def test_identity_responses_are_not_cacheable(client):
    """Identity data must not be retained by an intermediary or a shared cache."""
    response = client.get(ME)
    assert response.status_code == 200
    assert response.headers.get("cache-control") == "no-store"
    assert _me(client)["contract_version"] == "1"
