# Pulse 87 — `main` was red, and the Production entity had a manager, a guard and no HTTP surface

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 87
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — universal entity coverage and its authorization boundary
**Directive §J report:** section 9

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. `main`'s register (`docs/programme/ARK-ECOSYSTEM-001-REGISTER.md`)
ends at **§13 / pulse 47**; the live queue was at pulse 86. Every row below was re-read from GitHub.

| Claim inherited from pulse 86's record | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `3716ef77` | `gh api .../commits/main` | **advanced** to `f604495d` (pulse 86's own merge, #902) |
| Arkadia open drafts = **39** | `gh pr list --state open --limit 60` | **stale** — **0**. The queue was merged by a human |
| Media OS `main` = `df3dd60d`, open = **10** | `gh api`, `gh pr list` | SHA unchanged; open = **10** (#20–#29) |
| Farm OS `main` = `f8e10472`, open = **14** | same | SHA unchanged; open = **14** (#14–#27) |
| Both product `main`s red | not re-measured here | unchanged from pulse 86; repairs #20/#14 still green and unmerged |
| Arkadia `main` is green | `commits/f604495d.../check-runs` | **FALSE — six gates red**: `adapter-conformance`, `security-metadata`, `router-composition`, `persistence-contract`, `register-integrity`, `Deployed revision is the pushed revision` |

**Two corrections to the inherited record, stated rather than silently applied.** (1) The Arkadia
queue is **empty**, so §12/§0.0-style "N open drafts" counts in this register are superseded by
zero. (2) Pulse 86 recorded `adapter-conformance` as **green** at its head `d465863c` and recorded
`security-metadata` as **unreddened** by its pin repair. Both are **red on `main`** at `f604495d`.
A green check at a branch head is evidence about that head, not about the tree that merges.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | **Security** — F-2 dev-mode JWT verification | **No.** Making it fail closed changes when authentication is enforced: an authorization-model change, reserved to the owner. |
| 2 | Architectural dependencies — CONTRACT-01/02 ratification | No — owner authority. |
| 3 | **Broken pipelines** — Arkadia `main` carries six red gates | **Yes.** Two of them are attributable to a measurable engineering defect with satisfied dependencies. |
| 3 | Product `main`s red | No — repairs #20/#14 are green and unmerged. **BLOCKED on human merge.** |
| 4 | Missing universal capabilities | Partly claimed by this move (Production had no HTTP surface). |

Rank 3 was selected, restricted to the two red gates whose cause is a defect in this repository
rather than a pending human merge.

## 3. The bounded move

`main` at `f604495d` carries a **merge-loss**, the defect class this register already records
elsewhere: PR #902 landed `solspire/platform_production_entity.py` (434 lines, a complete manager),
`tests/test_platform_production_entity.py` (524 lines, 18 nodes) and **eight adjudicated entries in
`tests/fixtures/openapi_auth_boundaries.json`** — but the router diff it actually merged was
**`2+/1-`**: the import line and a trailing newline. The eight `@router` definitions never landed.

Measured consequences on `main`:

| Surface | Measurement on `main` |
| --- | --- |
| `tests/test_platform_production_entity.py` | **18 failed** — every `POST .../productions` is `404 Not Found` |
| `tests/test_platform_adapter_conformance_ci_wiring.py` | **3 failed** — the gate neither selects nor executes the guard |
| `tests/test_openapi_*` | **2 failed** — the fixture adjudicates eight operations no live route serves |
| composed application | **415** operations; the fixture held **420**, so **8 phantom** and **3 unadjudicated** |

So the entity was a manager with no address, a guard with no gate, and a boundary inventory that
described a surface the application did not have.

| Change | Path |
| --- | --- |
| Eight `@router` definitions, two request models and the manager accessor, mirroring the Project entity exactly | `solspire/platform_workspace_router.py` (+162) |
| The schema is materialised on the platform lifespan, so the entity's table exists before the composed app serves | `solspire/platform_workspace_router.py` (+1) |
| The gate selects **and executes** the guard | `.github/workflows/platform-adapter-conformance.yml` (+6) |
| The three Organisation operations the merged queue left unadjudicated, derived from the live schema | `tests/fixtures/openapi_auth_boundaries.json` (+3) |
| The two count literals corrected `411 -> 423`, with the measurement recorded in house style | `tests/test_openapi_boundary_determinism.py`, `tests/test_openapi_security_production_contract.py` |

**Two things this move is careful not to claim.** It does **not** claim the eight routes were newly
designed: they are a restoration, and the guard, the manager and the fixture entries were already on
`main` describing them. And it does **not** silently adopt the three Organisation operations: they
were measured, asserted to be `firebase_bearer` with `security == [{"FirebaseBearer": []}]` before
being written, and the write was **additions only** — 3 added, 0 changed, 0 removed, and **0 stale**
entries remaining. Their arrival without adjudication is a real security-boundary gap that the
queue merge produced; adjudicating them is what makes the pin describe the application.

## 4. What the measurement found

| Suite | Result |
| --- | --- |
| `tests/test_platform_production_entity.py` | **18 passed** (was 18 failed) |
| `tests/test_platform_adapter_conformance_ci_wiring.py` | **22 passed** (was 3 failed) |
| `tests/test_openapi_boundary_determinism.py` + `tests/test_openapi_security_production_contract.py` | **5 passed** (was 2 failed) |
| `tests/architecture` | 1 failed, 10 passed — **pre-existing** (below) |
| `python -m py_compile api/main.py solspire/platform_workspace_router.py solspire/platform_production_entity.py` | **OK** |
| CP10 mutation boundary (`scripts/cp10_mutation_boundary_policy.py --judge`) | **PASS** |

**Four live negative controls**, each run against the real source and each reddening only the nodes
that describe the property removed. All three files restored byte-identically (`sha256sum -c` → OK):

| Control | Mutation to the real source | Result |
| --- | --- | --- |
| C1 | remove the executing step from the workflow | `test_the_gate_executes_the_universal_production_entity_guard` — **1 failed / 21 passed** |
| C2 | drop the guard from the `pull_request` filter only | 3 nodes — **3 failed / 19 passed** |
| C3 | delete the `archive` route from the router | 4 nodes — **4 failed / 14 passed** |
| C4 | delete one adjudicated fixture entry | `test_every_composed_operation_keeps_its_adjudicated_boundary` — **1 failed / 4 passed** |

## 5. Authorisation surface, measured

Derived from the live composed schema, not typed by hand:

```
GET    .../productions                              -> firebase_bearer  security=[{'FirebaseBearer': []}]
POST   .../productions                              -> firebase_bearer
GET    .../productions/{production_id}              -> firebase_bearer
PATCH  .../productions/{production_id}              -> firebase_bearer
POST   .../productions/{production_id}/suspend      -> firebase_bearer
POST   .../productions/{production_id}/resume       -> firebase_bearer
POST   .../productions/{production_id}/complete     -> firebase_bearer
POST   .../productions/{production_id}/archive      -> firebase_bearer
GET    .../organisations                            -> firebase_bearer   (newly adjudicated)
GET    .../organisations/{organisation_id}          -> firebase_bearer   (newly adjudicated)
PATCH  .../organisations/{organisation_id}          -> firebase_bearer   (newly adjudicated)
```

`test_every_production_route_refuses_an_anonymous_caller` additionally asserts `401` on all eight
over HTTP, so the boundary is measured rather than only declared.

## 6. Regression, attributed by node identity

Full suite, same environment, both trees, `-rEf --continue-on-collection-errors`:

| Tree | Result | Failing/error node set |
| --- | --- | --- |
| `main` `f604495d` | 47 failed / 6752 passed / 49 skipped / 1 error | **48 nodes**, sha256 `8d5d30a7…` |
| this branch | 24 failed / 6784 passed / 48 skipped / 1 error | **25 nodes**, sha256 `acbcf81f…` |

**Regressions: none.** `comm -13` (nodes only on the branch) is **empty**. The **23** repaired nodes
are exactly the 18 Production guard, 3 wiring and 2 boundary nodes listed in
`evidence/pulse-87/regression.txt`.

**25 nodes remain on both trees and are not attributable to this change.** Named, because a count is
not an attribution:

- `tests/architecture/test_layer_boundaries.py::test_no_layer_inversions` — `docs/programme/evidence/pulse-82/legacy-db-probe.py` (a pulse-82 **evidence artifact**) imports a layer-2 module from layer 5. Pre-existing on `main`; not touched here.
- `tests/test_platform_entity_envelope.py` (6 nodes) and
  `tests/test_arkadia_one_foundation_acceptance.py::test_every_universal_entity_carries_the_shared_envelope`
  — the **Task and Approval** entities publish no `entity_envelope`. This is a real capability
  defect, distinct from this move, and it is the strongest candidate for the next pulse.
- `tests/test_arkadia_one_foundation_acceptance.py::test_no_row_claims_progress_without_an_executable_assertion`
  — a capability row demands `test_a_documented_recovery_procedure_is_executed`, which the file does
  not define (pulse 86 recorded the same node).
- `tests/test_programme_register_structure.py` (3 nodes) — the register's current-state sections are
  out of chronological order because §0.2.1 was inserted mid-file. Pre-existing on `main`.
- `tests/test_mission_lifecycle_adapter_contract.py` (10 nodes) — needs a Node/TypeScript toolchain.
- `tests/test_ais_w2_living_gate_grove_handoff.py::test_no_firebase_persistence_in_gate`,
  `tests/test_platform_entity_envelope_ci_wiring.py::test_at_least_one_gate_both_names_and_selects_the_oracle`,
  and `ERROR tests/test_autonomy.py` (the sovereign-reserved CE-01 `weaver.autonomy` collision).

## 7. What this does not do

- **No product capability was added and no product repository was touched.** Media OS and Farm OS
  are unchanged, so §D.2/§D.3 proof item 5 ("project and production discovery") is now **provable**
  against a live surface but has **not been proven by execution** — that is the adapters' work.
- **No deployed environment was contacted.** G6's deployed leg stays unmeasured; F-2 remains open.
- **No gate was closed at programme level.** CONTRACT-01/02 remain unratified, so nothing is
  `ACCEPTED`; G5 is UNKNOWN at this head until its check-runs are read; G7–G10 stay open.
- **Four of `main`'s six red gates are untouched**: `router-composition`, `persistence-contract`,
  `register-integrity` and `Deployed revision is the pushed revision`.
- **No merge, no deployment, no data mutation, no credential change, no acceptance.**

## 8. Queue state at the end of this pulse (measured at start; merges are human-only)

| Repository | `main` | Open drafts | Note |
| --- | --- | --- | --- |
| Arkadia | `f604495d` | **0** + this branch | `main` red on six gates |
| church-media-os | `df3dd60d` | **10** (#20–#29) | `main` red; #20 green and mergeable |
| rhema-farm-os | `f8e10472` | **14** (#14–#27) | `main` red; #14 green and mergeable |

This branch touches `solspire/platform_workspace_router.py`, the same file the Production entity
already touched, and no other open head in Arkadia exists. The register append below is purely
additive at end-of-file, so it composes with any other pulse that appends there.

## 9. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
**PULSE:** 87
**SANDBOX:** fresh session; three repositories re-read from GitHub before any mutation
**DELIVERABLE:** Arkadia One (Deliverable 1) — universal entity coverage and its authorization boundary
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `f604495dded5b6c295fe565dddfdf362e1130dde`
**FINAL SHA:** this branch's head (recorded in the PR; a document cannot contain its own hash)
**BOUNDED MOVE:** restore the universal `Production` entity's eight HTTP operations, which `main`
already had a manager, an 18-node guard and eight adjudicated boundary entries for, and make the
authorization-boundary inventory describe the live composed application.
**IMPLEMENTATION:** eight `@router` definitions + two request models + the manager accessor in
`solspire/platform_workspace_router.py`, plus the production schema on the platform lifespan; the
gate's `paths` filters and executing step; three Organisation operations adjudicated from the live
schema; two count literals corrected `411 -> 423`.
**TESTS:** 18 passed (production guard); 22 passed (gate wiring); 5 passed (boundary); architecture
1 failed/10 passed (pre-existing); `py_compile` OK; CP10 PASS; four live negative controls each
reddening exactly their nodes with all files restored byte-identically.
**CI:** measured at `71475d24` after the push — **20 of 24 completed `success`**, and both gates this
move exists to repair are green: `adapter-conformance` and `security-metadata`, each of which is
**failure on `main`** at `f604495d`. Four failures, none attributable:

- `persistence-contract`, `register-integrity`, `router-composition` — **already failure on `main`**
  at `f604495d`. Named in §7 as untouched.
- `native-arkadia-golden-workflow` — `test_native_natlas_route_live_external_gradio` fails on
  `ModelUnavailable: N-ATLaS Gradio runtime error: provider emitted error event with null/empty data`
  (`1 failed, 10 deselected`). That is the **live external provider**, not the repository tree, and
  this check ran on no `main` commit, so it has no `main` baseline to be compared against. Recorded
  as not attributable rather than as a pass.
**PR:** draft, base `main`.
**EVIDENCE:** `docs/programme/evidence/pulse-87/` (`production-guard.txt`, `gate-wiring.txt`,
`boundary-inventory.txt`, `architecture.txt`, `controls.txt`, `regression.txt`).
**GATES CLOSED:** none.
**GATES OPEN:** G1/G2/G3/G4 advanced; G5 **PARTIAL** — 20/24 checks `success` at `71475d24` and both
target gates green, with three pre-existing `main` failures and one live-provider failure; G6
deployed leg unmeasured; G7, G8, G9, G10 open; CONTRACT-01/02 unratified.
**BLOCKERS:** §F rank 1 (F-2 dev-mode JWT — reserved to the owner); rank 2 (contract ratification);
rank 3 (Media and Farm `main`s red, repairs #20/#14 green and unmerged — human merge; Arkadia `main`
still red on four gates it did not repair); rank 4 (Person, Asset, Resource, Event, Deliverable
entities; the Task/Approval entity envelope).
**NEXT PULSE:** the **entity envelope** defect — six `tests/test_platform_entity_envelope.py` nodes
and `test_every_universal_entity_carries_the_shared_envelope` fail because the Task and Approval
entities publish no `entity_envelope`, which means directive D.1 item 8 ("universal entity
contracts") is claimed `PRESENT` while it is measurably absent for two live entities. It is
load-bearing for both adapters' deliverable/approval visibility proof, and it depends on nothing
reserved.
**AUTHORITY REQUIRED:** merge of #20 (Media) and #14 (Farm); ratification of CONTRACT-01/02; the F-2
dev-mode authorization decision; any deployment or commissioning act.
**STATUS:** COMPLETE for the bounded move; no gate closed, nothing merged, nothing deployed.
