"""HTTP boundary for the product installation API at /api/platform/v1.

Manager-level tests live in `test_platform_product_registry.py`. This file pins
the transport contract: anonymous callers are denied, scope identifiers supplied
in the body are rejected rather than ignored, a non-administrator is 403, and a
foreign or revoked resource is the same 404 as a non-existent one.
"""
from __future__ import annotations

import os

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.auth import require_auth
from solspire.organisation_workspace_manager import OrganisationWorkspaceManager
from solspire.platform_workspace_router import router

PRODUCTS = "/api/platform/v1/products"
WORKSPACES = "/api/platform/v1/organisation-workspaces"


@pytest.fixture
def platform(tmp_path, monkeypatch):
    import solspire.organisation_workspace_manager as workspace_module

    if os.environ.get("ARKADIA_TEST_DATABASE_URL"):
        monkeypatch.setenv("DATABASE_URL", os.environ["ARKADIA_TEST_DATABASE_URL"])
    else:
        monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(workspace_module, "_DB_PATH", str(tmp_path / "platform.db"))

    workspaces = OrganisationWorkspaceManager()
    with workspaces._db() as conn:
        for table in (
            "workspace_audit_events", "workspace_ownership_transfers",
            "workspace_invitations", "workspace_memberships", "organisation_workspaces",
        ):
            conn.execute(f"DELETE FROM {table}")

    app = FastAPI()
    app.include_router(router)
    identities: dict[str, dict] = {}

    with TestClient(app) as client:
        yield client, app, workspaces, identities
        app.dependency_overrides.pop(require_auth, None)


def _act_as(app, identities, uid):
    identities["current"] = {"uid": uid, "email": f"{uid}@example.com", "email_verified": True}
    app.dependency_overrides[require_auth] = _identity_binding(identities)


def _identity_binding(identities):
    def _identity():
        return identities["current"]
    return _identity


def _observable_failure(response):
    error = response.json()["error"]
    return response.status_code, error["code"], error["message"]


def _member(workspaces, workspace_id, subject, email, role="MEMBER"):
    invitation = workspaces.invite(workspace_id, "subject-owner", email, role)
    return workspaces.accept_invitation(
        invitation["id"], invitation["acceptance_token"], subject, email, True
    )


def test_product_routes_are_account_authenticated(platform):
    client, _, _, _ = platform
    assert client.get(PRODUCTS).status_code == 401
    assert client.get(f"{WORKSPACES}/unknown/product-installations").status_code == 401
    assert client.post(
        f"{WORKSPACES}/unknown/product-installations", json={"product_id": "church-media-os"}
    ).status_code == 401


def test_catalogue_is_visible_but_claims_no_integration(platform):
    client, app, _, identities = platform
    _act_as(app, identities, "subject-anyone")

    response = client.get(PRODUCTS)

    assert response.status_code == 200
    body = response.json()
    assert body["contract_version"] == "1"
    assert {item["adapter_state"] for item in body["items"]} == {"NOT_IMPLEMENTED"}


def test_client_supplied_scope_identifiers_are_rejected(platform):
    client, app, workspaces, identities = platform
    workspace = workspaces.create("subject-owner", "Example Organisation")
    _act_as(app, identities, "subject-owner")

    for smuggled in (
        {"product_id": "church-media-os", "workspace_id": "someone-elses-workspace"},
        {"product_id": "church-media-os", "role": "OWNER"},
        {"product_id": "church-media-os", "subject_ref": "subject-attacker"},
        {"product_id": "church-media-os", "organisation_id": "other"},
    ):
        response = client.post(f"{WORKSPACES}/{workspace.id}/product-installations", json=smuggled)
        assert response.status_code == 422, response.text
    assert client.get(f"{WORKSPACES}/{workspace.id}/product-installations").json()["items"] == []


def test_install_and_revoke_cycle_over_http(platform):
    client, app, workspaces, identities = platform
    workspace = workspaces.create("subject-owner", "Example Organisation")
    _member(workspaces, workspace.id, "subject-member", "member@example.com")

    _act_as(app, identities, "subject-owner")
    created = client.post(
        f"{WORKSPACES}/{workspace.id}/product-installations",
        json={"product_id": "church-media-os", "contract_version": "1"},
    )
    assert created.status_code == 201, created.text
    installation = created.json()["installation"]
    assert installation["state"] == "ENABLED"

    _act_as(app, identities, "subject-member")
    assert client.get(
        f"{WORKSPACES}/{workspace.id}/product-installations/church-media-os"
    ).json()["installation"]["id"] == installation["id"]
    # Authorization precedes existence: a member is refused before any lookup.
    assert client.post(
        f"{WORKSPACES}/{workspace.id}/product-installations/church-media-os/revoke"
    ).status_code == 403

    _act_as(app, identities, "subject-owner")
    revoked = client.post(
        f"{WORKSPACES}/{workspace.id}/product-installations/{installation['id']}/revoke"
    )
    assert revoked.status_code == 200, revoked.text
    assert revoked.json()["state"] == "REVOKED"

    _act_as(app, identities, "subject-member")
    assert client.get(
        f"{WORKSPACES}/{workspace.id}/product-installations/church-media-os"
    ).status_code == 404
    assert client.get(f"{WORKSPACES}/{workspace.id}/product-installations").json()["items"] == []


def test_foreign_workspace_is_indistinguishable_from_a_nonexistent_one(platform):
    client, app, workspaces, identities = platform
    first = workspaces.create("subject-owner", "First Organisation")
    second = workspaces.create("subject-other", "Second Organisation")
    _member(workspaces, first.id, "subject-first-member", "first@example.com")
    _act_as(app, identities, "subject-other")
    client.post(
        f"{WORKSPACES}/{second.id}/product-installations",
        json={"product_id": "rhema-farm-os"},
    )

    _act_as(app, identities, "subject-first-member")
    foreign = client.get(f"{WORKSPACES}/{second.id}/product-installations/rhema-farm-os")
    nonexistent = client.get(
        f"{WORKSPACES}/00000000-0000-0000-0000-000000000000/product-installations/rhema-farm-os"
    )

    assert foreign.status_code == 404
    assert nonexistent.status_code == 404
    # Cross-tenant probing must not distinguish "exists but not yours" from "absent".
    # Compared on the fields that could carry tenant information: request_id is a
    # per-exchange correlation identifier and is unique by design (CONTRACT-02 s.6).
    assert _observable_failure(foreign) == _observable_failure(nonexistent)

    own = client.get(f"{WORKSPACES}/{first.id}/product-installations/rhema-farm-os")
    assert own.status_code == 404
    # CONTRACT-02 section 6 envelope; the pre-envelope form was detail.code.
    assert own.json()["error"]["code"] == "PRODUCT_INSTALLATION_NOT_FOUND"


def test_non_admin_mutation_is_403(platform):
    client, app, workspaces, identities = platform
    workspace = workspaces.create("subject-owner", "Example Organisation")
    _member(workspaces, workspace.id, "subject-member", "member@example.com")
    _act_as(app, identities, "subject-owner")
    installation = client.post(
        f"{WORKSPACES}/{workspace.id}/product-installations",
        json={"product_id": "church-media-os"},
    ).json()["installation"]

    _act_as(app, identities, "subject-member")
    assert client.post(
        f"{WORKSPACES}/{workspace.id}/product-installations",
        json={"product_id": "rhema-farm-os"},
    ).status_code == 403
    assert client.post(
        f"{WORKSPACES}/{workspace.id}/product-installations/{installation['id']}/revoke"
    ).status_code == 403
