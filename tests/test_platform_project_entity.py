"""The universal Project entity on ``/api/platform/v1``.

Directive section D requires a platform project entity and directive section E
requires that product domain records stay product-owned. Both halves are asserted
here: a project has a platform identity and lifecycle, and the universal row
carries no product payload at all.

Every detector below reads the live application - the route table, the durable
schema, the audit store - so a row that silently stops being true reddens this
module rather than being restated in prose.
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
from solspire import workspace_manager as personal_module
from solspire.organisation_workspace_manager import OrganisationWorkspaceManager
from solspire.platform_product_registry import get_product_registry
from solspire.platform_workspace_router import router

PLATFORM = "/api/platform/v1"
WORKSPACES = f"{PLATFORM}/organisation-workspaces"
CONTRACT_VERSION = "1"

OWNER = "owner-project-1"
ADMIN = "admin-project-1"
MEMBER = "member-project-1"
GUEST = "guest-project-1"
FOREIGN = "foreign-project-1"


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

    def project(self, workspace_id: str, name: str = "Series", **extra) -> dict:
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/projects",
                             json={"display_name": name, **extra}),
            201,
        )["project"]

    def install(self, workspace_id: str, product_id: str = "church-media-os") -> dict:
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/product-installations",
                             json={"product_id": product_id}),
            201,
        )["installation"]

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

    workspaces = OrganisationWorkspaceManager()
    workspaces.ensure_schema()
    get_product_registry().ensure_schema()
    projects_module.PlatformProjectManager().ensure_schema()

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


def test_a_project_is_created_listed_and_read_with_the_contract_version(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"], "Easter Series")

    assert project["entity_type"] == "PROJECT"
    assert project["workspace_id"] == workspace["id"]
    assert project["lifecycle"] == "ACTIVE"
    assert project["created_by"] == OWNER
    assert project["source_product"] is None and project["external_ref"] is None

    listed = lab.ok(lab.client.get(f"{WORKSPACES}/{workspace['id']}/projects"))
    assert [item["id"] for item in listed["items"]] == [project["id"]]

    read = lab.ok(lab.client.get(
        f"{WORKSPACES}/{workspace['id']}/projects/{project['id']}"))["project"]
    assert read == project


def test_a_member_and_a_guest_read_but_cannot_create_a_project(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])

    for uid, role in ((MEMBER, "MEMBER"), (GUEST, "GUEST")):
        lab.act_as(OWNER)
        lab.admit(workspace["id"], uid, role)
        assert lab.ok(lab.client.get(
            f"{WORKSPACES}/{workspace['id']}/projects"))["items"][0]["id"] == project["id"]
        refused = lab.client.post(f"{WORKSPACES}/{workspace['id']}/projects",
                                 json={"display_name": "Nope"})
        assert refused.status_code == 403, refused.text
        assert _error_code(refused) == "WORKSPACE_FORBIDDEN"

    # An ADMIN may: the role check is the boundary, not the member/non-member split.
    lab.act_as(OWNER)
    lab.admit(workspace["id"], ADMIN, "ADMIN")
    lab.act_as(ADMIN)
    created = lab.ok(lab.client.post(f"{WORKSPACES}/{workspace['id']}/projects",
                                     json={"display_name": "Admin project"}), 201)
    assert created["project"]["created_by"] == ADMIN


def test_a_foreign_project_is_indistinguishable_from_an_absent_one(lab):
    lab.act_as(OWNER)
    home = lab.workspace("Home")
    other = lab.workspace("Other")
    foreign_project = lab.project(other["id"], "Not yours")

    lab.admit(home["id"], MEMBER, "MEMBER")
    lab.act_as(MEMBER)

    foreign = lab.client.get(
        f"{WORKSPACES}/{home['id']}/projects/{foreign_project['id']}")
    absent = lab.client.get(f"{WORKSPACES}/{home['id']}/projects/does-not-exist")
    assert foreign.status_code == absent.status_code == 404
    foreign_error = foreign.json()["error"]
    absent_error = absent.json()["error"]
    assert (foreign_error["code"], foreign_error["message"]) == \
        (absent_error["code"], absent_error["message"]), (
        "a project that exists elsewhere must not be distinguishable from one that "
        "does not exist"
    )

    # The same project id read under the workspace that owns it still resolves, so
    # the 404 above is concealment rather than a broken lookup.
    lab.act_as(OWNER)
    assert lab.ok(lab.client.get(
        f"{WORKSPACES}/{other['id']}/projects/{foreign_project['id']}"))["project"]["id"] \
        == foreign_project["id"]

    # A non-member of the owning workspace is concealed by the workspace rule.
    lab.act_as(FOREIGN)
    assert lab.client.get(f"{WORKSPACES}/{other['id']}/projects").status_code == 404


def test_a_suspended_workspace_conceals_its_projects_until_restored(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])

    assert lab.client.post(f"{WORKSPACES}/{workspace['id']}/suspend").status_code == 200
    hidden = lab.client.get(f"{WORKSPACES}/{workspace['id']}/projects/{project['id']}")
    assert hidden.status_code == 404, hidden.text
    assert _error_code(hidden) == "WORKSPACE_NOT_FOUND"
    assert lab.client.get(f"{WORKSPACES}/{workspace['id']}/projects").status_code == 404

    assert lab.client.post(f"{WORKSPACES}/{workspace['id']}/restore").status_code == 200
    assert lab.ok(lab.client.get(
        f"{WORKSPACES}/{workspace['id']}/projects"))["items"][0]["id"] == project["id"]


def test_a_suspended_project_stays_readable_because_members_restore_it(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])

    suspended = lab.ok(lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/projects/{project['id']}/suspend"))["project"]
    assert suspended["lifecycle"] == "SUSPENDED"
    assert lab.ok(lab.client.get(
        f"{WORKSPACES}/{workspace['id']}/projects/{project['id']}"))["project"]["lifecycle"] \
        == "SUSPENDED"

    restored = lab.ok(lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/projects/{project['id']}/restore"))["project"]
    assert restored["lifecycle"] == "ACTIVE"


def test_a_lifecycle_transition_outside_the_table_is_a_conflict(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])
    base = f"{WORKSPACES}/{workspace['id']}/projects/{project['id']}"

    assert lab.client.post(f"{base}/restore").status_code == 409, "ACTIVE is not restorable"
    assert lab.ok(lab.client.post(f"{base}/suspend"))["project"]["lifecycle"] == "SUSPENDED"
    assert lab.client.post(f"{base}/suspend").status_code == 409, "already suspended"

    assert lab.ok(lab.client.post(f"{base}/archive"))["project"]["lifecycle"] == "ARCHIVED"
    assert lab.client.post(f"{base}/restore").status_code == 409, "ARCHIVED is terminal"
    assert lab.client.post(f"{base}/suspend").status_code == 409
    renamed = lab.client.patch(base, json={"display_name": "Later"}, headers={"If-Match": "1"})
    assert renamed.status_code == 409, renamed.text


def test_renaming_requires_the_current_version(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])
    base = f"{WORKSPACES}/{workspace['id']}/projects/{project['id']}"

    missing = lab.client.patch(base, json={"display_name": "No header"})
    assert missing.status_code == 422, "If-Match is required, not optional"
    assert _error_code(missing) == "VALIDATION_FAILED"

    stale = lab.client.patch(base, json={"display_name": "Stale"},
                             headers={"If-Match": "99"})
    assert stale.status_code == 409
    assert _error_code(stale) == "WORKSPACE_CONFLICT"

    renamed = lab.ok(lab.client.patch(base, json={"display_name": "Renamed"},
                                      headers={"If-Match": "1"}))["project"]
    assert renamed["display_name"] == "Renamed"
    assert renamed["version"] == 2


# ---------------------------------------------------------------------------
# Audit, provenance and the entity boundary
# ---------------------------------------------------------------------------


def test_every_project_mutation_is_audited_with_actor_target_and_request_id(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"], request_id=None)
    base = f"{WORKSPACES}/{workspace['id']}/projects/{project['id']}"

    lab.ok(lab.client.patch(base, json={"display_name": "Two"},
                            headers={"If-Match": "1", "x-request-id": "REQ-project-rename"}))
    lab.ok(lab.client.post(f"{base}/suspend", headers={"x-request-id": "REQ-project-suspend"}))
    lab.ok(lab.client.post(f"{base}/restore", headers={"x-request-id": "REQ-project-restore"}))

    events = [event for event in lab.audit(workspace["id"])
              if event["event_type"].startswith("PROJECT_")]
    assert [event["event_type"] for event in events] == [
        "PROJECT_CREATED", "PROJECT_RENAMED", "PROJECT_SUSPENDED", "PROJECT_RESTORED",
    ]
    assert {event["actor"] for event in events} == {OWNER}
    assert {event["target"] for event in events} == {project["id"]}
    assert [event["request_id"] for event in events[1:]] == [
        "REQ-project-rename", "REQ-project-suspend", "REQ-project-restore",
    ]
    assert events[1]["details"] == {"from": "Series", "to": "Two"}


def test_a_refused_mutation_writes_no_audit_event(lab):
    """The audit trail must not claim an act that was refused."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])
    lab.admit(workspace["id"], MEMBER, "MEMBER")

    def project_events() -> list[dict]:
        return [event for event in lab.audit(workspace["id"])
                if event["event_type"].startswith("PROJECT_")]

    before = len(project_events())

    lab.act_as(MEMBER)
    assert lab.client.post(f"{WORKSPACES}/{workspace['id']}/projects",
                           json={"display_name": "Denied"}).status_code == 403
    assert lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/projects/{project['id']}/suspend").status_code == 403
    assert len(project_events()) == before, "a refused mutation appended an audit event"


def test_a_product_reference_needs_a_registered_product_installed_in_that_workspace(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    url = f"{WORKSPACES}/{workspace['id']}/projects"

    unknown = lab.client.post(url, json={"display_name": "X", "source_product": "not-a-product"})
    assert unknown.status_code == 422, unknown.text
    assert _error_code(unknown) == "WORKSPACE_INVALID"

    not_installed = lab.client.post(
        url, json={"display_name": "X", "source_product": "church-media-os"})
    assert not_installed.status_code == 409, not_installed.text

    lab.install(workspace["id"], "church-media-os")
    projected = lab.project(workspace["id"], "Service 12",
                            source_product="church-media-os", external_ref="svc_12")
    assert projected["source_product"] == "church-media-os"
    assert projected["external_ref"] == "svc_12"

    duplicate = lab.client.post(
        url, json={"display_name": "Service 12 again",
                   "source_product": "church-media-os", "external_ref": "svc_12"})
    assert duplicate.status_code == 409, "one product record projects once per workspace"

    orphan = lab.client.post(url, json={"display_name": "Y", "external_ref": "no-owner"})
    assert orphan.status_code == 422, (
        "an external reference without a product would invent the record's owner"
    )


def test_a_suspended_installation_blocks_a_new_projection(lab):
    """Registering a product is not entitlement, and a suspended one is not usable."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    installation = lab.install(workspace["id"])
    lab.ok(lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/product-installations/{installation['id']}/suspend"))

    refused = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/projects",
        json={"display_name": "Blocked", "source_product": "church-media-os"})
    assert refused.status_code == 409, refused.text
    assert _error_code(refused) == "WORKSPACE_CONFLICT"


def test_the_universal_entity_stores_no_product_domain_data(lab):
    """Directive section E: product records stay product-owned.

    The column set is asserted against the live table, so a later change cannot
    quietly start storing a brief, a media asset or a farm record here.
    """
    lab.act_as(OWNER)
    workspace = lab.workspace()
    lab.project(workspace["id"])

    with projects_module.get_project_manager()._db() as conn:
        columns = tuple(
            row["name"] for row in conn.execute(
                "PRAGMA table_info(platform_projects)").fetchall()
        )
    assert columns == projects_module._COLUMNS

    forbidden = {"brief", "media", "asset", "cost", "budget", "animal", "harvest",
                 "payload", "body", "metadata"}
    assert not (set(columns) & forbidden), (
        f"product domain data entered the universal entity: {set(columns) & forbidden}"
    )


def test_the_project_schema_is_additive_and_re_runnable(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])

    projects_module.PlatformProjectManager().ensure_schema()
    lab.act_as(OWNER)
    assert lab.ok(lab.client.get(
        f"{WORKSPACES}/{workspace['id']}/projects/{project['id']}"))["project"]["id"] \
        == project["id"]

    ddl = " ".join(projects_module._SCHEMA).upper()
    for destructive in ("DROP TABLE", "DROP COLUMN", "TRUNCATE", "DELETE FROM"):
        assert destructive not in ddl, f"the project schema contains {destructive}"


# ---------------------------------------------------------------------------
# Server-enforced authorization, derived from the live route table
# ---------------------------------------------------------------------------


def _project_operations() -> list[tuple[str, str]]:
    return [
        (method, route.path)
        for route in router.routes
        for method in sorted(getattr(route, "methods", ()))
        if "projects" in route.path
    ]


def test_every_project_route_is_published_and_refuses_an_anonymous_caller(lab):
    operations = _project_operations()
    assert len(operations) == 7, operations

    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])
    concrete = {
        "GET": f"{WORKSPACES}/{workspace['id']}/projects",
        "POST": f"{WORKSPACES}/{workspace['id']}/projects",
        "PATCH": f"{WORKSPACES}/{workspace['id']}/projects/{project['id']}",
    }
    for method, path in operations:
        url = (path.replace("{workspace_id}", workspace["id"])
                   .replace("{project_id}", project["id"]))
        assert url in (concrete["GET"], concrete["POST"], concrete["PATCH"]) or \
            url.startswith(f"{WORKSPACES}/{workspace['id']}/projects")
        response = lab.anonymous.request(method, url, json={"display_name": "x"})
        assert response.status_code == 401, f"{method} {path}: {response.status_code}"
        assert _error_code(response) == "IDENTITY_REQUIRED", response.text


def test_every_mutating_project_route_is_idempotency_wrapped():
    mutating = [
        (method, route.path)
        for route in router.routes
        for method in sorted(getattr(route, "methods", ()))
        if "projects" in route.path and method in {"POST", "PATCH", "PUT", "DELETE"}
    ]
    assert len(mutating) == 5, mutating
    unwrapped = [
        path for route in router.routes
        for method in sorted(getattr(route, "methods", ()))
        if "projects" in route.path and method in {"POST", "PATCH", "PUT", "DELETE"}
        for path in [route.path]
        if not getattr(route.endpoint, "__idempotent__", False)
    ]
    assert not unwrapped, f"mutating project routes missing @idempotent: {unwrapped}"
