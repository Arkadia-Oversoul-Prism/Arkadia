"""CONTRACT-02 section 6 and section 8 item 7 — failure isolation.

Directive section E item 8 requires "failure isolation" to be *proven* between
the two integrated products. Section 9 of CONTRACT-02 already pins state
independence (``tests/test_platform_cross_product_isolation.py``): suspending,
revoking or reinstalling one product moves no field of the other. This file
judges the other half, which nothing measured — what the platform returns *when
it fails*, and whether that failure stays inside the product it belongs to.

The defect this file was written against: an unexpected exception on a platform
path left Starlette's ``text/plain`` "Internal Server Error" with

* no machine code, so an adapter could not satisfy section 8 item 7 ("never turn
  *unavailable* or *forbidden* into an empty success") — it had nothing to
  branch on, and
* no correlation id, so an operator could not tie one product's failure to any
  log line, audit row or support report.

Both are isolation defects in the strict sense: a failure that arrives
uncoded and uncorrelated is indistinguishable from a transport failure outside
the platform, which is exactly the confusion section 9's non-grant exists to
prevent.

Polarity is the point of the file. A broad ``except`` is only correct if it is
*last*: every failure that already carries a documented code (401, 403, 404,
409, 422) must keep it. Those cases are asserted here alongside the 500, so a
future refactor that widens the catch cannot pass silently.

What this file does not claim: no audit row is written for a failed operation
(the audit chain is workspace-scoped and a failure can occur before the
workspace resolves), so failure auditability remains a recorded gap rather than
a proven property. ``P``'s own role and resource policy are product authority and
are asserted nowhere here.
"""
from __future__ import annotations

import sqlite3
import uuid

import pytest
from fastapi import APIRouter, FastAPI, HTTPException
from fastapi.testclient import TestClient

from api.auth import require_auth
from solspire.organisation_workspace_manager import OrganisationWorkspaceManager
from solspire.platform_product_registry import ProductRegistry
from solspire.platform_workspace_router import router

PLATFORM = "/api/platform/v1"
WORKSPACES = f"{PLATFORM}/organisation-workspaces"
MEDIA = "church-media-os"
FARM = "rhema-farm-os"
INTERNAL_CODE = "INTERNAL_ERROR"
SECRET_IN_MESSAGE = "postgres://adapter:sup3rs3cret@db.internal/platform"


class Explosion(RuntimeError):
    """A failure no layer anticipated — not an ``HTTPException`` subclass."""


@pytest.fixture
def bench(tmp_path, monkeypatch):
    import solspire.organisation_workspace_manager as workspace_module

    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(workspace_module, "_DB_PATH", str(tmp_path / "platform.db"))

    OrganisationWorkspaceManager().ensure_schema()
    ProductRegistry().ensure_schema()
    bench = Bench(tmp_path / "platform.db")
    try:
        yield bench
    finally:
        bench.close()


class Bench:
    """A composed application whose only platform routes use the real router."""

    def __init__(self, db_path) -> None:
        self.db_path = db_path
        self.identities: dict[str, dict | None] = {"current": None}
        self.owner = f"owner-{uuid.uuid4().hex[:8]}"
        self.member = f"member-{uuid.uuid4().hex[:8]}"

        app = FastAPI()
        app.include_router(router)

        # A sibling router with FastAPI's default route class. Its failure is the
        # pre-repair shape, and it proves the envelope is scoped to the platform
        # router rather than applied application-wide.
        elsewhere = APIRouter()

        @elsewhere.get("/not-the-platform")
        def _sibling_failure() -> dict:
            raise Explosion(SECRET_IN_MESSAGE)

        app.include_router(elsewhere)

        def _identity() -> dict:
            identity = self.identities["current"]
            if identity is None:
                raise HTTPException(status_code=401, detail="Authentication required")
            return identity

        app.dependency_overrides[require_auth] = _identity
        self._app = app
        self.client = TestClient(app, raise_server_exceptions=False)
        self.workspace_id = ""

    # -- identity ----------------------------------------------------------
    def act_as(self, subject: str | None) -> None:
        self.identities["current"] = (
            None if subject is None
            else {"uid": subject, "email": f"{subject}@proof.invalid", "email_verified": True}
        )

    def close(self) -> None:
        self.client.close()
        self._app.dependency_overrides.pop(require_auth, None)

    # -- fixtures ----------------------------------------------------------
    def open_workspace(self) -> str:
        self.act_as(self.owner)
        created = self.client.post(WORKSPACES, json={"display_name": "Failure Isolation"})
        assert created.status_code == 201, created.text
        self.workspace_id = created.json()["workspace"]["id"]
        return self.workspace_id

    def admit(self, subject: str, role: str) -> None:
        self.act_as(self.owner)
        invitation = self.client.post(
            f"{WORKSPACES}/{self.workspace_id}/invitations",
            json={"email": f"{subject}@proof.invalid", "role": role},
        ).json()["invitation"]
        self.act_as(subject)
        accepted = self.client.post(
            f"{PLATFORM}/invitations/{invitation['id']}/accept",
            json={"token": invitation["acceptance_token"]},
        )
        assert accepted.status_code == 200, accepted.text
        self.act_as(self.owner)

    def install(self, product_id: str, workspace_id: str | None = None) -> dict:
        self.act_as(self.owner)
        response = self.client.post(
            f"{WORKSPACES}/{workspace_id or self.workspace_id}/product-installations",
            json={"product_id": product_id},
        )
        assert response.status_code == 201, response.text
        return response.json()["installation"]

    def two_products(self) -> tuple[dict, dict]:
        self.open_workspace()
        return self.install(FARM), self.install(MEDIA)

    # -- requests ----------------------------------------------------------
    def transition(self, installation_id: str, action: str, **kwargs):
        self.act_as(self.owner)
        return self.client.post(
            f"{WORKSPACES}/{self.workspace_id}/product-installations/{installation_id}/{action}",
            json={}, **kwargs)

    def read_installation(self, product_id: str):
        self.act_as(self.owner)
        return self.client.get(
            f"{WORKSPACES}/{self.workspace_id}/product-installations/{product_id}")

    def state_of(self, product_id: str) -> str:
        response = self.read_installation(product_id)
        assert response.status_code == 200, response.text
        return response.json()["installation"]["state"]

    # -- observability -----------------------------------------------------
    def audit_rows(self) -> list[tuple[str, str | None]]:
        connection = sqlite3.connect(self.db_path)
        try:
            return connection.execute(
                "SELECT event_type, target_ref FROM workspace_audit_events ORDER BY rowid"
            ).fetchall()
        finally:
            connection.close()


@pytest.fixture
def exploding(monkeypatch):
    """Plant a failure at the definition, so every call site inherits it.

    ``ProductRegistry._transition`` is the one method every installation
    transition passes through, which is what makes a single patch a real
    transport failure rather than a test-only stub.
    """
    original = ProductRegistry._transition
    state: dict[str, set[str]] = {"ids": set()}

    def _explode(self, workspace_id, installation_id, *args, **kwargs):
        if installation_id in state["ids"]:
            raise Explosion(SECRET_IN_MESSAGE)
        return original(self, workspace_id, installation_id, *args, **kwargs)

    monkeypatch.setattr(ProductRegistry, "_transition", _explode)
    return state


# ---------------------------------------------------------------------------
# The envelope: section 6 covers *every* failure, including an unanticipated one
# ---------------------------------------------------------------------------


def test_an_unexpected_failure_returns_the_documented_envelope(bench, exploding):
    farm, _ = bench.two_products()
    exploding["ids"].add(farm["id"])

    response = bench.transition(farm["id"], "suspend")

    assert response.status_code == 500, response.text
    body = response.json()
    assert set(body) == {"error"}
    assert body["error"]["code"] == INTERNAL_CODE
    assert body["error"]["message"]
    assert body["error"]["request_id"]


def test_the_failure_is_json_not_plain_text(bench, exploding):
    farm, _ = bench.two_products()
    exploding["ids"].add(farm["id"])

    response = bench.transition(farm["id"], "suspend")

    assert response.headers["content-type"].startswith("application/json"), (
        "an adapter cannot branch on error.code when the body is text/plain")
    assert "Internal Server Error" not in response.text


def test_the_failure_response_echoes_the_correlation_id_the_caller_sent(bench, exploding):
    farm, _ = bench.two_products()
    exploding["ids"].add(farm["id"])

    response = bench.transition(farm["id"], "suspend", headers={"X-Request-Id": "REQ-isolation-1"})

    assert response.headers["x-request-id"] == "REQ-isolation-1"
    assert response.json()["error"]["request_id"] == "REQ-isolation-1"


def test_a_failure_without_a_correlation_id_still_gets_one(bench, exploding):
    farm, _ = bench.two_products()
    exploding["ids"].add(farm["id"])

    response = bench.transition(farm["id"], "suspend")

    generated = response.headers["x-request-id"]
    assert generated.startswith("REQ-")
    assert response.json()["error"]["request_id"] == generated


def test_the_failure_does_not_publish_the_exception_message(bench, exploding):
    farm, _ = bench.two_products()
    exploding["ids"].add(farm["id"])

    response = bench.transition(farm["id"], "suspend")

    assert "sup3rs3cret" not in response.text
    assert "db.internal" not in response.text
    assert response.json()["error"]["message"] != SECRET_IN_MESSAGE


@pytest.mark.parametrize(
    "prepare, expected_status, expected_code",
    [
        ("anonymous", 401, "IDENTITY_REQUIRED"),
        ("guest", 403, "WORKSPACE_FORBIDDEN"),
        ("unknown-product", 422, "PRODUCT_NOT_REGISTERED"),
        ("already-suspended", 409, "PRODUCT_INSTALLATION_CONFLICT"),
    ],
)
def test_a_failure_that_already_has_a_code_keeps_it(bench, prepare, expected_status, expected_code):
    """The broad catch is last: a documented refusal is never reclassified.

    A 500 that swallowed a 403 would turn an authorization refusal into an
    apparent outage, which is the failure this polarity assertion exists to
    prevent. Every call below is made through the client with the caller's
    identity already set, because the ``transition`` helper acts as the owner.
    """
    farm, _ = bench.two_products()

    if prepare == "anonymous":
        bench.act_as(None)
        response = bench.client.get(
            f"{WORKSPACES}/{bench.workspace_id}/product-installations")
    elif prepare == "guest":
        bench.admit(bench.member, "GUEST")
        bench.act_as(bench.member)
        response = bench.client.post(
            f"{WORKSPACES}/{bench.workspace_id}/product-installations/{farm['id']}/suspend",
            json={})
    elif prepare == "unknown-product":
        bench.act_as(bench.owner)
        response = bench.client.get(
            f"{WORKSPACES}/{bench.workspace_id}/product-installations/not-a-product")
    else:
        assert bench.transition(farm["id"], "suspend").status_code == 200
        response = bench.transition(farm["id"], "suspend")

    assert response.status_code == expected_status, response.text
    assert response.json()["error"]["code"] == expected_code
    assert response.json()["error"]["request_id"]


def test_a_validation_failure_is_still_422_with_its_own_details(bench):
    bench.two_products()
    bench.act_as(bench.owner)

    response = bench.client.post(
        f"{WORKSPACES}/{bench.workspace_id}/product-installations", json={"product_id": ""})

    assert response.status_code == 422, response.text
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_FAILED"
    assert error["details"]


# ---------------------------------------------------------------------------
# Isolation: one product's failure stays inside that product
# ---------------------------------------------------------------------------


def test_a_failing_product_leaves_the_other_product_readable(bench, exploding):
    farm, media = bench.two_products()
    exploding["ids"].add(farm["id"])

    assert bench.transition(farm["id"], "suspend").status_code == 500
    assert bench.state_of(MEDIA) == "ENABLED"


def test_a_failing_product_write_leaves_the_other_product_writable(bench, exploding):
    farm, media = bench.two_products()
    exploding["ids"].add(farm["id"])

    assert bench.transition(farm["id"], "suspend").status_code == 500
    assert bench.transition(media["id"], "suspend").status_code == 200
    assert bench.state_of(MEDIA) == "SUSPENDED"


def test_a_failed_write_leaves_its_own_row_unchanged(bench, exploding):
    farm, _ = bench.two_products()
    exploding["ids"].add(farm["id"])

    assert bench.transition(farm["id"], "suspend").status_code == 500
    assert bench.state_of(FARM) == "ENABLED"


def test_a_failed_write_creates_no_audit_event_for_either_product(bench, exploding):
    farm, media = bench.two_products()
    before = bench.audit_rows()
    exploding["ids"].add(farm["id"])

    assert bench.transition(farm["id"], "suspend").status_code == 500

    assert bench.audit_rows() == before, "a refused transition must leave no provenance trace"


def test_the_other_products_audit_attribution_is_unaffected(bench, exploding):
    farm, media = bench.two_products()
    exploding["ids"].add(farm["id"])
    assert bench.transition(farm["id"], "suspend").status_code == 500

    assert bench.transition(media["id"], "suspend").status_code == 200

    suspension_rows = [row for row in bench.audit_rows() if row[0] == "PRODUCT_SUSPENDED"]
    assert [target for _, target in suspension_rows] == [media["id"]]


def test_the_failing_product_recovers_once_the_fault_clears(bench, exploding):
    farm, _ = bench.two_products()
    exploding["ids"].add(farm["id"])
    assert bench.transition(farm["id"], "suspend").status_code == 500

    exploding["ids"].clear()
    assert bench.transition(farm["id"], "suspend").status_code == 200
    assert bench.state_of(FARM) == "SUSPENDED"


def test_a_failure_does_not_poison_a_new_workspace(bench, exploding):
    farm, _ = bench.two_products()
    exploding["ids"].add(farm["id"])
    assert bench.transition(farm["id"], "suspend").status_code == 500

    bench.act_as(bench.owner)
    created = bench.client.post(WORKSPACES, json={"display_name": "Second"})
    assert created.status_code == 201, created.text
    second = created.json()["workspace"]["id"]
    assert bench.install(FARM, second)["state"] == "ENABLED"
    assert bench.install(MEDIA, second)["state"] == "ENABLED"


# ---------------------------------------------------------------------------
# Scope: the envelope is the platform router's, not the application's
# ---------------------------------------------------------------------------


def test_a_non_platform_route_keeps_the_uncoded_shape(bench):
    """The negative control, in-suite: this is what the platform path used to do.

    A sibling router with FastAPI's default route class raises the same failure
    and must still answer ``text/plain`` with no correlation id. If this test
    ever starts seeing an envelope, the repair has leaked application-wide and
    has changed surfaces it was never scoped to touch.
    """
    response = bench.client.get("/not-the-platform")

    assert response.status_code == 500
    assert response.headers["content-type"].startswith("text/plain")
    assert "x-request-id" not in response.headers


def test_the_platform_envelope_is_not_a_vacuous_true(bench, exploding):
    """Both polarities in one measurement, so neither can be inferred.

    The same app answers the same planted failure two ways: envelope on the
    platform prefix, uncoded on the sibling route. That contrast is the property;
    either observation alone would pass on a broken detector.
    """
    farm, _ = bench.two_products()
    exploding["ids"].add(farm["id"])

    platform_response = bench.transition(farm["id"], "suspend")
    sibling_response = bench.client.get("/not-the-platform")

    assert platform_response.status_code == sibling_response.status_code == 500
    assert platform_response.json()["error"]["code"] == INTERNAL_CODE
    assert "error" not in sibling_response.text
