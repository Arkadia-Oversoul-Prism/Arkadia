# Portfolio ledger: a truncated read is not an access failure

**Contract:** `PORTFOLIO-WEAVER-2026-11-26-01` pulse 4 (cycle 53)
**Branch:** `gate-hygiene/portfolio-state-ledger-01` (PR #744)
**Base:** `main` @ `8f746f9eab6df51733f6d43c8bab26af63eb6471`
**Measured:** 2026-11-29, 12:05–12:25 UTC, this workspace
**Authority:** one schema value, one refresh branch, one guard rule, one drift message.
No merge, no push to `main`, no deployment, no acceptance.

---

## 1. The gap, as the ledger itself recorded it

The cycle-52 cursor row for Arkadia ended with:

> Recorded and NOT repaired: `drift_findings` cannot distinguish a row demoted to
> UNKNOWN for truncation from one demoted for an error, because the schema has no
> PARTIAL observation -- a schema change, so a separate bounded unit.

That is the defect this cycle closes. It was reachable in three places, all reading
the same single label:

| site | pre-repair behaviour |
|---|---|
| `scripts/portfolio_state_refresh.py::observe` | `row["observation"] = "UNKNOWN" if pulls_truncated else "VERIFIED"` |
| `scripts/portfolio_state.py::select_next` | `observation is UNKNOWN` for both a 403 and a truncated scan |
| `scripts/portfolio_state.py::drift_findings` | `live observation is UNKNOWN (...); drift is unprovable` for both |

The exception path never assigns `observation`, so it keeps the initial `UNKNOWN`
from the row template. Truncation assigned the same value deliberately. The result:
**a repository the worker cannot read and a repository whose open-pull list is
longer than the scan bound produced identical verdicts**, although the remedies are
opposite — acquire access, versus raise `PULL_SCAN_PAGES`.

## 2. The change

- `OBSERVATIONS` gains `PARTIAL`; `STATE_SCHEMA` moves to `arkadia.portfolio-state/1.2`.
- `observe()` records `PARTIAL` when the pull scan hit its ceiling, `UNKNOWN` only
  when the read itself failed.
- `_check_row` holds `PARTIAL` to the same measured-field standard as `VERIFIED`
  (`default_branch`, `head_sha`, `head_committed_at`, `pushed_at`) — truncation
  happens *after* those are read, so a `PARTIAL` row without them is an unmeasured
  row wearing a truncation label — and requires a non-empty `detail`.
- `select_next` refuses `PARTIAL` exactly as it refuses `UNKNOWN` (a floor is not a
  fairness input) but names it distinctly.
- `drift_findings` gives the truncated live read its own message and remedy.
- The committed ledger is re-derived from live GitHub; both cursor blocks are
  re-attested at 2026-11-29T12:11:41Z.

## 3. Verification

```
python -m pytest tests/test_portfolio_state_ledger.py -q     -> 48 passed   (44 before: +4 nodes)
python scripts/portfolio_state.py --check                    -> PASS, exit 0
python scripts/portfolio_state.py --check --verify-live      -> PASS, exit 0
python -m pytest tests/test_ci_gate_trigger_coverage.py tests/test_workflow_injection_boundary.py \
  tests/test_m02a_ci_gate_integrity.py tests/architecture -q -> 240 passed
```

`--verify-live` exiting 0 is the currency claim: before the refresh the same command
would report Arkadia `pushed_at` 09:13:48Z against a live 11:11:36Z (this branch's own
cycle-52 push moved the clock). The ledger is now derived, not inherited.

### Negative controls (each run against the real files, then restored byte-identically)

| control | mutation | observed |
|---|---|---|
| truncation relabelled | `"PARTIAL" if pulls_truncated` → `"UNKNOWN" if pulls_truncated` in the refresh | `2 failed, 46 passed` — `test_the_scan_ceiling_refuses_a_verified_count`, `test_a_truncated_read_is_not_recorded_as_an_access_failure` |
| drift collapse restored | the `if live.get("observation") == "PARTIAL":` branch replaced by `if False:` | `1 failed, 47 passed` — `test_drift_names_a_truncated_live_read_differently_from_a_failed_one` |
| restored | — | `48 passed` |

The positive controls stay silent under both mutations: a short page is still
`VERIFIED`, and a genuine `UNKNOWN` live read still reads "unprovable" without the
scan-bound remedy. A guard that only reddened on the defect and never on the healthy
shape would be indistinguishable from one that always fails.

## 4. What this does not claim

- **No merge, no readiness change.** PR #744 stays a draft; draft→ready and review are
  owner actions under GOV-04.
- **No new execution surface.** The cursor's larger unit — a derived classifier of
  open-PR head → failing workflow → external-provider vs repository-gate vs unknown —
  is still proposed, not performed.
- **No device or runtime evidence.** Everything here is repository-source and
  live-GitHub-read evidence.
