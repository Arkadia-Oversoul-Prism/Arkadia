"""The universal entity envelope on ``/api/platform/v1``.

Directive section D.1 item 8 requires *universal entity contracts*. Six platform
entities existed and none of them shared a shape: the type discriminator was
``entity_type`` on three, ``workspace_type`` on one and absent on two, while the
state field was ``lifecycle``, ``state`` or ``status`` depending on which entity
a consumer happened to hold. ``solspire.platform_entity_envelope`` publishes one
namespaced envelope that all of them carry, and this module is the oracle.

Two properties are asserted, and neither implies the other:

* **The detector can fail.** Every rule in ``violations`` has a negative control
  that feeds it the defect it exists to catch, including the security rule that a
  ``WITHHELD`` provenance may not carry an actor. A detector proved only on
  conformant input is a detector that may be asserting nothing.
* **The live payloads conform.** The producers are driven through the real router
  with real stores, and each payload is checked with the same ``violations`` a
  consumer would use. The declared ``BOUND_TYPES`` is compared against the types
  a live producer actually emits, in both directions, so a type cannot be claimed
  bound while nothing emits it and a new producer cannot appear unclaimed.

Backward compatibility is pinned rather than assumed: each entity's published key
set is asserted to be exactly its pre-envelope key set plus ``entity_envelope``,
because both product adapters parse those keys and a renamed key is a broken
adapter.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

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
    ENVELOPE_VERSION,
    ENTITY_TYPES,
    PLATFORM_RECORD_TYPES,
    UNIVERSAL_TYPES,
    attach,
    envelope,
    unbound_universal_types,
    violations,
)
from solspire.platform_asset_entity import get_asset_manager
from solspire.platform_product_registry import get_product_registry
from solspire.platform_workspace_router import router

PLATFORM = "/api/platform/v1"
WORKSPACES = f"{PLATFORM}/organisation-workspaces"

OWNER = "owner-envelope-1"
ADMIN = "admin-envelope-1"


def _bare_app() -> FastAPI:
    """The router with no dependency override, so auth is the production one."""
    app = FastAPI()
    app.include_router(router)
    return app


class Lab:
    def __init__(self, client: TestClient, anonymous: TestClient, identities: dict):
        self.client = client
        self.anonymous = anonymous
        self.identities = identities

    def act_as(self, uid: str) -> str:
        self.identities["current"] = {
            "uid": uid, "email": f"{uid}@example.com", "email_verified": True,
        }
        return uid

    def ok(self, response, status: int = 200) -> dict:
        assert response.status_code == status, response.text
        return response.json()

    def create_workspace(self, name: str = "Envelope Organisation") -> dict:
        return self.ok(self.client.post(WORKSPACES, json={"display_name": name}), 201)["workspace"]

    def install(self, workspace_id: str, product_id: str = "church-media-os") -> dict:
        return self.ok(
            self.client.post(
                f"{WORKSPACES}/{workspace_id}/product-installations",
                json={"product_id": product_id},
            ),
            201,
        )["installation"]

    def project(self, workspace_id: str, name: str = "Easter Series", **extra) -> dict:
        return self.ok(
            self.client.post(
                f"{WORKSPACES}/{workspace_id}/projects",
                json={"display_name": name, **extra},
            ),
            201,
        )["project"]

    def task(self, workspace_id: str, name: str = "Rough cut") -> dict:
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/tasks",
                             json={"display_name": name}),
            201,
        )["task"]

    def task_verb(self, workspace_id: str, task_id: str, verb: str) -> dict:
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/tasks/{task_id}/{verb}")
        )["task"]

    def deliverable(self, workspace_id: str, project_id: str,
                    name: str = "Series 1 master") -> dict:
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/deliverables",
                             json={"display_name": name, "project_id": project_id}),
            201,
        )["deliverable"]

    def event(self, workspace_id: str, event_type: str = "farm.harvest.recorded",
              **extra) -> dict:
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/events",
                             json={"event_type": event_type, **extra}),
            201,
        )["event"]

    def request_approval(self, workspace_id: str, task_id: str) -> dict:
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/tasks/{task_id}/approvals",
                             json={"note": "ready for review"}),
            201,
        )["approval"]

    def person(self, workspace_id: str, name: str = "Nadia Okafor",
               **extra) -> dict:
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/people",
                             json={"display_name": name, **extra}),
            201,
        )["person"]

    def asset(self, workspace_id: str, name: str = "Feed mill line 1") -> dict:
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/assets",
                             json={"display_name": name, "asset_kind": "EQUIPMENT"}),
            201,
        )["asset"]

    def resource(self, workspace_id: str, name: str = "Aquaculture") -> dict:
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/resources",
                             json={"display_name": name, "resource_kind": "DIVISION"}),
            201,
        )["resource"]

    def production(self, workspace_id: str, project_id: str,
                   name: str = "Harvest 2027") -> dict:
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/productions",
                             json={"display_name": name, "project_id": project_id}),
            201,
        )["production"]

    def production_verb(self, workspace_id: str, production_id: str,
                        verb: str) -> dict:
        return self.ok(
            self.client.post(
                f"{WORKSPACES}/{workspace_id}/productions/{production_id}/{verb}"
            )
        )["production"]

    def members(self, workspace_id: str) -> list[dict]:
        return self.ok(self.client.get(f"{WORKSPACES}/{workspace_id}/members"))["items"]

    def my_workspaces(self) -> list[dict]:
        return self.ok(self.client.get(f"{PLATFORM}/me/workspaces"))["items"]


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
    get_asset_manager().ensure_schema()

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
        yield Lab(client=client, anonymous=anonymous, identities=identities)
        app.dependency_overrides.pop(require_auth, None)


@pytest.fixture
def producers(lab) -> dict[str, tuple[str, dict]]:
    """One live payload per producer, keyed by a name a failure message can name."""
    lab.act_as(OWNER)
    workspace = lab.create_workspace()
    personal_module.WorkspaceManager().get_or_create(OWNER)

    installation = lab.install(workspace["id"])
    product_project = lab.project(workspace["id"], "Product Series",
                                 source_product="church-media-os", external_ref="mrc-1")
    platform_project = lab.project(workspace["id"], "House Series")
    task = lab.task(workspace["id"])
    lab.task_verb(workspace["id"], task["id"], "start")
    lab.task_verb(workspace["id"], task["id"], "submit-for-review")
    approval = lab.request_approval(workspace["id"], task["id"])

    listed = {item["workspace_type"]: item for item in lab.my_workspaces()}
    membership = next(row for row in lab.members(workspace["id"])
                      if row["subject_ref"] == workspaces_module.canonical_subject_ref(OWNER))

    return {
        "organisation": ("ORGANISATION", lab.ok(
            lab.client.get(f"{PLATFORM}/organisations/{workspace['id']}"))["organisation"]),
        "workspace.organisation": ("WORKSPACE", lab.ok(
            lab.client.get(f"{WORKSPACES}/{workspace['id']}"))["workspace"]),
        "workspace.personal": ("WORKSPACE", listed["PERSONAL"]),
        "membership": ("MEMBERSHIP", membership),
        "installation": ("INSTALLATION", installation),
        "project.product": ("PROJECT", product_project),
        "project.platform": ("PROJECT", platform_project),
        "task": ("TASK", task),
        "approval": ("APPROVAL", approval),
        "deliverable": ("DELIVERABLE",
                        lab.deliverable(workspace["id"], platform_project["id"])),
        "asset": ("ASSET", lab.asset(workspace["id"], "Feed mill line 1")),
        "resource": ("RESOURCE", lab.resource(workspace["id"], "Aquaculture")),
        "production": ("PRODUCTION",
                       lab.production(workspace["id"], platform_project["id"])),
        "event": ("EVENT", lab.event(workspace["id"])),
        "person": ("PERSON", lab.person(workspace["id"], "Feed mill lead")),
    }


# ---------------------------------------------------------------------------
# The contract, proved able to fail
# ---------------------------------------------------------------------------


def _conformant() -> dict:
    return envelope(
        "PROJECT", entity_id="p-1", workspace_id="w-1", lifecycle="ACTIVE",
        revision=2, created_by="firebase:owner",
    )


def test_the_detector_is_silent_on_a_conformant_envelope():
    assert violations(_conformant()) == []


def test_the_detector_reports_a_missing_field():
    broken = _conformant()
    broken.pop("lifecycle")
    assert violations(broken), "a missing required field was accepted"


def test_the_detector_reports_an_unknown_extra_field():
    broken = _conformant()
    broken["product_payload"] = {"animals": 12}
    reasons = violations(broken)
    assert reasons and "extra" in reasons[0], reasons


def test_the_detector_reports_an_unsupported_version():
    broken = _conformant()
    broken["version"] = "2.0"
    assert any("version" in reason for reason in violations(broken))


def test_the_detector_reports_a_type_outside_the_vocabulary():
    broken = _conformant()
    broken["type"] = "CHURCH_SERVICE"
    assert any("type" in reason for reason in violations(broken))


def test_the_detector_reports_a_lowercase_lifecycle():
    broken = _conformant()
    broken["lifecycle"] = "active"
    assert any("lifecycle" in reason for reason in violations(broken))


def test_the_detector_reports_a_tracked_revision_that_is_not_a_positive_integer():
    for bad in (0, -1, "2", True):
        broken = _conformant()
        broken["revision"] = bad
        assert any("revision" in reason for reason in violations(broken)), bad


def test_the_detector_reports_an_untracked_revision_that_claims_a_number():
    """Unknown is not zero, and an untracked counter is not revision 1."""
    broken = _conformant()
    broken["revision"] = 1
    broken["revision_tracked"] = False
    assert any("untracked" in reason for reason in violations(broken))


def test_the_detector_reports_a_visible_provenance_without_an_actor():
    broken = _conformant()
    broken["provenance"]["created_by"] = None
    assert any("VISIBLE" in reason for reason in violations(broken))


def test_the_detector_reports_a_withheld_provenance_that_still_carries_an_actor():
    """The security rule: withholding must be a rule, not a convention.

    A producer that decides not to project its actor and then publishes the actor
    anyway is the defect this asserts against.
    """
    broken = _conformant()
    broken["provenance"]["visibility"] = "WITHHELD"
    broken["provenance"]["created_by"] = "firebase:owner"
    assert any("WITHHELD" in reason for reason in violations(broken))


def test_the_detector_reports_an_unknown_source_or_visibility():
    for field, value in (("source", "SOMEWHERE"), ("visibility", "MAYBE")):
        broken = _conformant()
        broken["provenance"][field] = value
        assert violations(broken), (field, value)


def test_the_detector_reports_a_provenance_shape_change():
    broken = _conformant()
    broken["provenance"]["installed_by"] = "firebase:owner"
    assert any("provenance fields" in reason for reason in violations(broken))


def test_attach_leaves_every_published_key_intact():
    payload = {"id": "p-1", "display_name": "Series", "version": 4}
    attached = attach(payload, "PROJECT", entity_id="p-1", workspace_id="w-1",
                      lifecycle="ACTIVE", revision=4, created_by="firebase:owner")
    assert set(attached) == set(payload) | {ENVELOPE_KEY}
    assert {key: attached[key] for key in payload} == payload
    assert payload == {"id": "p-1", "display_name": "Series", "version": 4}, "attach mutated its input"


# ---------------------------------------------------------------------------
# The live payloads conform
# ---------------------------------------------------------------------------


#: Every producer the fixture builds, named once. ``test_the_conformance_guard_
#: covers_every_producer`` compares this tuple against the fixture's own keys, so
#: a producer added to the fixture cannot escape the conformance check by being
#: left out of a hand-maintained parametrize list — which is exactly how
#: ``deliverable``, ``asset`` and ``resource`` were bound while never having their
#: envelope conformance asserted.
CONFORMANCE_PRODUCERS = (
    "organisation", "workspace.organisation", "workspace.personal", "membership",
    "installation", "project.product", "project.platform", "task", "approval",
    "deliverable", "asset", "resource", "production", "event", "person",
)


@pytest.mark.parametrize("producer", CONFORMANCE_PRODUCERS)
def test_every_live_entity_carries_a_conformant_envelope(producers, producer):
    entity_type, payload = producers[producer]
    assert ENVELOPE_KEY in payload, f"{producer} publishes no envelope"
    reasons = violations(payload[ENVELOPE_KEY])
    assert reasons == [], f"{producer}: {reasons}"
    assert payload[ENVELOPE_KEY]["type"] == entity_type


def test_the_conformance_guard_covers_every_producer(producers):
    """The parametrize list is a claim about coverage, so it is measured."""
    assert set(CONFORMANCE_PRODUCERS) == set(producers)


#: The published key set of each producer *before* the envelope existed. Pinned so
#: a rename or a removal is a failure here rather than a broken product adapter.
#: ``organisation`` was introduced together with its envelope, so its pinned set
#: is its first published shape rather than a pre-envelope one; it is listed here
#: for the same reason - so a later rename is a failure rather than a surprise.
LEGACY_KEYS = {
    "organisation": {
        "id", "organisation_id", "workspace_id", "display_name", "lifecycle",
        "created_by", "created_at", "updated_at", "version", "membership",
        "entity_type",
    },
    "workspace.organisation": {
        "id", "display_name", "lifecycle", "created_by", "created_at",
        "updated_at", "version", "workspace_type", "workspace_id", "membership",
    },
    "workspace.personal": {
        "id", "workspace_id", "workspace_type", "display_name", "lifecycle",
        "created_at", "updated_at", "membership",
    },
    "membership": {
        "id", "workspace_id", "subject_ref", "role", "status", "created_by",
        "created_at", "updated_at", "version",
    },
    "installation": {
        "id", "workspace_id", "product_id", "state", "contract_version",
        "created_at", "updated_at", "version",
    },
    "project.product": {
        "id", "workspace_id", "display_name", "lifecycle", "created_by",
        "created_at", "updated_at", "version", "source_product", "external_ref",
        "entity_type",
    },
    "project.platform": {
        "id", "workspace_id", "display_name", "lifecycle", "created_by",
        "created_at", "updated_at", "version", "source_product", "external_ref",
        "entity_type",
    },
    "task": {
        "id", "workspace_id", "project_id", "display_name", "lifecycle",
        "assignee_ref", "created_by", "created_at", "updated_at",
        "review_submitted_at", "version", "source_product", "external_ref",
        "entity_type",
    },
    "approval": {
        "id", "workspace_id", "task_id", "state", "requested_by", "requested_at",
        "decided_by", "decided_at", "rationale", "request_id", "entity_type",
    },
    # The four entities below were introduced together with their envelope, so
    # their pinned set is their first published shape rather than a pre-envelope
    # one - the same convention ``organisation`` follows. They are listed so a
    # later rename is a failure here rather than a broken product adapter; before
    # this they were bound, conformant, and had their additive property unproven.
    "deliverable": {
        "id", "workspace_id", "project_id", "production_id", "display_name",
        "lifecycle", "submitted_by", "submitted_at", "decided_by", "decided_at",
        "decision_note", "created_by", "created_at", "updated_at", "version",
        "source_product", "external_ref", "entity_type",
    },
    "asset": {
        "id", "workspace_id", "project_id", "asset_kind", "display_name",
        "lifecycle", "custodian", "custodian_assigned_at", "retired_by",
        "retired_at", "retirement_reason", "created_by", "created_at",
        "updated_at", "version", "source_product", "external_ref", "entity_type",
    },
    "resource": {
        "id", "workspace_id", "parent_resource_id", "resource_kind",
        "display_name", "lifecycle", "retired_by", "retired_at",
        "retirement_reason", "created_by", "created_at", "updated_at",
        "version", "source_product", "external_ref", "entity_type",
    },
    "production": {
        "id", "workspace_id", "project_id", "display_name", "lifecycle",
        "created_by", "created_at", "updated_at", "version", "source_product",
        "external_ref", "entity_type",
    },
    # EVENT and PERSON enter this table on the same convention: both were
    # introduced with their envelope, so the pinned set is their first published
    # shape. Until PERSON was mounted, ``BOUND_TYPES`` named eleven types while
    # this fixture could not build (``asset``/``resource``/``production``
    # producers were referenced and never defined) and EVENT had no producer at
    # all, so no bound-type claim on this tree was provable - including the
    # nine-type claim that came before it.
    "event": {
        "id", "workspace_id", "project_id", "production_id", "deliverable_id",
        "event_type", "subject_ref", "occurred_at", "recorded_at", "created_by",
        "lifecycle", "superseded_by", "version", "source_product",
        "external_ref", "entity_type",
    },
    "person": {
        "id", "workspace_id", "subject_ref", "display_name", "lifecycle",
        "source_product", "external_ref", "created_by", "created_at",
        "updated_at", "version", "entity_type",
    },
}


@pytest.mark.parametrize("producer", sorted(LEGACY_KEYS))
def test_the_envelope_is_additive_and_renames_nothing(producers, producer):
    _, payload = producers[producer]
    assert set(payload) - {ENVELOPE_KEY} == LEGACY_KEYS[producer]


def test_the_additive_guard_covers_every_producer(producers):
    """A producer with no pinned key set is an unguarded payload shape."""
    assert set(LEGACY_KEYS) == set(producers)


# ---------------------------------------------------------------------------
# The Production envelope, measured across the lifecycle
#
# The conformance check above proves the *shape* once. A product adapter also
# needs two facts the shape cannot carry: whether the platform or a product owns
# the record, and what the production's state is *now* rather than at creation.
# Both are read from the envelope, so both are asserted here against the row a
# transition produced rather than against a payload captured once.
# ---------------------------------------------------------------------------


def test_a_production_reports_platform_provenance_when_no_product_declared_it(
    lab, producers,
):
    production = producers["production"][1]
    provenance = production[ENVELOPE_KEY]["provenance"]
    assert provenance["source"] == "PLATFORM"
    assert provenance["external_ref"] is None


def test_a_production_reports_product_provenance_when_a_product_owns_it(lab):
    lab.act_as(OWNER)
    workspace = lab.create_workspace("Provenance")
    lab.install(workspace["id"], "rhema-farm-os")
    project = lab.project(workspace["id"], "Provenance series")
    production = lab.ok(
        lab.client.post(
            f"{WORKSPACES}/{workspace['id']}/productions",
            json={"display_name": "Farm batch 7", "project_id": project["id"],
                  "source_product": "rhema-farm-os", "external_ref": "batch-7"},
        ),
        201,
    )["production"]
    provenance = production[ENVELOPE_KEY]["provenance"]
    assert provenance["source"] == "PRODUCT"
    assert provenance["external_ref"] == "batch-7"


def test_a_production_cannot_claim_provenance_for_an_uninstalled_product(lab):
    """A provenance claim is gated on the installation, not merely declared.

    Without this the envelope's ``source: PRODUCT`` would be self-asserted: any
    caller could attribute a row to a product that has no installation in the
    workspace, and the audit trail would name an owner that never wrote it.
    """
    lab.act_as(OWNER)
    workspace = lab.create_workspace("Uninstalled")
    project = lab.project(workspace["id"], "Uninstalled series")
    response = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/productions",
        json={"display_name": "Orphan batch", "project_id": project["id"],
              "source_product": "rhema-farm-os", "external_ref": "orphan-1"},
    )
    assert response.status_code == 409, response.text


def test_a_production_envelope_tracks_the_row_across_a_transition(lab):
    """An envelope captured at creation would still say ACTIVE after completion."""
    lab.act_as(OWNER)
    workspace = lab.create_workspace("Lifecycle")
    project = lab.project(workspace["id"], "Lifecycle series")
    production = lab.production(workspace["id"], project["id"])
    created = production[ENVELOPE_KEY]
    assert created["lifecycle"] == "ACTIVE"

    suspended = lab.production_verb(workspace["id"], production["id"], "suspend")
    assert suspended[ENVELOPE_KEY]["lifecycle"] == "SUSPENDED"
    assert suspended[ENVELOPE_KEY]["revision"] > created["revision"]

    lab.production_verb(workspace["id"], production["id"], "resume")
    completed = lab.production_verb(workspace["id"], production["id"], "complete")
    assert completed[ENVELOPE_KEY]["lifecycle"] == "COMPLETED"


def test_the_production_read_surfaces_publish_the_create_envelope(lab):
    """Create, list and read must agree, or an adapter reads two contracts."""
    lab.act_as(OWNER)
    workspace = lab.create_workspace("One shape")
    project = lab.project(workspace["id"], "One shape series")
    created = lab.production(workspace["id"], project["id"])

    listed = lab.ok(
        lab.client.get(f"{WORKSPACES}/{workspace['id']}/productions"))["items"]
    read = lab.ok(
        lab.client.get(
            f"{WORKSPACES}/{workspace['id']}/productions/{created['id']}"))["production"]

    for payload in (listed[0], read):
        assert payload[ENVELOPE_KEY] == created[ENVELOPE_KEY]


def test_an_installation_states_that_it_withholds_its_actor(producers):
    """The row knows `installed_by`; the projection does not publish it.

    The envelope must say *withheld* rather than leave the actor looking absent,
    and it must not leak the value it withheld.
    """
    _, installation = producers["installation"]
    provenance = installation[ENVELOPE_KEY]["provenance"]
    assert provenance["visibility"] == "WITHHELD"
    assert provenance["created_by"] is None
    assert "installed_by" not in installation


def test_a_declared_product_reference_is_reported_as_product_provenance(producers):
    _, product_project = producers["project.product"]
    _, platform_project = producers["project.platform"]
    assert product_project[ENVELOPE_KEY]["provenance"]["source"] == "PRODUCT"
    assert product_project[ENVELOPE_KEY]["provenance"]["external_ref"] == "mrc-1"
    assert platform_project[ENVELOPE_KEY]["provenance"]["source"] == "PLATFORM"
    assert platform_project[ENVELOPE_KEY]["provenance"]["external_ref"] is None


def test_an_untracked_revision_is_declared_rather_than_invented(producers):
    """An approval has no revision counter; the personal workspace has none either."""
    _, approval = producers["approval"]
    _, personal = producers["workspace.personal"]
    for payload in (approval, personal):
        body = payload[ENVELOPE_KEY]
        assert body["revision"] is None and body["revision_tracked"] is False
    _, project = producers["project.platform"]
    assert project[ENVELOPE_KEY]["revision_tracked"] is True
    assert project[ENVELOPE_KEY]["revision"] >= 1


def _bound_type_gap(observed: set[str], bound: tuple[str, ...] | list[str]) -> list[str]:
    """The ways a bound-type declaration disagrees with what producers emit.

    Returned rather than asserted so a control can feed it a shape that *should*
    be reported: the equivalence claim is only worth what its detector is worth.
    """
    universal_bound = observed & set(UNIVERSAL_TYPES)
    named = set(bound)
    return [
        f"declared but never emitted: {sorted(named - universal_bound)}",
        f"emitted but never declared: {sorted(universal_bound - named)}",
    ] if universal_bound != named else []


def test_the_declared_bound_types_are_exactly_the_ones_a_producer_emits(producers):
    """A declaration is not evidence, so both directions are measured.

    A type named in ``BOUND_TYPES`` with no producer would be a claim; a producer
    that emits an envelope without being named would be an unrecorded surface.
    The type is read from the **payload**, not from this fixture's label, so a
    producer that stops publishing its envelope fails here instead of agreeing
    with a label written next to it.

    Until ``PERSON`` was mounted this fixture could not build at all - three
    producer methods it referenced were never defined, and ``EVENT`` was bound
    with no producer in the fixture - so the equivalence was unprovable for every
    type, not merely the missing one.
    """
    observed = set()
    for name, (_, payload) in producers.items():
        assert ENVELOPE_KEY in payload, f"{name} publishes no envelope"
        observed.add(payload[ENVELOPE_KEY]["type"])
    assert _bound_type_gap(observed, BOUND_TYPES) == []
    assert observed - set(UNIVERSAL_TYPES) <= set(PLATFORM_RECORD_TYPES)
    assert observed <= set(ENTITY_TYPES)


def test_the_bound_type_equivalence_detects_a_named_type_with_no_producer():
    """Negative control: the pre-``PERSON`` shape must be reported, not tolerated."""
    observed = {"ORGANISATION", "WORKSPACE", "PROJECT", "TASK", "APPROVAL",
                "DELIVERABLE", "ASSET", "RESOURCE", "PRODUCTION", "EVENT"}
    gap = _bound_type_gap(observed, BOUND_TYPES)
    assert gap, "a declared-but-unemitted type was accepted"
    assert "PERSON" in gap[0]


def test_the_bound_type_equivalence_detects_an_undeclared_producer():
    """The other direction: a universal producer nobody declared is unrecorded."""
    observed = {"ORGANISATION", "WORKSPACE", "PROJECT", "TASK", "APPROVAL",
                "DELIVERABLE", "ASSET", "RESOURCE", "PRODUCTION", "EVENT",
                "PERSON"}
    gap = _bound_type_gap(observed, tuple(t for t in BOUND_TYPES if t != "EVENT"))
    assert gap, "an emitted-but-undeclared type was accepted"
    assert "EVENT" in gap[1]


def _foundation_matrix_row_state(required: str) -> str:
    """Read one capability row's declared state from the foundation matrix.

    Read from the source rather than imported: the matrix module is a test
    module, and importing it by name depends on pytest's import mode. The row is
    the thing being judged, so it is read as text and a row that cannot be found
    fails rather than silently agreeing.
    """
    source = (Path(__file__).parent / "test_arkadia_one_foundation_acceptance.py")
    text = source.read_text(encoding="utf-8")
    match = re.search(
        r'Capability\(\s*"' + re.escape(required) + r'",\s*([A-Z]+),', text
    )
    assert match is not None, f"{required}: no capability row in the matrix"
    return match.group(1)


def test_the_unbound_types_and_the_capability_row_agree():
    """The bound set and the capability matrix row may not drift apart.

    This was a one-directional tripwire: it asserted a gap existed, so the day
    the last universal type was bound it failed and demanded the row be promoted
    instead of staying a passing skip. That demand is now satisfied, and the
    tripwire is made two-directional rather than deleted, because a promotion is
    only correct while the gap stays closed: a type that is unbound again must
    demote the row, and a row that still advertises a gap while everything is
    bound fails here.
    """
    unbound = unbound_universal_types()
    assert unbound == tuple(name for name in UNIVERSAL_TYPES if name not in BOUND_TYPES)
    assert not set(unbound) & set(BOUND_TYPES)

    row_state = _foundation_matrix_row_state("Universal entity contracts")
    if unbound:
        assert row_state != "PRESENT", (
            f"{unbound} publish no envelope, so the row may not claim PRESENT"
        )
    else:
        assert row_state == "PRESENT", (
            "every universal type is bound, so the capability matrix row claiming "
            "a gap is stale and must be promoted rather than left as a passing skip"
        )


def test_the_envelope_version_is_published_on_every_entity(producers):
    for name, (_, payload) in producers.items():
        assert payload[ENVELOPE_KEY]["version"] == ENVELOPE_VERSION, name


def test_the_envelope_identity_agrees_with_the_entity_it_describes(producers):
    """The envelope may not describe a different row than the payload carries."""
    for name, (_, payload) in producers.items():
        body = payload[ENVELOPE_KEY]
        assert body["id"] == payload["id"], name
        assert body["workspace_id"] == payload["workspace_id"], name
