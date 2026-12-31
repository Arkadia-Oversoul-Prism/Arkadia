"""Boundary guard: a source tree that has tests importing it must be executed by a
gate that a change to that tree *selects*.

`tests/test_gate_filter_selection.py` states the executes-to-selects invariant for test
files a step names **explicitly**, and deliberately excludes directory arguments
(``pytest tests/``) because "requiring the filter to enumerate its members would restate
the corpus and drift". Its docstring hands that half to
``tests/test_ci_gate_trigger_coverage.py``, but that suite asserts only self-selection,
``push``/``pull_request`` filter symmetry and architecture-suite selection -- none of
which is per-tree execution. So the directory half was judged by nothing, and it was
wrong: measured at `main` `3716ef77`, **seven** top-level source trees had tracked tests
importing them and no workflow that both selected a change to the tree and executed one
of those tests in a step that can fail.

The instance: ``kernel`` -- 20 test files import it, 23 ``kernel/*.py`` modules are
tracked, and only four of them (``jobs.py``, ``worker.py``, ``revision_identity.py``,
``stellar.py``) were named by any filter. A change to ``kernel/tts.py``, the Oracle
voice engine, selected ``boot-syntax.yml`` (a ``compile()`` sweep) and no test at all.

Two things make this measurable rather than inferred:

1. "Executed" is judged, not merely present. A step carrying ``continue-on-error`` --
   at step *or* job level -- cannot fail, so a whole-suite step demoted that way is not
   coverage. The same rule `tests/test_ci_verdict_step_integrity.py` applies to a gate's
   teeth applies here to its reach.
2. "Selects" is the real filter semantics: a ``paths:`` list translated glob-to-regex
   with ``**/`` crossing directories, so ``**/*.py`` alone leaves root modules
   unselected. A workflow with no ``paths`` filter on ``pull_request`` selects
   everything, which is the trivial way to satisfy the rule and is handled explicitly.

The corpus, the trees and the importers are all derived at test time from
``git ls-files`` and the tests' own sources. Nothing here restates a list, so a new
source tree or a new importer is judged by the same rule without editing this file.

Controls
--------
* ``test_detector_flags_the_pre_repair_filter`` feeds the detector the exact
  ``paths`` list `main` carried and asserts ``kernel`` is reported uncovered. Without
  it, a detector that silently matched everything would pass this file.
* ``test_detector_requires_a_python_glob_to_satisfy_the_corpus_invariant`` proves the
  corpus assertion is not vacuously true: the exact pre-repair list fails it.
* ``test_a_non_judging_whole_suite_step_is_not_coverage`` proves the
  ``continue-on-error`` exclusion is real rather than decorative.
"""

from __future__ import annotations

import re
import shlex
import subprocess
from collections import defaultdict
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"

# Named so a failure says *which* tree is unjudged rather than only that one is.
_PRE_REPAIR_PATHS = [
    ".github/workflows/provider-routing.yml",
    "scripts/provider_routing_gate.py",
    "scripts/baseline_fingerprint.py",
    "tests/test_provider_routing_gate.py",
    "weaver/**",
    "providers/**",
    "tests/architecture/**",
    "api/main.py",
    "tests/test_ci_gate_trigger_coverage.py",
    "tests/test_weaver_k2.py",
    "tests/test_key_pool.py",
    "tests/test_ci_suite_collection_continuation.py",
    "tests/test_history_depth_ci_wiring.py",
    "AGENTS.md",
    "docs/verification/PROVIDER-ROUTING-AUDIT-BASELINE.md",
    "tests/test_gov04_bounded_merge_delegation.py",
    "tests/test_gov04_conformance_ci_wiring.py",
    "docs/control-plane/evidence/gov-04-bounded-merge-delegation/AUTHORIZATION.md",
    "docs/control-plane/WORKER_CONTRACT.md",
    "docs/control-plane/overnight/PRISM-UI-RECONCILIATION.md",
    "docs/control-plane/parallel-ui/SHARED-CONTRACTS.md",
]


# --------------------------------------------------------------------------- metier


def github_glob_to_regex(pattern: str) -> str:
    """Translate a GitHub Actions ``paths`` glob into a full-match regex.

    ``**/`` crosses directory boundaries *and* may match zero directories; ``**``
    matches anything; ``*`` matches within one segment. Order matters: ``**/`` has to
    be consumed before the bare ``**`` rule, or the separator is lost.
    """
    out = re.escape(pattern)
    out = out.replace(r"\*\*/", "(?:.*/)?")
    out = out.replace(r"\*\*", ".*")
    out = out.replace(r"\*", "[^/]*")
    return out


def filter_selects(paths, target: str) -> bool:
    return any(re.fullmatch(github_glob_to_regex(p), target) for p in (paths or []))


def _tracked(pattern: str = "--all") -> list[str]:
    args = ["git", "ls-files"]
    if pattern != "--all":
        args += ["--", pattern]
    result = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, check=True)
    return [line for line in result.stdout.splitlines() if line]


def tracked_python() -> list[str]:
    return _tracked("*.py")


def source_trees() -> list[str]:
    """Top-level directories holding tracked Python that are not tests/archive."""
    trees = set()
    for path in tracked_python():
        if "/" not in path:
            continue
        head = path.split("/", 1)[0]
        if head in {"tests", "archive"}:
            continue
        trees.add(head)
    return sorted(trees)


def importers_of(tree: str) -> set[str]:
    """Tracked test files whose source imports ``tree`` as a module."""
    pattern = re.compile(rf"^\s*(?:from|import)\s+{re.escape(tree)}(?:\.|\s|$)", re.MULTILINE)
    found = set()
    for path in tracked_python():
        if not path.startswith("tests/"):
            continue
        try:
            source = (ROOT / path).read_text(errors="ignore")
        except OSError:
            continue
        if pattern.search(source):
            found.add(path)
    return found


def _iter_pytest_invocations(doc):
    """Yield ``(positional_args, judging)`` for every pytest invocation in a workflow.

    ``judging`` is False when either the step or its job declares
    ``continue-on-error: true``: such a step's conclusion is ``success`` regardless of
    the suite's outcome, so it cannot judge anything.
    """
    for job in (doc.get("jobs") or {}).values():
        if not isinstance(job, dict):
            continue
        job_non_judging = job.get("continue-on-error") is True
        for step in job.get("steps") or []:
            if not isinstance(step, dict):
                continue
            run = step.get("run")
            if not isinstance(run, str):
                continue
            step_non_judging = step.get("continue-on-error") is True
            joined = run.replace("\\\n", " ")
            for raw in joined.replace("&&", "\n").splitlines():
                raw = raw.strip()
                if not raw or raw.startswith("#"):
                    continue
                try:
                    tokens = shlex.split(raw)
                except ValueError:
                    continue
                for index, token in enumerate(tokens):
                    if token != "pytest":
                        continue
                    # The invoked command word, not a mention: `echo pytest x` and a
                    # comment are excluded by requiring pytest at position 0 or after
                    # `-m`.
                    if index != 0 and tokens[index - 1] != "-m":
                        continue
                    positional = [
                        a for a in tokens[index + 1 :] if not a.startswith("-")
                    ]
                    yield positional, not (step_non_judging or job_non_judging)


def _executes_tree(positional, importers: set[str]) -> bool:
    """Does this invocation reach a test that imports the tree?"""
    for arg in positional:
        if arg.rstrip("/") in {"tests", "tests/"}:
            return True
        if arg in importers:
            return True
        # A directory argument other than the suite root reaches every test beneath it.
        if arg.startswith("tests/") and not arg.endswith(".py"):
            prefix = arg.rstrip("/") + "/"
            if any(t.startswith(prefix) for t in importers):
                return True
    return False


def workflow_reach() -> dict[str, tuple[list[str] | None, list[tuple[list[str], bool]]]]:
    """Map workflow name -> (pull_request paths or None, pytest invocations)."""
    reach = {}
    for path in sorted(WORKFLOWS.glob("*.yml")) + sorted(WORKFLOWS.glob("*.yaml")):
        doc = yaml.safe_load(path.read_text()) or {}
        # PyYAML resolves the bare key `on` to the boolean True (YAML 1.1).
        on = doc.get("on") or doc.get(True) or {}
        pull_request = on.get("pull_request")
        if pull_request is None:
            continue
        paths = pull_request.get("paths") if isinstance(pull_request, dict) else None
        reach[path.name] = (paths, list(_iter_pytest_invocations(doc)))
    return reach


def uncovered_trees(reach) -> dict[str, list[str]]:
    """Trees with importing tests but no judging gate that selects a change to them."""
    report = {}
    for tree in source_trees():
        importers = importers_of(tree)
        if not importers:
            continue
        covering = []
        for name, (paths, invocations) in reach.items():
            if paths is not None and not filter_selects(paths, f"{tree}/__probe__.py"):
                continue
            if any(judging and _executes_tree(pos, importers) for pos, judging in invocations):
                covering.append(name)
        if not covering:
            report[tree] = sorted(importers)
    return report


# --------------------------------------------------------------------- assertions


_REACH = workflow_reach()


def test_the_corpus_is_selected_by_a_judging_whole_suite_gate():
    """At least one gate runs the whole suite, can fail, and selects every tracked .py.

    This is the property the repair buys: one surface whose selection has no holes, so
    a change anywhere in the Python corpus is judged against its own merge base.
    """
    corpus = tracked_python()
    assert corpus, "derivation produced no corpus"
    survivors = []
    for name, (paths, invocations) in _REACH.items():
        judges_whole_suite = any(
            judging and any(a.rstrip("/") in {"tests", "tests/"} for a in positional)
            for positional, judging in invocations
        )
        if not judges_whole_suite:
            continue
        unselected = [p for p in corpus if paths is not None and not filter_selects(paths, p)]
        if not unselected:
            survivors.append(name)
    assert survivors, (
        "no workflow both judges the whole suite and selects every tracked .py; "
        f"workflows examined: {sorted(_REACH)}"
    )


@pytest.mark.parametrize("tree", source_trees())
def test_every_source_tree_with_importing_tests_is_judged_by_a_gate_that_selects_it(tree):
    """A tree that tests import is executed by a gate its own changes trigger."""
    importers = importers_of(tree)
    if not importers:
        pytest.skip(f"no tracked test imports {tree}")
    covering = []
    for name, (paths, invocations) in _REACH.items():
        if paths is not None and not filter_selects(paths, f"{tree}/__probe__.py"):
            continue
        if any(judging and _executes_tree(pos, importers) for pos, judging in invocations):
            covering.append(name)
    assert covering, (
        f"{len(importers)} tracked test(s) import {tree!r} "
        f"({', '.join(sorted(importers)[:4])}...) but no workflow both selects a change "
        f"to {tree}/** and executes one of them in a step that can fail"
    )


def test_no_tree_with_importing_tests_is_uncovered_anywhere():
    """Suite-level statement of the same invariant, so the failure names the whole set."""
    assert uncovered_trees(_REACH) == {}


# ----------------------------------------------------------------------- controls


def test_detector_flags_the_pre_repair_filter():
    """Negative control: the filter `main` carried must be reported as a hole.

    The detector is fed the real pre-repair ``paths`` list with the fixed workflow
    removed from the map. If the pre-repair configuration passes, this file is
    decoration.
    """
    reach = {
        name: value
        for name, value in _REACH.items()
        if name != "provider-routing.yml"
    }
    reach["provider-routing.yml"] = (_PRE_REPAIR_PATHS, _REACH["provider-routing.yml"][1])
    uncovered = uncovered_trees(reach)
    assert "kernel" in uncovered, (
        "the pre-repair filter should leave kernel unjudged; "
        f"reported: {sorted(uncovered)}"
    )
    assert uncovered, "a detector that reports nothing cannot detect this defect"


def test_detector_requires_a_python_glob_to_satisfy_the_corpus_invariant():
    """Positive and negative control in one: a filter with no ``.py`` rule fails.

    The pre-repair list is a real, complete filter that selected 53 of 920 tracked
    modules; the repaired list selects all 920. The contrast is measured on the live
    corpus, so the corpus assertion cannot be satisfied by an empty or absent filter.

    Note on the two glob forms: this module's own translation of ``**/*.py`` matches
    root files (`(?:.*/)?[^/]*\\.py`), so ``*.py`` is **not** load-bearing under it.
    GitHub's minimatch semantics for a leading ``**/`` are what decide that, and they
    are not measurable from this sandbox. Both forms are therefore kept in the workflow
    as defence in depth, and this control deliberately does **not** claim that either
    one is necessary -- an unverified claim about provider glob semantics in a test is
    the same defect as prose that nobody measured.
    """
    corpus = tracked_python()
    pre_repair_selected = [p for p in corpus if filter_selects(_PRE_REPAIR_PATHS, p)]
    assert len(pre_repair_selected) < len(corpus), (
        "the pre-repair filter should leave most of the corpus unselected"
    )
    repaired = ["**/*.py", "*.py"] + _PRE_REPAIR_PATHS
    assert [p for p in corpus if not filter_selects(repaired, p)] == []
    assert filter_selects(["**/*.py"], "solspire/platform_workspace_router.py")
    assert filter_selects(["**/*.py"], "kernel/tts.py")



def test_a_non_judging_whole_suite_step_is_not_coverage():
    """A step that cannot fail is not a gate, even when it runs everything."""
    importers = importers_of("kernel")
    assert importers, "kernel must have importers for this control to mean anything"
    judging_pos = ([ "tests/" ], True)
    demoted_pos = (["tests/"], False)
    assert _executes_tree(judging_pos[0], importers)
    reach = {"demoted.yml": (None, [demoted_pos])}
    assert uncovered_trees(reach), "a continue-on-error whole-suite step must not cover a tree"
    reach_ok = {"judging.yml": (None, [judging_pos])}
    assert uncovered_trees(reach_ok) == {}, "a judging whole-suite step must cover every tree"
