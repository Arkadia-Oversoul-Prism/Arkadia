# Pulse 89 — two universal entities claimed the shared envelope and published none, and the oracle that says so was executed by no gate

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 89
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — universal entity contracts (directive §D.1 item 8)
**Directive §J report:** section 9

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. `main`'s register ends at **§13 (pulse 47)**; the live queue is at
pulse 88. Every row below was re-read from GitHub, with full 40-character SHAs.

| Claim inherited | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `f604495d` | `git fetch` + `git rev-parse origin/main` | **confirmed** |
| Open Arkadia drafts = **39** (pulse 86 §8) | `gh pr list --state open` | **stale** — **2** (#903, #904) |
| Media OS `main` = `df3dd60d`, open = **10** | `gh api .../commits/main`, `gh pr list` | **confirmed** |
| Farm OS `main` = `f8e10472`, open = **14** | same | **confirmed** |
| `main` is green | `commits/f604495d.../check-runs` | **false** — **6** `failure` |

The 39-head queue pulse 86 measured has been largely merged by a human; the two survivors are
pulse 87 (#903, the `Production` entity's lost HTTP surface) and pulse 88 (#904, the migration
engine's row shape). This pulse records the movement rather than reconciling it.

**`main` at `f604495d` is red on six checks**, and each was attributed before any work:

| Check | Node / cause | Owner |
| --- | --- | --- |
| `security-metadata` | 8 `Production` operations unadjudicated in the boundary fixture | #903 |
| `adapter-conformance` | the gate does not execute or select the production guard | #903 |
| `persistence-contract` | migration engine reads rows positionally | #904 |
| `router-composition` | **2** nodes — the envelope node (**repaired here**) and a capability row | this pulse + next |
| `register-integrity` | **3** nodes — register section ordering / missing §13.1, §16.1, §28 | unowned |
| `Deployed revision is the pushed revision` | deployed `3abbafbe` != `f604495d` | no agent deploy authority |

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | **Security** — F-2 dev-mode JWT | **No.** Reserved authorization-model decision. |
| 2 | Architectural dependencies — CONTRACT-01/02 ratification | No — owner authority. |
| 3 | **Broken pipelines** — `main` red on 6 checks | **Partly.** #903/#904 repair three and are BLOCKED on human merge; `register-integrity` is a separate unowned surface. |
| 4 | **Missing universal capabilities** — §D.1 item 8 | **Yes.** The envelope contract was claimed for two entities and delivered for neither. |
| 5–8 | Contracts, product workflows, acceptance tests, docs | Blocked by rank 3 / owner. |

Rank 4 was selected, because it is the only rank-3/4 blocker whose repair is (a) entirely within
repository authority, (b) not already owned by an open head, and (c) a real contract defect rather
than documentation debt.

## 3. The bounded move

Directive §D.1 item 8 requires *universal entity contracts*. `solspire/platform_entity_envelope.py`
publishes one namespaced `entity_envelope` and declares `BOUND_TYPES = (ORGANISATION, WORKSPACE,
PROJECT, TASK, APPROVAL)`. Measured on `main` at `f604495d`:

| Fact | Measured |
| --- | --- |
| `PlatformProject.to_dict()` | calls `attach(...)` — conformant |
| `PlatformTask.to_dict()` | publishes `entity_type: "TASK"` and **no envelope** |
| `PlatformTaskApproval.to_dict()` | publishes `entity_type: "APPROVAL"` and **no envelope** |
| `tests/test_platform_entity_envelope.py` (the oracle) | **6 failed / 32 passed** on `main` |
| `tests/test_platform_entity_envelope_ci_wiring.py` (the judge) | **1 failed / 4 passed / 5 skipped** |
| any workflow executing the oracle | **none** (`grep -rn test_platform_entity_envelope .github/` -> 0) |
| any workflow executing the Organisation oracle | **none** |

So the declaration was true for three entities and false for two, and the one artefact that could
notice was executed nowhere — the "a guard no workflow executes is decoration" class this repository
has already recorded. A product adapter reading a task or an approval received a payload with no
shared shape, which is exactly what §D.2 proof item 8 and §D.3 proof item 8 require.

| Change | Path |
| --- | --- |
| TASK and APPROVAL producers publish the envelope | `solspire/platform_task_entity.py` |
| The gate executes *and* selects the oracle, its judge, and the Organisation oracle | `.github/workflows/solspire-route-composition.yml` |

**Two invariants are entity-specific rather than copied from Project:**

1. **A task's provenance follows its declared product reference.** `source` is `PRODUCT` only when
   `source_product` is set; otherwise `PLATFORM`. The envelope reports what the row knows.
2. **An approval states an untracked revision rather than inventing one.** A decision is immutable
   once recorded and carries no counter, so it publishes `revision: null` with
   `revision_tracked: false` — the same rule the personal workspace already follows.

The change is **additive**: every published key is byte-identical and `entity_envelope` is the only
addition, which the oracle pins per producer (`test_the_envelope_is_additive_and_renames_nothing`).

## 4. What the measurement found

**52 passed** on the envelope + Organisation oracles, **10 passed** on the wiring judge, and **342
passed** across the five wiring/selection guards. That is a result about the property, not a substitute
for proving the guards can fail, so four **live negative controls** were run against the real files:

| Control | Mutation to the real source | Result |
| --- | --- | --- |
| C1 | revert `PlatformTask.to_dict()` to its bare-dict shape | **4 failed / 34 passed**, including `[task]` |
| C2 | revert `PlatformTaskApproval.to_dict()` | **5 failed / 33 passed**, including `[approval]` and the untracked-revision node |
| W-A | delete the oracle's executing step from the real workflow | **1 failed / 4 passed / 5 skipped** |
| W-B | drop the oracle from the `pull_request` filter only | **2 failed / 4 passed / 4 skipped** |

C1 and C2 redden **different** sets, so the two producers are judged independently. W-A and W-B
show that execution alone and selection alone are each detected. Both files were restored
byte-identically (`sha256sum -c` -> OK; `yaml.safe_load` -> OK).

**An encoding defect was introduced and caught by this pulse.** The first edit wrote U+041E (Cyrillic
capital O) into the `"PLATFORM"` literal. Detected by a codepoint scan before running anything and
corrected; the file now carries **0** characters in U+0400..U+04FF.

## 5. Regression, attributed by node identity

| Suite | Result |
| --- | --- |
| `tests/test_platform_entity_envelope.py` + `test_platform_organisation_entity.py` | **52 passed** |
| `tests/test_platform_entity_envelope_ci_wiring.py` | **10 passed** (5 of these nodes skipped on `main`) |
| `tests/test_platform_task_entity.py` | **37 passed** |
| Five wiring/selection guards (`entity_envelope`, `arkadia_one`, `solspire_route_composition`, `gate_filter_selection`, `ci_gate_trigger_coverage`) | **342 passed** |
| Affected-suite set (`task_entity`, `entity_envelope`, `entity_envelope_ci_wiring`, `arkadia_one_foundation`, `organisation_entity`, `project_entity`, `tests/architecture`) | baseline **10 failed / 199 passed / 5 skipped** -> **2 failed / 212 passed** |
| `tests/architecture` | **10 passed, 1 failed** — the failure is pre-existing on `main` (below) |
| CP10 mutation boundary | **PASS** |
| `py_compile api/main.py solspire/platform_task_entity.py` | **OK** (`api/main.py` untouched) |

**Node-set attribution, not counts.** A platform-scoped sweep over `tests/` was run on this branch
and on a detached worktree of `origin/main` `f604495d` in the same environment:

| | Nodes |
| --- | --- |
| baseline (`main`) | **31** |
| this branch | **23** |
| only on `main` (repaired here) | **8** — six nodes in `tests/test_platform_entity_envelope.py`, one in its wiring judge, and `test_every_universal_entity_carries_the_shared_envelope` |
| only on branch (**new**) | **0** |
| shared (pre-existing, not attributable) | **23** |

**Three pre-existing failures were measured on both trees and are not attributable.** Each is named
so a later pulse does not re-derive it:

1. `tests/test_arkadia_one_foundation_acceptance.py::test_no_row_claims_progress_without_an_executable_assertion`
   — the capability row for *Error handling, observability and recovery* names
   `test_a_suspended_member_is_recoverable_without_minting_a_new_membership`, and **no such function
   exists in the file**. The behaviour does exist (`OrganisationWorkspaceManager.restore_membership`
   and `POST .../members/{id}/restore`), so the row is not wrong about the capability — the assertion
   was simply never written. This is the **next bounded candidate** and the last node keeping
   `router-composition` red.
2. `tests/architecture/test_layer_boundaries.py::test_no_layer_inversions` —
   `docs/programme/evidence/pulse-82/legacy-db-probe.py` is a Layer-5 evidence artefact importing
   Layer 2 (`solspire.organisation_workspace_manager`). Unrelated surface; not repaired.
3. `tests/test_autonomy.py` — the CE-01 `weaver.autonomy` module-vs-package collision, reserved to
   the sovereign.

## 6. What this does not do

- **No product capability was added and no product was touched.** Media OS and Farm OS are unchanged.
  Their adapters now *can* read a conformant task and approval, but neither has been changed to do so,
  so §D.2/§D.3 proof item 8 remains **unproven by execution**.
- **No gate was closed.** CONTRACT-01/02 remain unratified, so nothing is `ACCEPTED`; G5 is UNKNOWN at
  this head until its check-runs are read; G6's deployed leg is unmeasured; G7–G10 open.
- **`router-composition` is not fully unred.** One of its two nodes is repaired; the other
  (`test_no_row_claims_progress...`) is a different contract and is named as the next move.
- **No merge, no deployment, no data mutation, no credential change, no acceptance.**

## 7. Queue state at the end of this pulse (measured at pulse start)

| Repository | `main` | Open drafts |
| --- | --- | --- |
| Arkadia | `f604495d` | **2** (#903, #904) + this branch |
| church-media-os | `df3dd60d` | **10** (#20–#29) |
| rhema-farm-os | `f8e10472` | **14** (#14–#27) |

This branch touches `solspire/platform_task_entity.py`, which **#903 does not touch** (it touches
`platform_workspace_router.py` and the boundary fixture) and #904 does not touch either. The
`solspire-route-composition.yml` filter is touched only by this branch among the open heads, so the
composition hazard is limited to the register append, which is additive.

## 8. Directive §B — durable memory

The register on `main` is **42 pulses stale** (it ends at §13 / pulse 47) and its own structural guard
is red on `main`. This pulse appends **§14** at end-of-file rather than rewriting earlier sections, and
creates `pulses/PULSE-89.md`. The append was verified not to add a structural violation: the identifier
`14` is unused, pulse 89 has a record file, and 89 is the largest pulse number so it preserves the
chronological order of the sections that exist. The staleness itself is recorded, not repaired — it
is a separate blocker.

## 9. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
**PULSE:** 89
**SANDBOX:** fresh session; three repositories re-read before any mutation
**DELIVERABLE:** Arkadia One (Deliverable 1) — universal entity contracts
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `f604495dded5b6c295fe565dddfdf362e1130dde`
**FINAL SHA:** this branch's head (recorded in the PR; a document cannot contain its own hash)
**BOUNDED MOVE:** make the universal entity envelope true for the two entities that claim it
(`TASK`, `APPROVAL`), and put the oracle that says so under a gate — it was executed by no workflow.
**IMPLEMENTATION:** `solspire/platform_task_entity.py` — both producers call `attach(...)`, with
product-derived provenance for a task and a declared untracked revision for an approval;
`.github/workflows/solspire-route-composition.yml` — both `paths` filters select the envelope oracle,
its judge and the Organisation oracle, and three executing steps run them.
**TESTS:** 52 passed (oracles); 10 passed (wiring judge, 5 of them newly executed); 37 passed (task
entity); 342 passed (five wiring/selection guards); four live controls each reddening its own node;
basline 10F/199P/5S -> 2F/212P on the affected set; node-set diff 31 -> 23 with **0** new failures;
CP10 PASS; `py_compile` OK.
**CI:** UNKNOWN at this head until its check-runs are read. `router-composition` will remain red on
one pre-existing node (`test_no_row_claims_progress_without_an_executable_assertion`), which fails on
`main` too.
**PR:** draft, base `main`.
**EVIDENCE:** `docs/programme/evidence/pulse-89/` (`envelope-oracle.txt`, `gate-wiring.txt`,
`controls.txt`, `regression.txt`, `queue-state.txt`).
**GATES CLOSED:** none.
**GATES OPEN:** G1/G2/G3/G4 advanced for the envelope contract; G5 UNKNOWN at head; G6 deployed leg
unmeasured; G7, G8, G9, G10 open; CONTRACT-01/02 unratified.
**BLOCKERS:** §F rank 1 (F-2, reserved); rank 2 (contract ratification, owner); rank 3 (Media and
Farm `main`s red — #20/#14 green and unmerged, human merge; Arkadia `main` red on 6 checks, of which
3 are owned by #903/#904, 1 is this pulse's node, 1 is `register-integrity`, 1 is deployment drift
with no agent authority); rank 4 (universal entities `Person`, `Asset`, `Resource`, `Event`,
`Deliverable` still unbound).
**NEXT PULSE:** write the missing recovery assertion —
`test_a_suspended_member_is_recoverable_without_minting_a_new_membership` — so the capability row
names a test that exists and `router-composition` goes green on its last node. The behaviour is
already implemented (`OrganisationWorkspaceManager.restore_membership`, `POST
.../members/{membership_id}/restore`); only the assertion is absent. Alternative if that is blocked:
bind the next universal entity (`Deliverable`), which §D.2 and §D.3 proof item 8 both require.
**AUTHORITY REQUIRED:** merge of #20 (Media), #14 (Farm), #903 and #904 (Arkadia); ratification of
CONTRACT-01/02; the F-2 dev-mode authorization decision; any deployment or commissioning act.
**STATUS:** COMPLETE for the bounded move; no gate closed, nothing merged, nothing deployed.

## 10. CI at this head — and the ordering defect this pulse found in its own wiring

Measured, not asserted. `check-runs` on head `fa34b436`: **16** total, **12** `success`,
**4** `failure` (`register-integrity`, `router-composition`, `persistence-contract`,
`security-metadata`). `adapter-conformance` and `Deployed revision is the pushed revision` are red on
`main` but do not run on this branch, because their filters do not select it.

**The first CI run disproved part of this pulse's own claim.** At head `56b6d5a8` (run `53075114264`)
the three steps this pulse added reported `skipped`:

    skipped  Universal entity envelope (directive D.1 item 8)
    skipped  Organisation entity projection
    skipped  Entity-envelope CI-wiring guard

`Arkadia One universal foundation acceptance` sat **above** them, and that suite is red on `main` for
an unrelated reason. Actions stops a job at its first failing step, so every guard below a red
broadest suite never executes: the job reports one failure and the guards are decoration. The same
ordering was masking two **pre-existing** steps — `Universal Task entity and approval checkpoint` and
`Arkadia One foundation CI-wiring guard`. So wiring a guard into a job is not enough; its **position**
decides whether it runs.

Repair: the broadest, most failure-prone suite moved to the end of the job, with a comment stating the
constraint so a later edit cannot silently re-mask the guards. No assertion, filter or guard changed —
step order only.

Re-measured at `fa34b436` (run `53075380053`):

| Step | Outcome |
| --- | --- |
| Verify composed EDEN-OPS-02 routes | `success` |
| Platform workspace payload contract (CONTRACT-02 §5.2) | `success` |
| Route-composition CI-wiring guard | `success` |
| Universal Task entity and approval checkpoint | `success` — **previously masked** |
| **Universal entity envelope (directive D.1 item 8)** | `success` — **executed** |
| **Organisation entity projection** | `success` — **executed** |
| **Entity-envelope CI-wiring guard** | `success` |
| Arkadia One foundation CI-wiring guard | `success` — **previously masked** |
| Arkadia One universal foundation acceptance | `failure` — `1 failed, 88 passed` |

The envelope repair is therefore **proven at the CI boundary**, not merely locally:
`test_every_universal_entity_carries_the_shared_envelope` passes in CI (the suite moved from
`2 failed, 87 passed` on `main` to `1 failed, 88 passed` here), and the only remaining node is the
capability-row defect named in §5 and §9:

    FAILED test_arkadia_one_foundation_acceptance.py::test_no_row_claims_progress_without_an_executable_assertion
      AssertionError: Error handling, observability and recovery:
      test_a_suspended_member_is_recoverable_without_minting_a_new_membership is not defined here

**G5 is therefore `FAIL` at this head, not `PASS`**, and it is `FAIL` on a node this pulse deliberately
did not repair. `router-composition` stays red until the next move writes that assertion.
