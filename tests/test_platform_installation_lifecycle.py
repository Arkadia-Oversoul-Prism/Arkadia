"""Installation suspension lifecycle at /api/platform/v1.

`SUSPENDED` was a state the installation table accepted and no transition could
reach, so an installation was either live or history. This file pins the state
machine that now reaches it, and the two properties that make it safe:

  * suspension is not revocation — the row survives, is discoverable as
    `SUSPENDED`, and can be revoked or resumed from that state;
  * suspension fails closed for *use* while staying distinguishable from
    absence. `active_installation` is the predicate an adapter calls: it returns
    an ENABLED installation and raises `InstallationSuspended` otherwise, which
    CONTRACT-02 section 6 requires to be distinct from `NOT_FOUND`.

Both polarities are asserted together, because a resolution helper that always
raises (or always returns) would satisfy one assertion and prove nothing.
"""
from __future__ import annotations

import json
import os

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.auth import require_auth
from solspire.organisation_workspace_manager import (
    OrganisationWorkspaceManager,
    WorkspaceForbidden,
    WorkspaceNotFound,
)
from solspire.platform_product_registry import (
    InstallationConflict,
    InstallationNotFound,
    InstallationSuspended,
    ProductRegistry,
)
from solspire.platform_workspace_router import router

WORKSPACES = "/api/platform/v1/organisation-workspaces"
INSTALLATIONS = "product-installations"


@pytest.fixture
def platform(tmp_path, monkeypatch):
    """One disposable database behind both the workspace and registry authority."""
    import solspire.organisation_workspace_manager as workspace_module

    test_database_url = os.environ.get("ARKADIA_TEST_DATABASE_URL")
    if test_database_url:
        monkeypatch.setenv("DATABASE_URL", test_database_url)
    else:
        monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(workspace_module, "_DB_PATH", str(tmp_path / "platform.db"))

    workspaces = OrganisationWorkspaceManager()
    registry = ProductRegistry()
    with workspaces._db() as conn:
        for table in (
            "workspace_audit_events", "workspace_ownership_transfers",
            "workspace_invitations", "workspace_memberships", "organisation_workspaces",
        ):
            conn.execute(f"DELETE FROM {table}")
    registry.ensure_schema()
    with registry._db() as conn:
        conn.execute("DELETE FROM platform_product_installations")
    return workspaces, registry


@pytest.fixture
def http_platform(platform):
    """The same database, served through the platform router."""
    workspaces, _ = platform
    app = FastAPI()
    app.include_router(router)
    identities: dict[str, dict] = {}

    def _identity():
        return identities["current"]

    def _act_as(uid: str) -> None:
        identities["current"] = {"uid": uid, "email": f"{uid}@example.com", "email_verified": True}
        app.dependency_overrides[require_auth] = _identity

    with TestClient(app) as client:
        yield client, workspaces, _act_as
        app.dependency_overrides.pop(require_auth, None)


def _member(workspaces, workspace_id, subject, email, role="MEMBER"):
    invitation = workspaces.invite(workspace_id, "subject-owner", email, role)
    return workspaces.accept_invitation(
        invitation["id"], invitation["acceptance_token"], subject, email, True
    )


def _audit_events(workspaces, workspace_id, event_type):
    with workspaces._db() as conn:
        rows = conn.execute(
            """SELECT * FROM workspace_audit_events
               WHERE workspace_id=? AND event_type=? ORDER BY created_at ASC""",
            (workspace_id, event_type),
        ).fetchall()
    return [dict(row) for row in rows]


def _state(registry, workspace_id, actor="subject-owner"):
    with registry._db() as conn:
        row = conn.execute(
            """SELECT state, version FROM platform_product_installations
               WHERE workspace_id=? ORDER BY created_at ASC""",
            (workspace_id,),
        ).fetchone()
    return row["state"], row["version"]


# --- manager-level state machine -------------------------------------------------


def test_suspension_preserves_the_row_and_is_audited(platform):
    workspaces, registry = platform
    workspace = workspaces.create("subject-owner", "Example Organisation")
    installation = registry.install(workspace.id, "subject-owner", "church-media-os")

    suspended = registry.suspend(workspace.id, installation["id"], "subject-owner", "request-91")

    assert suspended["state"] == "SUSPENDED"
    assert suspended["id"] == installation["id"]
    # Same row, advanced version: suspension is a transition, not a delete/reinstall.
    assert _state(registry, workspace.id) == ("SUSPENDED", 2)
    events = _audit_events(workspaces, workspace.id, "PRODUCT_SUSPENDED")
    assert len(events) == 1
    assert events[0]["actor_subject_ref"] == "subject-owner"
    assert events[0]["request_id"] == "request-91"
    assert json.loads(events[0]["details_json"]) == {
        "product_id": "church-media-os",
        "contract_version": "1",
        "previous_state": "ENABLED",
    }


def test_suspended_installation_does_not_resolve_as_active_but_stays_discoverable(platform):
    workspaces, registry = platform
    workspace = workspaces.create("subject-owner", "Example Organisation")
    _member(workspaces, workspace.id, "subject-member", "member@example.com")
    installation = registry.install(workspace.id, "subject-owner", "church-media-os")

    # Positive polarity first: the predicate must resolve a live installation, or
    # the negative assertion below would be satisfied by a helper that always raises.
    assert registry.active_installation(
        workspace.id, "church-media-os", "subject-member"
    )["id"] == installation["id"]

    registry.suspend(workspace.id, installation["id"], "subject-owner")

    with pytest.raises(InstallationSuspended) as raised:
        registry.active_installation(workspace.id, "church-media-os", "subject-member")
    assert raised.value.code == "PRODUCT_INSTALLATION_SUSPENDED"

    # Discovery is not use: an operator can still see why the product stopped.
    assert registry.get_installation(
        workspace.id, "church-media-os", "subject-member"
    )["state"] == "SUSPENDED"
    assert [item["state"] for item in registry.list_installations(
        workspace.id, "subject-member"
    )] == ["SUSPENDED"]

    registry.resume(workspace.id, installation["id"], "subject-owner")
    assert registry.active_installation(
        workspace.id, "church-media-os", "subject-member"
    )["state"] == "ENABLED"


def test_suspension_is_not_revocation(platform):
    workspaces, registry = platform
    workspace = workspaces.create("subject-owner", "Example Organisation")
    first = registry.install(workspace.id, "subject-owner", "church-media-os")

    registry.suspend(workspace.id, first["id"], "subject-owner")

    # A suspended installation still consumes the live slot: re-installation would
    # create a second live row for one product and is refused.
    with pytest.raises(InstallationConflict):
        registry.install(workspace.id, "subject-owner", "church-media-os")

    # Revocation is reachable from SUSPENDED, and is terminal from the caller's side.
    revoked = registry.revoke(workspace.id, first["id"], "subject-owner")
    assert revoked["state"] == "REVOKED"
    assert json.loads(_audit_events(workspaces, workspace.id, "PRODUCT_REVOKED")[0]["details_json"])[
        "previous_state"
    ] == "SUSPENDED"
    with pytest.raises(InstallationNotFound):
        registry.get_installation(workspace.id, "church-media-os", "subject-owner")
    with pytest.raises(InstallationNotFound):
        registry.active_installation(workspace.id, "church-media-os", "subject-owner")

    reinstall = registry.install(workspace.id, "subject-owner", "church-media-os")
    assert reinstall["id"] != first["id"]
    assert reinstall["state"] == "ENABLED"


def test_transitions_out_of_state_are_conflicts_not_silent_noops(platform):
    workspaces, registry = platform
    workspace = workspaces.create("subject-owner", "Example Organisation")
    installation = registry.install(workspace.id, "subject-owner", "church-media-os")
    other = workspaces.create("subject-other-owner", "Other Organisation")
    foreign = registry.install(other.id, "subject-other-owner", "rhema-farm-os")

    with pytest.raises(InstallationConflict):
        registry.resume(workspace.id, installation["id"], "subject-owner")

    registry.suspend(workspace.id, installation["id"], "subject-owner")
    with pytest.raises(InstallationConflict):
        registry.suspend(workspace.id, installation["id"], "subject-owner")

    registry.revoke(workspace.id, installation["id"], "subject-owner")
    with pytest.raises(InstallationNotFound):
        registry.suspend(workspace.id, installation["id"], "subject-owner")
    with pytest.raises(InstallationNotFound):
        registry.resume(workspace.id, installation["id"], "subject-owner")

    # An installation id from another organisation is as absent as an invented one.
    with pytest.raises(InstallationNotFound):
        registry.suspend(workspace.id, foreign["id"], "subject-owner")
    with pytest.raises(InstallationNotFound):
        registry.suspend(workspace.id, "00000000-0000-0000-0000-000000000000", "subject-owner")


def test_only_an_administrator_may_suspend_or_resume(platform):
    workspaces, registry = platform
    workspace = workspaces.create("subject-owner", "Example Organisation")
    _member(workspaces, workspace.id, "subject-guest", "guest@example.com", role="GUEST")
    installation = registry.install(workspace.id, "subject-owner", "church-media-os")

    with pytest.raises(WorkspaceForbidden):
        registry.suspend(workspace.id, installation["id"], "subject-guest")
    assert _state(registry, workspace.id)[0] == "ENABLED"

    registry.suspend(workspace.id, installation["id"], "subject-owner")
    with pytest.raises(WorkspaceForbidden):
        registry.resume(workspace.id, installation["id"], "subject-guest")
    assert _state(registry, workspace.id)[0] == "SUSPENDED"

    # A non-member is concealed rather than told the workspace exists.
    with pytest.raises(WorkspaceNotFound):
        registry.suspend(workspace.id, installation["id"], "subject-stranger")


def test_a_suspended_workspace_fails_closed_for_transitions(platform):
    workspaces, registry = platform
    workspace = workspaces.create("subject-owner", "Example Organisation")
    installation = registry.install(workspace.id, "subject-owner", "church-media-os")

    workspaces.suspend_workspace(workspace.id, "subject-owner")

    with pytest.raises(WorkspaceNotFound):
        registry.suspend(workspace.id, installation["id"], "subject-owner")
    assert _state(registry, workspace.id)[0] == "ENABLED"

    workspaces.restore_workspace(workspace.id, "subject-owner")
    assert registry.suspend(
        workspace.id, installation["id"], "subject-owner"
    )["state"] == "SUSPENDED"


# --- transport ------------------------------------------------------------------


def test_suspend_and_resume_cycle_over_http(http_platform):
    client, workspaces, act_as = http_platform
    workspace = workspaces.create("subject-owner", "Example Organisation")
    _member(workspaces, workspace.id, "subject-member", "member@example.com")

    act_as("subject-owner")
    installation = client.post(
        f"{WORKSPACES}/{workspace.id}/{INSTALLATIONS}",
        json={"product_id": "church-media-os"},
    ).json()["installation"]

    suspended = client.post(
        f"{WORKSPACES}/{workspace.id}/{INSTALLATIONS}/{installation['id']}/suspend"
    )
    assert suspended.status_code == 200, suspended.text
    body = suspended.json()
    assert body["state"] == "SUSPENDED"
    assert body["contract_version"] == "1"

    act_as("subject-member")
    assert client.get(
        f"{WORKSPACES}/{workspace.id}/{INSTALLATIONS}/church-media-os"
    ).json()["installation"]["state"] == "SUSPENDED"

    act_as("subject-owner")
    resumed = client.post(
        f"{WORKSPACES}/{workspace.id}/{INSTALLATIONS}/{installation['id']}/resume"
    )
    assert resumed.status_code == 200, resumed.text
    assert resumed.json()["state"] == "ENABLED"
    assert client.get(
        f"{WORKSPACES}/{workspace.id}/{INSTALLATIONS}/church-media-os"
    ).json()["installation"]["state"] == "ENABLED"


def test_transport_failures_carry_the_contract_envelope(http_platform):
    client, workspaces, act_as = http_platform
    workspace = workspaces.create("subject-owner", "Example Organisation")
    act_as("subject-owner")
    installation = client.post(
        f"{WORKSPACES}/{workspace.id}/{INSTALLATIONS}",
        json={"product_id": "church-media-os"},
    ).json()["installation"]
    suspend = f"{WORKSPACES}/{workspace.id}/{INSTALLATIONS}/{installation['id']}/suspend"

    assert client.post(
        f"{WORKSPACES}/{workspace.id}/{INSTALLATIONS}/{installation['id']}/resume"
    ).json()["error"]["code"] == "PRODUCT_INSTALLATION_CONFLICT"
    client.post(suspend)
    duplicate = client.post(suspend)
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "PRODUCT_INSTALLATION_CONFLICT"

    unknown = client.post(
        f"{WORKSPACES}/{workspace.id}/{INSTALLATIONS}/00000000-0000-0000-0000-000000000000/suspend"
    )
    assert unknown.status_code == 404
    assert unknown.json()["error"]["code"] == "PRODUCT_INSTALLATION_NOT_FOUND"

    client.app.dependency_overrides.pop(require_auth, None)
    assert client.post(suspend).status_code == 401


def test_http_transitions_are_administrator_only(http_platform):
    client, workspaces, act_as = http_platform
    workspace = workspaces.create("subject-owner", "Example Organisation")
    _member(workspaces, workspace.id, "subject-member", "member@example.com")
    act_as("subject-owner")
    installation = client.post(
        f"{WORKSPACES}/{workspace.id}/{INSTALLATIONS}",
        json={"product_id": "church-media-os"},
    ).json()["installation"]

    act_as("subject-member")
    assert client.post(
        f"{WORKSPACES}/{workspace.id}/{INSTALLATIONS}/{installation['id']}/suspend"
    ).status_code == 403
    assert client.post(
        f"{WORKSPACES}/{workspace.id}/{INSTALLATIONS}/{installation['id']}/resume"
    ).status_code == 403

    act_as("subject-owner")
    assert client.post(
        f"{WORKSPACES}/{workspace.id}/{INSTALLATIONS}/{installation['id']}/suspend"
    ).status_code == 200


def test_suspension_honours_an_idempotency_key(http_platform):
    client, workspaces, act_as = http_platform
    workspace = workspaces.create("subject-owner", "Example Organisation")
    act_as("subject-owner")
    installation = client.post(
        f"{WORKSPACES}/{workspace.id}/{INSTALLATIONS}",
        json={"product_id": "church-media-os"},
    ).json()["installation"]
    suspend = f"{WORKSPACES}/{workspace.id}/{INSTALLATIONS}/{installation['id']}/suspend"

    first = client.post(suspend, headers={"Idempotency-Key": "pulse-09-suspend"})
    replay = client.post(suspend, headers={"Idempotency-Key": "pulse-09-suspend"})

    assert first.status_code == 200, first.text
    assert replay.status_code == 200, replay.text
    assert replay.headers.get("X-Idempotency-Replay") == "true"
    assert replay.json()["state"] == "SUSPENDED"
    # The replay is served from the stored result, so the transition ran once.
    assert len(_audit_events(workspaces, workspace.id, "PRODUCT_SUSPENDED")) == 1
