# Pulse 68 — `main` was red on two gates nobody ran, and the "stack" is two sibling lines

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 68
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — default-branch gate recovery
**Directive section J report:** section 9

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Every claim below was re-read from GitHub or re-measured on a
checkout of the exact tree it describes.

| Claim inherited from pulse 67 / the register | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `3716ef77` | `git log`, `gh api .../commits/main` | **confirmed**, unchanged |
| Arkadia open drafts = **20** (#863–#882) | `gh pr list --state open` | **stale** — **21** (#863–#883) |
| Arkadia `main` CI = 18 success, 2 skipped, 0 failure | `commits/3716ef77/check-runs` (full 40-char SHA) | **true and misleading** — the two gates that are red did not run at this revision (section 4) |
| The 21 heads are a stack, so composing them is a checkout | `git merge-base --is-ancestor` over consecutive heads | **false** — two sibling lines (section 3) |
| Media OS `main` = `df3dd60d` red | `commits/<sha>/check-runs` | **confirmed** — `Typecheck, lint, tests, build` + `validate` failure |
| Farm OS `main` = `f8e10472` red | same | **confirmed** — `validate` + `validate-and-test` failure |
| Media open drafts = 6 / Farm = 9 | `gh pr list` | **confirmed**, unchanged |

Pulse 67's recommended next move — "compose the Arkadia 20-head queue" — rests on a premise this
pulse falsified (section 3). The composition it asked for **has already happened**; what has never
happened is a measurement of whether the *result* is green. It is not.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security / data integrity | No — no open security defect; the F-1/F-1b repairs are merged. |
| 2 | Architectural dependencies | No — CONTRACT-01/02 ratification is owner authority. |
| 3 | **Broken pipelines** — `main` itself is red on `security-metadata` and `router-composition`, and has been since `f02eda54` / `3f117dff` | **Yes.** Nothing else in the programme is measurable on top of a default branch whose own gates fail, and both repairs are test-side and mechanically determined. |
| 4 | Missing universal capabilities | No — every technical row is claimed by an open head on a line this pulse cannot safely join (section 3). |
| 5–8 | Integration proofs, product workflows, acceptance, docs | Blocked by rank 3 (both product mains red, repairs unmerged) or by the queue-structure decision. |

Rank 3 was selected. The decisive fact is not that the two nodes fail — it is that **nobody knew**:
both workflows are path-filtered, main's HEAD selected neither, and an absent run reads exactly like
a pass.

## 3. The queue is two sibling lines, not one stack

`git merge-base --is-ancestor pr/N pr/N+1` over the 21 heads splits them cleanly:

| Segment | Heads | Contents |
| --- | --- | --- |
| **A** | #863 → #864 → #865 → #866 (pulses 47–50) | governed task execution, universal entity envelope, Organisation entity, membership restore |
| **B** | #867 → … → #883 (pulses 51–67) | everything from pulse 51 onward |

`git merge-base pr/866 pr/867` is **`3716ef77`** — main. The two segments are siblings, both rooted at
main, and segment B **does not contain segment A**. Measured at the tip `pr/883`:

```
solspire/platform_task_entity.py            ABSENT
solspire/platform_entity_envelope.py        ABSENT
solspire/platform_organisation_entity.py    ABSENT
tests/test_platform_task_entity.py          ABSENT
tests/test_platform_membership_restore.py   ABSENT
```

So the programme does **not** hold "21 stacked slices awaiting one merge". It holds **two competing
lines that each claim the same territory**, and #883 — the head pulse 67 treated as the queue's tip —
silently omits four pulses of Deliverable-1 work.

This is a queue-integrity finding, not something this pulse may repair: choosing which line
supersedes the other decides *which slices the programme actually delivers*, and reconciling them
means writing a merged platform, not a test fix. It is recorded for the owner.

The one thing it does explain is the `router-composition` red. `main` carries a capability row citing
`test_a_documented_recovery_procedure_is_executed`; segment A **wrote** that test (it is present at
`pr/866`); segment B branched from main, where the citation existed without the definition, so it
inherits the dangling citation. `main` has carried it since `f02eda54`.

## 4. What was measured

### 4.1 The two gates are red on `main`'s own tree

Both reproduce in a detached worktree of `3716ef77`, with no branch content:

```
security-metadata   (openapi-security-metadata.yml)
  tests/test_openapi_boundary_determinism.py::test_every_composed_operation_keeps_its_adjudicated_boundary
      AssertionError: expected the 392-operation inventory, got 399
  tests/test_openapi_security_production_contract.py::test_all_composed_operations_have_adjudicated_security_boundaries
      AssertionError: Expected captured 392-operation inventory; got 399
  2 failed, 3 passed

router-composition  (solspire-route-composition.yml)
  tests/test_arkadia_one_foundation_acceptance.py::test_no_row_claims_progress_without_an_executable_assertion
      AssertionError: Error handling, observability and recovery:
      test_a_documented_recovery_procedure_is_executed is not defined here
  1 failed, 70 passed
```

Neither appears in `commits/3716ef77/check-runs` (21 runs, no `security-metadata`, no
`router-composition`). An absent run is not a pass, and the register had been reading it as one.

### 4.2 Defect 1 — a fixture moved and two literals did not

`tests/fixtures/openapi_auth_boundaries.json` grew **392 → 399** in `3f117dff` (pulse 43, #859). The
fixture is *correct*: it matches the live app on all 399 operations, **0 value mismatches, 0 added,
0 removed**. What did not move were the two hand-maintained count literals, in two different files.

The 392 → 399 step, adjudicated from the fixture diff rather than assumed:

* **+7** platform Project-entity operations (`.../projects` list/read/create/rename plus the
  archive / restore / suspend lifecycle), all `require_auth`, all `firebase_bearer` — additions only;
* **4 reclassifications**, all strengthenings: `GET /api/keys` (`optional_firebase_bearer` →
  `firebase_bearer`), and `GET /api/keys/pool`, `/api/provider-keys`, `/api/tts/keys`
  (`anonymous_no_auth_guard` → `firebase_bearer_sovereign`) — the F-1b credential-read repair.

The repair is therefore **not** a count bump. It is: correct the literal, document the growth step it
had silently skipped, and remove the *second* copy of the number so the two cannot drift again. The
absolute count is now pinned in exactly one file (`test_openapi_boundary_determinism.py`), which also
asserts `len(pinned) == 399` so a regenerated fixture cannot move without a reviewed literal; the
production-contract gate now compares the composed app against the adjudicated inventory instead of
against its own second literal.

### 4.3 Defect 2 — a capability row cited a test nobody wrote

Capability 14 ("Error handling, observability and recovery") is `PARTIAL` and names three evidence
assertions. The third, `test_a_documented_recovery_procedure_is_executed`, **did not exist** — the
string appeared in exactly one place in the whole repository: inside the tuple that cites it. Pulse
44 (`f02eda54`) recorded it in `evidence/pulse-44/regression.txt` as a node that ran, and it never
existed. Segment A later wrote it; `main` never received it.

The repair adopts that definition (it is the citation's own intended body — loss restoration, not
design) and keeps the file's documented rule that a row's evidence must be executable *in this file*.
The node loads `tests/test_platform_recovery_drill.py`, drives that module's own extractors, and
fails if the runbook or the drill moves — so it binds the binding rather than restating it.

### 4.4 Both repairs bite

Live negative controls on the **real files**, restored byte-identically afterwards:

| Control | Edit to the real file | Result |
| --- | --- | --- |
| count pin | `assert len(live) == 399` → `== 392` | exactly `test_every_composed_operation_keeps_its_adjudicated_boundary` reddens; 1 failed, 4 passed; restore → 5 passed |
| recovery evidence | `def test_a_documented_recovery_procedure_is_executed(` → `def _disabled_recovery_evidence(` | exactly `test_no_row_claims_progress_without_an_executable_assertion` reddens; 1 failed, 70 passed; restore → 72 passed |

Under control 1 the production-contract node stays **green**, which is the de-duplication working as
designed: it no longer depends on a second hand-maintained number.

## 5. Tests

| Measurement | Result |
| --- | --- |
| `tests/test_openapi_boundary_determinism.py` + `tests/test_openapi_security_production_contract.py` | **5 passed** (was 2 failed, 3 passed) |
| `tests/test_arkadia_one_foundation_acceptance.py` + `tests/test_platform_recovery_drill.py` | **82 passed** (was 1 failed, 80 passed) |
| The two wiring guards that select these gates | **38 passed** |

**Full-suite regression, attributed by node identity** (`evidence/pulse-68/regression.txt`). Both
trees run in this sandbox, same command, same dependency set:

| Tree | Result | Failing/error nodes |
| --- | --- | --- |
| `main` `3716ef77` (detached worktree) | 14 failed, 6451 passed, 33 skipped, 2 xfailed, 1 error | **15**, `sha256 c89a887f…` |
| this branch | 11 failed, 6455 passed, 33 skipped, 2 xfailed, 1 error | **12**, `sha256 267d9933…` |

`comm -3` on the sorted node lists is **empty in the regression direction**: the only three nodes
that differ are the three repaired ones, and no node fails on the branch that passed on `main`. The
branch's 12-node set is byte-identical to the baseline pulse 46 recorded (`267d9933…`), which is
independent corroboration that this pulse removed exactly the drift and added none.

The 12 remaining nodes are pre-existing and untouched: `tests/test_autonomy.py` (the CE-01
collection error, sovereign-reserved), `test_ais_w2_living_gate_grove_handoff.py::test_no_firebase_persistence_in_gate`,
and ten from `tests/test_mission_lifecycle_adapter_contract.py` (they need
`web/arkadia_console/node_modules`, an environment-only condition).

### 5.1 CI at the head, and the two reds that are not this branch

At head `068578ba` (PR #884) the two gates this pulse repairs both **execute** — this branch touches
files their `paths` filters select — and both report `success`:

```
security-metadata  : success     (red on main's tree, absent from main's check-runs)
router-composition : success     (red on main's tree, absent from main's check-runs)
```

Two other checks are red: `beta-beta-01-english` and `bundle-beta-evidence`. They are **one** root
cause and it is not the repository tree. The job prints

```
statuses: {'beta-01-english.json': 'FAILED', 'beta-02-hausa.json': 'PASS'}
RUN_FAILED: external runtime did not return usable inference
```

so the live external N-ATLAS provider returned no usable inference for the English run while the
Hausa run in the same job passed. The same workflow succeeded at `6782ef5a` and `24bac7eb` (the
immediately preceding head) and failed at `19e7d267` and here: **intermittent, provider-side, per
call.** This branch touches three test files and documentation — nothing the inference call reads.

A caveat this pulse must state about itself: `console-contract` was still `in_progress` when the
check-runs were read, so this record does not claim it.


## 6. Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 Architecture | — | unchanged |
| G2 Implementation | — | unchanged (no application code touched) |
| G3 Security | the boundary inventory gate was red, so the credential-read reclassification was unverified | **the inventory gate is green and pins 399 operations**, including the four strengthened credential reads |
| G4 Testing | two gate suites red on `main` | **green**, with a live negative control per repair |
| G5 CI | `security-metadata` and `router-composition` red on `main` whenever they run | **GREEN at head `068578ba`** — both gates execute (this branch touches files their filters select) and both report `success`. Two unrelated checks are red and are attributed in §5.1. |
| G6 Integration | — | unchanged; no deployed leg was contacted |
| G7 / G8 / G9 / G10 | OPEN | OPEN — no acceptance, no deployment, no commissioning |

**No programme gate was closed.** Restoring a default branch to the state its own gates describe is
not delivery, and nothing here is accepted.

## 7. What this does not claim

- **The 21-head queue is not reconciled.** Segment A and segment B remain two competing lines and
  this pulse did not merge, rebase, or choose between them. Which line the programme delivers is an
  owner decision.
- **No merge, no deployment, no production data, no credential change, no acceptance.**
- **No application behaviour changed.** All three touched files are tests; `api/`, `solspire/` and
  the workflows are untouched.
- **`main` is not proven green.** It is proven green *on the two gates that were red*, and those
  gates only execute when their path filters select them. The wider claim needs a full-corpus run,
  which this pulse did locally but CI does not perform on every revision.

## 8. Queue state at the end of this pulse (measured)

| Repository | `main` | Open drafts | Note |
| --- | --- | --- | --- |
| Arkadia | `3716ef77` | **21** (#863–#883) | two sibling lines (section 3); this branch is a 22nd head |
| church-media-os | `df3dd60d` | **6** (#20–#25) | `main` red; #20 is the repair |
| rhema-farm-os | `f8e10472` | **9** (#14–#23) | `main` red; #14 is the repair, #23 is the composition |

## 9. Directive §J report

```
PROGRAMME: Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
PULSE:     68
SANDBOX:   fresh session; three repositories re-read from GitHub before any mutation
DELIVERABLE: Arkadia One (Deliverable 1) -- default-branch gate recovery
REPOSITORY: Arkadia-Oversoul-Prism/Arkadia
BASE SHA:  3716ef77bebfd3b60b75a3745cc0af6b1e96f634
FINAL SHA: this branch's head (recorded in the PR; a commit cannot contain its own hash)
BOUNDED MOVE: restore the two gates that are red on `main` itself -- the openapi
           boundary-inventory pin (fixture moved 392 -> 399, two literals did not)
           and the capability-14 recovery citation (a test named but never written)
IMPLEMENTATION: tests/test_openapi_boundary_determinism.py -- literal 392 -> 399, the
           392 -> 399 growth step documented (7 project operations + 4 credential-read
           reclassifications), and len(pinned) pinned so a regenerated fixture cannot
           move alone; tests/test_openapi_security_production_contract.py -- its own
           hand-maintained literal removed in favour of the adjudicated inventory;
           tests/test_arkadia_one_foundation_acceptance.py -- the cited recovery test
           defined, driving tests/test_platform_recovery_drill.py's own extractors
TESTS:   5 passed (openapi boundary suites, was 2 failed); 82 passed (foundation +
         drill, was 1 failed); 38 passed (the wiring guards that select both gates);
         full suite main 14F/6451P/1E (15 nodes) vs branch 11F/6455P/1E (12 nodes),
         the only delta being the three repaired nodes, zero regressions
CI:       head 068578ba: security-metadata SUCCESS, router-composition SUCCESS -- both
          execute here and both were red on main's tree and absent from its check-runs.
          beta-beta-01-english and bundle-beta-evidence are red from ONE cause: the live
          external N-ATLAS provider returned no usable inference for the English run
          (the Hausa run in the same job passed), intermittent across heads, and this
          branch touches nothing the inference call reads. console-contract was still
          in_progress when the checks were read and is not claimed.
PR:       draft, this branch, base `main`
EVIDENCE: docs/programme/evidence/pulse-68/ -- gate failures reproduced on main's own
          tree, the same suites green on the branch, both live negative controls, the
          gate-execution-absence inventory, the queue-structure measurement, the
          full-suite node-set comparison, and the CI attribution at the head
GATES CLOSED: none
GATES OPEN:  G5 for the whole corpus (two gates are proven green at this head; CI still
          runs no full-corpus suite on every revision); G6 deployed leg; G7; G8; G9;
          G10; CONTRACT-01/02 unratified
BLOCKERS: (1) HUMAN MERGE: Farm #14 (or #23) and Media #20 (or the stack) -- both product
          mains stay red until then. (2) AUTHORITY DECISION: the Arkadia queue is two
          sibling lines; which supersedes which is the owner's, and until it is decided
          four pulses of Deliverable-1 work (#863-#866) are neither delivered nor
          discarded. (3) AUTHORITY DECISION: product catalogue division-owned vs
          organisation-wide (pulse 67 section 3.3(d)), still open.
NEXT PULSE: after this branch merges, `main`'s own gates are green again and the next
          eligible move is the Arkadia line reconciliation as a *decision input* -- a
          measured comparison of segment A and segment B (files, capabilities, gates each
          closes) rather than a merge, so the owner can choose with evidence.
AUTHORITY REQUIRED: the two product merges; the line-supersession decision; the catalogue
          ownership decision; contract ratification; any deployment.
STATUS:   COMPLETE (the bounded move landed on a branch, tested, with controls).
          Not merged, not deployed, not accepted.
```
