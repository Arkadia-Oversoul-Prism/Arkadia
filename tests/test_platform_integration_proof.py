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
    """``_package`` only reads ``base_url``; nothing else is exercised."""

    base_url = "http://127.0.0.1:1"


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


# ── 5. the real proof, on demand ────────────────────────────────────────────


@pytest.mark.skipif(
    "ARKADIA_PROOF_PRODUCT_REPO" not in __import__("os").environ,
    reason="set ARKADIA_PROOF_PRODUCT_REPO=<product checkout> to run the operational proof",
)
def test_the_real_adapter_integrates_with_the_running_platform():
    completed = subprocess.run(
        [sys.executable, str(SCRIPT), "--product-repo",
         __import__("os").environ["ARKADIA_PROOF_PRODUCT_REPO"], "--json"],
        capture_output=True, text=True, timeout=900, check=False,
    )
    assert completed.returncode == 0, completed.stderr[-2000:]
    report = json.loads(completed.stdout)
    assert report["verdict"] == "PASS"
    assert report["summary"]["failed"] == 0
