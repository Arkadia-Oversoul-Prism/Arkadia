"""Pulse 64 — the register guard must be executed by a gate that also selects it.

``tests/test_programme_register_structure.py`` judges the programme register, and
``docs/programme/ARK-ECOSYSTEM-001-REGISTER.md`` is the programme's durable
memory. Measured at ``main`` ``3716ef77``, **no** workflow selected
``docs/programme/**``: ``grep -rn "docs/programme" .github/workflows/`` matched
nothing, so a change to the canonical register ran no gate at all. That is how a
17-way composition conflict and a three-way section-number collision lived there
unnoticed.

This is the executes-to-selects pair the repository has recorded repeatedly: "a
workflow executes this file" is not "a change to this file executes this
workflow". Both conditions are required, and the gate must also select **itself**,
or a rewrite of the gate escapes its own judgment.

The invariant is stated over **every** workflow that runs the guard, not against
the one file, so a second wiring is judged by the same rule and deleting this host
cannot make the assertions vacuous.
"""

from __future__ import annotations

import shlex
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"

_GUARD = "tests/test_programme_register_structure.py"
_SELF = "tests/test_programme_register_ci_wiring.py"
_DOMAIN = "docs/programme/**"
_DOMAIN_PREFIX = "docs/programme/"

_FALSEY = {"false", "${{ false }}", "0"}


def _load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _trigger(workflow: dict) -> dict:
    """The `on:` mapping. PyYAML parses the bare key `on` as the boolean True."""
    block = workflow.get(True, workflow.get("on"))
    return block if isinstance(block, dict) else {}


def _path_filter(trigger: dict, event: str) -> set[str] | None:
    block = trigger.get(event)
    if not isinstance(block, dict):
        return None
    paths = block.get("paths")
    return None if paths is None else set(paths)


def _steps(workflow: dict):
    for job_name, job in (workflow.get("jobs") or {}).items():
        for step in (job or {}).get("steps") or []:
            yield job_name, job or {}, step


def _run_lines(step: dict) -> list[list[str]]:
    """Each effective shell command, tokenised. Comments are dropped: prose is not a command."""
    run = step.get("run")
    if not isinstance(run, str):
        return []
    commands = []
    for line in run.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        try:
            tokens = shlex.split(stripped, comments=True)
        except ValueError:
            tokens = stripped.split()
        if tokens:
            commands.append(tokens)
    return commands


def _command_tokens(tokens: list[str]) -> list[str]:
    """From the invoked executable onward; leading `env` and `NAME=value` dropped."""
    i = 1 if tokens and tokens[0] == "env" else 0
    while i < len(tokens):
        head = tokens[i].split("=", 1)[0]
        if "=" in tokens[i] and head.isidentifier():
            i += 1
            continue
        break
    return tokens[i:]


def _pytest_index(tokens: list[str]) -> int | None:
    """Index of `pytest` **only when it is the invoked command word**.

    `pytest x` and `python -m pytest x` count. `echo pytest x` does not: a word that
    merely appears as an argument is not an invocation.
    """
    cmd = _command_tokens(tokens)
    for i, token in enumerate(cmd):
        if token == "pytest" or token.endswith("/pytest"):
            if i == 0 or cmd[i - 1] == "-m":
                return i
    return None


def _invokes(tokens: list[str], target: str) -> bool:
    """Whether this command runs pytest against `target` as an argument."""
    index = _pytest_index(tokens)
    if index is None:
        return False
    for arg in _command_tokens(tokens)[index + 1:]:
        if arg == target or arg.startswith(target + "::"):
            return True
    return False


def _invocations(workflow: dict) -> list[tuple[str, dict, dict]]:
    return [
        (name, job, step)
        for name, job, step in _steps(workflow)
        if any(_invokes(cmd, _GUARD) for cmd in _run_lines(step))
    ]


def _mentions(workflow: dict) -> bool:
    if any(_GUARD in str(step.get("run", "")) for _, _, step in _steps(workflow)):
        return True
    trigger = _trigger(workflow)
    for event in ("pull_request", "push"):
        if _GUARD in (_path_filter(trigger, event) or set()):
            return True
    return False


def _exemption(job: dict, step: dict) -> str | None:
    """Why an executing step could not fail the run, or None when it can."""
    if job.get("continue-on-error", False):
        return "job continue-on-error"
    if str(job.get("if", "")).strip().lower() in _FALSEY:
        return "job if: false"
    if str(step.get("if", "")).strip().lower() in _FALSEY:
        return "step if: false"
    if step.get("continue-on-error", False):
        return "step continue-on-error"
    return None


def _effective_invocations(workflow: dict) -> list[tuple[str, dict, dict]]:
    return [inv for inv in _invocations(workflow) if _exemption(inv[1], inv[2]) is None]


def _missing_selectors(trigger: dict) -> list[str]:
    """Required selectors that each declared event's path filter omits.

    Judged per event, not over the union: a `pull_request` filter that omits the guard
    is masked by a `push` filter that has it, and the pull request is where the gate
    matters most.
    """
    declared = [
        (event, paths)
        for event in ("pull_request", "push")
        for paths in [_path_filter(trigger, event)]
        if paths
    ]
    if not declared:
        return [f"no pull_request or push path filter selects {_GUARD} or {_DOMAIN}"]
    defects = []
    for event, paths in declared:
        for selector in (_GUARD, _SELF):
            if selector not in paths:
                defects.append(f"{event} paths filter omits {selector}")
        if not any(p == _DOMAIN or p.startswith(_DOMAIN_PREFIX) for p in paths):
            defects.append(f"{event} paths filter omits {_DOMAIN}")
    return defects


def _audit(workflow: dict) -> list[str]:
    """Defects that make a workflow unable to satisfy the invariant. Empty is a pass."""
    if not _mentions(workflow):
        return []
    trigger = _trigger(workflow)
    defects = []
    if not _effective_invocations(workflow):
        defects.append(
            "no effective step executes the guard (a mention is not an execution, or "
            "the step is exempted by continue-on-error / if: false)"
        )
    if "workflow_dispatch" not in trigger:
        defects.append("no workflow_dispatch: the guard cannot be run on demand")
    defects.extend(_missing_selectors(trigger))
    return defects


def _candidates() -> list[tuple[Path, dict]]:
    return [
        (path, workflow)
        for path in sorted(WORKFLOWS.glob("*.yml"))
        for workflow in [_load(path)]
        if _mentions(workflow)
    ]


# --------------------------------------------------------------------------- #
# The live wiring
# --------------------------------------------------------------------------- #

def test_some_workflow_executes_the_register_guard():
    assert [p.name for p, w in _candidates() if _effective_invocations(w)], (
        f"no workflow executes {_GUARD}: the register guard is a guard no gate runs"
    )


def test_the_dedicated_gate_is_a_candidate_and_clean():
    path = WORKFLOWS / "programme-register-integrity.yml"
    assert path.exists(), "the dedicated register gate is missing"
    assert _audit(_load(path)) == []


@pytest.mark.parametrize("path,workflow", _candidates(), ids=lambda v: getattr(v, "name", ""))
def test_every_workflow_that_runs_the_guard_satisfies_the_invariant(path, workflow):
    assert _audit(workflow) == [], f"{path.name}: {_audit(workflow)}"


def test_selection_is_not_vacuous():
    """The dedicated gate must select the domain it judges, not merely itself."""
    trigger = _trigger(_load(WORKFLOWS / "programme-register-integrity.yml"))
    for event in ("pull_request", "push"):
        paths = _path_filter(trigger, event) or set()
        assert _DOMAIN in paths
        assert _GUARD in paths and _SELF in paths


# --------------------------------------------------------------------------- #
# Negative controls — the detector must fail on each defect form
# --------------------------------------------------------------------------- #

def _minimal(run: str, **paths: object) -> dict:
    base = [_DOMAIN, _GUARD, _SELF, ".github/workflows/programme-register-integrity.yml"]
    trigger = {
        "pull_request": {"paths": base},
        "push": {"branches": ["main"], "paths": base},
        "workflow_dispatch": {},
    }
    trigger.update(paths)
    return {
        True: trigger,
        "jobs": {"g": {"steps": [{"run": run}]}},
    }


WIRED = "python -m pytest tests/test_programme_register_structure.py -q"


def test_positive_control_the_wired_shape_is_silent():
    assert _audit(_minimal(WIRED)) == []


def test_negative_control_mention_without_executing():
    assert _audit(_minimal("echo pytest tests/test_programme_register_structure.py")) != []


def test_negative_control_comment_only_mention():
    assert _audit(_minimal("# see tests/test_programme_register_structure.py")) != []


def test_negative_control_a_non_pytest_command():
    assert _audit(_minimal("node tests/test_programme_register_structure.py")) != []


@pytest.mark.parametrize("placement", ["step", "job"])
def test_negative_control_continue_on_error(placement):
    workflow = _minimal(WIRED)
    if placement == "step":
        workflow["jobs"]["g"]["steps"][0]["continue-on-error"] = True
    else:
        workflow["jobs"]["g"]["continue-on-error"] = True
    assert _audit(workflow) != []


@pytest.mark.parametrize("placement", ["step", "job"])
def test_negative_control_if_false(placement):
    workflow = _minimal(WIRED)
    if placement == "step":
        workflow["jobs"]["g"]["steps"][0]["if"] = "false"
    else:
        workflow["jobs"]["g"]["if"] = "${{ false }}"
    assert _audit(workflow) != []


def test_negative_control_missing_domain_filter():
    workflow = _minimal(WIRED, pull_request={"paths": [_GUARD, _SELF]})
    assert "pull_request paths filter omits docs/programme/**" in _audit(workflow)


def test_negative_control_missing_self_selection():
    workflow = _minimal(WIRED, push={"branches": ["main"], "paths": [_DOMAIN, _GUARD]})
    assert any("omits" in defect and _SELF in defect for defect in _audit(workflow))


def test_negative_control_not_dispatchable():
    workflow = _minimal(WIRED)
    workflow[True].pop("workflow_dispatch")
    assert _audit(workflow) != []


def test_detector_ignores_workflows_that_do_not_mention_the_guard():
    assert _audit({"on": {"pull_request": {"paths": ["api/**"]}}}) == []
