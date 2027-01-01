# Pulse 92 — `Deliverable` was the one universal entity both product proof lists require

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 92
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — universal entity coverage
**Directive §J report:** section 9

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Every row below was re-read from GitHub and from the live
repository, not from a previous checkpoint.

| Claim inherited | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = the pulse-86 merge | `git rev-parse HEAD`, `gh api .../git/ref/heads/main` | **`f604495d`**, local tree identical to live `main` |
| Arkadia open drafts | `gh api .../pulls?state=open` | **5** — #903 (pulse 87), #904 (88), #905 (89), #906 (90), #907 (91); **all draft** |
| Media OS `main` = `df3dd60d`, Farm OS `main` = `f8e10472` | `gh api repos/.../<repo>` | repositories present; **not touched this pulse** |
| Arkadia `main` is green | `commits/f604495d/check-runs` (full 40-char SHA) | **stale** — **6 failure**, 12 success, 1 skipped |
| `Deliverable` is claimed by an open head | `pulls/<n>/files` patches grepped for `platform_deliverable` / `"DELIVERABLE"` | **no** — 0 matches in all five |

**Correction, stated rather than silently applied.** The register's newest section on `main` is
§13 (pulse 47) and the newest pulse record is `PULSE-86.md`; pulses 47–86 are recorded on `main`
only as far as 86, and 87–91 exist **only** on the five open heads. So the durable-memory
requirement of directive §B is still met only *within* the queue. This pulse appends one section
rather than rewriting anyone's measurement.

### 1.1 `main` is red on six checks, and five of them are claimed

This is the fact that decides the move, so it is recorded exactly.

| Check on `f604495d` | Failure | Owner |
| --- | --- | --- |
| `security-metadata` | `test_openapi_boundary_determinism` / `..._production_contract`: `assert len(live) == 411`, live is 415 | **PR #903** (it moves the pin and restores the 8 Production operations) |
| `adapter-conformance` | `test_the_gate_executes_the_universal_production_entity_guard` | **PR #903** |
| `persistence-contract` | `KeyError: 0` in the migration engine | **PR #904** |
| `register-integrity` | `out_of_order_pulses(...) == []` | **PR #906** |
| `router-composition` | `test_no_row_claims_progress_without_an_executable_assertion` | **PR #907** |
| `Deployed revision is the pushed revision` | `verdict: MISMATCH` — deployed `3abbafbe…`, `main` `f604495d…` | **nobody**: deployment authority is human (ADR-016) |

So rank 3 of directive §F ("broken build and migration pipelines") is **BLOCKED on human merges and
on deployment authority**, not on engineering. That is a measured state, not an assumption.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | **Security** — F-2 (dev-mode JWT signature verification) | **No.** Making the dev-mode path fail closed changes when authentication is enforced: an authorization-model change, reserved to the owner. |
| 2 | Architectural dependencies — CONTRACT-01/02 ratification | No — owner authority. |
| 3 | **Broken pipelines** — the six checks above | **No.** Five are repaired on unmerged heads; the sixth needs deployment authority. |
| 4 | **Missing universal capabilities** — directive §D.1 item 8 | **Yes.** `Deliverable` is required by both products' proof lists and claimed by no open head. |
| 5 | Missing integration contracts | No — unratified contracts are the owner's. |
| 6 | Incomplete product workflows | Blocked by rank 3. |
| 7 | Missing acceptance tests | The two product suites exist on their own branches. |
| 8 | Documentation | The adapter runbook is claimed by pulse 50 (#866). |

Rank 4 was selected, and within it the entity that **both** products must discover.

## 3. The bounded move

Directive §D.1 names eleven universal entities. Measured on `main` at `f604495d`,
`platform_entity_envelope.BOUND_TYPES` bound **five** — `ORGANISATION`, `WORKSPACE`, `PROJECT`,
`TASK`, `APPROVAL` — so `unbound_universal_types()` returned six: `PERSON`, `ASSET`, `RESOURCE`,
`PRODUCTION`, `EVENT`, `DELIVERABLE`.

`Deliverable` is the one of those that **both** read-only proof lists require: §D.2 item 8 reads
"Approval and deliverable visibility" and §D.3 item 8 reads "Event and deliverable visibility".
`Approval` already existed inside the Task entity; `Deliverable` had no platform identity, so an
artifact a product handed back existed only inside the product that held it and no adapter could
reference one.

| Change | Path |
| --- | --- |
| The entity: identity, lifecycle, parent chain, decision record, audit | `solspire/platform_deliverable_entity.py` (new) |
| Eight operations on the existing platform router | `solspire/platform_workspace_router.py` (+206) |
| The type is bound, so the envelope's own honesty device counts it | `solspire/platform_entity_envelope.py` (`BOUND_TYPES`) |
| The guard: 25 nodes over the real router | `tests/test_platform_deliverable_entity.py` (new) |
| The envelope producer, so `BOUND_TYPES` stays a measurement | `tests/test_platform_entity_envelope.py` |
| Gate selection: both `paths` filters, an executing step, and the wiring guard that enforces it | `.github/workflows/solspire-route-composition.yml`, `tests/test_platform_deliverable_ci_wiring.py` (new) |
| The boundary inventory: 11 additions, 8 removals, and both count literals made **derived** | `tests/fixtures/openapi_auth_boundaries.json`, `tests/test_openapi_boundary_determinism.py`, `tests/test_openapi_security_production_contract.py` |

**Three invariants are specific to this entity rather than inherited from Project or Production:**

1. **The parent chain is workspace-scoped *and* internally consistent.** The project reference is
   resolved with the workspace predicate, so a foreign project is the same `404` as an absent one.
   When a production is named as well, it must resolve **inside the same project** — otherwise a
   caller could file a deliverable against production *A* while naming project *B*, and the two
   references would disagree about what the artifact belongs to.
2. **Acceptance is a decision by someone other than the submitter.** `SUBMITTED` records who
   submitted and when; `ACCEPTED` records who decided and when, and the two subjects must differ. A
   platform that let a submitter accept their own deliverable would record a decision nobody took.
3. **Acceptance is not a toggle.** `ACCEPTED` is reachable from `SUBMITTED` only, and `SUPERSEDED`
   is its only exit. A rejection returns the row to `DRAFT` and **clears the submission stamp**, so
   a resubmission must earn its own decision rather than inherit the withdrawn one.

**A fourth decision was made by the guard, not by preference.** The first implementation let *any*
active member submit — and the guard's guest case failed, because `active_workspace_role` returns
`GUEST` for a guest. A guest reads a workspace; handing over an artifact is a write. `submit` now
refuses `GUEST` explicitly (`_require_contributor`), and a MEMBER may still submit: production work
is done by members, and the administrative act is the decision that follows. This is the one place
where this entity's authorization is *wider* than the Task entity's, which records that every task
mutation is ADMIN/OWNER and therefore a MEMBER cannot start their own assigned task.

The platform owns identity and lifecycle; the product owns the artifact. `_COLUMNS` is asserted
against the live table, so a later change cannot quietly start storing footage, birds, fish or
harvest weights in a universal row.

## 4. What the measurement found

**25 nodes, 25 passed.** That is a result about the property, not a substitute for proving the guard
can fail — so five **live negative controls** were run against the real source and each reddened
exactly its intended node, with every file restored byte-identically (`sha256` compared before and
after):

| Control | Mutation to the real source | Result |
| --- | --- | --- |
| C1 | drop the `workspace_id` predicate from the parent-project lookup | `test_a_deliverable_cannot_name_a_project_from_another_workspace` — **1 failed** |
| C2 | remove the separation-of-duties refusal on acceptance | `test_a_submitter_cannot_accept_their_own_deliverable` — **1 failed** |
| C3 | remove the `SUBMITTED` precondition from the decision path | `test_a_deliverable_cannot_be_decided_before_it_is_submitted` — **1 failed** |
| C4 | accept and ignore smuggled scope/decision fields | `test_a_smuggled_scope_or_decision_field_is_refused_rather_than_ignored` — **1 failed** |
| C5 | drop the project-consistency predicate on the production parent | `test_a_production_must_belong_to_the_deliverables_own_project` — **1 failed** |

### 4.1 The wiring control found a real gap, and the gap was not in the entity

The first wiring control removed the executing step from `solspire-route-composition.yml` and
expected `tests/test_gate_filter_selection.py` to redden. **It did not — 71 passed.** That guard
states *execution implies selection*, which a removed execution satisfies **vacuously**. So nothing
in the suite noticed that the entity guard had stopped running: a guard no workflow executes is
decoration, and the repository's existing detector could not see the deletion.

`tests/test_platform_deliverable_ci_wiring.py` (10 nodes) is the missing direction, and it is
executed by the gate it judges, so removing the step reddens the judge that is still running. Its
detectors are **imported** from `tests/test_solspire_route_composition_ci_wiring.py` rather than
reimplemented, so "executes" keeps meaning one thing: `pytest` as the invoked command word, against
the file or a node-id on it, in a step that is not exempted by `continue-on-error` or `if: false`.

| Control | Mutation to the real workflow | Result |
| --- | --- | --- |
| W-A | remove the executing step | `test_a_workflow_executes_the_deliverable_entity_guard` + `test_every_host_executes_the_guard_it_selects` — **2 failed / 8 passed** |
| W-B | remove the suite from the `pull_request` filter only | `test_every_host_selects_the_suite_and_the_surface_it_judges` — **2 failed / 8 passed** |

Both files were restored byte-identically afterwards.

One scope decision is recorded because it is a judgement, not a measurement: a **directory**
argument (`pytest tests/`) is deliberately *not* counted as executing this suite. It does execute it,
but a whole-suite step cannot be selected by the suite's own path and is not dispatchable against one
suite, so crediting it would let the dedicated gate be deleted unnoticed. Several whole-suite steps
here are also `continue-on-error` by design, which is a property of a non-judging surface.

## 5. Authorisation surface, measured

The eight new operations are adjudicated automatically by
`api.openapi_security.install_openapi_security`, which derives the boundary from the route's
dependencies. Every one is `firebase_bearer` with `security == [{"FirebaseBearer": []}]`, and
`test_every_deliverable_route_refuses_an_anonymous_caller` asserts `401` on all eight over HTTP.

`tests/test_arkadia_one_foundation_acceptance.py::test_every_published_route_refuses_an_anonymous_caller`
is parametrized over the **live** platform route table, so the same property is proved a second time
by a module this pulse did not write: collection moved **89 → 97 nodes (+8)**, exactly the eight new
operations, and all eight pass.

**The boundary inventory was wrong in two directions, and both were repaired.**

| Measurement | Result |
| --- | --- |
| fixture on `main` | **420** entries |
| composed application on `main` | **415** operations |
| operations served but **unadjudicated** | **3** — `GET`/`GET {id}`/`PATCH` `/api/platform/v1/organisations` |
| entries pinned but **not served** | **8** — the universal Production routes, absent on `f604495d` |
| this branch: composed application | **423** operations |
| this branch: fixture | **423** entries — additions **11**, removals **8**, reclassifications **0** |

The 8 removals are a consequence of the Production routes being absent at this base, **not** a
judgement that they should not exist: `solspire/platform_production_entity.py` and its guard are on
`main`, the router imports `get_production_manager` and mounts no route for it, and PR #903 restores
both the routes and the entries. See §6 for the reconciliation this requires.

**Both count literals are now derived.** They read `392` while the fixture held `399`, then `411`
while the fixture held `420` and the app served `415` — red on `main` twice for a reason unrelated to
the tree they judged, because each was a hand-maintained duplicate of a number the fixture already
carried. Both assertions now compare against `len(pinned)`. `test_openapi_boundary_determinism`'s own
docstring already claimed the size "is the fixture's length and is not restated here"; the code now
matches the claim. Adding an operation still fails loudly — `set(live) == set(pinned)` names the
operation served without being adjudicated — and the fixture remains load-bearing: deleting one
entry reddens `test_every_composed_operation_keeps_its_adjudicated_boundary` with it named.

## 6. Composition hazard, stated rather than avoided

This branch touches four paths that open heads also touch, and one of them is a real conflict rather
than a textual one:

| Path | Open heads that touch it | Nature |
| --- | --- | --- |
| `solspire/platform_workspace_router.py` | #903 | both append routes; additive, resolvable by union |
| `tests/fixtures/openapi_auth_boundaries.json` | #903 | **semantic**: #903 adds the 8 Production entries back, this branch removed them |
| `tests/test_openapi_boundary_determinism.py` | #903 | **semantic**: #903 sets the literal to `423`; this branch derives it |
| `docs/programme/ARK-ECOSYSTEM-001-REGISTER.md` | #903–#907 | five end-of-file appends |
| `tests/test_arkadia_one_foundation_acceptance.py` | #907 | not touched here |

**The composition rule is one sentence:** whichever of #903 and this branch merges **second** must
re-derive the boundary fixture from the composed schema rather than re-apply either side's entries,
because the composed tree serves **both** the 8 Production and the 8 Deliverable operations — 431
entries, not 423. With both count literals derived, that re-derivation is the only manual step; the
number no longer has to be guessed. This is the same "content-derived domain cannot be validated by
the branch that adds a member to it" class the register already records for the console-contract and
economic-seam gates.

## 7. What this does not do

- **No product capability was added and no product was touched.** Media OS and Farm OS are unchanged;
  their adapters do not call the new routes, so §D.2/§D.3 proof item 8 remains **unproven by
  execution** — the entity they must discover now exists, and that is all this establishes.
- **No deployed environment was contacted.** G6's deployed leg stays unmeasured. The
  `Deployed revision is the pushed revision` check on `main` reports **MISMATCH** (deployed
  `3abbafbe…` against `main` `f604495d…`); that is deployment drift, and closing it needs
  deployment authority, which is human.
- **No gate was closed.** CONTRACT-01/02 remain unratified, so nothing is `ACCEPTED`; G5 is UNKNOWN
  at this head until its check-runs are read; G7, G8, G9 and G10 stay open.
- **No merge, no deployment, no data mutation, no credential change, no acceptance.**

## 8. Queue state at the end of this pulse (measured)

| Repository | `main` | Open drafts | Note |
| --- | --- | --- | --- |
| Arkadia | `f604495d` | **5** (#903–#907) + this branch | `main` red on 6 checks; 5 claimed, 1 needs deployment authority |
| church-media-os | `df3dd60d` | not re-measured this pulse | untouched |
| rhema-farm-os | `f8e10472` | not re-measured this pulse | untouched |

## 9. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
**PULSE:** 92
**SANDBOX:** fresh session; live `main`, the open queue and all three repositories re-read before any mutation
**DELIVERABLE:** Arkadia One (Deliverable 1) — universal entity coverage
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `f604495dded5b6c295fe565dddfdf362e1130dde`
**FINAL SHA:** this branch's head (recorded in the PR; a document cannot contain its own hash)
**BOUNDED MOVE:** bind the universal `Deliverable` entity — the one entity both products' "approval
and deliverable visibility" proof item requires and no open head implements — with a workspace-scoped
and internally consistent parent chain, an acceptance that a submitter cannot issue, a completion
that is history rather than a toggle, and a gate that executes its guard.
**IMPLEMENTATION:** `solspire/platform_deliverable_entity.py` (new: identity, lifecycle, parent
chain, decision record, audit, envelope); eight operations on the platform router;
`BOUND_TYPES` gains `DELIVERABLE`; `tests/test_platform_deliverable_entity.py` (25 nodes); the
envelope producer in `tests/test_platform_entity_envelope.py`;
`tests/test_platform_deliverable_ci_wiring.py` (10 nodes) plus the gate's two filters and two steps;
the boundary fixture regenerated (11 additions, 8 removals, 0 reclassifications) and both count
literals made derived.
**TESTS:** 25 passed (entity guard); 10 passed (wiring guard); 593 passed / 1 skipped / 6 failed
across 20 affected suites, the 6 being the pre-existing Task/Approval envelope nodes; 5 live source
controls + 2 live workflow controls, each reddening exactly its node, every file restored
byte-identically; architecture 1 failed / 10 passed (pre-existing, an evidence probe script);
CP10 mutation boundary **PASS**.
**CI:** not yet measured at this head — the check-runs are read after the push and recorded in the PR
body. G5 is **UNKNOWN** until then, not claimed.
**PR:** draft, base `main`.
**EVIDENCE:** `docs/programme/evidence/pulse-92/` (`guard.txt`, `gate-wiring.txt`, `controls.txt`,
`boundary-inventory.txt`, `architecture.txt`, `regression.txt`, `regression-node-set.txt`).
**GATES CLOSED:** none.
**GATES OPEN:** G1/G2/G3/G4 advanced; G5 UNKNOWN at head; G6 deployed leg unmeasured; G7, G8, G9, G10
open; CONTRACT-01/02 unratified.
**BLOCKERS:** §F rank 1 (F-2 dev-mode JWT — reserved to the owner); rank 3 (five of `main`'s six red
checks are repaired on unmerged heads and need human merges; the sixth is deployment drift needing
deployment authority); rank 2 (contract ratification); rank 4 (remaining universal entities
`PERSON`, `ASSET`, `RESOURCE`, `EVENT`).
**NEXT PULSE:** the **`ASSET`** entity. §D.3 proof item 6 requires "asset and resource discovery",
`ASSET` and `RESOURCE` are the last two entities that clause needs, and neither is claimed by an open
head. The alternative, if router contention with #903 has grown, is the pre-existing architecture
failure: `docs/programme/evidence/pulse-82/legacy-db-probe.py` is a committed evidence probe that the
layer scanner reads as production code, so `tests/architecture` is red on `main` for a reason that has
nothing to do with the layer model — decide whether evidence scripts belong in the scanner's domain or
in an exclusion, rather than registering debt for a probe.
**AUTHORITY REQUIRED:** merges of #903–#907 and of this branch (human-only under GOV-03/GOV-04);
ratification of CONTRACT-01/02; the F-2 dev-mode authorization decision; deployment authority for the
`Deployed revision is the pushed revision` drift; any commissioning act.
**STATUS:** COMPLETE for the bounded move; no gate closed, nothing merged, nothing deployed.
