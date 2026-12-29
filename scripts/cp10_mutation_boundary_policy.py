"""M02A — CP10 mutation-boundary policy (testable without git).

Legitimate surfaces may change. Constitutional dual-shell V3 and active V2
implementations are forbidden. Unknown top-level paths are rejected.
"""
from __future__ import annotations

import re

# The allowlist must be a complete inventory of legitimate surfaces: it runs on
# every main push, so ANY surface omitted here turns the canonical branch red.
# Each omission below was proven by merged history, not speculation.
#
# Root-level narrative docs (`AGENTS.md`, `ROADMAP.md`, ...) are first-class
# product surfaces: AGENTS.md is the repository's persistent agent memory and is
# committed by ordinary work. Omitting them rejected the EL-01..10 substrate PR
# (#97) and the Solariun thread-navigation PR (#104). `[^/]+[.]md$` admits only
# top-level markdown. `conftest.py` is the test-session root fixture and is
# committed by ordinary work; omitting it rejected a bootstrap commit. Both are
# deliberately top-level-only literals — they do not open nested paths.
#
# The true allowlist is the set of tracked repository surfaces: every top-level
# entry in `git ls-files` is enumerated here or admitted by the generic rules, and
# test_allowlist_covers_every_tracked_surface asserts exactly that against the live
# tree. An allowlist that omits a surface the repository
# tracks does not tighten the boundary — it reddens CI on the next unrelated merge
# (this bug class recurred across EDEN-OPS-02, EL-01..10 #97, Solariun #104).
#
# The path count is a point-in-time reading, not part of the invariant, so it is
# not pinned here — it drifts on every merge and a stale figure reads as a claim.
# Measured for reference: 1726 at `d798811` (the revision whose baseline the
# fitness fixture records), 1727 at the console-merge revision `cc95487`, 1732 on
# `main` at `357fbd8` (2026-10-03). Verified by `git ls-tree -r --name-only <sha>`.
# Constitutional limits live in the FORBID_V3/V2 stage and the unknown-root
# rejection, not in the breadth of this admit-list.
#
# This module is the SINGLE source of the boundary decision: the CP10 workflow
# executes `--judge` (and `--resolve-range`) instead of carrying its own copy of
# the regex. A second hand-maintained copy was a composability defect — the gate
# and the tests that prove it could disagree with the code that actually ran.
LEGIT = re.compile(
    r"^("
    # engines, product and runtime surfaces
    # alxai/ is the AL-XAI-04 deterministic reconciliation engine
    # (__init__, protocol, reconcile), merged to main via PR #298 and consumed by
    # tests/conformance/test_alxai04.py. Same omission class: tracked while this
    # allowlist still omitted it, so three fitness tests were red on main and the
    # CP10 gate would reject the next ordinary commit touching the tree (measured:
    # exactly three rejected tracked paths, all under alxai/). It is a first-class
    # product surface, not scratch space, so it is enumerated explicitly.
    r"\.github/|web/|api/|solspire/|kernel/|weaver/|lab/|tests/|docs/|scripts/|alxai/"
    # apps/ carries isolated, independently built product surfaces. Arkadia One
    # (apps/arkadia-one) is the authenticated project-to-evidence slice, built by
    # its own Vercel project from apps/arkadia-one/vercel.json. Enumerated in the
    # same change that introduces the tree so the completeness invariant
    # (test_allowlist_covers_every_tracked_surface) stays green and CP10 does not
    # reject the next ordinary commit touching it.
    r"|apps/"
    # runtime_worker/ is the isolated READ/LIST worker service. It is a
    # subordinate execution surface with no canonical authority; enumerated in
    # the same change that introduces it so the CP10 completeness invariant
    # stays green.
    r"|runtime_worker/"
    # google_workspace/ is the Weaver Google Workspace Attention Bus Apps Script surface introduced by PR #311.
    r"|google_workspace/"
    r"|enterprises/|knowledge/|persistence/|spiral_grove/|android/|arkadia-android/|sonata-android/"
    # arkadia-console-android/ is the native Arkadia Console Android project, merged
    # to main via PRs #233/#234/#235. It was tracked while this allowlist still
    # omitted it, so the CP10 gate rejected the merge that introduced it and left
    # three fitness tests red on main (test_allowlist_admits_every_tracked_top_level_prefix,
    # test_allowlist_covers_every_tracked_surface,
    # test_delegated_verdict_admits_every_tracked_surface). It is a first-class
    # product surface (Kotlin sources, Gradle build, resources), not scratch space,
    # so it is enumerated rather than left to the generic rules.
    r"|arkadia-console-android/"
    # arkadia-webview-poc/ is the restricted Android WebView proof of concept
    # (Kotlin sources, Gradle build, AndroidManifest), merged to main via PR #608
    # (merge e67c1faf0a). Same omission class as arkadia-console-android/: it is
    # tracked while this allowlist still omitted it, so three fitness tests were
    # red on main (test_allowlist_admits_every_tracked_top_level_prefix,
    # test_allowlist_covers_every_tracked_surface,
    # test_delegated_verdict_admits_every_tracked_surface) and the CP10 gate would
    # reject the next ordinary commit touching the tree. The omission landed
    # silently because the gate is path-filtered and #608 touched neither
    # `tests/**` nor any path in this gate's own filter, so the completeness
    # invariant was not executed at that revision. It is a first-class product
    # surface (a companion Android client, built by
    # .github/workflows/arkadia-android-webview-poc.yml), not scratch space, so it
    # is enumerated rather than left to the generic rules. The trailing slash keeps
    # it from over-admitting lookalike roots such as `arkadia-webview-poc-evil/`.
    r"|arkadia-webview-poc/"
    # mie-android/ is the standalone Musical Intention Engine Studio Android client
    # (Kotlin sources, Gradle build, AndroidManifest, resources), introduced by
    # PR #754, built by .github/workflows/mie-studio-android.yml. Same
    # omission class as arkadia-console-android/ and arkadia-webview-poc/: the tree
    # is tracked while this allowlist omitted it, so three fitness tests are red on
    # the #754 tree (test_allowlist_admits_every_tracked_top_level_prefix,
    # test_allowlist_covers_every_tracked_surface,
    # test_delegated_verdict_admits_every_tracked_surface — measured 3 failed /
    # 73 passed there against 76 passed on main) and the CP10 gate would reject the
    # next ordinary commit touching the tree. It is a first-class product surface
    # (a companion Android client), not scratch space, so it is enumerated rather
    # than left to the generic rules. The trailing slash keeps it from over-admitting
    # lookalike roots such as `mie-android-evil/` or `mie-androidx/`.
    r"|mie-android/"
    r"|app/|architecture/|arkana_rasa/|arkana_space/|bot/|codex/|collective/"
    r"|corpus/|forge/|governance/|openclaw/|orchestration/|providers/|sanctum/|static/"
    # opportunity_radar/ carries the SAPZ capture MVP persisted state
    # (opportunity_radar/SAPZ_CAPTURE_STATE.md), merged via PR #110. It landed
    # before this allowlist was completed, so CP10 was red on the #110 merge and
    # green on the next one: the gate diffed only the tip commit's first parent,
    # and a merge commit whose first parent already contains the path reports no
    # change, so the offender never reappeared to fail. That masking is closed
    # separately by resolve_range_endpoint(), which judges base..HEAD; the surface
    # still has to be enumerated, not inherited.
    r"|opportunity_radar/"
    # reconciliation/ carries the upstream causal-continuity forensic record
    # (reconciliation/UPSTREAM-CAUSAL-CONTINUITY-01.md), merged via PR #180. It is a
    # first-class control-plane artifact, not a scratch surface, so it is enumerated
    # rather than left to the generic rules. Omitting it rejected the very PR that
    # merged it and left three fitness tests red on main
    # (test_allowlist_admits_every_tracked_top_level_prefix,
    # test_allowlist_covers_every_tracked_surface,
    # test_delegated_verdict_admits_every_tracked_surface).
    r"|reconciliation/"
    # economic_seams/ is the provider-neutral economic seam engine (__init__,
    # engine, correlation, market_data, nocopo), merged to main. It was tracked
    # while this allowlist still omitted it, so three fitness tests were red on
    # main and the CP10 gate rejected the merge that introduced it
    # (39cd05e "fix: repair correlation source registry syntax" touches only
    # economic_seams/correlation.py and is judged FAIL by --judge). A later
    # non-merge commit touching the tree reddens the gate for the same reason.
    r"|economic_seams/"
    # musical-intention-engine/ is the MIE control-plane corpus (constitution,
    # field recon, interaction canvas, musical-object spec, prototype loop,
    # decisions, experiments, research) that issue #209's MVP build reads from.
    # Same omission class: tracked, omitted, three fitness tests red on main.
    r"|musical-intention-engine/"
    # research/ is the control-plane research corpus (Oversoul Prism lattice
    # reconstruction, node transformation, convergence, conflict, verification,
    # resolution, acceptance), merged to main via PRs #277-#288. It was tracked
    # while this allowlist still omitted it, so three fitness tests were red on
    # main and the CP10 gate would reject the next ordinary commit touching the
    # tree (measured at ebe09a6: 15 offenders under research/). It is a
    # first-class control-plane artifact, not scratch space, so it is enumerated
    # rather than left to the generic rules.
    r"|research/"
    # schemas/ carries the versioned public wire contracts (currently
    # schemas/arkana/signal/1.0/arkana-signal.schema.json, merged via PR #286
    # "ARCH-01: define Arkana Signal Fabric v1"). Same omission class: tracked,
    # omitted, three fitness tests red on main. A published contract is a
    # first-class product surface, so it is enumerated explicitly.
    r"|schemas/"
    # federation/ carries the Agentic Civic Federation domain contract
    # (federation/agent_card.py, the versioned Agent Card / Passport schema v0.1
    # of issue #433). Enumerated in the same change that introduces the tree:
    # the completeness invariant (test_allowlist_covers_every_tracked_surface)
    # rejects any tracked surface this list omits, so the first commit touching
    # federation/ would otherwise redden the CP10 gate on main. A published
    # identity contract is a first-class product surface, not scratch space.
    r"|federation/"
    # deploy/ carries the external N-ATLaS validation-gateway image
    # (deploy/n-atlas-server/{Dockerfile,app.py,requirements.txt,README.md}),
    # merged to main via PR #352 (merge a27c6c80). It was tracked while this
    # allowlist still omitted it, so the CP10 gate rejected the #352 push to main
    # (run 37695297845) and left three fitness tests red on main
    # (test_allowlist_admits_every_tracked_top_level_prefix,
    # test_allowlist_covers_every_tracked_surface,
    # test_delegated_verdict_admits_every_tracked_surface). It is a first-class
    # deployment surface the repository tracks, not scratch space, so it is
    # enumerated rather than left to the generic rules. (The generic
    # `Dockerfile$` rule did not cover it: the file is nested, not root-level.)
    # Revived against current main on a fresh branch after PR #354 was closed
    # unmerged (sovereign 2026-10-10 directive: "Preserve this change for a
    # fresh branch/PR composed against current main").
    r"|deploy/"
    # growth/ carries the governed Voice of Belonging content cadence state
    # machine (growth/voice_of_belonging.py, merged via PR #349 "add governed
    # Voice of Belonging state machine"). Same omission class as deploy/: the
    # tree is tracked while the allowlist omits it, so the completeness invariant
    # (test_allowlist_covers_every_tracked_surface) is red on main and the next
    # ordinary commit touching growth/ reddens the CP10 gate. It is a
    # first-class operating-layer source surface, so it is enumerated.
    r"|growth/"
    # executive_office/ carries the ARKADIA-CHIEF-001 founding scaffold
    # (identity record, authority policy, broker/control/registry modules,
    # integration map and runbook), introduced by PR #657. Enumerated in the
    # same change that introduces the tree: the completeness invariant
    # (test_allowlist_covers_every_tracked_surface) rejects any tracked surface
    # this list omits, so the first commit touching executive_office/ would
    # otherwise redden the CP10 gate. Measured on PR #657's own head: the
    # delegated judge exits 1 with "Unexpected path outside legitimate
    # surfaces: executive_office/ARCHITECTURE.md" (17 tracked paths), and
    # tests/test_m02a_ci_gate_integrity.py is 3 failed / 69 passed, while both
    # are green on main. The tree is a first-class product surface (the
    # proposal is inert: lifecycle_status PROPOSED_NOT_COMMISSIONED,
    # default_effect DENY), not scratch space, so it is enumerated rather than
    # left to the generic rules. The trailing slash keeps it from
    # over-admitting lookalike roots such as `executive_office_evil/`.
    r"|executive_office/"
    # execution_authority/ carries the AO1-EXEC-AUTH-v1 execution-authority gate
    # (Ed25519 envelope, key registry, consumption store, hash-chained audit) and
    # the one wired boundary in api/key_routes.py. Enumerated in the same change
    # that introduces the tree: the completeness invariant
    # (test_allowlist_covers_every_tracked_surface) rejects any tracked surface
    # this list omits, so the first commit touching execution_authority/ would
    # otherwise redden CP10. It is a first-class security surface, not scratch
    # space. The trailing slash keeps it from over-admitting lookalikes.
    r"|execution_authority/"
    # runtime state, archive and asset trees the repository tracks
    r"|data/|archive/|artifacts/|attached_assets/|\"?attached_assets/"
    # vault/ tracks only its scaffold; generated notes stay outside the boundary
    r"|vault/(Index/|Templates/|[A-Za-z]+/[.]gitkeep$)"
    # agent/operator scaffolding
    r"|\.agents/|\.bootstrap/|\.replit_integration_files/"
    # root-level files (exact where a prefix would over-admit)
    r"|conftest\.py$|pytest\.ini$|entrypoint\.sh$|firestore\.rules$|github_corpus\.py$"
    r"|railway\.json$|vercel\.json$|\.replit$|\.env\.example$"
    r"|render|package|pnpm-|requirements|pyproject|README|LICENSE"
    r"|\.gitignore|\.npmrc|\.editorconfig|Makefile|Dockerfile$"
    # gitleaks config read by the full-history secret-scan gate (root-level)
    r"|\.gitleaks\.toml$"
    # root-level markdown only ([^/] forbids nested paths)
    r"|[^/]+\.md$"
    r")"
)
FORBID_V3 = re.compile(r"SolSpireExperienceV3\.tsx$")
FORBID_V2 = re.compile(r"SolSpireExperienceV2\.tsx$")


def resolve_range_endpoint(
    event: dict, *, ref_exists: bool = True
) -> tuple[str | None, str]:
    """Return ``(base_ref, reason)`` for the commit range a CP10 run must judge.

    The gate historically diffed ``HEAD^ HEAD``. A pull-request run executes on the
    PR's head commit, so that range judges only the *last* commit of the PR: a path
    the allowlist does not admit that was added in an earlier PR commit reports no
    change and never fails (PR #110 would have landed
    ``opportunity_radar/SAPZ_CAPTURE_STATE.md`` this way on an allowlist that
    rejected it). Diffing ``base..HEAD`` judges the whole pull-request range, so a
    masked offender cannot pass.

    ``(None, reason)`` means "no range could be determined"; callers must treat
    that as a gate failure rather than silently passing, because a boundary that
    cannot see the change set cannot bound it.
    """
    event = event or {}
    base = ((event.get("pull_request") or {}).get("base") or {}).get("sha")
    if base:
        return base, "pull_request.base.sha (full PR range)"
    before = event.get("before")
    if before and set(before) != {"0"}:
        return before, "push.before (full push range)"
    if ref_exists:
        # No event range (e.g. workflow_dispatch, replay): fall back to this
        # commit's parent, which is the pre-existing single-commit behaviour.
        return "HEAD^", "fallback HEAD^ (no event range supplied)"
    return None, "cannot determine a base commit for the mutation-boundary range"


def evaluate_changed_paths(paths: list[str], *, v2_diff_adds_function: bool = False) -> tuple[bool, str]:
    """Return (ok, message)."""
    paths = [p for p in paths if p and p.strip()]
    for p in paths:
        if p.startswith("vault/") and not LEGIT.search(p):
            # Vault is the private Knowledge OS runtime output: only its tracked
            # scaffold is legitimate. Guarded first so the reason is unambiguous
            # even if a future edit widens the generic rules.
            return False, f"Personal vault surface outside the tracked scaffold: {p}"
        if not LEGIT.search(p):
            return False, f"Unexpected path outside legitimate surfaces: {p}"
        if FORBID_V3.search(p):
            return False, f"Forbidden V3 dual shell: {p}"
        if FORBID_V2.search(p) and v2_diff_adds_function:
            return False, f"Forbidden active V2 implementation: {p}"
    return True, "PASS"


def judge_paths(paths: list[str], *, v2_diff_adds_function: bool = False) -> int:
    """Print the boundary verdict for ``paths``; return a process exit status.

    Emitted for the CP10 workflow shell so the CI decision is made by exactly the
    code `tests/test_m02a_ci_gate_integrity.py` proves, rather than by a regex
    copy the shell maintains beside it (they had drifted before: a surface was
    admitted in one and not the other).
    """
    ok, msg = evaluate_changed_paths(paths, v2_diff_adds_function=v2_diff_adds_function)
    if ok:
        print("Mutation boundary PASS (M02A legitimate-surface + constitutional denylist)")
        return 0
    print("Unexpected path outside legitimate repository surfaces:")
    print(msg)
    return 1


def main(argv: list[str] | None = None) -> int:
    import json
    import os
    import sys

    argv = list(sys.argv[1:] if argv is None else argv)

    if argv and argv[0] == "--judge":
        # Paths arrive on stdin, one per line (the workflow pipes `git diff
        # --name-only`). No paths is a pass: an empty change set is bounded trivially.
        return judge_paths([line.strip() for line in sys.stdin if line.strip()])

    if argv and argv[0] == "--resolve-range":
        # Emitted for the CP10 workflow shell. Two lines, so the shell can read
        # them without a JSON parser:
        #   <base-ref>   (empty when undeterminable)
        #   <reason>
        path = argv[1] if len(argv) > 1 else os.environ.get("GITHUB_EVENT_PATH") or ""
        if path and os.path.exists(path):
            with open(path, encoding="utf-8") as handle:
                event = json.load(handle)
        else:
            event = {}
        base, reason = resolve_range_endpoint(event, ref_exists=True)
        print(base or "")
        print(reason)
        return 0

    ok, msg = evaluate_changed_paths(argv)
    print(msg)
    return 0 if ok else 1


if __name__ == "__main__":
    import sys

    sys.exit(main())
