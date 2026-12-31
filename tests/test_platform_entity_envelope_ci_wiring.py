"""Boundary guard: the entity-envelope oracle must be executed by a gate that selects it.

``tests/test_platform_entity_envelope.py`` is the only thing asserting that every
platform entity publishes the universal envelope, so a revision that deletes its
step from ``.github/workflows/solspire-route-composition.yml`` would leave the
oracle unexecuted and ``main`` green - the defect class this repository has
already recorded twice ("a guard no workflow executes is decoration").

The detectors are **imported from the foundation wiring guard** rather than
copied. A second hand-maintained copy of the glob translation, the pytest
tokeniser and the exemption check is a copy that drifts, and a drifted copy makes
this file's assertions vacuous while still passing.

Properties, none implied by another:

1. **Both conditions hold somewhere.** At least one workflow executes the oracle
   *and* selects it by path. Either alone is decoration.
2. **Every executing workflow also selects it**, so a second wiring cannot be
   added without its own filter and the filter cannot be dropped from the one
   that exists.
3. **The executing gate can fail.** No step- or job-level ``continue-on-error``
   and no ``if: false``.
4. **The judge is executed and selected too**, so a rewrite of this file is
   judged by the gate it describes.
5. **The executing gate is dispatchable**, so the oracle can be run against an
   exact revision without a source change under ``solspire/``.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GUARD = "tests/test_platform_entity_envelope.py"
JUDGE = "tests/test_platform_entity_envelope_ci_wiring.py"

#: A second oracle executed by the same gate. It is judged here rather than by a
#: fourth near-identical guard because a wiring guard that covers one of two steps
#: in the same job lets the other be deleted while staying green.
ORGANISATION_ORACLE = "tests/test_platform_organisation_entity.py"


def _detectors():
    """The foundation wiring guard's detectors, loaded by path.

    Loaded rather than imported as ``tests.…`` because ``tests/`` is not a
    package here; the same pattern is used by the foundation acceptance suite to
    reuse the recovery drill's extractor.
    """
    path = ROOT / "tests" / "test_arkadia_one_foundation_ci_wiring.py"
    spec = importlib.util.spec_from_file_location("_foundation_ci_wiring", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


DETECTORS = _detectors()


def names(workflow: dict, path: str) -> bool:
    """Whether a step names *path* as a pytest argument, not merely reaches it.

    A directory argument (``pytest tests/``) executes this file when the gate
    happens to be selected by some other path; it does not name it. The
    repository's canonical rule - ``tests/test_gate_filter_selection.py`` - scopes
    selection to *named* files for exactly that reason, and the broad whole-suite
    steps are ``continue-on-error`` reporting surfaces rather than gates. This
    guard therefore judges only the dedicated host, and leaves directory-reached
    coverage to that canonical rule.
    """
    for job in (workflow.get("jobs") or {}).values():
        for step in job.get("steps") or []:
            for arguments in DETECTORS.invoked_pytest_arguments(step):
                if any(argument == path or argument.startswith(path + "::")
                       for argument in arguments):
                    return True
    return False


def _naming() -> list[Path]:
    return [path for path, workflow in DETECTORS._loaded() if names(workflow, GUARD)]


def _wired() -> list[Path]:
    naming = set(_naming())
    found = []
    for path, workflow in DETECTORS._loaded():
        if path not in naming:
            continue
        if all(DETECTORS.selects(DETECTORS.selected_paths(workflow, event), GUARD)
               for event in ("pull_request", "push")):
            found.append(path)
    return found


def _dispatchable(path: Path) -> bool:
    import yaml

    workflow = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return "workflow_dispatch" in DETECTORS.trigger_block(workflow)


# ---------------------------------------------------------------------------
# Negative controls - the detectors must be able to fail
# ---------------------------------------------------------------------------


def test_mention_without_execution_is_not_execution():
    """The pre-fix shape: the path named in a step that runs something else."""
    workflow = {"jobs": {"j": {"steps": [
        {"run": f"echo pytest {GUARD}"},
        {"run": f"# pytest {GUARD}"},
        {"run": f"pytest {JUDGE}"},
    ]}}}
    assert DETECTORS.executes(workflow, GUARD) is False


def test_execution_without_selection_is_not_wiring():
    workflow = {
        "on": {"pull_request": {"paths": ["solspire/**"]},
               "push": {"paths": ["solspire/**"]}},
        "jobs": {"j": {"steps": [{"run": f"python -m pytest {GUARD} -q"}]}},
    }
    assert DETECTORS.executes(workflow, GUARD) is True
    assert DETECTORS.selects(DETECTORS.selected_paths(workflow, "pull_request"), GUARD) is False


def test_an_exempted_step_is_reported():
    """A step that cannot fail is a step that cannot judge."""
    workflow = {"jobs": {"j": {"steps": [{"run": f"pytest {GUARD}", "continue-on-error": True}]}}}
    assert DETECTORS.unfailable(workflow)


# ---------------------------------------------------------------------------
# The live wiring
# ---------------------------------------------------------------------------


def test_at_least_one_gate_both_names_and_selects_the_oracle():
    assert _naming(), f"no workflow names {GUARD} in a pytest step"
    assert _wired(), f"no workflow both names and selects {GUARD}"


def test_a_directory_argument_is_not_a_naming():
    """Positive control: the rule must not over-reach onto whole-suite steps."""
    workflow = {"jobs": {"j": {"steps": [{"run": "python -m pytest tests/ -q"}]}}}
    assert DETECTORS.executes(workflow, GUARD) is True
    assert names(workflow, GUARD) is False


@pytest.mark.parametrize("workflow", _naming(), ids=lambda path: path.name)
def test_every_naming_workflow_also_selects_the_oracle(workflow):
    import yaml

    loaded = yaml.safe_load(workflow.read_text(encoding="utf-8")) or {}
    for event in ("pull_request", "push"):
        assert DETECTORS.selects(DETECTORS.selected_paths(loaded, event), GUARD), (
            f"{workflow.name} executes {GUARD} but does not select it on {event}"
        )


@pytest.mark.parametrize("workflow", _wired(), ids=lambda path: path.name)
def test_the_wired_gate_can_fail(workflow):
    import yaml

    loaded = yaml.safe_load(workflow.read_text(encoding="utf-8")) or {}
    assert DETECTORS.unfailable(loaded) == [], f"{workflow.name} cannot fail the run"


@pytest.mark.parametrize("workflow", _wired(), ids=lambda path: path.name)
def test_the_wired_gate_also_executes_and_selects_this_judge(workflow):
    import yaml

    loaded = yaml.safe_load(workflow.read_text(encoding="utf-8")) or {}
    assert names(loaded, JUDGE), (
        f"{workflow.name} does not name {JUDGE} in a pytest step, so this guard is decoration"
    )
    for event in ("pull_request", "push"):
        assert DETECTORS.selects(DETECTORS.selected_paths(loaded, event), JUDGE), (
            f"{workflow.name} does not select {JUDGE} on {event}"
        )


@pytest.mark.parametrize("workflow", _wired(), ids=lambda path: path.name)
def test_the_wired_gate_is_dispatchable(workflow):
    assert _dispatchable(workflow), (
        f"{workflow.name} has no workflow_dispatch, so the oracle cannot be executed "
        "against an exact revision that changes nothing under solspire/"
    )


@pytest.mark.parametrize("workflow", _wired(), ids=lambda path: path.name)
def test_the_wired_gate_also_executes_and_selects_the_organisation_oracle(workflow):
    """The Organisation entity's behavioural oracle sits in the same job.

    A gate that judges the envelope suite while an adjacent step in the same job
    can be deleted is only half a gate: the deleted step's property would be
    asserted by nothing, and ``main`` would stay green.
    """
    import yaml

    loaded = yaml.safe_load(workflow.read_text(encoding="utf-8")) or {}
    assert names(loaded, ORGANISATION_ORACLE), (
        f"{workflow.name} does not name {ORGANISATION_ORACLE} in a pytest step"
    )
    for event in ("pull_request", "push"):
        assert DETECTORS.selects(DETECTORS.selected_paths(loaded, event),
                                 ORGANISATION_ORACLE), (
            f"{workflow.name} executes {ORGANISATION_ORACLE} but does not select it "
            f"on {event}"
        )
