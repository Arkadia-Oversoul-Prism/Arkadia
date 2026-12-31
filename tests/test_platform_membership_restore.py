"""The membership lifecycle needs an exit, not only an entrance.

Directive section D.1 item 14 requires *error handling, observability and
recovery*. Every other lifecycle on the platform is reversible: a workspace can
be suspended and restored, a project can be archived and restored, a product
installation can be suspended and resumed. A membership could only be suspended
or revoked - ``change_membership_status`` refuses every other transition - so the
administrative act of suspension was a one-way door.

The recovery path that remained was re-invitation, which mints a **new**
membership row with a new id. That is not the same person restored: the audit
trail for one human is split across two membership ids, and the platform can no
longer answer "what happened to this membership" because the row it happened to
is unreachable. That is a data-integrity defect, not merely a missing endpoint.

This module binds both halves of the repair to the live application:

1. ``POST .../members/{membership_id}/restore`` returns a SUSPENDED membership to
   ACTIVE, keeping its identity, version and audit chain.
2. ``GET .../members`` can name the suspended rows, because a restore whose
   subject cannot be discovered is not a capability.

``REVOKED`` stays terminal. Revocation is a deliberate withdrawal of access, and
the platform already treats its analogue that way - a revoked product
installation is reinstated as a *new* installation, never revived. Allowing a
restore to undo a revocation would make revocation meaningless.

Every assertion reads the live route table, the durable row or the audit store.
"""
from __future__ import annotations

import json
import os

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from api.auth import require_auth
from solspire import organisation_workspace_manager as workspaces_module
from solspire import workspace_manager as personal_module
from solspire.organisation_workspace_manager import OrganisationWorkspaceManager
from solspire.platform_product_registry import get_product_registry
from solspire.platform_workspace_router import router

PLATFORM = "/api/platform/v1"
WORKSPACES = f"{PLATFORM}/organisation-workspaces"
CONTRACT_VERSION = "1"

OWNER = "owner-restore-1"
ADMIN = "admin-restore-1"
SECOND_ADMIN = "admin-restore-2"
MEMBER = "member-restore-1"
GUEST = "guest-restore-1"
FOREIGN = "foreign-restore-1"


def _error_code(response) -> str | None:
    body = response.json()
    return (body.get("error") or {}).get("code")


class Lab:
    def __init__(self, client: TestClient, anonymous: TestClient,
                 workspaces: OrganisationWorkspaceManager, identities: dict):
        self.client = client
        self.anonymous = anonymous
        self.workspaces = workspaces
        self.identities = identities

    def act_as(self, uid: str, email: str | None = None) -> str:
        self.identities["current"] = {
            "uid": uid,
            "email": email if email is not None else f"{uid}@example.com",
            "email_verified": True,
        }
        return uid

    def ok(self, response, status: int = 200) -> dict:
        assert response.status_code == status, response.text
        body = response.json()
        assert body["contract_version"] == CONTRACT_VERSION, body
        return body

    def workspace(self, name: str = "Acme") -> dict:
        return self.ok(
            self.client.post(WORKSPACES, json={"display_name": name}), 201
        )["workspace"]

    def admit(self, workspace_id: str, uid: str, role: str = "MEMBER") -> dict:
        invitation = self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/invitations",
                             json={"email": f"{uid}@example.com", "role": role}),
            201,
        )["invitation"]
        self.act_as(uid)
        return self.ok(self.client.post(
            f"{PLATFORM}/invitations/{invitation['id']}/accept",
            json={"token": invitation["acceptance_token"]},
        ))["membership"]

    def suspend(self, workspace_id: str, membership_id: str):
        return self.client.post(
            f"{WORKSPACES}/{workspace_id}/members/{membership_id}/suspend")

    def revoke(self, workspace_id: str, membership_id: str):
        return self.client.post(
            f"{WORKSPACES}/{workspace_id}/members/{membership_id}/revoke")

    def restore(self, workspace_id: str, membership_id: str):
        return self.client.post(
            f"{WORKSPACES}/{workspace_id}/members/{membership_id}/restore")

    def members(self, workspace_id: str, status: str | None = None):
        params = {} if status is None else {"status": status}
        return self.client.get(f"{WORKSPACES}/{workspace_id}/members", params=params)

    def row(self, membership_id: str) -> dict | None:
        with self.workspaces._db() as conn:
            found = conn.execute(
                """SELECT id,workspace_id,subject_ref,role,status,version
                   FROM workspace_memberships WHERE id=?""",
                (membership_id,),
            ).fetchone()
        return dict(found) if found else None

    def active_rows_for(self, workspace_id: str, subject_ref: str) -> list[dict]:
        with self.workspaces._db() as conn:
            rows = conn.execute(
                """SELECT id,status FROM workspace_memberships
                   WHERE workspace_id=? AND subject_ref=? AND status='ACTIVE'""",
                (workspace_id, subject_ref),
            ).fetchall()
        return [dict(r) for r in rows]

    def audit(self, workspace_id: str) -> list[dict]:
        with self.workspaces._db() as conn:
            rows = conn.execute(
                """SELECT event_type, actor_subject_ref, target_ref, request_id, details_json
                   FROM workspace_audit_events WHERE workspace_id=?
                   ORDER BY created_at, event_type""",
                (workspace_id,),
            ).fetchall()
        return [
            {
                "event_type": row["event_type"],
                "actor": row["actor_subject_ref"],
                "target": row["target_ref"],
                "request_id": row["request_id"],
                "details": json.loads(row["details_json"]),
            }
            for row in rows
        ]


def _bare_app() -> FastAPI:
    app = FastAPI()
    app.include_router(router)
    return app


@pytest.fixture
def lab(tmp_path, monkeypatch) -> Lab:
    if os.environ.get("ARKADIA_TEST_DATABASE_URL"):
        monkeypatch.setenv("DATABASE_URL", os.environ["ARKADIA_TEST_DATABASE_URL"])
    else:
        monkeypatch.delenv("DATABASE_URL", raising=False)
        monkeypatch.setattr(workspaces_module, "_DB_PATH", str(tmp_path / "platform.db"))
        monkeypatch.setattr(personal_module, "_DB_PATH", str(tmp_path / "platform.db"))

    workspaces = OrganisationWorkspaceManager()
    workspaces.ensure_schema()
    get_product_registry().ensure_schema()

    app = FastAPI()
    app.include_router(router)
    identities: dict = {"current": None}

    def _identity() -> dict:
        identity = identities["current"]
        if identity is None:
            raise HTTPException(status_code=401, detail="Authentication required")
        return identity

    app.dependency_overrides[require_auth] = _identity

    with TestClient(app) as client, TestClient(_bare_app()) as anonymous:
        yield Lab(client=client, anonymous=anonymous, workspaces=workspaces,
                  identities=identities)
        app.dependency_overrides.pop(require_auth, None)


# ---------------------------------------------------------------------------
# The exit exists, and it preserves identity
# ---------------------------------------------------------------------------


def test_a_suspended_member_is_restored_to_active_with_the_same_membership_id(lab):
    """Re-invitation mints a new id; a restore must not. Identity is the point."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    membership = lab.admit(workspace["id"], MEMBER)
    before = lab.row(membership["id"])

    lab.act_as(OWNER)
    assert lab.suspend(workspace["id"], membership["id"]).status_code == 200
    assert lab.row(membership["id"])["status"] == "SUSPENDED"

    lab.act_as(OWNER)
    restored = lab.ok(lab.restore(workspace["id"], membership["id"]))["membership"]

    assert restored["id"] == membership["id"], "restore must not mint a new membership"
    assert restored["status"] == "ACTIVE"
    assert restored["version"] == before["version"] + 2, (
        "suspend and restore each advance the row exactly once"
    )
    assert lab.row(membership["id"])["status"] == "ACTIVE"


def test_a_restored_member_regains_access_and_a_suspended_one_does_not(lab):
    """The lifecycle has to be enforced where access is decided, not only recorded."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    membership = lab.admit(workspace["id"], MEMBER)

    def visible_to_member() -> bool:
        lab.act_as(MEMBER)
        body = lab.ok(lab.client.get(f"{PLATFORM}/me/workspaces"))
        return any(item["id"] == workspace["id"] for item in body["items"])

    assert visible_to_member() is True

    lab.act_as(OWNER)
    assert lab.suspend(workspace["id"], membership["id"]).status_code == 200
    assert visible_to_member() is False, "a suspended member must not read the workspace"

    lab.act_as(OWNER)
    lab.ok(lab.restore(workspace["id"], membership["id"]))
    assert visible_to_member() is True, "a restored member must read the workspace again"


def test_the_restore_is_audited_with_the_previous_status_and_the_actor(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    membership = lab.admit(workspace["id"], MEMBER)

    lab.act_as(OWNER)
    lab.suspend(workspace["id"], membership["id"])
    lab.act_as(OWNER)
    lab.ok(lab.restore(workspace["id"], membership["id"]))

    events = [e for e in lab.audit(workspace["id"])
              if e["event_type"] == "MEMBERSHIP_RESTORED"]
    assert len(events) == 1, events
    event = events[0]
    assert event["actor"] == OWNER
    assert event["target"] == membership["id"]
    assert event["details"]["previous_status"] == "SUSPENDED"
    assert event["details"]["subject_ref"] == membership["subject_ref"]
    assert event["details"]["role"] == "MEMBER"


def test_the_restored_membership_carries_the_universal_entity_envelope(lab):
    """The membership is a platform entity; a lifecycle change must not drop that."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    membership = lab.admit(workspace["id"], MEMBER)
    lab.act_as(OWNER)
    lab.suspend(workspace["id"], membership["id"])
    lab.act_as(OWNER)
    restored = lab.ok(lab.restore(workspace["id"], membership["id"]))["membership"]

    envelope = restored["entity_envelope"]
    assert envelope["type"] == "MEMBERSHIP"
    assert envelope["id"] == membership["id"]
    assert envelope["workspace_id"] == workspace["id"]
    assert envelope["lifecycle"] == "ACTIVE"
    assert envelope["revision"] == restored["version"]


# ---------------------------------------------------------------------------
# Revocation stays terminal
# ---------------------------------------------------------------------------


def test_a_revoked_membership_cannot_be_restored(lab):
    """Revocation is a withdrawal, not a pause. Reviving it would void the act."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    membership = lab.admit(workspace["id"], MEMBER)
    lab.act_as(OWNER)
    assert lab.revoke(workspace["id"], membership["id"]).status_code == 200

    lab.act_as(OWNER)
    refused = lab.restore(workspace["id"], membership["id"])

    assert refused.status_code == 409, refused.text
    assert _error_code(refused) == "WORKSPACE_CONFLICT"
    assert lab.row(membership["id"])["status"] == "REVOKED"
    assert [e for e in lab.audit(workspace["id"])
            if e["event_type"] == "MEMBERSHIP_RESTORED"] == []


def test_revocation_after_suspension_is_still_terminal(lab):
    """SUSPENDED -> REVOKED must not become a restorable state.

    ``change_membership_status`` resolves its target as an ACTIVE row, so a
    suspended membership is concealed from it (404, "Active membership not
    found"). Escalating SUSPENDED to REVOKED is therefore not reachable today.
    That is existing behaviour, pinned here so a later change to it is visible;
    widening it is a separate decision, not part of this repair.
    """
    lab.act_as(OWNER)
    workspace = lab.workspace()
    membership = lab.admit(workspace["id"], MEMBER)
    lab.act_as(OWNER)
    lab.suspend(workspace["id"], membership["id"])
    lab.act_as(OWNER)
    refused = lab.revoke(workspace["id"], membership["id"])
    assert refused.status_code == 404, refused.text
    assert lab.row(membership["id"])["status"] == "SUSPENDED"


# ---------------------------------------------------------------------------
# The invariant the partial unique index already enforces
# ---------------------------------------------------------------------------


def test_restoring_when_the_subject_already_holds_an_active_membership_is_refused(lab):
    """Re-invitation mints a second row. Restoring the first must not create two.

    ``workspace_memberships`` carries a partial unique index over
    ``(workspace_id, subject_ref) WHERE status='ACTIVE'``, so the naive update
    would surface as an IntegrityError rather than a typed refusal - and if the
    index were ever dropped, it would silently admit two ACTIVE rows for one
    person and split their authority.
    """
    lab.act_as(OWNER)
    workspace = lab.workspace()
    original = lab.admit(workspace["id"], MEMBER)
    lab.act_as(OWNER)
    lab.suspend(workspace["id"], original["id"])

    replacement = lab.admit(workspace["id"], MEMBER)
    assert replacement["id"] != original["id"]

    lab.act_as(OWNER)
    refused = lab.restore(workspace["id"], original["id"])

    assert refused.status_code == 409, refused.text
    assert _error_code(refused) == "WORKSPACE_CONFLICT"
    assert lab.row(original["id"])["status"] == "SUSPENDED"
    active = lab.active_rows_for(workspace["id"], original["subject_ref"])
    assert [row["id"] for row in active] == [replacement["id"]], active


def test_restoring_an_active_membership_is_a_conflict_not_a_silent_success(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    membership = lab.admit(workspace["id"], MEMBER)

    lab.act_as(OWNER)
    refused = lab.restore(workspace["id"], membership["id"])

    assert refused.status_code == 409, refused.text
    assert _error_code(refused) == "WORKSPACE_CONFLICT"
    assert lab.row(membership["id"])["version"] == membership["version"]


def test_a_second_restore_does_not_advance_the_row_again(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    membership = lab.admit(workspace["id"], MEMBER)
    lab.act_as(OWNER)
    lab.suspend(workspace["id"], membership["id"])
    lab.act_as(OWNER)
    first = lab.ok(lab.restore(workspace["id"], membership["id"]))["membership"]

    lab.act_as(OWNER)
    second = lab.restore(workspace["id"], membership["id"])

    assert second.status_code == 409, second.text
    assert lab.row(membership["id"])["version"] == first["version"]


# ---------------------------------------------------------------------------
# Authority and concealment
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("role", ["MEMBER", "GUEST"])
def test_a_non_administrator_cannot_restore_a_membership(lab, role):
    caller = f"{role.lower()}-caller"
    lab.act_as(OWNER)
    workspace = lab.workspace()
    membership = lab.admit(workspace["id"], MEMBER)
    lab.act_as(OWNER)
    lab.admit(workspace["id"], caller, role=role)
    lab.act_as(OWNER)
    lab.suspend(workspace["id"], membership["id"])

    lab.act_as(caller)
    refused = lab.restore(workspace["id"], membership["id"])

    assert refused.status_code == 403, refused.text
    assert _error_code(refused) == "WORKSPACE_FORBIDDEN"
    assert lab.row(membership["id"])["status"] == "SUSPENDED"


def test_an_administrator_may_not_restore_another_administrator(lab):
    """The suspend rule is symmetric: an ADMIN may not undo the OWNER's act."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    lab.admit(workspace["id"], ADMIN, role="ADMIN")
    lab.act_as(OWNER)
    target = lab.admit(workspace["id"], SECOND_ADMIN, role="ADMIN")

    lab.act_as(OWNER)
    assert lab.suspend(workspace["id"], target["id"]).status_code == 200

    lab.act_as(ADMIN)
    refused = lab.restore(workspace["id"], target["id"])
    assert refused.status_code == 403, refused.text
    assert _error_code(refused) == "WORKSPACE_FORBIDDEN"
    assert lab.row(target["id"])["status"] == "SUSPENDED"

    lab.act_as(OWNER)
    assert lab.ok(lab.restore(workspace["id"], target["id"]))["membership"]["status"] == "ACTIVE"


def test_a_missing_membership_and_a_foreign_membership_are_indistinguishable(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    lab.act_as(FOREIGN)
    other = lab.workspace("Other")
    outsider = lab.admit(other["id"], MEMBER)

    lab.act_as(OWNER)
    absent = lab.restore(workspace["id"], "MEM-does-not-exist")
    lab.act_as(FOREIGN)
    lab.suspend(other["id"], outsider["id"])
    lab.act_as(OWNER)
    foreign = lab.restore(workspace["id"], outsider["id"])

    assert absent.status_code == 404, absent.text
    assert foreign.status_code == 404, foreign.text
    assert _error_code(absent) == _error_code(foreign) == "WORKSPACE_NOT_FOUND"
    assert lab.row(outsider["id"])["status"] == "SUSPENDED"


def test_an_anonymous_caller_cannot_restore_a_membership(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    membership = lab.admit(workspace["id"], MEMBER)
    lab.act_as(OWNER)
    lab.suspend(workspace["id"], membership["id"])

    refused = lab.anonymous.post(
        f"{WORKSPACES}/{workspace['id']}/members/{membership['id']}/restore")

    assert refused.status_code == 401, refused.text
    assert lab.row(membership["id"])["status"] == "SUSPENDED"


# ---------------------------------------------------------------------------
# A restore whose subject cannot be discovered is not a capability
# ---------------------------------------------------------------------------


def test_an_administrator_can_discover_the_suspended_rows_to_restore(lab):
    """Suspension hides the member from the only listing surface; restore needs it."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    membership = lab.admit(workspace["id"], MEMBER)
    lab.act_as(OWNER)
    lab.suspend(workspace["id"], membership["id"])

    suspended = lab.ok(lab.members(workspace["id"], "SUSPENDED"))["items"]
    assert [row["id"] for row in suspended] == [membership["id"]]

    active = lab.ok(lab.members(workspace["id"]))["items"]
    assert membership["id"] not in [row["id"] for row in active], (
        "the default listing must keep meaning ACTIVE"
    )

    everything = lab.ok(lab.members(workspace["id"], "ALL"))["items"]
    assert membership["id"] in [row["id"] for row in everything]


def test_an_unknown_status_filter_is_rejected_rather_than_silently_widened(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    lab.admit(workspace["id"], MEMBER)

    refused = lab.members(workspace["id"], "EVERYTHING")

    assert refused.status_code == 422, refused.text
    assert _error_code(refused) == "WORKSPACE_INVALID"


# ---------------------------------------------------------------------------
# Recovery must not overreach
# ---------------------------------------------------------------------------


def test_a_membership_cannot_be_restored_inside_a_suspended_workspace(lab):
    """Member recovery and workspace recovery are separate decisions.

    Every membership transition serialises through the workspace row and requires
    that row to be ACTIVE, so a suspended workspace refuses the restore (concealed
    as 404, exactly as suspend and revoke already behave) and the membership is
    left untouched. Recovery is then a two-step act by the OWNER - restore the
    workspace, then restore the member - which is the correct order: a workspace
    that is closed for investigation must not be edited from inside.
    """
    lab.act_as(OWNER)
    workspace = lab.workspace()
    membership = lab.admit(workspace["id"], MEMBER)
    lab.act_as(OWNER)
    lab.suspend(workspace["id"], membership["id"])

    lab.act_as(OWNER)
    lab.ok(lab.client.post(f"{WORKSPACES}/{workspace['id']}/suspend"))
    lab.act_as(OWNER)
    refused = lab.restore(workspace["id"], membership["id"])

    assert refused.status_code == 404, refused.text
    assert _error_code(refused) == "WORKSPACE_NOT_FOUND"
    assert lab.row(membership["id"])["status"] == "SUSPENDED"
    with lab.workspaces._db() as conn:
        lifecycle = conn.execute(
            "SELECT lifecycle FROM organisation_workspaces WHERE id=?", (workspace["id"],)
        ).fetchone()["lifecycle"]
    assert lifecycle == "SUSPENDED"
