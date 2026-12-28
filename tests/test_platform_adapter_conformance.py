"""Fitness tests for the product-adapter conformance oracle.

The oracle's job is to decide whether a product adapter's declared platform
dependencies still match the platform. A detector that reports nothing is
indistinguishable from a detector that works, so every check carries a negative
control that feeds it the defect it names, and one positive control proves the
oracle stays silent on a conformant declaration.

The two committed fixture manifests are the *measured* declarations of the two
adapter pull requests open at the time of writing. Their verdicts are pinned, so
repairing a product reddens this file until the fixture is regenerated, and a
new platform drift reddens it immediately.
"""
from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path

import pytest

from solspire.platform_adapter_conformance import (
    MANIFEST_VERSION,
    check_declaration,
    load_manifest,
    normalise_route,
    platform_facts,
    report,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "adapter_conformance"
SCRIPT_PATH = REPO_ROOT / "scripts" / "arkadia_adapter_conformance.py"

FARM = FIXTURE_DIR / "rhema-farm-os.json"
MEDIA = FIXTURE_DIR / "church-media-os.json"

CONFORMANT_INSTALLATION_PATH = (
    "/organisation-workspaces/{workspace_id}/product-installations/{product_id}"
)


@pytest.fixture(scope="module")
def facts():
    return platform_facts()


@pytest.fixture()
def declaration():
    """A declaration that is conformant against the live platform.

    Built from the committed farm manifest with the error path repaired, so the
    base case is a real adapter's shape rather than a synthetic minimum.
    """
    data = load_manifest(FARM)
    data["error_envelope_path"] = ["error", "code"]
    return data


def codes(findings):
    return sorted(finding.code for finding in findings)


# --------------------------------------------------------------------------
# The derivation itself: the oracle must read the platform, not a copy of it.
# --------------------------------------------------------------------------


def test_platform_facts_are_derived_from_the_serving_modules(facts):
    from solspire.platform_contract import PLATFORM_PREFIX, REQUEST_ID_HEADER
    from solspire.platform_product_registry import CONTRACT_VERSION, get_product_registry

    catalogue = {
        entry["product_id"]: tuple(entry["supported_contract_versions"])
        for entry in get_product_registry().catalogue()
    }
    assert facts.platform_path == PLATFORM_PREFIX
    assert facts.contract_version == CONTRACT_VERSION
    assert facts.request_id_header == REQUEST_ID_HEADER
    assert facts.products == catalogue


def test_state_derivation_yields_the_three_installation_states(facts):
    """Pins the derivation, not the value: an empty parse must not read as clean."""
    assert facts.installation_states == frozenset({"ENABLED", "SUSPENDED", "REVOKED"})


def test_error_envelope_is_the_contract_02_section_6_shape(facts):
    assert set(facts.error_envelope) == {"error"}
    assert set(facts.error_envelope["error"]) == {"code", "message", "request_id"}


@pytest.mark.parametrize(
    "route",
    ["/me", "/me/workspaces", "/products", CONFORMANT_INSTALLATION_PATH],
)
def test_every_read_endpoint_the_adapters_use_is_served(facts, route):
    assert normalise_route(route) in facts.get_routes


def test_derivation_survives_the_registry_schema_being_present():
    """The state vocabulary is read from the DDL; if the DDL moves, say so loudly."""
    import solspire.platform_product_registry as registry

    assert hasattr(registry, "_SCHEMA"), (
        "the installation-state vocabulary is derived from platform_product_registry._SCHEMA; "
        "if the DDL moved, the derivation must move with it"
    )


# --------------------------------------------------------------------------
# Positive control: silence on a conformant declaration.
# --------------------------------------------------------------------------


def test_conformant_declaration_yields_no_findings(declaration, facts):
    assert check_declaration(declaration, facts) == []


def test_endpoint_parameter_names_are_display_copy(declaration, facts):
    declaration["endpoints"] = [
        {"method": "GET", "path": "/organisation-workspaces/{workspaceId}/product-installations/{productId}"}
    ]
    assert check_declaration(declaration, facts) == []


# --------------------------------------------------------------------------
# Negative controls: one per check, each feeding it its own defect.
# --------------------------------------------------------------------------


def test_control_platform_path_mismatch(declaration, facts):
    declaration["platform_path"] = "/api/v1"
    assert codes(check_declaration(declaration, facts)) == ["PLATFORM_PATH_MISMATCH"]


def test_control_unknown_product(declaration, facts):
    declaration["product_id"] = "rhema-farm-os-v2"
    assert codes(check_declaration(declaration, facts)) == ["PRODUCT_UNKNOWN"]


def test_control_unsupported_contract_version(declaration, facts):
    declaration["contract_version"] = "2"
    assert codes(check_declaration(declaration, facts)) == ["CONTRACT_VERSION_UNSUPPORTED"]


def test_control_missing_correlation_header(declaration, facts):
    declaration["request_headers"] = ["Authorization", "Accept"]
    assert codes(check_declaration(declaration, facts)) == ["CORRELATION_HEADER_ABSENT"]


def test_control_read_only_not_declared(declaration, facts):
    declaration["read_only"] = False
    assert codes(check_declaration(declaration, facts)) == ["READ_ONLY_NOT_DECLARED"]


def test_control_write_endpoint(declaration, facts):
    declaration["endpoints"] = [
        {"method": "POST", "path": "/organisation-workspaces/{workspace_id}/product-installations"}
    ]
    assert codes(check_declaration(declaration, facts)) == ["ENDPOINT_METHOD_NOT_READ_ONLY"]


def test_control_invented_endpoint(declaration, facts):
    declaration["endpoints"] = [{"method": "GET", "path": "/api/solspire/proposals"}]
    assert codes(check_declaration(declaration, facts)) == ["ENDPOINT_NOT_SERVED"]


def test_control_pre_envelope_error_path(declaration, facts):
    declaration["error_envelope_path"] = ["detail", "code"]
    assert codes(check_declaration(declaration, facts)) == ["ERROR_ENVELOPE_PATH_UNRESOLVED"]


def test_control_error_path_that_resolves_to_a_non_string(declaration, facts):
    declaration["error_envelope_path"] = ["error"]
    assert codes(check_declaration(declaration, facts)) == ["ERROR_ENVELOPE_PATH_UNRESOLVED"]


def test_control_unknown_installation_state(declaration, facts):
    declaration["installation_states"] = ["ENABLED", "ARCHIVED"]
    assert codes(check_declaration(declaration, facts)) == ["INSTALLATION_STATE_UNKNOWN"]


def test_control_missing_field_is_malformed_not_conformant(facts):
    declaration = load_manifest(FARM)
    del declaration["error_envelope_path"]
    assert codes(check_declaration(declaration, facts)) == ["MANIFEST_INCOMPLETE"]


def test_control_unsupported_manifest_version(declaration, facts):
    declaration["manifest_version"] = "99"
    assert codes(check_declaration(declaration, facts)) == ["MANIFEST_VERSION_UNSUPPORTED"]


def test_manifest_version_constant_is_the_one_the_fixtures_carry():
    for path in (FARM, MEDIA):
        assert load_manifest(path)["manifest_version"] == MANIFEST_VERSION


# --------------------------------------------------------------------------
# The measured state of the two open adapter pull requests.
# --------------------------------------------------------------------------


@pytest.mark.parametrize("path", [FARM, MEDIA], ids=["rhema-farm-os", "church-media-os"])
def test_open_adapters_are_non_conformant_on_the_error_envelope_only(path, facts):
    """The measured defect, pinned.

    Both adapters read the failure code at ``body.detail.code``. The platform has
    emitted the CONTRACT-02 section 6 envelope ``{"error": {...}}`` since the
    envelope landed, and never emits ``detail`` on a platform route. Every
    domain machine code is therefore invisible to both adapters; they fall back
    to the status-derived code alone.

    When a product repairs this, regenerate its fixture from the new source and
    this assertion flips to ``[]``. Do not "fix" it by relaxing the oracle.
    """
    assert codes(check_declaration(load_manifest(path), facts)) == ["ERROR_ENVELOPE_PATH_UNRESOLVED"]


@pytest.mark.parametrize("path", [FARM, MEDIA], ids=["rhema-farm-os", "church-media-os"])
def test_fixture_manifests_pin_their_provenance(path):
    manifest = load_manifest(path)
    assert manifest["product_id"] == path.stem
    assert manifest["product_repo"].endswith("/" + manifest["product_id"])
    assert len(manifest["product_commit"]) == 40
    assert manifest["derived_from"], "a manifest must name the files it was derived from"


def test_report_is_a_pure_function_of_the_manifests(declaration, facts):
    data = report({str(FARM): []}, facts)
    assert data["conformant"] is True
    assert data["manifests"][0]["conformant"] is True
    assert data["platform_path"] == facts.platform_path
    assert copy.deepcopy(data) == data


# --------------------------------------------------------------------------
# The CLI is the surface a human runs, so its exit status is the verdict.
# --------------------------------------------------------------------------


def _load_cli():
    spec = importlib.util.spec_from_file_location("arkadia_adapter_conformance", SCRIPT_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_cli_exits_non_zero_on_a_non_conformant_manifest(capsys):
    assert _load_cli().main(["--manifest", str(FARM)]) == 1
    assert "ERROR_ENVELOPE_PATH_UNRESOLVED" in capsys.readouterr().out


def test_cli_exits_zero_and_reports_json_on_a_conformant_manifest(tmp_path, declaration):
    manifest = tmp_path / "conformant.json"
    manifest.write_text(json.dumps(declaration), encoding="utf-8")
    assert _load_cli().main(["--manifest", str(manifest), "--json"]) == 0


def test_cli_without_a_manifest_judges_every_fixture():
    assert _load_cli().main([]) == 1
