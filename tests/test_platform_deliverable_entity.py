"""The universal Deliverable entity on ``/api/platform/v1``.

Directive section D.1 names ``Deliverable`` among the universal entities, and both
read-only proof lists require it before an integration can be accepted: section
D.2 item 8 reads "Approval and deliverable visibility" and section D.3 item 8
reads "Event and deliverable visibility". Three properties are therefore asserted
here and nowhere else in the suite:

* a deliverable has a platform identity, a lifecycle and a parent chain
  (project, optionally a production) that is **workspace-scoped**;
* acceptance is a decision by a subject **other than the submitter**, and it is
  not a reversible toggle;
* the universal row carries **no** product artifact data.

Every detector reads the live application - the route table, the durable schema,
the audit store - so a row that silently stops being true reddens this module
rather than being restated in prose.
"""
from __future__ import annotations

import json
import os

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from api.auth import require_auth
from solspire import organisation_workspace_manager as workspaces_module
from solspire import platform_deliverable_entity as deliverables_module
from solspire import platform_project_entity as projects_module
from solspire import platform_production_entity as productions_module
from solspire import workspace_manager as personal_module
from solspire.organisation_workspace_manager import OrganisationWorkspaceManager
from solspire.platform_product_registry import get_product_registry
from solspire.platform_workspace_router import router

PLATFORM = "/api/platform/v1"
WORKSPACES = f"{PLATFORM}/organisation-workspaces"
CONTRACT_VERSION = "1"

OWNER = "owner-deliverable-1"
ADMIN = "admin-deliverable-1"
MEMBER = "member-deliverable-1"
GUEST = "guest-deliverable-1"
FOREIGN = "foreign-deliverable-1"


def _error_code(response) -> str | None:
    """The refusal code, whichever envelope the composed app publishes it in."""
    body = response.json()
    for key in ("error", "detail"):
        value = body.get(key)
        if isinstance(value, dict) and value.get("code"):
            return value["code"]
    return None


class Lab:
    def __init__(self, client: TestClient, anonymous: TestClient,
                 workspaces: OrganisationWorkspaceManager, identities: dict):
        self.client = client
        self.anonymous = anonymous
        self.workspaces = workspaces
        self.identities = identities

    def act_as(self, uid: str) -> str:
        self.identities["current"] = {
            "uid": uid,
            "email": f"{uid}@example.com",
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

    def admit(self, workspace_id: str, uid: str, role: str = "MEMBER",
              inviter: str = OWNER) -> dict:
        self.act_as(inviter)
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

    def project(self, workspace_id: str, name: str = "Series") -> dict:
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/projects",
                             json={"display_name": name}),
            201,
        )["project"]

    def install(self, workspace_id: str, product_id: str = "church-media-os") -> dict:
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/product-installations",
                             json={"product_id": product_id}),
            201,
        )["installation"]

    def production(self, workspace_id: str, project_id: str,
                   name: str = "Run 1") -> dict:
        """Created through the manager: the HTTP surface is another pulse's move.

        ``Production`` has a manager and a guard but no routes on the tree this
        module was written against, so the parent row is made the way the entity
        itself makes one. Nothing here depends on a route that does not exist.
        """
        row = productions_module.PlatformProductionManager().create(
            workspace_id, OWNER, name, project_id=project_id
        )
        return row.to_dict()

    def deliverable(self, workspace_id: str, project_id: str,
                    name: str = "Series 1 master", **extra) -> dict:
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/deliverables",
                             json={"display_name": name, "project_id": project_id,
                                   **extra}),
            201,
        )["deliverable"]

    def url(self, workspace_id: str, deliverable_id: str, action: str = "") -> str:
        base = f"{WORKSPACES}/{workspace_id}/deliverables/{deliverable_id}"
        return f"{base}/{action}" if action else base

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
        monkeypatch.setattr(projects_module, "get_project_manager",
                            lambda: projects_module.PlatformProjectManager())
        monkeypatch.setattr(productions_module, "get_production_manager",
                            lambda: productions_module.PlatformProductionManager())
        monkeypatch.setattr(deliverables_module, "get_deliverable_manager",
                            lambda: deliverables_module.PlatformDeliverableManager())

    workspaces = OrganisationWorkspaceManager()
    workspaces.ensure_schema()
    get_product_registry().ensure_schema()
    projects_module.PlatformProjectManager().ensure_schema()
    productions_module.PlatformProductionManager().ensure_schema()
    deliverables_module.PlatformDeliverableManager().ensure_schema()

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
# Identity, lifecycle and the published contract
# ---------------------------------------------------------------------------


def test_a_deliverable_is_created_listed_and_read_with_the_contract_version(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])
    deliverable = lab.deliverable(workspace["id"], project["id"], "Episode 1 master")

    assert deliverable["entity_type"] == "DELIVERABLE"
    assert deliverable["workspace_id"] == workspace["id"]
    assert deliverable["project_id"] == project["id"]
    assert deliverable["production_id"] is None
    assert deliverable["lifecycle"] == "DRAFT"
    assert deliverable["created_by"] == OWNER
    assert deliverable["version"] == 1
    assert deliverable["submitted_by"] is None and deliverable["decided_by"] is None
    assert deliverable["source_product"] is None and deliverable["external_ref"] is None

    listed = lab.ok(lab.client.get(f"{WORKSPACES}/{workspace['id']}/deliverables"))
    assert [item["id"] for item in listed["items"]] == [deliverable["id"]]

    read = lab.ok(lab.client.get(lab.url(workspace["id"], deliverable["id"])))
    assert read["deliverable"] == deliverable


def test_the_list_can_be_narrowed_by_each_parent(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    first = lab.project(workspace["id"], "Series A")
    second = lab.project(workspace["id"], "Series B")
    run = lab.production(workspace["id"], first["id"], "Run 1")
    a = lab.deliverable(workspace["id"], first["id"], "A master",
                        production_id=run["id"])
    b = lab.deliverable(workspace["id"], second["id"], "B master")

    by_project = lab.ok(lab.client.get(
        f"{WORKSPACES}/{workspace['id']}/deliverables",
        params={"project_id": first["id"]},
    ))["items"]
    assert [item["id"] for item in by_project] == [a["id"]]

    by_production = lab.ok(lab.client.get(
        f"{WORKSPACES}/{workspace['id']}/deliverables",
        params={"production_id": run["id"]},
    ))["items"]
    assert [item["id"] for item in by_production] == [a["id"]]
    assert b["id"] not in {item["id"] for item in by_production}


def test_a_deliverable_publishes_the_shared_entity_envelope(lab):
    from solspire.platform_entity_envelope import ENVELOPE_KEY, ENVELOPE_VERSION

    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])
    deliverable = lab.deliverable(workspace["id"], project["id"])

    body = deliverable[ENVELOPE_KEY]
    assert body["version"] == ENVELOPE_VERSION
    assert body["type"] == "DELIVERABLE"
    assert body["id"] == deliverable["id"]
    assert body["workspace_id"] == workspace["id"]
    assert body["lifecycle"] == "DRAFT"
    assert body["revision"] == 1 and body["revision_tracked"] is True
    assert body["provenance"]["created_by"] == OWNER
    assert body["provenance"]["source"] == "PLATFORM"
    assert body["provenance"]["visibility"] == "VISIBLE"


def test_a_product_owned_deliverable_declares_its_origin(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])
    lab.install(workspace["id"])
    deliverable = lab.deliverable(
        workspace["id"], project["id"], source_product="church-media-os",
        external_ref="mrc-deliverable-1",
    )
    assert deliverable["entity_envelope"]["provenance"]["source"] == "PRODUCT"
    assert deliverable["entity_envelope"]["provenance"]["external_ref"] == "mrc-deliverable-1"

    duplicate = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/deliverables",
        json={"display_name": "Same record", "project_id": project["id"],
              "source_product": "church-media-os", "external_ref": "mrc-deliverable-1"},
    )
    assert duplicate.status_code == 409


def test_the_universal_row_carries_no_product_artifact_data(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    with lab.workspaces._db() as conn:
        columns = {
            row["name"] for row in conn.execute(
                "PRAGMA table_info(platform_deliverables)"
            ).fetchall()
        }
    assert columns == set(deliverables_module._COLUMNS)


# ---------------------------------------------------------------------------
# The parent chain is workspace-scoped and internally consistent
# ---------------------------------------------------------------------------


def test_a_deliverable_cannot_name_a_project_from_another_workspace(lab):
    lab.act_as(OWNER)
    mine = lab.workspace("Mine")
    theirs = lab.workspace("Theirs")
    foreign_project = lab.project(theirs["id"], "Not yours")

    response = lab.client.post(
        f"{WORKSPACES}/{mine['id']}/deliverables",
        json={"display_name": "Smuggled", "project_id": foreign_project["id"]},
    )
    assert response.status_code == 404, response.text
    assert _error_code(response) == "WORKSPACE_NOT_FOUND"

    # The same 404 an absent project gets, so the reference cannot be used to
    # probe for another tenant's project ids.
    absent = lab.client.post(
        f"{WORKSPACES}/{mine['id']}/deliverables",
        json={"display_name": "Absent", "project_id": "00000000-0000-0000-0000-000000000000"},
    )
    assert absent.status_code == 404
    assert _error_code(absent) == _error_code(response)


def test_a_production_from_another_workspace_is_concealed(lab):
    lab.act_as(OWNER)
    mine = lab.workspace("Mine")
    theirs = lab.workspace("Theirs")
    their_project = lab.project(theirs["id"], "Not yours")
    their_run = lab.production(theirs["id"], their_project["id"])

    response = lab.client.post(
        f"{WORKSPACES}/{mine['id']}/deliverables",
        json={"display_name": "Smuggled", "project_id": their_project["id"],
              "production_id": their_run["id"]},
    )
    assert response.status_code == 404
    assert _error_code(response) == "WORKSPACE_NOT_FOUND"


def test_a_production_must_belong_to_the_deliverables_own_project(lab):
    """Both references must agree about what the artifact belongs to."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project_a = lab.project(workspace["id"], "Series A")
    project_b = lab.project(workspace["id"], "Series B")
    run_in_a = lab.production(workspace["id"], project_a["id"], "Run in A")

    response = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/deliverables",
        json={"display_name": "Mismatched", "project_id": project_b["id"],
              "production_id": run_in_a["id"]},
    )
    assert response.status_code == 409, response.text
    assert "different project" in response.text

    accepted = lab.deliverable(workspace["id"], project_a["id"],
                              production_id=run_in_a["id"])
    assert accepted["production_id"] == run_in_a["id"]


def test_an_archived_project_cannot_take_a_new_deliverable(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])
    lab.ok(lab.client.post(f"{WORKSPACES}/{workspace['id']}/projects/{project['id']}/archive"))

    response = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/deliverables",
        json={"display_name": "Late", "project_id": project["id"]},
    )
    assert response.status_code == 409, response.text
    assert "archived project" in response.text.lower()


def test_a_deliverable_must_name_the_project_it_is_output_for(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    response = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/deliverables",
        json={"display_name": "Orphan"},
    )
    assert response.status_code == 422, response.text


def test_a_smuggled_scope_or_decision_field_is_refused_rather_than_ignored(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])
    for smuggled in ({"lifecycle": "ACCEPTED"},
                     {"workspace_id": "someone-else"},
                     {"decided_by": MEMBER},
                     {"submitted_by": MEMBER}):
        response = lab.client.post(
            f"{WORKSPACES}/{workspace['id']}/deliverables",
            json={"display_name": "Smuggled", "project_id": project["id"],
                  **smuggled},
        )
        assert response.status_code == 422, (smuggled, response.text)


# ---------------------------------------------------------------------------
# Authorization: who may do what
# ---------------------------------------------------------------------------


def test_a_member_and_a_guest_read_but_cannot_create_a_deliverable(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])
    deliverable = lab.deliverable(workspace["id"], project["id"])
    lab.admit(workspace["id"], MEMBER, "MEMBER")
    lab.admit(workspace["id"], GUEST, "GUEST")

    for uid in (MEMBER, GUEST):
        lab.act_as(uid)
        listed = lab.ok(lab.client.get(f"{WORKSPACES}/{workspace['id']}/deliverables"))
        assert [item["id"] for item in listed["items"]] == [deliverable["id"]]
        lab.ok(lab.client.get(lab.url(workspace["id"], deliverable["id"])))

        refused = lab.client.post(
            f"{WORKSPACES}/{workspace['id']}/deliverables",
            json={"display_name": "Member output", "project_id": project["id"]},
        )
        assert refused.status_code == 403, (uid, refused.text)


def test_a_member_submits_and_an_admin_decides(lab):
    """The subject that hands the artifact over is not required to be an admin.

    Production work is done by MEMBERs, so submission is a member act and the
    decision that follows is the administrative one. That is the separation the
    acceptance rule depends on.
    """
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])
    deliverable = lab.deliverable(workspace["id"], project["id"])
    lab.admit(workspace["id"], MEMBER, "MEMBER")
    lab.admit(workspace["id"], ADMIN, "ADMIN")

    lab.act_as(MEMBER)
    submitted = lab.ok(lab.client.post(lab.url(workspace["id"], deliverable["id"], "submit")))["deliverable"]
    assert submitted["lifecycle"] == "SUBMITTED"
    assert submitted["submitted_by"] == MEMBER

    lab.act_as(ADMIN)
    accepted = lab.ok(lab.client.post(lab.url(workspace["id"], deliverable["id"], "accept")))["deliverable"]
    assert accepted["lifecycle"] == "ACCEPTED"
    assert accepted["decided_by"] == ADMIN


def test_a_submitter_cannot_accept_their_own_deliverable(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])
    deliverable = lab.deliverable(workspace["id"], project["id"])
    lab.ok(lab.client.post(lab.url(workspace["id"], deliverable["id"], "submit")))

    # OWNER is an administrator, so the refusal is about separation of duties and
    # not about the role.
    refused = lab.client.post(lab.url(workspace["id"], deliverable["id"], "accept"))
    assert refused.status_code == 409, refused.text
    assert "other than the one that submitted it" in refused.text

    read = lab.ok(lab.client.get(lab.url(workspace["id"], deliverable["id"])))
    assert read["deliverable"]["lifecycle"] == "SUBMITTED"


def test_a_guest_cannot_submit_or_decide(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])
    deliverable = lab.deliverable(workspace["id"], project["id"])
    lab.admit(workspace["id"], GUEST, "GUEST")

    lab.act_as(GUEST)
    assert lab.client.post(
        lab.url(workspace["id"], deliverable["id"], "submit")
    ).status_code == 403
    assert lab.client.post(
        lab.url(workspace["id"], deliverable["id"], "accept")
    ).status_code == 403
    assert lab.client.post(
        lab.url(workspace["id"], deliverable["id"], "supersede")
    ).status_code == 403


def test_every_deliverable_route_refuses_an_anonymous_caller(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])
    deliverable = lab.deliverable(workspace["id"], project["id"])
    wid, did = workspace["id"], deliverable["id"]
    base = f"{WORKSPACES}/{wid}/deliverables"

    calls = [
        ("get", base, None),
        ("post", base, {"display_name": "x", "project_id": project["id"]}),
        ("get", f"{base}/{did}", None),
        ("patch", f"{base}/{did}", {"display_name": "x"}),
        ("post", f"{base}/{did}/submit", None),
        ("post", f"{base}/{did}/accept", None),
        ("post", f"{base}/{did}/reject", None),
        ("post", f"{base}/{did}/supersede", None),
    ]
    for method, url, payload in calls:
        kwargs = {"json": payload} if payload is not None else {}
        if method == "patch":
            kwargs["headers"] = {"If-Match": "1"}
        response = getattr(lab.anonymous, method)(url, **kwargs)
        assert response.status_code == 401, (method, url, response.status_code)


# ---------------------------------------------------------------------------
# Acceptance is a recorded decision, and it is not a toggle
# ---------------------------------------------------------------------------


def test_a_deliverable_cannot_be_decided_before_it_is_submitted(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])
    deliverable = lab.deliverable(workspace["id"], project["id"])
    lab.admit(workspace["id"], ADMIN, "ADMIN")

    lab.act_as(ADMIN)
    for action in ("accept", "reject"):
        response = lab.client.post(lab.url(workspace["id"], deliverable["id"], action))
        assert response.status_code == 409, (action, response.text)
        assert "cannot be decided" in response.text


def test_an_accepted_deliverable_cannot_be_resubmitted(lab):
    """Acceptance is not a toggle: ``SUPERSEDED`` is its only exit."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])
    deliverable = lab.deliverable(workspace["id"], project["id"])
    lab.admit(workspace["id"], ADMIN, "ADMIN")

    lab.act_as(OWNER)
    lab.ok(lab.client.post(lab.url(workspace["id"], deliverable["id"], "submit")))
    lab.act_as(ADMIN)
    lab.ok(lab.client.post(lab.url(workspace["id"], deliverable["id"], "accept")))

    resubmit = lab.client.post(lab.url(workspace["id"], deliverable["id"], "submit"))
    assert resubmit.status_code == 409
    assert "cannot be submitted" in resubmit.text

    superseded = lab.ok(lab.client.post(
        lab.url(workspace["id"], deliverable["id"], "supersede")
    ))["deliverable"]
    assert superseded["lifecycle"] == "SUPERSEDED"

    # And a superseded deliverable is history: it cannot be revived.
    for action in ("submit", "accept", "reject", "supersede"):
        assert lab.client.post(
            lab.url(workspace["id"], deliverable["id"], action)
        ).status_code == 409, action


def test_supersede_is_only_reachable_from_accepted(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])
    deliverable = lab.deliverable(workspace["id"], project["id"])
    response = lab.client.post(lab.url(workspace["id"], deliverable["id"], "supersede"))
    assert response.status_code == 409
    assert "cannot be superseded" in response.text


def test_a_rejection_returns_the_deliverable_for_rework_and_is_not_inherited(lab):
    """A resubmission must earn its own decision, not present the withdrawn one."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])
    deliverable = lab.deliverable(workspace["id"], project["id"])
    lab.admit(workspace["id"], ADMIN, "ADMIN")

    lab.act_as(OWNER)
    lab.ok(lab.client.post(lab.url(workspace["id"], deliverable["id"], "submit")))
    lab.act_as(ADMIN)
    rejected = lab.ok(lab.client.post(
        lab.url(workspace["id"], deliverable["id"], "reject"),
        json={"decision_note": "colour grade is off"},
    ))["deliverable"]
    assert rejected["lifecycle"] == "DRAFT"
    assert rejected["decision_note"] == "colour grade is off"
    assert rejected["submitted_by"] is None and rejected["submitted_at"] is None

    resubmitted = lab.ok(lab.client.post(
        lab.url(workspace["id"], deliverable["id"], "submit")
    ))["deliverable"]
    assert resubmitted["lifecycle"] == "SUBMITTED"
    assert resubmitted["decided_by"] is None and resubmitted["decided_at"] is None
    assert resubmitted["decision_note"] is None

    lab.act_as(OWNER)
    accepted = lab.ok(lab.client.post(
        lab.url(workspace["id"], deliverable["id"], "accept")
    ))["deliverable"]
    assert accepted["lifecycle"] == "ACCEPTED"


def test_a_rename_is_refused_once_a_decision_fixes_the_text(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])
    deliverable = lab.deliverable(workspace["id"], project["id"], "Working title")
    wid, did = workspace["id"], deliverable["id"]

    renamed = lab.ok(lab.client.patch(
        lab.url(wid, did), json={"display_name": "Final title"},
        headers={"If-Match": "1"},
    ))["deliverable"]
    assert renamed["display_name"] == "Final title" and renamed["version"] == 2

    lab.ok(lab.client.post(lab.url(wid, did, "submit")))
    lab.admit(wid, ADMIN, "ADMIN")
    lab.act_as(ADMIN)
    lab.ok(lab.client.post(lab.url(wid, did, "accept")))

    refused = lab.client.patch(
        lab.url(wid, did), json={"display_name": "Rewritten history"},
        headers={"If-Match": "3"},
    )
    assert refused.status_code == 409, refused.text
    assert "cannot be renamed" in refused.text


def test_a_stale_if_match_is_a_conflict_not_a_lost_write(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])
    deliverable = lab.deliverable(workspace["id"], project["id"])
    stale = lab.client.patch(
        lab.url(workspace["id"], deliverable["id"]),
        json={"display_name": "Stale"},
        headers={"If-Match": "7"},
    )
    assert stale.status_code == 409, stale.text
    assert "version conflict" in stale.text.lower()


def test_every_transition_is_audited_with_its_actor_and_target(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])
    deliverable = lab.deliverable(workspace["id"], project["id"])
    lab.admit(workspace["id"], MEMBER, "MEMBER")
    lab.admit(workspace["id"], ADMIN, "ADMIN")

    lab.act_as(MEMBER)
    lab.ok(lab.client.post(lab.url(workspace["id"], deliverable["id"], "submit"),
                           headers={"x-request-id": "req-submit"}))
    lab.act_as(ADMIN)
    lab.ok(lab.client.post(lab.url(workspace["id"], deliverable["id"], "accept"),
                           headers={"x-request-id": "req-accept"}))
    lab.ok(lab.client.post(lab.url(workspace["id"], deliverable["id"], "supersede")))

    events = [row for row in lab.audit(workspace["id"])
              if row["target"] == deliverable["id"]]
    assert [row["event_type"] for row in events] == [
        "DELIVERABLE_CREATED", "DELIVERABLE_SUBMITTED", "DELIVERABLE_ACCEPTED",
        "DELIVERABLE_SUPERSEDED",
    ]
    assert [row["actor"] for row in events] == [OWNER, MEMBER, ADMIN, ADMIN]
    assert events[1]["request_id"] == "req-submit"
    assert events[2]["request_id"] == "req-accept"
    assert events[1]["details"] == {"from": "DRAFT", "to": "SUBMITTED"}
    assert events[2]["details"]["from"] == "SUBMITTED"
    assert events[2]["details"]["to"] == "ACCEPTED"


def test_an_unknown_deliverable_is_concealed_from_a_member_of_the_workspace(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    lab.admit(workspace["id"], MEMBER, "MEMBER")
    lab.act_as(MEMBER)
    response = lab.client.get(
        lab.url(workspace["id"], "00000000-0000-0000-0000-000000000000")
    )
    assert response.status_code == 404
    assert _error_code(response) == "WORKSPACE_NOT_FOUND"


def test_a_foreign_workspace_is_concealed_from_a_non_member(lab):
    lab.act_as(OWNER)
    mine = lab.workspace("Mine")
    theirs = lab.workspace("Theirs")
    their_project = lab.project(theirs["id"])
    theirs_deliverable = lab.deliverable(theirs["id"], their_project["id"])
    lab.admit(mine["id"], FOREIGN, "MEMBER")

    lab.act_as(FOREIGN)
    assert lab.client.get(
        f"{WORKSPACES}/{theirs['id']}/deliverables"
    ).status_code == 404
    assert lab.client.get(
        lab.url(theirs["id"], theirs_deliverable["id"])
    ).status_code == 404
