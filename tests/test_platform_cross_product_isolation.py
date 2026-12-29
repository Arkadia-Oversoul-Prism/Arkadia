"""CONTRACT-02 section 9 — cross-product authorization and failure isolation.

Section 9 states the rule this file judges:

    valid human token AND active workspace membership AND active product
    installation / entitlement AND active membership in P AND P's role permits
    the action AND P's resource policy permits R

and it names the non-grant explicitly: "A Church Media OS VIEWER role ... does
not become an Arkadia One role or a role in Rhema Farm OS."

The platform owns the first three predicates (token, workspace membership,
installation of *that* product). It owns none of the last three, which stay
product-owned. So this suite proves the platform half on a workspace where
**two** products are integrated, which is the configuration the directive's
section I item 5 requires to be proven ("cross-product authorization and
isolation are proven") and which nothing else measured: the operational harness
drives one product per run, and the platform suites install one.

Three properties, each with its polarities:

* **independence** — suspending, resuming, revoking or reinstalling product A
  changes no field of product B's installation row, and each product's state
  machine is reachable on its own;
* **no implicit grant** — an installation of A never resolves for B, and a
  refused operation on A never creates, enables or revokes anything for B;
* **attribution** — every audit record names the installation it moved, so a
  reviewer cannot read one product's transition as another's.

What this file does not claim: P's role and P's resource policy are product
domain authority and are asserted nowhere here. A platform-level pass is not a
product-level authorization pass, and CONTRACT-01/02 remain unratified.
"""
from __future__ import annotations

import sqlite3
import uuid

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from api.auth import require_auth
from solspire.organisation_workspace_manager import (
    OrganisationWorkspaceManager,
    WorkspaceNotFound,
)
from solspire.platform_product_registry import (
    InstallationNotFound,
    InstallationSuspended,
    ProductRegistry,
)
from solspire.platform_workspace_router import router

PLATFORM = "/api/platform/v1"
WORKSPACES = f"{PLATFORM}/organisation-workspaces"
FARM = "rhema-farm-os"
MEDIA = "church-media-os"
PRODUCTS = (FARM, MEDIA)


@pytest.fixture
def bench(tmp_path, monkeypatch):
    """One disposable database behind the workspace and registry authorities."""
    import solspire.organisation_workspace_manager as workspace_module

    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(workspace_module, "_DB_PATH", str(tmp_path / "platform.db"))

    workspaces = OrganisationWorkspaceManager()
    workspaces.ensure_schema()
    registry = ProductRegistry()
    registry.ensure_schema()
    return Bench(workspaces, registry, tmp_path / "platform.db")


class Bench:
    """A composed platform application and the identities driving it."""

    def __init__(self, workspaces: OrganisationWorkspaceManager, registry: ProductRegistry,
                 db_path) -> None:
        self.workspaces = workspaces
        self.registry = registry
        self.db_path = db_path
        self.identities: dict[str, dict] = {"current": None}
        self.owner = f"owner-{uuid.uuid4().hex[:8]}"
        self.other = f"outsider-{uuid.uuid4().hex[:8]}"

        app = FastAPI()
        app.include_router(router)

        def _identity() -> dict:
            identity = self.identities["current"]
            if identity is None:
                raise HTTPException(status_code=401, detail="Authentication required")
            return identity

        app.dependency_overrides[require_auth] = _identity
        self._app = app
        self.client = TestClient(app)
        self.workspace_id = ""

    def act_as(self, subject: str) -> str:
        self.identities["current"] = {"uid": subject, "email": f"{subject}@proof.invalid",
                                     "email_verified": True}
        return subject

    def close(self) -> None:
        self.client.close()
        self._app.dependency_overrides.pop(require_auth, None)

    # -- workspace setup ---------------------------------------------------
    def open_workspace(self, display_name: str = "Two Products") -> str:
        self.act_as(self.owner)
        response = self.client.post(WORKSPACES, json={"display_name": display_name})
        assert response.status_code == 201, response.text
        self.workspace_id = response.json()["workspace"]["id"]
        return self.workspace_id

    def admit(self, subject: str, role: str) -> None:
        """Invite and accept through the real router, as the invitation flow requires."""
        self.act_as(self.owner)
        invitation = self.client.post(
            f"{WORKSPACES}/{self.workspace_id}/invitations",
            json={"email": f"{subject}@proof.invalid", "role": role},
        ).json()["invitation"]
        self.act_as(subject)
        accepted = self.client.post(f"{PLATFORM}/invitations/{invitation['id']}/accept",
                                    json={"token": invitation["acceptance_token"]})
        assert accepted.status_code == 200, accepted.text
        self.act_as(self.owner)

    # -- installation helpers ---------------------------------------------
    def install(self, product_id: str) -> dict:
        self.act_as(self.owner)
        response = self.client.post(
            f"{WORKSPACES}/{self.workspace_id}/product-installations",
            json={"product_id": product_id})
        assert response.status_code == 201, response.text
        return response.json()["installation"]

    def transition(self, installation_id: str, action: str):
        self.act_as(self.owner)
        return self.client.post(
            f"{WORKSPACES}/{self.workspace_id}/product-installations/{installation_id}/{action}",
            json={})

    def read_installation(self, product_id: str, subject: str | None = None):
        self.act_as(subject or self.owner)
        return self.client.get(
            f"{WORKSPACES}/{self.workspace_id}/product-installations/{product_id}")

    def list_installations(self, subject: str | None = None):
        self.act_as(subject or self.owner)
        return self.client.get(f"{WORKSPACES}/{self.workspace_id}/product-installations")

    def row(self, product_id: str) -> dict:
        return self.registry.get_installation(self.workspace_id, product_id, self.owner)

    def audit_rows(self) -> list[tuple[str, str | None]]:
        connection = sqlite3.connect(self.db_path)
        try:
            return connection.execute(
                "SELECT event_type, target_ref FROM workspace_audit_events ORDER BY rowid"
            ).fetchall()
        finally:
            connection.close()

    def two_products(self) -> tuple[dict, dict]:
        self.open_workspace()
        return self.install(FARM), self.install(MEDIA)


@pytest.fixture
def active(bench):
    try:
        yield bench
    finally:
        bench.close()


# ---------------------------------------------------------------------------
# Coexistence: two products are two entitlements, not one
# ---------------------------------------------------------------------------


def test_two_products_install_as_two_independent_entitlements(active):
    farm, media = active.two_products()

    assert farm["id"] != media["id"]
    assert {farm["product_id"], media["product_id"]} == set(PRODUCTS)
    assert {(farm["state"], media["state"])} == {("ENABLED", "ENABLED")}

    listed = active.list_installations()
    assert listed.status_code == 200, listed.text
    assert [(row["product_id"], row["state"]) for row in listed.json()["items"]] == [
        (FARM, "ENABLED"), (MEDIA, "ENABLED")]


def test_each_product_is_enabled_for_use_on_its_own(active):
    active.two_products()
    for product in PRODUCTS:
        resolved = active.registry.active_installation(active.workspace_id, product, active.owner)
        assert resolved["product_id"] == product
        assert resolved["state"] == "ENABLED"


def test_installing_one_product_does_not_enable_the_other(bench):
    """The non-grant, stated positively: an installation is per product."""
    bench.open_workspace()
    farm = bench.install(FARM)

    assert bench.row(FARM)["id"] == farm["id"]
    with pytest.raises(InstallationNotFound):
        bench.registry.active_installation(bench.workspace_id, MEDIA, bench.owner)
    response = bench.read_installation(MEDIA)
    assert response.status_code == 404, response.text
    bench.close()


# ---------------------------------------------------------------------------
# Independence of the state machine
# ---------------------------------------------------------------------------


def _assert_isolation_holds(bench: Bench, *, moved: str, untouched: str) -> dict:
    """The isolation invariant, in one place so a control can drive it too.

    ``moved`` has just been transitioned; ``untouched`` must be indistinguishable
    from before that transition: same row id, state and version, still usable for
    use, and still discoverable.
    """
    before = bench.row(untouched)
    assert before["state"] == "ENABLED", (
        f"{untouched} was collateral damage of moving {moved}")
    resolved = bench.registry.active_installation(bench.workspace_id, untouched, bench.owner)
    read = bench.read_installation(untouched)
    assert read.status_code == 200, (moved, untouched, read.text)
    assert read.json()["installation"]["id"] == before["id"]
    assert read.json()["installation"]["state"] == "ENABLED"
    assert resolved["id"] == before["id"]
    return before


def test_suspending_one_product_leaves_the_other_serving(active):
    farm, media = active.two_products()
    before = active.row(MEDIA)

    suspended = active.transition(farm["id"], "suspend")
    assert suspended.status_code == 200, suspended.text

    assert active.row(FARM)["state"] == "SUSPENDED"
    with pytest.raises(InstallationSuspended):
        active.registry.active_installation(active.workspace_id, FARM, active.owner)
    after = _assert_isolation_holds(active, moved=FARM, untouched=MEDIA)
    assert after == before, "the untouched installation's row changed"


def test_resuming_one_product_does_not_resume_the_other(active):
    farm, media = active.two_products()
    assert active.transition(farm["id"], "suspend").status_code == 200
    assert active.transition(media["id"], "suspend").status_code == 200

    assert active.transition(farm["id"], "resume").status_code == 200

    assert active.row(FARM)["state"] == "ENABLED"
    assert active.row(MEDIA)["state"] == "SUSPENDED", "resume reached the other product"
    with pytest.raises(InstallationSuspended):
        active.registry.active_installation(active.workspace_id, MEDIA, active.owner)


def test_revoking_one_product_conceals_only_that_product(active):
    farm, media = active.two_products()
    before = active.row(FARM)

    revoked = active.transition(media["id"], "revoke")
    assert revoked.status_code == 200, revoked.text

    with pytest.raises(InstallationNotFound):
        active.registry.active_installation(active.workspace_id, MEDIA, active.owner)
    assert active.read_installation(MEDIA).status_code == 404
    after = _assert_isolation_holds(active, moved=MEDIA, untouched=FARM)
    assert after == before, "revoking one product changed the other product's row"


def test_reinstalling_one_product_does_not_touch_the_other(active):
    farm, media = active.two_products()
    assert active.transition(media["id"], "revoke").status_code == 200
    before = active.row(FARM)

    reinstalled = active.install(MEDIA)

    assert reinstalled["id"] != media["id"], "re-installation must be a new audited row"
    assert active.row(FARM) == before, "re-installation changed the other product's row"
    assert active.row(MEDIA)["state"] == "ENABLED"


def test_a_revoked_product_can_be_revoked_from_suspension_without_collateral(active):
    farm, media = active.two_products()
    assert active.transition(farm["id"], "suspend").status_code == 200
    before = active.row(MEDIA)

    # Revoking from SUSPENDED is allowed (suspension is not revocation); the
    # other product must still be untouched by a transition on a non-ENABLED row.
    assert active.transition(farm["id"], "revoke").status_code == 200

    assert active.read_installation(FARM).status_code == 404
    assert active.row(MEDIA) == before


# ---------------------------------------------------------------------------
# Refusals are isolated too: a failed operation leaves no partial state
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("body,expected_status", [
    ({"product_id": "not-a-registered-product"}, 422),
    ({"product_id": FARM, "contract_version": "999"}, 409),
    ({"product_id": FARM}, 409),  # duplicate live installation
])
def test_a_refused_install_leaves_the_other_product_untouched(active, body, expected_status):
    farm, media = active.two_products()
    before = active.row(MEDIA)

    active.act_as(active.owner)
    refused = active.client.post(f"{WORKSPACES}/{active.workspace_id}/product-installations",
                                 json=body)
    assert refused.status_code == expected_status, refused.text

    assert active.row(MEDIA) == before
    assert active.row(FARM)["id"] == farm["id"]
    assert [(row["product_id"], row["state"]) for row in
            active.list_installations().json()["items"]] == [(FARM, "ENABLED"), (MEDIA, "ENABLED")]


def test_a_refused_transition_is_a_conflict_and_moves_nothing(active):
    farm, media = active.two_products()
    before = (active.row(FARM), active.row(MEDIA))

    # Resuming an ENABLED installation is a state conflict, not a no-op success.
    refused = active.transition(farm["id"], "resume")
    assert refused.status_code == 409, refused.text

    assert (active.row(FARM), active.row(MEDIA)) == before


def test_an_unknown_installation_id_cannot_move_another_products_row(active):
    farm, media = active.two_products()
    before = (active.row(FARM), active.row(MEDIA))

    missing = active.transition(str(uuid.uuid4()), "revoke")

    assert missing.status_code == 404, missing.text
    assert (active.row(FARM), active.row(MEDIA)) == before


def test_an_idempotency_key_is_not_a_cross_product_replay_channel(active):
    """One key may not carry product A's result over to product B.

    CONTRACT-02 section 7 scopes a key to subject, operation and request digest;
    the path parameter is part of the digest, so reuse across two products is a
    conflict rather than a silent replay of the wrong installation's result.
    """
    farm, media = active.two_products()
    before = active.row(MEDIA)
    key = {"Idempotency-Key": f"key-{uuid.uuid4().hex[:12]}"}
    active.act_as(active.owner)

    first = active.client.post(
        f"{WORKSPACES}/{active.workspace_id}/product-installations/{farm['id']}/suspend",
        json={}, headers=key)
    second = active.client.post(
        f"{WORKSPACES}/{active.workspace_id}/product-installations/{media['id']}/suspend",
        json={}, headers=key)

    assert first.status_code == 200, first.text
    assert second.status_code == 409, second.text
    assert second.json()["error"]["code"] == "idempotency_key_conflict"
    assert active.row(FARM)["state"] == "SUSPENDED"
    assert active.row(MEDIA) == before, "the refused replay suspended the other product"


# ---------------------------------------------------------------------------
# Authorization at the platform boundary, per product
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("role", ["MEMBER", "GUEST"])
def test_workspace_roles_are_not_installation_mutation_authority(active, role):
    """A workspace role is not a product role, and it is not admin authority."""
    farm, media = active.two_products()
    subject = f"{role.lower()}-{uuid.uuid4().hex[:8]}"
    active.admit(subject, role)
    before = (active.row(FARM), active.row(MEDIA))

    active.act_as(subject)
    for product in PRODUCTS:
        assert active.client.post(
            f"{WORKSPACES}/{active.workspace_id}/product-installations",
            json={"product_id": product}).status_code == 403
    assert active.client.post(
        f"{WORKSPACES}/{active.workspace_id}/product-installations/{farm['id']}/revoke",
        json={}).status_code == 403
    assert active.client.post(
        f"{WORKSPACES}/{active.workspace_id}/product-installations/{media['id']}/suspend",
        json={}).status_code == 403

    assert (active.row(FARM), active.row(MEDIA)) == before
    # Reading installation metadata is allowed at both roles: discovery is not use.
    assert active.list_installations(subject).status_code == 200
    assert active.read_installation(MEDIA, subject).status_code == 200


def test_a_non_member_cannot_discover_either_product(active):
    farm, media = active.two_products()

    listed = active.list_installations(active.other)
    assert listed.status_code == 404, listed.text
    for product in PRODUCTS:
        assert active.read_installation(product, active.other).status_code == 404
    assert active.row(FARM)["id"] == farm["id"] and active.row(MEDIA)["id"] == media["id"]


def test_suspending_the_workspace_fails_both_products_closed(active):
    active.two_products()
    active.act_as(active.owner)
    version = active.client.get(
        f"{WORKSPACES}/{active.workspace_id}").json()["workspace"]["version"]
    suspended = active.client.post(f"{WORKSPACES}/{active.workspace_id}/suspend", json={},
                                   headers={"If-Match": str(version)})
    assert suspended.status_code == 200, suspended.text

    # Concealment happens one level up: the workspace is not ACTIVE, so no product
    # predicate is even evaluated. The code is the workspace one, not the
    # installation one, so an operator can tell the two apart.
    for product in PRODUCTS:
        with pytest.raises(WorkspaceNotFound) as concealed:
            active.registry.active_installation(active.workspace_id, product, active.owner)
        assert concealed.value.code == "WORKSPACE_NOT_FOUND"
    assert active.list_installations().status_code == 404


# ---------------------------------------------------------------------------
# Attribution: the audit trail says which product moved
# ---------------------------------------------------------------------------


def test_audit_records_attribute_each_transition_to_its_own_installation(active):
    farm, media = active.two_products()
    assert active.transition(farm["id"], "suspend").status_code == 200
    assert active.transition(media["id"], "revoke").status_code == 200

    product_events = [(event, target) for event, target in active.audit_rows()
                      if event.startswith("PRODUCT_")]

    assert product_events == [
        ("PRODUCT_INSTALLED", farm["id"]),
        ("PRODUCT_INSTALLED", media["id"]),
        ("PRODUCT_SUSPENDED", farm["id"]),
        ("PRODUCT_REVOKED", media["id"]),
    ]


# ---------------------------------------------------------------------------
# Controls: the invariant above can fail
# ---------------------------------------------------------------------------


def test_the_isolation_invariant_is_not_vacuously_true(bench, monkeypatch):
    """A planted cross-product defect must redden the invariant.

    ``suspend`` is replaced by one that moves *every* live installation in the
    workspace, which is precisely the coupling this file exists to catch. If the
    invariant still reported success, it would be asserting nothing.
    """
    bench.open_workspace()
    farm = bench.install(FARM)
    media = bench.install(MEDIA)

    original = ProductRegistry._transition

    def coupled(self, workspace_id, installation_id, actor, request_id, **kwargs):
        """Move the named installation *and every other one* in the workspace."""
        result = original(self, workspace_id, installation_id, actor, request_id, **kwargs)
        with self._db() as conn:
            conn.execute(
                """UPDATE platform_product_installations
                   SET state=?, version=version+1
                   WHERE workspace_id=? AND id<>? AND state IN ('ENABLED','SUSPENDED')""",
                (kwargs.get("to_state"), workspace_id, installation_id))
        return result

    monkeypatch.setattr(ProductRegistry, "_transition", coupled)
    assert bench.transition(farm["id"], "suspend").status_code == 200

    with pytest.raises(AssertionError):
        _assert_isolation_holds(bench, moved=FARM, untouched=MEDIA)
    assert bench.row(MEDIA)["id"] == media["id"]
    bench.close()
