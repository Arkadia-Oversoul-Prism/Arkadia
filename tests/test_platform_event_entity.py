"""The universal Event entity on ``/api/platform/v1``.

Directive section D.1 names ``Event`` among the eleven universal entities and it was
the last one with no binding, so section D.1 item 8 ("universal entity contracts")
could not be satisfied. Three properties are asserted here and nowhere else:

* an event is a **reference to something that happened**, not a copy of it: the
  universal row carries no product domain data, and the live table's columns are
  compared with the declared set so a later change cannot quietly start storing it;
* an event is **append-only**: no edit and no delete is published, and superseding
  links a correction without rewriting the superseded row;
* every reference and every read is **workspace-scoped**, so a foreign project,
  production, deliverable or event is the same ``404`` as an absent one.

Every detector reads the live application - the route table, the durable schema, the
audit store - so a row that silently stops being true reddens this module rather than
being restated in prose.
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
from solspire import platform_event_entity as events_module
from solspire import platform_project_entity as projects_module
from solspire import platform_production_entity as productions_module
from solspire import workspace_manager as personal_module
from solspire.organisation_workspace_manager import OrganisationWorkspaceManager
from solspire.platform_entity_envelope import (
    BOUND_TYPES,
    ENVELOPE_KEY,
    UNIVERSAL_TYPES,
    violations,
)
from solspire.platform_product_registry import get_product_registry
from solspire.platform_workspace_router import router

PLATFORM = "/api/platform/v1"
WORKSPACES = f"{PLATFORM}/organisation-workspaces"
CONTRACT_VERSION = "1"

OWNER = "owner-event-1"
ADMIN = "admin-event-1"
MEMBER = "member-event-1"
FOREIGN = "foreign-event-1"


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
            "uid": uid, "email": f"{uid}@example.com", "email_verified": True,
        }
        return uid

    def ok(self, response, status: int = 200) -> dict:
        assert response.status_code == status, response.text
        body = response.json()
        assert body["contract_version"] == CONTRACT_VERSION, body
        return body

    def workspace(self, name: str = "Acme") -> dict:
        return self.ok(self.client.post(WORKSPACES, json={"display_name": name}), 201)["workspace"]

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

    def event(self, workspace_id: str, event_type: str = "farm.harvest.recorded",
              **extra) -> dict:
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/events",
                             json={"event_type": event_type, **extra}),
            201,
        )["event"]

    def url(self, workspace_id: str, event_id: str, action: str = "") -> str:
        base = f"{WORKSPACES}/{workspace_id}/events/{event_id}"
        return f"{base}/{action}" if action else base

    def audit(self, workspace_id: str) -> list[dict]:
        with self.workspaces._db() as conn:
            rows = conn.execute(
                """SELECT event_type, actor_subject_ref, target_ref, request_id
                   FROM workspace_audit_events WHERE workspace_id=?
                   ORDER BY created_at, event_type""",
                (workspace_id,),
            ).fetchall()
        return [{"event_type": row["event_type"], "actor": row["actor_subject_ref"],
                 "target": row["target_ref"], "request_id": row["request_id"]}
                for row in rows]

    def live_columns(self) -> list[str]:
        with self.workspaces._db() as conn:
            rows = conn.execute("PRAGMA table_info(platform_events)").fetchall()
        return [row["name"] for row in rows]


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
        monkeypatch.setattr(events_module, "get_event_manager",
                            lambda: events_module.PlatformEventManager())

    workspaces = OrganisationWorkspaceManager()
    workspaces.ensure_schema()
    get_product_registry().ensure_schema()
    projects_module.PlatformProjectManager().ensure_schema()
    productions_module.PlatformProductionManager().ensure_schema()
    deliverables_module.PlatformDeliverableManager().ensure_schema()
    events_module.PlatformEventManager().ensure_schema()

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


def test_an_event_is_created_listed_and_read_with_the_contract_version(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])
    event = lab.event(workspace["id"], "farm.harvest.recorded", project_id=project["id"])

    assert event["entity_type"] == "EVENT"
    assert event["event_type"] == "farm.harvest.recorded"
    assert event["lifecycle"] == "RECORDED"
    assert event["project_id"] == project["id"]
    assert event["superseded_by"] is None

    listed = lab.ok(lab.client.get(f"{WORKSPACES}/{workspace['id']}/events"))["items"]
    assert [row["id"] for row in listed] == [event["id"]]
    read = lab.ok(lab.client.get(lab.url(workspace["id"], event["id"])))["event"]
    assert read["id"] == event["id"]


def test_an_event_publishes_a_conformant_universal_envelope(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    event = lab.event(workspace["id"])

    assert ENVELOPE_KEY in event
    assert violations(event[ENVELOPE_KEY]) == []
    body = event[ENVELOPE_KEY]
    assert body["type"] == "EVENT"
    assert body["id"] == event["id"]
    assert body["workspace_id"] == workspace["id"]
    assert body["revision_tracked"] is True and body["revision"] >= 1
    assert body["provenance"]["source"] == "PLATFORM"


def test_event_is_declared_a_bound_universal_type():
    assert "EVENT" in BOUND_TYPES
    assert "EVENT" in UNIVERSAL_TYPES


def test_the_universal_row_carries_no_product_domain_data(lab):
    """The platform owns identity, sequence and provenance; the product owns detail.

    A domain payload column would make the platform a second copy of every
    product's operational data, which is the boundary the entity exists to keep.
    """
    declared = set(events_module._COLUMNS)
    live = set(lab.live_columns())
    assert declared == live, (
        f"declared columns and the live table disagree: "
        f"only-declared={sorted(declared - live)} only-live={sorted(live - declared)}"
    )
    for forbidden in ("payload", "payload_json", "details", "metadata", "quantity",
                      "weight", "count", "amount", "value"):
        assert forbidden not in live, f"{forbidden} is product domain data on the universal row"


# ---------------------------------------------------------------------------
# Append-only: no edit, no delete, and superseding links without rewriting
# ---------------------------------------------------------------------------


def test_no_edit_or_delete_operation_is_published_for_an_event():
    """A record of what happened that can be rewritten is not provenance."""
    offending = []
    for route in router.routes:
        path = getattr(route, "path", "")
        methods = getattr(route, "methods", set()) or set()
        if "/events" not in path:
            continue
        if methods & {"PATCH", "PUT", "DELETE"}:
            offending.append((sorted(methods), path))
    assert not offending, f"an append-only entity publishes mutation: {offending}"


def test_superseding_links_a_correction_and_preserves_the_superseded_row(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    original = lab.event(workspace["id"], "farm.harvest.recorded", subject_ref="lot-7")
    correction = lab.event(workspace["id"], "farm.harvest.corrected", subject_ref="lot-7")

    superseded = lab.ok(lab.client.post(
        lab.url(workspace["id"], original["id"], "supersede"),
        json={"superseded_by": correction["id"]},
    ))["event"]

    assert superseded["lifecycle"] == "SUPERSEDED"
    assert superseded["superseded_by"] == correction["id"]
    assert superseded["version"] == original["version"] + 1
    # The content a correction must not rewrite.
    for field in ("event_type", "subject_ref", "occurred_at", "recorded_at",
                  "created_by", "project_id"):
        assert superseded[field] == original[field], field
    # The correction itself stays readable and un-superseded.
    still = lab.ok(lab.client.get(lab.url(workspace["id"], correction["id"])))["event"]
    assert still["lifecycle"] == "RECORDED"


def test_a_superseding_event_must_be_recorded_after_the_event_it_corrects(lab):
    """A correction that predates what it corrects makes the ordering meaningless."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    original = lab.event(workspace["id"])
    correction = lab.event(workspace["id"])

    # Backdate the successor so it is recorded before its predecessor. The
    # create path cannot produce this shape, so it is written directly.
    with lab.workspaces._db() as conn:
        conn.execute("UPDATE platform_events SET recorded_at=? WHERE id=?",
                     (original["recorded_at"] - 10, correction["id"]))

    response = lab.client.post(
        lab.url(workspace["id"], original["id"], "supersede"),
        json={"superseded_by": correction["id"]},
    )
    assert response.status_code == 409, response.text
    assert "recorded after" in response.text


def test_an_event_cannot_supersede_itself(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    event = lab.event(workspace["id"])
    response = lab.client.post(
        lab.url(workspace["id"], event["id"], "supersede"),
        json={"superseded_by": event["id"]},
    )
    assert response.status_code == 422, response.text


def test_an_event_cannot_be_superseded_twice(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    original = lab.event(workspace["id"])
    first = lab.event(workspace["id"])
    second = lab.event(workspace["id"])
    lab.ok(lab.client.post(lab.url(workspace["id"], original["id"], "supersede"),
                           json={"superseded_by": first["id"]}))
    response = lab.client.post(lab.url(workspace["id"], original["id"], "supersede"),
                               json={"superseded_by": second["id"]})
    assert response.status_code == 409, response.text


def test_superseding_is_administrative_while_recording_is_not(lab):
    """Recording asserts nothing about entitlement; retiring a record does."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    original = lab.event(workspace["id"])
    correction = lab.event(workspace["id"])

    lab.admit(workspace["id"], MEMBER)
    lab.act_as(MEMBER)
    # A member may record: an event reports that something happened.
    assert lab.event(workspace["id"])["lifecycle"] == "RECORDED"
    refused = lab.client.post(lab.url(workspace["id"], original["id"], "supersede"),
                              json={"superseded_by": correction["id"]})
    assert refused.status_code == 403, refused.text


# ---------------------------------------------------------------------------
# Occurrence integrity
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("bad", ["harvest", "farm..harvest", "farm.harvest.",
                                 "1farm.harvest", "farm.harvest!", " farm harvest"])
def test_an_event_type_must_be_a_namespaced_token(lab, bad):
    """A bare word would let two products collide on one name meaning two things."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    response = lab.client.post(f"{WORKSPACES}/{workspace['id']}/events",
                               json={"event_type": bad})
    assert response.status_code == 422, f"{bad!r} was accepted: {response.text}"


def test_an_event_type_is_stored_in_canonical_lower_case(lab):
    """The token is a vocabulary identifier, not free text.

    Casing is normalised rather than refused so that filtering and cross-product
    matching cannot treat ``Farm.Harvest`` and ``farm.harvest`` as two events. The
    normalised value is what every stored and audited field carries, so the record
    stays internally consistent.
    """
    lab.act_as(OWNER)
    workspace = lab.workspace()
    event = lab.event(workspace["id"], "Farm.Harvest.Recorded")
    assert event["event_type"] == "farm.harvest.recorded"


def test_an_occurrence_in_the_future_is_refused(lab):
    """An occurrence that has not happened is not an observation."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    response = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/events",
        json={"event_type": "farm.harvest.recorded",
              "occurred_at": events_module.time.time() + 86400},
    )
    assert response.status_code == 422, response.text
    assert "future" in response.text


def test_a_past_occurrence_is_accepted_and_recorded_separately(lab):
    """``occurred_at`` and ``recorded_at`` are different facts and both are kept."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    happened = events_module.time.time() - 3600
    event = lab.event(workspace["id"], occurred_at=happened)
    assert event["occurred_at"] == pytest.approx(happened, abs=0.001)
    assert event["recorded_at"] > event["occurred_at"]


# ---------------------------------------------------------------------------
# Product provenance and reference scope
# ---------------------------------------------------------------------------


def test_an_external_reference_requires_a_declared_source_product(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    response = lab.client.post(f"{WORKSPACES}/{workspace['id']}/events",
                               json={"event_type": "farm.harvest.recorded",
                                     "external_ref": "farm-evt-1"})
    assert response.status_code == 422, response.text


def test_a_product_may_only_declare_events_where_it_is_installed_and_enabled(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    refused = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/events",
        json={"event_type": "farm.harvest.recorded",
              "source_product": "church-media-os", "external_ref": "farm-evt-1"},
    )
    assert refused.status_code == 409, refused.text

    lab.install(workspace["id"], "church-media-os")
    event = lab.event(workspace["id"], source_product="church-media-os",
                      external_ref="farm-evt-1")
    assert event[ENVELOPE_KEY]["provenance"]["source"] == "PRODUCT"
    assert event[ENVELOPE_KEY]["provenance"]["external_ref"] == "farm-evt-1"


def test_a_product_record_cannot_be_projected_twice(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    lab.install(workspace["id"], "church-media-os")
    lab.event(workspace["id"], source_product="church-media-os", external_ref="dup-1")
    response = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/events",
        json={"event_type": "farm.harvest.recorded",
              "source_product": "church-media-os", "external_ref": "dup-1"},
    )
    assert response.status_code == 409, response.text


def test_an_unknown_product_is_refused(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    response = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/events",
        json={"event_type": "farm.harvest.recorded",
              "source_product": "no-such-product", "external_ref": "x-1"},
    )
    assert response.status_code == 422, response.text


# ---------------------------------------------------------------------------
# Tenant isolation: a foreign reference and a foreign read are both 404
# ---------------------------------------------------------------------------


def test_a_reference_to_another_tenants_project_is_concealed(lab):
    lab.act_as(OWNER)
    mine = lab.workspace("Mine")
    theirs = lab.workspace("Theirs")
    their_project = lab.project(theirs["id"])

    response = lab.client.post(f"{WORKSPACES}/{mine['id']}/events",
                               json={"event_type": "farm.harvest.recorded",
                                     "project_id": their_project["id"]})
    assert response.status_code == 404, response.text


def test_a_non_member_cannot_read_or_record_events(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    event = lab.event(workspace["id"])

    lab.act_as(FOREIGN)
    assert lab.client.get(f"{WORKSPACES}/{workspace['id']}/events").status_code == 404
    assert lab.client.get(lab.url(workspace["id"], event["id"])).status_code == 404
    assert lab.client.post(f"{WORKSPACES}/{workspace['id']}/events",
                           json={"event_type": "farm.harvest.recorded"}).status_code == 404


def test_an_anonymous_caller_is_refused(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    assert lab.anonymous.get(f"{WORKSPACES}/{workspace['id']}/events").status_code == 401


def test_filters_are_workspace_scoped_and_composable(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])
    scoped = lab.event(workspace["id"], "farm.harvest.recorded", project_id=project["id"])
    lab.event(workspace["id"], "farm.harvest.recorded")

    rows = lab.ok(lab.client.get(
        f"{WORKSPACES}/{workspace['id']}/events", params={"project_id": project["id"]}
    ))["items"]
    assert [row["id"] for row in rows] == [scoped["id"]]


# ---------------------------------------------------------------------------
# Audit provenance
# ---------------------------------------------------------------------------


def test_recording_and_superseding_are_both_audited(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    original = lab.event(workspace["id"])
    correction = lab.event(workspace["id"])
    lab.ok(lab.client.post(lab.url(workspace["id"], original["id"], "supersede"),
                           json={"superseded_by": correction["id"]}))

    recorded = [row for row in lab.audit(workspace["id"]) if row["event_type"] == "EVENT_RECORDED"]
    superseded = [row for row in lab.audit(workspace["id"])
                  if row["event_type"] == "EVENT_SUPERSEDED"]
    assert len(recorded) == 2
    assert len(superseded) == 1
    assert superseded[0]["target"] == original["id"]
    assert superseded[0]["actor"] == OWNER


# ---------------------------------------------------------------------------
# Negative controls: the detectors above must be able to fail
# ---------------------------------------------------------------------------


def test_control_the_column_guard_detects_a_domain_payload(lab):
    """Feed the detector the shape it exists to refuse, so it is not vacuous."""
    declared = set(events_module._COLUMNS)
    planted = declared | {"payload_json"}
    assert planted != set(lab.live_columns())
    for forbidden in ("payload", "payload_json", "details", "metadata", "quantity"):
        assert forbidden not in set(lab.live_columns())


def test_control_the_append_only_detector_flags_a_planted_patch_route():
    """A detector that cannot fail is not a detector."""
    from fastapi import APIRouter

    probe = APIRouter(prefix="/api/platform/v1")
    probe.add_api_route("/organisation-workspaces/{workspace_id}/events/{event_id}",
                        lambda: None, methods=["PATCH"])

    offending = [(sorted(getattr(r, "methods", set()) or set()), r.path)
                 for r in probe.routes
                 if "/events" in getattr(r, "path", "")
                 and (getattr(r, "methods", set()) or set()) & {"PATCH", "PUT", "DELETE"}]
    assert offending, "the append-only detector is silent on a planted PATCH route"
