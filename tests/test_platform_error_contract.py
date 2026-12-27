"""CONTRACT-02 section 6 at the transport boundary of /api/platform/v1.

Before this suite the surface published three different failure payloads and no
machine code at all for an unauthenticated request::

    domain error       {"detail": {"code": "...", "message": "..."}}
    unauthenticated    {"detail": "Authentication required"}
    validation error   {"detail": [{"type": ..., "loc": ..., "input": ...}]}

A product adapter has to branch on a stable code (CONTRACT-02 section 8 item 7),
so the contract fixes exactly one envelope for every failure. These tests pin
that envelope, its correlation identifier, and — as negative controls — that the
envelope is produced by the platform router's route class rather than leaking
onto surfaces the contract does not govern.
"""
from __future__ import annotations

import os

import pytest
from fastapi import APIRouter, FastAPI, HTTPException
from fastapi.testclient import TestClient

from api.auth import require_auth
from api.rate_limit import RateLimitMiddleware, reset_rate_limit_state
from solspire.organisation_workspace_manager import OrganisationWorkspaceManager
from solspire.platform_contract import (
    PLATFORM_PREFIX, STATUS_CODES, PlatformContractRoute, is_platform_path,
)
from solspire.platform_workspace_router import _raise, router

ME = f"{PLATFORM_PREFIX}/me"
WORKSPACES = f"{PLATFORM_PREFIX}/organisation-workspaces"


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

    def _identity():
        return identities["current"]

    app.dependency_overrides[require_auth] = _identity


def _assert_envelope(response, status: int, code: str | None = None) -> dict:
    assert response.status_code == status, response.text
    body = response.json()
    assert set(body) == {"error"}, body
    error = body["error"]
    assert error["code"] and isinstance(error["code"], str)
    assert isinstance(error["message"], str) and error["message"]
    assert error["request_id"] == response.headers["x-request-id"]
    if code is not None:
        assert error["code"] == code
    return error


def test_unauthenticated_request_carries_a_machine_code(platform):
    client, _, _, _ = platform

    _assert_envelope(client.get(ME), 401, "IDENTITY_REQUIRED")
    _assert_envelope(client.post(WORKSPACES, json={"display_name": "Example"}), 401, "IDENTITY_REQUIRED")


def test_hidden_workspace_keeps_its_domain_code(platform):
    client, app, _, identities = platform
    _act_as(app, identities, "subject-owner")

    error = _assert_envelope(client.get(f"{WORKSPACES}/absent"), 404)

    assert error["code"] == "WORKSPACE_NOT_FOUND"


def test_non_administrator_mutation_is_403_in_the_envelope(platform):
    client, app, workspaces, identities = platform
    workspace = workspaces.create("subject-owner", "Example Organisation")
    invitation = workspaces.invite(workspace.id, "subject-owner", "member@example.com", "MEMBER")
    workspaces.accept_invitation(
        invitation["id"], invitation["acceptance_token"], "subject-member", "member@example.com", True
    )
    _act_as(app, identities, "subject-member")

    error = _assert_envelope(
        client.post(f"{WORKSPACES}/{workspace.id}/product-installations",
                    json={"product_id": "church-media-os"}),
        403,
    )

    assert error["code"] == "WORKSPACE_FORBIDDEN"


def test_stale_if_match_is_409_in_the_envelope(platform):
    client, app, workspaces, identities = platform
    workspace = workspaces.create("subject-owner", "Example Organisation")
    _act_as(app, identities, "subject-owner")

    response = client.patch(
        f"{WORKSPACES}/{workspace.id}",
        json={"display_name": "Renamed"},
        headers={"If-Match": str(workspace.version + 5)},
    )

    _assert_envelope(response, 409, "WORKSPACE_CONFLICT")


def test_validation_failure_publishes_the_field_but_never_the_payload(platform):
    client, app, workspaces, identities = platform
    workspace = workspaces.create("subject-owner", "Example Organisation")
    _act_as(app, identities, "subject-owner")
    smuggled = "TENANT-SECRET-VALUE-9f3a"

    response = client.post(
        f"{WORKSPACES}/{workspace.id}/product-installations",
        json={"product_id": "church-media-os", "workspace_id": smuggled},
    )

    error = _assert_envelope(response, 422, "VALIDATION_FAILED")
    fields = [item["field"] for item in error["details"]]
    assert any("workspace_id" in field for field in fields), fields
    # A rejected value must not be echoed back: it may be credential-shaped.
    assert smuggled not in response.text
    assert all("input" not in item and "ctx" not in item for item in error["details"])


def test_caller_request_id_is_echoed_so_logs_correlate(platform):
    client, app, _, identities = platform
    _act_as(app, identities, "subject-owner")

    response = client.get(f"{WORKSPACES}/absent", headers={"X-Request-Id": "adapter-trace-42"})

    assert response.headers["x-request-id"] == "adapter-trace-42"
    assert response.json()["error"]["request_id"] == "adapter-trace-42"


def test_generated_request_ids_are_unique_per_exchange(platform):
    client, app, _, identities = platform
    _act_as(app, identities, "subject-owner")

    first = client.get(f"{WORKSPACES}/absent").json()["error"]["request_id"]
    second = client.get(f"{WORKSPACES}/absent").json()["error"]["request_id"]

    assert first != second


def test_success_bodies_are_untouched_by_the_error_contract(platform):
    client, app, _, identities = platform
    _act_as(app, identities, "subject-owner")

    created = client.post(WORKSPACES, json={"display_name": "Example Organisation"})

    assert created.status_code == 201
    assert "error" not in created.json()
    assert created.json()["contract_version"] == "1"


def test_every_platform_route_uses_the_contract_route_class():
    from fastapi.routing import APIRoute

    platform_routes = [route for route in router.routes if isinstance(route, APIRoute)]
    assert platform_routes, "platform router registered no routes"
    assert all(isinstance(route, PlatformContractRoute) for route in platform_routes)


def test_negative_control_default_route_class_keeps_the_fastapi_shape():
    """The envelope must come from the route class, not from the domain error."""
    plain = APIRouter(prefix=PLATFORM_PREFIX)

    @plain.get("/plain-404")
    def plain_404():
        raise HTTPException(status_code=404, detail="plain detail")

    app = FastAPI()
    app.include_router(plain)
    with TestClient(app) as client:
        body = client.get(f"{PLATFORM_PREFIX}/plain-404").json()

    assert body == {"detail": "plain detail"}


def test_negative_control_non_platform_surface_keeps_its_default_shape():
    app = FastAPI()

    @app.get("/health")
    def health():
        raise HTTPException(status_code=503, detail="unavailable elsewhere")

    app.include_router(router)
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 503
    assert response.json() == {"detail": "unavailable elsewhere"}


def test_platform_rate_limit_uses_the_envelope_and_other_paths_do_not(monkeypatch):
    reset_rate_limit_state()
    monkeypatch.setenv("ARKADIA_RATE_LIMIT", "1")
    app = FastAPI()
    app.add_middleware(
        RateLimitMiddleware,
        limits={"/api/platform": (1, 60), "/elsewhere": (1, 60)},
    )

    @app.get(f"{PLATFORM_PREFIX}/limited")
    def platform_probe():
        return {"ok": True}

    @app.get("/elsewhere/limited")
    def other_probe():
        return {"ok": True}

    with TestClient(app) as client:
        assert client.get(f"{PLATFORM_PREFIX}/limited").status_code == 200
        limited = client.get(f"{PLATFORM_PREFIX}/limited")
        assert limited.status_code == 429
        error = limited.json()["error"]
        assert error["code"] == "RATE_LIMITED"
        assert error["request_id"] == limited.headers["x-request-id"]
        assert int(limited.headers["retry-after"]) > 0

        assert client.get("/elsewhere/limited").status_code == 200
        other = client.get("/elsewhere/limited")
        assert other.status_code == 429
        assert set(other.json()) == {"detail", "retry_after"}
    reset_rate_limit_state()


def test_contract_status_codes_are_pinned():
    for status in (400, 401, 403, 404, 409, 422, 429, 503):
        assert STATUS_CODES[status], status


def test_prefix_matching_does_not_admit_lookalikes():
    assert is_platform_path(PLATFORM_PREFIX)
    assert is_platform_path(f"{PLATFORM_PREFIX}/me")
    assert not is_platform_path(f"{PLATFORM_PREFIX}-legacy/me")
    assert not is_platform_path("/api/platform")
    assert not is_platform_path(None)
