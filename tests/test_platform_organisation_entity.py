"""The universal Organisation entity, measured against the live router.

Directive D.1 item 8 names ``Organisation`` as a universal entity. It is stored
as a workspace of class ``ORGANISATION`` (CONTRACT-02 section 5.2), so this suite
asserts the property that makes the promotion honest: the organisation entity and
the workspace surface are **two views of one row**, not two records that happen to
agree today.

Nothing here is mocked. Every assertion drives ``/api/platform/v1`` over HTTP
against a disposable SQLite store, so the authority rules, the optimistic
concurrency check, the audit trail and the tenant isolation are the production
ones. The single unit-level control (the projection refusing a non-organisation
payload) is a pure function call, because the refusal it proves is unreachable
through the manager by construction - the manager only reads the organisation
table.
"""
from __future__ import annotations

import os

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from api.auth import require_auth
from solspire import organisation_workspace_manager as workspaces_module
from solspire import platform_project_entity as projects_module
from solspire import platform_task_entity as tasks_module
from solspire import workspace_manager as personal_module
from solspire.organisation_workspace_manager import OrganisationWorkspaceManager
from solspire.platform_entity_envelope import (
    BOUND_TYPES,
    ENVELOPE_KEY,
    unbound_universal_types,
    violations,
)
from solspire.platform_organisation_entity import (
    ORGANISATION_CLASS,
    NotAnOrganisation,
    organisation_from_workspace,
)
from solspire.platform_product_registry import CONTRACT_VERSION, get_product_registry
from solspire.platform_workspace_router import router

PLATFORM = "/api/platform/v1"
ORGANISATIONS = f"{PLATFORM}/organisations"
WORKSPACES = f"{PLATFORM}/organisation-workspaces"

OWNER = "owner-organisation-1"


class Lab:
    def __init__(self, client: TestClient, anonymous: TestClient, identities: dict):
        self.client = client
        self.anonymous = anonymous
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

    def create_organisation(self, name: str = "Acme Media") -> dict:
        return self.ok(self.client.post(WORKSPACES, json={"display_name": name}),
                       201)["workspace"]

    def admit(self, workspace_id: str, email: str, role: str = "MEMBER") -> dict:
        invitation = self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/invitations",
                             json={"email": email, "role": role}),
            201,
        )["invitation"]
        self.act_as(email.split("@")[0], email)
        return self.ok(self.client.post(
            f"{PLATFORM}/invitations/{invitation['id']}/accept",
            json={"token": invitation["acceptance_token"]},
        ))["membership"]

    def organisations(self) -> list[dict]:
        return self.ok(self.client.get(ORGANISATIONS))["items"]

    def organisation(self, organisation_id: str) -> dict:
        return self.ok(self.client.get(f"{ORGANISATIONS}/{organisation_id}"))["organisation"]

    def workspace(self, workspace_id: str) -> dict:
        return self.ok(self.client.get(f"{WORKSPACES}/{workspace_id}"))["workspace"]

    def rename(self, organisation_id: str, name: str, *, version: int | None = None,
               headers: dict | None = None) -> dict:
        if version is None:
            version = self.organisation(organisation_id)["version"]
        return self.ok(self.client.patch(
            f"{ORGANISATIONS}/{organisation_id}",
            json={"display_name": name},
            headers={"If-Match": str(version), **(headers or {})},
        ))["organisation"]

    def audit_events(self, workspace_id: str) -> list[dict]:
        return self.ok(self.client.get(f"{WORKSPACES}/{workspace_id}/audit"))["events"]


@pytest.fixture
def lab(tmp_path, monkeypatch) -> Lab:
    if os.environ.get("ARKADIA_TEST_DATABASE_URL"):
        monkeypatch.setenv("DATABASE_URL", os.environ["ARKADIA_TEST_DATABASE_URL"])
    else:
        monkeypatch.delenv("DATABASE_URL", raising=False)
        monkeypatch.setattr(workspaces_module, "_DB_PATH", str(tmp_path / "platform.db"))
        monkeypatch.setattr(personal_module, "_DB_PATH", str(tmp_path / "platform.db"))
        monkeypatch.setattr(projects_module, "get_project_manager",
                            lambda: projects_module.PlatformProjectManager())
        monkeypatch.setattr(tasks_module, "get_task_manager",
                            lambda: tasks_module.PlatformTaskManager())

    OrganisationWorkspaceManager().ensure_schema()
    get_product_registry().ensure_schema()
    projects_module.PlatformProjectManager().ensure_schema()
    tasks_module.PlatformTaskManager().ensure_schema()

    app = FastAPI()
    app.include_router(router)
    identities: dict = {"current": None}

    def _identity() -> dict:
        identity = identities["current"]
        if identity is None:
            raise HTTPException(status_code=401, detail="Authentication required")
        return identity

    app.dependency_overrides[require_auth] = _identity

    bare = FastAPI()
    bare.include_router(router)

    with TestClient(app) as client, TestClient(bare) as anonymous:
        yield Lab(client=client, anonymous=anonymous, identities=identities)
        app.dependency_overrides.pop(require_auth, None)


# ---------------------------------------------------------------------------
# One row, two views
# ---------------------------------------------------------------------------


def test_the_organisation_entity_is_the_workspace_row_not_a_second_record(lab):
    """Identity, name, lifecycle and revision must agree between the two views.

    This is the load-bearing property of the whole promotion: if the entity were
    a second store the two views could drift silently, and a consumer reading one
    would be wrong about the other.
    """
    lab.act_as(OWNER)
    created = lab.create_organisation("Acme Media")

    organisation = lab.organisation(created["id"])
    workspace = lab.workspace(created["id"])

    assert organisation["id"] == workspace["id"]
    assert organisation["organisation_id"] == workspace["id"]
    assert organisation["workspace_id"] == workspace["id"]
    assert organisation["display_name"] == workspace["display_name"]
    assert organisation["lifecycle"] == workspace["lifecycle"]
    assert organisation["version"] == workspace["version"]
    assert organisation["created_by"] == workspace["created_by"]
    assert organisation["created_at"] == workspace["created_at"]


def test_a_rename_through_the_organisation_surface_is_the_audited_workspace_mutation(lab):
    """One mutation, two views: the rename is visible on the workspace surface too.

    Delegation is what makes this true; a second write path with its own rules
    would satisfy this test only by accident.
    """
    lab.act_as(OWNER)
    created = lab.create_organisation("Acme Media")
    before = lab.organisation(created["id"])

    renamed = lab.rename(created["id"], "Acme Media Group")

    assert renamed["display_name"] == "Acme Media Group"
    assert renamed["version"] == before["version"] + 1, "the rename did not advance the version"
    assert lab.workspace(created["id"])["display_name"] == "Acme Media Group"

    events = [event["event_type"] for event in lab.audit_events(created["id"])]
    assert "WORKSPACE_UPDATED" in events, events


def test_a_stale_if_match_is_a_conflict_rather_than_a_lost_update(lab):
    lab.act_as(OWNER)
    created = lab.create_organisation("Acme Media")
    stale = lab.organisation(created["id"])["version"]
    lab.rename(created["id"], "Acme Media Group", version=stale)

    response = lab.client.patch(
        f"{ORGANISATIONS}/{created['id']}",
        json={"display_name": "Acme Media Holdings"},
        headers={"If-Match": str(stale)},
    )
    assert response.status_code == 409, response.text
    assert response.json()["error"]["code"] == "WORKSPACE_CONFLICT"
    assert lab.organisation(created["id"])["display_name"] == "Acme Media Group"


def test_a_rename_without_if_match_is_refused_before_it_reaches_the_store(lab):
    lab.act_as(OWNER)
    created = lab.create_organisation("Acme Media")
    response = lab.client.patch(f"{ORGANISATIONS}/{created['id']}",
                                json={"display_name": "Unconditional"})
    assert response.status_code == 422, response.text
    assert lab.organisation(created["id"])["display_name"] == "Acme Media"


# ---------------------------------------------------------------------------
# The envelope
# ---------------------------------------------------------------------------


def test_the_organisation_publishes_its_own_envelope_and_not_the_workspace_one(lab):
    """The envelope's revision must be the row's, which a fresh row cannot show.

    A newly created workspace is version 1, so asserting the envelope revision on
    it alone passes even when the producer hardcodes 1. The rename makes the row's
    version disagree with any invented constant, so the assertion can fail.
    """
    lab.act_as(OWNER)
    created = lab.create_organisation("Acme Media")
    lab.rename(created["id"], "Acme Media Group")

    organisation = lab.organisation(created["id"])
    body = organisation[ENVELOPE_KEY]

    assert violations(body) == []
    assert body["type"] == "ORGANISATION"
    assert body["id"] == created["id"]
    # An organisation is its own tenancy scope, so the tenant is itself.
    assert body["workspace_id"] == created["id"]
    assert body["lifecycle"] == "ACTIVE"
    assert organisation["version"] >= 2, "the rename did not advance the row"
    assert body["revision"] == organisation["version"], (
        "the envelope revision is not the row's revision"
    )
    assert body["revision_tracked"] is True
    assert body["provenance"]["source"] == "PLATFORM"
    assert body["provenance"]["created_by"] == OWNER

    # The workspace surface still describes the same row as a WORKSPACE, at the
    # same revision.
    workspace = lab.workspace(created["id"])
    assert workspace[ENVELOPE_KEY]["type"] == "WORKSPACE"
    assert workspace[ENVELOPE_KEY]["revision"] == body["revision"]


def test_the_organisation_type_is_bound_and_no_longer_declared_a_gap():
    assert "ORGANISATION" in BOUND_TYPES
    assert "ORGANISATION" not in unbound_universal_types()


def test_the_projection_refuses_a_payload_that_is_not_an_organisation():
    """Negative control: a personal workspace cannot be published as an organisation.

    The manager never offers one, so this proves the guard rather than a live
    path. Without it, a future caller could relabel a personal workspace and every
    organisation assertion above would still pass.
    """
    personal = {
        "id": "ws-personal", "workspace_id": "ws-personal",
        "workspace_type": "PERSONAL", "display_name": "My space",
        "lifecycle": "ACTIVE", "created_at": 1.0, "updated_at": 2.0,
    }
    with pytest.raises(NotAnOrganisation):
        organisation_from_workspace(personal)

    accepted = organisation_from_workspace({**personal, "workspace_type": ORGANISATION_CLASS})
    assert accepted[ENVELOPE_KEY]["type"] == "ORGANISATION"


# ---------------------------------------------------------------------------
# Discovery, isolation and authority
# ---------------------------------------------------------------------------


def test_the_list_is_the_callers_organisations_and_excludes_the_personal_workspace(lab):
    """A personal workspace is a workspace, not an organisation."""
    lab.act_as(OWNER)
    personal_module.WorkspaceManager().get_or_create(OWNER)
    acme = lab.create_organisation("Acme Media")
    other = lab.create_organisation("Second Organisation")

    listed = lab.organisations()

    assert {item["id"] for item in listed} == {acme["id"], other["id"]}
    assert all(item[ENVELOPE_KEY]["type"] == "ORGANISATION" for item in listed)
    # The personal workspace is still reachable where it belongs.
    personal = [item for item in lab.ok(lab.client.get(f"{PLATFORM}/me/workspaces"))["items"]
                if item["workspace_type"] == "PERSONAL"]
    assert personal, "the personal workspace disappeared from /me/workspaces"


def test_a_foreign_organisation_is_indistinguishable_from_an_absent_one(lab):
    """Tenant isolation: a non-member must not learn that the row exists."""
    lab.act_as(OWNER)
    acme = lab.create_organisation("Acme Media")
    lab.act_as("stranger-organisation-1")

    foreign = lab.client.get(f"{ORGANISATIONS}/{acme['id']}")
    absent = lab.client.get(f"{ORGANISATIONS}/does-not-exist")

    assert foreign.status_code == absent.status_code == 404

    def _answer(response) -> dict:
        # The correlation id is per-request by design; everything else must match.
        return {key: value for key, value in response.json()["error"].items()
                if key != "request_id"}

    assert _answer(foreign) == _answer(absent)
    assert _answer(foreign)["code"] == "WORKSPACE_NOT_FOUND"
    assert lab.organisations() == []


def test_a_member_reads_the_organisation_but_may_not_rename_it(lab):
    lab.act_as(OWNER)
    acme = lab.create_organisation("Acme Media")
    lab.admit(acme["id"], "member-organisation-1@example.com", role="MEMBER")

    read = lab.organisation(acme["id"])
    assert read["membership"]["role"] == "MEMBER"
    assert read["display_name"] == "Acme Media"

    response = lab.client.patch(
        f"{ORGANISATIONS}/{acme['id']}",
        json={"display_name": "Renamed by a member"},
        headers={"If-Match": str(read["version"])},
    )
    assert response.status_code == 403, response.text
    assert lab.organisation(acme["id"])["display_name"] == "Acme Media"


def test_an_administrator_may_rename_and_the_role_is_reported(lab):
    lab.act_as(OWNER)
    acme = lab.create_organisation("Acme Media")
    lab.admit(acme["id"], "admin-organisation-1@example.com", role="ADMIN")

    renamed = lab.rename(acme["id"], "Acme Media Group")

    assert renamed["display_name"] == "Acme Media Group"
    assert renamed["membership"]["role"] == "ADMIN"


def test_a_suspended_organisation_is_concealed_from_the_entity_surface(lab):
    """Suspension behaviour is inherited, not re-implemented."""
    lab.act_as(OWNER)
    acme = lab.create_organisation("Acme Media")
    lab.ok(lab.client.post(f"{WORKSPACES}/{acme['id']}/suspend"))

    assert lab.organisations() == []
    assert lab.client.get(f"{ORGANISATIONS}/{acme['id']}").status_code == 404


def test_every_organisation_operation_refuses_an_anonymous_caller(lab):
    lab.act_as(OWNER)
    acme = lab.create_organisation("Acme Media")
    lab.identities["current"] = None

    reads = [lab.anonymous.get(ORGANISATIONS),
             lab.anonymous.get(f"{ORGANISATIONS}/{acme['id']}")]
    write = lab.anonymous.patch(f"{ORGANISATIONS}/{acme['id']}",
                                json={"display_name": "x"}, headers={"If-Match": "1"})
    for response in (*reads, write):
        assert response.status_code == 401, response.text


def test_an_idempotent_rename_replays_rather_than_applying_twice(lab):
    lab.act_as(OWNER)
    acme = lab.create_organisation("Acme Media")
    version = lab.organisation(acme["id"])["version"]
    headers = {"If-Match": str(version), "Idempotency-Key": "org-rename-1"}

    first = lab.client.patch(f"{ORGANISATIONS}/{acme['id']}",
                             json={"display_name": "Acme Media Group"}, headers=headers)
    assert first.status_code == 200, first.text

    replay = lab.client.patch(f"{ORGANISATIONS}/{acme['id']}",
                              json={"display_name": "Acme Media Group"}, headers=headers)
    assert replay.status_code == 200, replay.text
    assert replay.headers.get("X-Idempotency-Replay") == "true"
    assert replay.json() == first.json()
    assert lab.organisation(acme["id"])["version"] == version + 1, (
        "the replayed rename was applied twice"
    )
