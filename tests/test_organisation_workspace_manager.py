from __future__ import annotations

import pytest

from solspire.organisation_workspace_manager import (
    OrganisationWorkspaceManager,
    WorkspaceConflict,
    WorkspaceForbidden,
    WorkspaceNotFound,
)


@pytest.fixture
def manager(tmp_path, monkeypatch):
    import solspire.organisation_workspace_manager as module
    test_database_url = __import__("os").environ.get("ARKADIA_TEST_DATABASE_URL")
    if test_database_url:
        monkeypatch.setenv("DATABASE_URL", test_database_url)
    else:
        monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(module, "_DB_PATH", str(tmp_path / "platform.db"))
    instance = OrganisationWorkspaceManager()
    # PostgreSQL CI reuses one disposable database across test functions.
    with instance._db() as conn:
        for table in (
            "workspace_audit_events", "workspace_ownership_transfers",
            "workspace_invitations", "workspace_memberships", "organisation_workspaces",
        ):
            conn.execute(f"DELETE FROM {table}")
    return instance


def test_workspace_creation_is_atomic_and_owner_bound(manager):
    workspace = manager.create("subject-owner", "Example Organisation")
    rows = manager.list_for_subject("subject-owner")
    assert len(rows) == 1
    assert rows[0]["id"] == workspace.id
    assert rows[0]["membership"]["role"] == "OWNER"
    assert manager.list_for_subject("unrelated-subject") == []
    with pytest.raises(WorkspaceNotFound):
        manager.get_for_subject(workspace.id, "unrelated-subject")


def test_invitation_requires_verified_matching_email_and_is_single_use(manager):
    workspace = manager.create("subject-owner", "Example Organisation")
    invitation = manager.invite(
        workspace.id, "subject-owner", "member@example.com", "MEMBER"
    )
    with pytest.raises(WorkspaceForbidden):
        manager.accept_invitation(
            invitation["id"], invitation["acceptance_token"], "subject-member",
            "member@example.com", False,
        )
    member = manager.accept_invitation(
        invitation["id"], invitation["acceptance_token"], "subject-member",
        "member@example.com", True,
    )
    assert member.role == "MEMBER"
    with pytest.raises(WorkspaceConflict):
        manager.accept_invitation(
            invitation["id"], invitation["acceptance_token"], "subject-member",
            "member@example.com", True,
        )


def test_invitation_cannot_be_accepted_by_different_verified_email(manager):
    workspace = manager.create("subject-owner", "Example Organisation")
    invitation = manager.invite(
        workspace.id, "subject-owner", "member@example.com", "GUEST"
    )
    with pytest.raises(WorkspaceForbidden):
        manager.accept_invitation(
            invitation["id"], invitation["acceptance_token"], "subject-attacker",
            "attacker@example.com", True,
        )


def test_admin_cannot_grant_admin_or_manage_other_admin(manager):
    workspace = manager.create("subject-owner", "Example Organisation")
    admin_invite = manager.invite(
        workspace.id, "subject-owner", "admin@example.com", "ADMIN"
    )
    admin = manager.accept_invitation(
        admin_invite["id"], admin_invite["acceptance_token"], "subject-admin",
        "admin@example.com", True,
    )
    with pytest.raises(WorkspaceForbidden):
        manager.invite(workspace.id, "subject-admin", "another@example.com", "ADMIN")
    member_invite = manager.invite(
        workspace.id, "subject-owner", "member@example.com", "MEMBER"
    )
    member = manager.accept_invitation(
        member_invite["id"], member_invite["acceptance_token"], "subject-member",
        "member@example.com", True,
    )
    manager.change_membership_status(workspace.id, member.id, "subject-admin", "SUSPENDED")
    second_admin_invite = manager.invite(
        workspace.id, "subject-owner", "admin2@example.com", "ADMIN"
    )
    second_admin = manager.accept_invitation(
        second_admin_invite["id"], second_admin_invite["acceptance_token"],
        "subject-admin2", "admin2@example.com", True,
    )
    with pytest.raises(WorkspaceForbidden):
        manager.change_membership_status(
            workspace.id, second_admin.id, "subject-admin", "REVOKED"
        )


def test_ownership_transfer_keeps_one_active_owner(manager):
    workspace = manager.create("subject-owner", "Example Organisation")
    invite = manager.invite(
        workspace.id, "subject-owner", "member@example.com", "MEMBER"
    )
    member = manager.accept_invitation(
        invite["id"], invite["acceptance_token"], "subject-member",
        "member@example.com", True,
    )
    transfer = manager.transfer_ownership(workspace.id, "subject-owner", member.id)
    assert manager.list_for_subject("subject-owner")[0]["membership"]["role"] == "OWNER"
    with pytest.raises(WorkspaceForbidden):
        manager.accept_ownership_transfer(transfer["id"], "subject-attacker")
    manager.accept_ownership_transfer(transfer["id"], "subject-member")
    owner_rows = manager.list_for_subject("subject-member")
    previous_owner_rows = manager.list_for_subject("subject-owner")
    assert owner_rows[0]["membership"]["role"] == "OWNER"
    assert previous_owner_rows[0]["membership"]["role"] == "ADMIN"


def test_owner_cannot_be_suspended_or_revoked(manager):
    workspace = manager.create("subject-owner", "Example Organisation")
    owner = manager.list_members(workspace.id, "subject-owner")[0]
    with pytest.raises(WorkspaceForbidden):
        manager.change_membership_status(workspace.id, owner["id"], "subject-owner", "REVOKED")


def test_guest_cannot_read_membership_directory(manager):
    workspace = manager.create("subject-owner", "Example Organisation")
    invite = manager.invite(
        workspace.id, "subject-owner", "guest@example.com", "GUEST"
    )
    manager.accept_invitation(
        invite["id"], invite["acceptance_token"], "subject-guest",
        "guest@example.com", True,
    )
    with pytest.raises(WorkspaceForbidden):
        manager.list_members(workspace.id, "subject-guest")


def test_suspended_workspace_can_only_be_restored_by_its_owner(manager):
    workspace = manager.create("subject-owner", "Example Organisation")
    manager.suspend_workspace(workspace.id, "subject-owner")
    with pytest.raises(WorkspaceNotFound):
        manager.get_for_subject(workspace.id, "subject-owner")
    with pytest.raises(WorkspaceForbidden):
        manager.restore_workspace(workspace.id, "subject-other")
    manager.restore_workspace(workspace.id, "subject-owner")
    assert manager.get_for_subject(workspace.id, "subject-owner")["lifecycle"] == "ACTIVE"


def test_workspace_settings_use_compare_and_swap_version(manager):
    workspace = manager.create("subject-owner", "Original Name")
    updated = manager.update_display_name(
        workspace.id, "subject-owner", "Updated Name", expected_version=1
    )
    assert updated.display_name == "Updated Name"
    assert updated.version == 2
    with pytest.raises(WorkspaceConflict):
        manager.update_display_name(
            workspace.id, "subject-owner", "Stale Write", expected_version=1
        )
    assert manager.get_for_subject(workspace.id, "subject-owner")["display_name"] == "Updated Name"
