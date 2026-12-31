"""The queue composition oracle is only useful if it fails closed.

Every test here builds a real git repository and drives the real merge path; no
merge behaviour is mocked. The controls are the point:

  * a conflict on a path the caller did not allowlist is reported, never guessed;
  * a conflict on an *allowlisted* path that is not a pure end-of-file append is
    also reported, because a union that assumes appends would silently drop the
    edit that made it a conflict;
  * a failing test selection makes the run fail, so the test leg cannot be
    decorative.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "programme_queue_composition.py"

REGISTER = "docs/programme/ARK-ECOSYSTEM-001-REGISTER.md"


def _load_module():
    spec = importlib.util.spec_from_file_location("programme_queue_composition", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def harness():
    return _load_module()


def _git(repo, *args):
    proc = subprocess.run(
        [
            "git",
            "-c",
            "user.name=test",
            "-c",
            "user.email=test@invalid",
            "-c",
            "commit.gpgsign=false",
            *args,
        ],
        cwd=str(repo),
        capture_output=True,
        text=True,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
    )
    assert proc.returncode == 0, f"git {' '.join(args)} failed: {proc.stderr}"
    return proc.stdout


def _write(repo, path, content):
    target = Path(repo) / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def _make_repo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _write(repo, REGISTER, "line one\nline two\nline three\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    return repo


def _branch_from_main(repo, name, appends=(), edits=()):
    _git(repo, "checkout", "-q", "-B", name, "main")
    register = Path(repo) / REGISTER
    text = register.read_text(encoding="utf-8")
    for old, new in edits:
        assert old in text
        text = text.replace(old, new, 1)
    text = text + "".join(appends)
    register.write_text(text, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "--allow-empty", "-m", f"branch {name}")
    _git(repo, "checkout", "-q", "main")


def _compose(harness, repo, sequence, **kwargs):
    return harness.compose("main", sequence, repo, **kwargs)


# --- the harness composes what composes -------------------------------------


def test_a_clean_sequence_composes_without_a_resolution(harness, tmp_path):
    repo = _make_repo(tmp_path)
    _branch_from_main(repo, "a", appends=["alpha\n"])
    _branch_from_main(repo, "b", appends=["beta\n"])

    report = _compose(harness, repo, ["a"])

    assert [step["outcome"] for step in report["steps"]] == [harness.CLEAN]
    assert report["unresolved_steps"] == []
    assert harness.exit_code_for(report) == 0
    assert report["composed_sha"] != report["base_sha"]


def test_each_step_records_the_commit_it_produced(harness, tmp_path):
    repo = _make_repo(tmp_path)
    _branch_from_main(repo, "a")
    _branch_from_main(repo, "b")

    report = _compose(harness, repo, ["a", "b"])

    commits = [step["commit"] for step in report["steps"]]
    assert len(set(commits)) == 2
    assert commits[-1] == report["composed_sha"]


# --- negative controls: the harness must refuse to guess ---------------------


def test_a_conflict_on_a_path_outside_the_allowlist_is_never_resolved(harness, tmp_path):
    repo = _make_repo(tmp_path)
    _write(repo, "shared.py", "value = 1\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "shared")
    _branch_from_main(repo, "a", appends=["alpha\n"])
    _git(repo, "checkout", "-q", "a")
    _write(repo, "shared.py", "value = 2\n")
    _git(repo, "commit", "-qam", "a edits shared")
    _git(repo, "checkout", "-q", "-B", "b", "main")
    _write(repo, "shared.py", "value = 3\n")
    _git(repo, "commit", "-qam", "b edits shared")
    _git(repo, "checkout", "-q", "main")

    report = _compose(harness, repo, ["a", "b"], resolve_append=[REGISTER])

    step = report["steps"][1]
    assert step["outcome"] == harness.UNRESOLVED
    assert "shared.py" in step["unresolved"]
    assert step["resolved"] == {}
    assert harness.exit_code_for(report) == 2


def test_an_allowlisted_path_that_is_edited_not_appended_is_not_resolved(harness, tmp_path):
    """The allowlist is a permission to resolve, not a promise that resolving is safe."""
    repo = _make_repo(tmp_path)
    _branch_from_main(repo, "a", appends=["alpha\n"])
    _branch_from_main(repo, "b", edits=[("line three", "LINE THREE rewritten")])

    report = _compose(harness, repo, ["a", "b"], resolve_append=[REGISTER])

    step = report["steps"][1]
    assert step["outcome"] == harness.UNRESOLVED, (
        "a rewritten line in an allowlisted file is not an append; guessing at it "
        "would drop the rewrite"
    )
    assert step["unresolved"] == [REGISTER]


def test_a_failed_step_restores_the_tree_it_was_given(harness, tmp_path):
    repo = _make_repo(tmp_path)
    _branch_from_main(repo, "a", appends=["alpha\n"])
    _branch_from_main(repo, "b", edits=[("line three", "LINE THREE rewritten")])

    report = _compose(harness, repo, ["a", "b"], resolve_append=[REGISTER])

    first_commit = report["steps"][0]["commit"]
    assert report["steps"][1]["commit"] == first_commit
    assert report["steps"][1]["tree_restored"] is True


# --- positive control: the real conflict shape does compose -----------------


def test_two_pure_appends_to_the_register_resolve_to_both_blocks(harness, tmp_path):
    repo = _make_repo(tmp_path)
    _branch_from_main(repo, "a", appends=["## 13. pulse 47\n"])
    _branch_from_main(repo, "b", appends=["## 16. pulse 51\n"])

    report = _compose(harness, repo, ["a", "b"], resolve_append=[REGISTER], keep=True)

    step = report["steps"][1]
    assert step["outcome"] == harness.RESOLVED_APPEND_ONLY
    assert step["resolved"] == {REGISTER: harness.RESOLVED_APPEND_ONLY}
    assert harness.exit_code_for(report) == 0

    composed = Path(report["worktree"]) / REGISTER
    text = composed.read_text(encoding="utf-8")
    assert text == "line one\nline two\nline three\n## 13. pulse 47\n## 16. pulse 51\n"

    subprocess.run(["git", "worktree", "remove", "--force", report["worktree"]], cwd=str(repo))


def test_the_union_follows_the_sequence_order(harness, tmp_path):
    repo = _make_repo(tmp_path)
    _branch_from_main(repo, "a", appends=["## A\n"])
    _branch_from_main(repo, "b", appends=["## B\n"])

    report = _compose(harness, repo, ["b", "a"], resolve_append=[REGISTER], keep=True)
    text = (Path(report["worktree"]) / REGISTER).read_text(encoding="utf-8")

    assert text.endswith("## B\n## A\n")
    subprocess.run(["git", "worktree", "remove", "--force", report["worktree"]], cwd=str(repo))


def test_a_stacked_pulse_that_also_inserts_midfile_still_unions(harness, tmp_path):
    """The real queue shape: a stacked head inserts far from EOF *and* appends.

    A resolver that demands the accumulated side be a prefix of the base rejects
    this and reports a conflict that is in fact a pure append on the incoming
    side. That was this harness's own first defect.
    """
    repo = _make_repo(tmp_path)
    _branch_from_main(repo, "stacked", appends=["## 13. stacked\n"], edits=[("line one", "line one")])
    _git(repo, "checkout", "-q", "stacked")
    register = Path(repo) / REGISTER
    text = register.read_text(encoding="utf-8").replace("line two", "line two\ninserted mid-file", 1)
    register.write_text(text, encoding="utf-8")
    _git(repo, "commit", "-qam", "stacked inserts mid-file")
    _git(repo, "checkout", "-q", "main")
    _branch_from_main(repo, "sibling", appends=["## 16. sibling\n"])

    report = _compose(harness, repo, ["stacked", "sibling"], resolve_append=[REGISTER], keep=True)

    step = report["steps"][1]
    assert step["outcome"] == harness.RESOLVED_APPEND_ONLY
    composed = (Path(report["worktree"]) / REGISTER).read_text(encoding="utf-8")
    assert "inserted mid-file" in composed
    assert composed.endswith("## 13. stacked\n## 16. sibling\n")
    subprocess.run(["git", "worktree", "remove", "--force", report["worktree"]], cwd=str(repo))


def test_the_union_helper_refuses_a_non_append_on_the_incoming_side(harness):
    assert harness.append_only_union("base\n", "base\nours\n", "base\ntheirs\n") == (
        "base\nours\ntheirs\n"
    )
    assert harness.append_only_union("base\n", "rewritten\n", "base\ntheirs\n") == (
        "rewritten\ntheirs\n"
    ), "an incoming append lands at EOF whatever the accumulated side says"
    assert harness.append_only_union("base\n", "base\nours\n", "rewritten\n") is None
    assert harness.append_only_union("a\nb\n", "a\nb\nours\n", "b\ntheirs\n") is None, (
        "a side that deleted a base line is not an append"
    )
    assert harness.append_only_union(None, "base\n", "base\ntheirs\n") is None


# --- the test leg is not decorative ----------------------------------------


def test_a_failing_test_selection_fails_the_run(harness, tmp_path):
    repo = _make_repo(tmp_path)
    _branch_from_main(repo, "a")
    _write(repo, "tests/test_planted_failure.py", "def test_planted():\n    assert False\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "plant a failing test")

    report = _compose(harness, repo, ["a"], tests=["tests/test_planted_failure.py"])

    assert report["tests"]["exit_code"] != 0
    assert report["tests"]["failures"] == ["tests/test_planted_failure.py::test_planted"]
    assert harness.exit_code_for(report) == 2


def test_a_passing_test_selection_leaves_the_run_green(harness, tmp_path):
    repo = _make_repo(tmp_path)
    _branch_from_main(repo, "a")
    _write(repo, "tests/test_planted_pass.py", "def test_planted():\n    assert True\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "plant a passing test")

    report = _compose(harness, repo, ["a"], tests=["tests/test_planted_pass.py"])

    assert report["tests"]["exit_code"] == 0
    assert report["tests"]["failures"] == []
    assert harness.exit_code_for(report) == 0


# --- baseline trust --------------------------------------------------------


def test_an_unresolvable_head_is_a_harness_error_not_a_pass(harness, tmp_path):
    repo = _make_repo(tmp_path)
    with pytest.raises(harness.HarnessError):
        _compose(harness, repo, ["no-such-branch"])


def test_the_cli_reports_a_harness_error_with_its_own_exit_code(harness, tmp_path):
    repo = _make_repo(tmp_path)
    report_path = tmp_path / "report.json"
    written = harness.main(
        [
            "--root",
            str(repo),
            "--base",
            "main",
            "--sequence",
            "no-such-branch",
            "--json",
            str(report_path),
        ]
    )
    assert written == 3
    assert not report_path.exists()


def test_the_cli_writes_a_report_and_a_json_artifact(harness, tmp_path):
    repo = _make_repo(tmp_path)
    _branch_from_main(repo, "a", appends=["alpha\n"])
    json_path = tmp_path / "report.json"
    md_path = tmp_path / "report.md"

    code = harness.main(
        [
            "--root",
            str(repo),
            "--base",
            "main",
            "--sequence",
            "a",
            "--json",
            str(json_path),
            "--report",
            str(md_path),
        ]
    )

    assert code == 0
    assert json.loads(json_path.read_text(encoding="utf-8"))["steps"][0]["outcome"] == harness.CLEAN
    assert "All steps composed" in md_path.read_text(encoding="utf-8")


# --- section-identity resolution: the reconciled-head class ------------------
#
# Pulse 64 rewrote the register to contain its siblings' sections. Appending a
# sibling's tail onto that tree reproduces a section it already has, which the
# register's own guard reports as one pulse documented twice. These controls
# pin the narrower rule and its fail-closed edge.

RECONCILED = """\
## 13. Current authoritative state — measured by pulse 47

pulse forty-seven

## 13.1. Current authoritative state — measured by pulse 48

pulse forty-eight
"""

SIBLING_48 = """\
## 13. Current authoritative state — measured by pulse 47

pulse forty-seven

## 13.1. Current authoritative state — measured by pulse 48

pulse forty-eight
"""


def test_a_section_the_tree_already_has_is_not_appended_twice(harness):
    merged, appended, superseded = harness.section_union(RECONCILED, SIBLING_48)
    assert appended == [] and superseded == []
    assert merged.count("measured by pulse 48") == 1


def test_a_section_the_tree_does_not_have_is_appended_in_order(harness):
    merged, appended, _ = harness.section_union(RECONCILED, RECONCILED + "## 29. Later\n\nbody\n")
    assert appended == ["29"]
    assert merged.index("pulse forty-eight") < merged.index("## 29. Later")


def test_a_separator_only_difference_carries_no_content_and_resolves(harness):
    """The real register's collided sections differ by a `---` and a blank line."""
    theirs = RECONCILED.replace("pulse forty-seven\n", "pulse forty-seven\n\n---\n")
    merged, appended, superseded = harness.section_union(RECONCILED, theirs)
    assert merged is not None
    assert appended == [] and superseded == []


def test_negative_control_a_different_body_under_one_identifier_is_refused(harness):
    """Choosing between two different bodies of §13 is an owner decision."""
    theirs = RECONCILED.replace("pulse forty-seven", "a different account of pulse 47")
    assert harness.section_union(RECONCILED, theirs) is None


def test_the_supersede_policy_is_stated_not_assumed(harness):
    """A caller that accepts the existing body must see what it overrode."""
    theirs = RECONCILED.replace("pulse forty-seven", "a different account of pulse 47")
    assert harness.section_union(RECONCILED, theirs) is None
    merged, appended, superseded = harness.section_union(
        RECONCILED, theirs, accept_existing=True
    )
    assert superseded == ["13"] and appended == []
    assert "a different account of pulse 47" not in merged


def test_negative_control_the_rule_is_not_append_anything(harness):
    """Without the rule the sibling is appended; the rule is what prevents it."""
    naive = RECONCILED + SIBLING_48
    assert naive.count("measured by pulse 48") == 2
    merged, _, _ = harness.section_union(RECONCILED, SIBLING_48)
    assert merged.count("measured by pulse 48") == 1


def test_a_reconciled_head_and_its_sibling_compose_without_a_duplicate(harness, tmp_path):
    """End to end on a real repository: a #880-shaped tree, then a #864-shaped head.

    The sibling carries only §13, which the reconciled tree already holds, so the
    two insertions at one anchor differ and git reports a conflict -- exactly the
    real shape. Resolution keeps one §13 and does not append a second.
    """
    repo = _make_repo(tmp_path)
    section_13 = RECONCILED.split("## 13.1.")[0]
    _branch_from_main(repo, "reconciled", appends=[RECONCILED])
    _branch_from_main(repo, "sibling", appends=[section_13])
    report = _compose(harness, repo, ["reconciled", "sibling"], resolve_sections=[REGISTER])
    assert report["unresolved_steps"] == []
    assert report["steps"][1]["outcome"] == harness.RESOLVED_SECTION_UNION
    assert report["steps"][1]["conflicted"] == [REGISTER]
