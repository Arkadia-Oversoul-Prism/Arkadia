"""The universal Resource entity on ``/api/platform/v1``.

Directive section D.1 names ``Resource`` among the universal entities and section
D.3 proof item 6 requires "asset and resource discovery". ``rhema-farm-os``'s
merged adapter already consumes it - ``discovery.ts`` reports every division as
``{ universal_entity: "Resource"; farm_record: FarmDivision }`` - so the proof
item had a consumer and no entity to discover.

A Resource is the *scope* entity: the container work and things are allocated
into. The properties asserted here and nowhere else in the suite are the ones
that make it a hierarchy rather than a renamed Asset:

* the parent is workspace-scoped, so a foreign scope is the same ``404`` as an
  absent one and the reference cannot probe for another tenant's ids;
* a scope may only be derived from, or moved under, a parent whose whole ancestor
  chain is ``ACTIVE``;
* ``reparent`` refuses a cycle and a depth beyond ``MAX_DEPTH``, because every
  consumer resolves a scope by walking its ancestors and a cycle there is a
  non-terminating read;
* closure is ordered leaves-first - ``retire`` refuses while a sub-scope is open,
  ``archive`` is reachable from ``RETIRED`` only and is terminal - so an archived
  row is never the parent of a live one;
* the universal row carries **no** product domain data.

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
from solspire import platform_asset_entity as assets_module
from solspire import platform_deliverable_entity as deliverables_module
from solspire import platform_project_entity as projects_module
from solspire import platform_production_entity as productions_module
from solspire import platform_resource_entity as resources_module
from solspire import workspace_manager as personal_module
from solspire.organisation_workspace_manager import OrganisationWorkspaceManager
from solspire.platform_entity_envelope import BOUND_TYPES, ENVELOPE_KEY, violations
from solspire.platform_product_registry import get_product_registry
from solspire.platform_resource_entity import (
    LIFECYCLES, MAX_DEPTH, RESOURCE_KINDS, PlatformResourceManager,
)
from solspire.platform_workspace_router import router

PLATFORM = "/api/platform/v1"
WORKSPACES = f"{PLATFORM}/organisation-workspaces"
CONTRACT_VERSION = "1"

OWNER = "owner-resource-1"
ADMIN = "admin-resource-1"
MEMBER = "member-resource-1"
GUEST = "guest-resource-1"
FOREIGN = "foreign-resource-1"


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

    def workspace(self, name: str = "Acme Farm") -> dict:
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

    def install(self, workspace_id: str, product_id: str = "rhema-farm-os") -> dict:
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/product-installations",
                             json={"product_id": product_id}),
            201,
        )["installation"]

    def resource(self, workspace_id: str, name: str = "Aquaculture",
                 kind: str = "DIVISION", **extra) -> dict:
        payload = {"display_name": name, "resource_kind": kind}
        payload.update(extra)
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/resources", json=payload),
            201,
        )["resource"]

    def url(self, workspace_id: str, resource_id: str, action: str = "") -> str:
        base = f"{WORKSPACES}/{workspace_id}/resources/{resource_id}"
        return f"{base}/{action}" if action else base

    def verb(self, workspace_id: str, resource_id: str, action: str,
             resource: dict, body: dict | None = None):
        return self.client.post(
            self.url(workspace_id, resource_id, action),
            json=body if body is not None else None,
            headers={"If-Match": str(resource["version"])},
        )

    def audit(self, workspace_id: str) -> list[dict]:
        with self.workspaces._db() as conn:
            rows = conn.execute(
                """SELECT event_type, actor_subject_ref, target_ref, details_json
                   FROM workspace_audit_events WHERE workspace_id=?
                   ORDER BY created_at, event_type""",
                (workspace_id,),
            ).fetchall()
        return [
            {"event_type": row["event_type"], "actor": row["actor_subject_ref"],
             "target": row["target_ref"], "details": json.loads(row["details_json"])}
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
        monkeypatch.setattr(assets_module, "get_asset_manager",
                            lambda: assets_module.PlatformAssetManager())
        monkeypatch.setattr(resources_module, "get_resource_manager",
                            lambda: resources_module.PlatformResourceManager())

    workspaces = OrganisationWorkspaceManager()
    workspaces.ensure_schema()
    get_product_registry().ensure_schema()
    projects_module.PlatformProjectManager().ensure_schema()
    productions_module.PlatformProductionManager().ensure_schema()
    deliverables_module.PlatformDeliverableManager().ensure_schema()
    assets_module.PlatformAssetManager().ensure_schema()
    resources_module.PlatformResourceManager().ensure_schema()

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
# Identity, category, hierarchy and the published contract
# ---------------------------------------------------------------------------


def test_a_resource_is_created_listed_and_read_with_the_contract_version(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    resource = lab.resource(workspace["id"], "Aquaculture")

    assert resource["entity_type"] == "RESOURCE"
    assert resource["workspace_id"] == workspace["id"]
    assert resource["parent_resource_id"] is None, "a scope may be top level"
    assert resource["resource_kind"] == "DIVISION"
    assert resource["lifecycle"] == "ACTIVE"
    assert resource["retired_by"] is None and resource["retirement_reason"] is None
    assert resource["created_by"] == OWNER
    assert resource["version"] == 1

    listed = lab.ok(lab.client.get(f"{WORKSPACES}/{workspace['id']}/resources"))
    assert [item["id"] for item in listed["items"]] == [resource["id"]]

    read = lab.ok(lab.client.get(lab.url(workspace["id"], resource["id"])))
    assert read["resource"] == resource


def test_the_category_vocabulary_is_closed_and_refuses_an_unknown_kind(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()

    refused = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/resources",
        json={"display_name": "Mystery", "resource_kind": "SPACESHIP"},
    )
    assert refused.status_code == 422, refused.text
    assert _error_code(refused) == "WORKSPACE_INVALID"

    for kind in RESOURCE_KINDS:
        created = lab.resource(workspace["id"], f"{kind} scope", kind=kind)
        assert created["resource_kind"] == kind


def test_the_list_can_be_narrowed_by_kind_lifecycle_parent_and_roots(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()

    farm = lab.resource(workspace["id"], "Farm", kind="SITE")
    aquaculture = lab.resource(workspace["id"], "Aquaculture", kind="DIVISION",
                               parent_resource_id=farm["id"])
    rabbitry = lab.resource(workspace["id"], "Rabbitry", kind="DIVISION",
                            parent_resource_id=farm["id"])
    lab.resource(workspace["id"], "Feed mill", kind="FACILITY")

    roots = lab.ok(lab.client.get(f"{WORKSPACES}/{workspace['id']}/resources",
                                  params={"roots_only": True}))["items"]
    assert {item["display_name"] for item in roots} == {"Farm", "Feed mill"}

    children = lab.ok(lab.client.get(
        f"{WORKSPACES}/{workspace['id']}/resources",
        params={"parent_resource_id": farm["id"]}))["items"]
    assert {item["id"] for item in children} == {aquaculture["id"], rabbitry["id"]}

    divisions = lab.ok(lab.client.get(
        f"{WORKSPACES}/{workspace['id']}/resources",
        params={"resource_kind": "DIVISION"}))["items"]
    assert {item["id"] for item in divisions} == {aquaculture["id"], rabbitry["id"]}

    lab.act_as(OWNER)
    suspended = lab.ok(lab.verb(workspace["id"], rabbitry["id"], "suspend",
                                rabbitry))["resource"]
    only_suspended = lab.ok(lab.client.get(
        f"{WORKSPACES}/{workspace['id']}/resources",
        params={"lifecycle": "SUSPENDED"}))["items"]
    assert [item["id"] for item in only_suspended] == [suspended["id"]]


def test_a_foreign_parent_is_concealed_rather_than_refused(lab):
    """Another tenant's scope must be the same 404 as an absent one."""
    lab.act_as(OWNER)
    home = lab.workspace("Home farm")
    elsewhere = lab.resource(home["id"], "Their division")
    other = lab.workspace("Other farm")
    lab.act_as(OWNER)

    hidden = lab.client.post(
        f"{WORKSPACES}/{other['id']}/resources",
        json={"display_name": "Derived", "resource_kind": "TEAM",
              "parent_resource_id": elsewhere["id"]},
    )
    assert hidden.status_code == 404, hidden.text

    absent = lab.client.post(
        f"{WORKSPACES}/{other['id']}/resources",
        json={"display_name": "Derived", "resource_kind": "TEAM",
              "parent_resource_id": "00000000-0000-0000-0000-000000000000"},
    )
    assert absent.status_code == 404, absent.text
    assert _error_code(hidden) == _error_code(absent) == "WORKSPACE_NOT_FOUND"
    assert hidden.json()["error"]["message"] == absent.json()["error"]["message"], (
        "a foreign scope must be indistinguishable from a missing one"
    )


def test_a_closed_scope_takes_no_sub_scope(lab):
    """A suspended or retired container cannot receive an allocation."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    parent = lab.resource(workspace["id"], "Farm", kind="SITE")
    child = lab.resource(workspace["id"], "Aquaculture", parent_resource_id=parent["id"])

    suspended = lab.ok(lab.verb(workspace["id"], parent["id"], "suspend", parent))["resource"]
    refused = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/resources",
        json={"display_name": "Fingerlings", "resource_kind": "POOL",
              "parent_resource_id": parent["id"]},
    )
    assert refused.status_code == 409, refused.text
    assert "cannot receive a sub-scope" in refused.text.lower()

    lab.ok(lab.verb(workspace["id"], parent["id"], "resume", suspended))
    allowed = lab.resource(workspace["id"], "Fingerlings", kind="POOL",
                           parent_resource_id=parent["id"])
    assert allowed["lifecycle"] == "ACTIVE"
    assert child["parent_resource_id"] == parent["id"]


def test_a_suspended_ancestor_closes_the_whole_chain(lab):
    """Opening a child under a suspended grandparent is still a refusal."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    root = lab.resource(workspace["id"], "Farm", kind="SITE")
    mid = lab.resource(workspace["id"], "Livestock", kind="DIVISION",
                       parent_resource_id=root["id"])
    leaf = lab.resource(workspace["id"], "Rabbitry", kind="POOL",
                        parent_resource_id=mid["id"])

    lab.ok(lab.verb(workspace["id"], root["id"], "suspend", root))
    refused = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/resources",
        json={"display_name": "Breeding pens", "resource_kind": "POOL",
              "parent_resource_id": leaf["id"]},
    )
    assert refused.status_code == 409, refused.text
    assert root["id"] in refused.text, (
        "the refusal must name the closed ancestor, not only the immediate parent"
    )


# ---------------------------------------------------------------------------
# The hierarchy: cycles, depth and moves
# ---------------------------------------------------------------------------


def test_reparent_refuses_a_cycle_and_names_the_reason(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    root = lab.resource(workspace["id"], "Farm", kind="SITE")
    mid = lab.resource(workspace["id"], "Livestock", kind="DIVISION",
                       parent_resource_id=root["id"])
    leaf = lab.resource(workspace["id"], "Rabbitry", kind="POOL",
                        parent_resource_id=mid["id"])

    refused = lab.client.post(
        lab.url(workspace["id"], root["id"], "parent"),
        json={"parent_resource_id": leaf["id"]},
        headers={"If-Match": str(root["version"])},
    )
    assert refused.status_code == 409, refused.text
    assert "cycle" in refused.text.lower()

    unchanged = lab.ok(lab.client.get(lab.url(workspace["id"], root["id"])))
    assert unchanged["resource"]["parent_resource_id"] is None


def test_a_resource_cannot_be_its_own_parent(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    resource = lab.resource(workspace["id"], "Farm", kind="SITE")

    refused = lab.client.post(
        lab.url(workspace["id"], resource["id"], "parent"),
        json={"parent_resource_id": resource["id"]},
        headers={"If-Match": str(resource["version"])},
    )
    assert refused.status_code == 409, refused.text
    assert "own parent" in refused.text.lower()


def test_a_scope_can_be_moved_and_lifted_to_the_top_level(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    first = lab.resource(workspace["id"], "Farm A", kind="SITE")
    second = lab.resource(workspace["id"], "Farm B", kind="SITE")
    child = lab.resource(workspace["id"], "Aquaculture", kind="DIVISION",
                         parent_resource_id=first["id"])

    moved = lab.ok(lab.client.post(
        lab.url(workspace["id"], child["id"], "parent"),
        json={"parent_resource_id": second["id"]},
        headers={"If-Match": str(child["version"])},
    ))["resource"]
    assert moved["parent_resource_id"] == second["id"]
    assert moved["version"] == child["version"] + 1

    lifted = lab.ok(lab.client.post(
        lab.url(workspace["id"], child["id"], "parent"),
        json={"parent_resource_id": None},
        headers={"If-Match": str(moved["version"])},
    ))["resource"]
    assert lifted["parent_resource_id"] is None, (
        "null is the explicit top-level value, not an omission"
    )
    roots = lab.ok(lab.client.get(f"{WORKSPACES}/{workspace['id']}/resources",
                                  params={"roots_only": True}))["items"]
    assert child["id"] in {item["id"] for item in roots}


def test_the_hierarchy_depth_is_bounded(lab):
    """A bound on nesting is a bound on the ancestor walk every read performs."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    parent_id = None
    chain = []
    for level in range(MAX_DEPTH):
        parent_id = lab.resource(
            workspace["id"], f"Level {level}", kind="OTHER",
            **({"parent_resource_id": parent_id} if parent_id else {}),
        )["id"]
        chain.append(parent_id)

    refused = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/resources",
        json={"display_name": "Too deep", "resource_kind": "OTHER",
              "parent_resource_id": chain[-1]},
    )
    assert refused.status_code == 409, refused.text
    assert str(MAX_DEPTH) in refused.text


# ---------------------------------------------------------------------------
# Lifecycle: ordered closure, reasons, terminal states
# ---------------------------------------------------------------------------


def test_retirement_requires_a_reason_and_the_reason_is_audited(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    resource = lab.resource(workspace["id"], "Old mill")

    refused = lab.client.post(
        lab.url(workspace["id"], resource["id"], "retire"),
        json={"retirement_reason": "   "},
        headers={"If-Match": str(resource["version"])},
    )
    assert refused.status_code == 422, refused.text
    assert _error_code(refused) == "WORKSPACE_INVALID"

    retired = lab.ok(lab.verb(workspace["id"], resource["id"], "retire", resource,
                              {"retirement_reason": "Roof failed inspection"}))["resource"]
    assert retired["lifecycle"] == "RETIRED"
    assert retired["retirement_reason"] == "Roof failed inspection"
    assert retired["retired_by"] == OWNER

    events = [event for event in lab.audit(workspace["id"])
              if event["event_type"] == "RESOURCE_RETIRED"]
    assert len(events) == 1, events
    assert events[0]["details"]["reason"] == "Roof failed inspection"


def test_retiring_refuses_while_a_sub_scope_is_open(lab):
    """Closure runs leaves-first; the refusal names what still holds it open."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    parent = lab.resource(workspace["id"], "Farm", kind="SITE")
    child = lab.resource(workspace["id"], "Aquaculture", kind="DIVISION",
                         parent_resource_id=parent["id"])

    refused = lab.client.post(
        lab.url(workspace["id"], parent["id"], "retire"),
        json={"retirement_reason": "Consolidating"},
        headers={"If-Match": str(parent["version"])},
    )
    assert refused.status_code == 409, refused.text
    assert child["id"] in refused.text

    retired_child = lab.ok(lab.verb(workspace["id"], child["id"], "retire", child,
                                    {"retirement_reason": "Division wound up"}))["resource"]
    assert retired_child["lifecycle"] == "RETIRED"

    retired_parent = lab.ok(lab.verb(workspace["id"], parent["id"], "retire", parent,
                                     {"retirement_reason": "Consolidating"}))["resource"]
    assert retired_parent["lifecycle"] == "RETIRED"


def test_archive_is_reachable_only_from_retired_and_is_terminal(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    resource = lab.resource(workspace["id"], "Decommissioned shed")

    premature = lab.verb(workspace["id"], resource["id"], "archive", resource)
    assert premature.status_code == 409, premature.text
    assert "retire it first" in premature.text.lower()

    retired = lab.ok(lab.verb(workspace["id"], resource["id"], "retire", resource,
                              {"retirement_reason": "Removed"}))["resource"]
    archived = lab.ok(lab.verb(workspace["id"], resource["id"], "archive",
                               retired))["resource"]
    assert archived["lifecycle"] == "ARCHIVED"

    for action in ("suspend", "resume", "archive"):
        again = lab.verb(workspace["id"], resource["id"], action, archived)
        assert again.status_code == 409, (action, again.text)

    rename = lab.client.patch(
        lab.url(workspace["id"], resource["id"]),
        json={"display_name": "Renamed"},
        headers={"If-Match": str(archived["version"])},
    )
    assert rename.status_code == 409, rename.text

    moved = lab.client.post(
        lab.url(workspace["id"], resource["id"], "parent"),
        json={"parent_resource_id": None},
        headers={"If-Match": str(archived["version"])},
    )
    assert moved.status_code == 409, moved.text


def test_archiving_refuses_while_a_sub_scope_is_not_archived(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    parent = lab.resource(workspace["id"], "Farm", kind="SITE")
    child = lab.resource(workspace["id"], "Aquaculture", kind="DIVISION",
                         parent_resource_id=parent["id"])

    retired_child = lab.ok(lab.verb(workspace["id"], child["id"], "retire", child,
                                    {"retirement_reason": "Wound up"}))["resource"]
    retired_parent = lab.ok(lab.verb(workspace["id"], parent["id"], "retire", parent,
                                     {"retirement_reason": "Consolidating"}))["resource"]

    refused = lab.verb(workspace["id"], parent["id"], "archive", retired_parent)
    assert refused.status_code == 409, refused.text
    assert retired_child["id"] in refused.text

    lab.ok(lab.verb(workspace["id"], child["id"], "archive", retired_child))
    archived = lab.ok(lab.verb(workspace["id"], parent["id"], "archive",
                               retired_parent))["resource"]
    assert archived["lifecycle"] == "ARCHIVED"


def test_each_transition_refuses_an_origin_it_did_not_declare(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    resource = lab.resource(workspace["id"], "Generator bay")

    # ACTIVE cannot "resume"; it is already open.
    refused = lab.verb(workspace["id"], resource["id"], "resume", resource)
    assert refused.status_code == 409, refused.text

    suspended = lab.ok(lab.verb(workspace["id"], resource["id"], "suspend",
                                resource))["resource"]
    again = lab.verb(workspace["id"], resource["id"], "suspend", suspended)
    assert again.status_code == 409, again.text

    resumed = lab.ok(lab.verb(workspace["id"], resource["id"], "resume",
                              suspended))["resource"]
    assert resumed["lifecycle"] == "ACTIVE"


def test_a_scope_cannot_reopen_under_a_closed_ancestor(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    root = lab.resource(workspace["id"], "Farm", kind="SITE")
    child = lab.resource(workspace["id"], "Aquaculture", kind="DIVISION",
                         parent_resource_id=root["id"])

    suspended_root = lab.ok(lab.verb(workspace["id"], root["id"], "suspend",
                                     root))["resource"]
    suspended_child = lab.ok(lab.verb(workspace["id"], child["id"], "suspend",
                                      child))["resource"]
    refused = lab.verb(workspace["id"], child["id"], "resume", suspended_child)
    assert refused.status_code == 409, refused.text
    assert root["id"] in refused.text

    reopened = lab.ok(lab.verb(workspace["id"], root["id"], "resume",
                               suspended_root))["resource"]
    assert reopened["lifecycle"] == "ACTIVE"
    lab.ok(lab.verb(workspace["id"], child["id"], "resume", suspended_child))


def test_the_lifecycle_vocabulary_is_the_one_this_entity_publishes(lab):
    assert LIFECYCLES == ("ACTIVE", "SUSPENDED", "RETIRED", "ARCHIVED")
    refused = lab.client.post(f"{WORKSPACES}/missing/resources",
                              json={"display_name": "x", "resource_kind": "SITE",
                                    "lifecycle": "ACTIVE"})
    assert refused.status_code in (401, 422), refused.text


def test_a_stale_if_match_is_a_conflict_not_a_lost_write(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    resource = lab.resource(workspace["id"], "Conveyor deck")

    first = lab.ok(lab.verb(workspace["id"], resource["id"], "suspend", resource))
    stale = lab.verb(workspace["id"], resource["id"], "resume", resource)
    assert stale.status_code == 409, stale.text
    assert "version conflict" in stale.text.lower()
    assert first["resource"]["version"] == 2


# ---------------------------------------------------------------------------
# Authorization, isolation and the universal boundary
# ---------------------------------------------------------------------------


def test_every_resource_route_refuses_an_anonymous_caller(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    resource = lab.resource(workspace["id"], "Anonymous probe")

    reads = [
        f"{WORKSPACES}/{workspace['id']}/resources",
        lab.url(workspace["id"], resource["id"]),
    ]
    for url in reads:
        assert lab.anonymous.get(url).status_code == 401, url

    writes = [
        ("post", f"{WORKSPACES}/{workspace['id']}/resources"),
        ("patch", lab.url(workspace["id"], resource["id"])),
        ("post", lab.url(workspace["id"], resource["id"], "parent")),
        ("post", lab.url(workspace["id"], resource["id"], "suspend")),
        ("post", lab.url(workspace["id"], resource["id"], "resume")),
        ("post", lab.url(workspace["id"], resource["id"], "retire")),
        ("post", lab.url(workspace["id"], resource["id"], "archive")),
    ]
    for method, url in writes:
        response = getattr(lab.anonymous, method)(
            url, json={}, headers={"If-Match": "1"}
        )
        assert response.status_code == 401, (url, response.text)


def test_a_guest_reads_the_hierarchy_but_cannot_change_it(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    resource = lab.resource(workspace["id"], "Readable scope")
    lab.admit(workspace["id"], GUEST, role="GUEST")

    lab.act_as(GUEST)
    listed = lab.ok(lab.client.get(f"{WORKSPACES}/{workspace['id']}/resources"))
    assert [item["id"] for item in listed["items"]] == [resource["id"]]

    refused = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/resources",
        json={"display_name": "Guest scope", "resource_kind": "TEAM"},
    )
    assert refused.status_code == 403, refused.text


def test_a_member_cannot_declare_or_close_a_scope(lab):
    """Declaring a container and closing one are administrative acts."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    resource = lab.resource(workspace["id"], "Member-probed scope")
    lab.admit(workspace["id"], MEMBER)

    lab.act_as(MEMBER)
    assert lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/resources",
        json={"display_name": "Member scope", "resource_kind": "TEAM"},
    ).status_code == 403
    assert lab.verb(workspace["id"], resource["id"], "suspend",
                    resource).status_code == 403
    assert lab.client.post(
        lab.url(workspace["id"], resource["id"], "retire"),
        json={"retirement_reason": "Member attempt"},
        headers={"If-Match": str(resource["version"])},
    ).status_code == 403


def test_an_admin_can_mutate_the_hierarchy_and_is_audited_as_itself(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    lab.admit(workspace["id"], ADMIN, role="ADMIN")

    lab.act_as(ADMIN)
    resource = lab.resource(workspace["id"], "Admin scope")
    assert resource["created_by"] == ADMIN

    creation = [event for event in lab.audit(workspace["id"])
                if event["event_type"] == "RESOURCE_CREATED"]
    assert [event["actor"] for event in creation] == [ADMIN]


def test_a_foreign_workspace_scope_is_concealed_from_every_read(lab):
    lab.act_as(OWNER)
    home = lab.workspace("Home farm")
    resource = lab.resource(home["id"], "Private division")
    other = lab.workspace("Other farm")

    lab.act_as(OWNER)
    assert lab.client.get(lab.url(other["id"], resource["id"])).status_code == 404
    listed = lab.ok(lab.client.get(f"{WORKSPACES}/{other['id']}/resources"))
    assert listed["items"] == []
    assert lab.verb(other["id"], resource["id"], "suspend",
                    resource).status_code == 404


def test_the_universal_row_carries_no_product_domain_data(lab):
    """``_COLUMNS`` is asserted against the live table, not against itself."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    lab.resource(workspace["id"], "Column probe")

    with PlatformResourceManager()._db() as conn:
        columns = tuple(
            row["name"] for row in conn.execute(
                "PRAGMA table_info(platform_resources)").fetchall()
        )
    assert columns == resources_module._COLUMNS, (
        "the universal resource row gained or lost a column: a division code, an "
        "acreage or a head count belongs to the product, not to the platform"
    )


def test_the_resource_publishes_the_shared_envelope_and_the_type_is_bound(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    resource = lab.resource(workspace["id"], "Envelope probe")

    assert "RESOURCE" in BOUND_TYPES, (
        "the type must be declared bound, or the capability matrix reports a gap "
        "the platform has already closed"
    )
    assert ENVELOPE_KEY in resource, "the resource publishes no envelope"
    body = resource[ENVELOPE_KEY]
    assert violations(body) == [], violations(body)
    assert body["type"] == "RESOURCE"
    assert body["id"] == resource["id"]
    assert body["workspace_id"] == workspace["id"]
    assert body["lifecycle"] == "ACTIVE"
    assert body["provenance"]["source"] == "PLATFORM"


def test_a_declared_product_projection_reports_product_provenance(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    lab.install(workspace["id"], "rhema-farm-os")
    resource = lab.resource(workspace["id"], "Projected division",
                            kind="DIVISION",
                            source_product="rhema-farm-os",
                            external_ref="farm-division-3")

    body = resource[ENVELOPE_KEY]
    assert body["provenance"]["source"] == "PRODUCT"
    assert body["provenance"]["external_ref"] == "farm-division-3"

    duplicate = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/resources",
        json={"display_name": "Second projection", "resource_kind": "DIVISION",
              "source_product": "rhema-farm-os",
              "external_ref": "farm-division-3"},
    )
    assert duplicate.status_code == 409, duplicate.text


def test_an_external_reference_without_a_product_is_refused(lab):
    """The platform does not invent the owner of a product record."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    refused = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/resources",
        json={"display_name": "Orphan", "resource_kind": "SITE",
              "external_ref": "no-product-owns-this"},
    )
    assert refused.status_code == 422, refused.text
    assert _error_code(refused) == "WORKSPACE_INVALID"


def test_an_unregistered_product_cannot_project_a_scope(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    unknown = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/resources",
        json={"display_name": "Unknown owner", "resource_kind": "SITE",
              "source_product": "not-a-product", "external_ref": "x-1"},
    )
    assert unknown.status_code == 422, unknown.text

    not_installed = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/resources",
        json={"display_name": "Not installed", "resource_kind": "SITE",
              "source_product": "rhema-farm-os", "external_ref": "x-2"},
    )
    assert not_installed.status_code == 409, not_installed.text
