# Pulse 86 — `Production` was one of the eleven universal entities and the only one both adapters must discover

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 86
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — universal entity coverage
**Directive §J report:** section 9

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. `main`'s register (`docs/programme/ARK-ECOSYSTEM-001-REGISTER.md`
§12) records **pulse 46**; the live queue is at pulse 85. Every row below was re-read from GitHub.

| Claim inherited from `main`'s register (§12, pulse 46) | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `accd44b8` | `git log`, `gh api .../commits/main` | **advanced** to `3716ef77` (#862, pulse 46's own merge) |
| Arkadia open drafts = **12** | `gh pr list --state open --limit 40` | **stale** — **39** (#863–#901, pulses 47–85) |
| Media OS `main` = `df3dd60d`, open = **1** (#20) | `gh api`, `gh pr list` | SHA unchanged; open = **10** (#20–#29) |
| Farm OS `main` = `f8e10472`, open = **1** (#14) | same | SHA unchanged; open = **14** (#14–#27) |
| Both product `main`s red | `commits/<sha>/check-runs`, full 40-char SHAs | **confirmed** — Media `validate` + `Typecheck, lint, tests, build` failure; Farm `validate` + `validate-and-test` failure |
| Media #20 / Farm #14 repair their `main`s | `check-runs` at `c7b34c56` / `5aafa0ce` | **confirmed green, unmerged** — so §F rank 3 stays BLOCKED on human merge, not on engineering |
| Arkadia `main` is green | `commits/3716ef77.../check-runs` | **confirmed** — 14 `success`, `weaver_evolution` skipped, no failure |

**One correction to the inherited record, stated rather than silently applied:** `main`'s register is
**39 pulses stale**, because every pulse appends its section to an unmerged branch. The directive's
§B durable-memory requirement is therefore met only *within* the queue, not on `main`. This pulse does
not repair that: the register is appended by 40 open heads, and rewriting it is the defect this
register already carries elsewhere.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | **Security** — F-2 (dev-mode JWT verification) remains open | **No.** The dev-mode path is selected by the *absence* of `ENVIRONMENT=production`, so making it fail closed changes when authentication is enforced. That is an authorization-model change — a reserved human decision under GOV-03. Propose, do not execute. |
| 2 | Architectural dependencies — CONTRACT-01/02 ratification | No — owner authority. |
| 3 | **Broken pipelines** — Media and Farm `main` red | **No.** Repairs #20 and #14 are green and unmerged. BLOCKED on human merge. |
| 4 | **Missing universal capabilities** — directive §D.1 item 8 | **Yes, in part.** Task (#863/#864) and Organisation (#865) are claimed by open heads; `Production` is claimed by **none**. |
| 5 | Missing integration contracts | No — unratified contracts are the owner's. |
| 6 | Incomplete product workflows | Blocked by rank 3. |
| 7 | Missing acceptance tests | Media #29 and Farm #24 exist. |
| 8 | Documentation | Runbook claimed by pulse 50 (#866). |

Rank 4 was selected, and within it the entity that is load-bearing for **both** products.

## 3. The bounded move

Directive §D.1 names eleven universal entities. Measured on `main` at `3716ef77`, only **Workspace**
and **Project** had a platform identity; Task and Organisation existed only on unmerged heads.

`Production` is the one entity that **both** read-only proof lists require and **no** open head
implements: §D.2 proof item 5 (Media) and §D.3 proof item 5 (Farm) both read "Project and production
discovery", and §E item 6 requires read-only data discovery across both. Without a platform
`Production` identity, neither adapter could prove that clause against anything.

| Change | Path |
| --- | --- |
| The entity: identity, lifecycle, workspace-scoped parent reference, audit | `solspire/platform_production_entity.py` (new) |
| Eight operations on the existing platform router | `solspire/platform_workspace_router.py` (+150) |
| The guard: 18 nodes over the real router | `tests/test_platform_production_entity.py` (new) |
| Gate selection: both `paths` filters plus an executing step, and the wiring guard that enforces it | `.github/workflows/platform-adapter-conformance.yml`, `tests/test_platform_adapter_conformance_ci_wiring.py` |
| The boundary inventory: eight adjudicated entries, and the two count literals corrected to a size the fixture actually has | `tests/fixtures/openapi_auth_boundaries.json`, `tests/test_openapi_boundary_determinism.py`, `tests/test_openapi_security_production_contract.py` |

**Two invariants are specific to this entity rather than inherited from Project:**

1. **The parent project reference is workspace-scoped.** The reference is resolved by a read that
   carries the workspace predicate, so a caller cannot point a production at another tenant's project
   id, and a foreign project is the same `404 WORKSPACE_NOT_FOUND` as an absent one. A production
   cannot be created under an `ARCHIVED` project either — the work container is closed, so it fails
   closed rather than silently reopening it.
2. **Completion is a recorded fact, not a toggle.** `COMPLETED` is reachable from `ACTIVE` only (a
   suspended production must be resumed first, so a hold cannot be bypassed by completing around it)
   and `ARCHIVED` is the only exit from `COMPLETED`. History that can be edited is not provenance.

The platform owns identity and lifecycle; the product owns the output. `_COLUMNS` is asserted against
the live table, so a later change cannot quietly start storing footage, birds, fish or harvest weights
in a universal row.

## 4. What the measurement found

**18 nodes, 18 passed on first run.** That is a result about the property, not a substitute for
proving the guard can fail — so four **live negative controls** were run against the real source and
each reddened exactly its intended node, with both files restored byte-identically
(`sha256sum -c` → OK):

| Control | Mutation to the real source | Result |
| --- | --- | --- |
| C1 | drop the `workspace_id` predicate from the parent-project lookup | `test_a_production_cannot_name_a_project_from_another_workspace` — **1 failed / 17 passed** |
| C2 | allow `COMPLETED → ACTIVE` in `resume` | `test_completion_is_terminal_and_a_hold_cannot_be_bypassed` — **1 failed / 17 passed** |
| C3 | drop `require_workspace_admin` from `create` | `test_a_member_and_a_guest_read_but_cannot_create_a_production` — **1 failed / 17 passed** |
| C4 | drop `extra="forbid"` from the request model | `test_a_smuggled_scope_field_is_refused_rather_than_ignored` — **1 failed / 17 passed** |

The gate wiring was controlled the same way, because a guard no workflow executes is decoration:

| Control | Mutation to the real workflow | Result |
| --- | --- | --- |
| W-A | remove the executing step | `test_the_gate_executes_the_universal_production_entity_guard` — **1 failed / 21 passed** |
| W-B | drop the entity from the `pull_request` filter only | `test_the_gate_selects_every_input_its_guard_reads[pull_request]` + both `test_both_filters_are_identical` — **3 failed / 19 passed** |

Both files were restored byte-identically afterwards (`sha256sum -c` → OK).

## 5. Authorisation surface, measured

The eight new operations are adjudicated automatically by `api/openapi_security.install_openapi_security`,
which derives the boundary from the route's dependencies. Verified on the composed application:

```
GET    .../productions                              -> firebase_bearer security=[{'FirebaseBearer': []}]
POST   .../productions                              -> firebase_bearer
GET    .../productions/{production_id}              -> firebase_bearer
PATCH  .../productions/{production_id}              -> firebase_bearer
POST   .../productions/{production_id}/archive      -> firebase_bearer
POST   .../productions/{production_id}/complete     -> firebase_bearer
POST   .../productions/{production_id}/resume       -> firebase_bearer
POST   .../productions/{production_id}/suspend      -> firebase_bearer
```

**No operation is `unmatched_openapi_operation`.** `test_every_production_route_refuses_an_anonymous_caller`
additionally asserts `401` on all eight over HTTP, so the boundary is measured, not only declared.

## 6. Regression, attributed by node identity

| Suite | Result |
| --- | --- |
| `tests/test_platform_production_entity.py` | **18 passed** |
| `tests/test_platform_adapter_conformance_ci_wiring.py` | **22 passed** (21 on `main`; +1 is the new enforcement node) |
| `tests/architecture` | **11 passed** |
| Nine related platform suites (project entity, workspace router, error contract, idempotency, registry router, installation lifecycle, cross-product isolation, identity introspection, payload contract) | **100 passed, 1 skipped** |
| `python -m py_compile api/main.py solspire/platform_production_entity.py solspire/platform_workspace_router.py` | **OK** |
| CP10 mutation boundary (`scripts/cp10_mutation_boundary_policy.py --judge`) | **PASS** |

**One pre-existing failure was measured on both trees and is not attributable.**
`tests/test_arkadia_one_foundation_acceptance.py::test_no_row_claims_progress_without_an_executable_assertion`
fails on `main` in a stashed worktree with the same message (`Error handling, observability and
recovery: test_a_documented_recovery_procedure_is_executed is not defined here`), and this branch does
not touch that surface.

**The boundary pin was a real defect, and it is repaired here — with a correction to my own first
reading of it.** Two nodes (`test_openapi_security_production_contract.py` and
`test_openapi_boundary_determinism.py`) fail on `main` itself. My first measurement recorded this as
"`main` composes 399, the pin is 392, so the pin is 7 operations stale", and I planned to leave it
alone as adjacent debt. That reading was **half wrong**: the committed fixture
(`tests/fixtures/openapi_auth_boundaries.json`) was already at **399** entries — in sync with `main` —
and only the two *count literals* said 392. So the fixture was correct and the number that guarded it
was not, which is why the node failed on `main` with no operation added.

That makes the repair mine to complete rather than adjacent scope: the fixture must gain this change's
eight operations regardless, and a count that cannot be satisfied by any tree is not a guard.

| Step | Measured |
| --- | --- |
| fixture before | **399** entries |
| `main` composed | **399** operations — `set(live) == set(pinned)`, only `len(live) == 392` failed |
| this branch composed | **407** operations |
| delta | exactly the **8** production operations, every one `firebase_bearer` |
| unadjudicated on this branch | **0** unmatched, **0** `review_required`, **0** missing `security` |

The eight entries were added from the live composed schema (not typed by hand), each asserted to be
`firebase_bearer` with `security == [{"FirebaseBearer": []}]` before being written. Both count literals
moved 392 → 407, and the determinism module's own changelog records the step in house style —
including that 392 was already wrong at 399.

The fixture is load-bearing, not decorative: deleting a single production entry reddens
`test_every_composed_operation_keeps_its_adjudicated_boundary` with the missing operation named —
**1 failed / 3 passed** — and the file was restored to 407.


## 7. What this does not do

- **No product capability was added and no product was touched.** Media OS and Farm OS are unchanged;
  their adapters do not yet call the new routes, so §D.2/§D.3 proof item 5 remains **unproven by
  execution** — the entity they must discover now exists, and that is all this pulse establishes.
- **No deployed environment was contacted.** G6's deployed leg stays unmeasured; Firebase token
  *signature* verification (F-2) remains open and is reserved to the owner.
- **No gate was closed.** CONTRACT-01/02 remain unratified, so nothing is `ACCEPTED`; G5 is UNKNOWN at
  this head until its check-runs are read; G7, G8, G9, G10 stay open.
- **No merge, no deployment, no data mutation, no credential change, no acceptance.**

## 8. Queue state at the end of this pulse (measured)

| Repository | `main` | Open drafts | Note |
| --- | --- | --- | --- |
| Arkadia | `3716ef77` | **39** (#863–#901) + this branch | `main` green |
| church-media-os | `df3dd60d` | **10** (#20–#29) | `main` red; #20 green and mergeable |
| rhema-farm-os | `f8e10472` | **14** (#14–#27) | `main` red; #14 green and mergeable |

This branch touches `solspire/platform_workspace_router.py`, which **four open heads also touch**
(#863, #864, #865, #866). That is a real composition hazard and is stated rather than avoided: the
project-entity pattern puts entity routes in that router, and a separate router module would have had
to be mounted from `api/main.py`, which sits at exactly **2600 of its 2600-line budget**. The register
append below is purely additive so it resolves by union of appended blocks.

## 9. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
**PULSE:** 86
**SANDBOX:** fresh session; three repositories re-read before any mutation
**DELIVERABLE:** Arkadia One (Deliverable 1) — universal entity coverage
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `3716ef77bebfd3b60b75a3745cc0af6b1e96f634`
**FINAL SHA:** this branch's head (recorded in the PR; a document cannot contain its own hash)
**BOUNDED MOVE:** give the universal `Production` entity a platform identity — the one entity both
adapters' "project and production discovery" proof requires and no open head implements — with a
workspace-scoped parent reference, a non-reversible completion, and a gate that executes its guard.
**IMPLEMENTATION:** `solspire/platform_production_entity.py` (new, identity + lifecycle + audit);
eight operations on the platform router; `tests/test_platform_production_entity.py` (18 nodes); the
gate's two `paths` filters, its executing step, and the wiring guard that enforces that step; the
eight adjudicated entries in the boundary fixture plus the two count literals corrected 392 -> 407.
**TESTS:** 18 passed (guard); 22 passed (gate wiring, +1); 11 passed (architecture); 100 passed /
1 skipped (nine related platform suites); four live source controls + two live wiring controls, each
reddening exactly its node, both files restored byte-identically; CP10 PASS.
**CI:** measured at `d465863c` (the head carrying the pin repair). **21 of 22 completed
`success`** — including `security-metadata`, which was **red** at `bbc3c3f5` and is the gate the pin
repair unreddened, and `adapter-conformance`, which is the gate that executes the new guard. **One
failure: `router-composition`**, on
`test_arkadia_one_foundation_acceptance.py::test_no_row_claims_progress_without_an_executable_assertion`
— a capability row demands a node (`test_a_documented_recovery_procedure_is_executed`) that the file
does not define. That node fails on `main` in a stashed worktree too, and `router-composition` runs on
**no** `main` commit (main carries 18 check-run names, this one is not among them), so the gate is red
because the tree is red, not because this branch broke it. Not repaired: it is a different surface
from this move and is named as the next bounded candidate.
**PR:** draft, base `main`.
**EVIDENCE:** `docs/programme/evidence/pulse-86/` (`production-guard.txt`, `gate-wiring.txt`,
`architecture.txt`, `controls.txt`, `authorisation-surface.txt`, `regression.txt`).
**GATES CLOSED:** none.
**GATES OPEN:** G1/G2/G3/G4 advanced; G5 UNKNOWN at head; G6 deployed leg unmeasured; G7, G8, G9, G10
open; CONTRACT-01/02 unratified.
**BLOCKERS:** §F rank 1 (F-2 dev-mode JWT — reserved to the owner); rank 3 (Media and Farm `main`s
red, repairs #20/#14 green and unmerged — human merge); rank 2 (contract ratification); rank 4
(remaining universal entities Person, Asset, Resource, Event, Deliverable, and the machine-identity
contract).
**NEXT PULSE:** the **`Deliverable`** entity, for the same reason this pulse took `Production`: §D.2
proof item 8 and §D.3 proof item 8 both require "approval and deliverable visibility", `Approval`
already exists inside the Task entity (#863), and `Deliverable` is claimed by no open head. If the
`api/main.py` budget or the router contention has grown, take instead the last remaining pre-existing
failure — `test_arkadia_one_foundation_acceptance.py::test_no_row_claims_progress_without_an_executable_assertion`
demands a `test_a_documented_recovery_procedure_is_executed` node that the file does not define, so
either the row or the node is wrong.
**AUTHORITY REQUIRED:** merge of #20 (Media) and #14 (Farm); ratification of CONTRACT-01/02; the F-2
dev-mode authorization decision; whatever merge order the owner chooses for the 39 Arkadia drafts; any
deployment or commissioning act.
**STATUS:** COMPLETE for the bounded move; no gate closed, nothing merged, nothing deployed.
