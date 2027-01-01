"""Wiring guard for the universal Deliverable entity suite.

`tests/test_platform_deliverable_entity.py` is the only thing that proves the
entity's parent chain is workspace-scoped, that acceptance is decided by a subject
other than the submitter, and that an accepted deliverable is history rather than a
toggle. A guard no workflow executes is decoration, so this module holds the gate
to it.

Measured while this pulse's own negative control was being run: removing the
executing step from `solspire-route-composition.yml` did **not** redden
`tests/test_gate_filter_selection.py` (71 passed). That guard states
*execution implies selection*, which a removed execution satisfies vacuously - so
nothing in the suite noticed that the entity guard had stopped running. This module
is the missing direction: selection is worthless without an execution to select.

The detectors are imported from `tests/test_solspire_route_composition_ci_wiring.py`
rather than reimplemented, so "executes" keeps meaning the same thing (a real
`pytest` invocation as the command word, not a mention, not an `echo`, not a step
exempted by `continue-on-error` or `if: false`).
"""
from __future__ import annotations

import pytest

from tests.test_solspire_route_composition_ci_wiring import (
    _command_tokens,
    _exemption,
    _is_dispatchable,
    _load,
    _path_filter,
    _pytest_command_index,
    _run_lines,
    _steps,
    _trigger_block,
    _workflow_paths,
)

GUARD = "tests/test_platform_deliverable_ci_wiring.py"
SUITE = "tests/test_platform_deliverable_entity.py"
#: Every universal-entity suite the route-composition gate is required to run.
#: The gate is one surface, so the detector is stated over the set rather than
#: copied per entity: a second entity guard added to the repository must be
#: selected and executed here too, and adding one must not need a new module.
SUITES = (
    SUITE,
    "tests/test_platform_asset_entity.py",
    "tests/test_platform_resource_entity.py",
)
#: The surface the suite judges: the entity module lives under `solspire/`, so a
#: change to it must select the gate that executes the suite.
SURFACE = "solspire/**"
EVENTS = ("pull_request", "push")


def _invokes(tokens: list[str], target: str) -> bool:
    """Whether this command really executes ``target`` with pytest.

    ``pytest <file>`` and ``python -m pytest <file>`` count; ``echo pytest <file>``
    does not, because ``pytest`` must be the invoked command word, and a node-id on
    the file counts too.

    A directory argument (``pytest tests/``) deliberately does **not** count here.
    It does execute the suite, but a whole-suite step is not a *gate for this suite*:
    it cannot be selected by the suite's own path and it is not dispatchable against
    one suite, so crediting it would let the dedicated gate be deleted unnoticed.
    Several whole-suite steps in this repository are also `continue-on-error` by
    design, which is a property of a non-judging surface rather than a defect.
    """
    index = _pytest_command_index(tokens)
    if index is None:
        return False
    arguments = _command_tokens(tokens)[index + 1:]
    return any(
        argument == target or argument.startswith(target + "::")
        for argument in arguments
    )


def _executing_steps(workflow: dict, suite: str = SUITE):
    """(job_name, job, step) for steps that really run ``suite``."""
    return [
        (job_name, job, step)
        for job_name, job, step in _steps(workflow)
        if any(_invokes(cmd, suite) for cmd in _run_lines(step))
    ]


def _hosts() -> list[tuple[str, dict]]:
    """Workflows that select the suite: the set judged by this module."""
    hosts = []
    for path in _workflow_paths():
        workflow = _load(path)
        trigger = _trigger_block(workflow)
        selected = any(
            suite in (_path_filter(trigger, event) or set())
            for event in EVENTS for suite in SUITES
        )
        if selected or any(_executing_steps(workflow, suite) for suite in SUITES):
            hosts.append((path.name, workflow))
    return hosts


@pytest.mark.parametrize("suite", SUITES)
def test_a_workflow_executes_every_entity_guard(suite):
    hosts = [name for name, workflow in _hosts() if _executing_steps(workflow, suite)]
    assert hosts, (
        f"no workflow executes {suite}: the entity's invariants are proved by a "
        "suite nothing runs"
    )


@pytest.mark.parametrize("suite", SUITES)
def test_every_host_executes_the_guard_it_selects(suite):
    """Selection without execution is the defect this module exists for."""
    defects = {}
    for name, workflow in _hosts():
        if not _executing_steps(workflow, suite):
            defects[name] = f"selects {suite} but executes it in no step"
    assert not defects, defects


@pytest.mark.parametrize("suite", SUITES)
def test_every_host_selects_the_suite_and_the_surface_it_judges(suite):
    defects = {}
    for name, workflow in _hosts():
        trigger = _trigger_block(workflow)
        missing = []
        for event in EVENTS:
            paths = _path_filter(trigger, event)
            if paths is None:
                missing.append(f"{event} carries no paths filter")
                continue
            for selector in (suite, SURFACE):
                if selector not in paths:
                    missing.append(f"{event} omits {selector}")
        if missing:
            defects[name] = missing
    assert not defects, defects


def test_every_host_keeps_its_event_filters_symmetric():
    defects = {}
    for name, workflow in _hosts():
        trigger = _trigger_block(workflow)
        pull = _path_filter(trigger, "pull_request")
        push = _path_filter(trigger, "push")
        if pull is not None and push is not None and pull != push:
            defects[name] = sorted(pull ^ push)
    assert not defects, defects


def test_every_host_executes_this_guard_so_the_judge_actually_runs():
    defects = {}
    for name, workflow in _hosts():
        if not any(
            any(_invokes(cmd, GUARD) for cmd in _run_lines(step))
            for _, _, step in _steps(workflow)
        ):
            defects[name] = "executes the suite but not this wiring guard"
    assert not defects, defects


def test_every_host_can_fail():
    """An exempted step cannot redden the run, so it is not an execution."""
    defects = {}
    for name, workflow in _hosts():
        exempt = [
            f"{step.get('name') or step.get('run', '')[:40]}: {_exemption(job, step)}"
            for _, job, step in _steps(workflow)
            if _exemption(job, step) is not None
            and any(
                any(_invokes(cmd, suite) for suite in SUITES) or _invokes(cmd, GUARD)
                for cmd in _run_lines(step)
            )
        ]
        if exempt:
            defects[name] = exempt
    assert not defects, defects


def test_every_host_is_dispatchable():
    """A path-filtered gate has no execution at a revision outside its paths."""
    defects = {
        name: "no workflow_dispatch"
        for name, workflow in _hosts()
        if not _is_dispatchable(_trigger_block(workflow))
    }
    assert not defects, defects


# ---------------------------------------------------------------------------
# The detectors, proved able to fail
# ---------------------------------------------------------------------------


def _workflow(run: str, *, paths=(), dispatch: bool = True, **job) -> dict:
    trigger: dict = {"pull_request": {"paths": list(paths)},
                     "push": {"paths": list(paths)}}
    if dispatch:
        trigger["workflow_dispatch"] = None
    return {"on": trigger, "jobs": {"gate": {"steps": [{"run": run}], **job}}}


def test_negative_control_a_mention_is_not_an_execution():
    """The pre-repair shape: the suite named, nothing run."""
    workflow = _workflow(f"echo pytest {SUITE}", paths=[SUITE, SURFACE])
    assert not _executing_steps(workflow)


def test_negative_control_an_exempted_step_is_not_an_execution():
    workflow = _workflow(f"python -m pytest {SUITE} -q",
                         paths=[SUITE, SURFACE], **{"continue-on-error": True})
    executed = _executing_steps(workflow)
    assert executed, "the step must be recognised as an invocation first"
    assert all(_exemption(job, step) for _, job, step in executed)


def test_positive_control_the_wired_shape_is_recognised():
    workflow = _workflow(f"python -m pytest {SUITE} -q",
                         paths=[SUITE, SURFACE])
    assert _executing_steps(workflow)
    assert _is_dispatchable(_trigger_block(workflow))
    for event in EVENTS:
        assert SUITE in _path_filter(_trigger_block(workflow), event)
