# Pulse 95 — `Resource` was the other half of a proof item that already had a consumer

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 95
**Sandbox:** fresh session; live `main`, the open queue and all three canonical repositories re-read
from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — universal entity coverage
**Directive §J report:** section 9

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Every row below was re-read from GitHub and the live repository.

| Claim inherited | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` | `gh api .../git/ref/heads/main` | **`b2ad91ef`**, identical to the local `main` tree |
| `main` is green after pulse 92 merged | `commits/b2ad91ef/check-runs` (full 40-char SHA) | **four `failure`**: `security-metadata`, `router-composition`, `register-integrity`, `Deployed revision is the pushed revision` |
| The queue | `pulls?state=open` | **2 drafts**, and they are **stacked**: **#909** (base `b2ad91ef`) → **#910** (base = #909's head `56d0ee87`) |
| #909 and #910 are green | `commits/<head>/check-runs` | **24/24 `success`** on both |
| `ASSET` is the next eligible entity | `unbound_universal_types()` on the composed tree | **no** — `ASSET` is claimed by #910; the unbound set is `PERSON`, `RESOURCE`, `PRODUCTION`, `EVENT` |

### 1.1 The recurring defect: a merged entity whose routes never landed

`main`'s `security-metadata` failure is not ambiguous, and it is the same class pulse 87 diagnosed
for `Production`:

```
only live   = POST/GET/PATCH .../productions ...        (the app serves them)
only pinned = POST/GET/PATCH .../deliverables ...       (the fixture expects them)
```

So the composed application serves the **Production** routes and mounts **no Deliverable** route,
while the fixture says the reverse. Cause, measured rather than inferred:

* `GET /pulls/908/files` → `solspire/platform_workspace_router.py` **`+1 -0`**;
* the blob at #908's final commit `ef01b5f5` contains **0** occurrences of `deliverables`;
* `ef01b5f5` is a **merge commit** (`Merge branch 'main' into feat/platform-deliverable-entity-01`),
  and its diff carries `platform_deliverable_entity.py +585`, its guard `+715`, its wiring judge
  `+211` — and the import line only from the router.

**And the checks were red when it merged.** At `ef01b5f5` five check-runs were `failure`, including
`router-composition` and `security-metadata`. Detection existed; the merge proceeded. `main` has no
branch protection at this revision, so nothing prevented it. That is a **human-authority** item
(§8), not an engineering one, and it is recorded rather than worked around.

This is the second occurrence: pulse 87 recorded `Production`'s router diff merging as `2+/1-`. A
merge commit that resolves the router to its first parent's side is a hand-resolution defect, and the
signature is identical both times. **PR #909 repairs it** (8 routes, 225 lines, all 24 checks green)
and is **unmerged**; this pulse does not duplicate that repair.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security — F-2 dev-mode JWT verification | **No.** Changing when authentication is enforced is an authorization-model change. |
| 2 | Architectural — CONTRACT-01/02 ratification | No — owner authority. |
| 3 | **Broken pipelines** — `main`'s four red checks | **No.** Three are repaired on #909 (draft); the fourth is deployment drift (`MISMATCH`, deployed `3abbafbe` vs `main` `b2ad91ef`) needing deployment authority. |
| 4 | **Missing universal capabilities** — §D.1 item 8 | **Yes.** `RESOURCE` is unbound, unclaimed by either open head, and required by a clause that already has a consumer. |
| 5 | Missing integration contracts | No — unratified contracts are the owner's. |
| 6 | Incomplete product workflows | Blocked by rank 3. |
| 7 | Missing acceptance tests | The suites exist on their own branches. |
| 8 | Documentation | The adapter runbook is claimed by pulse 50. |

Rank 4 selected, and within it the entity chosen by **measured consumer demand**, the same criterion
pulse 94 applied to `ASSET`.

## 3. The bounded move

Directive §D.1 names eleven universal entities. On the composed tree `BOUND_TYPES` bound seven
(`ORGANISATION`, `WORKSPACE`, `PROJECT`, `TASK`, `APPROVAL`, `DELIVERABLE`, `ASSET`), leaving
`PERSON`, `PRODUCTION`, `RESOURCE`, `EVENT`.

**The measurement that decided it.** Both products' adapters were read from GitHub, not remembered:

| Adapter | What it declares |
| --- | --- |
| `rhema-farm-os` `.../arkadia/port.ts` | `readProductions`, `readTasks`, `readAssets`, `readEvents`, `readDeliverables`, `readApprovals` |
| `rhema-farm-os` `.../arkadia/discovery.ts` | `divisions: { universal_entity: "Resource"; farm_record: FarmDivision }[]` |
| `rhema-farm-os` `.../arkadia/mapping.ts` | `projectDivision()` → `{ universal_entity: "Resource", farm_record: record }` |
| `church-media-os` `.../arkadia/discovery.ts` | no universal-entity projection of its own |

`RESOURCE` is therefore consumed by a **merged** adapter and is the second half of §D.3 proof item 6
("asset and resource discovery"), whose first half `ASSET` lands in #910. `PERSON` and `EVENT` have no
merged consumer; `PRODUCTION` has a full HTTP surface and **no envelope** (pulse 94 recorded this too).

| Change | Path |
| --- | --- |
| The entity: identity, category, hierarchy, ordered closure, audit | `solspire/platform_resource_entity.py` (new, 419 lines) |
| Nine operations on the existing platform router, and schema materialisation | `solspire/platform_workspace_router.py` (+230) |
| The type is bound, so the envelope's honesty device counts it | `solspire/platform_entity_envelope.py` (`BOUND_TYPES`) |
| The guard: 28 nodes over the real router | `tests/test_platform_resource_entity.py` (new, 660 lines) |
| The envelope producer, so `BOUND_TYPES` stays a measurement | `tests/test_platform_entity_envelope.py` |
| The foundation sweep, so the anonymity and envelope proofs cover the new type | `tests/test_arkadia_one_foundation_acceptance.py` |
| Gate selection and execution, via the detector #910 generalised | `.github/workflows/solspire-route-composition.yml`, `tests/test_platform_deliverable_ci_wiring.py` |
| The boundary inventory, re-derived so the diff is purely additive | `tests/fixtures/openapi_auth_boundaries.json` (441 → 450, 9 added, 0 removed, 0 reclassified) |

### 3.1 A Resource is a scope, not a thing

The design question is why this is not a renamed `Asset`. The adapter answers it in its own comment:
a division "is an operating scope inside the workspace, not a workspace of its own". So the platform
owns **identity, hierarchy and scope state**; the product owns the scope's operating content (acreage,
head count, shift pattern, the division's own code), and `_COLUMNS` is asserted against the live
`PRAGMA table_info` so a later change cannot start storing it.

Four invariants are specific to this entity and are the whole reason it exists as its own type:

1. **The hierarchy stays inside one workspace.** A foreign parent is the same `404` as an absent one,
   so the reference cannot probe for another tenant's ids.
2. **The ancestor chain must be open.** A scope may only be created — or moved — under a parent whose
   whole chain is `ACTIVE`. A suspended container that accepts new sub-scopes is the failure the
   state exists to prevent.
3. **`reparent` refuses a cycle and a depth beyond `MAX_DEPTH` (8).** Every consumer resolves a scope
   by walking its ancestors; a cycle makes that walk non-terminating. `reparent` is the one operation
   that can build one, and the walk carries a `seen` guard so a pre-existing cycle is a `409` rather
   than a hang.
4. **Closure is ordered, not a toggle.** `retire` refuses while a sub-scope is still open; `archive`
   is reachable from `RETIRED` only and refuses while a sub-scope is unarchived; `ARCHIVED` is
   terminal and refuses every verb. The hierarchy therefore closes leaves-first and an archived row
   is never the parent of a live one.

`RESOURCE_KINDS` is a closed universal vocabulary (`DIVISION`, `SITE`, `FACILITY`, `DEPARTMENT`,
`TEAM`, `POOL`, `LINE`, `OTHER`) because a consumer must be able to act on the category, and `OTHER`
is first-class so an operating scope that fits none of them is still declarable.

**Two defects were found by the guard before it was green**, and both were repaired in the source
rather than by weakening the assertion: the closed-parent refusal named no scope (an operator could
not tell which container held the chain closed — it now carries the ancestor id), and the
foreign/absent comparison was made over the whole body, which differs only by `request_id`.

## 4. What the measurement found

**28 nodes, 28 passed.** A result about the property is not a substitute for proving the guard can
fail, so six source controls and two workflow controls were run against the real files, each
reddening exactly its node, with every file restored byte-identically (`sha256` compared):

| Control | Mutation to the real source | Result |
| --- | --- | --- |
| C1 | concealment removed from **both** gates | `test_a_foreign_parent_is_concealed_rather_than_refused` — **RED** |
| C2 | closed parent accepted | `test_a_closed_scope_takes_no_sub_scope` — **RED** |
| C3 | cycle check removed from `reparent` | `test_reparent_refuses_a_cycle_and_names_the_reason` — **RED** |
| C4 | depth bound removed | `test_the_hierarchy_depth_is_bounded` — **RED** |
| C5 | open-children precondition removed from `retire` | `test_retiring_refuses_while_a_sub_scope_is_open` — **RED** |
| C6 | `archive` reachable from any state | `test_archive_is_reachable_only_from_retired_and_is_terminal` — **RED** |
| W-A | executing step removed from the gate | 2 nodes **RED** (2 failed / 14 passed) |
| W-B | suite dropped from the `pull_request` filter only | 2 nodes **RED** (2 failed / 14 passed) |

### 4.1 C1 needed three attempts, and the first two are the finding

Removing the workspace predicate from `_ancestry` **alone** left the node green. Removing it from
`_row` **alone** left it green. The two predicates are independent layers that mask one another —
concealment holds if either survives — so only a mutation of **both** is a discriminating control.

That is defence in depth in the source, not a weak test. But it means a one-site negative control for
this property would have looked green and proved nothing, and it is recorded here so the next pass
does not read a green control as evidence. A fourth attempt is also recorded: replacing the
`_ancestry` parameter tuple with `(current, current)` leaves the SQL predicate intact and merely makes
the lookup never match, which reads as "concealment works" for the wrong reason. A control must
remove the mechanism, not break the query.

### 4.2 The gate detector was not rewritten

`tests/test_platform_deliverable_ci_wiring.py` was generalised over a `SUITES` set by #910 for exactly
this case ("a third entity guard added later is judged by the same detector"). This pulse adds one
member to the tuple and three lines to the workflow. The judge goes **13 → 16 nodes**, and both
workflow controls above are run against the real file.

## 5. Authorisation surface, measured

All nine operations are `firebase_bearer` with `security == [{"FirebaseBearer": []}]`, derived by
`api.openapi_security.install_openapi_security` from the route's dependency rather than declared. The
guard asserts `401` on every one for an anonymous caller, and the foundation sweep parametrizes its
"no published route serves an anonymous caller" proof over the **live** route table, so the nine join
that proof without a new assertion: collection moved **97 → 106 (+9)**, exactly the new operations.

The boundary inventory is **derived, not hand-written**: read the composed schema, merge into the
fixture preserving existing entries byte for byte. An earlier attempt re-sorted sub-keys and produced
144 changed lines for 9 new operations; it was reverted and redone, and the final diff is
**72 insertions / 0 deletions** — nine entries of eight lines.

| Measurement | Result |
| --- | --- |
| fixture before | **441** |
| composed application | **450** |
| added / removed / reclassified | **9 / 0 / 0** |
| fixture after | **450** |
| router operations | 73 → **82** |
| `api/main.py` | **2600** lines, untouched (the budget) |

## 6. Composition hazard, stated rather than avoided

This branch is **stacked on #910's head `0d602430`**, deliberately, and the reasoning is the same one
pulse 94 gave: deriving the boundary fixture from `main`'s schema would remove the Deliverable and
Asset entries the two open heads add, reverting other pulses' work. Deriving it from the queue head
keeps this branch's diff purely additive.

| Path | Open heads that touch it | Nature |
| --- | --- | --- |
| `solspire/platform_workspace_router.py` | #909, #910 | additive; all three append routes |
| `tests/fixtures/openapi_auth_boundaries.json` | #909, #910 | additive **only while stacked**; a re-derivation from a different base removes entries |
| `docs/programme/ARK-ECOSYSTEM-001-REGISTER.md` | #909, #910 | end-of-file appends (§15, §16, §17) |
| `tests/test_platform_deliverable_ci_wiring.py` | #910 | same `SUITES` tuple, one member each |
| `.github/workflows/solspire-route-composition.yml` | #909, #910 | additive steps and filter entries |

**The composition rule is one sentence:** merge in queue order — **#909, then #910, then this branch** —
because each stacked branch's boundary sweep is derived from its own base. Merging out of order
requires re-deriving the fixture from the composed schema rather than re-applying any side's entries.

## 7. What this does not do

- **No product was touched.** Media OS and Farm OS are unchanged, and their adapters do not call the
  new routes, so §D.3 proof item 6 remains **unproven by execution**. The entity a Farm OS adapter
  asks for now exists and is discoverable; that is all this establishes. An entity is not an
  integration.
- **No deployed environment was contacted.** `Deployed revision is the pushed revision` reports
  `MISMATCH` on `main`, which is deployment drift and needs deployment authority.
- **No gate was closed.** CONTRACT-01/02 remain unratified, so nothing is `ACCEPTED`.
- **No merge, no deployment, no data mutation, no credential change, no acceptance.**
- `tests/architecture` carries **one pre-existing failure** (`docs/programme/evidence/pulse-82/legacy-db-probe.py`,
  a committed evidence probe the layer scanner reads as production code). It is untouched by this
  branch and is recorded, not repaired.

## 8. Queue state at the end of this pulse (measured)

| Repository | `main` | Open drafts | Note |
| --- | --- | --- | --- |
| Arkadia | `b2ad91ef` | **3** (#909 → #910 → this branch) | `main` red on 4 checks: 3 repaired on #909, 1 needs deployment authority |
| church-media-os | not re-measured this pulse | — | untouched |
| rhema-farm-os | not re-measured this pulse | — | untouched |

## 9. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
**PULSE:** 95
**SANDBOX:** fresh session; live `main`, the open queue, all three repositories and both adapters
re-read before any mutation
**DELIVERABLE:** Arkadia One (Deliverable 1) — universal entity coverage
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `0d60243019144b9234e0004d95c97a9ecfc0dde9` (PR #910's head; `main` is `b2ad91ef`)
**FINAL SHA:** this branch's head (recorded in the PR; a document cannot contain its own hash)
**BOUNDED MOVE:** bind the universal `Resource` entity — the scope entity a merged Farm OS adapter
already projects divisions into, and the second half of §D.3 proof item 6 — with a workspace-scoped
ancestor chain that must be open, a `reparent` that refuses a cycle and a bounded depth, closure
ordered leaves-first, an `ARCHIVED` state no verb leaves, and a gate that selects and executes its
guard.
**IMPLEMENTATION:** `solspire/platform_resource_entity.py` (new); nine operations on the platform
router plus lifespan schema materialisation; `BOUND_TYPES` gains `RESOURCE`;
`tests/test_platform_resource_entity.py` (28 nodes); the envelope producer and the foundation sweep
updated; the wiring judge's `SUITES` gains a member and the gate's two filters plus one step; the
boundary fixture re-derived (441 → 450, 9 added, 0 removed, 0 reclassified).
**TESTS:** 28 passed (entity guard); 16 passed (wiring judge); **276 passed / 1 skipped** across 15
platform suites; full suite **16 failed / 6935 passed / 44 skipped / 2 xfailed / 1 error**, failing
node set **17 nodes**, `sha256 2cb9e887…`, **identical** to the base `0d602430` in the same environment
(`comm -3` empty both ways) — **zero regression, attributed by node identity**; 6 live source controls
+ 2 live workflow controls, each reddening exactly its node, every file restored byte-identically
(`sha256`).
**CI:** **23/23 `completed/success`** at `e14f7f63`, including `router-composition`,
`security-metadata`, `register-integrity` and `trigger-coverage`
(`docs/programme/evidence/pulse-95/ci.txt`). The pushed head was re-read from the remote before the PR
was opened — 9 `/resources` route definitions present — because this pulse's own diagnosis is that
#908 merged an entity whose routes never landed. G5 is green **at this commit**; it is not a deployed
observation, and `Deployed revision is the pushed revision` still reports `MISMATCH`.
**PR:** draft, base #910's branch, stacked.
**EVIDENCE:** `docs/programme/evidence/pulse-95/` (`guard.txt`, `controls.txt`, `gate-wiring.txt`,
`boundary-inventory.txt`, `diagnosis.txt`, `regression.txt`, `regression-node-set.txt`, `ci.txt`).
**GATES CLOSED:** none.
**GATES OPEN:** G1/G2/G3/G4/G8 advanced; **G5 green at `e14f7f63`** (23/23) but not a deployed
observation; G6's deployed leg unmeasured; G7, G9, G10 open; CONTRACT-01/02 unratified.
**BLOCKERS:** §F rank 1 (F-2 dev-mode JWT — reserved); rank 3 (three of `main`'s four red checks are
repaired on the unmerged #909, and the fourth is deployment drift — plus the **process** finding that
#908 merged red with no branch protection); rank 2 (contract ratification); rank 4 (`PERSON`,
`EVENT` have no entity; `PRODUCTION` is served but publishes no envelope).
**NEXT PULSE:** the **`PRODUCTION` envelope**. It is the smallest remaining universal-contract gap and
the only one with a live surface: eight operations are served and `to_dict()` publishes
`entity_type: "PRODUCTION"` while never calling `attach(...)`, so §D.1 item 8 is measurably
incomplete for an entity both adapters already consume. Cheap, bounded, and it closes an
inconsistency the envelope module's own docstring claims cannot exist. `PERSON` and `EVENT` have no
consumer and no surface, so they rank below it.
**AUTHORITY REQUIRED:** merges of #909, #910 and this branch, **in that order** (human-only under
GOV-03/GOV-04); ratification of CONTRACT-01/02; the F-2 dev-mode authorization decision; deployment
authority for the `Deployed revision is the pushed revision` drift; **a decision on branch protection
/ required checks for `main`**, since #908 merged five red check-runs and nothing prevented it; any
commissioning act.
**STATUS:** COMPLETE for the bounded move; no gate closed, nothing merged, nothing deployed.
