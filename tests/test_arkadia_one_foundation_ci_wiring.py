"""Boundary guard: the Arkadia One foundation suite must be *selected* by a gate that runs it.

``tests/test_arkadia_one_foundation_acceptance.py`` is the artifact programme
blocker 6 names as the evidence G9 review needs: one executable suite over the
directive's fifteen Deliverable-1 capabilities, including the tenant-concealment
assertion and the capability matrix.

Measured on ``main`` ``bbf6e67a``, the two conditions of the executes-to-selects
invariant came apart::

    workflow                    executes the suite   selects the suite
    provider-routing.yml        yes                  no  (neither event)
    sg-02-fe-2-v.yml            yes                  no  (neither event)

Both run ``pytest tests/`` as a whole-suite step, so the suite does execute when
those gates happen to be selected -- by some *other* path. Nothing selects it by
its own path, so a revision that edits only the suite (or this judge) triggers no
gate at all, and a repair to one of its assertions can ship with green checks that
never touched the repaired node. This is the executes-to-selects pair already
recorded for ``test_baseline_fingerprint.py``: "a workflow executes this file" is
not "a change to this file executes this workflow".

Neither broad step can be repointed at the suite: ``provider-routing``'s baseline
step and nine ``sg-02`` steps carry ``continue-on-error`` by design, because they
are reporting surfaces rather than judging ones, and the whole-suite runs also
carry pre-existing unrelated failures. So the repair is a dedicated host, not a
change to those two.

``.github/workflows/solspire-route-composition.yml`` is that host. It already
selects ``solspire/**`` (the code the suite judges), is dispatchable, runs on
``push`` to ``main``, and carries its own wiring guard, so no new workflow is
needed.

The invariant is stated over **every** workflow that both executes and selects the
suite, not against that one file, so a second wiring is judged by the same rule
and deleting this host cannot make the assertions vacuous. Properties, none
implied by another:

1. **Both conditions hold somewhere.** At least one workflow executes the suite
   *and* selects it by path. Either alone is decoration.
2. **Selected by the surface it judges.** ``solspire/**`` is in the filter, so a
   platform change that breaks the suite reaches it.
3. **Self-selected.** The suite, this judge, and the workflow itself are in the
   filter, so a rewrite of either the gate or its assertion is judged.
4. **Actually executed.** A step invokes ``pytest`` with the suite as an argument,
   or with a directory argument that contains it. A path that is merely
   *mentioned* -- echoed, commented, or named in a step that runs something else --
   is not an execution. The command word must be ``pytest`` itself (or
   ``python -m pytest``).
5. **Able to fail.** No step- or job-level ``continue-on-error`` and no
   ``if: false`` anywhere in the job.
6. **Dispatchable.** ``workflow_dispatch`` is present, so the contract can be
   executed against an exact revision without a source change under ``solspire/``.

Each detector is proven against the defect it exists to catch (negative controls)
and against the wired shape it must stay silent on, so the boundary cannot be
disarmed by editing the workflow.
"""
from __future__ import annotations

import re
import shlex
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"

GUARD = "tests/test_arkadia_one_foundation_acceptance.py"
JUDGE = "tests/test_arkadia_one_foundation_ci_wiring.py"
JUDGED_SURFACE = "solspire/**"

_FALSEY = {"false", "${{ false }}", "0"}


# ---------------------------------------------------------------------------
# Detectors — module level, so the controls exercise the code the assertions use.
# ---------------------------------------------------------------------------


def glob_to_regex(pattern: str) -> str:
    """Translate a GitHub path filter to a regex.

    ``**`` spans path separators (``solspire/**`` must match
    ``solspire/a/b.py``); ``*`` and ``?`` do not. A naive segment-count matcher
    misses the nested case.
    """
    out = []
    index = 0
    while index < len(pattern):
        char = pattern[index]
        if pattern.startswith("**/", index):
            out.append("(?:.*/)?")
            index += 3
        elif pattern.startswith("**", index):
            out.append(".*")
            index += 2
        elif char == "*":
            out.append("[^/]*")
            index += 1
        elif char == "?":
            out.append("[^/]")
            index += 1
        else:
            out.append(re.escape(char))
            index += 1
    return "^" + "".join(out) + "$"


def trigger_block(workflow: dict) -> dict | list | str:
    """The ``on:`` block. PyYAML reads a bare ``on:`` key as boolean ``True``."""
    return workflow.get("on", workflow.get(True, {}))


def selected_paths(workflow: dict, event: str) -> list[str]:
    """The path filters of one event. ``<not triggered>`` never selects anything."""
    trigger = trigger_block(workflow)
    if isinstance(trigger, list):
        return [] if event in trigger else ["<not triggered>"]
    if isinstance(trigger, str):
        return [] if trigger == event else ["<not triggered>"]
    block = trigger.get(event)
    if block is None:
        return ["<not triggered>"]
    if block == {}:
        return []
    return list(block.get("paths", []))


def selects(patterns: list[str], path: str) -> bool:
    return any(re.match(glob_to_regex(pattern), path) for pattern in patterns)


def invoked_pytest_arguments(step: dict) -> list[list[str]]:
    """Tokenised arguments of every real ``pytest`` invocation in a step.

    Comments are dropped and the command word must be ``pytest`` itself (or
    ``python -m pytest``). A detector that accepts the word ``pytest`` anywhere in
    the string passes ``echo pytest <file>``, which executes nothing.
    """
    script = step.get("run")
    if not isinstance(script, str):
        return []
    invocations = []
    for raw in script.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        try:
            tokens = shlex.split(line)
        except ValueError:
            continue
        for index, token in enumerate(tokens):
            if token == "pytest" and (index == 0 or tokens[index - 1] == "-m"):
                invocations.append(tokens[index + 1:])
                break
    return invocations


def executes(workflow: dict, path: str) -> bool:
    """Whether some step runs pytest with *path* as an argument."""
    for job in (workflow.get("jobs") or {}).values():
        for step in job.get("steps") or []:
            for arguments in invoked_pytest_arguments(step):
                if any(
                    argument == path
                    or argument.startswith(path + "::")
                    or argument.rstrip("/") == str(Path(path).parent)
                    for argument in arguments
                ):
                    return True
    return False


def unfailable(workflow: dict) -> list[str]:
    """Exemptions that let a red guard pass: ``continue-on-error`` or ``if: false``."""
    findings = []
    for name, job in (workflow.get("jobs") or {}).items():
        if job.get("continue-on-error") or str(job.get("if", "")).strip() in _FALSEY:
            findings.append(f"job {name} cannot fail the run")
        for index, step in enumerate(job.get("steps") or []):
            label = step.get("name") or f"step {index}"
            if step.get("continue-on-error") or str(step.get("if", "")).strip() in _FALSEY:
                findings.append(f"{label} cannot fail the run")
    return findings


def _loaded() -> list[tuple[Path, dict]]:
    workflows = []
    for path in sorted(WORKFLOWS.glob("*.yml")):
        try:
            workflow = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError:
            continue
        if isinstance(workflow, dict):
            workflows.append((path, workflow))
    return workflows


def executing_workflows() -> list[Path]:
    """Every workflow that actually runs the suite, measured from the files."""
    return [path for path, workflow in _loaded() if executes(workflow, GUARD)]


def selecting_workflows() -> list[Path]:
    """Every workflow whose path filter selects the suite for both events."""
    found = []
    for path, workflow in _loaded():
        if all(selects(selected_paths(workflow, event), GUARD)
               for event in ("pull_request", "push")):
            found.append(path)
    return found


def wired_workflows() -> list[Path]:
    """Workflows that both execute and select the suite. Either alone is decoration."""
    executing = set(executing_workflows())
    return [path for path in selecting_workflows() if path in executing]


# ---------------------------------------------------------------------------
# Negative controls
# ---------------------------------------------------------------------------


def test_the_selector_understands_nested_globs():
    assert selects([JUDGED_SURFACE], "solspire/platform_workspace_router.py")
    assert selects([JUDGED_SURFACE], "solspire/deep/nested/module.py")
    assert not selects([JUDGED_SURFACE], GUARD)
    assert not selects(["tests/**"], "solspire/platform_contract.py")


def test_mention_without_execution_is_not_execution():
    """The pre-fix shape: a path named in a step that runs something else."""
    workflow = {
        "jobs": {
            "j": {
                "steps": [
                    {"run": f"echo {GUARD}"},
                    {"run": f"# pytest {GUARD}"},
                    {"run": f"pytest {JUDGE}"},
                    {"run": f"grep -rn x {GUARD}"},
                ]
            }
        }
    }
    assert executes(workflow, GUARD) is False


def test_execution_is_recognised_in_both_invocation_forms():
    for command in (f"pytest {GUARD} -q", f"python -m pytest -q {GUARD}"):
        workflow = {"jobs": {"j": {"steps": [{"run": command}]}}}
        assert executes(workflow, GUARD) is True, command


def test_a_directory_argument_counts_as_execution():
    workflow = {"jobs": {"j": {"steps": [{"run": "python -m pytest tests/ -q"}]}}}
    assert executes(workflow, GUARD) is True


def test_an_exemption_is_reported_at_step_and_job_level():
    step_level = {"jobs": {"j": {"steps": [{"run": "pytest x", "continue-on-error": True}]}}}
    job_level = {"jobs": {"j": {"continue-on-error": True, "steps": [{"run": "pytest x"}]}}}
    frozen = {"jobs": {"j": {"steps": [{"run": "pytest x", "if": "false"}]}}}
    assert unfailable(step_level)
    assert unfailable(job_level)
    assert unfailable(frozen)
    assert unfailable({"jobs": {"j": {"steps": [{"run": "pytest x"}]}}}) == []


def test_an_incomplete_filter_is_detected():
    """A filter that names the judge but not the suite does not select the suite."""
    patterns = [JUDGE, ".github/workflows/solspire-route-composition.yml"]
    assert not selects(patterns, GUARD)
    assert selects(patterns + [GUARD], GUARD)


def test_execution_without_selection_is_not_wiring():
    """The measured pre-repair shape: a whole-suite step with no matching filter."""
    workflow = {
        "on": {"pull_request": {"paths": [JUDGED_SURFACE]},
               "push": {"paths": [JUDGED_SURFACE]}},
        "jobs": {"j": {"steps": [{"run": "python -m pytest tests/ -q"}]}},
    }
    assert executes(workflow, GUARD) is True
    assert selects(selected_paths(workflow, "pull_request"), GUARD) is False


# ---------------------------------------------------------------------------
# The live wiring
# ---------------------------------------------------------------------------


def test_at_least_one_gate_both_executes_and_selects_the_suite():
    """Either condition alone is decoration; the invariant is the conjunction."""
    assert executing_workflows(), "no workflow executes the Arkadia One foundation suite"
    assert selecting_workflows(), "no workflow selects the Arkadia One foundation suite"
    assert wired_workflows(), (
        "the Arkadia One foundation suite is executed by no gate that selects it, so a "
        "change to the suite triggers nothing: "
        + ", ".join(p.name for p in executing_workflows()))


@pytest.mark.parametrize("host", wired_workflows(), ids=lambda p: p.name)
def test_a_host_selects_the_suite_the_judge_and_itself(host):
    workflow = yaml.safe_load(host.read_text(encoding="utf-8"))
    relative = f".github/workflows/{host.name}"
    for event in ("pull_request", "push"):
        patterns = selected_paths(workflow, event)
        for path in (GUARD, JUDGE, relative):
            assert selects(patterns, path), f"{event} does not select {path}"


@pytest.mark.parametrize("host", wired_workflows(), ids=lambda p: p.name)
def test_a_host_selects_the_surface_the_suite_judges(host):
    workflow = yaml.safe_load(host.read_text(encoding="utf-8"))
    for event in ("pull_request", "push"):
        assert selects(selected_paths(workflow, event),
                       "solspire/platform_workspace_router.py"), event


@pytest.mark.parametrize("host", wired_workflows(), ids=lambda p: p.name)
def test_a_host_executes_the_judge_as_well_as_the_suite(host):
    workflow = yaml.safe_load(host.read_text(encoding="utf-8"))
    assert executes(workflow, GUARD)
    assert executes(workflow, JUDGE)


@pytest.mark.parametrize("host", wired_workflows(), ids=lambda p: p.name)
def test_a_host_can_fail(host):
    workflow = yaml.safe_load(host.read_text(encoding="utf-8"))
    assert unfailable(workflow) == []


@pytest.mark.parametrize("host", wired_workflows(), ids=lambda p: p.name)
def test_a_host_is_dispatchable(host):
    workflow = yaml.safe_load(host.read_text(encoding="utf-8"))
    assert "workflow_dispatch" in trigger_block(workflow)


@pytest.mark.parametrize("host", wired_workflows(), ids=lambda p: p.name)
def test_a_host_keeps_its_event_filters_symmetric(host):
    workflow = yaml.safe_load(host.read_text(encoding="utf-8"))
    assert (selected_paths(workflow, "pull_request")
            == selected_paths(workflow, "push"))
