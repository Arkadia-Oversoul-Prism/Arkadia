"""The audit-chain gate must execute the guard, and select every input it reads.

The repository has recorded this class repeatedly: a guard no workflow executes
is decoration, and a workflow whose ``paths`` filter omits one of its guard's
inputs changes what the guard asserts without executing it. For this gate the
tempting omission is the store: the guard judges agreement between the published
rule and ``organisation_workspace_manager``'s digests, so a commit editing that
store must run the gate even though the guard file itself did not change.

The invariant is stated over every workflow that names the guard file directly,
so a second wiring is judged by the same rule and deleting this one cannot make
the assertions vacuous.
"""
from __future__ import annotations

import re
import shlex
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKFLOW_DIR = REPO_ROOT / ".github" / "workflows"
GATE_WORKFLOW = WORKFLOW_DIR / "platform-audit-chain.yml"

GUARD_SUITE = "tests/test_platform_audit_chain_verifiability.py"
WIRING_GUARD = "tests/test_platform_audit_chain_ci_wiring.py"
RULE_MODULE = "solspire/platform_audit_chain.py"
STORE_MODULE = "solspire/organisation_workspace_manager.py"
ROUTER_MODULE = "solspire/platform_workspace_router.py"
VECTORS = "tests/fixtures/audit_chain_vectors.json"

#: Everything the guard's verdict is a function of.
GUARD_INPUTS: tuple[str, ...] = (
    RULE_MODULE, STORE_MODULE, ROUTER_MODULE, GUARD_SUITE, WIRING_GUARD, VECTORS,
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
    """Tokenise every shell command a step runs, with comments dropped."""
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


def _runs_suite(document: dict, target: str) -> bool:
    """A file argument, or the directory that contains it (``pytest tests/``)."""
    directory = str(Path(target).parent) + "/"
    for _, _, step in _all_steps(document):
        if _invokes_pytest_on(step, target):
            return True
        for tokens in _commands(step):
            if any(token in (directory, directory.rstrip("/")) for token in tokens[1:]):
                return True
    return False


def _workflows_naming(target: str) -> list[Path]:
    return [path for path in sorted(WORKFLOW_DIR.glob("*.yml"))
            if any(_invokes_pytest_on(step, target) for _, _, step in _all_steps(_load(path)))]


def _filter_patterns(document: dict, event: str) -> list[str]:
    trigger = _on(document).get(event)
    if isinstance(trigger, dict):
        paths = trigger.get("paths")
        if isinstance(paths, list):
            return [str(pattern) for pattern in paths]
    return []


def _glob_to_regex(pattern: str) -> str:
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
    return any(re.match(_glob_to_regex(pattern), path) for pattern in patterns)


@pytest.fixture(scope="module")
def gate() -> dict:
    assert GATE_WORKFLOW.exists(), (
        f"{GATE_WORKFLOW.name} is missing: the published audit rule is executed by no gate")
    return _load(GATE_WORKFLOW)


# ---------------------------------------------------------------------------
# The gate exists, executes, and cannot exempt itself
# ---------------------------------------------------------------------------


def test_the_gate_is_among_the_workflows_that_execute_the_guard():
    assert GATE_WORKFLOW in _workflows_naming(GUARD_SUITE)


def test_the_gate_executes_every_guard_it_is_judged_by(gate):
    assert any(_invokes_pytest_on(step, GUARD_SUITE) for _, _, step in _all_steps(gate))
    assert any(_invokes_pytest_on(step, WIRING_GUARD) for _, _, step in _all_steps(gate))


def test_the_gate_is_a_real_execution_not_a_mention(gate):
    """``echo pytest <file>`` contains the path and runs nothing."""
    for _, _, step in _all_steps(gate):
        for command in _commands(step):
            assert not ({"echo", "cat", "true"} & set(command[:1])), command


def test_every_workflow_that_names_the_guard_selects_its_inputs(gate):
    """A workflow that executes the guard must run for a change to what it reads."""
    for path in _workflows_naming(GUARD_SUITE):
        document = _load(path)
        for event in ("pull_request", "push"):
            patterns = _filter_patterns(document, event)
            if not patterns:
                continue
            missing = [item for item in GUARD_INPUTS if not _selects(patterns, item)]
            assert not missing, f"{path.name} {event} filter omits {missing}"


def test_the_gate_is_dispatchable(gate):
    assert "workflow_dispatch" in _on(gate), (
        "without workflow_dispatch the gate cannot be re-run against an exact revision "
        "that happens not to touch its paths")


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
    missing = [item for item in GUARD_INPUTS if not _selects(patterns, item)]
    assert not missing, f"{event} filter omits {missing}"


def test_both_filters_are_identical(gate):
    assert _filter_patterns(gate, "pull_request") == _filter_patterns(gate, "push")


def test_the_gate_names_itself_in_both_filters(gate):
    for event in ("pull_request", "push"):
        assert _selects(_filter_patterns(gate, event),
                        ".github/workflows/platform-audit-chain.yml")
