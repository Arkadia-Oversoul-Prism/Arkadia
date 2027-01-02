"""Boundary guard: a gate that judges pull requests must also judge pushes to the default branch.

GitHub's `push` trigger selects on the branch that received the push. A workflow that
declares `pull_request` — so it judges every proposed change — and a `push.branches` list
that does **not** contain the default branch verifies changes *before* they land and never
verifies the merged result. The gate reads green on the pull request and is simply absent
on `main`, so a break that only appears once composed is unobserved from then on. That is
the same failure direction as an unselected gate: an absence that reads as a pass.

Measured on `main` @ `bbf6e67a` (2026-12-28):

1. `.github/workflows/solspire-postgres-persistence.yml` declares
   `pull_request.paths` including `solspire/**` and `tests/test_platform_idempotency.py`,
   so it judges any pull request touching the platform surface, and
   `push.branches: [feat/postgres-project-lifecycle]`, so it does not judge `main`.
2. `GET /commits/bbf6e67a/actions/runs` lists 14 workflows; the persistence contract is
   not among them, and `persistence-contract` is absent from the commit's 18 check-runs.
3. Pull request **#818** (`dec672b4`, head `4257214a`) replaced the platform failure
   envelope `{"detail": {"code"}}` with `{"error": {"code"}}`. Its own
   `persistence-contract` check-run was **`failure`** at that head, and the pull request
   was merged at 2026-12-27T13:57:23Z regardless.
4. `main` has been red on that surface ever since: `tests/test_platform_idempotency.py`
   reports `3 failed, 9 passed, 1 skipped` at `bbf6e67a` (measured locally), asserting
   `response.json()["detail"]["code"]` against a body that no longer carries `detail`.
5. The repair exists and is green — draft **#830**, whose head reports `63 passed,
   2 skipped` over the two files it restores — and it cannot merge without a human.

So the gate was correct and was not watching. This guard states the invariant over the
live corpus and the domain is derived from `.github/workflows/*.yml` at test time, because
a hand-kept list drifts and a drifted list makes the assertion vacuous.

Scope: a workflow that declares **both** triggers. A `push`-only workflow (for example a
provider-capture job aimed at one feature branch) is not a commit gate and is out of
scope by construction, not by exemption. `paths` filters are untouched — they select
*which* pushes run a gate and are correct.

`DECLARED_MAIN_UNMONITORED` is the one escape hatch. Each entry names the workflow and the
reason the pin is deliberate; `test_declared_exemptions_stay_honest` fails when an entry
outlives the restriction it documents, so an exemption cannot silently widen the rule.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"

DEFAULT_BRANCH = "main"

#: The workflow whose missing `main` push trigger this guard exists for. Pinned by
#: `test_the_repaired_workflow_monitors_the_default_branch` so it cannot be reverted
#: without reddening the guard that documents why.
REPAIRED_WORKFLOW = "solspire-postgres-persistence.yml"

#: The repository's only *judging* whole-suite surface, and the second shape this
#: guard was widened to reach (see `_unmonitored`). Pinned by
#: `test_the_whole_suite_gate_judges_the_default_branch`.
WHOLE_SUITE_WORKFLOW = "provider-routing.yml"

#: `pull_request` workflows that never judge the default branch, keyed by file name,
#: with the reason the blindness is deliberate. Two shapes belong here: a `push`
#: trigger that names only a feature branch, and no `push` trigger at all. Each
#: judges every pull request unfiltered, so none is a standing post-merge contract.
#: Widening them would execute them on every default-branch push.
DECLARED_MAIN_UNMONITORED: dict[str, str] = {
    "alxai-conformance.yml": (
        "Introduced with `feat/alxai-04-state-sync` as a change-scoped conformance gate; "
        "judges every pull request unfiltered. Not a standing post-merge contract."
    ),
    "pr814-hardening-integration.yml": (
        "Introduced with `feat/arkadia-engineering-maturity-01` as a one-off integration "
        "gate for that change. Not a standing post-merge contract."
    ),
    "prism-execution-workevent-governance.yml": (
        "Introduced with `feat/prism-execution-workevent-governance`; the governance "
        "surface it judged is covered on `main` by `executive-office-identity-governance.yml`."
    ),
    "arkadia-engineering-scheduler.yml": (
        "Its pytest domain is `tests/test_scheduler_trajectory_conformance.py` and "
        "`tests/test_trajectory_schema_conformance.py`, both executed on `main` by the "
        "whole-suite gate; and it is a scheduled job that already runs hourly, so a "
        "push trigger would re-run it on every merge."
    ),
    "solspire-project-execution.yml": (
        "Every file it runs lives under `tests/` (`tests/solspire/**` and four "
        "`tests/test_solspire_*` modules), so the merged result is judged on `main` by "
        "the whole-suite gate. Its Docker-dependent step needs a runtime image a "
        "default-branch push does not build."
    ),
    "n-atlas-developer-lab.yml": (
        "Its pytest domain is under `tests/` and runs on `main` through the whole-suite "
        "gate; its `selfhost-image` job builds and probes `deploy/n-atlas-server` against "
        "a live external provider, whose verdict is a property of that provider and the "
        "credential it needs, not of the merged commit."
    ),
    "arkadia-android-webview-poc.yml": (
        "Builds an Android APK from `arkadia-webview-poc/`; it has no pytest surface "
        "under `tests/`, so no whole-suite run covers it, and a default-branch push "
        "does not produce an installable artefact without the staging origin."
    ),
    "authenticated-canonical-render-acceptance.yml": (
        "Every one of its inputs is a Firebase identity secret supplied as a "
        "`workflow_dispatch` input; a push event carries no such secret, so the job "
        "cannot be a post-merge contract."
    ),
    "n-atlas-external-beta.yml": (
        "Drives a live external provider. Its verdict is a property of that provider and "
        "not of the commit (this repository has recorded it green on an unchanged tree two "
        "commits apart), so running it on every default-branch push would inject "
        "provider-driven red into `main` without judging the repository."
    ),
    "n-atlas-provider-forensics.yml": (
        "A forensics capture aimed at one feature branch. It produces evidence about the "
        "provider, not a pass/fail contract over the repository."
    ),
}


def _shared_guard():
    """The sibling guard's branch-pattern helpers.

    `tests/` is not a package, so the module is loaded by path. Reusing one matcher keeps
    GitHub's `branches` semantics stated in one place; a test below asserts the helpers
    really are the sibling's.
    """
    spec = importlib.util.spec_from_file_location(
        "_workflow_pr_base_selection",
        Path(__file__).with_name("test_workflow_pr_base_selection.py"),
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_SIBLING = _shared_guard()
_match_branch_list = _SIBLING._match_branch_list
_trigger_block = _SIBLING._trigger_block


def _workflow_paths() -> list[Path]:
    return sorted(WORKFLOWS.glob("*.yml"))


def _load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _selects_branch(push_block, branch: str) -> bool:
    """Whether a `push` trigger block selects pushes landing on `branch`.

    A bare `push:` (or a mapping with neither `branches` nor `branches-ignore`) selects
    every branch, so it is returned as selecting.
    """
    if not isinstance(push_block, dict):
        return True
    branches = push_block.get("branches")
    if branches:
        return _match_branch_list(branches, branch)
    ignored = push_block.get("branches-ignore")
    if ignored:
        return not _match_branch_list(ignored, branch)
    return True


def _unmonitored(workflow: dict) -> str | None:
    """Why this workflow never judges the default branch, or None if it does.

    Returns None for anything that is not a commit gate: a workflow must declare
    `pull_request` before its post-merge blindness is a defect.

    Measured on `main` `c49f6e6d`, the domain used to be "declares both
    triggers", which excluded the shape that actually hid the repository's only
    judging whole-suite surface: `provider-routing.yml` declared
    `pull_request` and **no `push` key at all**, so it judged every proposed
    change and never a merged result. A gate that declares no `push` trigger is
    strictly blinder than one whose `push.branches` names a feature branch — the
    previous domain judged the narrower defect and skipped the wider one.
    """
    on = _trigger_block(workflow)
    if "pull_request" not in on:
        return None
    if "push" not in on:
        return "no push trigger at all"
    push_block = on.get("push")
    if _selects_branch(push_block, DEFAULT_BRANCH):
        return None
    if isinstance(push_block, dict) and push_block.get("branches"):
        return f"push.branches = {list(push_block['branches'])}"
    if isinstance(push_block, dict) and push_block.get("branches-ignore"):
        return f"push.branches-ignore = {list(push_block['branches-ignore'])}"
    return "push trigger block excludes the default branch"


def _offenders() -> dict[str, str]:
    found: dict[str, str] = {}
    for path in _workflow_paths():
        reason = _unmonitored(_load(path))
        if reason is not None:
            found[path.name] = reason
    return found


def _commit_gates() -> list[str]:
    """The invariant's domain: every workflow that judges a pull request.

    A gate declares `pull_request` to judge proposed changes; whether it also
    declares `push` is the property under test, so it must not be part of the
    selector. Including it was how `provider-routing.yml` — the only judging
    whole-suite surface — stayed outside its own guard.
    """
    names: list[str] = []
    for path in _workflow_paths():
        on = _trigger_block(_load(path))
        if "pull_request" in on:
            names.append(path.name)
    return names


# --------------------------------------------------------------------------------------
# Detector controls. Each proves a different property; none reads the live corpus.
# --------------------------------------------------------------------------------------


def _shape(push_block) -> dict:
    return {"on": {"pull_request": {}, "push": push_block}}


def test_detector_flags_the_measured_shape():
    """The exact pre-repair block, taken from `solspire-postgres-persistence.yml`."""
    reported = _unmonitored(_shape({"branches": ["feat/postgres-project-lifecycle"]}))
    assert reported == "push.branches = ['feat/postgres-project-lifecycle']"


def test_detector_stays_silent_when_push_selects_the_default_branch():
    assert _unmonitored(_shape({"branches": [DEFAULT_BRANCH]})) is None


def test_detector_stays_silent_when_push_has_no_branch_filter():
    """`push:` with no `branches` selects every branch, `main` included."""
    assert _unmonitored(_shape(None)) is None
    assert _unmonitored(_shape({"paths": ["api/**"]})) is None


def test_detector_ignores_a_push_only_workflow():
    """A provider capture job aimed at one branch is not a commit gate."""
    workflow = {"on": {"push": {"branches": ["feat/n-atlas-developer-lab"]}}}
    assert _unmonitored(workflow) is None


def test_detector_flags_a_pull_request_gate_with_no_push_trigger():
    """The measured shape of `provider-routing.yml` on `main` `c49f6e6d`.

    It declared `pull_request` and `workflow_dispatch` and no `push` key at all,
    which the previous domain ("declares both triggers") could not see.
    """
    assert _unmonitored({"on": {"pull_request": {"paths": ["kernel/**"]}}}) == (
        "no push trigger at all"
    )
    assert _unmonitored({"on": {"pull_request": {}}}) == "no push trigger at all"


def test_detector_stays_silent_when_a_pull_request_gate_also_judges_main():
    assert _unmonitored(
        {"on": {"pull_request": {}, "push": {"branches": ["main"]}}}
    ) is None


def test_detector_reads_a_narrowed_branch_list():
    assert _unmonitored(_shape({"branches": ["releases/**"]})) is not None


def test_negation_can_exclude_the_default_branch():
    """`["**", "!main"]` names the default branch and then removes it."""
    assert _unmonitored(_shape({"branches": ["**", "!main"]})) is not None


def test_branches_ignore_can_exclude_the_default_branch():
    reported = _unmonitored(_shape({"branches-ignore": [DEFAULT_BRANCH]}))
    assert reported == "push.branches-ignore = ['main']"


def test_the_matcher_is_the_sibling_guard_s_not_a_second_copy():
    """One implementation of GitHub's `branches` semantics, not two that can drift."""
    assert _match_branch_list is _SIBLING._match_branch_list
    assert _trigger_block is _SIBLING._trigger_block


# --------------------------------------------------------------------------------------
# The invariant, over the live corpus.
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", sorted(set(_commit_gates()) - set(DECLARED_MAIN_UNMONITORED)))
def test_every_commit_gate_with_a_push_filter_monitors_the_default_branch(name: str):
    reason = _unmonitored(_load(WORKFLOWS / name))
    assert reason is None, (
        f"{name} judges pull requests but never pushes to `{DEFAULT_BRANCH}` ({reason}). "
        "A merged result is then unobserved. Add the default branch to `push.branches`, "
        "or declare the workflow in DECLARED_MAIN_UNMONITORED with a reason."
    )


def test_the_repaired_workflow_monitors_the_default_branch():
    """Pins the repair itself, so reverting it reddens this node by name."""
    workflow = _load(WORKFLOWS / REPAIRED_WORKFLOW)
    push_block = _trigger_block(workflow).get("push")
    assert _selects_branch(push_block, DEFAULT_BRANCH), (
        f"{REPAIRED_WORKFLOW} no longer judges pushes to `{DEFAULT_BRANCH}`. The platform "
        "persistence contract would again be unverified on the branch its merges land on."
    )
    assert _unmonitored(workflow) is None


def test_the_whole_suite_gate_judges_the_default_branch():
    """Pins the second repair, so removing the push trigger reddens this node by name."""
    workflow = _load(WORKFLOWS / WHOLE_SUITE_WORKFLOW)
    assert _unmonitored(workflow) is None, (
        f"{WHOLE_SUITE_WORKFLOW} no longer judges pushes to `{DEFAULT_BRANCH}`. It is "
        "the repository's only judging whole-suite surface, so the merged result would "
        "again be unobserved by the suite."
    )


def test_declared_exemptions_stay_honest():
    tracked = {path.name for path in _workflow_paths()}
    for name, reason in DECLARED_MAIN_UNMONITORED.items():
        assert name in tracked, f"exemption {name} names a workflow that does not exist"
        assert reason.strip(), f"exemption {name} carries no reason"
        assert _unmonitored(_load(WORKFLOWS / name)) is not None, (
            f"exemption {name} is stale: the workflow now monitors `{DEFAULT_BRANCH}`"
        )


def test_the_commit_gate_domain_is_not_vacuous():
    """If this falls to a handful, the invariant is no longer being asserted broadly."""
    assert len(_commit_gates()) >= 20


def test_the_offender_set_is_exactly_the_declared_exemptions():
    """The corpus-level statement: nothing is unmonitored except what is declared."""
    assert set(_offenders()) == set(DECLARED_MAIN_UNMONITORED)
