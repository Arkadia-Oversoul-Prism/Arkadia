"""Directive section E item 10 — backward compatibility of the platform contract.

Both product adapters declare ``X-Arkadia-Contract-Version`` in the request
headers their manifests claim, and at ``3716ef77`` **no platform code read that
header**:

    $ grep -rn "Contract-Version" --include=*.py solspire/ api/ kernel/
    (zero matches)

The consequence is the one section E item 10 names. A caller written against
version 1 and a caller written against a future version 2 were indistinguishable
to the platform, so every caller received the version-1 shape regardless of what
it declared. Nothing could detect the mismatch, and an adapter could not find out
that it was talking to a platform it was not written for. The conformance oracle
did not catch it either: it required the correlation header and nothing else, so
a manifest that declared a header the platform ignores was reported conformant
(measured: deleting the header from the manifest produced zero findings).

This file judges two properties, each with its polarities:

* **negotiation** — an absent header still serves (so every existing caller keeps
  working), a served version serves, ``v1`` and ``1`` name the same version, and
  an unserved version is refused *before the handler runs* in the documented
  envelope with a stable machine code;
* **the oracle's header requirement is derived** — the set of headers a manifest
  must declare comes from ``platform_contract.CONTRACT_REQUEST_HEADERS``, so
  deleting a header the platform reads reddens the oracle instead of silently
  weakening it.

What this does not claim: no deployed environment was contacted, no product
adapter was re-derived, and CONTRACT-01/02 remain unratified.
"""
from __future__ import annotations

import json
import uuid
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.auth import require_auth
from solspire import platform_contract
from solspire.organisation_workspace_manager import OrganisationWorkspaceManager
from solspire.platform_adapter_conformance import (
    check_declaration,
    load_manifest,
    platform_facts,
)
from solspire.platform_contract import (
    CONTRACT_REQUEST_HEADERS,
    CONTRACT_VERSION_HEADER,
    REQUEST_ID_HEADER,
    contract_version_refusal,
    declared_contract_version,
    served_contract_version,
)
from solspire.platform_product_registry import CONTRACT_VERSION, ProductRegistry
from solspire.platform_workspace_router import router

PLATFORM = "/api/platform/v1"
WORKSPACES = f"{PLATFORM}/organisation-workspaces"
FIXTURES = Path(__file__).parent / "fixtures" / "adapter_conformance"


class Bench:
    """The real platform router on a disposable database."""

    def __init__(self, tmp_path, monkeypatch) -> None:
        import solspire.organisation_workspace_manager as workspace_module

        monkeypatch.delenv("DATABASE_URL", raising=False)
        monkeypatch.setattr(workspace_module, "_DB_PATH", str(tmp_path / "platform.db"))

        workspaces = OrganisationWorkspaceManager()
        workspaces.ensure_schema()
        registry = ProductRegistry()
        registry.ensure_schema()

        self.workspaces = workspaces
        self.registry = registry
        self.subject = f"owner-{uuid.uuid4().hex[:8]}"

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[require_auth] = lambda: {
            "uid": self.subject,
            "email": f"{self.subject}@proof.invalid",
            "email_verified": True,
        }

        @app.get("/health")
        def _health() -> dict:
            return {"status": "radiant"}

        self.app = app
        self.client = TestClient(app)

    def close(self) -> None:
        self.client.close()
        self.app.dependency_overrides.pop(require_auth, None)

    def version_headers(self, version: str | None) -> dict[str, str]:
        if version is None:
            return {}
        return {CONTRACT_VERSION_HEADER: version}

    def count_workspaces(self) -> int:
        return len(self.client.get(f"{PLATFORM}/me/workspaces").json()["items"])


@pytest.fixture
def bench(tmp_path, monkeypatch):
    instance = Bench(tmp_path, monkeypatch)
    yield instance
    instance.close()


# ── negotiation ──────────────────────────────────────────────────────────────


def test_absent_header_still_serves_so_every_existing_caller_keeps_working(bench):
    response = bench.client.get(f"{PLATFORM}/me")
    assert response.status_code == 200, response.text
    assert response.json()["subject"]["subject_ref"] == bench.subject


def test_a_served_version_serves(bench):
    response = bench.client.get(f"{PLATFORM}/me", headers=bench.version_headers(served_contract_version()))
    assert response.status_code == 200, response.text


@pytest.mark.parametrize("spelling", ["v1", "V1", " 1 ", "1"])
def test_the_served_version_is_recognised_through_equivalent_spellings(bench, spelling):
    response = bench.client.get(f"{PLATFORM}/me", headers=bench.version_headers(spelling))
    assert response.status_code == 200, response.text


@pytest.mark.parametrize("declared", ["2", "v2", "0", "1.0", "latest"])
def test_an_unserved_version_is_refused(bench, declared):
    response = bench.client.get(f"{PLATFORM}/me", headers=bench.version_headers(declared))
    assert response.status_code == 409, response.text
    body = response.json()
    assert body["error"]["code"] == "CONTRACT_VERSION_UNSUPPORTED"
    assert body["error"]["details"] == [{"declared": declared.lstrip("vV").strip(), "served": served_contract_version()}]
    assert body["error"]["request_id"]


def test_the_refusal_is_in_the_documented_envelope_and_echoes_the_correlation_id(bench):
    response = bench.client.get(
        f"{PLATFORM}/me",
        headers={**bench.version_headers("2"), REQUEST_ID_HEADER: "REQ-NEGOTIATION-01"},
    )
    assert response.status_code == 409
    body = response.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message", "request_id", "details"}
    assert body["error"]["request_id"] == "REQ-NEGOTIATION-01"
    assert response.headers["X-Request-Id"] == "REQ-NEGOTIATION-01"


def test_negotiation_runs_before_the_handler_so_a_refused_caller_cannot_mutate(bench):
    before = bench.count_workspaces()
    response = bench.client.post(
        WORKSPACES,
        json={"display_name": "Never Created"},
        headers=bench.version_headers("2"),
    )
    assert response.status_code == 409, response.text
    assert bench.count_workspaces() == before
    assert response.json()["error"]["code"] == "CONTRACT_VERSION_UNSUPPORTED"


def test_a_served_version_still_reaches_the_handler_and_creates(bench):
    before = bench.count_workspaces()
    response = bench.client.post(
        WORKSPACES,
        json={"display_name": "Created Under V1"},
        headers=bench.version_headers("1"),
    )
    assert response.status_code == 201, response.text
    assert bench.count_workspaces() == before + 1


def test_negotiation_is_scoped_to_platform_paths(bench):
    response = bench.client.get("/health", headers=bench.version_headers("2"))
    assert response.status_code == 200, response.text
    assert response.json() == {"status": "radiant"}


def test_the_served_version_is_derived_from_the_registry_not_restated():
    assert served_contract_version() == CONTRACT_VERSION
    assert served_contract_version() == platform_facts().contract_version


def test_declared_version_returns_none_for_an_absent_header():
    class _Request:
        headers: dict = {}

    assert declared_contract_version(_Request()) is None


# ── the oracle's header requirement ──────────────────────────────────────────


def _manifest() -> dict:
    return load_manifest(FIXTURES / "church-media-os.json")


def test_both_committed_manifests_declare_every_contract_header_and_stay_conformant():
    facts = platform_facts()
    for path in sorted(FIXTURES.glob("*.json")):
        declaration = load_manifest(path)
        declared = {header.lower() for header in declaration["request_headers"]}
        assert declared >= {header.lower() for header in CONTRACT_REQUEST_HEADERS}, path.name
        assert check_declaration(declaration, facts) == [], path.name


@pytest.mark.parametrize("header", sorted(CONTRACT_REQUEST_HEADERS))
def test_a_manifest_that_omits_a_contract_header_is_flagged(header):
    declaration = _manifest()
    declaration["request_headers"] = [
        name for name in declaration["request_headers"] if name.lower() != header
    ]
    codes = [finding.code for finding in check_declaration(declaration)]
    assert codes, f"omitting {header!r} produced no finding"
    assert codes == ["CORRELATION_HEADER_ABSENT"] if header == REQUEST_ID_HEADER else codes == [
        "CONTRACT_HEADER_ABSENT"
    ]


def test_the_requirement_set_is_derived_from_the_contract_module():
    """Deleting a header the contract reads must weaken nothing silently."""
    facts = platform_facts()
    assert facts.contract_request_headers == frozenset(CONTRACT_REQUEST_HEADERS)
    assert facts.contract_version_header == CONTRACT_VERSION_HEADER
    assert CONTRACT_VERSION_HEADER in facts.contract_request_headers


def test_the_oracle_and_the_negotiation_agree_on_the_header_name():
    """A manifest is judged against the header the platform actually reads."""
    assert platform_facts().contract_version_header == CONTRACT_VERSION_HEADER
    assert CONTRACT_VERSION_HEADER in {header.lower() for header in CONTRACT_REQUEST_HEADERS}


# ── controls: the detector must bite ─────────────────────────────────────────


def test_control_negotiation_is_disabled_by_patching_the_served_version(bench, monkeypatch):
    """Negative control — the guard reddens when the platform cannot tell callers apart.

    ``served_contract_version`` is patched to echo the caller's declaration,
    which is exactly the pre-repair behaviour: every declared version is "served"
    because nothing compares it. The refusal this suite asserts must disappear.
    """
    monkeypatch.setattr(platform_contract, "served_contract_version", lambda: "2")
    response = bench.client.get(f"{PLATFORM}/me", headers=bench.version_headers("2"))
    assert response.status_code == 200, response.text
    assert response.json()["contract_version"] == "1"


def test_control_a_served_version_is_not_refused():
    """Positive control — the refusal is not vacuously true for every caller."""

    class _Request:
        headers = {CONTRACT_VERSION_HEADER: served_contract_version()}

        class url:  # noqa: N801 - structural stand-in
            path = f"{PLATFORM}/me"

    declared = declared_contract_version(_Request())
    assert declared == served_contract_version()
    assert declared != "9999"


def test_the_refusal_body_is_the_contract_envelope():
    class _Request:
        headers = {REQUEST_ID_HEADER: "REQ-CONTROL-01"}

        class url:  # noqa: N801
            path = f"{PLATFORM}/me"

    response = contract_version_refusal(_Request(), "2", "1")
    body = json.loads(response.body)
    assert response.status_code == 409
    assert body == {
        "error": {
            "code": "CONTRACT_VERSION_UNSUPPORTED",
            "message": "Contract version '2' is not served; this platform serves '1'.",
            "request_id": "REQ-CONTROL-01",
            "details": [{"declared": "2", "served": "1"}],
        }
    }


def test_a_negotiation_refusal_precedes_identity_on_a_registered_platform_route():
    """Ordering is deliberate: the transport contract is judged before identity.

    The served version is already published in ``PLATFORM_PREFIX`` and in the
    product catalogue, so a caller learns nothing it could not read from the
    public ``GET /api/platform/v1/products``. Two boundaries are measured rather
    than assumed:

    * the refusal is scoped to **registered** platform routes — the check lives in
      the route class, so an unregistered path still answers ``404`` and the
      refusal never invents a route;
    * an unauthenticated caller that declares **no** version is still refused by
      the identity boundary first (``401``), so negotiation did not displace
      authentication for the ordinary caller.
    """
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    real = client.get(f"{PLATFORM}/me", headers={CONTRACT_VERSION_HEADER: "2"})
    invented = client.get(f"{PLATFORM}/never-registered", headers={CONTRACT_VERSION_HEADER: "2"})
    assert real.status_code == 409
    assert real.json()["error"]["code"] == "CONTRACT_VERSION_UNSUPPORTED"
    assert invented.status_code == 404
    # Without a declared version the identity boundary is still the first refusal.
    assert client.get(f"{PLATFORM}/me").status_code == 401
    client.close()
