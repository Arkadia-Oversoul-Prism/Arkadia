"""The universal Production entity on ``/api/platform/v1``.

Directive section D.1 names ``Production`` among the universal entities, and both
read-only proof lists (sections D.2 and D.3) require "project and production
discovery" before an integration can be accepted. Two properties are therefore
asserted here and nowhere else in the suite:

* a production has a platform identity, a lifecycle and an optional parent
  project, and the universal row carries **no** product output data;
* the parent reference is **workspace-scoped**, so a production cannot be pointed
  at another tenant's project id, and completion is a recorded fact rather than a
  reversible toggle.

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
from solspire import platform_project_entity as projects_module
from solspire import platform_production_entity as productions_module
from solspire import workspace_manager as personal_module
from solspire.organisation_workspace_manager import OrganisationWorkspaceManager
from solspire.platform_product_registry import get_product_registry
from solspire.platform_workspace_router import router

PLATFORM = "/api/platform/v1"
WORKSPACES = f"{PLATFORM}/organisation-workspaces"
CONTRACT_VERSION = "1"

OWNER = "owner-production-1"
ADMIN = "admin-production-1"
MEMBER = "member-production-1"
GUEST = "guest-production-1"
FOREIGN = "foreign-production-1"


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

    def production(self, workspace_id: str, name: str = "Run 1", **extra) -> dict:
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/productions",
                             json={"display_name": name, **extra}),
            201,
        )["production"]

    def url(self, workspace_id: str, production_id: str, action: str = "") -> str:
        base = f"{WORKSPACES}/{workspace_id}/productions/{production_id}"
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

    workspaces = OrganisationWorkspaceManager()
    workspaces.ensure_schema()
    get_product_registry().ensure_schema()
    projects_module.PlatformProjectManager().ensure_schema()
    productions_module.PlatformProductionManager().ensure_schema()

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


def test_a_production_is_created_listed_and_read_with_the_contract_version(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])
    production = lab.production(workspace["id"], "Batch A", project_id=project["id"])

    assert production["entity_type"] == "PRODUCTION"
    assert production["workspace_id"] == workspace["id"]
    assert production["project_id"] == project["id"]
    assert production["lifecycle"] == "ACTIVE"
    assert production["created_by"] == OWNER
    assert production["version"] == 1
    assert production["source_product"] is None and production["external_ref"] is None

    listed = lab.ok(lab.client.get(f"{WORKSPACES}/{workspace['id']}/productions"))
    assert [item["id"] for item in listed["items"]] == [production["id"]]

    read = lab.ok(lab.client.get(lab.url(workspace["id"], production["id"])))
    assert read["production"] == production


def test_a_production_without_a_project_is_valid_and_lists_under_no_project(lab):
    """The parent is optional: a production can exist before its project does."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    production = lab.production(workspace["id"])
    assert production["project_id"] is None

    project = lab.project(workspace["id"])
    other = lab.production(workspace["id"], "Child", project_id=project["id"])

    scoped = lab.ok(lab.client.get(
        f"{WORKSPACES}/{workspace['id']}/productions", params={"project_id": project["id"]}
    ))
    assert [item["id"] for item in scoped["items"]] == [other["id"]]


def test_a_member_and_a_guest_read_but_cannot_create_a_production(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    production = lab.production(workspace["id"])

    for uid, role in ((MEMBER, "MEMBER"), (GUEST, "GUEST")):
        lab.act_as(OWNER)
        lab.admit(workspace["id"], uid, role)
        lab.act_as(uid)
        listed = lab.ok(lab.client.get(f"{WORKSPACES}/{workspace['id']}/productions"))
        assert listed["items"][0]["id"] == production["id"]
        assert lab.ok(lab.client.get(
            lab.url(workspace["id"], production["id"])))["production"]["id"] == production["id"]

        refused = lab.client.post(f"{WORKSPACES}/{workspace['id']}/productions",
                                  json={"display_name": "Nope"})
        assert refused.status_code == 403, refused.text
        assert _error_code(refused) == "WORKSPACE_FORBIDDEN"

    # An ADMIN may: the role check is the boundary, not the member/non-member split.
    lab.act_as(OWNER)
    lab.admit(workspace["id"], ADMIN, "ADMIN")
    lab.act_as(ADMIN)
    lab.production(workspace["id"], "Admin run")


def test_a_non_member_cannot_reach_any_production_path(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    production = lab.production(workspace["id"])

    lab.act_as(FOREIGN)
    for response in (
        lab.client.get(f"{WORKSPACES}/{workspace['id']}/productions"),
        lab.client.get(lab.url(workspace["id"], production["id"])),
        lab.client.post(f"{WORKSPACES}/{workspace['id']}/productions",
                        json={"display_name": "Intruder"}),
        lab.client.post(lab.url(workspace["id"], production["id"], "suspend")),
        lab.client.post(lab.url(workspace["id"], production["id"], "complete")),
        lab.client.post(lab.url(workspace["id"], production["id"], "archive")),
    ):
        assert response.status_code == 404, response.text
        assert _error_code(response) == "WORKSPACE_NOT_FOUND"


def test_another_workspaces_production_is_the_same_404_as_an_absent_one(lab):
    lab.act_as(OWNER)
    mine = lab.workspace("Mine")
    theirs = lab.workspace("Theirs")
    production = lab.production(mine["id"])

    absent = lab.client.get(lab.url(mine["id"], "does-not-exist"))
    cross = lab.client.get(lab.url(theirs["id"], production["id"]))
    assert cross.status_code == absent.status_code == 404
    assert _error_code(cross) == _error_code(absent) == "WORKSPACE_NOT_FOUND"


def test_a_suspended_workspace_fails_closed_for_production_paths(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    production = lab.production(workspace["id"])
    lab.ok(lab.client.post(f"{WORKSPACES}/{workspace['id']}/suspend"))

    for response in (
        lab.client.get(f"{WORKSPACES}/{workspace['id']}/productions"),
        lab.client.get(lab.url(workspace["id"], production["id"])),
        lab.client.post(lab.url(workspace["id"], production["id"], "suspend")),
    ):
        assert response.status_code == 404, response.text
        assert _error_code(response) == "WORKSPACE_NOT_FOUND"


# ---------------------------------------------------------------------------
# The parent project reference is workspace-scoped
# ---------------------------------------------------------------------------


def test_a_production_cannot_name_a_project_from_another_workspace(lab):
    lab.act_as(OWNER)
    mine = lab.workspace("Mine")
    theirs = lab.workspace("Theirs")
    foreign_project = lab.project(theirs["id"], "Not mine")

    refused = lab.client.post(f"{WORKSPACES}/{mine['id']}/productions",
                              json={"display_name": "Smuggled",
                                    "project_id": foreign_project["id"]})
    assert refused.status_code == 404, refused.text
    # The same code an absent project produces: the reference cannot be used to
    # probe whether another tenant's project id exists.
    assert _error_code(refused) == "WORKSPACE_NOT_FOUND"
    assert lab.ok(lab.client.get(
        f"{WORKSPACES}/{mine['id']}/productions"))["items"] == []


def test_an_archived_project_cannot_take_new_production(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])
    lab.ok(lab.client.post(f"{WORKSPACES}/{workspace['id']}/projects/{project['id']}/archive"))

    refused = lab.client.post(f"{WORKSPACES}/{workspace['id']}/productions",
                              json={"display_name": "Too late",
                                    "project_id": project["id"]})
    assert refused.status_code == 409, refused.text
    assert _error_code(refused) == "WORKSPACE_CONFLICT"


# ---------------------------------------------------------------------------
# Product projection: a declaration is not a dependency and not an entitlement
# ---------------------------------------------------------------------------


def test_a_product_projection_needs_a_registered_and_enabled_installation(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()

    unknown = lab.client.post(f"{WORKSPACES}/{workspace['id']}/productions",
                              json={"display_name": "X", "source_product": "nope-os",
                                    "external_ref": "ref-1"})
    assert unknown.status_code == 422, unknown.text
    assert _error_code(unknown) == "WORKSPACE_INVALID"

    not_installed = lab.client.post(f"{WORKSPACES}/{workspace['id']}/productions",
                                    json={"display_name": "X",
                                          "source_product": "church-media-os",
                                          "external_ref": "ref-1"})
    assert not_installed.status_code == 409, not_installed.text

    installation = lab.install(workspace["id"])
    projected = lab.production(workspace["id"], "Projected",
                               source_product="church-media-os", external_ref="ref-1")
    assert projected["source_product"] == "church-media-os"
    assert projected["external_ref"] == "ref-1"

    lab.ok(lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/product-installations/"
        f"{installation['id']}/suspend"))
    suspended = lab.client.post(f"{WORKSPACES}/{workspace['id']}/productions",
                                json={"display_name": "Y",
                                      "source_product": "church-media-os",
                                      "external_ref": "ref-2"})
    assert suspended.status_code == 409, suspended.text


def test_an_external_reference_without_a_product_is_refused(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    refused = lab.client.post(f"{WORKSPACES}/{workspace['id']}/productions",
                              json={"display_name": "Orphan", "external_ref": "ref-9"})
    assert refused.status_code == 422, refused.text
    assert _error_code(refused) == "WORKSPACE_INVALID"


def test_the_same_product_record_cannot_be_projected_twice(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    lab.install(workspace["id"])
    lab.production(workspace["id"], "First", source_product="church-media-os",
                   external_ref="dup-1")

    duplicate = lab.client.post(f"{WORKSPACES}/{workspace['id']}/productions",
                                json={"display_name": "Second",
                                      "source_product": "church-media-os",
                                      "external_ref": "dup-1"})
    assert duplicate.status_code == 409, duplicate.text
    assert _error_code(duplicate) == "WORKSPACE_CONFLICT"


# ---------------------------------------------------------------------------
# Completion is a recorded fact, not a reversible toggle
# ---------------------------------------------------------------------------


def test_completion_is_terminal_and_a_hold_cannot_be_bypassed(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    production = lab.production(workspace["id"])

    completed = lab.ok(lab.client.post(
        lab.url(workspace["id"], production["id"], "complete")))["production"]
    assert completed["lifecycle"] == "COMPLETED"

    again = lab.client.post(lab.url(workspace["id"], production["id"], "complete"))
    assert again.status_code == 409, again.text
    assert _error_code(again) == "WORKSPACE_CONFLICT"

    resumed = lab.client.post(lab.url(workspace["id"], production["id"], "resume"))
    assert resumed.status_code == 409, resumed.text

    archived = lab.ok(lab.client.post(
        lab.url(workspace["id"], production["id"], "archive")))["production"]
    assert archived["lifecycle"] == "ARCHIVED"

    for action in ("suspend", "resume", "complete", "archive"):
        refused = lab.client.post(lab.url(workspace["id"], production["id"], action))
        assert refused.status_code == 409, (action, refused.text)


def test_a_suspended_production_must_be_resumed_before_it_can_complete(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    production = lab.production(workspace["id"])

    lab.ok(lab.client.post(lab.url(workspace["id"], production["id"], "suspend")))
    blocked = lab.client.post(lab.url(workspace["id"], production["id"], "complete"))
    assert blocked.status_code == 409, blocked.text

    lab.ok(lab.client.post(lab.url(workspace["id"], production["id"], "resume")))
    lab.ok(lab.client.post(lab.url(workspace["id"], production["id"], "complete")))


def test_rename_is_version_guarded_and_closed_once_archived(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    production = lab.production(workspace["id"])

    renamed = lab.ok(lab.client.patch(
        lab.url(workspace["id"], production["id"]),
        json={"display_name": "Renamed"}, headers={"If-Match": "1"},
    ))["production"]
    assert renamed["display_name"] == "Renamed" and renamed["version"] == 2

    stale = lab.client.patch(lab.url(workspace["id"], production["id"]),
                             json={"display_name": "Stale"}, headers={"If-Match": "1"})
    assert stale.status_code == 409, stale.text
    assert _error_code(stale) == "WORKSPACE_CONFLICT"

    lab.ok(lab.client.post(lab.url(workspace["id"], production["id"], "archive")))
    archived = lab.client.patch(lab.url(workspace["id"], production["id"]),
                                json={"display_name": "Nope"},
                                headers={"If-Match": str(renamed["version"])})
    assert archived.status_code == 409, archived.text


# ---------------------------------------------------------------------------
# Audit, schema and the refusal surface
# ---------------------------------------------------------------------------


def test_every_mutation_records_an_audit_event_with_its_request_id(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    production = lab.production(workspace["id"], "Audited")
    lab.ok(lab.client.post(lab.url(workspace["id"], production["id"], "suspend"),
                           headers={"X-Request-Id": "req-prod-1"}))

    events = [event for event in lab.audit(workspace["id"])
              if event["target"] == production["id"]]
    assert [event["event_type"] for event in events] == [
        "PRODUCTION_CREATED", "PRODUCTION_SUSPENDED",
    ]
    assert all(event["actor"] == OWNER for event in events)
    assert events[1]["request_id"] == "req-prod-1"
    assert events[1]["details"] == {"from": "ACTIVE", "to": "SUSPENDED"}


def test_the_universal_row_carries_no_product_output_data(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    lab.production(workspace["id"])

    with lab.workspaces._db() as conn:
        columns = tuple(
            row["name"] for row in conn.execute(
                "PRAGMA table_info(platform_productions)"
            ).fetchall()
        )
    assert columns == productions_module._COLUMNS


def test_every_production_route_refuses_an_anonymous_caller(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    production = lab.production(workspace["id"])

    paths = [
        ("GET", f"{WORKSPACES}/{workspace['id']}/productions", None),
        ("POST", f"{WORKSPACES}/{workspace['id']}/productions", {"display_name": "X"}),
        ("GET", lab.url(workspace["id"], production["id"]), None),
        ("PATCH", lab.url(workspace["id"], production["id"]), {"display_name": "X"}),
    ]
    for action in ("suspend", "resume", "complete", "archive"):
        paths.append(("POST", lab.url(workspace["id"], production["id"], action), None))

    for method, path, body in paths:
        response = lab.anonymous.request(method, path, json=body,
                                         headers={"If-Match": "1"})
        assert response.status_code == 401, (method, path, response.text)


def test_a_smuggled_scope_field_is_refused_rather_than_ignored(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    other = lab.workspace("Other")

    refused = lab.client.post(f"{WORKSPACES}/{workspace['id']}/productions",
                              json={"display_name": "X", "workspace_id": other["id"]})
    assert refused.status_code == 422, refused.text

    refused_subject = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/productions",
        json={"display_name": "X", "created_by": FOREIGN},
    )
    assert refused_subject.status_code == 422, refused_subject.text
