"""The runtime-observation gate must reach a verdict inside its own budget.

Measured at `main` `accd44b8` (`Canonical Render Runtime Probe`, job
`production-read-only-probe`): the two most recent `push` runs to `main` completed
`cancelled` after 621s and 629s against a `timeout-minutes: 10` cap, while the
`pull_request` runs of the same trees succeeded in 41-126s. The probe waited up to
420s for the Render deployment and then ran the inventory with no accounting of the
time left, so `push` runs were killed by the job cap and produced **no verdict and no
artifact**. A `cancelled` check is indistinguishable from a check that never ran, and
the deployment those runs were meant to observe was in fact live and sha-identical.

These tests drive the real script as a subprocess against a local stub origin. Nothing
is mocked: the stub speaks HTTP, the script's own budget arithmetic decides when it
stops, and the assertion is about the process it exits with and the artifact it leaves
behind.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
PROBE = REPO_ROOT / "scripts" / "production_runtime_probe.py"
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "canonical-render-runtime-probe.yml"
GUARD = "tests/test_production_runtime_probe_budget.py"

# Exit codes the probe documents, restated here so a silent renumbering fails.
CAPTURED, BLOCKED, IDENTITY_UNOBSERVED, BUDGET_EXHAUSTED = 0, 2, 3, 4


def _openapi(get_paths: int) -> dict:
    return {
        "openapi": "3.1.0",
        "paths": {f"/api/probe/{index}": {"get": {"operationId": f"probe{index}"}} for index in range(get_paths)},
    }


class _Origin:
    """A read-only stub standing in for the canonical origin.

    ``revision`` is what `/api/version` reports. ``inventory_delay`` slows only the
    inventoried routes, which is how a restarting deployment behaves while the capture
    is running; ``version_delay`` instead makes the revision probe itself slow, which is
    how an origin that is down or cold-starting behaves.
    """

    def __init__(self, revision: str, get_paths: int, inventory_delay: float = 0.0,
                 version_delay: float = 0.0):
        self.version = {
            "schema": "arkadia.version/v1",
            "service": "arkadia",
            "source_revision": revision,
            "revision_source": "stub",
        }
        self.document = _openapi(get_paths)
        self.inventory_delay = inventory_delay
        self.version_delay = version_delay
        self.requests = 0
        self.lock = threading.Lock()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def _handler(self):
        origin = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_GET(self):  # noqa: N802 - http.server naming
                path = self.path.split("?", 1)[0]
                with origin.lock:
                    origin.requests += 1
                if path == "/api/version":
                    time.sleep(origin.version_delay)
                    self._send(json.dumps(origin.version).encode(), "application/json")
                elif path == "/openapi.json":
                    self._send(json.dumps(origin.document).encode(), "application/json")
                elif path == "/":
                    self._send(
                        b'<!DOCTYPE html><html><head>'
                        b'<script type="module" src="/assets/index-stub.js"></script>'
                        b"</head><body>stub</body></html>",
                        "text/html",
                    )
                else:
                    if path.startswith("/api/probe/"):
                        time.sleep(origin.inventory_delay)
                    self._send(b'{"detail":"stub"}', "application/json")

            def _send(self, body: bytes, content_type: str):
                self.send_response(200)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_args):
                return

        return Handler

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_exc):
        self.server.shutdown()
        self.server.server_close()

    @property
    def origin(self) -> str:
        host, port = self.server.server_address
        return f"http://{host}:{port}"


def _run(tmp_path: Path, origin: str, *, budget: dict[str, str], event: str | None = None,
         sha: str | None = None, wall_cap: float = 90.0) -> tuple[subprocess.CompletedProcess, dict | None, float]:
    """Run the real probe against the stub; return (process, artifact, elapsed)."""
    output = tmp_path / "probe"
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": os.environ.get("HOME", "/tmp"),
        "ARKADIA_PRODUCTION_ORIGIN": origin,
        "ARKADIA_PROBE_OUTPUT": str(output),
        # Run outside the repository so the local source scan does not dominate a
        # budget that is measured in seconds. The invariant under test is the budget,
        # not the route-declaration scan.
        **budget,
    }
    if event:
        env["GITHUB_EVENT_NAME"] = event
    if sha:
        env["GITHUB_SHA"] = sha
    started = time.monotonic()
    process = subprocess.run(
        [sys.executable, str(PROBE)],
        cwd=str(tmp_path),
        env=env,
        capture_output=True,
        text=True,
        timeout=wall_cap,
    )
    elapsed = time.monotonic() - started
    artifact_path = output / "production-route-inventory.json"
    artifact = json.loads(artifact_path.read_text()) if artifact_path.exists() else None
    return process, artifact, elapsed


# --- the defect: a starved capture produced nothing ---------------------------------

def test_an_exhausted_budget_still_emits_a_verdict_and_an_artifact(tmp_path):
    """A budget that runs out mid-inventory must not become a silent kill.

    The pre-repair script had no budget at all: it ran until the job cap and left no
    artifact, which is the `cancelled` shape measured on `main`. Here the stub answers
    slowly enough that the inventory cannot finish, and the capture must still end
    with an explicit partial verdict, a written artifact, and the untouched routes
    named as untouched rather than as absent.
    """
    with _Origin(revision="a" * 40, get_paths=200, inventory_delay=0.3) as origin:
        process, artifact, elapsed = _run(
            tmp_path,
            origin.origin,
            budget={
                "ARKADIA_PROBE_DEPLOY_WAIT_SECONDS": "1",
                "ARKADIA_PROBE_INVENTORY_RESERVE_SECONDS": "3",
            },
            wall_cap=60.0,
        )

    assert process.returncode == BUDGET_EXHAUSTED, process.stdout + process.stderr
    assert artifact is not None, "an exhausted budget must still leave an artifact"
    assert artifact["budget"]["exhausted"] is True
    assert artifact["budget"]["exhausted_phase"] == "route_inventory"
    assert artifact["budget"]["declared_seconds"] == 4

    untouched = [e for e in artifact["endpoint_inventory"] if e.get("probe") == "not_probed_budget_exhausted"]
    probed = [e for e in artifact["endpoint_inventory"] if e.get("probe") == "GET"]
    assert untouched, "the routes the budget did not reach must be named, not dropped"
    assert probed, "the capture must record what it did probe"
    assert all(e["classification"] == "not_probed" for e in untouched)
    assert any("not evidence of absence" in line for line in artifact["limitations"])
    # The verdict arrived from the probe's own budget, well inside any CI job cap.
    assert elapsed < 60.0


def test_a_cold_origin_during_the_deploy_wait_still_leaves_an_artifact(tmp_path):
    """An origin that stalls the revision probe must not consume the capture.

    The reserve bounds the *wait*, but a single poll can still overrun it when the
    origin is down: `current_version()` blocks on its own 18s socket timeout. Before
    the repair that overrun landed on the job's hard cap; it now lands on an explicit
    verdict with the artifact already written.
    """
    with _Origin(revision="b" * 40, get_paths=2, version_delay=6.0) as origin:
        process, artifact, _ = _run(
            tmp_path,
            origin.origin,
            budget={
                "ARKADIA_PROBE_DEPLOY_WAIT_SECONDS": "1",
                "ARKADIA_PROBE_INVENTORY_RESERVE_SECONDS": "1",
            },
            event="push",
            sha="c" * 40,
            wall_cap=60.0,
        )

    assert process.returncode == BUDGET_EXHAUSTED, process.stdout + process.stderr
    assert artifact is not None
    assert artifact["budget"]["exhausted"] is True
    assert artifact["budget"]["exhausted_phase"] == "deploy_identity_wait"
    assert any("Budget exhausted while waiting" in line for line in artifact["limitations"])


# --- the controls: the wait must still work, and must still be bounded --------------

def test_the_deploy_wait_is_bounded_by_its_own_budget(tmp_path):
    """A deployment that never goes live yields a verdict at the wait budget.

    This is the negative control for the repair's central claim: the wait is bounded
    by `ARKADIA_PROBE_DEPLOY_WAIT_SECONDS` (the pre-repair value was a fixed 420s),
    and the capture still runs afterwards because the reserve was held back.
    """
    with _Origin(revision="d" * 40, get_paths=3) as origin:
        process, artifact, elapsed = _run(
            tmp_path,
            origin.origin,
            budget={
                "ARKADIA_PROBE_DEPLOY_WAIT_SECONDS": "3",
                "ARKADIA_PROBE_INVENTORY_RESERVE_SECONDS": "20",
            },
            event="push",
            sha="e" * 40,
            wall_cap=60.0,
        )

    assert process.returncode == IDENTITY_UNOBSERVED, process.stdout + process.stderr
    assert artifact is not None
    identity = artifact["deployment_identity"]
    assert identity["expected_revision"] == "e" * 40
    assert identity["observed_revision"] == "d" * 40
    assert identity["status"] == "mismatch_or_deploy_not_live_within_deploy_wait_budget"
    # The capture ran: the reserve survived the wait.
    assert artifact["openapi"]["path_count"] == 3
    assert elapsed < 25.0, "a bounded wait must not approach a CI job cap"


def test_a_matched_deployment_is_reported_as_matched(tmp_path):
    """Positive control: the wait loop still recognises the revision it is waiting for."""
    sha = "f" * 40
    with _Origin(revision=sha, get_paths=2) as origin:
        process, artifact, _ = _run(
            tmp_path,
            origin.origin,
            budget={
                "ARKADIA_PROBE_DEPLOY_WAIT_SECONDS": "10",
                "ARKADIA_PROBE_INVENTORY_RESERVE_SECONDS": "20",
            },
            event="push",
            sha=sha,
            wall_cap=60.0,
        )

    assert process.returncode == CAPTURED, process.stdout + process.stderr
    assert artifact["deployment_identity"]["status"] == "matched"
    assert artifact["deployment_identity"]["observed_revision"] == sha
    assert artifact["budget"]["exhausted"] is False


# --- the wiring: the gate that runs the probe must be able to hear the verdict ------

def _workflow() -> dict:
    return yaml.safe_load(WORKFLOW.read_text())


def _trigger(workflow: dict, event: str) -> dict:
    # PyYAML resolves the `on:` key to boolean True under YAML 1.1.
    triggers = workflow.get("on", workflow.get(True))
    assert isinstance(triggers, dict), f"unexpected trigger block: {triggers!r}"
    return triggers[event]


def _probe_job(workflow: dict) -> dict:
    jobs = workflow["jobs"]
    assert len(jobs) == 1, f"the probe gate has one job by design, found {sorted(jobs)}"
    return next(iter(jobs.values()))


def test_the_job_cap_leaves_room_above_the_declared_probe_budget():
    """A cap at or below the budget recreates `cancelled`, which carries no artifact.

    The budget is read from the workflow's own environment, not restated, so a change
    to either number that breaks the relationship fails here.
    """
    job = _probe_job(_workflow())
    env = job.get("env") or {}
    budget = int(env["ARKADIA_PROBE_DEPLOY_WAIT_SECONDS"]) + int(env["ARKADIA_PROBE_INVENTORY_RESERVE_SECONDS"])
    cap = int(job["timeout-minutes"]) * 60
    assert cap > budget, f"job cap {cap}s does not exceed the probe's declared {budget}s budget"
    # Measured on main: 10 minutes (600s) against a budget it could not finish.
    assert not (600 > budget and 600 == cap), "the measured pre-repair shape must fail this rule"


def test_the_gate_selects_and_executes_its_own_guard():
    """A guard no gate executes is decoration, and a filter that omits it is silent."""
    workflow = _workflow()
    for event in ("pull_request", "push"):
        assert GUARD in _trigger(workflow, event)["paths"], f"{event} filter does not select {GUARD}"
    steps = _probe_job(workflow)["steps"]
    executed = [s.get("run", "") for s in steps]
    assert any(GUARD in run and "pytest" in run for run in executed), "no step executes the guard"
