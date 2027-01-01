"""Fitness tests for the manifest derivation tool.

The manifest the conformance oracle judges is a declaration about *another*
repository. A hand-written manifest records what someone believed, so the
oracle's verdict can only be as current as that belief. This tool derives the
declaration from the adapter's own source, which means it must be judged on the
same terms as the oracle: every check carries a negative control that feeds it
the defect it names, and a positive control proves it stays silent on a healthy
adapter.

The tool's central promise is that it never invents a value. That promise is the
first negative control below: an adapter that reads the platform's failure code
without declaring the path must produce a *gap* and no manifest, not a guess.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from solspire.platform_adapter_conformance import check_declaration, load_manifest, platform_facts

REPO_ROOT = Path(__file__).resolve().parent.parent
TOOL_PATH = REPO_ROOT / "scripts" / "derive_adapter_manifest.py"
FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "adapter_conformance"
MEDIA = FIXTURE_DIR / "church-media-os.json"
FARM = FIXTURE_DIR / "rhema-farm-os.json"

if str(REPO_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))

import derive_adapter_manifest as tool  # noqa: E402

CONTRACT_TEMPLATE = """\
export const ARKADIA_CONTRACT_VERSION = "{version}";
export const ARKADIA_PRODUCT_ID = "{product_id}";
export const ARKADIA_PLATFORM_PATH = "{platform_path}";
export const ARKADIA_CONTRACT_VERSION_HEADER = "X-Arkadia-Contract-Version";
export const ARKADIA_REQUEST_ID_HEADER = "X-Request-Id";
{envelope}export const ARKADIA_INSTALLATION_STATES = ["ENABLED", "SUSPENDED", "REVOKED"] as const;
"""

ENVELOPE_DECLARATION = (
    'export const ARKADIA_ERROR_ENVELOPE_PATH = ["error", "code"] as const;\n'
    'export const ARKADIA_ERROR_REQUEST_ID_PATH = ["error", "request_id"] as const;\n'
)

CLIENT_TEMPLATE = """\
async function getJson(token: string, path: string) {{
  return this.fetcher(`${{this.baseUrl}}${{ARKADIA_PLATFORM_PATH}}${{path}}`, {{
    method: "{method}",
    headers: {{
      authorization: `Bearer ${{token}}`,
      accept: "application/json",
      [ARKADIA_CONTRACT_VERSION_HEADER]: ARKADIA_CONTRACT_VERSION,
      [ARKADIA_REQUEST_ID_HEADER]: requestId,
    }},
  }});
}}

async getIdentity(token: string) {{
  return this.getJson(token, "/me");
}}

async getInstallation(token: string, workspaceId: string, productId: string) {{
  return this.getJson(
    token,
    `/organisation-workspaces/${{encodeURIComponent(workspaceId)}}/product-installations/${{encodeURIComponent(productId)}}`
  );
}}
"""


def _write_adapter(
    repo: Path,
    *,
    envelope: str = ENVELOPE_DECLARATION,
    method: str = "GET",
    product_id: str = "church-media-os",
    contract: str | None = None,
    client: str | None = None,
) -> Path:
    adapter = repo / "src" / "lib" / "integration" / "arkadia"
    adapter.mkdir(parents=True, exist_ok=True)
    (adapter / "contract.ts").write_text(
        contract
        if contract is not None
        else CONTRACT_TEMPLATE.format(
            version="1",
            product_id=product_id,
            platform_path="/api/platform/v1",
            envelope=envelope,
        ),
        encoding="utf-8",
    )
    (adapter / "client.ts").write_text(
        client if client is not None else CLIENT_TEMPLATE.format(method=method), encoding="utf-8"
    )
    return repo


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)


def _committed(repo: Path) -> Path:
    """A checkout the tool can bind to, so a gap is the only defect under test."""
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "proof@invalid")
    _git(repo, "config", "user.name", "proof")
    _git(repo, "remote", "add", "origin", f"https://github.com/Arkadia-Oversoul-Prism/{repo.name}.git")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "adapter")
    return repo


@pytest.fixture(scope="module")
def facts():
    return platform_facts()


@pytest.fixture()
def adapter_repo(tmp_path):
    return _committed(_write_adapter(tmp_path / "church-media-os"))


# --------------------------------------------------------------------------
# Positive control: a healthy adapter derives a complete manifest.
# --------------------------------------------------------------------------


def test_derives_every_fact_from_the_adapter_source(adapter_repo):
    result = tool.derive(adapter_repo, derived_at="2026-12-29")

    assert result.derivable, result.gaps
    manifest = result.manifest
    assert manifest["product_id"] == "church-media-os"
    assert manifest["product_repo"] == "Arkadia-Oversoul-Prism/church-media-os"
    assert len(manifest["product_commit"]) == 40
    assert manifest["platform_path"] == "/api/platform/v1"
    assert manifest["contract_version"] == "1"
    assert manifest["error_envelope_path"] == ["error", "code"]
    assert manifest["installation_states"] == ["ENABLED", "SUSPENDED", "REVOKED"]
    assert manifest["read_only"] is True
    assert manifest["derived_from"] == [
        "src/lib/integration/arkadia/contract.ts",
        "src/lib/integration/arkadia/client.ts",
    ]


def test_template_literal_endpoint_becomes_a_parameter_placeholder(adapter_repo):
    endpoints = tool.derive(adapter_repo).manifest["endpoints"]

    assert {"method": "GET", "path": "/me"} in endpoints
    assert {
        "method": "GET",
        "path": "/organisation-workspaces/{workspaceId}/product-installations/{productId}",
    } in endpoints


def test_computed_header_keys_resolve_through_the_contract_module(adapter_repo):
    headers = tool.derive(adapter_repo).manifest["request_headers"]

    assert [header.lower() for header in headers] == [
        "authorization",
        "accept",
        "x-arkadia-contract-version",
        "x-request-id",
    ]


def test_a_derived_manifest_is_conformant_against_the_platform(adapter_repo):
    """The tool's output must be judgeable, not merely well-formed."""
    assert check_declaration(tool.derive(adapter_repo).manifest, platform_facts()) == []


# --------------------------------------------------------------------------
# Negative controls: each feeds the tool the defect it must refuse to smooth.
# --------------------------------------------------------------------------


def test_an_undeclared_envelope_path_is_a_gap_and_never_a_guess(tmp_path):
    """The farm adapter's shape: the client reads a path the contract never names."""
    repo = _committed(_write_adapter(tmp_path / "rhema-farm-os", envelope="", product_id="rhema-farm-os"))

    result = tool.derive(repo)

    assert not result.derivable
    assert result.manifest == {}
    assert [gap["code"] for gap in result.gaps] == ["ERROR_ENVELOPE_PATH_UNDECLARED"]


def test_a_write_method_derives_read_only_false(tmp_path):
    repo = _committed(_write_adapter(tmp_path / "church-media-os", method="POST"))

    assert tool.derive(repo).manifest["read_only"] is False


def test_a_missing_client_module_is_a_gap_not_an_empty_manifest(tmp_path):
    repo = tmp_path / "broken"
    adapter = repo / "src" / "lib" / "integration" / "arkadia"
    adapter.mkdir(parents=True)
    (adapter / "contract.ts").write_text(ENVELOPE_DECLARATION, encoding="utf-8")

    result = tool.derive(repo)

    assert not result.derivable
    assert [gap["code"] for gap in result.gaps] == ["CLIENT_MODULE_ABSENT"]


def test_a_header_named_by_an_undefined_constant_is_a_gap(tmp_path):
    client = CLIENT_TEMPLATE.format(method="GET")
    contract = CONTRACT_TEMPLATE.format(
        version="1",
        product_id="church-media-os",
        platform_path="/api/platform/v1",
        envelope=ENVELOPE_DECLARATION,
    ).replace('export const ARKADIA_CONTRACT_VERSION_HEADER = "X-Arkadia-Contract-Version";\n', "")
    repo = _committed(_write_adapter(tmp_path / "church-media-os", contract=contract, client=client))

    gaps = [gap["code"] for gap in tool.derive(repo).gaps]

    assert "HEADER_CONSTANT_UNDEFINED" in gaps


# --------------------------------------------------------------------------
# The CLI: exit status is the verdict, and a gap writes nothing.
# --------------------------------------------------------------------------


def test_cli_exits_three_and_writes_nothing_when_the_adapter_undeclares_a_fact(tmp_path, capsys):
    repo = _committed(_write_adapter(tmp_path / "rhema-farm-os", envelope="", product_id="rhema-farm-os"))
    target = tmp_path / "manifest.json"

    assert tool.main(["--product-repo", str(repo), "--write", str(target)]) == 3
    assert "UNDERIVABLE" in capsys.readouterr().out
    assert not target.exists(), "a gap must not produce a manifest"


def test_cli_verify_is_silent_when_the_manifest_is_reproduced(adapter_repo, tmp_path, capsys):
    target = tmp_path / "manifest.json"
    assert tool.main(["--product-repo", str(adapter_repo), "--write", str(target)]) == 0
    capsys.readouterr()

    assert tool.main(["--product-repo", str(adapter_repo), "--verify", str(target)]) == 0
    assert "reproduced" in capsys.readouterr().out


def test_cli_verify_reports_drift_when_a_committed_fact_disagrees(adapter_repo, tmp_path, capsys):
    target = tmp_path / "manifest.json"
    assert tool.main(["--product-repo", str(adapter_repo), "--write", str(target)]) == 0
    committed = json.loads(target.read_text(encoding="utf-8"))
    committed["error_envelope_path"] = ["detail", "code"]
    target.write_text(json.dumps(committed), encoding="utf-8")
    capsys.readouterr()

    assert tool.main(["--product-repo", str(adapter_repo), "--verify", str(target)]) == 1
    out = capsys.readouterr().out
    assert "DRIFT" in out
    assert "error_envelope_path" in out


def test_cli_requires_a_product_repo():
    with pytest.raises(SystemExit):
        tool.main([])


def test_the_tool_needs_no_network_and_no_credential():
    source = TOOL_PATH.read_text(encoding="utf-8")

    for module in ("import requests", "import httpx", "import urllib", "import socket"):
        assert module not in source


# --------------------------------------------------------------------------
# The committed manifests: one derived and conformant, one honestly underivable.
# --------------------------------------------------------------------------


def test_the_media_manifest_records_the_revision_it_was_derived_from():
    manifest = load_manifest(MEDIA)

    assert manifest["derived_by"] == tool.TOOL_NAME
    # Re-derived 2027-01-01 from church-media-os main; the fixture previously named
    # 9a01f19a, a pull-request head that is not the product default branch.
    assert manifest["product_commit"] == "93acb10fec9466e01aef5335882129c1b4e31717"
    assert manifest["error_envelope_path"] == ["error", "code"]


def test_the_media_manifest_is_conformant():
    assert check_declaration(load_manifest(MEDIA), platform_facts()) == []


def test_the_farm_manifest_records_the_revision_it_was_derived_from():
    """Measured at ``rhema-farm-os`` ``8c6c6ac``, the revision the fixture names.

    Farm's contract module now declares ``ARKADIA_ERROR_ENVELOPE_PATH``, so the
    manifest is regenerated from the product by the same tool that derives the
    media one rather than repaired by hand.
    """
    manifest = load_manifest(FARM)

    assert manifest["derived_by"] == tool.TOOL_NAME
    # Re-derived 2027-01-01 from rhema-farm-os main; the fixture previously named
    # 01cefe36. Only the recorded revision had moved — every derived fact was unchanged.
    assert manifest["product_commit"] == "8c6c6ac8bdc12fde404cd7c346ca11f01934f3ef"
    assert manifest["error_envelope_path"] == ["error", "code"]
    assert manifest["error_request_id_path"] == ["error", "request_id"]
    assert "derivation" not in manifest, "a derived manifest must not carry a failed attempt"


def test_the_farm_manifest_is_conformant():
    assert check_declaration(load_manifest(FARM), platform_facts()) == []


def test_a_provenance_block_does_not_change_the_verdict(facts):
    """Recording provenance must not become a way to edit the judgement."""
    manifest = load_manifest(MEDIA)
    with_block = dict(manifest)
    with_block["derivation"] = {"status": "DERIVED", "tool": tool.TOOL_NAME}

    assert check_declaration(with_block, facts) == check_declaration(manifest, facts)


# --------------------------------------------------------------------------
# A successful derivation supersedes a recorded failed attempt.
# --------------------------------------------------------------------------

STALE_BLOCK = {
    "status": "UNDERIVABLE",
    "tool": "scripts/derive_adapter_manifest.py",
    "gaps": [{"code": "ERROR_ENVELOPE_PATH_UNDECLARED", "detail": "stale"}],
}


def test_write_drops_a_stale_underivable_block_and_keeps_the_pr_number(adapter_repo, tmp_path, capsys):
    target = tmp_path / "manifest.json"
    target.write_text(
        json.dumps({"derivation": STALE_BLOCK, "product_pull_request": 13}), encoding="utf-8"
    )
    capsys.readouterr()

    assert tool.main(["--product-repo", str(adapter_repo), "--write", str(target)]) == 0
    written = json.loads(target.read_text(encoding="utf-8"))

    assert "derivation" not in written
    assert written["product_pull_request"] == 13
    assert written["error_envelope_path"] == ["error", "code"]


def test_verify_rejects_a_manifest_that_claims_it_was_underivable(adapter_repo, tmp_path, capsys):
    target = tmp_path / "manifest.json"
    assert tool.main(["--product-repo", str(adapter_repo), "--write", str(target)]) == 0
    committed = json.loads(target.read_text(encoding="utf-8"))
    committed["derivation"] = STALE_BLOCK
    target.write_text(json.dumps(committed), encoding="utf-8")
    capsys.readouterr()

    assert tool.main(["--product-repo", str(adapter_repo), "--verify", str(target)]) == 1
    out = capsys.readouterr().out
    assert "DRIFT" in out
    assert "derivation.status" in out
