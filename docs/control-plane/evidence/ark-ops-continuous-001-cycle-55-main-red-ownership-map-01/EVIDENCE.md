# Cycle 55 — main's red is fully accounted for, and one group was environment, not defect

**Directive:** `PORTFOLIO-WEAVER-2026-11-26-01`
**Contract:** `docs/control-plane/openhands/hourly-weaver/2026-11-22-continuous-reconciliation-contract.md`
**Measured:** 2026-11-29T16:00–16:35Z, pulse 6
**Authority:** read-only observation. No merge, no deployment, no acceptance, no PR state change.
**Arkadia base:** `main` @ `8f746f9eab6df51733f6d43c8bab26af63eb6471`

## Why this cycle exists

Cycle 54 built the queue classifier — *which open PR is red, and by what cause* (repository gate
vs. external provider). That answers a question about **the queue**. Nothing in the repository
answered the complementary question about **`main` itself**:

> Every one of `main`'s failing test nodes is repaired by an open PR, or is environment, or is a
> reserved decision — or it is an unowned defect nobody has picked up.

Without that map, "main has N failures" is a number with no owner, and a pulse cannot tell an
unowned gap (an implementable slice) from a queued one (wait for review). This cycle measured it.

## What was measured

Baseline run, `main` @ `8f746f9e`, this sandbox:

```
PYTHONPATH=$PWD/archive/legacy_python \
  python -m pytest tests/ -q -rEf --continue-on-collection-errors
22 failed, 4323 passed, 22 skipped, 6 warnings, 1 error in 290.70s
```

23 failing/error nodes (`22` FAILED + `1` collection ERROR). Sorted node set sha256
`17b3b70467b8d5c3730770b25518f00fa8c257ab0e3fdd48299bc8e8d6713a1d`.

## The ownership map

Ownership was decided by measurement, not by reading titles: every open PR's changed-file
inventory was fetched (`GET /pulls/{n}/files?per_page=100`, 65 PRs) and each failing test file
was matched against it.

| failing test file | nodes | owner | evidence |
|---|---:|---|---|
| `tests/test_mission_lifecycle_adapter_contract.py` | 10 | **ENVIRONMENT** | needs `web/arkadia_console/node_modules/typescript`; resolved below |
| `tests/test_solspire_r1_governance_convergence.py` | 2 | #693 | PR touches this file |
| `tests/test_prism_w4_lab_pr_state.py` | 2 | #683 | PR touches this file |
| `tests/test_static_ingestion_idempotency.py` | 1 | #698 | PR touches this file |
| `tests/test_solspire_r3_execution_runtime.py` | 1 | #691 | PR touches this file |
| `tests/test_m05_files.py` | 1 | #690 | PR touches this file; #690 is exactly the scoped-signature repair |
| `tests/test_m02_reasomate_truth.py` | 1 | #700 | PR touches this file |
| `tests/test_m01_persistence.py` | 1 | #690 | PR touches this file |
| `tests/test_identity_spine_w1.py` | 1 | #700 | PR touches this file |
| `tests/test_gov04_bounded_merge_delegation.py` | 1 | #725 | PR touches this file |
| `tests/test_ais_w2_living_gate_grove_handoff.py` | 1 | **RESERVED** | node's own docstring: PROXY-INVALIDATION awaiting a sovereign decision |
| `tests/test_autonomy.py` (collection ERROR) | 1 | **RESERVED** | CE-01 `weaver.autonomy` module-vs-package collision, sovereign-reserved |

**11 nodes are owned by 7 open drafts. 2 are reserved. 10 were environment.** Zero unowned code
defects.

## The environment group — resolved, not assumed

`tests/test_mission_lifecycle_adapter_contract.py` asserts the repository's own TypeScript
compiler exists:

```
E  AssertionError: the repository TypeScript compiler is missing at
   .../web/arkadia_console/node_modules/typescript/lib/typescript.js
```

That is a missing install, not a code defect, and the previous record left it at that. This
cycle provisioned it and re-ran, because "environment" is a claim like any other:

```
$ cd web/arkadia_console && corepack pnpm install --frozen-lockfile
Done in 2.3s using pnpm v10.26.1
$ ls web/arkadia_console/node_modules/typescript/lib/typescript.js   -> present
$ python -m pytest tests/test_mission_lifecycle_adapter_contract.py -q
..........                                                               [100%]
10 passed in 3.23s
```

**10 passed.** The mission-lifecycle adapter contract — the product owner's seven-stage
"never overstate" requirement, executed against real backend payloads through the real
TypeScript module rather than pinned by source text — is **VERIFIED**, not broken.

Provisioned-environment node count for `main` @ `8f746f9e` is therefore **13**, not 23:

```
23 baseline  -  10 environment  =  13
11 owned by open drafts  +  2 reserved  =  13
```

The `pnpm install` writes only into git-ignored `web/arkadia_console/node_modules`; the tracked
tree is unchanged (`git status --porcelain` shows only the known untracked
`data/engineering_lab/agent_events.jsonl` produced by the full suite, which is not staged).

## What this cycle did NOT do, and why

- **No new detector was written.** Issue #732 explicitly requires composing existing detectors
  rather than adding another disconnected one, and #733 already produces the per-PR file
  inventory this map consumes. The map is a measurement over existing tooling, recorded here.
- **No failing node was "repaired" to manufacture green.** Every owned node belongs to a draft
  whose owner must review it; re-implementing one here would duplicate that draft.
- **The reserved nodes were left failing.** `test_no_firebase_persistence_in_gate` carries its own
  written finding: re-pinning it would loosen a persistence boundary, which is a governance call.
  The CE-01 collision is reserved to the sovereign.
- **Nothing was merged.** All 65 Arkadia open PRs are `draft=true` with 0 reviews, so GOV-04
  gates 1 and 2 are unsatisfied on every one. Draft→ready is the owner's action.

## One gap recorded, not repaired

`tests/test_mission_lifecycle_adapter_contract.py` is executed by **no dedicated workflow**
(`grep -rn test_mission_lifecycle_adapter_contract .github/workflows/` → 0 matches). It is
reached only through the broad step in `provider-routing.yml`, which judges by *node-set delta
against the merge-base baseline*. Because the node fails identically on both sides when the
compiler is absent, the delta is zero and the gate stays green — so a permanent red node is
executed and never judged. Wiring it would mean installing node dependencies for a judging gate's
baseline worktree as well as its candidate worktree, which changes a gate rather than adding a
test. **Proposed, not performed.**

## Ledger

`portfolio-state.json` re-derived (`scripts/portfolio_state_refresh.py --write`) and
`portfolio-cursor.json` re-attested for Sonata and FSN with fresh measurements, because both
blocks were dated 2026-11-29T14:19:48Z and had aged past `PULSE_BLOCK_MAX_AGE`. `--check` reports
`portfolio state PASS (3 repositories, next: Arkadia-Oversoul-Prism/Arkadia)`.

Selection this pulse: **Arkadia** — the only unblocked repository of three. Sonata and FSN are
blocked on owner review/merge and on human decisions respectively, both re-derived live, not
inherited.
