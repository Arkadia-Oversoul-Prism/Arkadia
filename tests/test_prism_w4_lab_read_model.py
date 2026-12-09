"""PRISM Workstream 4 — Engineering Lab read-only session read model (source-level).

The console's Engineering Lab surface is allowed to *observe* the Lab substrate.
It is not allowed to acquire execution or authorization authority. This guard
binds the feature-local read model to the two things that make that claim real:

  * the **backend contract** — the collection path and the session view path it
    reads must exist as ``GET`` routes on the Lab router, and the state
    vocabulary it renders must be exactly the Lab's own ``LEGAL_TRANSITIONS``
    set (a UI that invents a state is a UI that can invent a stage);
  * the **read-only ceiling** — the module must issue no mutating request, and
    must not reference the Lab's mutating endpoints at all.

The governance distinction the surface exists to preserve is
proposal != approval != execution != work event != evidence != verification !=
review/acceptance. The guard therefore also asserts that reaching the review
boundary is not rendered as acceptance.

These are source-level contracts, matching this repository's frontend-test
convention (see ``tests/test_aeas05_canonical_frontend_acceptance.py``).
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONSOLE = ROOT / "web" / "arkadia_console"
PAGE = CONSOLE / "src" / "pages" / "EngineeringLabPage.tsx"
COMPONENT = CONSOLE / "src" / "components" / "lab" / "LabSessionList.tsx"
LAB_ROUTES = ROOT / "api" / "lab_routes.py"
CONTRACTS = ROOT / "lab" / "engineering_lab" / "contracts.py"

MUTATING_METHODS = ("POST", "PUT", "PATCH", "DELETE")

#: The Lab endpoints that mutate Lab state and require a human decision. The
#: read model must not reach for any of them.
MUTATING_LAB_PATHS = ("/authorize", "/execute", "/transition", "/run-agent")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Detectors (each has a negative control below)
# ---------------------------------------------------------------------------


def mutating_calls(text: str) -> list[str]:
    """Every mutating HTTP method a module explicitly asks for."""
    return [
        m.group(1)
        for m in re.finditer(r'method\s*:\s*"([A-Z]+)"', text)
        if m.group(1) in MUTATING_METHODS
    ]


def _block(text: str, opener: str) -> str:
    """Extract the object-literal block that follows *opener*.

    Anchors on ``= {`` rather than the first ``{``, because the declaration's
    type annotation (``Record<string, { ... }>``) contains a balanced brace pair
    that a naive scan would return instead of the value.
    """
    start = text.index(opener)
    start = text.index("= {", start) + 2
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[start : i + 1]
    raise AssertionError(f"unbalanced block for {opener!r}")


def rendered_states(component: str) -> set[str]:
    """The state keys the read model maps to a governance stage."""
    block = _block(component, "const STATE_STAGE")
    return set(re.findall(r"^\s{2}([A-Z_]+):\s*\{", block, re.M))


def backend_states(contracts: str) -> set[str]:
    """The Lab's own governed session states, read from ``LEGAL_TRANSITIONS``."""
    block = _block(contracts, "LEGAL_TRANSITIONS")
    return set(re.findall(r'^\s{4}"([A-Z_]+)":', block, re.M))


# ---------------------------------------------------------------------------
# The surface is wired to the read model
# ---------------------------------------------------------------------------


def test_lab_page_renders_the_session_read_model():
    page = _read(PAGE)
    assert 'import { LabSessionList }' in page
    assert "<LabSessionList />" in page


def test_lab_page_separates_authorized_mission_controls_from_the_read_model():
    """MissionWorkspace owns the explicit acts; the diagnostic notice names what remains unwired."""
    page = _read(PAGE)
    workspace = _read(CONSOLE / "src" / "components" / "lab" / "MissionWorkspace.tsx")
    dispatch = _read(CONSOLE / "src" / "components" / "lab" / "LabWorkerDispatch.tsx")
    contract = _read(CONSOLE / "src" / "components" / "lab" / "missionContract.ts")
    disclosure = _read(CONSOLE / "src" / "components" / "lab" / "LabCapabilityDisclosure.tsx")

    # Mounted with or without props — the surface passes the shared router down.
    assert re.search(r"<MissionWorkspace(?:\s[^>]*)?/>", page), "MissionWorkspace is not mounted"
    assert "<LabSessionList />" in page
    assert "<LabCapabilityDisclosure />" in page
    assert "authorizeSession" in workspace
    assert "executeBounded" in workspace
    assert "dispatchWorker" in dispatch
    assert "executeBoundedTest" in contract
    assert "Not wired here: session transition" in disclosure
    assert "merge" in disclosure
    assert "production deployment" in disclosure


# ---------------------------------------------------------------------------
# Read-only ceiling
# ---------------------------------------------------------------------------


def test_read_model_issues_no_mutating_request():
    assert mutating_calls(_read(COMPONENT)) == []


def test_read_model_does_not_reference_the_mutating_lab_endpoints():
    component = _read(COMPONENT)
    for path in MUTATING_LAB_PATHS:
        assert path not in component, f"read model reaches for the mutating Lab path '{path}'"


def test_read_model_reads_the_declared_collection_endpoint():
    component = _read(COMPONENT)
    assert "endpoints.labSessions" in component, "the read model must use the canonical endpoint map"


def test_negative_control_detector_flags_a_mutating_read_model():
    """The detector must report the defect it exists to catch."""
    assert mutating_calls('apiRequest(p, { method: "POST", body: "{}" })') == ["POST"]
    assert mutating_calls('apiRequest(p, { method: "GET" })') == []
    assert mutating_calls("apiRequest(p)") == []


# ---------------------------------------------------------------------------
# The backend contract it binds to
# ---------------------------------------------------------------------------


def test_session_collection_and_view_are_declared_get_routes():
    routes = _read(LAB_ROUTES)
    assert '@router.get("/engineering/sessions")' in routes
    assert '@router.get("/engineering/sessions/{session_id}")' in routes


def test_read_model_view_path_is_the_backend_sub_resource():
    """The view path the component builds must be the declared sub-resource.

    The path is built inline at the ``useHydration`` call so its first argument
    is literally the registry member (the registry-contract guard requires
    ``endpoints.*``). ``endpoints.labSessions`` is the collection the backend
    declares.
    """
    component = _read(COMPONENT)
    assert 'endpoints.labSessions + "/" + encodeURIComponent(sessionId)' in component
    endpoints_ts = _read(CONSOLE / "src" / "lib" / "endpoints.ts")
    assert 'labSessions: "/api/lab/engineering/sessions"' in endpoints_ts


def test_rendered_state_vocabulary_is_the_backend_vocabulary():
    """A UI state that the substrate cannot enter would let the surface imply a
    stage the backend never granted. The sets must be identical."""
    assert rendered_states(_read(COMPONENT)) == backend_states(_read(CONTRACTS))


# ---------------------------------------------------------------------------
# Stage distinction and the review boundary
# ---------------------------------------------------------------------------


def test_governance_stages_are_visibly_distinct():
    component = _read(COMPONENT)
    for stage in ("PROPOSAL", "AUTHORIZATION", "EXECUTION", "VERIFICATION", "REVIEW", "ACCEPTANCE"):
        assert f'stage: "{stage}"' in component, f"stage '{stage}' is not distinguished"


def test_review_boundary_is_not_rendered_as_acceptance():
    component = _read(COMPONENT)
    assert "reached_review_boundary" in component
    assert "acceptance is a separate human act" in component
    # Only a human-accepted terminal maps to ACCEPTANCE.
    assert 'COMPLETED: { stage: "ACCEPTANCE"' in component


def test_unknown_state_is_reported_honestly():
    """An unrecognised state must render as unknown, not be coerced into a
    known stage."""
    component = _read(COMPONENT)
    assert 'stage: "UNKNOWN"' in component
    assert "Unrecognised state" in component


def test_negative_control_state_vocabulary_detector():
    """The vocabulary detector must see a divergent set, not always agree."""
    divergent = 'const STATE_STAGE: Record<string, unknown> = {\n  PROPOSED: { stage: "PROPOSAL" },\n};'
    assert rendered_states(divergent) == {"PROPOSED"}
    assert rendered_states(divergent) != backend_states(_read(CONTRACTS))


# ---------------------------------------------------------------------------
# Run / work-event / evidence ledger, surfaced on the Weaver page
# ---------------------------------------------------------------------------

WEAVER_PAGE = CONSOLE / "src" / "pages" / "WeaverPage.tsx"
WEAVER_ORCHESTRATION = CONSOLE / "src" / "components" / "weaver" / "WeaverOrchestration.tsx"
LAB_RUNTIME = ROOT / "lab" / "engineering_lab" / "runtime.py"


def test_weaver_page_renders_the_session_ledger():
    """The Weaver page names runs/events/evidence from a real contract rather
    than advertising an unbuilt execute view.

    The page composes `WeaverOrchestration`, which mounts the session ledger.
    The assertion follows that one hop rather than requiring the page to import
    the component directly: the requirement is that the ledger is *rendered on
    the Weaver surface*, not that it is imported by one particular file.
    """
    page = _read(WEAVER_PAGE)
    orchestration = _read(WEAVER_ORCHESTRATION)
    assert "<WeaverOrchestration />" in page, "the Weaver page does not mount its orchestration view"
    assert 'import { LabSessionList }' in orchestration
    assert "<LabSessionList />" in orchestration


def test_weaver_page_lists_the_three_record_classes():
    """Each governance record class is rendered distinctly and labelled as what
    it is, not as a later stage."""
    component = _read(COMPONENT)
    for testid in ("lab-runs", "lab-events", "lab-evidence"):
        assert f'data-testid="{testid}"' in component
    # Each class carries a distinct empty state (an empty ledger is not a failure).
    for testid in ("lab-runs-empty", "lab-events-empty", "lab-evidence-empty"):
        assert f'data-testid="{testid}"' in component
    # Evidence is explicitly not a verdict; a run is an execution record.
    assert "not a verdict" in component
    assert "is not an executed run" in component


def test_weaver_page_advertises_only_a_served_contract():
    """The advertised `contract=` string must be a served path (its parameter
    name may differ), so a page cannot advertise execution it does not perform.
    """
    import re

    from api.main import app

    advertised = re.findall(r'contract="([^"]+)"', _read(WEAVER_PAGE))
    assert advertised, "the Weaver page advertises no blocked state -- the check would be vacuous"
    served = {re.sub(r"\{[^}]*\}", "{}", p) for p in app.openapi()["paths"].keys()}
    for value in advertised:
        normalized = re.sub(r"\{[^}]*\}", "{}", value)
        assert normalized in served, f"advertised contract {value!r} is not a served path"


def test_weaver_ledger_does_not_assert_acceptance():
    """The record ledger must not render an earlier stage as acceptance."""
    component = _read(COMPONENT)
    assert "review boundary" in component
    assert "acceptance is a separate human act" in component


def test_session_view_backend_supplies_the_three_record_arrays():
    """The ledger reads `runs`/`events`/`evidence` from the session view; those
    keys must be the ones `session_view` returns."""
    view = _read(LAB_RUNTIME)
    block = view.split("def session_view", 1)[1].split("def overview", 1)[0]
    for key in ('"runs": runs', '"events": events', '"evidence": evidence'):
        assert key in block, f"session_view does not return {key!r}"



# ---------------------------------------------------------------------------
# Artifact canvas (slice 03), surfaced on the Engineering Lab page
# ---------------------------------------------------------------------------

CANVAS = CONSOLE / "src" / "components" / "lab" / "LabArtifactCanvas.tsx"


def test_lab_page_renders_the_artifact_canvas():
    page = _read(PAGE)
    assert 'import { LabArtifactCanvas }' in page
    assert "<LabArtifactCanvas />" in page


def test_canvas_reads_the_declared_artifacts_endpoint():
    component = _read(CANVAS)
    assert "endpoints.labArtifacts" in component, "the canvas must use the canonical endpoint map"


def test_canvas_issues_no_mutating_request():
    assert mutating_calls(_read(CANVAS)) == []


def test_canvas_does_not_reference_the_mutating_lab_endpoints():
    component = _read(CANVAS)
    for path in MUTATING_LAB_PATHS:
        assert path not in component, f"canvas reaches for the mutating Lab path '{path}'"


def test_canvas_renders_unavailable_content_honestly():
    """The truthfulness rule: an artifact with no captured content must render
    the backend's reason, never a fabricated placeholder."""
    component = _read(CANVAS)
    assert "unavailable_reason" in component
    assert 'data-testid="lab-canvas-unavailable"' in component
    # It must not present a false success from an empty response.
    assert "No artifacts captured" in component


def test_canvas_declares_actions_but_does_not_wire_them():
    """Declared actions are affordances, not authority; a non-interactive label
    is the honest rendering."""
    component = _read(CANVAS)
    assert "actions.join" in component
    assert "not wired" in component


# ---------------------------------------------------------------------------
# Deployed-agent registry (slice 04), surfaced on the Engineering Lab page
# ---------------------------------------------------------------------------

AGENTS = CONSOLE / "src" / "components" / "lab" / "LabAgentRegistry.tsx"


def test_lab_page_renders_the_agent_registry():
    page = _read(PAGE)
    assert 'import { LabAgentRegistry }' in page
    assert "<LabAgentRegistry />" in page


def test_agent_registry_reads_the_declared_agents_endpoint():
    component = _read(AGENTS)
    assert "endpoints.labAgents" in component


def test_agent_registry_issues_no_mutating_request():
    """Deploying an agent is a mutating act; it must not be wired here."""
    assert mutating_calls(_read(AGENTS)) == []


def test_agent_registry_does_not_reference_the_mutating_lab_endpoints():
    component = _read(AGENTS)
    for path in MUTATING_LAB_PATHS:
        assert path not in component, f"agent registry reaches for the mutating Lab path '{path}'"


def test_agent_registry_frames_capabilities_as_a_ceiling_not_a_grant():
    component = _read(AGENTS)
    assert "not a grant" in component
    assert "not authority" in component


def test_agent_registry_renders_an_empty_state():
    assert 'data-testid="lab-agents-empty"' in _read(AGENTS)


# ---------------------------------------------------------------------------
# Canonical work-loop read model (recovered capability, surfaced on Weaver)
# ---------------------------------------------------------------------------
#
# `components/lab/ExecutionLoop.tsx` described the canonical work loop but was
# imported by nothing -- a defined capability that reached no surface. The
# recovery is a feature-local read model (`LabWorkLoop`) that hydrates the loop
# from the Lab's own overview and mounts it on the Weaver page. The loop is a
# runtime *definition*, not a live run-status indicator and not an authorization.

WORK_LOOP = CONSOLE / "src" / "components" / "lab" / "LabWorkLoop.tsx"
EXECUTION_LOOP = CONSOLE / "src" / "components" / "lab" / "ExecutionLoop.tsx"


def _console_sources() -> dict[str, str]:
    """Every console source module, keyed by repo-relative path."""
    return {
        str(p.relative_to(ROOT)): p.read_text(encoding="utf-8")
        for p in CONSOLE.glob("src/**/*.ts*")
        if p.is_file()
    }


def is_imported(name: str, sources: dict[str, str]) -> bool:
    """True when some module imports the named export (its own file aside).

    Pure, so the negative control below exercises the same code the live
    assertion uses.
    """
    pattern = re.compile(r"import\s*\{[^}]*\b" + re.escape(name) + r"\b[^}]*\}\s*from")
    return any(pattern.search(src) for src in sources.values())


def test_recovered_capability_is_no_longer_orphaned():
    """The work-loop capability must be imported by the read model that mounts it.

    Before the recovery, `ExecutionLoop` was imported by nothing; this guards
    against a regression to a defined-but-unreachable component.
    """
    assert is_imported("ExecutionLoop", _console_sources()), (
        "ExecutionLoop is orphaned again -- a capability that reaches no surface"
    )


def test_negative_control_orphan_detector_flags_an_unimported_name():
    """The detector must report the defect it exists to catch."""
    assert is_imported("ExecutionLoop", {}) is False
    assert is_imported("ThisNameIsNeverImported", _console_sources()) is False
    assert is_imported("LabWorkLoop", _console_sources()) is True


def test_weaver_page_mounts_the_work_loop_read_model():
    """The work loop is rendered on the Weaver surface (via its orchestration view)."""
    page = _read(WEAVER_PAGE)
    orchestration = _read(WEAVER_ORCHESTRATION)
    assert "<WeaverOrchestration />" in page, "the Weaver page does not mount its orchestration view"
    assert "import { LabWorkLoop }" in orchestration
    assert "<LabWorkLoop />" in orchestration


def test_work_loop_reads_the_declared_overview_endpoint():
    component = _read(WORK_LOOP)
    assert "endpoints.labEngineeringOverview" in component, (
        "the work-loop read model must use the canonical endpoint map"
    )


def test_work_loop_issues_no_mutating_request():
    component = _read(WORK_LOOP)
    assert mutating_calls(component) == []


def test_work_loop_does_not_reference_the_mutating_lab_endpoints():
    component = _read(WORK_LOOP)
    for path in MUTATING_LAB_PATHS:
        assert path not in component, f"work-loop read model reaches for the mutating Lab path '{path}'"


def test_work_loop_states_it_is_a_definition_not_a_run_status():
    """Recovering the loop must not imply the pipeline has been entered, let
    alone that any stage is an approval or an execution."""
    component = _read(EXECUTION_LOOP)
    assert "runtime definition" in component.lower()
    assert "not a live run-status" in component
    assert "authorization" in component


def test_work_loop_only_renders_stages_the_backend_returned():
    """A UI that invents a stage would let the surface imply a pipeline the
    backend never declared. Only string stages from the served overview pass."""
    component = _read(WORK_LOOP)
    assert "Array.isArray(loop)" in component
    assert "typeof stage === \"string\"" in component

