# ARK-OPS-CONTINUOUS-001 — cycle 58: the budget guard is selected by the file it constrains

**Contract:** `ARK-OPS-CONTINUOUS-001` rev `2026-11-22`
**Portfolio directive:** `PORTFOLIO-WEAVER-2026-11-26-01`
**Base:** `main` @ `8f746f9eab6df51733f6d43c8bab26af63eb6471`
**Branch:** `gate-hygiene/api-main-budget-input-selection-01`
**Pulse:** 2026-11-30T04:06Z
**Authority:** `MERGE_AUTHORITY := NONE`, `DEPLOY_AUTHORITY := NONE`. No merge, no push to
`main`, no deployment, no acceptance, no draft conversion, no pull-request closure.

This is a **fix** record, so it takes the `…-cycle-NN-<slug>` path. It records one bounded
task: the `api/main.py` line budget was enforced by no gate for the file it constrains.

---

## 1. Reconstruction (live, not inherited)

Read from GitHub at 2026-11-30T04:06Z.

| repository | default branch | head | open PRs | `last_progress_at` |
|---|---|---|---|---|
| `sonata` | `feature/sonata-tts-app` | `7c4e6a64e39e` | 5 (all draft) | 2026-11-30T02:18:23Z |
| `family-safety-network` | `main` | `18c729735fd4` | 15 (all draft) | 2026-11-30T01:11:31Z |
| `Arkadia` | `main` | `8f746f9eab6d` | 65 (all draft) | 2026-11-30T03:09:37Z |

Both other repositories were re-derived as blocked, not inherited: sonata's five S1/S3/S4
drafts are `draft=true` with 0 reviews, and FSN's issue #30 is `HUMAN_DECISION_REQUIRED`.
Under GOV-04 draft→ready and review are owner actions, so neither is an agent-legal slice.
Arkadia is the only unblocked repository, so the fairness rule selects it.

`main` has not advanced since 2026-11-27T00:13:03Z (#705). No pull request has been merged
in the three days since.

## 2. Residual revalidation (directive §5)

Re-derived against `main` `8f746f9e`, not read from a prior cycle.

| residual | measurement | verdict |
|---|---|---|
| **R482** history-depth coverage | `tests/test_history_depth_ci_wiring.py` present; `provider-routing.yml` names `AGENTS.md` in its filter | **INTEGRATED** |
| **R572** shallow-clone detection | `scripts/baseline_preflight.py` and `scripts/lane_state.py` both define `clone_is_shallow()` | **INTEGRATED** |
| **R499** `merged_acceptance_pending` | router-vocabulary choice, not a defect; `tests/test_router_schema_vocabulary_closure.py` guards the reachable direction | **HUMAN_DECISION_REQUIRED** (unchanged) |

No residual was re-implemented. All three keep their prior classification.

## 3. Queue measurement — the accumulation is genuine work, and it composes

Two read-only instruments were run over the live queue. Both are open drafts; neither was
modified.

**`scripts/pr_integration_oracle.py` (#750), base `origin/main`:**

```
65 open PRs  |  CONTRIBUTES=65
```

No open draft's work has already landed. Positive control on the same code path, base set
to the oracle's own head, because an oracle that returns one verdict for everything is
decoration:

```
750  INTEGRATED     3   test(recon): decide whether an open PR has already landed
736  CONTRIBUTES     5   feat(recon): compose the open-PR queue instead of assuming it composes
```

This reproduces cycle 29's `CONTRIBUTES=63` at a queue that has since grown to 65. The
result is unchanged, so closure-as-obsolete remains unavailable for every open draft.

**`scripts/pr_batch_reconcile.py` (#733):**

```
open_pr_count 65   complete_inventory true   evidence_error_count 0
classification_counts {DRAFT_OWNER_ACTION: 65}
attribution_counts    {GREEN: 42, HEAD_ONLY_NOT_BASE_DEBT: 23}
composition           overlapping_paths 14, clusters 8
```

The 23 `HEAD_ONLY_NOT_BASE_DEBT` heads match the ledger's recorded 41/23 split. Fourteen
paths are contended. The one that matters is `api/main.py`, touched by **four** open drafts
(`#701`, `#711`, `#717`, `#729`) — the file the architecture suite holds to a hard budget.

**Composition test of that cluster, in a throwaway worktree at `origin/main`:**

| merge order | exit | `api/main.py` lines |
|---|---|---|
| `#729` | 0 | 2598 |
| `#717` | 0 | 2593 |
| `#701` | 0 | 2589 |
| `#711` | 0 | 2589 |
| `#721` | 0 | 2589 |

Zero conflicts, and the composed tree is **under** budget. The contention is real but
benign: no present composition breaches 2600. That is a negative result worth recording,
because it means the hazard below is latent rather than active.

## 4. The verified gap

`api/main.py` at `main` is **2597** lines against a **2600** budget — **three lines of
headroom**.

`tests/architecture/test_layer_boundaries.py::test_api_main_line_count_within_budget`
asserts it. `tests/architecture` is executed by exactly one workflow,
`provider-routing.yml`. Its `pull_request` `paths:` filter named `tests/architecture/**`,
`weaver/**`, `providers/**`, four test files, `AGENTS.md` and one doc — and **not**
`api/main.py`.

So a commit that only grows `api/main.py` runs no workflow that holds it to the budget.
The invariant was enforced nowhere for the file it constrains. Measured:

```
$ grep -rln "test_layer_boundaries\|tests/architecture" .github/workflows/
.github/workflows/provider-routing.yml
$ grep -n 'api/main.py' .github/workflows/provider-routing.yml
(no match, before this repair)
```

This is the class the repository has already recorded twice — "a guard no workflow
executes is decoration" — and it is the specific defect the guard's own module docstring
**named and declined to assert**:

> A wider trigger is *not* asserted here. … `provider-routing.yml` also runs the full
> suite, which carries pre-existing `main` failures, so widening its filter to `api/**`
> would turn every API pull request red with debt it did not introduce.

## 5. Why the deferral reason does not hold

The recorded reason is that widening the filter would import pre-existing red. That would
be true of an absolute gate. `provider-routing` is not one.

`scripts/provider_routing_gate.py` compares the candidate's failing/error **node set**
against a baseline measured at the merge base, and its verdict contract states that
"resolved and unchanged baseline failures are reported in their own buckets and can never
be counted as regressions". Its own control proves the property:

```
$ python -m pytest tests/test_provider_routing_gate.py -q
24 passed
  includes test_identical_run_passes_and_reports_debt_unchanged
```

A run that carries pre-existing debt and introduces nothing new **passes**. So selecting
`api/main.py` cannot turn an API pull request red for debt it did not introduce. The
deferral was sound in intent and incorrect in premise.

Scope was kept narrower than `api/**` anyway: the asserted input is exactly the file the
budget assertion reads.

## 6. What changed

| file | change |
|---|---|
| `.github/workflows/provider-routing.yml` | `pull_request` filter gains `api/main.py` and `tests/test_ci_gate_trigger_coverage.py`, with the reason recorded inline |
| `tests/test_ci_gate_trigger_coverage.py` | the deferral paragraph is replaced by the measurement above; a derived invariant asserts that any workflow running the architecture suite is selected by the guard's **input**, not only by its assertions |

The input path is **derived from the guard's AST**, not restated:

```python
_project_relative_paths("test_api_main_line_count_within_budget", test_layer_boundaries.py)
-> ['api/main.py']
```

A guard that starts reading a new input must have that input selected by the workflow that
executes it, and a hand-kept copy here would drift — the defect class already recorded for
`FINGERPRINT_DOCS` and the console-contract domain.

## 7. Verification

```
python -m pytest tests/test_ci_gate_trigger_coverage.py -q -rEf
  -> 132 passed
python -m pytest tests/architecture -q
  -> 11 passed          (confirms 2597 <= 2600 on this tree)
python -m pytest tests/test_provider_routing_gate.py -q
  -> 24 passed
python scripts/cp10_mutation_boundary_policy.py --judge   (all three paths piped in)
  -> Mutation boundary PASS, exit 0
```

**Live negative control on the real workflow file** — the guard is not vacuous:

```
$ sed -i '/^      - "api\/main.py"$/d' .github/workflows/provider-routing.yml
1 failed, 131 passed
  FAILED test_architecture_budget_input_is_selected_by_the_gate_that_reads_it[provider-routing.yml]
$ cp /tmp/pr.bak .github/workflows/provider-routing.yml
132 passed
```

The file was restored byte-identically. A second control,
`test_budget_input_is_derived_and_the_pre_repair_filter_rejects_it`, asserts the
pre-repair filter reads as *not* selecting `api/main.py`, so the selector cannot be
trivially true.

## 8. Not executed (and why)

- **No merge, no draft conversion, no deployment.** GOV-04 reserves all three.
- **No pull request was closed.** The oracle produced zero closure candidates, and a
  verdict is not closure authority.
- **`api/main.py` was not edited.** The budget is not breached; this cycle makes the
  existing invariant reachable, it does not spend headroom.
- **`api/**` was not added to the filter.** The asserted input is the file the guard reads.
- **#750 / #733 / #736 were not modified.** They are other open drafts; their scripts were
  executed read-only and their verdicts cited, not re-implemented.
- **The self-advancing Arkadia clock and the unread ledger prompt** recorded in the cursor
  were not repaired. Both are recorded in #744's ledger and neither is on this PR's path.

## 9. Next legal task

Re-derived from live state at 2026-11-30T04:06Z. The 65-draft queue cannot be drained by
an agent: all 65 are drafts with 0 reviews, so GOV-04 gates 1 and 2 are unsatisfied on
every one, and `DRAFT_OWNER_ACTION` is the batch classifier's verdict for all 65.

Two measured agent-legal units remain, both recorded in #744's cursor and both still
proposed rather than performed:

1. the job-log layer over the queue classifier — *why* a repository-gate job failed, which
   the current attribution axis can only report as `HEAD_ONLY_NOT_BASE_DEBT`;
2. a per-branch push surface, so Arkadia's fairness clock stops measuring this ledger's own
   push and becomes comparable to the other two repositories'.

Neither is started here.

## 10. Deterministic resumption block

```
current state      : main 8f746f9eab6d; 65 open Arkadia drafts, all DRAFT_OWNER_ACTION,
                     0 already landed; api/main.py 2597/2600
evidence           : this record; pr_integration_oracle 65x CONTRIBUTES with an
                     INTEGRATED positive control; pr_batch_reconcile 42 GREEN / 23
                     HEAD_ONLY; cluster-6 composition clean at 2589 lines
blockers           : merge execution is human-only (GOV-04); drafts need their owner to
                     mark them ready; sonata and FSN blocked on owner/product decisions
authorized action  : continue an existing draft; one bounded objective per pulse
forbidden actions  : merge, push to main, force-push, deploy, close a PR on an oracle
                     verdict alone, open a parallel PR for a task #733/#736/#750 owns
completion         : the budget guard is selected by the file it constrains, the guard is
                     proven by a live negative control, and this record names the next
                     legal task
```
