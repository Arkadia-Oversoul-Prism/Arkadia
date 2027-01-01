"""Wiring guard for the universal Person entity suite.

`tests/test_platform_person_entity.py` is the only thing that proves an identity
is minted from a membership rather than invented, that a person carries no
authority, that the roster and self-read boundaries are enforced, and that the
six documented operations are actually served. A guard no workflow executes is
decoration, so this module holds the gate to it.

Two defect classes this repository has measured more than once are what the
detectors below exist for:

* **selection without execution** - a `paths` filter names the suite while no
  step runs it, so a change to the suite triggers a gate that judges something
  else. `tests/test_gate_filter_selection.py` states the *opposite* direction
  (execution implies selection), which a removed execution satisfies vacuously.
* **a manager with no address** - an entity module, its guard and its fixture can
  merge while the router diff is the import line alone, and every operation is a
  404 on a tree that is green because nothing read the route table.

The detectors are imported from `tests/test_solspire_route_composition_ci_wiring.py`
rather than reimplemented, so "executes" keeps meaning the same thing here: a real
`pytest` invocation as the command word, not a mention, not an `echo`, and not a
step exempted by `continue-on-error` or `if: false`.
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

GUARD = "tests/test_platform_person_ci_wiring.py"
SUITE = "tests/test_platform_person_entity.py"
#: The surface the suite judges: the entity module lives under `solspire/`, so a
#: change to it must select the gate that executes the suite.
SURFACE = "solspire/**"
EVENTS = ("pull_request", "push")


def _invokes(tokens: list[str], target: str) -> bool:
    """Whether this command really executes ``target`` with pytest.

    ``pytest <file>`` and ``python -m pytest <file>`` count; ``echo pytest <file>``
    does not, because ``pytest`` must be the invoked command word, and a node-id
    counts too. A directory argument is not credited: it is not a gate *for this
    suite*, it cannot be selected by the suite's own path, and several whole-suite
    steps in this repository are `continue-on-error` by design.
    """
    index = _pytest_command_index(tokens)
    if index is None:
        return False
    arguments = _command_tokens(tokens)[index + 1:]
    return any(
        argument == target or argument.startswith(target + "::")
        for argument in arguments
    )


def _executing_steps(workflow: dict):
    """(job_name, job, step) for steps that really run the person suite."""
    return [
        (job_name, job, step)
        for job_name, job, step in _steps(workflow)
        if any(_invokes(cmd, SUITE) for cmd in _run_lines(step))
    ]


def _hosts() -> list[tuple[str, dict]]:
    """Workflows that select or execute the suite: the set judged here."""
    hosts = []
    for path in _workflow_paths():
        workflow = _load(path)
        trigger = _trigger_block(workflow)
        selected = any(
            SUITE in (_path_filter(trigger, event) or set()) for event in EVENTS
        )
        if selected or _executing_steps(workflow):
            hosts.append((path.name, workflow))
    return hosts


def test_a_workflow_executes_the_person_entity_guard():
    hosts = [name for name, workflow in _hosts() if _executing_steps(workflow)]
    assert hosts, (
        f"no workflow executes {SUITE}: the entity's invariants are proved by a "
        "suite nothing runs"
    )


def test_every_host_executes_the_guard_it_selects():
    defects = {
        name: "selects the suite but executes it in no step"
        for name, workflow in _hosts()
        if not _executing_steps(workflow)
    }
    assert not defects, defects


def test_every_host_selects_the_suite_and_the_surface_it_judges():
    defects = {}
    for name, workflow in _hosts():
        trigger = _trigger_block(workflow)
        missing = []
        for event in EVENTS:
            paths = _path_filter(trigger, event)
            if paths is None:
                missing.append(f"{event} carries no paths filter")
                continue
            for selector in (SUITE, SURFACE):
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
                _invokes(cmd, SUITE) or _invokes(cmd, GUARD)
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
    """The dangerous shape: the suite named in a command that only echoes it."""
    workflow = _workflow(f"echo pytest {SUITE}", paths=[SUITE, SURFACE])
    assert not _executing_steps(workflow)


def test_negative_control_an_exempted_step_is_not_an_execution():
    workflow = _workflow(f"python -m pytest {SUITE} -q",
                         paths=[SUITE, SURFACE], **{"continue-on-error": True})
    executed = _executing_steps(workflow)
    assert executed, "the step must be recognised as an invocation first"
    assert all(_exemption(job, step) for _, job, step in executed)


def test_negative_control_a_directory_argument_does_not_credit_this_suite():
    workflow = _workflow("python -m pytest tests/ -q",
                         paths=[SUITE, SURFACE])
    assert not _executing_steps(workflow)


def test_positive_control_the_wired_shape_is_recognised():
    workflow = _workflow(f"python -m pytest {SUITE} -q",
                         paths=[SUITE, SURFACE])
    assert _executing_steps(workflow)
    assert _is_dispatchable(_trigger_block(workflow))
    for event in EVENTS:
        assert SUITE in _path_filter(_trigger_block(workflow), event)
