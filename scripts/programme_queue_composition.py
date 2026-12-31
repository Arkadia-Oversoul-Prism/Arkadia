#!/usr/bin/env python3
"""Programme queue composition oracle.

The programme accumulates one pull request per pulse. Every pulse appends its
authoritative-state section to the *same* register file, at the same anchor, so
two pulses that are each individually mergeable cannot both be merged: git sees
two insertions at one position and reports a conflict. The queue is therefore
not a stack that a reader can trust -- it is an untested combination.

This harness answers the only question that matters for merge order:

    does this sequence of heads actually compose, and if not, exactly where?

It is read-only with respect to the remote. It never pushes, never merges into a
branch other than a throw-away detached worktree, and never touches the working
tree of the caller.

Two properties are load-bearing and are stated rather than assumed:

  * ``CLEAN`` means git merged the head with no conflict. It does **not** mean
    the composed tree passes its tests. Tests are a separate, opt-in step, and
    a clean textual merge is the weakest possible evidence of compatibility.
  * ``RESOLVED`` is only ever claimed for a conflict whose two sides are pure
    end-of-file appends over the merge-base blob, and only for a path the caller
    explicitly allowlisted. Anything else -- a mid-file edit, a deleted line, an
    unlisted path -- is reported as an unresolved conflict and fails closed. An
    automatic resolution that guesses is worse than a conflict a human reads.

Usage::

    python scripts/programme_queue_composition.py \\
        --base main \\
        --sequence origin/pr/863,origin/pr/864 \\
        --resolve-append docs/programme/ARK-ECOSYSTEM-001-REGISTER.md \\
        --test tests/test_arkadia_one_foundation_acceptance.py \\
        --json out.json

Exit codes: ``0`` composed with no unresolved conflict, ``2`` an unresolved
conflict remains (or a test selection failed), ``3`` the harness could not
establish a trustworthy baseline.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

RESOLVED_APPEND_ONLY = "RESOLVED_APPEND_ONLY"
RESOLVED_SECTION_UNION = "RESOLVED_SECTION_UNION"
UNRESOLVED = "UNRESOLVED"
CLEAN = "CLEAN"


class HarnessError(RuntimeError):
    """The harness cannot establish a trustworthy baseline."""


def _git(args, cwd, check=True):
    proc = subprocess.run(
        [
            "git",
            "-c",
            "user.name=composition-oracle",
            "-c",
            "user.email=composition-oracle@invalid",
            *args,
        ],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
    )
    if check and proc.returncode != 0:
        raise HarnessError(
            f"git {' '.join(args)} failed in {cwd}: {proc.stderr.strip() or proc.stdout.strip()}"
        )
    return proc


def resolve_ref(ref, cwd):
    proc = _git(["rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"], cwd, check=False)
    if proc.returncode != 0:
        raise HarnessError(f"cannot resolve {ref!r} to a commit")
    return proc.stdout.strip()


def conflicted_paths(cwd):
    proc = _git(["diff", "--name-only", "--diff-filter=U"], cwd, check=False)
    return [line for line in proc.stdout.splitlines() if line.strip()]


def stage_blob(stage, path, cwd):
    """Return the text of ``path`` at merge stage 1 (base), 2 (ours) or 3 (theirs)."""
    proc = subprocess.run(
        ["git", "show", f":{stage}:{path}"],
        cwd=str(cwd),
        capture_output=True,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
    )
    if proc.returncode != 0:
        return None
    return proc.stdout.decode("utf-8", "surrogateescape")


def append_only_union(base, ours, theirs):
    """Union an incoming pure end-of-file append onto the tree being composed.

    The soundness condition is one-sided, and it is worth stating precisely
    because a symmetric-looking check is wrong here:

      * the **incoming** side must be the merge base plus a tail. If it is, its
        entire change is "insert these lines at EOF", and applying that change to
        *any* tree is literally appending the tail -- no guess is made about the
        tree it lands on.
      * the **accumulated** side needs no such condition. It may already carry
        other pulses' appended blocks, or unrelated insertions elsewhere in the
        file; neither changes what "append at EOF" means. Requiring the base to be
        a prefix of it rejects the real conflict shape, where a stacked pulse also
        inserts a line far from EOF.

    What is refused is an incoming side that rewrote, reordered or deleted a line
    the base already carried: its tail is no longer "the lines it added", so
    appending it would silently drop that change. ``None`` means fail closed.
    """
    if base is None or ours is None or theirs is None:
        return None
    if not theirs.startswith(base):
        return None
    return ours + theirs[len(base):]


_SECTION_HEADING = re.compile(r"^##\s+([0-9]+(?:\.[0-9]+)*)\.?\s")
_SECTION_SEPARATOR = re.compile(r"^(?:-{3,})?\s*$")


def split_sections(text):
    """``(preamble, [(identifier, body)])`` at ``## `` level.

    A section owns every line up to the next ``## `` heading, so its ``###``
    sub-blocks travel with it and are never separated from their parent.
    """
    preamble = []
    sections = []
    for line in text.splitlines(keepends=True):
        match = _SECTION_HEADING.match(line)
        if match:
            sections.append((match.group(1), [line]))
        elif sections:
            sections[-1][1].append(line)
        else:
            preamble.append(line)
    return "".join(preamble), [(ident, "".join(body)) for ident, body in sections]


def _section_body(body):
    """A body with its trailing blank/``---`` separator lines removed."""
    lines = body.splitlines()
    while lines and _SECTION_SEPARATOR.match(lines[-1]):
        lines.pop()
    return [line.rstrip() for line in lines]


def section_union(ours, theirs, accept_existing=False):
    """Union an incoming document onto the accumulated one *by section identity*.

    Pulse 69's ``append_only_union`` is sound for a head that carries only its own
    block. It is wrong for a **reconciled** head: pulse 64 rewrote the register to
    contain its siblings' sections, so appending a sibling's tail reproduces a
    section the tree already has, and the register's own guard then reports the
    same pulse twice.

    The rule here is narrower than "append": an incoming section is appended only
    when its identifier is absent. When the identifier is already present the
    bodies must be equal *modulo the separator lines between sections* -- a
    difference that carries no content. Anything else returns ``None``, because
    choosing between two different bodies of one section is an owner decision, not
    a merge convenience -- unless the caller states that policy, in which case the
    already-present body is kept and the superseded identifiers are returned so the
    choice is visible in the report rather than buried in a merge commit.
    """
    preamble, ours_sections = split_sections(ours)
    _, theirs_sections = split_sections(theirs)
    seen = {ident: body for ident, body in ours_sections}
    appended = []
    superseded = []
    for ident, body in theirs_sections:
        if ident in seen:
            if _section_body(seen[ident]) != _section_body(body):
                if not accept_existing:
                    return None
                superseded.append(ident)
            continue
        seen[ident] = body
        ours_sections.append((ident, body))
        appended.append(ident)
    return preamble + "".join(body for _, body in ours_sections), appended, superseded


def resolve_section_conflicts(cwd, allowlist, accept_existing=False):
    """Resolve every remaining conflicted path by section identity.

    Returns ``(resolved, unresolved)`` with the same contract as
    :func:`resolve_append_conflicts`. Called after it, so a path it already
    resolved is no longer conflicted.
    """
    resolved = {}
    unresolved = []
    for path in conflicted_paths(cwd):
        if path not in allowlist:
            unresolved.append(path)
            continue
        ours = stage_blob(2, path, cwd)
        theirs = stage_blob(3, path, cwd)
        if ours is None or theirs is None:
            unresolved.append(path)
            continue
        outcome = section_union(ours, theirs, accept_existing=accept_existing)
        if outcome is None:
            unresolved.append(path)
            continue
        merged, appended, superseded = outcome
        target = os.path.join(str(cwd), path)
        os.makedirs(os.path.dirname(target) or str(cwd), exist_ok=True)
        with open(target, "w", encoding="utf-8", newline="") as handle:
            handle.write(merged)
        _git(["add", "--", path], cwd)
        resolved[path] = RESOLVED_SECTION_UNION
        resolved.setdefault("_appended", {})[path] = appended
        resolved.setdefault("_superseded", {})[path] = superseded
    return resolved, unresolved


def resolve_append_conflicts(cwd, allowlist):
    """Resolve every conflicted path that is an allowlisted pure append.

    Returns ``(resolved, unresolved)`` where ``resolved`` maps path -> resolution
    kind and ``unresolved`` is the list of paths this harness refuses to guess at.
    """
    resolved = {}
    unresolved = []
    for path in conflicted_paths(cwd):
        if path not in allowlist:
            unresolved.append(path)
            continue
        base = stage_blob(1, path, cwd)
        ours = stage_blob(2, path, cwd)
        theirs = stage_blob(3, path, cwd)
        merged = append_only_union(base, ours, theirs)
        if merged is None:
            unresolved.append(path)
            continue
        target = os.path.join(str(cwd), path)
        os.makedirs(os.path.dirname(target) or str(cwd), exist_ok=True)
        with open(target, "w", encoding="utf-8", newline="") as handle:
            handle.write(merged)
        _git(["add", "--", path], cwd)
        resolved[path] = RESOLVED_APPEND_ONLY
    return resolved, unresolved


def run_test_selection(cwd, selections, timeout):
    """Run one pytest invocation over the given paths on the composed tree."""
    if not selections:
        return None
    env = {**os.environ}
    env.setdefault("PYTHONPATH", os.path.join(str(cwd), "archive", "legacy_python"))
    cmd = [sys.executable, "-m", "pytest", *selections, "-q", "-rEf"]
    started = time.time()
    try:
        proc = subprocess.run(
            cmd, cwd=str(cwd), capture_output=True, text=True, env=env, timeout=timeout
        )
    except subprocess.TimeoutExpired:
        return {
            "command": " ".join(cmd),
            "timed_out": True,
            "timeout_seconds": timeout,
            "duration_seconds": round(time.time() - started, 1),
            "exit_code": None,
            "summary": None,
            "failures": [],
        }
    lines = [line for line in proc.stdout.splitlines() if line.strip()]
    failures = [
        line.split(" - ")[0].replace("FAILED ", "").replace("ERROR ", "").strip()
        for line in lines
        if line.startswith("FAILED ") or line.startswith("ERROR ")
    ]
    return {
        "command": " ".join(cmd),
        "exit_code": proc.returncode,
        "duration_seconds": round(time.time() - started, 1),
        "summary": lines[-1] if lines else None,
        "failures": sorted(failures),
    }


def compose(
    base,
    sequence,
    root,
    resolve_append=(),
    resolve_sections=(),
    accept_existing_sections=False,
    keep=False,
    tests=(),
    timeout=1800,
):
    """Merge ``sequence`` onto ``base`` in a throw-away worktree and report each step."""
    root = str(root)
    base_sha = resolve_ref(base, root)
    worktree = tempfile.mkdtemp(prefix="composition-")
    steps = []
    composed_sha = None
    try:
        resolved_worktree = os.path.join(worktree, "tree")
        _git(["worktree", "add", "--detach", resolved_worktree, base_sha], root)
        allowlist = set(resolve_append)
        section_allowlist = set(resolve_sections)
        for label in sequence:
            head_sha = resolve_ref(label, root)
            before = _git(["rev-parse", "HEAD"], resolved_worktree).stdout.strip()
            merge = _git(["merge", "--no-edit", head_sha], resolved_worktree, check=False)
            if merge.returncode == 0:
                steps.append(
                    {
                        "head": label,
                        "sha": head_sha,
                        "outcome": CLEAN,
                        "conflicted": [],
                        "resolved": {},
                        "commit": _git(["rev-parse", "HEAD"], resolved_worktree).stdout.strip(),
                    }
                )
                continue
            paths = conflicted_paths(resolved_worktree)
            resolved, unresolved = resolve_append_conflicts(resolved_worktree, allowlist)
            section_kind = False
            if unresolved and section_allowlist:
                by_section, unresolved = resolve_section_conflicts(
                    resolved_worktree, section_allowlist, accept_existing_sections
                )
                appended_sections = by_section.pop("_appended", {})
                superseded_sections = by_section.pop("_superseded", {})
                resolved = {**resolved, **by_section}
                section_kind = bool(by_section)
                if appended_sections:
                    resolved["_appended_sections"] = appended_sections
                if superseded_sections:
                    resolved["_superseded_sections"] = superseded_sections
            if unresolved:
                _git(["merge", "--abort"], resolved_worktree, check=False)
                after = _git(["rev-parse", "HEAD"], resolved_worktree).stdout.strip()
                steps.append(
                    {
                        "head": label,
                        "sha": head_sha,
                        "outcome": UNRESOLVED,
                        "conflicted": sorted(paths),
                        "unresolved": sorted(unresolved),
                        "resolved": resolved,
                        "commit": after,
                        "tree_restored": after == before,
                    }
                )
                continue
            _git(["commit", "--no-edit", "--quiet"], resolved_worktree)
            steps.append(
                {
                    "head": label,
                    "sha": head_sha,
                    "outcome": RESOLVED_SECTION_UNION if section_kind else RESOLVED_APPEND_ONLY,
                    "conflicted": sorted(paths),
                    "unresolved": [],
                    "resolved": resolved,
                    "commit": _git(["rev-parse", "HEAD"], resolved_worktree).stdout.strip(),
                }
            )
        composed_sha = _git(["rev-parse", "HEAD"], resolved_worktree).stdout.strip()
        test_result = run_test_selection(resolved_worktree, list(tests), timeout) if tests else None
        report = {
            "base": base,
            "base_sha": base_sha,
            "sequence": list(sequence),
            "resolve_append": sorted(allowlist),
            "resolve_sections": sorted(section_allowlist),
            "steps": steps,
            "composed_sha": composed_sha,
            "unresolved_steps": [s["head"] for s in steps if s["outcome"] == UNRESOLVED],
            "tests": test_result,
        }
        if keep:
            report["worktree"] = resolved_worktree
        return report
    finally:
        if not keep:
            shutil.rmtree(worktree, ignore_errors=True)


def exit_code_for(report):
    if report.get("unresolved_steps"):
        return 2
    tests = report.get("tests")
    if tests and tests.get("exit_code") not in (0,):
        return 2
    return 0


def render_markdown(report):
    lines = [
        f"# Queue composition — base `{report['base']}` @ `{report['base_sha'][:12]}`",
        "",
        "| Step | Head | Outcome | Conflicted |",
        "| --- | --- | --- | --- |",
    ]
    for index, step in enumerate(report["steps"], start=1):
        conflicted = ", ".join(step["conflicted"]) or "—"
        lines.append(
            f"| {index} | `{step['head']}` | {step['outcome']} | {conflicted} |"
        )
    lines.append("")
    unresolved = report.get("unresolved_steps") or []
    if unresolved:
        lines.append(f"**Unresolved:** {', '.join(f'`{h}`' for h in unresolved)}")
    else:
        lines.append("**All steps composed.** A clean merge is not a green tree; see `tests`.")
    tests = report.get("tests")
    if tests:
        lines.append("")
        lines.append(f"Tests: `{tests['summary']}` (exit `{tests['exit_code']}`)")
        if tests["failures"]:
            lines.append("")
            lines.append("Failing/error nodes:")
            lines.extend(f"- `{node}`" for node in tests["failures"])
    return "\n".join(lines) + "\n"


def parse_sequence(values):
    sequence = []
    for value in values or []:
        sequence.extend(part for part in value.split(",") if part.strip())
    return sequence


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", default="main", help="commit/ref the sequence is merged onto")
    parser.add_argument(
        "--sequence",
        action="append",
        default=[],
        help="comma-separated refs, merged in the order given (repeatable)",
    )
    parser.add_argument(
        "--resolve-append",
        action="append",
        default=[],
        help="path that may be resolved when both sides are pure end-of-file appends (repeatable)",
    )
    parser.add_argument(
        "--resolve-sections",
        action="append",
        default=[],
        help="path that may be resolved by section identity when a reconciled head already "
        "carries its siblings' sections (repeatable)",
    )
    parser.add_argument(
        "--accept-existing-sections",
        action="store_true",
        help="when two bodies of one section identifier differ, keep the accumulated one and "
        "record it as superseded instead of failing closed",
    )
    parser.add_argument(
        "--test", action="append", default=[], help="pytest path to run on the composed tree"
    )
    parser.add_argument("--timeout", type=int, default=1800, help="test-selection timeout (s)")
    parser.add_argument("--root", default=".", help="repository to compose from")
    parser.add_argument("--json", help="write the machine report here")
    parser.add_argument("--report", help="write the markdown report here")
    parser.add_argument("--keep", action="store_true", help="keep the composed worktree")
    args = parser.parse_args(argv)

    sequence = parse_sequence(args.sequence)
    if not sequence:
        parser.error("at least one --sequence entry is required")
    try:
        report = compose(
            args.base,
            sequence,
            args.root,
            resolve_append=args.resolve_append,
            resolve_sections=args.resolve_sections,
            accept_existing_sections=args.accept_existing_sections,
            keep=args.keep,
            tests=args.test,
            timeout=args.timeout,
        )
    except HarnessError as error:
        print(f"composition harness: {error}", file=sys.stderr)
        return 3

    markdown = render_markdown(report)
    print(markdown)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as handle:
            json.dump(report, handle, indent=2, sort_keys=True)
            handle.write("\n")
    if args.report:
        with open(args.report, "w", encoding="utf-8") as handle:
            handle.write(markdown)
    return exit_code_for(report)


if __name__ == "__main__":
    sys.exit(main())
