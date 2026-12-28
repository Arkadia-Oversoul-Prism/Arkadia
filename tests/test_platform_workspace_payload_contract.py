"""CONTRACT-02 §5.2 — the ``GET /api/platform/v1/me/workspaces`` payload shape.

§5.2 fixes two things about every item in that list: it carries a
``workspace_type`` of ``PERSONAL`` or ``ORGANISATION``, and it exposes
``workspace_id`` as its key. The live platform emitted the discriminator only on
the synthetic personal entry and never on an organisation workspace, so a
consumer could not tell an organisation workspace from an unknown class. A real
product adapter defaulted the absent field to ``ORGANISATION`` and happened to be
right; the inverse default reads "not bound" on a workspace where the product is
installed, which is an absence that looks like a refusal.

These tests exercise the real router through ``TestClient`` with the
repository's own ``dependency_overrides`` auth pattern — a test identity, not a
credential. The detector is a pure function so both polarities can be proven
against the same code that judges the live payload.
"""
from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

PLATFORM = "/api/platform/v1"
WORKSPACES = f"{PLATFORM}/me/workspaces"
CREATE = f"{PLATFORM}/organisation-workspaces"
PERSONAL = "/solspire/workspace"

WORKSPACE_CLASSES = {"PERSONAL", "ORGANISATION"}


def violations(item: object) -> list[str]:
    """Every §5.2 violation in one workspace item. Empty means conformant."""
    if not isinstance(item, dict):
        return ["item_is_not_an_object"]
    found: list[str] = []
    workspace_type = item.get("workspace_type")
    if workspace_type not in WORKSPACE_CLASSES:
        found.append(f"workspace_type_missing_or_unknown:{workspace_type!r}")
    workspace_id = item.get("workspace_id")
    if not isinstance(workspace_id, str) or not workspace_id:
        found.append("workspace_id_missing")
    item_id = item.get("id")
    if isinstance(workspace_id, str) and workspace_id and isinstance(item_id, str) and item_id != workspace_id:
        # Both keys are served; if they disagree a consumer that reads one of them
        # reads a different workspace than a consumer that reads the other.
        found.append(f"workspace_id_disagrees_with_id:{workspace_id}!={item_id}")
    membership = item.get("membership")
    if not isinstance(membership, dict) or not isinstance(membership.get("role"), str):
        found.append("membership_role_missing")
    return found


def _identity() -> dict:
    return {"uid": f"payload-{uuid.uuid4()}", "email": "person@example.com", "email_verified": True}


@pytest.fixture()
def client():
    from api import auth as auth_mod
    from api.main import app

    identity = _identity()
    app.dependency_overrides[auth_mod.require_auth] = lambda: dict(identity)
    try:
        yield TestClient(app), identity
    finally:
        app.dependency_overrides.pop(auth_mod.require_auth, None)


# ── The detector bites on both defect forms (negative controls) ──────────────


def test_detector_reports_the_pre_repair_organisation_item():
    """The exact shape the live platform served before this repair."""
    pre_repair = {
        "id": "a1bc318e-1506-41d6-8407-85def92a37dc",
        "display_name": "Rhema Farm Operations",
        "lifecycle": "ACTIVE",
        "created_by": "subject",
        "created_at": 1798445547.0,
        "updated_at": 1798445547.0,
        "version": 4,
        "membership": {"id": "m1", "role": "OWNER", "status": "ACTIVE"},
    }
    found = violations(pre_repair)
    assert found, "an item with no workspace_type must be reported"
    assert any(entry.startswith("workspace_type_missing_or_unknown") for entry in found)


def test_detector_reports_disagreeing_keys():
    disagreeing = {
        "id": "workspace-a",
        "workspace_id": "workspace-b",
        "workspace_type": "ORGANISATION",
        "membership": {"role": "OWNER"},
    }
    assert any("disagrees_with_id" in entry for entry in violations(disagreeing))


def test_detector_reports_an_unknown_workspace_class():
    assert violations({"id": "w", "workspace_id": "w", "workspace_type": "DEPARTMENT",
                       "membership": {"role": "OWNER"}})


def test_detector_is_silent_on_a_conformant_item():
    assert violations({"id": "w", "workspace_id": "w", "workspace_type": "ORGANISATION",
                       "membership": {"role": "OWNER"}}) == []


# ── The live payload conforms, for both classes ─────────────────────────────


def test_every_listed_workspace_declares_its_class_and_contract_key(client):
    http, _ = client
    http.get(PERSONAL)  # provisions the personal workspace on read
    created = http.post(CREATE, json={"display_name": "Payload Contract Org"})
    assert created.status_code == 201, created.text

    listed = http.get(WORKSPACES)
    assert listed.status_code == 200, listed.text
    items = listed.json()["items"]

    classes = {item["workspace_type"] for item in items}
    assert "ORGANISATION" in classes
    assert "PERSONAL" in classes
    assert classes <= WORKSPACE_CLASSES
    for item in items:
        assert violations(item) == [], item

    organisation = [item for item in items if item["workspace_type"] == "ORGANISATION"]
    assert len(organisation) == 1
    assert organisation[0]["workspace_id"] == created.json()["workspace"]["id"]
    # Backward compatibility: the pre-existing key still resolves the same workspace.
    assert organisation[0]["id"] == organisation[0]["workspace_id"]


def test_created_workspace_reports_its_type(client):
    http, _ = client
    created = http.post(CREATE, json={"display_name": "Typed On Creation"})
    assert created.status_code == 201, created.text
    workspace = created.json()["workspace"]
    assert workspace["workspace_type"] == "ORGANISATION"
    assert workspace["workspace_id"] == workspace["id"]


def test_personal_workspace_is_never_reported_as_an_organisation(client):
    http, _ = client
    http.get(PERSONAL)
    items = http.get(WORKSPACES).json()["items"]
    personal = [item for item in items if item["workspace_type"] == "PERSONAL"]
    assert personal, "the personal workspace must appear once provisioned"
    for item in personal:
        assert item["workspace_id"] == item["id"]
