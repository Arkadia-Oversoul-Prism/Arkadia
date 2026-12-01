# Cycle 48 — a full page is a page, not a count

**Contract:** `docs/control-plane/openhands/hourly-weaver/2026-11-22-continuous-reconciliation-contract.md`
**Directive:** `docs/control-plane/openhands/hourly-weaver/2026-11-21-weekly-closure-directive.md` §4.1–4.2
**Base:** `main` `8f746f9eab6df51733f6d43c8bab26af63eb6471`
**Branch:** `gate-hygiene/portfolio-state-ledger-01` (PR #744, draft — continuation, not a new PR)
**Measured:** 2026-11-29T04:11Z

## 1. What was selected, and why

Fresh reconstruction (all three repositories read live, `GET` only):

| repository | default branch | open pulls | open issues | `last_progress_at` | classification |
|---|---|---|---|---|---|
| sonata | `feature/sonata-tts-app` | 5 (all drafts, **0 reviews**) | 1 | 2026-11-29T03:12:33Z | HUMAN_DECISION_REQUIRED |
| family-safety-network | `main` | 14 (all drafts) | 9 | 2026-11-28T17:10:38Z | BLOCKED |
| Arkadia | `main` | 64 (all drafts) | 10 | 2026-11-29T03:14:54Z | eligible |

`family-safety-network` is re-attested, not inherited: issue #30 is still open, #12 still
carries `backend/alembic/versions/0003_audit_immutability.py` and #27 still carries
`backend/alembic/versions/0003_user_erasure_identity.py`, so the two-head migration choice
and the #21 × #15 API-CONTRACT §3.13 authorization sentence remain owner decisions.

`sonata` is classified HUMAN_DECISION_REQUIRED on fresh evidence, not on the previous
pulse's prose: all five open drafts are drafts with **0** reviews, and its own cursor row
already named the remaining work as owner decisions — (a) the #9 × #10 `MainActivity.kt`
semantic conflict between S1's presentation contract and S4's save/library wiring, (b)
marking a draft ready and merging. The only unowned slice (S2, a natural offline neural
voice) needs a bundled *licensed* model and a physical-device measurement; a licence term
is a human decision and CI is not device evidence. No agent-legal bounded task remains.

That leaves `Arkadia`, whose cursor row already carried a recorded, unowned, in-scope
defect. This pulse implemented it. **This is not a fairness bypass:** the selection is the
directive's own rule applied to three fresh classifications, and it is auditable in
`portfolio-cursor.json` where each excluded repository now carries a dated block.

## 2. The defect

`scripts/portfolio_state_refresh.py::observe` asked for **one** page of open pulls and used
`len(page)` as the count:

```python
pulls = get(f"{API}/repos/{repository}/pulls?state=open&per_page=100", token)
row["open_pulls"] = len(pulls)
...
row["observation"] = "VERIFIED"
```

A repository with more than 100 open pulls was therefore recorded as **exactly 100** with
`observation: "VERIFIED"`. The same function already recorded the equivalent truncation for
the issues list (`"open issues truncated at the first 100"`), so this was an asymmetry, not
a policy — and it is the same false-absence class the Gate-2 deployment window repair
closed (`docs/control-plane/evidence/gate-hygiene-gate2-deployment-window-01`).

It matters because `open_pulls` is a directive-required inventory field and, through
`select_next`, a fairness input. `Arkadia` carries 64 open pulls — it is the repository
most likely to cross the bound, and it is the one the ledger's own cursor named.

## 3. The repair (1 production function, bounded)

* `PULL_SCAN_PAGES = 5` — the scan walks forward (`&page=N`) until a **short** page.
* `_scan_open_list()` omits `page` on the first request, so the first URL is byte-identical
  to the single-page request this module used before it paged; existing recorded transports
  keep matching.
* A full page is never a terminal answer. If the ceiling is exhausted the row records
  `"open pulls truncated at 500; N is a floor, not a count"` **and** sets
  `observation: "UNKNOWN"`, so `select_next` refuses it instead of making a fairness
  decision on a number nobody measured.
* `detail` is now assembled from a list, so a truncated pull count no longer overwrites the
  issues note and vice versa.

Not changed: the issues read (it already disclosed its own truncation), the clock
derivation, the schema, and every other field.

## 4. Tests — `tests/test_portfolio_state_ledger.py`

Was **36 passed**; now **40 passed**. The four new nodes:

| node | property |
|---|---|
| `test_a_second_hundred_pulls_is_measured_not_clipped` | 100 + 5 → `open_pulls == 105`, `VERIFIED`, page 2 requested |
| `test_a_short_first_page_stops_after_one_request` | positive control: an ordinary repo still makes exactly one pulls request |
| `test_the_scan_ceiling_refuses_a_verified_count` | five full pages → `UNKNOWN` + "floor, not a count" |
| `test_a_truncated_pull_count_is_not_selected` | the consequence: `select_next` skips an `UNKNOWN` row |

### Negative control (run, not asserted)

Reverting **only** `scripts/portfolio_state_refresh.py` to its pre-repair bytes
(`git checkout -- scripts/portfolio_state_refresh.py`) and re-running the four nodes:

```
FAILED tests/test_portfolio_state_ledger.py::test_a_second_hundred_pulls_is_measured_not_clipped
FAILED tests/test_portfolio_state_ledger.py::test_the_scan_ceiling_refuses_a_verified_count
2 failed, 2 passed, 36 deselected
```

Both defect nodes redden and both positive controls stay silent — the guard bites in the
direction it claims. Restoring the repaired file returns `40 passed`. Stated precisely: the
clipping node fails on the **measurement** (100 vs 105); the ceiling node fails earlier on
`AttributeError: ... has no attribute 'PULL_SCAN_PAGES'` because the pre-repair module has no
ceiling at all, which is the defect in its most literal form.

## 5. Not claimed

* No merge. PR #744 stays a **draft**; GOV-04 merge execution is human-only and a draft also
  needs its owner to mark it ready.
* No deployment, no production acceptance, no runtime observation.
* The Sonata `ci-evidence.log` currency question (the tracked file still names `744a9951`,
  an ancestor of the current head) is recorded as a **separate** owner-bound item, not
  repaired here: regenerating it from a sandbox that is not the CI runner would substitute a
  different toolchain's numbers for CI's artifact.

## 6. Next legal action

Continue PR #744 as the portfolio ledger carrier. The next recorded unowned Arkadia unit is
the DERIVED queue classifier (open-PR head → failing workflow → external-provider vs
repository-gate vs unknown); it is a **new execution surface**, so it needs its own
authorization rather than being folded into this PR.
