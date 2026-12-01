# gate-hygiene — CP10 mutation boundary omits `mie-android/`

**Directive:** `PORTFOLIO-WEAVER-2026-11-26-01` (pulse 09)
**Repository:** `Arkadia-Oversoul-Prism/Arkadia`
**Base:** `main` `8f746f9eab6df51733f6d43c8bab26af63eb6471`
**Branch:** `gate-hygiene/cp10-mie-android-surface-01`
**Observed:** 2026-11-30T17:07Z–17:25Z

---

## 1. The defect

PR **#754** (`feature/mie-android-hybrid-mvp-20261130`, draft, opened
2026-11-30T16:54:43Z) introduces a tracked `mie-android/` tree — 11 files of
Kotlin sources, Gradle build, AndroidManifest, resources, a unit test, and two
build workflows (`.github/workflows/mie-studio-android.yml`,
`mie-studio-apk.yml`).

`scripts/cp10_mutation_boundary_policy.py::LEGIT` is the single source of the
CP10 boundary decision, and `tests/test_m02a_ci_gate_integrity.py` asserts that
**every path in `git ls-files`** is admitted by it. `mie-android/` is tracked on
that branch and was not enumerated, so the completeness invariant fails there.

Measured directly on #754's own tree (`refs/pull/754/head` → `7119eeb3`), in a
detached worktree:

```
tests/test_m02a_ci_gate_integrity.py
FAILED test_allowlist_admits_every_tracked_top_level_prefix
FAILED test_allowlist_covers_every_tracked_surface
FAILED test_delegated_verdict_admits_every_tracked_surface
3 failed, 73 passed in 0.39s
```

`git ls-files mie-android | wc -l` → **11** on that tree, **0** on `main`.

Against `main` `8f746f9e` the same file is **76 passed**. So the delta is
exactly the three completeness invariants and nothing else.

Delegated judge, before the repair:

```
$ printf 'mie-android/app/build.gradle.kts\n' | python scripts/cp10_mutation_boundary_policy.py --judge
Unexpected path outside legitimate repository surfaces:
Unexpected path outside legitimate surfaces: mie-android/app/build.gradle.kts
exit=1
```

## 2. Why this is not a defect in #754

The omission class is already recorded three times in this repository —
`arkadia-console-android/` (#233/#234/#235), `arkadia-webview-poc/` (#608, merge
`e67c1faf0a`) and `deploy/` (#352, merge `a27c6c80`). In each case the surface
was legitimate and the **allowlist** was the incomplete inventory, so the repair
belongs to the boundary, not to the PR that revealed it. Repairing #754's own
diff would be a scope violation and would not fix the invariant, which is stated
over the tracked corpus.

`mie-android/` is a first-class product surface: a companion Android client with
its own build workflows, not scratch space.

## 3. The repair (2 files, +69 lines, no deletions)

1. `scripts/cp10_mutation_boundary_policy.py` — one entry, `r"|mie-android/"`,
   with a comment naming #754, the three red nodes and the measured counts. The
   trailing slash keeps lookalike roots (`mie-android-evil/`, `mie-androidx/`)
   outside.
2. `tests/test_m02a_ci_gate_integrity.py` — the four companion assertions the
   convention uses, over `_MIE_ANDROID_CHANGESET` (the nine paths #754 actually
   ships): the surface is legitimate; the shipped change set passes the gate it
   runs under; admission is **not** overbroad; and the delegated `--judge` CLI
   reaches the same verdict as the API.

No `api/main.py` change. No constitutional surface touched. No test assertion
weakened — four nodes added.

## 4. Verification

| Check | Result |
|---|---|
| `pytest tests/test_m02a_ci_gate_integrity.py` on `main` `8f746f9e` | **76 passed** |
| same on #754 tree `7119eeb3` | **3 failed, 73 passed** |
| same on this branch | **80 passed** |
| `--collect-only` on this branch | **80 collected** → `+4` is exactly the new pins, measured per file, not inferred from the delta |
| delegated `--judge` on `mie-android/app/build.gradle.kts` | `Mutation boundary PASS`, exit **0** |
| `pytest tests/architecture` | **11 passed** |
| `pytest` over `test_m02a_ci_gate_integrity.py` + `test_ci_gate_trigger_coverage.py` + `test_ci_suite_collection_continuation.py` + `test_workflow_injection_boundary.py` | **330 passed** |

**Composition proven, not assumed.** `git worktree add --detach` at #754's head
`7119eeb3`, then `git merge --no-edit` of this branch: **0 unmerged files**, and
the composed tree runs `pytest tests/test_m02a_ci_gate_integrity.py` →
**80 passed**. `git apply --3way --check` would have proven only that the hunks
land; the composed tree was executed.

**Live negative control.** Deleting only the `r"|mie-android/"` line from the
real policy module reddens exactly the three pins that depend on it —
`test_mie_android_surface_is_legitimate`,
`test_shipped_mie_android_changeset_passes_policy`,
`test_delegated_verdict_admits_mie_android_and_rejects_lookalikes`
(`3 failed, 77 passed`) — and the file was restored byte-identically
(`sha256 0917a9fc3694476516d781030402cf782973cd9bc373b4c73c2294d162a29376`,
guard back to **80 passed**). The three *completeness* invariants do not redden
in this control because `mie-android/` is not tracked on `main`; they were
measured red on #754's tree instead, which is the tree that carries the surface.

## 5. What this does not claim

- **Not a merge.** #754 stays a draft; merge is human-only under GOV-04.
- **Not a CI result.** No workflow run is claimed here. The CP10 gate
  (`sg-02-fe-2-v.yml`) **does** select this branch: both
  `scripts/cp10_mutation_boundary_policy.py` and
  `tests/test_m02a_ci_gate_integrity.py` are `paths:` entries for both `push` and
  `pull_request`, and step "CP10 boundary judgement" pipes the changed set into
  `--judge`. That is the strongest available signal — a PR that rewrites the
  boundary is judged by the boundary it rewrites — but the run itself is
  **NOT CLAIMED** here and must be read from the PR's check-runs.
- **Not acceptance.** No deployment, no release, no product acceptance.
- **Not a fix to #754's own tree.** The prerequisite is repaired on its own
  branch so the surface's PR can remain untouched; merge order is human-only and
  is recommended as **this branch first, then #754**.
