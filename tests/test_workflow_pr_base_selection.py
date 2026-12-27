"""Boundary guard: a `pull_request` gate must select every pull request.

GitHub selects a `pull_request` workflow on the pull request's **base** branch. A
gate that declares::

    on:
      pull_request:
        branches: [main]

therefore runs for a pull request based on `main` and does **not** run for a stacked
pull request based on a feature branch. GitHub reports nothing for a workflow it did
not run, so the stacked pull request shows no failing check rather than an absent
one — the absence reads as a pass. This is the dangerous direction: an unexecuted
gate is indistinguishable from a verified one.

Measured on `main` @ `a64b7a9c`: five Arkadia workflows carried that filter —

    executive-office-identity-governance.yml   executive identity / delegation / dispatch
    http-error-contract.yml                    the 5xx error contract
    n-atlas-external-beta.yml                  external provider beta validation
    n-atlas-provider-forensics.yml             provider forensics capture
    openapi-security-metadata.yml              OpenAPI security metadata contract

Two of the five are security surfaces. They were green on the queue at that revision
only because every open pull request happened to be based on `main`; the first stacked
pull request touching the error or OpenAPI surfaces would have lost its own gate
silently. The same defect was measured and repaired in `church-media-os` (pulse 15).

The invariant is stated once, generically, over the live corpus, and the domain is
derived from `.github/workflows/*.yml` at test time rather than restated here — a
hand-kept list drifts, and a drifted list makes the assertion vacuous.

Only the `branches` filter under `pull_request` is judged. A `paths` filter selects
*which* pull requests run a gate and is correct; `push` filters are a different
trigger and are not touched. `DECLARED_BASE_FILTERED` is the one escape hatch, empty
by intent, and `test_declared_exemptions_stay_honest` fails if an entry outlives the
restriction it documents.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"

#: A base branch no repository uses. If a `pull_request` gate selects this, its
#: selection does not depend on the pull request's base branch.
_STACKED_PROBE = "probe/stacked-pr-base"

#: Base-filtered `pull_request` gates, keyed by workflow file name, with the reason
#: the restriction is deliberate. Empty by intent: a gate restricted to one base
#: branch cannot report anything about a stacked pull request, so the restriction
#: is only acceptable where the gate is genuinely not a commit gate.
DECLARED_BASE_FILTERED: dict[str, str] = {}


def _workflow_paths() -> list[Path]:
    return sorted(WORKFLOWS.glob("*.yml"))


def _load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _trigger_block(workflow: dict) -> dict:
    """The `on:` mapping.

    PyYAML parses the bare key `on` as the boolean `True`, so both spellings are read.
    """
    block = workflow.get(True, workflow.get("on"))
    return block if isinstance(block, dict) else {}


def _branch_pattern_matches(pattern: str, branch: str) -> bool:
    """Whether one GitHub branch pattern matches a branch name.

    GitHub's pattern syntax is glob-like: `*` matches any characters except `/`,
    `**` matches any characters including `/`, `?` matches one non-`/` character and
    `+` matches one or more. Everything else is literal.
    """
    out: list[str] = []
    i = 0
    while i < len(pattern):
        char = pattern[i]
        if char == "*" and i + 1 < len(pattern) and pattern[i + 1] == "*":
            out.append(".*")
            i += 2
            continue
        if char == "*":
            out.append("[^/]*")
        elif char == "?":
            out.append("[^/]")
        elif char == "+":
            out.append("[^/]+")
        else:
            out.append(re.escape(char))
        i += 1
    return re.fullmatch("".join(out), branch) is not None


def _match_branch_list(patterns, branch: str) -> bool:
    """Whether a branch matches a GitHub `branches` list, honouring `!` order.

    A later matching pattern wins, so `["release/**", "!release/old"]` selects
    `release/1.0` and excludes `release/old`.
    """
    selected = False
    for raw in patterns:
        pattern = str(raw)
        negated = pattern.startswith("!")
        if negated:
            pattern = pattern[1:]
        if _branch_pattern_matches(pattern, branch):
            selected = not negated
    return selected


def _selects_base(pr_block, branch: str) -> bool:
    """Whether a `pull_request` trigger block selects a pull request based on `branch`.

    An event declared as a bare `pull_request:` (or as a mapping without `branches`
    or `branches-ignore`) selects every base branch, so it is returned as selecting.
    """
    if not isinstance(pr_block, dict):
        return True
    branches = pr_block.get("branches")
    if branches:
        return _match_branch_list(branches, branch)
    ignored = pr_block.get("branches-ignore")
    if ignored:
        return not _match_branch_list(ignored, branch)
    return True


def _base_restriction(workflow: dict):
    """The `pull_request` block that excludes a stacked pull request, or None."""
    pr_block = _trigger_block(workflow).get("pull_request")
    if pr_block is None:
        return None
    return None if _selects_base(pr_block, _STACKED_PROBE) else pr_block


def _describe(pr_block) -> str:
    if isinstance(pr_block, dict) and pr_block.get("branches"):
        return f"pull_request.branches = {list(pr_block['branches'])}"
    if isinstance(pr_block, dict) and pr_block.get("branches-ignore"):
        return f"pull_request.branches-ignore = {list(pr_block['branches-ignore'])}"
    return f"pull_request = {pr_block!r}"


def _pull_request_workflows() -> list[str]:
    return [
        path.name
        for path in _workflow_paths()
        if "pull_request" in _trigger_block(_load(path))
    ]


# ---------------------------------------------------------------------------
# Detector controls
# ---------------------------------------------------------------------------

#: The exact shape five Arkadia workflows carried on `main` @ `a64b7a9c`.
_PRE_FIX = """
on:
  pull_request:
    branches: [main]
"""


def test_detector_flags_the_pre_fix_shape():
    """Negative control: the shape this change repairs must be reported."""
    workflow = yaml.safe_load(_PRE_FIX)
    restriction = _base_restriction(workflow)
    assert restriction is not None
    assert "branches" in _describe(restriction)


def test_detector_still_reports_the_pre_fix_shape_selecting_main():
    """The defect is narrow: a base-filtered gate does select `main`.

    Without this the detector could pass by reporting every filter as selecting
    nothing, which would be a different (and false) property.
    """
    pr_block = _trigger_block(yaml.safe_load(_PRE_FIX))["pull_request"]
    assert _selects_base(pr_block, "main") is True
    assert _selects_base(pr_block, _STACKED_PROBE) is False


def test_detector_stays_silent_on_the_repaired_shape():
    """Positive control: a bare `pull_request:` must not be reported."""
    assert _base_restriction(yaml.safe_load("on:\n  pull_request:\n")) is None
    assert (
        _base_restriction(
            yaml.safe_load('on:\n  pull_request:\n    paths:\n      - "api/**"\n')
        )
        is None
    )


def test_detector_reads_a_narrowed_branch_list():
    """A list that only names release branches excludes every stacked base."""
    narrowed = yaml.safe_load('on:\n  pull_request:\n    branches: ["release/**"]\n')
    assert _base_restriction(narrowed) is not None


def test_excluding_main_is_a_different_defect_and_is_reported_as_such():
    """`branches-ignore: [main]` selects stacked bases and drops `main`.

    That is the opposite defect, so the base-selection detector must stay silent on
    it. It is caught by `test_every_pull_request_gate_still_selects_main` instead.
    Both directions are asserted so neither detector can absorb the other's job.
    """
    for shape in (
        "on:\n  pull_request:\n    branches-ignore: [main]\n",
        'on:\n  pull_request:\n    branches: ["**", "!main"]\n',
    ):
        workflow = yaml.safe_load(shape)
        assert _base_restriction(workflow) is None
        pr_block = _trigger_block(workflow)["pull_request"]
        assert _selects_base(pr_block, "main") is False


def test_branch_pattern_semantics():
    assert _branch_pattern_matches("main", "main")
    assert not _branch_pattern_matches("main", "maintenance")
    assert _branch_pattern_matches("release/**", "release/1.0/hotfix")
    assert not _branch_pattern_matches("release/*", "release/1.0/hotfix")
    assert _branch_pattern_matches("**", _STACKED_PROBE)
    assert not _branch_pattern_matches("*", _STACKED_PROBE)
    assert _branch_pattern_matches("feat/?", "feat/x")
    assert not _branch_pattern_matches("feat/?", "feat/xy")


def test_negation_order_decides():
    assert _match_branch_list(["release/**", "!release/old"], "release/1.0")
    assert not _match_branch_list(["release/**", "!release/old"], "release/old")
    assert not _match_branch_list(["!main"], "main")


# ---------------------------------------------------------------------------
# The invariant, over the live corpus
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("name", _pull_request_workflows())
def test_no_pull_request_gate_is_restricted_to_a_base_branch(name: str):
    workflow = _load(WORKFLOWS / name)
    restriction = _base_restriction(workflow)
    if name in DECLARED_BASE_FILTERED:
        return
    assert restriction is None, (
        f"{name} restricts `pull_request` to {_describe(restriction)}, so a stacked "
        "pull request based on a feature branch runs no gate at all and GitHub "
        "reports nothing — the absence is indistinguishable from a pass"
    )


def test_declared_exemptions_stay_honest():
    """An exemption that outlives its restriction is a stale claim, not a pass."""
    for name, reason in DECLARED_BASE_FILTERED.items():
        assert reason.strip(), f"{name}: an exemption must state why"
        assert (WORKFLOWS / name).exists(), f"{name}: exempted workflow does not exist"
        assert _base_restriction(_load(WORKFLOWS / name)) is not None, (
            f"{name}: declared base-filtered but is not; remove the exemption"
        )


def test_every_pull_request_gate_still_selects_main():
    """Guards against a detector that only knows how to report a defect."""
    domain = _pull_request_workflows()
    assert domain, "the pull_request domain is empty; the corpus was not read"
    for name in domain:
        pr_block = _trigger_block(_load(WORKFLOWS / name)).get("pull_request")
        assert _selects_base(pr_block, "main"), (
            f"{name} does not select a pull request based on main"
        )


def test_the_pull_request_domain_is_not_vacuous():
    """A floor, not a pin: the corpus must be read, not sampled."""
    assert len(_pull_request_workflows()) >= 40
