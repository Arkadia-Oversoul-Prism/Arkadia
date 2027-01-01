"""The universal Person entity on ``/api/platform/v1``.

Directive section D.1 item 8 names eleven universal entities; ``PERSON`` was the
only one with a live surface and no binding, and both read-only proof lists need
it before an integration can be accepted: D.2 item 3 / D.3 item 2 ("identity
mapping") need a platform identity a product can map its own user onto, and the
approval and deliverable visibility items name an actor no entity published.

Four properties are asserted here and nowhere else in the suite:

* an identity is minted from an existing membership and can never be invented
  for a stranger, and the roster read is administrative while a subject may
  always read their own record;
* a person carries **no authority** - no role column, no status column, and
  deactivating one changes no permission, because access is the membership's;
* product identity mapping is explicit, unique per workspace, and declared as
  ``PRODUCT`` provenance rather than assumed;
* every write is recorded in the workspace audit chain, which stays verifiable.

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
from solspire import platform_person_entity as people_module
from solspire import workspace_manager as personal_module
from solspire.organisation_workspace_manager import OrganisationWorkspaceManager
from solspire.platform_entity_envelope import ENVELOPE_KEY
from solspire.platform_product_registry import get_product_registry
from solspire.platform_workspace_router import router

PLATFORM = "/api/platform/v1"
WORKSPACES = f"{PLATFORM}/organisation-workspaces"
CONTRACT_VERSION = "1"

OWNER = "owner-person-1"
ADMIN = "admin-person-1"
MEMBER = "member-person-1"
GUEST = "guest-person-1"
FOREIGN = "foreign-person-1"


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

    def act_as(self, uid: str = OWNER) -> str:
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

    def person(self, workspace_id: str, name: str = "Nadia Okafor",
               **extra) -> dict:
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/people",
                             json={"display_name": name, **extra}),
            201,
        )["person"]

    def url(self, workspace_id: str, person_id: str, action: str = "") -> str:
        base = f"{WORKSPACES}/{workspace_id}/people/{person_id}"
        return f"{base}/{action}" if action else base

    def audit(self, workspace_id: str) -> list[dict]:
        with self.workspaces._db() as conn:
            rows = conn.execute(
                """SELECT event_type, actor_subject_ref, target_ref, request_id,
                          details_json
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
        monkeypatch.setattr(people_module, "get_person_manager",
                            lambda: people_module.PlatformPersonManager())

    workspaces = OrganisationWorkspaceManager()
    workspaces.ensure_schema()
    get_product_registry().ensure_schema()
    people_module.PlatformPersonManager().ensure_schema()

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


@pytest.fixture
def populated(lab) -> dict:
    """An organisation with an OWNER, a MEMBER and a GUEST, and one person each."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    member = lab.admit(workspace["id"], MEMBER, role="MEMBER")
    lab.admit(workspace["id"], GUEST, role="GUEST")
    lab.act_as(OWNER)
    owner_person = lab.person(workspace["id"], "Nadia Okafor")
    member_person = lab.person(workspace["id"], "Tomas Reyes",
                               subject_ref=MEMBER)
    return {
        "workspace": workspace,
        "membership": member,
        "owner_person": owner_person,
        "member_person": member_person,
    }


# ---------------------------------------------------------------------------
# Identity, lifecycle and the published contract
# ---------------------------------------------------------------------------


def test_a_person_is_created_listed_and_read_with_the_contract_version(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    person = lab.person(workspace["id"], "Nadia Okafor")

    assert person["entity_type"] == "PERSON"
    assert person["workspace_id"] == workspace["id"]
    assert person["subject_ref"] == OWNER
    assert person["display_name"] == "Nadia Okafor"
    assert person["lifecycle"] == "ACTIVE"
    assert person["created_by"] == OWNER
    assert person["version"] == 1
    assert person["source_product"] is None and person["external_ref"] is None

    listed = lab.ok(lab.client.get(f"{WORKSPACES}/{workspace['id']}/people"))
    assert [item["id"] for item in listed["items"]] == [person["id"]]

    read = lab.ok(lab.client.get(lab.url(workspace["id"], person["id"])))
    assert read["person"] == person


def test_the_person_publishes_an_envelope_naming_its_own_tenant(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    person = lab.person(workspace["id"])

    body = person[ENVELOPE_KEY]
    assert body["type"] == "PERSON"
    assert body["id"] == person["id"]
    assert body["workspace_id"] == workspace["id"]
    assert body["lifecycle"] == "ACTIVE"
    assert body["revision"] == 1 and body["revision_tracked"] is True
    assert body["provenance"]["created_by"] == OWNER
    assert body["provenance"]["source"] == "PLATFORM"


def test_a_person_carries_no_authority_column(lab, populated):
    """Access is the membership's, so a person must not be able to grant any.

    Asserted against the live table rather than the dataclass: a column added by
    a later migration would make the person row a second source of truth even
    though the serializer still ignored it.
    """
    with lab.workspaces._db() as conn:
        columns = [row["name"] if hasattr(row, "keys") else row[1]
                   for row in conn.execute(
                       "PRAGMA table_info(platform_people)"
                       if conn.__class__.__module__.startswith("sqlite3")
                       else """SELECT column_name AS name FROM information_schema.columns
                               WHERE table_name='platform_people'"""
                   ).fetchall()]
    assert list(columns) == list(people_module._COLUMNS)
    for forbidden in ("role", "status", "entitlement", "permission", "scope"):
        assert forbidden not in columns


def test_the_person_row_stores_no_product_profile(lab, populated):
    """The product owns the profile: a job title or a photograph is not identity."""
    for forbidden in ("job_title", "phone", "photo", "avatar", "bio", "address"):
        assert forbidden not in people_module._COLUMNS


def test_an_identity_cannot_be_minted_for_a_stranger(lab):
    """A subject with no membership here is a stranger, and a stranger gets a 404."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    response = lab.client.post(f"{WORKSPACES}/{workspace['id']}/people",
                               json={"display_name": "Intruder",
                                     "subject_ref": FOREIGN})
    assert response.status_code == 404, response.text
    assert _error_code(response) == "WORKSPACE_NOT_FOUND"


def test_a_second_person_for_the_same_subject_is_a_conflict(lab, populated):
    workspace = populated["workspace"]["id"]
    lab.act_as(OWNER)
    response = lab.client.post(f"{WORKSPACES}/{workspace}/people",
                               json={"display_name": "Nadia Okafor (again)"})
    assert response.status_code == 409, response.text
    assert _error_code(response) == "WORKSPACE_CONFLICT"


def test_the_roster_is_administrative_and_a_member_is_refused(lab, populated):
    workspace = populated["workspace"]["id"]
    lab.act_as(MEMBER)
    response = lab.client.get(f"{WORKSPACES}/{workspace}/people")
    assert response.status_code == 403, response.text
    assert _error_code(response) == "WORKSPACE_FORBIDDEN"


def test_a_member_reads_their_own_person_named_in_a_record_they_cannot_list(lab, populated):
    """The identity-mapping operation: self-read, without administrator rights."""
    workspace = populated["workspace"]["id"]
    person = populated["member_person"]

    lab.act_as(MEMBER)
    read = lab.ok(lab.client.get(lab.url(workspace, person["id"])))
    assert read["person"]["subject_ref"] == MEMBER

    other = populated["owner_person"]["id"]
    refused = lab.client.get(lab.url(workspace, other))
    assert refused.status_code == 403, refused.text
    assert _error_code(refused) == "WORKSPACE_FORBIDDEN"


def test_an_administrator_reads_any_person_in_the_workspace(lab, populated):
    workspace = populated["workspace"]["id"]
    person = populated["member_person"]
    lab.act_as(OWNER)
    lab.admit(workspace, ADMIN, role="ADMIN")
    lab.act_as(ADMIN)
    read = lab.ok(lab.client.get(lab.url(workspace, person["id"])))
    assert read["person"]["id"] == person["id"]


def test_a_foreign_workspace_conceals_the_person(lab, populated):
    """A person id from another tenant is a 404, not a 403: the id must not leak."""
    lab.act_as(OWNER)
    other = lab.workspace("Other Organisation")
    lab.person(other["id"], "Someone Else")
    person = populated["owner_person"]["id"]

    response = lab.client.get(lab.url(other["id"], person))
    assert response.status_code == 404, response.text
    assert _error_code(response) == "WORKSPACE_NOT_FOUND"


def test_an_unauthenticated_caller_is_refused_on_every_person_operation(lab, populated):
    workspace = populated["workspace"]["id"]
    person = populated["owner_person"]["id"]
    calls = [
        ("get", f"{WORKSPACES}/{workspace}/people", None),
        ("post", f"{WORKSPACES}/{workspace}/people", {"display_name": "X"}),
        ("get", lab.url(workspace, person), None),
        ("patch", lab.url(workspace, person), {"display_name": "X"}),
        ("post", lab.url(workspace, person, "deactivate"), None),
        ("post", lab.url(workspace, person, "reactivate"), None),
    ]
    for method, url, body in calls:
        kwargs = {"json": body} if body is not None else {}
        if method == "patch":
            kwargs["headers"] = {"If-Match": "1"}
        response = getattr(lab.anonymous, method)(url, **kwargs)
        assert response.status_code == 401, (method, url, response.text)


def test_a_guest_cannot_mint_an_identity(lab, populated):
    workspace = populated["workspace"]["id"]
    lab.act_as(GUEST)
    response = lab.client.post(f"{WORKSPACES}/{workspace}/people",
                               json={"display_name": "Guest Author"})
    assert response.status_code == 403, response.text
    assert _error_code(response) == "WORKSPACE_FORBIDDEN"


# ---------------------------------------------------------------------------
# The lifecycle, and the line between identity and access
# ---------------------------------------------------------------------------


def test_deactivating_a_person_changes_no_permission(lab, populated):
    """Identity is withdrawn from use; access is revoked by the membership.

    A caller who believed otherwise would leave a departed person's token able to
    read the workspace, so the two records are asserted to move independently.
    """
    workspace = populated["workspace"]["id"]
    person = populated["member_person"]

    lab.act_as(OWNER)
    deactivated = lab.ok(
        lab.client.post(lab.url(workspace, person["id"], "deactivate"))
    )["person"]
    assert deactivated["lifecycle"] == "INACTIVE"

    lab.act_as(MEMBER)
    still_readable = lab.client.get(lab.url(workspace, person["id"]))
    assert still_readable.status_code == 200, still_readable.text
    assert still_readable.json()["person"]["lifecycle"] == "INACTIVE"

    lab.act_as(OWNER)
    active = lab.ok(lab.client.get(f"{WORKSPACES}/{workspace}/members"))
    assert any(row["subject_ref"] == MEMBER for row in active["items"]), (
        "deactivating a person must not suspend or revoke the membership"
    )


def test_the_lifecycle_is_not_a_toggle(lab, populated):
    workspace = populated["workspace"]["id"]
    person = populated["member_person"]["id"]
    lab.act_as(OWNER)
    lab.ok(lab.client.post(lab.url(workspace, person, "deactivate")))
    again = lab.client.post(lab.url(workspace, person, "deactivate"))
    assert again.status_code == 409, again.text
    assert _error_code(again) == "WORKSPACE_CONFLICT"


def test_reactivation_returns_the_same_person_rather_than_a_second(lab, populated):
    workspace = populated["workspace"]["id"]
    person = populated["member_person"]["id"]
    lab.act_as(OWNER)
    lab.ok(lab.client.post(lab.url(workspace, person, "deactivate")))
    restored = lab.ok(
        lab.client.post(lab.url(workspace, person, "reactivate"))
    )["person"]
    assert restored["id"] == person
    assert restored["lifecycle"] == "ACTIVE"
    assert restored["version"] == 3

    listed = lab.ok(lab.client.get(f"{WORKSPACES}/{workspace}/people"))
    assert [item["id"] for item in listed["items"]].count(person) == 1


def test_the_lifecycle_filter_is_validated_and_applied(lab, populated):
    workspace = populated["workspace"]["id"]
    person = populated["member_person"]["id"]
    lab.act_as(OWNER)
    lab.ok(lab.client.post(lab.url(workspace, person, "deactivate")))

    inactive = lab.ok(
        lab.client.get(f"{WORKSPACES}/{workspace}/people?lifecycle=inactive")
    )
    assert [item["id"] for item in inactive["items"]] == [person]

    active = lab.ok(lab.client.get(f"{WORKSPACES}/{workspace}/people?lifecycle=ACTIVE"))
    assert person not in [item["id"] for item in active["items"]]

    refused = lab.client.get(f"{WORKSPACES}/{workspace}/people?lifecycle=RETIRED")
    assert refused.status_code == 422, refused.text


def test_a_stale_if_match_is_refused(lab, populated):
    workspace = populated["workspace"]["id"]
    person = populated["owner_person"]
    lab.act_as(OWNER)
    response = lab.client.patch(
        lab.url(workspace, person["id"]),
        json={"display_name": "Renamed"},
        headers={"If-Match": "7"},
    )
    assert response.status_code == 409, response.text
    assert _error_code(response) == "WORKSPACE_CONFLICT"


def test_a_rename_advances_the_revision_and_is_audited(lab, populated):
    workspace = populated["workspace"]["id"]
    person = populated["owner_person"]
    lab.act_as(OWNER)
    renamed = lab.ok(
        lab.client.patch(lab.url(workspace, person["id"]),
                         json={"display_name": "Nadia O. Okafor"},
                         headers={"If-Match": "1"}),
    )["person"]
    assert renamed["display_name"] == "Nadia O. Okafor"
    assert renamed["version"] == 2

    events = [row for row in lab.audit(workspace) if row["target"] == person["id"]]
    assert [row["event_type"] for row in events] == ["PERSON_CREATED", "PERSON_UPDATED"]
    assert all(row["actor"] == OWNER for row in events)


def test_an_empty_update_is_refused_rather_than_writing_nothing(lab, populated):
    workspace = populated["workspace"]["id"]
    person = populated["owner_person"]["id"]
    lab.act_as(OWNER)
    response = lab.client.patch(lab.url(workspace, person), json={},
                                headers={"If-Match": "1"})
    assert response.status_code == 422, response.text
    assert _error_code(response) == "WORKSPACE_INVALID"


# ---------------------------------------------------------------------------
# Product identity mapping (D.2 item 3 / D.3 item 2)
# ---------------------------------------------------------------------------


def test_a_mapping_declares_product_provenance_and_its_reference(lab, populated):
    workspace = populated["workspace"]["id"]
    subject = "mapped-person-1"
    lab.act_as(OWNER)
    lab.admit(workspace, subject, role="MEMBER")
    lab.act_as(OWNER)
    person = lab.person(workspace, "Nadia Okafor", subject_ref=subject,
                        source_product="church-media-os",
                        external_ref="media-user-4417")
    assert person["source_product"] == "church-media-os"
    assert person["external_ref"] == "media-user-4417"
    provenance = person[ENVELOPE_KEY]["provenance"]
    assert provenance["source"] == "PRODUCT"
    assert provenance["external_ref"] == "media-user-4417"


def test_a_reference_without_a_product_is_refused(lab, populated):
    """The platform does not invent the owner of a product record."""
    workspace = populated["workspace"]["id"]
    lab.act_as(OWNER)
    response = lab.client.post(f"{WORKSPACES}/{workspace}/people",
                               json={"display_name": "Unattributed",
                                     "external_ref": "ref-1"})
    assert response.status_code == 422, response.text
    assert _error_code(response) == "WORKSPACE_INVALID"


def test_an_unregistered_product_is_refused(lab, populated):
    workspace = populated["workspace"]["id"]
    lab.act_as(OWNER)
    response = lab.client.post(f"{WORKSPACES}/{workspace}/people",
                               json={"display_name": "Ghost Product User",
                                     "source_product": "not-a-product",
                                     "external_ref": "ref-1"})
    assert response.status_code == 422, response.text
    assert _error_code(response) == "WORKSPACE_INVALID"


def test_one_product_record_maps_to_one_person_per_workspace(lab, populated):
    """A second claim on the same product reference is a conflict, not a shadowing."""
    workspace = populated["workspace"]["id"]
    first, second = "mapping-a", "mapping-b"
    lab.act_as(OWNER)
    lab.admit(workspace, first, role="MEMBER")
    lab.admit(workspace, second, role="MEMBER")
    lab.act_as(OWNER)
    lab.person(workspace, "Mapped Person", subject_ref=first,
               source_product="church-media-os", external_ref="media-user-1")
    conflict = lab.client.post(f"{WORKSPACES}/{workspace}/people",
                               json={"display_name": "Second Claim",
                                     "subject_ref": second,
                                     "source_product": "church-media-os",
                                     "external_ref": "media-user-1"})
    assert conflict.status_code == 409, conflict.text
    assert _error_code(conflict) == "WORKSPACE_CONFLICT"


def test_the_mapping_can_be_declared_after_the_identity_exists(lab, populated):
    workspace = populated["workspace"]["id"]
    person = populated["member_person"]
    lab.act_as(OWNER)
    mapped = lab.ok(
        lab.client.patch(lab.url(workspace, person["id"]),
                         json={"source_product": "rhema-farm-os",
                               "external_ref": "farm-user-9"},
                         headers={"If-Match": "1"}),
    )["person"]
    assert mapped["source_product"] == "rhema-farm-os"
    assert mapped["external_ref"] == "farm-user-9"
    assert mapped[ENVELOPE_KEY]["provenance"]["source"] == "PRODUCT"


# ---------------------------------------------------------------------------
# The audit chain, and the surface itself
# ---------------------------------------------------------------------------


def test_every_person_write_is_chained_and_the_chain_stays_intact(lab, populated):
    workspace = populated["workspace"]["id"]
    person = populated["owner_person"]["id"]
    lab.act_as(OWNER)
    lab.ok(lab.client.patch(lab.url(workspace, person),
                            json={"display_name": "Renamed Once"},
                            headers={"If-Match": "1"}))
    lab.ok(lab.client.post(lab.url(workspace, person, "deactivate")))

    events = [row for row in lab.audit(workspace) if row["target"] == person]
    assert [row["event_type"] for row in events] == [
        "PERSON_CREATED", "PERSON_UPDATED", "PERSON_DEACTIVATED",
    ]
    verdict = lab.ok(
        lab.client.get(f"{WORKSPACES}/{workspace}/audit/verification")
    )
    assert verdict["status"] == "INTACT", verdict
    assert verdict["unchained_events"] == 0
    assert verdict["verified_entries"] == len(lab.audit(workspace))


def test_the_composed_route_table_serves_the_six_person_operations():
    """The defect class this repository keeps re-learning: a manager with no address.

    A merged slice can carry the entity, its guard and its fixture while the
    router diff is the import line alone, and every operation is then a 404 on a
    tree that is green because no gate looked at the route table.
    """
    served = {
        (method.upper(), route.path)
        for route in router.routes
        for method in getattr(route, "methods", set()) or set()
    }
    expected = {
        ("GET", f"{WORKSPACES}/{{workspace_id}}/people"),
        ("POST", f"{WORKSPACES}/{{workspace_id}}/people"),
        ("GET", f"{WORKSPACES}/{{workspace_id}}/people/{{person_id}}"),
        ("PATCH", f"{WORKSPACES}/{{workspace_id}}/people/{{person_id}}"),
        ("POST", f"{WORKSPACES}/{{workspace_id}}/people/{{person_id}}/deactivate"),
        ("POST", f"{WORKSPACES}/{{workspace_id}}/people/{{person_id}}/reactivate"),
    }
    assert expected <= served, sorted(expected - served)


def test_a_person_body_cannot_supply_its_own_scope_or_lifecycle(lab, populated):
    """The path workspace is the only authority, so a scope field is a 422."""
    workspace = populated["workspace"]["id"]
    lab.act_as(OWNER)
    response = lab.client.post(
        f"{WORKSPACES}/{workspace}/people",
        json={"display_name": "Smuggled", "lifecycle": "ACTIVE",
              "workspace_id": "elsewhere"},
    )
    assert response.status_code == 422, response.text
