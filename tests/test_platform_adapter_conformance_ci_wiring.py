"""The conformance gate must execute the oracle, and select every input it reads.

This repository has recorded the same class three times: a guard that no workflow
runs is decoration, and a workflow whose ``paths`` filter omits one of its guard's
inputs changes what the guard asserts without executing it. Pulse 16 added a third
form - a ``pull_request`` filter narrowed to a base branch, so a stacked pull
request runs nothing and GitHub reports nothing.

The invariant is stated over every workflow that executes the oracle suite rather
than over one filename, so a second wiring is judged by the same rule and deleting
this one cannot make the assertions vacuous.
"""
from __future__ import annotations

import shlex
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKFLOW_DIR = REPO_ROOT / ".github" / "workflows"
GATE_WORKFLOW = WORKFLOW_DIR / "platform-adapter-conformance.yml"

ORACLE_SUITE = "tests/test_platform_adapter_conformance.py"
DERIVATION_SUITE = "tests/test_derive_adapter_manifest.py"
WIRING_GUARD = "tests/test_platform_adapter_conformance_ci_wiring.py"
PROOF_SUITE = "tests/test_platform_integration_proof.py"
PROOF_HARNESS = "scripts/platform_integration_proof.py"
PRODUCTION_ENTITY = "solspire/platform_production_entity.py"
PRODUCTION_GUARD = "tests/test_platform_production_entity.py"
EVENT_ENTITY = "solspire/platform_event_entity.py"
EVENT_GUARD = "tests/test_platform_event_entity.py"
FIXTURE_GLOB = "tests/fixtures/adapter_conformance/**"

#: Everything the oracle's verdict is a function of. A change to any of these can
#: change what the gate decides, so a commit touching one must run the gate.
GUARD_INPUTS: tuple[str, ...] = (
    "solspire/platform_adapter_conformance.py",
    "solspire/platform_contract.py",
    "solspire/platform_product_registry.py",
    "solspire/platform_workspace_router.py",
    "scripts/arkadia_adapter_conformance.py",
    "scripts/derive_adapter_manifest.py",
    ORACLE_SUITE,
    WIRING_GUARD,
    DERIVATION_SUITE,
    PROOF_SUITE,
    PROOF_HARNESS,
    PRODUCTION_ENTITY,
    PRODUCTION_GUARD,
    EVENT_ENTITY,
    EVENT_GUARD,
    FIXTURE_GLOB,
)


def _load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _on(document: dict) -> dict:
    # PyYAML parses the bare key `on` as the boolean True.
    triggers = document.get("on", document.get(True))
    return triggers if isinstance(triggers, dict) else {}


def _all_steps(document: dict):
    for job_id, job in (document.get("jobs") or {}).items():
        for step in job.get("steps") or ():
            yield job_id, job, step


def _commands(step: dict) -> list[list[str]]:
    """Tokenise every shell command a step runs, with comments dropped.

    A substring match on the step's text is not evidence of execution: a step
    whose command is ``echo pytest <file>`` contains the path and runs nothing.
    """
    script = step.get("run")
    if not isinstance(script, str):
        return []
    commands: list[list[str]] = []
    for line in script.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        try:
            tokens = shlex.split(stripped, comments=True)
        except ValueError:
            continue
        if tokens:
            commands.append(tokens)
    return commands


def _invokes_pytest_on(step: dict, target: str) -> bool:
    """True only when pytest is the *invoked* command and ``target`` its argument."""
    for tokens in _commands(step):
        if tokens[0] == "pytest":
            command_index = 0
        elif tokens[0].startswith("python") and "-m" in tokens:
            index = tokens.index("-m")
            if index + 1 >= len(tokens) or tokens[index + 1] != "pytest":
                continue
            command_index = index + 1
        else:
            continue
        arguments = tokens[command_index + 1:]
        if target in arguments or target.split("::")[0] in arguments:
            return True
    return False


def _workflows_executing(target: str) -> list[Path]:
    found = []
    for path in sorted(WORKFLOW_DIR.glob("*.yml")):
        document = _load(path)
        if any(_invokes_pytest_on(step, target) for _, _, step in _all_steps(document)):
            found.append(path)
    return found


def _filter_patterns(document: dict, event: str) -> list[str]:
    trigger = _on(document).get(event)
    if isinstance(trigger, dict):
        paths = trigger.get("paths")
        if isinstance(paths, list):
            return [str(p) for p in paths]
    return []


def _glob_to_regex(pattern: str) -> str:
    import re

    out = []
    index = 0
    while index < len(pattern):
        if pattern.startswith("**/", index):
            out.append("(?:.*/)?")
            index += 3
        elif pattern.startswith("**", index):
            out.append(".*")
            index += 2
        elif pattern[index] == "*":
            out.append("[^/]*")
            index += 1
        elif pattern[index] == "?":
            out.append("[^/]")
            index += 1
        else:
            out.append(re.escape(pattern[index]))
            index += 1
    return "^" + "".join(out) + "$"


def _selects(patterns: list[str], path: str) -> bool:
    import re

    return any(re.match(_glob_to_regex(p), path) for p in patterns)


@pytest.fixture(scope="module")
def gate() -> dict:
    assert GATE_WORKFLOW.exists(), f"{GATE_WORKFLOW.name} is missing: the oracle is executed by no gate"
    return _load(GATE_WORKFLOW)


# --------------------------------------------------------------------------
# The gate exists, executes, and is not exempted.
# --------------------------------------------------------------------------


def test_the_gate_is_the_workflow_that_executes_the_oracle():
    assert _workflows_executing(ORACLE_SUITE) == [GATE_WORKFLOW]


def test_the_gate_executes_the_wiring_guard_it_is_judged_by(gate):
    assert any(_invokes_pytest_on(step, WIRING_GUARD) for _, _, step in _all_steps(gate))


def test_the_gate_executes_the_derivation_suite_its_manifest_depends_on(gate):
    """The manifest is a derived artifact, so its derivation is part of the gate."""
    assert any(_invokes_pytest_on(step, DERIVATION_SUITE) for _, _, step in _all_steps(gate))


def test_the_gate_executes_the_operational_proof_guards(gate):
    """A proof whose guards run nowhere is decoration, however good the proof is."""
    assert any(_invokes_pytest_on(step, PROOF_SUITE) for _, _, step in _all_steps(gate))


def test_the_gate_executes_the_universal_production_entity_guard(gate):
    """A guard for a universal entity that no workflow runs is decoration.

    The entity is an input to both adapters' "project and production discovery"
    proof, so its guard belongs to this gate rather than to a new one.
    """
    assert any(
        _invokes_pytest_on(step, PRODUCTION_GUARD) for _, _, step in _all_steps(gate)
    )


def test_the_gate_executes_the_universal_event_entity_guard(gate):
    """Directive D.1 item 8 needs all eleven universal contracts; Event was last.

    A guard for a universal entity that no workflow runs is decoration, and the
    entity is what section E item 9 ("governed cross-product visibility") makes
    visible, so its guard belongs to this gate rather than to a new one.
    """
    assert any(_invokes_pytest_on(step, EVENT_GUARD) for _, _, step in _all_steps(gate))


def test_the_proof_suite_is_executed_by_this_gate_and_no_other():
    assert _workflows_executing(PROOF_SUITE) == [GATE_WORKFLOW]


def test_the_gate_is_dispatchable(gate):
    assert "workflow_dispatch" in _on(gate), (
        "without workflow_dispatch the gate cannot be re-run against an exact revision "
        "that happens not to touch its paths"
    )


def test_no_step_or_job_can_silently_exempt_the_gate(gate):
    for job_id, job, step in _all_steps(gate):
        assert job.get("continue-on-error") is not True, f"job {job_id} cannot fail"
        assert job.get("if") is not False, f"job {job_id} is disabled"
        assert step.get("continue-on-error") is not True, f"step in {job_id} cannot fail"
        assert step.get("if") is not False, f"step in {job_id} is disabled"


@pytest.mark.parametrize("event", ["pull_request", "push"])
def test_the_gate_selects_every_input_its_guard_reads(gate, event):
    patterns = _filter_patterns(gate, event)
    assert patterns, f"{event} carries no paths filter"
    missing = [path for path in GUARD_INPUTS if not _selects(patterns, path)]
    assert not missing, f"{event} filter omits {missing}: the gate would not run for a change to them"


@pytest.mark.parametrize("event", ["pull_request", "push"])
def test_both_filters_are_identical(gate, event):
    assert _filter_patterns(gate, "pull_request") == _filter_patterns(gate, "push")


def test_the_gate_names_itself_in_both_filters(gate):
    for event in ("pull_request", "push"):
        assert _selects(_filter_patterns(gate, event), ".github/workflows/platform-adapter-conformance.yml")


def test_every_committed_manifest_is_matched_by_the_fixture_glob():
    manifests = sorted((REPO_ROOT / "tests" / "fixtures" / "adapter_conformance").glob("*.json"))
    assert manifests, "no adapter manifests are committed"
    for manifest in manifests:
        relative = manifest.relative_to(REPO_ROOT).as_posix()
        assert _selects([FIXTURE_GLOB], relative), f"{relative} is not selected by {FIXTURE_GLOB}"


def test_every_declared_input_exists():
    for path in GUARD_INPUTS:
        if path.endswith("/**"):
            assert (REPO_ROOT / path[:-3]).is_dir(), f"{path} names a directory that does not exist"
        else:
            assert (REPO_ROOT / path).is_file(), f"{path} does not exist; rename the guard input with it"


def test_the_gate_selects_every_pull_request(gate):
    """A base-branch filter would leave a stacked pull request with no execution."""
    trigger = _on(gate).get("pull_request")
    if isinstance(trigger, dict):
        assert "branches" not in trigger and "branches-ignore" not in trigger


# --------------------------------------------------------------------------
# Negative controls: the guard must detect each defect form it names.
# --------------------------------------------------------------------------


def test_control_echoing_pytest_is_not_execution():
    step = {"run": "echo pytest " + ORACLE_SUITE}
    assert _invokes_pytest_on(step, ORACLE_SUITE) is False


def test_control_a_comment_is_not_execution():
    step = {"run": "# pytest " + ORACLE_SUITE}
    assert _invokes_pytest_on(step, ORACLE_SUITE) is False


def test_control_the_real_invocation_is_recognised():
    step = {"run": "python -m pytest -q " + ORACLE_SUITE}
    assert _invokes_pytest_on(step, ORACLE_SUITE) is True
    assert _invokes_pytest_on({"run": "pytest " + ORACLE_SUITE}, ORACLE_SUITE) is True


def test_control_a_dropped_input_is_detected(gate):
    patterns = [p for p in _filter_patterns(gate, "pull_request") if p != FIXTURE_GLOB]
    assert not _selects(patterns, "tests/fixtures/adapter_conformance/rhema-farm-os.json")


def test_control_the_glob_does_not_match_everything():
    assert _selects([FIXTURE_GLOB], "tests/fixtures/adapter_conformance/x.json") is True
    assert _selects([FIXTURE_GLOB], "tests/test_platform_adapter_conformance.py") is False
    assert _selects(["tests/*.py"], "tests/test_platform_adapter_conformance.py") is True
    assert _selects(["tests/*.py"], "tests/sub/test_platform_adapter_conformance.py") is False


def test_control_a_base_filtered_pull_request_trigger_is_a_defect():
    document = {"on": {"pull_request": {"branches": ["main"]}}}
    trigger = _on(document)["pull_request"]
    assert "branches" in trigger


# ── the gate must execute the proof itself, not only its guards ─────────────
#
# Until this guard, the proof job's comment said the proof "runs on demand", and
# on-demand meant never: no workflow executed it, so nothing in this repository
# could report that a real product adapter had stopped integrating with the real
# platform. Three earlier lessons in this file are the same class. The detector is
# a pure function of the workflow document so it can be fed a gate without the job
# and proved to react.

PROOF_JOB = "integration-proof"
PROOF_SCRIPT = "scripts/platform_integration_proof.py"
PRODUCT_NAMESPACE = "Arkadia-Oversoul-Prism/"


def _harness_products() -> set[str]:
    """The products the harness can score, read from the harness itself."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "_wiring_proof_harness", REPO_ROOT / PROOF_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return set(module.PRODUCTS)


def _proof_job_defects(document: dict) -> list[str]:
    """Everything wrong with executing the operational proof in this gate."""
    import re

    defects: list[str] = []
    job = (document.get("jobs") or {}).get(PROOF_JOB)
    if job is None:
        return ["the gate does not execute the operational proof at all"]

    executed = [step.get("run") for step in (job.get("steps") or [])
                if isinstance(step.get("run"), str)]
    joined = "\n".join(executed)
    if PROOF_SCRIPT not in joined:
        defects.append("the proof job never invokes the proof script")
    if "--product-repo" not in joined:
        defects.append("the proof job drives no product checkout")
    # ``--verify`` is the only path that makes a committed manifest answer to a
    # checkout. Both fixtures had drifted while every local suite stayed green
    # because nothing executed it, so the gate must execute it too.
    if "derive_adapter_manifest.py" not in joined or "--verify" not in joined:
        defects.append("the proof job never re-derives the committed manifest from the checkout")

    matrix = ((job.get("strategy") or {}).get("matrix") or {}).get("include") or []
    if not matrix:
        defects.append("the proof job drives no product")
    else:
        products = {str(entry.get("product")) for entry in matrix}
        if products != _harness_products():
            defects.append(
                f"the proof job drives {sorted(products)} but the harness scores "
                f"{sorted(_harness_products())}")
        for entry in matrix:
            revision = str(entry.get("revision") or "")
            if not re.fullmatch(r"[0-9a-f]{40}", revision):
                defects.append(f"{entry.get('product')}: revision {revision!r} is not a pinned sha")
            if not str(entry.get("repository") or "").startswith(PRODUCT_NAMESPACE):
                defects.append(f"{entry.get('product')}: repository is outside the programme")
    return defects


def test_the_gate_executes_the_operational_proof_itself():
    assert _proof_job_defects(_load(GATE_WORKFLOW)) == []


def test_control_a_gate_without_the_proof_job_is_reported():
    document = _load(GATE_WORKFLOW)
    stripped = {"jobs": {k: v for k, v in document["jobs"].items() if k != PROOF_JOB}}
    assert _proof_job_defects(stripped) == [
        "the gate does not execute the operational proof at all"]


def test_control_a_floating_revision_is_reported():
    document = _load(GATE_WORKFLOW)
    for entry in document["jobs"][PROOF_JOB]["strategy"]["matrix"]["include"]:
        entry["revision"] = "main"
    defects = _proof_job_defects(document)
    assert any("is not a pinned sha" in defect for defect in defects), defects


def test_control_a_mis_pointed_matrix_entry_is_reported():
    document = _load(GATE_WORKFLOW)
    for entry in document["jobs"][PROOF_JOB]["strategy"]["matrix"]["include"]:
        entry["product"] = "church-media-os"
    defects = _proof_job_defects(document)
    assert any("the proof job drives" in defect for defect in defects), defects


def test_control_a_job_that_never_verifies_the_manifest_is_reported():
    document = _load(GATE_WORKFLOW)
    job = document["jobs"][PROOF_JOB]
    job["steps"] = [s for s in job["steps"]
                    if "derive_adapter_manifest.py" not in str(s.get("run", ""))]
    defects = _proof_job_defects(document)
    assert any("never re-derives the committed manifest" in d for d in defects), defects
