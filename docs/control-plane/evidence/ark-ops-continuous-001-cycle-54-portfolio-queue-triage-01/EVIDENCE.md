# Cycle 54 — the portfolio queue's reds are classified by cause, not counted

**Directive:** `PORTFOLIO-WEAVER-2026-11-26-01`
**Pulse:** 5 (fresh sandbox), 2026-11-29T14:06Z–14:20Z
**Selected repository:** Arkadia (see §1)
**Authority:** human sovereign. Read-only measurement plus a bounded draft-branch change.
No merge, no deployment, no acceptance, no branch deletion.

## 1. Reconstruction (live, not inherited)

| repository | default branch | head | open pulls | open issues | last_progress_at |
|---|---|---|---|---|---|
| sonata | `feature/sonata-tts-app` | `7c4e6a64` | 5 (all draft) | 1 | 2026-11-29T03:12:33Z |
| family-safety-network | `main` | `18c72973` | 15 (all draft) | 10 | 2026-11-29T10:11:56Z |
| Arkadia | `main` | `8f746f9e` | 65 (all draft) | 10 | 2026-11-29T13:19:52Z |

Fairness: the two older clocks (sonata, FSN) are blocked by owner decisions — the
five Sonata S1/S3/S4 drafts need review/merge (GOV-04), and FSN's issue #30 is
`HUMAN_DECISION_REQUIRED` plus the #12/#27 migration predecessor and the #21×#15
authorization sentence are owner calls. Arkadia is the only unblocked repository,
so it is selected. The blocks were re-derived from live state, not copied.

## 2. The defect this cycle repairs

The ledger's own recorded `next_legal_task` for Arkadia was the **derived queue
classifier** (`open-PR head → failing workflow → external-provider vs
repository-gate vs unknown`). A naive survey made the gap concrete: filtering
open pulls on `conclusion != "SUCCESS"` reported **23 red** of 65, but the cause
was not 23 branch defects.

Resolving each failing check to the workflow that produced it (run id in the
check's `details_url` → `GET /actions/runs/{id}.path`) gave:

| workflow | red runs | meaning |
|---|---|---|
| `.github/workflows/n-atlas-external-beta.yml` | 21 | live N-ATLaS provider call — not attributable to the branch |
| `.github/workflows/runtime-revision-identity.yml` | 1 | main-only gate, job **skipped** on a pull — not a failure at all |
| `.github/workflows/mie-android-build.yml` | 1 | repository gate — attributable, already owned by #719 |

So **1** open PR carries a repository-gate red, not 23. The `SKIPPED` case is the
dangerous one: counting it as a failure manufactures an alarm out of correct
behaviour — the same polarity defect the gate-2 marker oracle was repaired for.

## 3. Change

- `scripts/portfolio_state.py`: `classify_check()` / `classify_pull()` — pure,
  network-free. Verdict precedence `REPOSITORY_GATE > UNKNOWN > EXTERNAL_PROVIDER
  > INCONCLUSIVE > NOT_A_FAILURE > PASSED > NO_CHECKS`. `attributable` is true
  only for a repository gate. `EXTERNAL_PROVIDER_WORKFLOWS` is a declared,
  evidence-dated set; an unlisted workflow failure stays attributable.
- `scripts/portfolio_state_refresh.py`: `--queue REPOSITORY` — read-only,
  bounded (one list scan, one check-run read per pull, one run read per distinct
  failing run). Resolves workflow paths, carries legacy commit statuses, and
  marks a truncated scan instead of printing a tidy complete-looking list.
- `tests/test_portfolio_state_ledger.py`: 11 nodes (48 → 59), one control per
  polarity. The portfolio-state gate already executes this file and selects both
  scripts, so no workflow change was needed.

## 4. Verification

```
$ PYTHONPATH=scripts python -m pytest -q tests/test_portfolio_state_ledger.py
59 passed

$ PYTHONPATH=scripts python scripts/portfolio_state.py --check
portfolio state PASS (3 repositories, next: Arkadia-Oversoul-Prism/Arkadia)

$ python scripts/portfolio_state_refresh.py --queue Arkadia-Oversoul-Prism/Arkadia
#716 REPOSITORY_GATE    ... counts={'PASSED': 17, 'REPOSITORY_GATE': 1}
#681 EXTERNAL_PROVIDER  ... counts={'NOT_A_FAILURE': 1, 'EXTERNAL_PROVIDER': 2, 'PASSED': 10}
... (21 external-provider rows)
#697 NOT_A_FAILURE      ... counts={'PASSED': 13, 'NOT_A_FAILURE': 1}
... (42 PASSED rows)
```

The live run reproduces §2 exactly: 1 repository gate, 21 external-provider, 1
correctly-skipped, 42 passing.

**Live negative control.** Reverting `NOT_A_FAILURE_CONCLUSIONS` to `{"success"}`
(the pre-repair shape that counts `skipped` as a failure) reddens exactly
`test_a_skipped_check_is_not_a_failure` (`1 failed, 58 passed`); restoring the
file returns `59 passed`. The guard is not self-satisfying.

## 5. Limits

- This is a **source-level** classifier. It reads conclusions and workflow
  paths; it does not read job logs, so it distinguishes *which workflow* failed,
  not *why* a repository-gate job failed.
- `EXTERNAL_PROVIDER_WORKFLOWS` is a recorded judgement, not a derived fact. A
  workflow is added only after its failing run's `path` is measured, and
  `test_the_provider_set_is_measured_and_pinned_to_a_real_workflow` fails if a
  listed path is not tracked.
- No merge, deployment, acceptance, or PR closure is claimed. #744 remains a
  draft; marking it ready and merging are owner actions (GOV-04).

## 6. Next legal task

Drain the queue through review, not through a new branch: the 42 `PASSED` drafts
are ready for human review, #716 is the single repository-gate red (owned by
#719), and the 21 external-provider reds are not branch defects. The next
unowned Arkadia unit is the **job-log** layer over this classifier (why a
repository-gate job failed), which is a new network surface and is therefore
proposed, not performed.
