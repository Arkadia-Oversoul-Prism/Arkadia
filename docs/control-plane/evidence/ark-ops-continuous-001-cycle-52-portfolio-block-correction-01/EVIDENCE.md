# Cycle 52 — correct a block the measurement refutes, then refresh the ledger

**Contract:** `docs/control-plane/openhands/hourly-weaver/2026-11-22-continuous-reconciliation-contract.md`
**Directive:** `docs/control-plane/openhands/hourly-weaver/2026-11-21-weekly-closure-directive.md` §4.1–4.2
**Directive run:** `PORTFOLIO-WEAVER-2026-11-26-01`, pulse 3
**Base:** `main` `8f746f9eab6df51733f6d43c8bab26af63eb6471`
**Branch:** `gate-hygiene/portfolio-state-ledger-01` (PR #744, draft — continuation, not a new PR)
**Head on arrival:** `d2457d35`
**Measured:** 2026-11-29T11:05Z–11:20Z

## 1. What was selected, and why

Fresh reconstruction, all three repositories read live (`GET` only, no cached counts):

| repository | default branch | head | open pulls | open issues | `last_progress_at` | classification |
|---|---|---|---|---|---|---|
| sonata | `feature/sonata-tts-app` | `7c4e6a64` | 5 (all drafts, **0 reviews**) | 1 | 2026-11-29T03:12:33Z | HUMAN_DECISION_REQUIRED |
| family-safety-network | `main` | `18c72973` | 15 (all drafts, **0 reviews**) | 10 | 2026-11-29T10:11:56Z | HUMAN_DECISION_REQUIRED |
| Arkadia | `main` | `8f746f9e` | 65 (all drafts) | 10 | 2026-11-29T09:13:48Z | eligible |

Both blocks are **re-derived this pulse, not inherited** — pulse 2 dated them
`2026-11-29T08:10:31Z`, which is 3h04m before this measurement and therefore outside
`PULSE_BLOCK_MAX_AGE` (2h). Each claim was re-measured:

* **sonata** — `GET /pulls/{9,10,11,12,13}/reviews` → `0` each; every pull reports
  `draft=true, mergeable=true`; default-branch head still `7c4e6a64e39e`, unchanged since
  2026-11-26T17:52:36Z. Marking a draft ready and reviewing it are owner actions (GOV-04).
  The unowned S2 slice needs a bundled **licensed** model and a physical-device measurement.
* **family-safety-network** — 15 open drafts (was 14) and 10 open issues (was 9). The new pair
  is PR #33 (head `58d3c714`, draft, 0 reviews) owning issue #32, so the newly opened issue is
  **owned** and is not an unowned agent-legal slice. The two-`0003`-heads collision persists,
  confirmed by file list rather than prose: `GET /pulls/12/files` carries
  `backend/alembic/versions/0003_audit_immutability.py` and `GET /pulls/27/files` carries
  `backend/alembic/versions/0003_user_erasure_identity.py`. Issue #30 is open with 0 comments
  and its body still states HUMAN_DECISION_REQUIRED over three mutually exclusive retention
  options.

That leaves Arkadia, whose cursor row carried a recorded block that its own evidence refutes.

## 2. The defect — the ledger asserted a block that had been measured as wrong

Cycle 50's cursor told every subsequent pulse:

> "The one remaining conflict is #9 x #10 on `app/src/main/kotlin/com/arkadia/sonata/MainActivity.kt`
> — S1's PlaybackPhase/ReadOutcome presentation contract against S4's save/library wiring. That is a
> semantic resolution and the owner's decision; it was deliberately not touched."

Cycle 51 (PR #751, a separate docs-only draft) measured that claim and found it partly right and
materially wrong. This cycle re-derived the decisive facts from the branches themselves rather than
from that PR's prose, because an unmerged PR's description is not an oracle:

```text
origin/fix/s1-tier-truth-001            :638  if (PlaybackPhasePolicy.keepsTicking(surfacePhase())) startTicker()
origin/fix/s1-tier-truth-001            :712  ... `isPlaying || isPaused`: during preparation the engine is neither, so that
                                              test stopped the ticker on its first pass and nothing was left to notice
origin/feat/save-narration-reachable-01 :577  if (speechService?.isPlaying == true || speechService?.isPaused == true) startTicker()
```

`#10` was branched before `#9`'s fix, so its line is the **stale pre-fix form**, not a competing
design. A merge of `#10` onto `#9` in a throwaway clone conflicts on `MainActivity.kt` **only**
(`strings.xml` and `SONATA_KNOWN_LIMITATIONS.md` auto-merge), which is the single shared call site.
The resolution is therefore mechanically determined, not an owner's design choice — and the ledger
was telling the human the opposite, which is the direction that costs the most: it converts a
one-hunk edit into a decision that never gets made, and the queue stays blocked.

This is the "a recorded block is a claim, so test it" class. It is also why the block was not
narrowed earlier: a claim that reads like a judgement is rarely re-measured.

## 3. The second defect — the derived state was stale past its own guard's tolerance

The committed derived ledger was measured at `2026-11-29T08:10:40Z`. Run against live GitHub, its
own oracle reported the drift:

```text
$ python scripts/portfolio_state.py --check --verify-live
FINDING .../family-safety-network: pushed_at recorded '2026-11-29T06:12:42Z' but live is '2026-11-29T10:11:56Z'
FINDING .../family-safety-network: open_pulls recorded 14 but live is 15
FINDING .../family-safety-network: open_issues recorded 9 but live is 10
FINDING .../family-safety-network: last_progress_at recorded '2026-11-29T06:12:42Z' but live is '2026-11-29T10:11:56Z'
FINDING .../Arkadia: pushed_at recorded '2026-11-29T07:09:17Z' but live is '2026-11-29T09:13:48Z'
FINDING .../Arkadia: open_pulls recorded 64 but live is 65
FINDING .../Arkadia: last_progress_at recorded '2026-11-29T07:09:17Z' but live is '2026-11-29T09:13:48Z'
exit 1, 7 findings
```

Refreshing the state alone would have been wrong. `_block_problems` refuses a block displaced from
its measurement by more than `PULSE_BLOCK_MAX_AGE`, so a refresh without re-attestation produces a
ledger that fails its own guard. The cursor re-attestation and the state refresh are one atomic
change, in that order.

## 4. What changed

Two files, no source, no test, no workflow:

* `docs/control-plane/openhands/hourly-weaver/portfolio-cursor.json` — the sonata row's refuted
  blocker is removed and replaced by a `CORRECTS …` entry that names the claim, the branch lines that
  refute it, the measured conflict set, and the fact that this is a source-level determination and
  not build evidence. `blocked_ref` and `next_legal_task` now describe the queue's **determined drain
  order** instead of a design decision. All three rows are re-attested at
  `2026-11-29T11:15:00Z` with the counts measured above. Existing `pulse_blockers` history is
  preserved by append, not overwritten — the FSN row's PostgreSQL/PostGIS correction, shallow-clone
  warning and 403 note are still there.
* `docs/control-plane/openhands/hourly-weaver/portfolio-state.json` — re-derived by
  `scripts/portfolio_state_refresh.py --write`, never hand-edited.

The selection is unchanged (`Arkadia`), but for a now-auditable reason: it is the only unblocked
repository, not the oldest clock.

## 5. Checks run

| check | result |
|---|---|
| `scripts/portfolio_state.py --check` | **exit 0**, `portfolio state PASS (3 repositories, next: Arkadia)` |
| `scripts/portfolio_state.py --check --verify-live` | **exit 0**, **0 findings** (was exit 1 / 7 findings) |
| `python -m pytest tests/test_portfolio_state_ledger.py -q` | **44 passed** (unchanged from arrival) |
| `git merge --no-commit --no-ff` of `#10` onto `#9` | conflicts on `MainActivity.kt` only |
| `git show <branch>:MainActivity.kt` on both heads | the two call-site forms quoted in §2 |

## 6. Negative control

The guard must redden on the exact shape it exists to catch — an inherited block. Reverting **only**
the sonata `blocked_at` to the pre-pulse value, on the real committed artefacts:

```text
FINDING cursor .../sonata: block declared at 2026-11-29T08:10:31Z is displaced from the measurement
        at 2026-11-29T11:10:14Z by more than 2h00m; re-derive it instead of inheriting it
FINDING recorded selection skipped disagrees with the recomputation (2 recorded, 2 recomputed; …)
FINDING recorded selection stale_blocks disagrees with the recomputation (0 recorded, 1 recomputed; …)
exit 1
```

Restored byte-identically → `portfolio state PASS`, exit 0. The three findings are three distinct
assertions (block age, `skipped`, `stale_blocks`), so the control proves the whole audit trail is
judged and not only the winner.

## 7. Failures and limitations

* **The sonata conflict was not compiled or run.** No `java` and no Android SDK in this sandbox. The
  classification and the one-hunk resolution are a **source-level determination**, not build
  evidence. Pairwise cleanliness also does not prove a five-way tree composes.
* **Nothing in sonata or FSN was written this pulse.** Both blocks are re-derived; the correction in
  §2 is an Arkadia-side edit to this ledger and touches no sonata branch.
* **The 44 ledger tests do not exercise the network.** They pin the module's arithmetic and the
  committed artefacts; the live comparison is `--verify-live`, an operator command, and it is
  reported above as run rather than asserted.
* **`drift_findings` still cannot distinguish a row demoted to `UNKNOWN` for truncation from one
  demoted for an error.** The schema has no `PARTIAL` observation, so the repair is a schema change
  and remains a separate bounded unit — recorded, not performed.

## 8. Next permitted action

Human, in this order:

1. Review and land PR #744 (this ledger) and PR #751 (cycle 51's Sonata measurement) — both are
   drafts, and marking a draft ready is an owner action.
2. For Sonata: land `#9`, apply the one hunk to `#10`, then `#11`/`#12`/`#13` in any order.
3. For FSN: choose the migration predecessor (`#12` vs `#27`) and the `#21` x `#15` §3.13
   authorization sentence; issue #30 stays HUMAN_DECISION_REQUIRED.

No merge, no push to `main`, no deployment, no acceptance. `ARK-OPS-CONTINUOUS-001`
`MERGE_AUTHORITY: NONE` and GOV-04 are respected: this record is evidence, not an approval.
