# R-02A — Withdraw the unsupported EVENT implementation, restore the baseline

Authorised by the owner after R-01: withdraw `059d01af1` (PR #917) rather than complete it inside
a repair pulse.

| Item | Value |
|---|---|
| Base | `c49f6e6dd1e72d6aa4fa59670efc06942353ed4e` (`main`, verified live) |
| Branch | `revert/ao-integrity-01-r02a-withdraw-event-917` |
| Withdrawn commit | `059d01af15a026c5740702d64fed81efe3b76e6d` — "Bind the universal EVENT entity" (#917) |
| Diff | 18 files, **+28 / −1477** |
| Method | `git revert 059d01af1` — applied with no conflicts |

## 1. Why withdraw rather than complete

R-01 restored the missing `except` clause and proved the app still could not describe itself:
`CreateEventBody` is referenced in an annotation and defined nowhere, `_events()` is referenced and
defined nowhere, and `app.openapi()` therefore raised `PydanticUserError` for the whole application.
Three defects in one function, none of them present on the tree before #917, and #917's own head
`5f6f9f43` carried all three — the feature was merged in a state that never ran.

Completing it would mean authoring a request contract, an accessor and an envelope binding inside a
pulse authorised only to repair. Withdrawal restores a tree that can be measured; the feature gets
its own directive and proves itself there.

## 2. What the revert removes

| Removed | Consequence |
|---|---|
| `solspire/platform_event_entity.py` (458 lines) | the event manager and its table |
| `record_event` + its import in `solspire/platform_workspace_router.py` | the `POST /events` route |
| `tests/test_platform_event_entity.py` (554 lines) | a suite that could never have passed |
| `tests/fixtures/openapi_auth_boundaries.json` entries (32 lines) | two declared event endpoints the router never served |
| `tests/test_platform_entity_envelope.py` additions (33 lines) | the EVENT producer in the envelope harness |
| `.github/workflows/platform-adapter-conformance.yml` path filters and step (9 lines) | the gate stops watching files that no longer exist |
| `docs/programme/pulses/PULSE-101.md`, `docs/programme/evidence/pulse-101/` | the pulse record of the withdrawn work |

Nothing outside the withdrawn commit's own footprint is touched: 28 insertions are the revert's own
reversals of the deletions that commit made.

## 3. History is not erased

`059d01af1` remains in the DAG, reachable from `main`'s ancestry and from PR #917's record. This
pulse adds a revert commit that names it, so `git log` shows both the claim and its withdrawal. The
pulse-101 record is removed from the working tree but stays readable at
`git show 059d01af1:docs/programme/pulses/PULSE-101.md`. That is a recorded withdrawal, not a silent
deletion.

## 4. Capability register corrected

`tests/test_arkadia_one_foundation_acceptance.py` claimed `"Universal entity contracts", PRESENT`
while the envelope published nine of eleven types. The row is demoted to `PARTIAL` with the gap
stated and a tree-reading detector:

```python
gap_detector=lambda: _no_platform_route("/events")
```

The repository's own two-directional guard (`test_the_unbound_types_and_the_capability_row_agree`)
requires exactly this: while any type is unbound the row may not claim `PRESENT`.

## 5. Proof on this tree

```
py_compile solspire/platform_workspace_router.py   OK
import api.main                                    OK
api.main.app.openapi()                             OK      <- R-01 could not do this
platform routes                                    82      <- the expected count
bound universal types                              9 of 11 (PERSON, EVENT unbound)
tests/test_platform_entity_envelope.py +
tests/test_arkadia_one_foundation_acceptance.py    178 passed
full suite                                         11 failed / 6985 passed / 24 errors
                                                   = 35 failing/error nodes
```

### Node reconciliation against the 41-node baseline

| Class | Count | Identity |
|---|---|---|
| inherited from baseline | 31 | pre-existing, unchanged |
| post-baseline, still open | 4 | `test_platform_adapter_conformance_ci_wiring` — F-11, see §6 |
| removed by this pulse | 10 | `test_mission_lifecycle_adapter_contract` — **environment only** |
| introduced by this pulse | **0** | — |

The ten mission-lifecycle nodes are not a tree property: that suite needs
`web/arkadia_console/node_modules/typescript`, which is present in this worktree and absent in the
baseline worktree (`/tmp/base917`), so the same tree yields different results in the two
environments. They pass here; they failed at baseline there. Attribute them to the environment, never
to the revert.

The capability-row node that was red in R-01 is gone: §4 demoted the row, and the guard now passes.

## 6. The four remaining red guards are not ours

`test_platform_adapter_conformance_ci_wiring` expects a job named `integration-proof`
(`PROOF_JOB`, introduced by `3a44a6ed`, #921) that **no workflow contains**. The revert neither
creates nor removes that expectation — the four nodes are red on the reverted tree, red on `main`
behind the import error, and absent at baseline because #921 had not landed yet.

Making them pass means adding the CI job or correcting the gate's declaration. That is CI
governance (R-03), not a withdrawal. It is reported here, not fixed.

## 7. State

| Gate | Before R-02A | After R-02A |
|---|---|---|
| G2 implementation | PARTIAL (not importable before R-01, unbuildable after it) | **restored**: imports, publishes its schema, serves 82 routes |
| G4 testing | FAIL | **restored to baseline shape**: 35 nodes, 31 of them pre-existing, 0 introduced |
| G5 CI | FAIL | open — this pulse submits no green-run claim; the four F-11 guards are red by design |

## 8. CI on `9491cdf2` — three red, all attributed, none ours

16 checks pass, 3 fail:

| check | failure | attributed to |
|---|---|---|
| `router-composition` | `test_platform_person_entity` answers `Not Found` | F-07 — PERSON publishes no route; red at baseline too |
| `security-metadata` | `test_openapi_boundary_determinism`: composed app serves **450** operations, fixture pins **456** | F-06 — pre-existing drift, and the baseline worktree produces the **identical message**, so the revert changed neither the count nor the verdict |
| `adapter-conformance` | `integration-proof` job absent | F-11 — #921's gate, see §6 |

The `security-metadata` message deserves a second look: at baseline `5727edfe` the composed
application also serves exactly 450 operations. The reverted tree reproduces the baseline's
operation surface precisely.

Not merged, not deployed, no force-push, no production contact, no stranded-PR recovery, no CI
configuration change. Human review is mandatory before merge.
