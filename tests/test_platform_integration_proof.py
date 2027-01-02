"""Guards for the operational integration proof harness.

``scripts/platform_integration_proof.py`` is the operational counterpart of the
static adapter oracle: it boots the real platform router and drives a product's own
adapter against it over HTTP. A harness that reports ``PASS`` is worth nothing unless
three things hold, so each is pinned here:

1. it cannot be aimed at a deployment (no host parameter; loopback only),
2. it refuses to run when the adapter entry point is absent (unproven, not passed),
3. its verdict is a function of its scenario results, not a constant.

The end-to-end test at the bottom runs the real proof when
``ARKADIA_PROOF_PRODUCT_REPO`` names a product checkout, and skips otherwise: a proof
that silently "passes" with no product to drive would be worse than no proof.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "platform_integration_proof.py"

REQUIRED_SCENARIOS = (
    "platform.setup",
    "platform.install",
    "adapter.discovery",
    "adapter.cross_tenant",
    "platform.foreign_workspace",
    "platform.unauthenticated",
    "adapter.revoked",
    "adapter.suspended",
    "adapter.fail_closed",
)


def _load_harness():
    spec = importlib.util.spec_from_file_location("platform_integration_proof", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def harness():
    return _load_harness()


class _StandInPlatform:
    """``_package`` reads the served-surface descriptor and nothing else."""

    base_url = "http://127.0.0.1:1"
    surface_mode = "router_stub"
    surface_target = "solspire.platform_workspace_router:router"
    operations = 92


def _scenario(name: str, verdict: str) -> dict:
    return {"scenario": name, "verdict": verdict, "assertion": "a", "observed": {},
            "detail": ""}


# ── 1. the harness cannot be aimed at a deployment ───────────────────────────


def test_the_cli_offers_no_way_to_name_a_remote_host(harness):
    with pytest.raises(SystemExit):
        harness._parse_args(["--base-url", "https://arkadia-qzu4.onrender.com",
                             "--product-repo", "."])
    assert "arkadia-qzu4" not in SCRIPT.read_text(encoding="utf-8")


def test_the_platform_always_binds_loopback(harness):
    import inspect

    source = inspect.getsource(harness.Platform.__init__)
    assert 'f"http://127.0.0.1:{self.port}"' in source
    assert "0.0.0.0" not in source
    port = harness._free_port()
    assert isinstance(port, int) and 1024 <= port <= 65535


# ── 2. an absent adapter is unproven, never passed ───────────────────────────


def test_a_missing_adapter_entrypoint_is_exit_2(tmp_path):
    completed = subprocess.run(
        [sys.executable, str(SCRIPT), "--product-repo", str(tmp_path)],
        capture_output=True, text=True, timeout=120, check=False,
    )
    assert completed.returncode == 2, completed.stderr
    assert "UNPROVEN" in completed.stderr


# ── 3. the disposable store cannot become the ambient database ──────────────


def test_the_ambient_database_url_is_removed_not_overridden(harness, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://someone@elsewhere/other")
    monkeypatch.setenv("TEST_DATABASE_URL", "postgresql://someone@elsewhere/other")
    monkeypatch.setenv("FIREBASE_SERVICE_ACCOUNT_JSON", '{"type":"service_account"}')
    monkeypatch.setenv("GOOGLE_APPLICATION_CREDENTIALS", "/tmp/creds.json")

    harness._isolate_environment("/tmp/disposable-proof-store")

    import os

    assert "DATABASE_URL" not in os.environ
    assert "TEST_DATABASE_URL" not in os.environ
    assert "FIREBASE_SERVICE_ACCOUNT_JSON" not in os.environ
    assert "GOOGLE_APPLICATION_CREDENTIALS" not in os.environ
    assert os.environ["SOLSPIRE_DATA_DIR"] == "/tmp/disposable-proof-store"


def test_a_dev_mode_report_never_claims_signature_verification(harness, tmp_path):
    report = harness._package([_scenario("x", "PASS")], _StandInPlatform(), tmp_path, "/tmp/d")
    assert "NOT verified" in report["platform"]["auth_mode"]
    assert any("signature" in item.lower() for item in report["not_claimed"])
    assert any("acceptance" in item.lower() for item in report["not_claimed"])


# ── 4. the verdict is derived, with a control per polarity ──────────────────


def test_a_failing_scenario_makes_the_whole_proof_fail(harness, tmp_path):
    report = harness._package(
        [_scenario("a", "PASS"), _scenario("b", "FAIL")], _StandInPlatform(), tmp_path, "/tmp/d")
    assert report["verdict"] == "FAIL"
    assert report["summary"]["failed"] == 1


def test_an_unproven_scenario_is_not_a_pass(harness, tmp_path):
    report = harness._package(
        [_scenario("a", "PASS"), _scenario("b", "SKIPPED")], _StandInPlatform(), tmp_path, "/tmp/d")
    assert report["verdict"] == "SKIPPED"


def test_an_all_pass_proof_is_a_pass(harness, tmp_path):
    report = harness._package(
        [_scenario("a", "PASS"), _scenario("b", "PASS")], _StandInPlatform(), tmp_path, "/tmp/d")
    assert report["verdict"] == "PASS"
    assert report["summary"] == {"passed": 2, "failed": 0, "unproven": 0, "total": 2}


def test_every_required_scenario_is_still_implemented(harness):
    source = SCRIPT.read_text(encoding="utf-8")
    missing = [name for name in REQUIRED_SCENARIOS if f'"{name}"' not in source]
    assert missing == [], f"scenario(s) no longer recorded: {missing}"


# ── 4b. which surface the proof speaks to ───────────────────────────────────


def test_the_named_application_is_served_and_its_surface_is_reported(tmp_path, monkeypatch):
    """Mechanism: a named ``module:attribute`` is served, not the router stub.

    The stub the harness used to build for itself included the platform router and
    nothing else, so the proof could pass against a revision whose *application* does
    not boot. Naming the application makes the proof answer to the boot surface.
    """
    import textwrap

    module_dir = tmp_path / "surface_control"
    module_dir.mkdir()
    (module_dir / "stand_in_app.py").write_text(textwrap.dedent('''
        from fastapi import FastAPI

        app = FastAPI()

        @app.get("/health")
        def health() -> dict:
            return {"status": "control"}
    '''), encoding="utf-8")
    monkeypatch.syspath_prepend(str(module_dir))

    harness = _load_harness()
    with harness.Platform(str(tmp_path / "store"), "stand_in_app:app") as platform:
        assert platform.surface_mode == "application"
        assert platform.surface_target == "stand_in_app:app"
        assert platform.operations == 1

        import httpx

        response = httpx.get(f"{platform.base_url}/health", timeout=10.0)
        assert response.status_code == 200
        assert response.json() == {"status": "control"}


def test_config_the_stub_mode_names_itself_and_never_the_application(harness, tmp_path):
    """No artifact may claim the application surface while the stub answered it."""
    report = harness._package([_scenario("x", "PASS")], _StandInPlatform(), tmp_path, "/tmp/d")
    assert report["platform"]["surface_mode"] == "router_stub"
    assert "api.main" not in report["platform"]["surface_target"]


def test_an_unimportable_application_is_unproven_rather_than_scored_as_the_stub(tmp_path):
    """The gate's teeth: a surface that cannot be served is exit 2, never a pass."""
    harness = _load_harness()
    with pytest.raises(harness.PlatformAppUnimportable) as missing_module:
        harness._load_asgi_app("no_such_arkadia_module:app")
    assert "could not be imported" in str(missing_module.value)

    with pytest.raises(harness.PlatformAppUnimportable) as missing_attribute:
        harness._load_asgi_app("json:not_an_application")
    assert "exposes no attribute" in str(missing_attribute.value)

    with pytest.raises(harness.PlatformAppUnimportable) as malformed:
        harness._load_asgi_app("api.main")
    assert "module:attribute" in str(malformed.value)


def test_the_cli_reports_an_unservable_application_as_unproven(tmp_path, capsys):
    """End of the same road at the CLI: exit 2 with the reason on stderr."""
    product = tmp_path / "product"
    (product / "scripts").mkdir(parents=True)
    (product / "scripts" / "arkadia-integration-proof.ts").write_text("// control\n",
                                                                     encoding="utf-8")
    (product / "src" / "lib" / "integration" / "arkadia").mkdir(parents=True)
    (product / "src" / "lib" / "integration" / "arkadia" / "contract.ts").write_text(
        'export const ARKADIA_PRODUCT_ID = "church-media-os";\n', encoding="utf-8")

    exit_code = _load_harness().main([
        "--product-repo", str(product),
        "--product", "church-media-os",
        "--platform-app", "no_such_arkadia_module:app",
    ])
    assert exit_code == 2
    assert "UNPROVEN" in capsys.readouterr().err


# ── 4c. the gate must name the application surface ──────────────────────────

WORKFLOW = REPO_ROOT / ".github" / "workflows" / "platform-adapter-conformance.yml"
APPLICATION_SURFACE = "--platform-app api.main:app"


def _integration_proof_step(text: str) -> str:
    """The step that drives the proof, or ``""`` when it is absent.

    Split on step boundaries rather than on the first line naming the script: the
    workflow's ``paths:`` filter also names it, and a detector that matched there
    would be reading the trigger list instead of the command.
    """
    steps: list[list[str]] = []
    for line in text.splitlines():
        if line.startswith("      - ") or line == "      -":
            steps.append([line])
        elif steps and (line.startswith("        ") or not line.strip()):
            steps[-1].append(line)
    for step in steps:
        block = "\n".join(step)
        # A trigger-filter entry is not a step: it names the same path and has no
        # command, so the block that is judged must carry the invocation.
        if "scripts/platform_integration_proof.py" in block and "run:" in block:
            return block
    return ""


def test_the_gate_serves_the_real_application_rather_than_the_router_stub():
    step = _integration_proof_step(WORKFLOW.read_text(encoding="utf-8"))
    assert step, "no step drives the integration proof"
    assert APPLICATION_SURFACE in step, (
        "the integration-proof gate must name the application surface; the "
        "router-scoped stub cannot observe a boot failure")


def test_the_detector_flags_a_gate_that_falls_back_to_the_stub():
    """Negative control: the pre-repair shape must be reported, not tolerated."""
    source = WORKFLOW.read_text(encoding="utf-8")
    assert APPLICATION_SURFACE in _integration_proof_step(source)
    degraded = source.replace(f"--platform-app api.main:app", "")
    assert APPLICATION_SURFACE not in _integration_proof_step(degraded)


# ── 5. the real proof, on demand ────────────────────────────────────────────


@pytest.mark.skipif(
    "ARKADIA_PROOF_PRODUCT_REPO" not in __import__("os").environ,
    reason="set ARKADIA_PROOF_PRODUCT_REPO=<product checkout> to run the operational proof",
)
def test_the_real_adapter_integrates_with_the_running_platform():
    """Both products are provable. ``ARKADIA_PROOF_PRODUCT`` selects the predicate
    set; it defaults to the harness default, and a checkout that declares a different
    product is refused as unproven rather than scored against the wrong predicates."""
    environ = __import__("os").environ
    completed = subprocess.run(
        [sys.executable, str(SCRIPT), "--product-repo",
         environ["ARKADIA_PROOF_PRODUCT_REPO"],
         "--product", environ.get("ARKADIA_PROOF_PRODUCT", "church-media-os"),
         "--json"],
        capture_output=True, text=True, timeout=900, check=False,
    )
    assert completed.returncode == 0, completed.stderr[-2000:]
    report = json.loads(completed.stdout)
    assert report["verdict"] == "PASS"
    assert report["summary"]["failed"] == 0


# ── 5a. the run must be attributable to the product it is scored as ──────────
#
# ``--product`` selects the predicate set and defaults to one product. Before this
# guard, ``--product-repo <other-product>`` scored a healthy adapter against the
# wrong predicates and reported four scenario FAILs that belonged to the harness.
# That is indistinguishable from a real integration defect, so the refusal is
# pinned here with a negative control: it must fire on the mismatch and stay
# silent on the correct pairing.


def _declaring_checkout(tmp_path: Path, product_id: str | None) -> Path:
    root = tmp_path / "product"
    contract = root / harness_declaration_path()
    contract.parent.mkdir(parents=True, exist_ok=True)
    declare = (f'export const ARKADIA_PRODUCT_ID = "{product_id}";\n'
               if product_id is not None else "export const OTHER = 1;\n")
    contract.write_text(declare, encoding="utf-8")
    return root


def harness_declaration_path():
    return Path("src") / "lib" / "integration" / "arkadia" / "contract.ts"


def test_a_product_repo_that_declares_another_product_is_refused(harness, tmp_path):
    repo = _declaring_checkout(tmp_path, "rhema-farm-os")
    reason = harness.product_mismatch(repo, "church-media-os")
    assert reason is not None
    assert "declares product 'rhema-farm-os'" in reason
    assert "--product is 'church-media-os'" in reason


def test_control_the_matching_pairing_is_not_refused(harness, tmp_path):
    repo = _declaring_checkout(tmp_path, "rhema-farm-os")
    assert harness.product_mismatch(repo, "rhema-farm-os") is None


def test_control_a_checkout_that_declares_no_product_is_refused(harness, tmp_path):
    repo = _declaring_checkout(tmp_path, None)
    reason = harness.product_mismatch(repo, "rhema-farm-os")
    assert reason is not None
    assert "does not declare ARKADIA_PRODUCT_ID" in reason


def test_the_cli_exits_2_unproven_rather_than_1_failed(harness, tmp_path):
    """A mismatch says nothing about either product, so it is UNPROVEN (exit 2)."""
    repo = _declaring_checkout(tmp_path, "rhema-farm-os")
    (repo / "scripts").mkdir(parents=True, exist_ok=True)
    (repo / "scripts" / "arkadia-integration-proof.ts").write_text("// stand-in\n",
                                                                  encoding="utf-8")
    completed = subprocess.run(
        [sys.executable, str(SCRIPT), "--product-repo", str(repo),
         "--product", "church-media-os", "--json"],
        capture_output=True, text=True, timeout=120, check=False,
    )
    assert completed.returncode == 2, completed.stderr[-800:]
    assert "UNPROVEN" in completed.stderr
    assert "refusing to score" in completed.stderr


def test_the_product_declaration_is_read_from_the_checkout_not_the_flag(harness, tmp_path):
    """The declaration the platform catalogue keys on is the one that decides."""
    media = _declaring_checkout(tmp_path / "m", "church-media-os")
    farm = _declaring_checkout(tmp_path / "f", "rhema-farm-os")
    assert harness.declared_product_id(media) == "church-media-os"
    assert harness.declared_product_id(farm) == "rhema-farm-os"
    assert harness.product_mismatch(media, "church-media-os") is None
    assert harness.product_mismatch(farm, "church-media-os") is not None


# ── 6. the farm adapter's claims, with a control per rule ───────────────────


def _farm_payload(**overrides):
    """A payload shaped like the farm adapter's, so each rule can be violated."""
    def projected(record_id, quantity, status, provenance_class, promotable):
        return {
            "universal_entity": "Production",
            "farm_record": {"id": record_id, "quantity": quantity, "quantityStatus": status},
            "provenance": {"class": provenance_class, "promotable": promotable,
                           "confirmation": "CONFIRMED" if promotable else "PENDING_HUMAN_CONFIRMATION"},
        }

    payload = {
        "integration": "arkadia-one",
        "product_id": "rhema-farm-os",
        "contract_version": "1",
        "read_only": True,
        "identity": {"binding": "VERIFIED_EMAIL", "email": "ops@rhema.example"},
        "organisation": {"workspace_id": "ws-1"},
        "workspace": {"status": "BOUND", "workspace_id": "ws-1", "installation_state": "ENABLED"},
        "divisions": [{"id": "div-aqua"}, {"id": "div-feed"}],
        "productions": [
            projected("prod-unknown", None, "UNKNOWN", "UNKNOWN", False),
            projected("prod-primary", 1200, "CONFIRMED", "PRIMARY_SOURCE", True),
            projected("prod-reconstructed", None, None, "RECONSTRUCTED", False),
            projected("prod-derived", 95, "ESTIMATED", "DERIVED", False),
        ],
        "tasks": [], "assets": [], "events": [], "deliverables": [], "approvals": [],
        "counts": {"divisions": 2, "productions": 4, "tasks": 0, "assets": 0, "events": 0,
                   "deliverables": 0, "approvals": 0, "not_promotable": 3},
        "provenance_policy": {"unknown_is_not_zero": True,
                              "promotable_requires_human_confirmation": True},
    }
    payload.update(overrides)
    return payload


def test_the_farm_predicates_accept_a_conforming_payload(harness):
    payload = _farm_payload()
    assert harness.farm_discovery_ok(payload, "ws-1", "ops@rhema.example") is True
    assert harness.farm_provenance_ok(payload) is True


def test_control_an_unknown_quantity_coerced_to_zero_is_a_defect(harness):
    payload = _farm_payload()
    payload["productions"][0]["farm_record"]["quantity"] = 0
    assert harness.farm_provenance_ok(payload) is False


def test_control_a_promoted_reconstruction_is_a_defect(harness):
    payload = _farm_payload()
    payload["productions"][2]["provenance"]["promotable"] = True
    assert harness.farm_provenance_ok(payload) is False


def test_control_a_confirmed_count_that_stops_promoting_is_a_defect(harness):
    payload = _farm_payload()
    payload["productions"][1]["provenance"]["promotable"] = False
    assert harness.farm_provenance_ok(payload) is False


def test_control_a_summary_that_disagrees_with_its_rows_is_a_defect(harness):
    payload = _farm_payload()
    payload["counts"]["not_promotable"] = 0
    assert harness.farm_discovery_ok(payload, "ws-1", "ops@rhema.example") is False


def test_control_an_unenabled_installation_is_not_a_binding(harness):
    payload = _farm_payload()
    payload["workspace"]["installation_state"] = "SUSPENDED"
    assert harness.farm_discovery_ok(payload, "ws-1", "ops@rhema.example") is False


def test_control_a_binding_to_another_workspace_is_a_defect(harness):
    payload = _farm_payload()
    assert harness.farm_discovery_ok(payload, "ws-other", "ops@rhema.example") is False


def test_control_a_different_identity_email_is_not_accepted(harness):
    payload = _farm_payload()
    assert harness.farm_discovery_ok(payload, "ws-1", "someone.else@rhema.example") is False


# ── 7. the registry and the scenario sets ───────────────────────────────────


def test_every_registered_product_declares_a_complete_entry(harness):
    assert harness.DEFAULT_PRODUCT in harness.PRODUCTS
    for product_id, entry in harness.PRODUCTS.items():
        assert set(entry) == {"entrypoint", "repository", "payload"}, product_id
        assert entry["entrypoint"].endswith(".ts"), product_id
        assert entry["payload"], product_id


def test_no_product_specific_scenario_is_shared(harness):
    """A skip list for one product must not cover the other's own scenarios."""
    media_specific = {name for name in harness.MEDIA_ADAPTER_SCENARIOS
                      if not name.startswith("platform.")}
    farm_specific = {name for name in harness.FARM_ADAPTER_SCENARIOS
                     if not name.startswith("platform.")}
    assert media_specific & farm_specific == set()
    shared = set(harness.MEDIA_ADAPTER_SCENARIOS) & set(harness.FARM_ADAPTER_SCENARIOS)
    assert shared, "the platform properties should be asserted for every product"
    assert all(name.startswith("platform.") for name in shared)


def test_every_declared_scenario_is_recorded_in_the_source(harness):
    source = SCRIPT.read_text(encoding="utf-8")
    missing = [name for name in (*harness.MEDIA_ADAPTER_SCENARIOS,
                                 *harness.FARM_ADAPTER_SCENARIOS)
               if f'"{name}"' not in source]
    assert missing == [], f"scenario(s) declared but never recorded: {missing}"


def test_a_product_specific_skip_list_cannot_hide_a_scenario(harness):
    assert harness._product_scenarios("rhema-farm-os") == harness.FARM_ADAPTER_SCENARIOS
    assert harness._product_scenarios("church-media-os") == harness.MEDIA_ADAPTER_SCENARIOS


def test_a_refusal_is_parsed_not_discarded(harness):
    """The farm adapter exits 1 with its failure code as JSON; the harness must read it."""
    source = SCRIPT.read_text(encoding="utf-8")
    assert "if completed.stdout.strip():" in source
    assert "if completed.returncode == 0 and completed.stdout.strip():" not in source
