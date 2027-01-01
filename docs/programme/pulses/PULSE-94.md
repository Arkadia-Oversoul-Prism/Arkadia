# Pulse 94 — the `Asset` entity Farm OS's merged adapter was already asking for

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 94
**Sandbox:** fresh session; live `main`, the open queue and all three repositories re-read before any work
**Deliverable:** Arkadia One (Deliverable 1) — universal entity coverage
**Directive §J report:** section 9

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Every row was re-read from GitHub and from the live repository.

| Claim inherited | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = pulse 92's merge | `gh api .../git/ref/heads/main`, `git rev-parse HEAD` | **`b2ad91ef`**, local tree identical to live `main` |
| Arkadia open drafts | `gh api .../pulls?state=open` | **1** — #909 (pulse 93), draft |
| Media OS `main` = `df3dd60d`, Farm OS `main` = `f8e10472` (§14) | `gh api repos/...` | **stale**: `church-media-os` `93acb10f`, `rhema-farm-os` `8c6c6ac8`, **0** open PRs on either |
| `main` is red on six checks (§14) | `commits/b2ad91ef…/check-runs` (full 40-char SHA) | **4 failure**, 12 success, 2 skipped |

The four failing checks at `b2ad91ef` are `router-composition`, `register-integrity`,
`security-metadata` and `Deployed revision is the pushed revision`.

**Independently verified the previous pulse before continuing.** PR #909 is `mergeable=true`,
`mergeable_state=clean`, and **24/24** check-runs `success` at its head `98cda111`. Reading its diff
confirms it repairs **three** of the four: it restores the eight Deliverable route definitions, adds
the eight Production entries back to the boundary fixture, and appends §15.1
("The §13 collision reconciliation is outstanding"), which is the sentence
`register-integrity` requires. So rank 3 of directive §F is **covered by an unmerged head** and the
fourth red check is deployment drift, which needs deployment authority (ADR-016).

Reproduced locally at `b2ad91ef`, which is what makes the diagnosis a measurement rather than a
reading of the log:

| Suite | `main` `b2ad91ef` |
| --- | --- |
| `test_programme_register_structure.py` | **1 failed** — `reconciliation_state() == "silently-dropped"` |
| `test_openapi_boundary_determinism.py` | **1 failed** — live serves the 8 Production ops, the fixture pins the 8 Deliverable ops |
| `test_platform_entity_envelope.py` | **24 errors** — every producer 404s on the absent Deliverable route |
| `test_arkadia_one_foundation_acceptance.py` | **1 failed** — `test_every_universal_entity_carries_the_shared_envelope` |

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security — the dev-mode JWT signature path | **No.** Changing when authentication is enforced is an authorization-model change, reserved to the owner. |
| 2 | Architectural — CONTRACT-01/02 ratification | No — owner authority. |
| 3 | Broken pipelines — the four red checks | **No.** Three are repaired on **#909** (verified above); the fourth is deployment drift needing deployment authority. Duplicating #909 would be a competing branch. |
| 4 | **Missing universal capabilities** — directive §D.1 item 8 | **Yes.** |
| 5 | Missing integration contracts | No — unratified contracts are the owner's. |
| 6 | Incomplete product workflows | Blocked by rank 3. |
| 7 | Missing acceptance tests | Exists on unmerged heads. |
| 8 | Documentation | Not this pulse. |

Rank 4 was selected. `unbound_universal_types()` on the composed tree returned
`('PERSON', 'ASSET', 'RESOURCE', 'PRODUCTION', 'EVENT')`. **`ASSET` was chosen because it already has a
merged consumer**: `rhema-farm-os`'s `src/lib/integration/arkadia/port.ts` declares `readAssets` and
`discovery.ts` projects every row as a universal `Asset`, so §D.3 proof item 6 ("asset and resource
discovery") had an adapter asking for an entity the platform never served.

`PRODUCTION` is in that unbound list even though its routes are served — recorded in §7 as an
observed gap, **not** repaired here, because one bounded move per pulse.

## 3. The bounded move

| Change | Path |
| --- | --- |
| The entity: identity, closed category, optional parent, custody, retirement, audit, envelope | `solspire/platform_asset_entity.py` (new, 597 lines) |
| Ten operations on the existing platform router | `solspire/platform_workspace_router.py` (+233) |
| The type is bound, so the envelope's honesty device counts it | `solspire/platform_entity_envelope.py` (`BOUND_TYPES`) |
| The guard: 22 nodes over the real router | `tests/test_platform_asset_entity.py` (new) |
| The envelope producer, so `BOUND_TYPES` stays a measurement | `tests/test_platform_entity_envelope.py` |
| The foundation sweep, so the new operations join the anonymity proof | `tests/test_arkadia_one_foundation_acceptance.py` |
| Gate selection **and** execution, plus the judge generalised to both suites | `.github/workflows/solspire-route-composition.yml`, `tests/test_platform_deliverable_ci_wiring.py` |
| The boundary inventory: 10 additions, 0 removals, 0 reclassifications | `tests/fixtures/openapi_auth_boundaries.json` |

**Four invariants are specific to this entity rather than copied from Deliverable:**

1. **Custody is a membership question, not a free-text field.** A custodian must hold an *active*
   membership of the same workspace. A subject reference from another tenant is refused, so an
   assignment cannot become a cross-tenant reference a product later resolves. The refusal is a
   **409**, not the **404** concealment the read paths use: the caller is authorized, the assignment
   is not. This is the only check here that makes the entity's authorization more than a role test.
2. **Retirement states a reason, and the reason is the record.** Taking a machine, a facility or a
   herd out of service is an operational decision, so `RETIRED` requires a stated reason that lands in
   the audit trail. A restore **clears** the stamp, so a later retirement has to earn its own reason
   rather than inherit the withdrawn one.
3. **`ARCHIVED` is terminal.** Every other state has an exit; archive does not. A row that can be
   edited back out of archive is a deletion that keeps its references.
4. **The parent project is optional, and that is the difference from a Deliverable.** A media library
   is organised by project; a farm's land, pens and machinery are organised by division and belong to
   the workspace itself. When a project *is* named it must resolve inside the workspace (a foreign
   project is the same 404 as an absent one) and an archived project takes no new assets.

The category is a **closed** vocabulary (`LAND`, `FACILITY`, `EQUIPMENT`, `VEHICLE`, `ANIMAL`,
`MEDIA`, `DIGITAL`, `OTHER`) because an adapter has to classify what it discovers and a product cannot
project a category the platform does not publish. `OTHER` is an honest value: an asset whose category
the caller cannot state is classified as unknown rather than guessed into a domain. The *thing* - its
plate number, acreage, lens mount, pen count - stays with the product, and `_COLUMNS` is asserted
against the live table so a later change cannot quietly start storing it.

**Two lessons from the immediately preceding pulses were applied rather than repeated.** Pulse 87
merged a `Production` manager with no address and pulse 92 merged a `Deliverable` manager with no
address; in both, the router diff that merged was the import line alone. Here the routes were
verified by enumerating the **live route table** (10 asset paths present) before anything else was
claimed, and the gate executes the guard so the same loss cannot recur silently.

## 4. What the measurement found

**22 nodes, 22 passed.** That is a result about the property, not a substitute for proving the guard
can fail, so **six live negative controls** were run against the real source and each reddened exactly
its intended node, with the file restored byte-identically (`sha256` compared before and after):

| Control | Mutation to the real source | Result |
| --- | --- | --- |
| C1 | drop the `workspace_id` predicate from the parent-project lookup | `test_a_foreign_project_is_concealed_rather_than_refused` — **1 failed** |
| C2 | return instead of refusing a custodian with no active membership | `test_a_custodian_must_be_an_active_member_of_this_workspace` — **1 failed** |
| C3 | let an `ARCHIVED` asset keep accepting verbs | `test_archive_is_terminal_and_refuses_every_verb` — **1 failed** |
| C4 | keep the retirement stamp through a restore | `test_restoring_clears_the_retirement_stamp_so_the_next_one_earns_its_own` — **1 failed** |
| C5 | stop requiring a stated retirement reason | `test_retirement_requires_a_reason_and_the_reason_is_audited` — **1 failed** |
| C6 | accept an `external_ref` with no `source_product` | `test_an_external_reference_without_a_product_is_refused` — **1 failed** |

### 4.1 The gate wiring, proved on the real workflow

The wiring judge already existed for the Deliverable suite. Rather than copy it, it was **generalised
over the set of entity suites** (`SUITES`), so a third entity guard added later is judged by the same
detector instead of needing a fourth module. Three controls against the **real** workflow file:

| Control | Mutation to the real workflow | Result |
| --- | --- | --- |
| W-A | remove the executing `Universal Asset entity` step | **REDDENED** |
| W-B | drop the suite from the `pull_request` filter only | **REDDENED** |
| W-C | add `continue-on-error: true` to the executing step | **REDDENED** |

W-C is the one worth keeping: an exempted step cannot redden the run, so it is not an execution, and
the detector reads the exemption rather than only the `run:` string.

## 5. Authorisation surface, measured

The ten operations are adjudicated automatically by `api.openapi_security.install_openapi_security`,
which derives the boundary from each route's dependencies: every one is `firebase_bearer` with
`security == [{"FirebaseBearer": []}]`. `test_every_asset_route_refuses_an_anonymous_caller` asserts
**401** on all ten over HTTP, and
`test_arkadia_one_foundation_acceptance.py::test_every_published_route_refuses_an_anonymous_caller`
is parametrized over the **live** platform route table, so the same property is proved a second time
by a module this pulse did not write — collection there moved **106 → 116 (+10)**, exactly the ten new
operations.

The boundary fixture was re-derived from the composed live schema, not hand-edited: **431 → 441**,
**10 added, 0 removed, 0 reclassified**, fixture diff **80 insertions / 0 deletions**. Both count
literals in the two boundary suites are already derived from `len(pinned)`, so neither had to be
edited — the pulse-92 repair that made them derived is what kept this step to one file.

## 6. Composition, stated rather than avoided

**This branch is stacked on #909** (`fix/platform-deliverable-routes-restore-01`, head `98cda111`),
deliberately:

* the boundary fixture is the crux. On `main` the fixture pins eight Deliverable operations the
  application does not serve and omits eight Production operations it does. Deriving my fixture from
  `main`'s schema would have **removed** the Deliverable entries that #909 restores and added the
  Production entries #909 also adds — a diff that reverts another pulse's work and forces a
  re-derivation on whichever merges second. Deriving it from #909's tree makes my diff purely
  additive: ten Asset entries and nothing else.
* the Deliverable entity's 24 envelope errors are gone at this base, so a failure in my measurement
  cannot be confused with the base's defect.

**Merge order is the human sovereign's**, and the honest recommendation is **#909 first, then this**.
If this branch were merged first, #909's fixture diff would conflict on the Production entries; it
would need a re-derivation rather than a re-apply.

## 7. What this does not do

- **No product capability was added and no product was touched.** Media OS and Farm OS are unchanged.
  `ASSET` now exists and is discoverable, but §D.3 proof item 6 requires the *adapter* to discover it:
  no Farm OS adapter call has been exercised against a live platform, so the proof item stays
  **unproven by execution**. An entity is not an integration.
- **`PRODUCTION` is served but unbound.** It has routes and no `entity_envelope` producer, so
  `BOUND_TYPES` correctly omits it and directive §D.1 item 8 remains incomplete for `PERSON`,
  `RESOURCE`, `PRODUCTION` and `EVENT`. Recorded, not repaired: one bounded move per pulse.
- **No deployed environment was contacted.** G6's deployed leg stays unmeasured, and the
  `Deployed revision is the pushed revision` check on `main` reports **MISMATCH** — deployment drift,
  which needs deployment authority.
- **No gate was closed.** CONTRACT-01/02 remain unratified, so nothing is `ACCEPTED`; G5 is UNKNOWN at
  this head until its check-runs are read; G7, G8, G9 and G10 stay open.
- **No merge, no deployment, no data mutation, no credential change, no acceptance.**

## 8. Queue state at the end of this pulse (measured)

| Repository | `main` | Open PRs | Note |
| --- | --- | --- | --- |
| Arkadia | `b2ad91ef` | **1** (#909, draft, 24/24 green) + this branch | `main` red on 4 checks: 3 covered by #909, 1 needs deployment authority |
| church-media-os | `93acb10f` | **0** | advanced past §14's `df3dd60d`; not touched this pulse |
| rhema-farm-os | `8c6c6ac8` | **0** | advanced past §14's `f8e10472`; not touched this pulse |

## 9. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
**PULSE:** 94
**SANDBOX:** fresh session; live `main`, the open queue and all three repositories re-read before any mutation
**DELIVERABLE:** Arkadia One (Deliverable 1) — universal entity coverage
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `98cda1115bc0dceee462d2f8bd5b09bafcd253c2` (PR #909 head; `main` is `b2ad91ef9370c5725337c160f785c8bfacbc10c8`)
**FINAL SHA:** this branch's head (recorded in the PR; a document cannot contain its own hash)
**BOUNDED MOVE:** bind the universal `Asset` entity — the unbound entity with a **merged** consumer,
required by directive §D.1 item 8 and by §D.3 proof item 6 ("asset and resource discovery") — with an
optional workspace-scoped parent, custody as a membership question, a retirement that states its
reason and a restore that clears it, an `ARCHIVED` state no verb leaves, and a gate that both selects
and executes its guard.
**IMPLEMENTATION:** `solspire/platform_asset_entity.py` (new); ten operations on the platform router;
`BOUND_TYPES` gains `ASSET`; `tests/test_platform_asset_entity.py` (22 nodes); the envelope producer in
`tests/test_platform_entity_envelope.py`; the foundation sweep extended; the wiring judge generalised
over both entity suites; the gate's two filters and its executing step; the boundary fixture
re-derived (10 additions, 0 removals, 0 reclassifications).
**TESTS:** 22 passed (entity guard); 13 passed (wiring judge); 618 passed across 12 affected suites;
6 live source controls + 3 live workflow controls, each reddening exactly its node, every file restored
byte-identically; full suite **12 failed / 6900 passed / 43 skipped / 1 error**, failing/error node set
**identical** to the base (13 nodes, `sha256` `6746ccb194f92511…`).
**CI:** not yet measured at this head — the check-runs are read after the push and recorded in the PR
body. G5 is **UNKNOWN** until then, not claimed.
**PR:** draft, base `fix/platform-deliverable-routes-restore-01` (stacked on #909).
**EVIDENCE:** `docs/programme/evidence/pulse-94/` (`guard.txt`, `gate-wiring.txt`, `controls.txt`,
`boundary-inventory.txt`, `regression.txt`, `regression-base.txt`).
**GATES CLOSED:** none.
**GATES OPEN:** G1/G2/G3/G4 advanced; G5 UNKNOWN at head; G6 deployed leg unmeasured; G7, G8, G9, G10
open; CONTRACT-01/02 unratified.
**BLOCKERS:** §F rank 1 (dev-mode JWT — reserved to the owner); rank 3 (three red checks repaired on
#909 and awaiting a human merge; the fourth needs deployment authority); rank 2 (contract
ratification); rank 4 (remaining unbound entities `PERSON`, `RESOURCE`, `EVENT`, and `PRODUCTION`,
which is served but publishes no envelope).
**NEXT PULSE:** `RESOURCE` — the other half of §D.3 proof item 6, and the entity that distinguishes
*schedulable capacity* (a person's hours, a machine's booking window) from *a thing the workspace owns*.
`ASSET` deliberately does not carry capacity, so the pair is not a duplicate. The alternative, if
router contention has grown, is the `PRODUCTION` envelope: it is served, unbound, and one producer
plus its guard would close the last served-but-unenveloped entity.
**AUTHORITY REQUIRED:** merges of #909 and of this branch (human-only under GOV-03/GOV-04);
ratification of CONTRACT-01/02; the dev-mode authorization decision; deployment authority for the
`Deployed revision is the pushed revision` drift; any commissioning act.
**STATUS:** COMPLETE for the bounded move; no gate closed, nothing merged, nothing deployed.

---

## 10. CI at the pushed head — measured, then recorded

The §J report above was written **before** the push and states G5 as `UNKNOWN`, which was correct at
that moment. It was re-read at the exact full 40-character head SHA
`d127af5d5d9617a905c0d9f50d6f70b14a5f2150` (an abbreviated SHA makes this query return
`total_count: 0` silently, which reads as "no runs" rather than "wrong query"):

| Check | Result |
| --- | --- |
| **all check-runs** | **23 `success`, 0 failure, 0 pending** |
| `router-composition` | **success** — the gate this pulse extends executes the new guard |
| `register-integrity` | **success** — §16 satisfies the outstanding-collision requirement |
| `security-metadata` | **success** — the 10 new operations are classified |
| `trigger-coverage`, `boundary`, `boot-syntax`, `baseline-fingerprint` | **success** |
| PR state | `mergeable: MERGEABLE`, `mergeStateStatus: CLEAN`, `isDraft: true` |

**G5 is therefore measured at this head, and no gate is closed by it.** A green run is evidence about
one tree; it is not production readiness, not acceptance, and not commissioning. The draft state is
deliberate: OpenHands does not inherit the sovereign's merge authority, and marking a PR ready because
an agent finished its turn is prohibited.
