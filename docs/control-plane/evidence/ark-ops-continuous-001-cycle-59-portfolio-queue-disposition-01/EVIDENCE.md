# Cycle 59 — the Arkadia queue disposition, measured instead of assumed

**Directive:** `PORTFOLIO-WEAVER-2026-11-26-01`, pulse 9 (fresh-sandbox reconstruction).
**Repository selected:** `Arkadia-Oversoul-Prism/Arkadia` — the oldest verified `last_progress_at`
(`pushed_at 2026-11-30T04:15:05Z`) among the one unblocked repository of three.
**Authority:** read-only observation. No merge, no push to `main`, no deployment, no acceptance,
no draft→ready transition. Draft readiness and review are owner actions under GOV-04.

## 1. Reconstruction (live, not inherited)

| repository | default branch | head | open pulls | open issues | `last_progress_at` |
|---|---|---|---|---|---|
| sonata | `feature/sonata-tts-app` | `7c4e6a64e39e` | 6 | 1 | `2026-11-30T05:13:34Z` |
| family-safety-network | `main` | `18c729735fd4` | 16 | 11 | `2026-11-30T07:11:56Z` |
| Arkadia | `main` | `8f746f9eab6d` | 66 | 10 | `2026-11-30T04:15:05Z` |

`scripts/portfolio_state_refresh.py` (dry run, then `--write`) reproduced these three rows and the
same selection independently of the manual reads above.

Sonata and FSN are **still blocked, re-derived not inherited**: every open pull in both is
`draft=true` with 0 reviews (draft→ready is an owner action), Sonata's only unowned slice (S2, a
natural offline neural voice) needs a bundled licensed model plus a physical-device measurement,
and FSN issue #30 remains `HUMAN_DECISION_REQUIRED` with 0 comments.

## 2. Residuals R482 / R572 / R499 — revalidated against live `main`

The directive requires these not be assumed missing. They are not:

- **R482** — `tests/test_history_depth_ci_wiring.py` is present, and
  `.github/workflows/provider-routing.yml` names `AGENTS.md` in its `paths` filter (the missing half
  of that residual). Landed.
- **R572** — `scripts/lane_state.py::clone_is_shallow` exists with call sites at the two places the
  residual named (`_freshness_findings`, `_liveness_findings`). Landed.
- **R499** — `merged_acceptance_pending` exists as vocabulary with a recorded decision record that
  deliberately leaves it outside `ACTIVE_STATUSES`. Decided, not missing; changing it is sovereign.

No residual recovery was performed because none was missing.

## 3. Queue disposition (the substantive measurement)

### 3.1 Is any open PR already landed?

`scripts/pr_integration_oracle.py` (#750, head `818cc3a7`) decides this content-addressed — it
compares the blob sha GitHub reports for each changed path at the PR head against the blob at the
base head, so a squash merge does not read as unlanded.

```
base_rev 8f746f9eab6df51733f6d43c8bab26af63eb6471
verdicts {CONTRIBUTES: 66}
```

**0 of 66.** Closure-on-integration therefore cannot reduce this queue.

The oracle was proved non-vacuous **before** the result was accepted, because a detector that
returns one verdict for everything is not a detector:

- all four verdicts are reachable — `INTEGRATED`, `PARTIAL`, `CONTRIBUTES`, `UNKNOWN` each produced
  on synthetic input;
- `base_blobs` matched `git rev-parse <base>:<path>` for every sampled path, 2582 tree entries;
- one PR was spot-checked end to end: #752 head blob `d1a2202c8694` vs base `ff159f665c26` on
  `.github/workflows/provider-routing.yml`, identical to `git rev-parse` on both sides.

### 3.2 What is actually red, and why

`scripts/pr_batch_reconcile.py` (#733, head `ba640a9c`) read a complete 66-PR inventory with 0
evidence errors:

```
classification {DRAFT_OWNER_ACTION: 66}
attribution    {GREEN: 42, HEAD_ONLY_NOT_BASE_DEBT: 24}
```

The 24 head-only-red rows are **not** 24 broken pull requests. Their attributable checks are:

| bucket | count | checks | meaning |
|---|---|---|---|
| live external provider | 22 | `native-arkadia-golden-workflow`, `beta-beta-0{1,2}`, `bundle-beta-evidence` | `.github/workflows/n-atlas-external-beta.yml` runs a **live** N-ATLAS inference against `koladeodunope-ednai-natlas-runtime.hf.space` on every `pull_request`. Provider-dependent, never evidence about the tree. |
| genuine tree check | 1 | `Build MIE / Sonata debug APK` (#716) | see 3.3 |
| transient | 1 | `Deployed revision is the pushed revision` (#697) | head now carries **no** non-success check-run |

The provider bucket is demonstrably uncorrelated with the diff: `beta-beta-02-hausa` **passes on 13
of the 24 and fails on 11**, and the split follows neither size nor content — docs-only #703
passes, docs-only #709 fails, one-file #741 fails.

### 3.3 The one real dependency

#716 is a 15-file docs change, yet its `Build MIE / Sonata debug APK` check fails on
`com.arkadia.sonata.MieMusicalObjectTest > cloneProvenanceAndNameSurviveJson FAILED`
(`java.lang.RuntimeException at MieMusicalObjectTest.kt:45` — the `org.json` stub). #719 is
`fix(mie): give the JVM unit tests a real org.json so the Sonata APK gate can pass`. So **#716
depends on #719** and cannot go green before it.

## 4. Conclusion

The 66-PR Arkadia queue is **review-throughput bound, not code-broken**. There is exactly one
cross-PR ordering constraint in it (#716 after #719); everything else is waiting on human review,
which no agent may perform.

## 5. Limits and non-claims

- No PR was merged, marked ready, closed, or edited. No branch was deleted.
- The beta/golden gates were **not** relaxed: a live-provider check that a human has chosen to run
  is not a test to weaken from inside a reconciliation pulse.
- `base_blobs` is read at `8f746f9e`; if `main` moves, the 66/66 result must be re-measured.
- `#716`'s APK failure is read from its CI log, not reproduced locally (no Android SDK/JDK here).
- This document is triage evidence. It is not merge eligibility, deployment, or acceptance.
