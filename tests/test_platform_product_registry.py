"""Product registry and installation authority at /api/platform/v1.

The proofs this file exists for:
  * registration is not integration (the catalogue never claims an adapter);
  * installation is organisation-scoped, and a second organisation cannot read,
    install into, or revoke the first organisation's installation;
  * non-administrators cannot mutate installations;
  * revocation is immediate and audited, and re-installation is a new audited row;
  * a suspended workspace fails closed for installation reads.
"""
from __future__ import annotations

import json
import os

import pytest

from solspire.organisation_workspace_manager import (
    OrganisationWorkspaceManager,
    WorkspaceForbidden,
    WorkspaceNotFound,
)
from solspire.platform_product_registry import (
    ContractVersionUnsupported,
    InstallationConflict,
    InstallationNotFound,
    ProductNotRegistered,
    ProductRegistry,
)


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


def _member(workspaces, workspace_id, subject, email, role="MEMBER"):
    invitation = workspaces.invite(workspace_id, "subject-owner", email, role)
    return workspaces.accept_invitation(
        invitation["id"], invitation["acceptance_token"], subject, email, True
    )


def _audit_events(workspaces, workspace_id, event_type=None):
    with workspaces._db() as conn:
        if event_type:
            rows = conn.execute(
                """SELECT * FROM workspace_audit_events
                   WHERE workspace_id=? AND event_type=? ORDER BY created_at ASC""",
                (workspace_id, event_type),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM workspace_audit_events WHERE workspace_id=? ORDER BY created_at ASC",
                (workspace_id,),
            ).fetchall()
    return [dict(row) for row in rows]


def test_catalogue_publishes_registered_products_without_claiming_integration(platform):
    _, registry = platform
    items = registry.catalogue()
    ids = {item["product_id"] for item in items}
    assert ids == {"church-media-os", "rhema-farm-os"}
    for item in items:
        assert item["registration_state"] == "REGISTERED"
        assert item["adapter_state"] == "NOT_IMPLEMENTED"
        assert item["supported_contract_versions"] == ["1"]


def test_install_is_admin_bound_and_readable_by_an_active_member(platform):
    workspaces, registry = platform
    workspace = workspaces.create("subject-owner", "Example Organisation")
    _member(workspaces, workspace.id, "subject-member", "member@example.com")

    installation = registry.install(workspace.id, "subject-owner", "church-media-os")

    assert installation["state"] == "ENABLED"
    assert installation["contract_version"] == "1"
    # The installing actor is durable and audited, but not projected to members.
    assert "installed_by" not in installation
    with registry._db() as conn:
        row = conn.execute(
            "SELECT installed_by FROM platform_product_installations WHERE id=?",
            (installation["id"],),
        ).fetchone()
    assert row["installed_by"] == "subject-owner"
    readable = registry.get_installation(workspace.id, "church-media-os", "subject-member")
    assert readable["id"] == installation["id"]
    assert [item["product_id"] for item in registry.list_installations(
        workspace.id, "subject-member"
    )] == ["church-media-os"]
    events = _audit_events(workspaces, workspace.id, "PRODUCT_INSTALLED")
    assert [event["actor_subject_ref"] for event in events] == ["subject-owner"]
    assert json.loads(events[0]["details_json"])["product_id"] == "church-media-os"


def test_non_admin_member_cannot_install_or_revoke(platform):
    workspaces, registry = platform
    workspace = workspaces.create("subject-owner", "Example Organisation")
    installation = registry.install(workspace.id, "subject-owner", "rhema-farm-os")
    _member(workspaces, workspace.id, "subject-member", "member@example.com")

    with pytest.raises(WorkspaceForbidden):
        registry.install(workspace.id, "subject-member", "church-media-os")
    with pytest.raises(WorkspaceForbidden):
        registry.revoke(workspace.id, installation["id"], "subject-member")
    assert registry.get_installation(workspace.id, "rhema-farm-os", "subject-owner")["state"] == "ENABLED"


def test_cross_organisation_installation_access_is_concealed(platform):
    workspaces, registry = platform
    first = workspaces.create("subject-owner", "First Organisation")
    second = workspaces.create("subject-other-owner", "Second Organisation")
    installation = registry.install(first.id, "subject-owner", "church-media-os")

    for operation in (
        lambda: registry.get_installation(first.id, "church-media-os", "subject-other-owner"),
        lambda: registry.list_installations(first.id, "subject-other-owner"),
        lambda: registry.install(first.id, "subject-other-owner", "rhema-farm-os"),
        lambda: registry.revoke(first.id, installation["id"], "subject-other-owner"),
    ):
        with pytest.raises(WorkspaceNotFound):
            operation()

    # A member of the second organisation sees no installation there...
    with pytest.raises(InstallationNotFound):
        registry.get_installation(second.id, "church-media-os", "subject-other-owner")
    assert registry.list_installations(second.id, "subject-other-owner") == []
    # ...and the first organisation's owner is not a member of it at all.
    with pytest.raises(WorkspaceNotFound):
        registry.get_installation(second.id, "church-media-os", "subject-owner")


def test_revocation_is_immediate_audited_and_reinstallable(platform):
    workspaces, registry = platform
    workspace = workspaces.create("subject-owner", "Example Organisation")
    _member(workspaces, workspace.id, "subject-member", "member@example.com")
    first = registry.install(workspace.id, "subject-owner", "church-media-os")

    revoked = registry.revoke(workspace.id, first["id"], "subject-owner", "request-77")

    assert revoked["state"] == "REVOKED"
    with pytest.raises(InstallationNotFound):
        registry.get_installation(workspace.id, "church-media-os", "subject-member")
    assert registry.list_installations(workspace.id, "subject-member") == []
    events = _audit_events(workspaces, workspace.id, "PRODUCT_REVOKED")
    assert len(events) == 1
    assert events[0]["request_id"] == "request-77"
    details = json.loads(events[0]["details_json"])
    assert details == {
        "product_id": "church-media-os",
        "contract_version": "1",
        "previous_state": "ENABLED",
    }

    second = registry.install(workspace.id, "subject-owner", "church-media-os")
    assert second["id"] != first["id"]
    assert registry.get_installation(workspace.id, "church-media-os", "subject-member")["id"] == second["id"]


def test_unknown_product_and_unsupported_contract_version_are_rejected(platform):
    workspaces, registry = platform
    workspace = workspaces.create("subject-owner", "Example Organisation")

    with pytest.raises(ProductNotRegistered):
        registry.install(workspace.id, "subject-owner", "unknown-product")
    with pytest.raises(ContractVersionUnsupported):
        registry.install(workspace.id, "subject-owner", "church-media-os", "2")
    with pytest.raises(ProductNotRegistered):
        registry.get_installation(workspace.id, "unknown-product", "subject-owner")
    assert registry.list_installations(workspace.id, "subject-owner") == []


def test_duplicate_installation_conflicts(platform):
    workspaces, registry = platform
    workspace = workspaces.create("subject-owner", "Example Organisation")
    registry.install(workspace.id, "subject-owner", "church-media-os")

    with pytest.raises(InstallationConflict):
        registry.install(workspace.id, "subject-owner", "church-media-os")
    assert len(registry.list_installations(workspace.id, "subject-owner")) == 1


def test_suspended_workspace_fails_closed_for_installation_reads(platform):
    workspaces, registry = platform
    workspace = workspaces.create("subject-owner", "Example Organisation")
    _member(workspaces, workspace.id, "subject-member", "member@example.com")
    installation = registry.install(workspace.id, "subject-owner", "church-media-os")

    workspaces.suspend_workspace(workspace.id, "subject-owner")

    with pytest.raises(WorkspaceNotFound):
        registry.get_installation(workspace.id, "church-media-os", "subject-member")
    with pytest.raises(WorkspaceNotFound):
        registry.list_installations(workspace.id, "subject-member")
    with pytest.raises(WorkspaceNotFound):
        registry.install(workspace.id, "subject-owner", "rhema-farm-os")
    with pytest.raises(WorkspaceNotFound):
        registry.revoke(workspace.id, installation["id"], "subject-owner")

    workspaces.restore_workspace(workspace.id, "subject-owner")
    assert registry.get_installation(workspace.id, "church-media-os", "subject-member")["state"] == "ENABLED"


def test_revoked_membership_loses_installation_visibility(platform):
    workspaces, registry = platform
    workspace = workspaces.create("subject-owner", "Example Organisation")
    membership = _member(workspaces, workspace.id, "subject-member", "member@example.com")
    registry.install(workspace.id, "subject-owner", "church-media-os")

    workspaces.change_membership_status(
        workspace.id, membership.id, "subject-owner", "REVOKED"
    )

    with pytest.raises(WorkspaceNotFound):
        registry.get_installation(workspace.id, "church-media-os", "subject-member")
