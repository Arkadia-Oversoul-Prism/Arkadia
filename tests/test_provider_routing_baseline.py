"""The whole-suite gate's comparison base must precede the candidate.

`provider-routing.yml` is the repository's only *judging* whole-suite surface:
it runs the suite twice and exits on the difference between the two node sets,
so pre-existing debt does not redden an unrelated change. The base revision is
therefore load-bearing. Resolved as `git merge-base origin/main "$GITHUB_SHA"`
on a push to `main`, it returns the tip itself, both runs describe one tree, and
the gate passes for any candidate -- a self-comparison wearing a verdict.

`scripts/provider_routing_baseline.py` owns the rule so it can be executed here
against real git repositories rather than asserted in YAML. These tests drive
it, and each carries the property that would fail if the rule regressed.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "provider_routing_baseline.py"
WORKFLOW = ROOT / ".github" / "workflows" / "provider-routing.yml"

sys.path.insert(0, str(ROOT / "scripts"))
import provider_routing_baseline as baseline  # noqa: E402


# --------------------------------------------------------------------------------------
# A real repository. No mocks: the rule is about merge bases and ancestry, and a
# fake history would only prove that the fake agrees with itself.
# --------------------------------------------------------------------------------------


def _git(repo: Path, *args: str) -> str:
    completed = subprocess.run(
        ("git", *args),
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )
    return completed.stdout.strip()


def _commit(repo: Path, message: str) -> str:
    marker = repo / f"{message}.txt"
    marker.write_text(message, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", message)
    return _git(repo, "rev-parse", "HEAD")


@pytest.fixture()
def linear_repo(tmp_path: Path) -> dict[str, str]:
    """`a <- b <- c` on the default branch, with `origin/main` at `c`."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "gate@example.invalid")
    _git(repo, "config", "user.name", "gate")
    a = _commit(repo, "a")
    b = _commit(repo, "b")
    c = _commit(repo, "c")
    _git(repo, "update-ref", "refs/remotes/origin/main", c)
    return {"repo": str(repo), "a": a, "b": b, "c": c}


def _resolve(repo: str, monkeypatch, **kwargs) -> dict:
    monkeypatch.chdir(repo)
    return baseline.resolve(**kwargs)


# --------------------------------------------------------------------------------------
# The rules.
# --------------------------------------------------------------------------------------


def test_a_push_is_compared_against_the_commit_it_replaced(linear_repo, monkeypatch):
    result = _resolve(
        linear_repo["repo"],
        monkeypatch,
        event="push",
        head=linear_repo["c"],
        before=linear_repo["b"],
    )
    assert result["comparable"] is True
    assert result["baseline_sha"] == linear_repo["b"]
    assert result["rule"] == baseline.RULE_PUSH


def test_a_push_with_no_previous_commit_is_uncomparable(linear_repo, monkeypatch):
    result = _resolve(
        linear_repo["repo"],
        monkeypatch,
        event="push",
        head=linear_repo["c"],
        before=baseline.ZERO_SHA,
    )
    assert result["comparable"] is False
    assert result["baseline_sha"] is None
    assert "no previous commit" in result["reason"]


def test_a_push_whose_before_is_the_head_itself_is_refused(linear_repo, monkeypatch):
    """The self-comparison shape, refused rather than silently compared."""
    result = _resolve(
        linear_repo["repo"],
        monkeypatch,
        event="push",
        head=linear_repo["c"],
        before=linear_repo["c"],
    )
    assert result["comparable"] is False
    assert "self-comparison" in result["reason"]


def test_an_unrelated_before_is_uncomparable(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "gate@example.invalid")
    _git(repo, "config", "user.name", "gate")
    orphan = _commit(repo, "orphan")
    _git(repo, "checkout", "-q", "--orphan", "other")
    _git(repo, "rm", "-rq", "--cached", ".")
    for leftover in repo.glob("*.txt"):
        leftover.unlink()
    other = _commit(repo, "other")
    _git(repo, "update-ref", "refs/remotes/origin/main", orphan)

    result = _resolve(
        repo=str(repo), monkeypatch=monkeypatch, event="push", head=other, before=orphan
    )
    assert result["comparable"] is False
    assert "not an ancestor" in result["reason"]


def test_a_pull_request_uses_the_merge_base_with_its_target(linear_repo, monkeypatch):
    repo = Path(linear_repo["repo"])
    _git(repo, "checkout", "-q", "-b", "feature", linear_repo["b"])
    feature = _commit(repo, "feature")
    result = _resolve(
        repo=str(repo),
        monkeypatch=monkeypatch,
        event="pull_request",
        head=feature,
        base_ref=linear_repo["c"],
    )
    assert result["comparable"] is True
    assert result["baseline_sha"] == linear_repo["b"]
    assert result["rule"] == baseline.RULE_PULL_REQUEST


def test_a_dispatch_on_the_default_branch_tip_uses_its_first_parent(
    linear_repo, monkeypatch
):
    result = _resolve(
        linear_repo["repo"], monkeypatch, event="workflow_dispatch", head=linear_repo["c"]
    )
    assert result["comparable"] is True
    assert result["baseline_sha"] == linear_repo["b"]
    assert result["rule"] == baseline.RULE_DISPATCH_TIP


def test_a_dispatch_on_a_feature_branch_uses_the_merge_base(linear_repo, monkeypatch):
    repo = Path(linear_repo["repo"])
    _git(repo, "checkout", "-q", "-b", "feature", linear_repo["b"])
    feature = _commit(repo, "feature")
    result = _resolve(repo=str(repo), monkeypatch=monkeypatch, event="workflow_dispatch", head=feature)
    assert result["comparable"] is True
    assert result["baseline_sha"] == linear_repo["b"]
    assert result["rule"] == baseline.RULE_DISPATCH_BRANCH


def test_an_unknown_event_has_no_rule(linear_repo, monkeypatch):
    result = _resolve(
        linear_repo["repo"], monkeypatch, event="schedule", head=linear_repo["c"]
    )
    assert result["comparable"] is False
    assert "no comparison rule" in result["reason"]


# --------------------------------------------------------------------------------------
# Negative control: the pre-repair rule, measured on the same repository.
# --------------------------------------------------------------------------------------


def test_the_pre_repair_rule_is_a_self_comparison_the_invariant_refuses(
    linear_repo, monkeypatch
):
    """The exact shape that shipped: `merge-base origin/main <push sha>` on a push.

    On a push to the default branch that resolves to the head itself. The control
    feeds that value to the invariant the script applies and asserts it is
    refused -- so the detector is not merely described, it bites on the defect.
    """
    repo = linear_repo["repo"]
    monkeypatch.chdir(repo)
    pre_repair = _git(Path(repo), "merge-base", "origin/main", linear_repo["c"])
    assert pre_repair == linear_repo["c"], "the pre-repair rule must be a self-comparison here"

    refused = baseline._validate("push", baseline.RULE_PUSH, pre_repair, linear_repo["c"])
    assert refused["comparable"] is False
    assert "self-comparison" in refused["reason"]


# --------------------------------------------------------------------------------------
# Command-line contract: exit status is the verdict the workflow reads.
# --------------------------------------------------------------------------------------


def _run(repo: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        (sys.executable, str(SCRIPT), *args),
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
    )


def test_cli_exits_zero_with_the_resolved_base(linear_repo):
    completed = _run(
        linear_repo["repo"],
        "--event",
        "push",
        "--head",
        linear_repo["c"],
        "--before",
        linear_repo["b"],
    )
    assert completed.returncode == 0
    assert json.loads(completed.stdout)["baseline_sha"] == linear_repo["b"]


def test_cli_exits_two_when_no_comparable_base_exists(linear_repo):
    completed = _run(
        linear_repo["repo"],
        "--event",
        "push",
        "--head",
        linear_repo["c"],
        "--before",
        baseline.ZERO_SHA,
    )
    assert completed.returncode == 2
    assert json.loads(completed.stdout)["comparable"] is False


# --------------------------------------------------------------------------------------
# Wiring: the gate must execute the rule, on the event that needs it.
# --------------------------------------------------------------------------------------


def _trigger_block() -> dict:
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    return workflow.get(True) or workflow.get("on") or {}


def _steps() -> list[dict]:
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    steps: list[dict] = []
    for job in workflow.get("jobs", {}).values():
        steps.extend(job.get("steps", []))
    return steps


def _run_scripts() -> str:
    """Executable lines of every `run:` block, with YAML shell comments dropped."""
    executable: list[str] = []
    for step in _steps():
        for line in (step.get("run") or "").splitlines():
            if line.lstrip().startswith("#"):
                continue
            executable.append(line)
    return "\n".join(executable)


def test_the_whole_suite_gate_judges_pushes_to_the_default_branch():
    push = _trigger_block().get("push")
    assert push is not None, (
        "provider-routing.yml judges pull requests and never a push, so the merged "
        "result is unobserved: a regression that only appears in composition lands "
        "and no whole-suite run reports it."
    )
    if isinstance(push, dict) and push.get("branches"):
        assert "main" in push["branches"]


def test_the_gate_resolves_its_base_with_the_script_rather_than_inline_shell():
    scripts = _run_scripts()
    assert "scripts/provider_routing_baseline.py" in scripts, (
        "the comparison base is resolved by shell inline, where the self-comparison "
        "shape cannot be executed by a test"
    )


def test_the_push_event_hands_the_replaced_commit_to_the_script():
    env_text = "\n".join(str(step.get("env") or "") for step in _steps())
    assert "github.event.before" in env_text, (
        "the push trigger supplies the commit it replaced as `github.event.before`; "
        "without it the script has no post-merge baseline to use"
    )


def test_the_gate_no_longer_computes_a_merge_base_for_a_push():
    """A `merge-base origin/<branch> <push sha>` on a push is the defect itself."""
    scripts = _run_scripts()
    assert "git merge-base" not in scripts, (
        "the comparison base is still resolved inline; `merge-base origin/main <sha>` "
        "on a push to main returns the sha, so the gate compares a tree with itself"
    )
