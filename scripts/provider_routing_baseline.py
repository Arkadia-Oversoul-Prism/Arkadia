#!/usr/bin/env python3
"""Resolve the revision the whole-suite gate compares a candidate against.

`provider-routing.yml` runs the entire suite twice and judges the *difference*
between the two node sets (see `scripts/provider_routing_gate.py`). That design
makes the comparison base a load-bearing input: if the base resolves to the
candidate itself, both logs describe the same tree and the gate cannot fail.

That is exactly what happened on a push to the default branch. The workflow
resolved its base as `git merge-base origin/main "$GITHUB_SHA"`, and on a push
to `main` the merge base of `main` with its own tip *is* the tip, so a
post-merge run would have compared a tree against itself and read green. The
workflow declared no `push` trigger at all, so nothing executed and nothing was
observed -- an absence that reads as a pass.

This script owns the rule, in one place, so it can be executed and tested
instead of asserted in YAML.

Rules (each returns a base that strictly precedes the candidate):

  pull_request       merge base with the target branch
  push               the commit the push replaced (``github.event.before``)
  workflow_dispatch  the first parent when the head *is* the default-branch
                     tip, otherwise the merge base with the default branch

Every rule ends in the same invariant: the base must exist, must be an ancestor
of the candidate, and must not **be** the candidate. A base that fails any of
those is reported as uncomparable (exit 2) rather than silently compared,
because a self-comparison passes for every candidate, including a broken one.

Exit codes are part of the contract:

  0  a comparable base was resolved; JSON on stdout
  2  no comparable base exists for this event; JSON carries ``reason``
  3  the arguments are inconsistent with the event
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys

ZERO_SHA = "0" * 40

RULE_PULL_REQUEST = "merge-base-with-target-branch"
RULE_PUSH = "previous-default-branch-commit"
RULE_DISPATCH_TIP = "first-parent-of-default-branch-tip"
RULE_DISPATCH_BRANCH = "merge-base-with-default-branch"


def _git(*args: str) -> tuple[int, str]:
    completed = subprocess.run(
        ("git", *args), capture_output=True, text=True, check=False
    )
    return completed.returncode, completed.stdout.strip()


def _is_commit(ref: str) -> bool:
    if not ref:
        return False
    code, _ = _git("cat-file", "-e", f"{ref}^{{commit}}")
    return code == 0


def _is_ancestor(ancestor: str, descendant: str) -> bool:
    code, _ = _git("merge-base", "--is-ancestor", ancestor, descendant)
    return code == 0


def _resolved(sha: str) -> str:
    code, out = _git("rev-parse", f"{sha}^{{commit}}")
    if code != 0 or not out:
        raise SystemExit(f"cannot resolve commit {sha!r}")
    return out


def uncomparable(event: str, reason: str, head: str | None = None) -> dict:
    return {
        "event": event,
        "baseline_sha": None,
        "rule": None,
        "head_sha": head,
        "comparable": False,
        "reason": reason,
    }


def _validate(event: str, rule: str, baseline: str, head: str) -> dict:
    """Apply the invariant every rule must satisfy before its base is used."""
    if not _is_commit(baseline):
        return uncomparable(
            event, f"resolved baseline {baseline!r} is not a commit in this clone", head
        )
    base_sha = _resolved(baseline)
    head_sha = _resolved(head)
    if base_sha == head_sha:
        # The self-comparison shape. Reported, never compared: both logs would
        # describe one tree and the verdict would pass for any candidate.
        return uncomparable(
            event,
            "resolved baseline is the candidate itself; a self-comparison passes "
            "for every candidate and is not a judgement",
            head_sha,
        )
    if not _is_ancestor(base_sha, head_sha):
        return uncomparable(
            event,
            f"baseline {base_sha[:12]} is not an ancestor of {head_sha[:12]}; the two "
            "trees are not comparable (rewritten or unrelated history)",
            head_sha,
        )
    return {
        "event": event,
        "baseline_sha": base_sha,
        "rule": rule,
        "head_sha": head_sha,
        "comparable": True,
        "reason": None,
    }


def resolve(
    event: str,
    *,
    head: str | None = None,
    base_ref: str = "origin/main",
    before: str | None = None,
    default_branch: str = "main",
) -> dict:
    """Resolve the comparison base for one event, or report why none exists."""
    if event == "pull_request":
        if not head:
            return uncomparable(event, "a pull_request event needs the head sha")
        code, merge_base = _git("merge-base", base_ref, head)
        if code != 0 or not merge_base:
            return uncomparable(event, f"no merge base with {base_ref}", head)
        return _validate(event, RULE_PULL_REQUEST, merge_base, head)

    if event == "push":
        if not head:
            return uncomparable(event, "a push event needs the head sha")
        if not before or before == ZERO_SHA:
            return uncomparable(
                event,
                "the push carries no previous commit (a new branch or a first "
                "push); there is no merged result to compare against",
                head,
            )
        return _validate(event, RULE_PUSH, before, head)

    if event == "workflow_dispatch":
        if not head:
            return uncomparable(event, "a dispatch needs the head sha")
        head_sha = _resolved(head)
        code, tip = _git("rev-parse", f"origin/{default_branch}^{{commit}}")
        tip_sha = tip if code == 0 else ""
        if tip_sha and head_sha == tip_sha:
            code, first_parent = _git("rev-parse", f"{head_sha}^1")
            if code != 0 or not first_parent:
                return uncomparable(
                    event, "the default-branch tip has no parent to compare against", head_sha
                )
            return _validate(event, RULE_DISPATCH_TIP, first_parent, head_sha)
        code, merge_base = _git("merge-base", f"origin/{default_branch}", head_sha)
        if code != 0 or not merge_base:
            return uncomparable(
                event, f"no merge base with origin/{default_branch}", head_sha
            )
        return _validate(event, RULE_DISPATCH_BRANCH, merge_base, head_sha)

    return uncomparable(event, f"event {event!r} has no comparison rule")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--event", required=True)
    parser.add_argument("--head", default=None)
    parser.add_argument("--base-ref", default="origin/main")
    parser.add_argument("--before", default=None)
    parser.add_argument("--default-branch", default="main")
    args = parser.parse_args(argv)

    result = resolve(
        args.event,
        head=args.head,
        base_ref=args.base_ref,
        before=args.before,
        default_branch=args.default_branch,
    )
    print(json.dumps(result, indent=2, sort_keys=True))
    if result["event"] == "pull_request" and not args.head:
        return 3
    if result["event"] == "push" and not args.head:
        return 3
    return 0 if result["comparable"] else 2


if __name__ == "__main__":
    sys.exit(main())
