# Cycle 50 — judge the exclusion list, not only the winner

**Contract:** `docs/control-plane/openhands/hourly-weaver/2026-11-22-continuous-reconciliation-contract.md`
**Directive:** `docs/control-plane/openhands/hourly-weaver/2026-11-21-weekly-closure-directive.md` §4.1–4.2
**Directive run:** `PORTFOLIO-WEAVER-2026-11-26-01`, pulse 2
**Base:** `main` `8f746f9eab6df51733f6d43c8bab26af63eb6471` (merged into this branch as `91bbb22a`)
**Branch:** `gate-hygiene/portfolio-state-ledger-01` (PR #744, draft — continuation, not a new PR)
**Head on arrival:** `3126d732`
**Measured:** 2026-11-29T08:05Z–08:15Z

## 1. What was selected, and why

Fresh reconstruction, all three repositories read live (`GET` only):

| repository | default branch | head | open pulls | open issues | `last_progress_at` | classification |
|---|---|---|---|---|---|---|
| sonata | `feature/sonata-tts-app` | `7c4e6a64` | 5 (all drafts, **0 reviews**) | 1 | 2026-11-29T03:12:33Z | HUMAN_DECISION_REQUIRED |
| family-safety-network | `main` | `18c72973` | 14 (all drafts) | 9 | 2026-11-29T06:12:42Z | HUMAN_DECISION_REQUIRED |
| Arkadia | `main` | `8f746f9e` | 64 (all drafts) | 10 | 2026-11-29T07:09:17Z | eligible |

Both blocks are **re-derived this pulse, not inherited**. The cursor on arrival dated them
2026-11-29T07:08:40Z; each claim was re-measured:

* **sonata** — `GET /pulls/{9,10,11,12,13}/reviews` → `0` each; every pull reports
  `draft=true, mergeable=true`; the default branch head is still `7c4e6a64e39e`, unchanged
  since 2026-11-26T17:52:36Z. Marking a draft ready and reviewing it are owner actions
  (GOV-04), so no agent-legal slice remains. The unowned S2 slice needs a bundled **licensed**
  model and a physical-device measurement — a licence term is a human decision.
* **family-safety-network** — the two-`0003`-heads collision is confirmed by file list rather
  than prose: `GET /pulls/12/files` carries
  `backend/alembic/versions/0003_audit_immutability.py` and `GET /pulls/27/files` carries
  `backend/alembic/versions/0003_user_erasure_identity.py`. Issue #30 is open, and its body
  still states **HUMAN_DECISION_REQUIRED** across three mutually exclusive retention options
  (null `granted_to_member_id`, `ON DELETE SET NULL` on the observation reference, or
  revoke-and-retain). So #30 is not an unowned agent-legal slice, and the migration
  predecessor remains the owner's choice.

That leaves Arkadia, whose cursor row already carried a recorded, unowned, in-scope defect in
this ledger itself.

## 2. The defect — the ledger contradicted itself, and `--check` passed

The committed pair at `3126d732` was written in the wrong order: `portfolio_state_refresh.py
--write` ran **before** the cursor blocks were re-attested, and the state's `selection` object
was never regenerated. Both halves of the same commit therefore disagree:

```text
recorded   selection.stale_blocks : 2  ("STALE: declared 2h57m before the measurement")
recomputed selection.stale_blocks : 0  (cursor blocks dated 2026-11-29T07:08:40Z)
recorded   selection.skipped      : blocks at 2026-11-29T04:11:10Z, with STALE suffixes
recomputed selection.skipped      : blocks at 2026-11-29T07:08:40Z, no suffix
findings(state, cursor)           : []
scripts/portfolio_state.py --check: exit 0
```

`findings()` compared **only** `selection.repository`, which still matched, so a state file
derived from a superseded cursor was indistinguishable from a current one. This is the
"a field that is derived and printed but never judged cannot detect the drift it exists to
describe" class, and here the unjudged field is the audit trail for the selection: the list
that says *why* the other two repositories were excluded, including whether their blocks are
still attested.

## 3. The repair (one function, bounded)

`scripts/portfolio_state.py::findings()` now judges the two exclusion lists against the
recomputation as well as the winner:

* a mismatch on `selection.skipped` or `selection.stale_blocks` is a finding;
* the finding names an entry the recomputation carries and the record does not (truncated),
  because **counts can agree while the entries differ** — a re-attested block keeps the same
  number of exclusions and changes their dates, which is exactly what happened here
  (`2 recorded, 2 recomputed` and no match).

Not changed: `select_next`, the block-age guard, the drift check, the schema, the workflow,
and every other field.

## 4. Tests — `tests/test_portfolio_state_ledger.py`

Was **40 passed**; now **44 passed**. Four new nodes:

| node | property |
|---|---|
| `test_a_selection_whose_exclusions_disagree_with_its_cursor_is_reported` | a state built from a fresh cursor, judged against an aged one |
| `test_a_state_derived_before_its_cursor_was_reattested_is_reported` | the head commit's exact direction: state written first, cursor re-attested second |
| `test_a_rewritten_block_reference_is_reported_by_the_selection_judge` | `skipped` is judged on its own, not only as a side effect of staleness |
| `test_a_correctly_refreshed_pair_is_not_reported` | positive control: the new assertions are silent on a consistent pair |

The fixture clock is derived from the cursor's own newest `blocked_at` (+10 min) rather than a
frozen date. A hardcoded `NOW` would rot: the block dates advance every pulse, so the
staleness a fixture depends on would eventually be produced by the calendar instead of by the
edit under test.

## 5. Evidence the guard bites — a live negative control, not a synthetic one

The pre-repair artefacts were restored byte-identically from `HEAD` and re-judged with the
repaired module:

```text
$ git show HEAD:docs/.../portfolio-state.json  > /tmp/prepair/state.json
$ git show HEAD:docs/.../portfolio-cursor.json > /tmp/prepair/cursor.json
$ python scripts/portfolio_state.py --check --state /tmp/prepair/state.json \
      --cursor /tmp/prepair/cursor.json
FINDING recorded selection skipped disagrees with the recomputation (2 recorded,
  2 recomputed; recomputed only: "Arkadia-Oversoul-Prism/sonata: blocked at
  2026-11-29T07:08:40Z (the five S1/S3/S4 drafts are drafts with 0 reviews and need
  their owner's re") ...
FINDING recorded selection stale_blocks disagrees with the recomputation (2 recorded,
  0 recomputed); the state was derived from a different cursor, so re-derive the
  state after editing the cursor
EXIT=1
```

Before the repair the same command sequence exited **0**. The repaired pair exits **0**:

```text
$ python scripts/portfolio_state.py --check
portfolio state PASS (3 repositories, next: Arkadia-Oversoul-Prism/Arkadia)
EXIT=0
$ python scripts/portfolio_state.py --check --verify-live
portfolio state PASS (3 repositories, next: Arkadia-Oversoul-Prism/Arkadia)
EXIT=0
```

`test_committed_artefacts_support_their_own_selection` failed with exactly those two findings
between the guard repair and the ledger regeneration, which is the ordering proof: the guard
reddens the shape it was written for, and a correct refresh clears it.

## 6. Ledger refresh (this pulse's §3 obligation)

Order matters and is the lesson above: cursor first, then state.

1. Cursor re-attested at **2026-11-29T08:10:31Z** — sonata and FSN `blocked_at` set to that
   measurement, each with a `MEASURED` line naming what was read, plus
   `last_pulse_at = 08:10:31Z` on all three rows and Arkadia's `active_issue_or_pr` /
   `next_legal_task` updated to this repair.
2. `scripts/portfolio_state_refresh.py --write` then derived
   `docs/control-plane/openhands/hourly-weaver/portfolio-state.json` from live GitHub after
   that cursor edit, so `derived_at` postdates every block it is judged against.

Live values recorded: sonata `pulls=5 issues=1 progress=2026-11-29T03:12:33Z`;
FSN `pulls=14 issues=9 progress=2026-11-29T06:12:42Z`; Arkadia `pulls=64 issues=10
progress=2026-11-29T07:09:17Z`. Arkadia's clock advanced from `04:12:11Z` to `07:09:17Z`
because cycle 49 pushed to this branch — `pushed_at` is the clock by design.

## 7. Checks run

| check | result |
|---|---|
| `pytest tests/test_portfolio_state_ledger.py -q` | **44 passed** (was 40) |
| `pytest tests/architecture -q` | **11 passed** |
| `scripts/portfolio_state.py --check` | exit 0 |
| `scripts/portfolio_state.py --check --verify-live` | exit 0 |
| `scripts/cp10_mutation_boundary_policy.py --judge` on the changed paths | PASS |
| pre-repair artefacts under the repaired guard | exit 1, 2 findings (negative control) |

Not run: full suite (one full-suite pass per pulse, and this change touches one library
function plus one test file — the two targeted suites are the relevant surface). No browser or
device check applies: nothing here is served or installed.

## 8. What is not claimed

No merge, no draft-to-ready conversion, no review, no deployment, no release, no product or
pilot acceptance. PR #744 stays a draft; converting or merging it is an owner action under
GOV-04. sonata and family-safety-network were inspected read-only and no file in either was
modified.

Next legal unit (recorded, not performed): the derived open-PR queue classifier, and the
`PARTIAL` observation the schema lacks so `drift_findings` can distinguish a row demoted for
truncation from one demoted for an error. Both are new surfaces, so both are proposals.
