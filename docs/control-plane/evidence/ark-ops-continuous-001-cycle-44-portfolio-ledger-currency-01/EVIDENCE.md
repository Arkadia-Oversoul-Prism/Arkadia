# ARK-OPS-CONTINUOUS-001 — cycle 44: the portfolio ledger could not tell a re-derived block from an inherited one

**Executed:** 2026-11-29T00:06Z–00:30Z
**Contract:** `docs/control-plane/openhands/hourly-weaver/2026-11-22-continuous-reconciliation-contract.md`
**Portfolio directive:** `PORTFOLIO-WEAVER-2026-11-26-01` (three repositories, one bounded task per pulse)
**Authority:** read-only reconstruction, one bounded repair on the existing draft that owns the files
(#744). No merge, no deployment, no acceptance, no draft conversion, no new pull request.

---

## 1. Fresh-sandbox reconstruction

Identity: `GH_TOKEN="$GITHUB_TOKEN" gh api user` → `Arkadia-Oversoul-Prism`.
All three canonical repositories discovered; none omitted, none inaccessible this pulse.

| repository | default branch | head SHA | head committed | `pushed_at` | open PRs | open issues |
|---|---|---|---|---|---|---|
| `Arkadia-Oversoul-Prism/sonata` | `feature/sonata-tts-app` | `7c4e6a64e39e` | 2026-11-26T17:52:36Z | 2026-11-28T15:18:50Z | 5 (all drafts) | 1 |
| `Arkadia-Oversoul-Prism/family-safety-network` | `main` | `18c729735fd4` | 2026-11-26T08:22:33Z | 2026-11-28T17:10:38Z | 14 (all drafts) | 9 |
| `Arkadia-Oversoul-Prism/Arkadia` | `main` | `8f746f9eab6d` | 2026-11-27T00:13:03Z | 2026-11-28T18:12:28Z | 64 (all drafts) | 10 |

No repository moved since cycle 43 (2026-11-28T18:20Z): all three `pushed_at` values and all three
default-branch heads are unchanged. No human review has occurred on either the sonata or the FSN
queue (`draft=true` on all 19 heads; no review submitted).

## 2. The selection, and why it is not a fairness result

Sonata (`15:18:50Z`) and FSN (`17:10:38Z`) both have an **older** verified `last_progress_at` than
Arkadia (`18:12:28Z`). Both are blocked — sonata on human review of five mergeable drafts plus the
S2 licensed-model/device step, FSN on `HUMAN_DECISION_REQUIRED` issue #30 and two owner decisions —
so the slot rotates to Arkadia, which is the **newest**, not the oldest.

That is the directive's rule working. It is also the observation this cycle started from: the
committed ledger said the same thing, but nothing in it could show that the two exclusions had been
re-derived rather than inherited.

## 3. The defect — measured, not inferred

`portfolio-state.json` was derived at `2026-11-28T18:11:33Z`. At `2026-11-29T00:06Z` — **5h46m
later**, across six hourly pulses that never refreshed it — the committed artifact still passed the
guard:

```
$ python scripts/portfolio_state.py --check
portfolio state PASS (3 repositories, next: Arkadia-Oversoul-Prism/Arkadia)
```

Two independent reasons it could not notice:

1. **Currency was never judged.** `--check` validated structure and arithmetic. `derived_at` was
   recorded and printed, and the module docstring said staleness was "visible in review" — a
   property of a human reading JSON, not of the guard.
2. **A block was a bare boolean.** `blocked: true` carried no date and no reference, so a pulse
   that refused a repository "for this pulse only" (sonata's own cursor prose) excluded it from the
   fairness rule **permanently**, and nothing could distinguish that from a fresh judgement. The
   two excluded rows still read `blocked: true` six hours later, and the selection reason
   ("oldest verified `last_progress_at` among unblocked repositories") named only the winner.

Measured effect on the live artifact, under the repaired guard, before the repair was applied to
the cursor:

```
FINDING cursor schema is 'arkadia.portfolio-cursor/1.0', expected 'arkadia.portfolio-cursor/1.1'
FINDING cursor …/sonata: blocked but blocked_at is not UTC ISO-8601
FINDING cursor …/sonata: blocked but blocked_ref is empty
FINDING cursor …/family-safety-network: blocked but blocked_at is not UTC ISO-8601
FINDING cursor …/family-safety-network: blocked but blocked_ref is empty
```

## 4. The change

| file | change |
|---|---|
| `scripts/portfolio_state.py` | cursor schema `1.1`; `PULSE_BLOCK_MAX_AGE = 2h`; `_block_problems()`; `drift_findings()`; `--verify-live`; `select_next()` names each exclusion with its block date/reference and returns `stale_blocks`; the reason now states how many repositories were eligible and how many were excluded |
| `docs/.../portfolio-cursor.json` | schema `1.1`; every block carries `blocked_at` and `blocked_ref`; both blocks re-derived this pulse |
| `docs/.../portfolio-state.json` | re-derived from live GitHub at `2026-11-29T00:13:49Z` |
| `tests/test_portfolio_state_ledger.py` | +11 nodes: block dating, block reference, block staleness with its positive control, leftover block on an unblocked row, stale block named in the selection, live-artifact assertions, drift detection with its positive control, and the unprovable-read case |

Two rules, both decidable offline:

* a blocked row must carry `blocked_at` and a non-empty `blocked_ref`; a block declared more than
  `PULSE_BLOCK_MAX_AGE` (2h) before the measurement it is attached to is reported as `… re-derive it
  instead of inheriting it`. Expiry never makes a blocked repository *eligible* — it only forces the
  next pulse to re-attest it.
* `--verify-live` compares the committed ledger with a fresh read of all three repositories and
  reports any difference in `default_branch`, `head_sha`, `pushed_at`, `open_pulls`, `open_issues`
  or `last_progress_at`. A live read that fails is reported as **unprovable**, not clean.

**A wall-clock age gate was considered and rejected.** It would redden `main` for elapsed time no
commit caused, and a repository-scoped CI `GITHUB_TOKEN` cannot read the other two repositories, so
the gate could not run it anyway. `--verify-live` is therefore an operator command, like
`lane_state.py --check --verify-live`.

## 5. Evidence

### 5.1 Live negative control — the repair detects what the old guard passed

The pre-repair artifact (`git show` of the committed ledger, `derived_at` `2026-11-28T18:11:33Z`)
against live GitHub:

```
$ python scripts/portfolio_state.py --check --state /tmp/stale-state.json
portfolio state PASS (3 repositories, next: Arkadia-Oversoul-Prism/Arkadia)      # exit 0

$ python scripts/portfolio_state.py --check --verify-live --state /tmp/stale-state.json
FINDING Arkadia-Oversoul-Prism/Arkadia: pushed_at recorded '2026-11-28T17:13:14Z' but live is
  '2026-11-28T18:12:28Z'; the ledger is stale
FINDING Arkadia-Oversoul-Prism/Arkadia: last_progress_at recorded '2026-11-28T17:13:14Z' but live
  is '2026-11-28T18:12:28Z'; the ledger is stale
                                                                                # exit 1
```

Same artifact, same guard, one flag apart. The drift is real: `#744`'s own ledger-refresh push at
`18:12:28Z` postdates the measurement that was committed at `18:11:33Z`.

### 5.2 Positive control — the repaired artifacts pass

```
$ python scripts/portfolio_state.py --check
portfolio state PASS (3 repositories, next: Arkadia-Oversoul-Prism/Arkadia)      # exit 0
$ python scripts/portfolio_state.py --check --verify-live
portfolio state PASS (3 repositories, next: Arkadia-Oversoul-Prism/Arkadia)      # exit 0
```

### 5.3 The re-derived ledger

```
derived_at  2026-11-29T00:13:49Z
selection   Arkadia-Oversoul-Prism/Arkadia
reason      oldest verified last_progress_at among 1 unblocked repositories of 3
            (2026-11-28T18:12:28Z); 2 excluded -- see skipped, each with the date and
            reference of its block; tie-break order Sonata -> FSN -> Arkadia
skipped     sonata: blocked at 2026-11-29T00:12:15Z (#9,#10,#11,#12,#13 await human review
            (all five MERGEABLE/CLEAN, every check green); S2 (natural offline neural voice)
            needs a licensed bundled model and a physical-device measurement)
            family-safety-network: blocked at 2026-11-29T00:12:15Z (issue #30 is
            HUMAN_DECISION_REQUIRED; the alembic migration predecessor (#12 vs #27) and the
            #21 x #15 API-CONTRACT 3.13 authorization sentence are owner decisions)
stale_blocks []
```

### 5.4 Tests

| command | result |
|---|---|
| `python -m pytest -q --collect-only tests/test_portfolio_state_ledger.py` | **33 collected** (22 before; `+11` is exactly the new group) |
| `python -m pytest -q tests/test_portfolio_state_ledger.py` | **33 passed** |
| `python -m pytest -q tests/architecture` | **11 passed** |
| `python -m py_compile scripts/portfolio_state.py scripts/portfolio_state_refresh.py tests/test_portfolio_state_ledger.py` | OK |

Each new detector has a negative control (the shape it must catch) and, where a false positive is
possible, a positive control (`test_a_fresh_block_is_not_called_stale`,
`test_an_unchanged_repository_is_not_drift`).

**Not run, and why:** the full suite. This change touches no importable application module
(`scripts/` and one test file), adds no test file, and `api/main.py` is untouched at **2597** lines
(budget 2600). The measured local full-suite baseline carries ~20 pre-existing failures whose owners
are open drafts; running it here would not discriminate this change. Stated as a limitation rather
than claimed as a pass.

## 6. Known limitation, recorded

The ledger's own commit moves the clock it measures. `#744`'s state was derived at `18:11:33Z` and
pushed at `18:12:28Z`, so the committed Arkadia `pushed_at` lags reality by the push that carried
it — which is why §5.1 shows exactly one drift. This is inherent: a snapshot cannot record its own
upload. `drift_findings()` deliberately keeps reporting it, so the next pulse sees a named,
dated one-field difference rather than an unexplained gap. The honest reading of a `--verify-live`
run made immediately after a ledger push is "one self-reference, no product drift".

## 7. What this cycle did not do

- No merge, no push to any canonical branch, no deployment, no acceptance, no draft conversion.
- No new pull request. The repair continues `#744`, which is the only open PR touching these paths
  (verified: one PR of 64 matches `portfolio_state*`).
- The Arkadia open-PR queue was not touched. Cycle 43's triage stands: 41 heads pass, 23 fail, and
  the failures are one live N-ATLaS provider class (`n-atlas-external-beta.yml`) plus one
  pre-existing Kotlin node repaired by `#719`.
- `docs/control-plane/evidence/ark-ops-continuous-001/LEDGER.md` was **not** updated with a cycle-44
  row. It indexes cycles 01–24 and is carried by a different draft; adding one row would leave 25–43
  still missing, so the index repair is a separate bounded unit.

## 8. Next legal task

Unchanged from cycle 43 and still unowned: a **derived queue classifier** (open-PR head → failing
workflow → external-provider vs repository-gate vs unknown) so the hand triage in cycle 43 stops
being re-written by hand each pulse. It is a new execution surface, so it is proposed, not performed
here. Do not open a parallel PR for a slice `#736`/`#733`/`#750` already own.
