# Pulse 93 — a merged entity with no address, and the gate that would have caught it

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 93
**Sandbox:** fresh session; live `main`, the open queue and the CI state re-read before any mutation
**Deliverable:** Arkadia One (Deliverable 1) — universal entity coverage, and `main` restored to a
serving state
**Directive §J report:** section 9

---

## 1. Pulse-start re-verification

| Claim inherited from pulse 92 | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `f604495d` | `git rev-parse HEAD`, `git ls-remote`, `gh api .../git/ref/heads/main` | **stale** — `main` is **`b2ad91ef`**, local tree identical |
| Open drafts #903–#907 plus the pulse-92 head | `gh api .../pulls?state=open` | **stale** — **0** open PRs; the queue was merged by a human |
| `main` red on six checks | `commits/b2ad91ef/check-runs` (full 40-char SHA) | **partly stale** — `security-metadata` and `router-composition` **failure**, most others still queued at read time |
| Pulse 92's own move landed | `pulls/908/files` | **no** — see §2 |

**Correction, stated rather than silently applied.** Pulse 92 recorded its own bounded move as
complete and green. Its *entity, guard, wiring guard and fixture entries* are on `main`. Its
**router diff is one line**, and the eight operations it describes have never been served.

## 2. What the merged pull request actually carried

`gh api repos/.../pulls/908/files` is the measurement:

| File | Additions | Deletions |
| --- | --- | --- |
| `solspire/platform_deliverable_entity.py` | 585 | 0 |
| `tests/test_platform_deliverable_entity.py` | 715 | 0 |
| `tests/test_platform_deliverable_ci_wiring.py` | 211 | 0 |
| `solspire/platform_workspace_router.py` | **1** | **0** |
| `tests/fixtures/openapi_auth_boundaries.json` | 21 | 21 |
| `solspire/platform_entity_envelope.py` | 1 | 1 |
| `tests/test_platform_entity_envelope.py` | 10 | 0 |

That single router line is `from solspire.platform_deliverable_entity import get_deliverable_manager`.
The eight `@router` definitions — the whole point of the slice — never landed. Three further files
the branch commit `53ba6d33` carries were never in the merged diff at all:
`.github/workflows/solspire-route-composition.yml`, `tests/test_openapi_boundary_determinism.py`
and `tests/test_openapi_security_production_contract.py`.

This is the defect class pulse 87 recorded for Production — **a manager with no address** — recurring
one pulse later, on the entity that replaced it.

### 2.1 The fixture was left wrong in both directions

Because the fixture *did* land while the routes did not, and because #908's base predated #903's
Production routes, `main` served **eight Production operations the fixture no longer pinned** while
**pinning eight Deliverable operations it did not serve**. Both sets were 423. The count literal
matched; the identity did not. `security-metadata` was red on `main` for exactly this.

## 3. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security — F-2 (dev-mode JWT signature verification) | **No.** Changes when authentication is enforced: an authorization-model change, reserved to the owner. |
| 2 | Architectural dependencies — CONTRACT-01/02 ratification | No — owner authority. |
| 3 | **Broken build and migration pipelines** — `security-metadata`, `router-composition` | **Yes.** Both are red on `main` because of one incomplete merge, and the repair is loss restoration, not design. |
| 4 | Missing universal capabilities | No — `ASSET`/`RESOURCE` build on an entity family that currently serves nothing. |
| 5–8 | Contracts, workflows, acceptance tests, documentation | Blocked by rank 3 or owner authority. |

Rank 3 was selected: `main` is red, and one bounded move closes it.

## 4. The bounded move

| Change | Path |
| --- | --- |
| The eight Deliverable operations, appended to the router and composed with the Production block | `solspire/platform_workspace_router.py` (+206, and one `ensure_schema` line) |
| The gate selects **and** executes both Deliverable suites | `.github/workflows/solspire-route-composition.yml` (+2 paths on both filters, +2 steps) |
| The fixture re-derived from the **composed** live schema | `tests/fixtures/openapi_auth_boundaries.json` (8 added, 0 removed, 0 reclassified) |
| Both count literals made derived rather than restated | `tests/test_openapi_boundary_determinism.py`, `tests/test_openapi_security_production_contract.py` |
| The second envelope producer learns `DELIVERABLE` | `tests/test_arkadia_one_foundation_acceptance.py` |

### 4.1 Three decisions that were judgement, not mechanics

**The branch's workflow diff was not restored verbatim.** It was written against `f604495d`, before
#907 added the envelope oracle, the Organisation-entity step and the envelope wiring judge, and it
also moved the foundation-acceptance step off the end of the job — discarding the recorded
"broadest suite last" lesson. Applying it would have *deleted* newer wiring. The composed workflow
is `main`'s plus the Deliverable additions, with ordering untouched.

**The router was composed, not replaced.** Pulse 92's branch had replaced the Production block with
the Deliverable block because its base did not contain the former. `main` needs both, so both are
mounted and both schemas are materialised in `_platform_lifespan`.

**The count literals are now derived, because a restated count was red three times.** It read 392
against a 399-entry fixture, then 411 against 420 (the application served 415), then 423 against
431. Each time it was red on `main` for a reason unrelated to the tree it judged — it was a
hand-maintained duplicate of a number the fixture already carried. It is now `len(pinned)` on both
sides, so the pin cannot disagree with its own inventory, and the identity assertion still names any
operation served without being adjudicated.

## 5. What the measurement found

**431 operations, both families mounted** (423 + the 8 Deliverable operations). Exactly the
composition pulse 92 predicted: *"the composed tree serves both families — 431 entries, not 423."*

| Suite | Result |
| --- | --- |
| `tests/test_platform_deliverable_entity.py` | **25 passed** |
| `tests/test_platform_deliverable_ci_wiring.py` | **10 passed** |
| `tests/test_openapi_boundary_determinism.py` | **4 passed** |
| `tests/test_arkadia_one_foundation_acceptance.py` | **106 passed** |
| 13 affected suites incl. `tests/architecture` | **1 failed, 320 passed** (the failure is pre-existing) |
| CP10 mutation boundary | **PASS** |

### 5.1 Five live negative controls

Each mutation was applied to the **real** source or workflow file, the named guard was run, and the
file was restored and compared by `sha256`.

| Control | Mutation | Result |
| --- | --- | --- |
| C1 | delete every deliverable `@router` definition | `test_platform_deliverable_entity.py` — **24 failed, 1 passed** |
| C2 | delete one adjudicated Production fixture entry | **1 failed** — *"serves 431 … while the fixture pins 430"* |
| C3 | reclassify one entry to `anonymous_no_auth_guard` | **1 failed** — operation named, both boundaries printed |
| C4 | remove both deliverable executing steps | **3 failed, 7 passed** (three wiring nodes) |
| C5 | remove the suite from the `pull_request` filter only | **2 failed, 8 passed** (selection + symmetry) |

C4 is the one that matters most: the wiring guard is executed by the gate it judges, so deleting the
step reddens a judge that is still running. `tests/test_gate_filter_selection.py` cannot see that
deletion — it states *execution implies selection*, which a removed execution satisfies **vacuously**.

### 5.2 Regression, by node identity

| Tree | Result | Failing/error nodes |
| --- | --- | --- |
| `main` `b2ad91ef` (detached worktree) | 40 failed, 6805 passed, 43 skipped, 25 errors | **65**, `268cc15b…` |
| this branch | 13 failed, 6864 passed, 43 skipped, 1 error | **14**, `a3a5823b…` |

**Nodes only on the branch: 0.** Nodes fixed: **51** — the 24 deliverable-entity nodes, the wiring
node, the boundary node, the foundation-acceptance envelope node, and the **24
`test_platform_entity_envelope.py` nodes**, whose producer drives the real router and therefore 404'd
on every entity while no Deliverable route existed.

**One correction, because the register edit postdates that run.** The full-suite pass above measured
this branch *before* the register append. Section 6 below records the §13 collision, which repairs a
node that was red on `main`, so the **final** node set is **13**, not 14 — re-measured on the final
tree by running the five files that carried those 14 nodes (`12 failed, 37 passed, 1 error`, with
`test_programme_register_structure.py` at **18 passed**, was 1 failed). Attribution is unchanged.

The 13 remaining nodes are pre-existing debt: the layer-scanner evidence-probe failure, the ten
`test_mission_lifecycle_adapter_contract.py` nodes that need `node_modules/typescript`, the
Firebase-persistence node, and the CE-01 `weaver.autonomy` collection error. `tests/architecture` is
1 failed / 10 passed on **both** trees.

## 6. The register records its own collision

`tests/test_programme_register_structure.py::test_the_register_never_silently_drops_the_collision`
was red on `main` before this pulse: `reconciliation_state()` returned `silently-dropped`, because
the reassigned identifiers `13.1`/`16.1` are absent from the document and nothing said why. This
pulse records the collision explicitly in §15 rather than reconciling it — `recorded-outstanding` is
the honest state when the reassignment has not been applied, and it is what the guard asks for.

## 7. What this does not do

- **No product capability was added and no product was touched.** Media OS and Farm OS are
  unchanged. §D.2 item 8 and §D.3 item 8 ("deliverable visibility") remain **unproven by
  execution** — the routes now exist and are exercised by the platform's own guard, and that is all
  this establishes.
- **No deployed environment was contacted.** G6's deployed leg stays unmeasured; `main`'s
  `Deployed revision is the pushed revision` check reports drift, and closing it needs deployment
  authority.
- **No gate was closed.** CONTRACT-01/02 remain unratified, so nothing is `ACCEPTED`. G5 is
  verified at this head but a green run is not an acceptance. G7–G10 stay open.
- **No merge, no deployment, no data mutation, no credential change, no acceptance.**

## 8. Queue state at the end of this pulse (measured)

| Repository | `main` | Open PRs |
| --- | --- | --- |
| Arkadia | `b2ad91ef` | **0** + this branch |
| church-media-os | not re-measured this pulse | untouched |
| rhema-farm-os | not re-measured this pulse | untouched |

## 9. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
**PULSE:** 93
**SANDBOX:** fresh session; live `main`, the open queue and CI re-read before any mutation
**DELIVERABLE:** Arkadia One (Deliverable 1) — universal entity coverage; `main` returned to serving
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `b2ad91ef9370c5725337c160f785c8bfacbc10c8`
**FINAL SHA:** this branch's head (recorded in the PR; a document cannot contain its own hash)
**BOUNDED MOVE:** complete the Deliverable entity slice that PR #908 merged without a router — mount
the eight operations composed with the Production block, wire the gate that must execute their
guard, and re-derive the boundary inventory from the composed live schema instead of restating a
count.
**IMPLEMENTATION:** `solspire/platform_workspace_router.py` (+206 lines, 8 operations, both schemas
materialised); `.github/workflows/solspire-route-composition.yml` (+2 paths on each filter, +2
executing steps); `tests/fixtures/openapi_auth_boundaries.json` re-derived (8 added, 0 removed, 0
reclassified); both count literals derived from the fixture; the foundation-acceptance envelope
producer gains `DELIVERABLE` and its `lab` gains a `deliverable` helper.
**TESTS:** 25 passed (entity guard), 10 passed (wiring guard), 106 passed (foundation acceptance),
4 passed (boundary determinism), 320 passed / 1 pre-existing failure across 13 affected suites;
5 live negative controls each reddening exactly their node, every file restored byte-identically;
full suite 65 → 14 failing/error nodes with **0** nodes only on the branch, and **13** on the final
tree once the register append repaired one more (re-measured by targeted re-run); architecture
1 failed / 10 passed on both trees; CP10 **PASS**.
**CI:** **24/24 check-runs success** at `98cda1115bc0dceee462d2f8bd5b09bafcd253c2` (read by full
40-char SHA; `total_count: 24`, `group_by(conclusion) == [{n: 24, state: success}]`, no non-success
run). Both gates that were red on `main` are green here: `security-metadata` and
`router-composition`. **G5 VERIFIED at this head** — evidence `evidence/pulse-93/ci.txt`.
**PR:** draft, base `main`.
**EVIDENCE:** `docs/programme/evidence/pulse-93/` (`diagnosis.txt`, `guard.txt`, `gate-wiring.txt`,
`boundary-inventory.txt`, `controls.txt`, `regression.txt`, `regression-node-set.txt`).
**GATES CLOSED:** none.
**GATES OPEN:** G1/G2/G3/G4 advanced; **G5 VERIFIED at `98cda111`** (24/24); G6 deployed leg
unmeasured; G7–G10 open; CONTRACT-01/02 unratified.
**BLOCKERS:** §F rank 1 (F-2 dev-mode JWT — reserved to the owner); rank 3 now reduced to deployment
drift (needs deployment authority) once this merges; rank 2 (contract ratification); rank 4
(`ASSET`, `RESOURCE`, `PERSON`, `EVENT` still unbound).
**NEXT PULSE:** the **`ASSET`** entity — §D.3 proof item 6 requires "asset and resource discovery"
and neither `ASSET` nor `RESOURCE` is bound. **Before starting it, verify this branch merged and that
`main`'s `security-metadata` and `router-composition` checks are green**, because the recurring
defect here is a slice merged with its routes missing, and the cheapest time to catch it is the
pulse after.
**AUTHORITY REQUIRED:** merge of this branch (human-only under GOV-03/GOV-04); ratification of
CONTRACT-01/02; the F-2 dev-mode authorization decision; deployment authority for the deployed-vs-
pushed drift; any commissioning act.
**STATUS:** COMPLETE for the bounded move; no gate closed, nothing merged, nothing deployed.
