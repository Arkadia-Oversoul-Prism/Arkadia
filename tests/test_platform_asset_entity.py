"""The universal Asset entity on ``/api/platform/v1``.

Directive section D.1 names ``Asset`` among the universal entities and section
D.3 proof item 6 requires "asset and resource discovery". ``rhema-farm-os``'s
merged adapter already consumes it (``port.ts`` declares ``readAssets``,
``discovery.ts`` projects each row as a universal ``Asset``), so the proof item
had a consumer and no entity to discover. Four properties are asserted here and
nowhere else in the suite:

* an asset has a platform identity, a closed category, an **optional** parent
  project that is workspace-scoped, and a custody field;
* custody is a membership question - a subject from another workspace is refused
  rather than stored as a reference a product would later resolve;
* retirement states a reason, restoring clears it, and ``ARCHIVED`` is terminal;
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
from solspire import workspace_manager as personal_module
from solspire.organisation_workspace_manager import OrganisationWorkspaceManager
from solspire.platform_asset_entity import (
    ASSET_KINDS, LIFECYCLES, PlatformAssetManager,
)
from solspire.platform_entity_envelope import BOUND_TYPES, ENVELOPE_KEY, violations
from solspire.platform_product_registry import get_product_registry
from solspire.platform_workspace_router import router

PLATFORM = "/api/platform/v1"
WORKSPACES = f"{PLATFORM}/organisation-workspaces"
CONTRACT_VERSION = "1"

OWNER = "owner-asset-1"
ADMIN = "admin-asset-1"
MEMBER = "member-asset-1"
GUEST = "guest-asset-1"
FOREIGN = "foreign-asset-1"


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

    def project(self, workspace_id: str, name: str = "Pen refurbishment") -> dict:
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/projects",
                             json={"display_name": name}),
            201,
        )["project"]

    def install(self, workspace_id: str, product_id: str = "rhema-farm-os") -> dict:
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/product-installations",
                             json={"product_id": product_id}),
            201,
        )["installation"]

    def asset(self, workspace_id: str, name: str = "Feed mill line 1",
              kind: str = "EQUIPMENT", **extra) -> dict:
        payload = {"display_name": name, "asset_kind": kind}
        payload.update(extra)
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/assets", json=payload),
            201,
        )["asset"]

    def url(self, workspace_id: str, asset_id: str, action: str = "") -> str:
        base = f"{WORKSPACES}/{workspace_id}/assets/{asset_id}"
        return f"{base}/{action}" if action else base

    def verb(self, workspace_id: str, asset_id: str, action: str,
             asset: dict, body: dict | None = None):
        return self.client.post(
            self.url(workspace_id, asset_id, action),
            json=body if body is not None else None,
            headers={"If-Match": str(asset["version"])},
        )

    def members(self, workspace_id: str) -> list[dict]:
        return self.ok(
            self.client.get(f"{WORKSPACES}/{workspace_id}/members"))["items"]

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

    workspaces = OrganisationWorkspaceManager()
    workspaces.ensure_schema()
    get_product_registry().ensure_schema()
    projects_module.PlatformProjectManager().ensure_schema()
    productions_module.PlatformProductionManager().ensure_schema()
    deliverables_module.PlatformDeliverableManager().ensure_schema()
    assets_module.PlatformAssetManager().ensure_schema()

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
# Identity, category, parent and the published contract
# ---------------------------------------------------------------------------


def test_an_asset_is_created_listed_and_read_with_the_contract_version(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    asset = lab.asset(workspace["id"], "Feed mill line 1")

    assert asset["entity_type"] == "ASSET"
    assert asset["workspace_id"] == workspace["id"]
    assert asset["project_id"] is None, "an asset may be workspace-level"
    assert asset["asset_kind"] == "EQUIPMENT"
    assert asset["lifecycle"] == "ACTIVE"
    assert asset["custodian"] is None and asset["custodian_assigned_at"] is None
    assert asset["retired_by"] is None and asset["retirement_reason"] is None
    assert asset["created_by"] == OWNER
    assert asset["version"] == 1

    listed = lab.ok(lab.client.get(f"{WORKSPACES}/{workspace['id']}/assets"))
    assert [item["id"] for item in listed["items"]] == [asset["id"]]

    read = lab.ok(lab.client.get(lab.url(workspace["id"], asset["id"])))
    assert read["asset"] == asset


def test_the_category_vocabulary_is_closed_and_refuses_an_unknown_kind(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()

    refused = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/assets",
        json={"display_name": "Mystery", "asset_kind": "SPACESHIP"},
    )
    assert refused.status_code == 422, refused.text
    assert _error_code(refused) == "WORKSPACE_INVALID"

    for kind in ASSET_KINDS:
        created = lab.asset(workspace["id"], f"{kind} record", kind=kind)
        assert created["asset_kind"] == kind


def test_the_list_can_be_narrowed_by_project_kind_lifecycle_and_custodian(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])
    lab.admit(workspace["id"], MEMBER)
    lab.act_as(OWNER)

    in_project = lab.asset(workspace["id"], "Brooder house", kind="FACILITY",
                           project_id=project["id"])
    lab.asset(workspace["id"], "Tractor", kind="VEHICLE")
    held = lab.asset(workspace["id"], "Cages", kind="EQUIPMENT",
                     custodian=MEMBER)

    def listed(**params) -> list[dict]:
        return lab.ok(lab.client.get(
            f"{WORKSPACES}/{workspace['id']}/assets", params=params))["items"]

    assert [item["id"] for item in listed(project_id=project["id"])] == [
        in_project["id"]
    ]
    assert [item["asset_kind"] for item in listed(asset_kind="VEHICLE")] == [
        "VEHICLE"
    ]
    assert [item["id"] for item in listed(custodian=MEMBER)] == [held["id"]]
    assert listed(lifecycle="RETIRED") == []
    assert len(listed()) == 3


def test_a_foreign_project_is_concealed_rather_than_refused(lab):
    """A project id from another workspace is the same 404 as an absent one."""
    lab.act_as(OWNER)
    mine = lab.workspace("Mine")
    theirs = lab.workspace("Theirs")
    foreign_project = lab.project(theirs["id"], "Their project")

    refused = lab.client.post(
        f"{WORKSPACES}/{mine['id']}/assets",
        json={"display_name": "Borrowed", "asset_kind": "EQUIPMENT",
              "project_id": foreign_project["id"]},
    )
    assert refused.status_code == 404, refused.text
    assert _error_code(refused) == "WORKSPACE_NOT_FOUND"


def test_an_archived_project_takes_no_new_assets(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])
    lab.ok(lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/projects/{project['id']}/archive",
        headers={"If-Match": str(project["version"])}), 200)

    refused = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/assets",
        json={"display_name": "Late", "asset_kind": "EQUIPMENT",
              "project_id": project["id"]},
    )
    assert refused.status_code == 409, refused.text
    assert _error_code(refused) == "WORKSPACE_CONFLICT"


# ---------------------------------------------------------------------------
# Custody is a membership question
# ---------------------------------------------------------------------------


def test_a_custodian_must_be_an_active_member_of_this_workspace(lab):
    """The check that keeps custody from becoming a cross-tenant reference."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    other = lab.workspace("Other")
    lab.admit(other["id"], FOREIGN)
    lab.act_as(OWNER)
    assert FOREIGN in {row["subject_ref"] for row in lab.members(other["id"])}
    assert FOREIGN not in {row["subject_ref"] for row in lab.members(workspace["id"])}

    refused = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/assets",
        json={"display_name": "Custody", "asset_kind": "EQUIPMENT",
              "custodian": FOREIGN},
    )
    assert refused.status_code == 409, refused.text
    assert _error_code(refused) == "WORKSPACE_CONFLICT"
    assert "active member" in refused.text


def test_custody_can_be_assigned_and_cleared_explicitly(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    lab.admit(workspace["id"], MEMBER)
    lab.act_as(OWNER)
    asset = lab.asset(workspace["id"], "Incubator")

    assigned = lab.ok(lab.verb(workspace["id"], asset["id"], "custodian",
                               asset, {"custodian": MEMBER}))
    assert assigned["asset"]["custodian"] == MEMBER
    assert assigned["asset"]["custodian_assigned_at"] is not None

    cleared = lab.ok(lab.verb(workspace["id"], asset["id"], "custodian",
                              assigned["asset"], {"custodian": None}))
    assert cleared["asset"]["custodian"] is None
    assert cleared["asset"]["custodian_assigned_at"] is None, (
        "the assignment stamp belongs to the assignment, so clearing it clears both"
    )

    events = [row["event_type"] for row in lab.audit(workspace["id"])]
    assert events.count("ASSET_CUSTODIAN_ASSIGNED") == 2


def test_a_removed_member_cannot_be_assigned_as_custodian(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    membership = lab.admit(workspace["id"], MEMBER)
    lab.act_as(OWNER)
    asset = lab.asset(workspace["id"], "Mill")

    lab.ok(lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/members/{membership['id']}/revoke"), 200)

    refused = lab.verb(workspace["id"], asset["id"], "custodian", asset,
                       {"custodian": MEMBER})
    assert refused.status_code == 409, refused.text
    assert "active member" in refused.text


# ---------------------------------------------------------------------------
# Lifecycle: retirement states a reason, restore clears it, archive is terminal
# ---------------------------------------------------------------------------


def test_retirement_requires_a_reason_and_the_reason_is_audited(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    asset = lab.asset(workspace["id"], "Layer house")

    blank = lab.verb(workspace["id"], asset["id"], "retire", asset,
                     {"retirement_reason": "   "})
    assert blank.status_code == 422, blank.text
    assert _error_code(blank) == "WORKSPACE_INVALID"

    retired = lab.ok(lab.verb(workspace["id"], asset["id"], "retire", asset,
                              {"retirement_reason": "Structural failure in the roof"}))
    assert retired["asset"]["lifecycle"] == "RETIRED"
    assert retired["asset"]["retired_by"] == OWNER
    assert retired["asset"]["retirement_reason"] == "Structural failure in the roof"

    recorded = [
        row for row in lab.audit(workspace["id"])
        if row["event_type"] == "ASSET_RETIRED"
    ]
    assert recorded and recorded[0]["details"]["reason"] == (
        "Structural failure in the roof"
    ), "the reason is the record, so it must reach the audit trail"


def test_restoring_clears_the_retirement_stamp_so_the_next_one_earns_its_own(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    asset = lab.asset(workspace["id"], "Borehole pump")

    retired = lab.ok(lab.verb(workspace["id"], asset["id"], "retire", asset,
                              {"retirement_reason": "Impeller seized"}))
    restored = lab.ok(lab.verb(workspace["id"], asset["id"], "restore",
                               retired["asset"]))
    assert restored["asset"]["lifecycle"] == "ACTIVE"
    assert restored["asset"]["retired_by"] is None
    assert restored["asset"]["retired_at"] is None
    assert restored["asset"]["retirement_reason"] is None

    again = lab.verb(workspace["id"], asset["id"], "retire", restored["asset"],
                     {"retirement_reason": ""})
    assert again.status_code == 422, again.text


def test_the_lifecycle_vocabulary_is_the_one_this_entity_publishes(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    asset = lab.asset(workspace["id"], "Lifecycle probe")
    assert asset["lifecycle"] in LIFECYCLES
    assert LIFECYCLES == ("ACTIVE", "MAINTENANCE", "RETIRED", "ARCHIVED")


def test_archive_is_terminal_and_refuses_every_verb(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    asset = lab.asset(workspace["id"], "Old mill")

    archived = lab.ok(lab.verb(workspace["id"], asset["id"], "archive", asset))
    assert archived["asset"]["lifecycle"] == "ARCHIVED"

    for action, body in (
        ("restore", None),
        ("maintenance", None),
        ("return-to-service", None),
        ("retire", {"retirement_reason": "still broken"}),
        ("custodian", {"custodian": None}),
    ):
        refused = lab.verb(workspace["id"], asset["id"], action,
                           archived["asset"], body)
        assert refused.status_code == 409, (action, refused.text)
        assert _error_code(refused) == "WORKSPACE_CONFLICT"

    renamed = lab.client.patch(
        lab.url(workspace["id"], asset["id"]),
        json={"display_name": "Renamed"},
        headers={"If-Match": str(archived["asset"]["version"])},
    )
    assert renamed.status_code == 409, renamed.text

    read = lab.ok(lab.client.get(lab.url(workspace["id"], asset["id"])))
    assert read["asset"]["lifecycle"] == "ARCHIVED", (
        "an archived asset is still readable: the record is the point"
    )


def test_each_transition_refuses_an_origin_it_did_not_declare(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    asset = lab.asset(workspace["id"], "Generator")

    # ACTIVE cannot "return to service"; it is already in service.
    refused = lab.verb(workspace["id"], asset["id"], "return-to-service", asset)
    assert refused.status_code == 409, refused.text

    in_service = lab.ok(lab.verb(workspace["id"], asset["id"], "maintenance", asset))
    assert in_service["asset"]["lifecycle"] == "MAINTENANCE"

    # A second maintenance request is a state the caller is already in.
    again = lab.verb(workspace["id"], asset["id"], "maintenance",
                     in_service["asset"])
    assert again.status_code == 409, again.text

    back = lab.ok(lab.verb(workspace["id"], asset["id"], "return-to-service",
                           in_service["asset"]))
    assert back["asset"]["lifecycle"] == "ACTIVE"


def test_a_stale_if_match_is_a_conflict_not_a_lost_write(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    asset = lab.asset(workspace["id"], "Conveyor")

    first = lab.ok(lab.verb(workspace["id"], asset["id"], "maintenance", asset))
    stale = lab.verb(workspace["id"], asset["id"], "return-to-service", asset)
    assert stale.status_code == 409, stale.text
    assert "version conflict" in stale.text.lower()
    assert first["asset"]["version"] == 2


# ---------------------------------------------------------------------------
# Authorization, isolation and the universal boundary
# ---------------------------------------------------------------------------


def test_every_asset_route_refuses_an_anonymous_caller(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    asset = lab.asset(workspace["id"], "Anonymous probe")

    reads = [
        f"{WORKSPACES}/{workspace['id']}/assets",
        lab.url(workspace["id"], asset["id"]),
    ]
    for url in reads:
        assert lab.anonymous.get(url).status_code == 401, url

    writes = [
        ("post", f"{WORKSPACES}/{workspace['id']}/assets"),
        ("patch", lab.url(workspace["id"], asset["id"])),
        ("post", lab.url(workspace["id"], asset["id"], "custodian")),
        ("post", lab.url(workspace["id"], asset["id"], "maintenance")),
        ("post", lab.url(workspace["id"], asset["id"], "return-to-service")),
        ("post", lab.url(workspace["id"], asset["id"], "retire")),
        ("post", lab.url(workspace["id"], asset["id"], "restore")),
        ("post", lab.url(workspace["id"], asset["id"], "archive")),
    ]
    for method, url in writes:
        response = getattr(lab.anonymous, method)(
            url, json={}, headers={"If-Match": "1"})
        assert response.status_code == 401, (url, response.text)


def test_a_guest_reads_the_inventory_but_cannot_change_it(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    asset = lab.asset(workspace["id"], "Guest-visible mill")
    lab.admit(workspace["id"], GUEST, role="GUEST")

    lab.act_as(GUEST)
    listed = lab.ok(lab.client.get(f"{WORKSPACES}/{workspace['id']}/assets"))
    assert [item["id"] for item in listed["items"]] == [asset["id"]]

    refused = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/assets",
        json={"display_name": "Guest asset", "asset_kind": "EQUIPMENT"},
    )
    assert refused.status_code == 403, refused.text
    assert _error_code(refused) == "WORKSPACE_FORBIDDEN"

    verb = lab.verb(workspace["id"], asset["id"], "maintenance", asset)
    assert verb.status_code == 403, verb.text


def test_a_member_cannot_mutate_the_inventory(lab):
    """Inventory is administrative: a MEMBER reads it and does not write it."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    asset = lab.asset(workspace["id"], "Member-visible mill")
    lab.admit(workspace["id"], MEMBER)

    lab.act_as(MEMBER)
    lab.ok(lab.client.get(f"{WORKSPACES}/{workspace['id']}/assets"))
    refused = lab.verb(workspace["id"], asset["id"], "maintenance", asset)
    assert refused.status_code == 403, refused.text


def test_a_foreign_workspace_asset_is_concealed_from_every_read(lab):
    lab.act_as(OWNER)
    mine = lab.workspace("Mine")
    theirs = lab.workspace("Theirs")
    their_asset = lab.asset(theirs["id"], "Their mill")

    mine_list = lab.ok(lab.client.get(f"{WORKSPACES}/{mine['id']}/assets"))
    assert mine_list["items"] == []

    concealed = lab.client.get(lab.url(mine["id"], their_asset["id"]))
    assert concealed.status_code == 404, concealed.text

    lab.admit(theirs["id"], FOREIGN)
    lab.act_as(FOREIGN)
    assert lab.client.get(
        lab.url(theirs["id"], their_asset["id"])).status_code == 200
    lab.act_as(OWNER)
    assert lab.client.get(
        lab.url(theirs["id"], their_asset["id"])).status_code == 200

    lab.act_as(FOREIGN)
    outsider = lab.client.get(lab.url(mine["id"], their_asset["id"]))
    assert outsider.status_code == 404, outsider.text
    assert lab.client.get(f"{WORKSPACES}/{mine['id']}/assets").status_code == 404


def test_the_universal_row_carries_no_product_domain_data(lab):
    """``_COLUMNS`` is asserted against the live table, not against itself."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    lab.asset(workspace["id"], "Column probe")

    with PlatformAssetManager()._db() as conn:
        columns = tuple(
            row["name"] for row in conn.execute(
                "PRAGMA table_info(platform_assets)").fetchall()
        )
    assert columns == assets_module._COLUMNS, (
        "the universal asset row gained or lost a column: product domain data "
        "belongs to the product, not to the platform"
    )


def test_the_asset_publishes_the_shared_envelope_and_the_type_is_bound(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    asset = lab.asset(workspace["id"], "Envelope probe")

    assert "ASSET" in BOUND_TYPES, (
        "the type must be declared bound, or the capability matrix reports a gap "
        "the platform has already closed"
    )
    assert ENVELOPE_KEY in asset, "the asset publishes no envelope"
    body = asset[ENVELOPE_KEY]
    assert violations(body) == [], violations(body)
    assert body["type"] == "ASSET"
    assert body["id"] == asset["id"]
    assert body["workspace_id"] == workspace["id"]
    assert body["lifecycle"] == "ACTIVE"
    assert body["provenance"]["source"] == "PLATFORM"


def test_a_declared_product_projection_reports_product_provenance(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    lab.install(workspace["id"], "rhema-farm-os")
    asset = lab.asset(workspace["id"], "Projected mill", kind="EQUIPMENT",
                      source_product="rhema-farm-os", external_ref="farm-asset-77")

    body = asset[ENVELOPE_KEY]
    assert body["provenance"]["source"] == "PRODUCT"
    assert body["provenance"]["external_ref"] == "farm-asset-77"

    duplicate = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/assets",
        json={"display_name": "Second projection", "asset_kind": "EQUIPMENT",
              "source_product": "rhema-farm-os", "external_ref": "farm-asset-77"},
    )
    assert duplicate.status_code == 409, duplicate.text


def test_an_external_reference_without_a_product_is_refused(lab):
    """The platform does not invent the owner of a product record."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    refused = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/assets",
        json={"display_name": "Orphan", "asset_kind": "EQUIPMENT",
              "external_ref": "no-product-owns-this"},
    )
    assert refused.status_code == 422, refused.text
    assert _error_code(refused) == "WORKSPACE_INVALID"
