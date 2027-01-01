# Pulse 97 — `PRODUCTION` had a live surface, two consumers and no envelope

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 97
**Sandbox:** fresh session; live `main`, the open queue and all three canonical repositories re-read before any mutation
**Deliverable:** Arkadia One (Deliverable 1) — universal entity coverage
**Directive §J report:** section 9

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. The register on `main` is stale in a way that
matters, and the queue had moved past what the newest pulse record describes.

| Claim inherited | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` | `git ls-remote origin refs/heads/main` | **`b2ad91ef`** (`Pulse 92 … (#908)`) |
| Arkadia open PRs | `gh pr list --state open` | **4** — #909, #910, #911, #912; all **draft** |
| The queue is flat | `gh pr view <n> --json baseRefName` | **it is a stack**: #909 on `main`, #910 on #909's head, #911 on #910's head; #912 is docs-only on `main` |
| Arkadia `main` is red on six checks | `commits/b2ad91ef…/check-runs` (full 40-char SHA) | **stale** — **4** failure, 13 success, 2 skipped |
| The newest register section describes the programme | `grep '^## '` on the register | **stale** — newest is §14 (pulse 87); pulses 88–96 are recorded only on the open heads |

**The four open heads are all fully green.** `commits/<head>/check-runs` returns
**zero** failures for `56d0ee87` (#909), `0d602430` (#910) and `39f87903` (#911),
so the stack is a trustworthy base rather than a chain of unverified claims.

### 1.1 `main` is red on four checks, and three of them are one PR's scope

| Check on `b2ad91ef` | Measured cause | Owner |
| --- | --- | --- |
| `security-metadata` | the boundary fixture pins the eight **Deliverable** operations while the live app serves the eight **Production** operations — the fixture is exactly inverted | **#909** |
| `router-composition` | `test_platform_entity_envelope.py` errors 24 times: `POST …/deliverables` is `404` | **#909** |
| `register-integrity` | `reconciliation_state(register) == 'silently-dropped'` — pulse 90's "§13 collision reconciliation is outstanding" sentence is **not** on `main` | **#909** (carries the sentence) |
| `Deployed revision is the pushed revision` | `MISMATCH` — production behind `main` | **nobody**: deployment authority is human (ADR-016) |

I reproduced the `register-integrity` failure locally rather than trusting the log:
`pytest tests/test_programme_register_structure.py -q` → **1 failed, 33 passed**,
and `git show 8459e835:docs/programme/ARK-ECOSYSTEM-001-REGISTER.md | grep -c
outstanding` → the only match is "human review outstanding", not the collision
sentence. So pulse 90's register edit did not land — the same "the manager merged,
the diff did not" class as pulse 87 and pulse 92.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | **Security** — F-2 (dev-mode JWT signatures unverified) | **No, and re-verified rather than inherited.** `tests/test_auth_deployment_posture.py::test_non_production_without_credentials_falls_back_to_dev_mode` **pins the fallback as intended contract**, so making it fail closed is a contract change to when authentication is enforced — an authority-model change reserved to the owner. |
| 2 | Architectural dependencies — CONTRACT-01/02 ratification | No — owner authority. |
| 3 | **Broken pipelines** — `main`'s four red checks | **No.** Three are repaired on #909; the fourth is deployment drift needing deployment authority. |
| 4 | **Missing universal capabilities** — directive §D.1 item 8 | **Yes.** `PERSON`, `ASSET`, `RESOURCE`, `PRODUCTION`, `EVENT` were unbound. `ASSET` is #910 and `RESOURCE` is #911 — claimed. `PERSON` and `EVENT` have **no surface and no consumer**. |
| 5 | Missing integration contracts | No — unratified contracts are the owner's. |
| 6 | Incomplete product workflows | Blocked by rank 3. |
| 7 | Missing acceptance tests | Product suites exist on their own branches. |
| 8 | Documentation | — |

Rank 4 was selected, and within it the one unbound entity that **has a live surface
and two consumers**: `PRODUCTION`.

## 3. The bounded move

Measured at the queue head `39f87903`, `platform_production_entity.py:123`
published `"entity_type": "PRODUCTION"` inside a plain `dict` literal and never
called `attach(...)`. Eight `@router` operations were served and both product
read-only proof lists require "project and production discovery" — so the entity
the adapters already consume was the one entity whose payload carried no envelope,
and `unbound_universal_types()` named it.

| Change | Path |
| --- | --- |
| The entity attaches its envelope, exactly as Project/Asset/Resource do | `solspire/platform_production_entity.py` |
| `PRODUCTION` is bound, so the honesty device counts it | `solspire/platform_entity_envelope.py` (`BOUND_TYPES`) |
| The producer, its conformance parametrization and its additive key pin | `tests/test_platform_entity_envelope.py` |
| The composed-platform contract observes a Production payload | `tests/test_arkadia_one_foundation_acceptance.py` |

`unbound_universal_types()` now returns **`('PERSON', 'EVENT')`** — both types with
no surface and no consumer.

**Three properties are asserted that the generic conformance check cannot carry,**
because a product adapter needs facts a shape cannot express:

1. **Provenance is a measurement, not a claim.** `source` reads `PRODUCT` only when
   the row declares a `source_product`, and `external_ref` is projected with it.
2. **The envelope tracks the row, not its creation.** `lifecycle` and `revision`
   are read from the row, so `suspend → SUSPENDED`, `resume`, `complete →
   COMPLETED` each publish the current state. A creation snapshot would still say
   `ACTIVE` after completion.
3. **Create, list and read publish the same envelope.** An adapter that reads a
   production from two surfaces must not receive two contracts.

**A fourth invariant was found by the guard rather than chosen.** The first draft
of the provenance test created a production naming `source_product:
"rhema-farm-os"` in a workspace where that product was **not installed** and got
`409 WORKSPACE_CONFLICT`. The platform gates the provenance claim on the
installation, which is stronger than the docstring implies: without it any caller
could attribute a row to a product that never wrote it. That is now asserted
explicitly (`test_a_production_cannot_claim_provenance_for_an_uninstalled_product`)
rather than worked around.

### 3.1 Two coverage gaps found in the same file, and closed

`tests/test_platform_entity_envelope.py` is the oracle that proves `BOUND_TYPES`
is a measurement. It had two hand-maintained lists that had drifted:

| Gap | Measured | Consequence |
| --- | --- | --- |
| `test_every_live_entity_carries_a_conformant_envelope` was parametrized over **9** producer names | `deliverable`, `asset` and `resource` were absent | three bound entities had their envelope **conformance** never asserted |
| `LEGACY_KEYS` held **9** of 13 producers | the four entities introduced alongside their envelopes were absent | their **additive** property was unproven |

Both lists are now complete, and each is guarded by a test that compares the list
against the fixture's own keys (`test_the_conformance_guard_covers_every_producer`,
`test_the_additive_guard_covers_every_producer`), so a producer added later cannot
escape by being left out of a literal. Adding the three omitted entities proved
them conformant — the omission was coverage, not a hidden defect.

## 4. What the measurement found

**53 passed** in the envelope oracle; **125 passed** in the composed-platform
acceptance contract; **196 passed** across the three affected suites.

A green guard is not evidence that it can fail, so **eight live controls** were run
against the real source, each reddening exactly its intended node, with every file
restored byte-identically (`sha256` compared before and after):

| Control | Mutation to the real source | Result |
| --- | --- | --- |
| C1a | `attach()` returns its payload unchanged (at its **definition**, so no entity publishes an envelope) | **25 failed** — every conformance node, both bound-type nodes, and the Production lifecycle/provenance nodes |
| C1b | the Production discriminator changed to `"PROJECT"` | **3 failed** — `…envelope[production]`, `…shared_envelope`, `…declared_bound_types…` |
| C2 | `PRODUCTION` dropped from `BOUND_TYPES` | **2 failed** — `test_the_declared_bound_types_are_exactly_the_ones_a_producer_emits`, `test_every_universal_entity_carries_the_shared_envelope` |
| C3 | provenance pinned to `"PLATFORM"` | **1 failed** — `test_a_production_reports_product_provenance_when_a_product_owns_it` |
| C4 | envelope `lifecycle` frozen at `"ACTIVE"` | **1 failed** — `test_a_production_envelope_tracks_the_row_across_a_transition` |
| C5 | `production` dropped from the conformance list | **1 failed** — `test_the_conformance_guard_covers_every_producer` |
| C6 | `production` dropped from `LEGACY_KEYS` | **1 failed** — `test_the_additive_guard_covers_every_producer` |

**One control was discarded because it proved nothing.** The first C1 replaced
`return attach(` with `return ({` — a syntax error. pytest reported `2 errors`
with an empty `FAILED` list, which is a collection failure, not a behavioural
detection. A control that breaks the interpreter cannot distinguish a working
guard from a broken tree, so it was replaced by C1a/C1b, which mutate behaviour.
The distinction matters here: `NONE` in the reddened set was the tell.

## 5. Authorisation surface

No route was added, so the OpenAPI boundary inventory is unchanged and no fixture
re-pin is required — the eight Production operations were already adjudicated
`firebase_bearer`. This is the reason the move is small: it changes what an
existing authorised payload *contains*, not what the platform exposes.

## 6. Composition hazard, stated rather than avoided

This branch is based on `#911`'s head (`39f87903`), not on `main`, and the reason
is a measurement: on `main` the shared `producers` fixture calls
`POST …/deliverables`, which is `404`, so all 24 fixture-dependent nodes **error**
before reaching any Production assertion. A base on `main` therefore cannot show
this guard green, and a guard that cannot be shown green is not evidence.

| Path | Open heads that touch it | Nature |
| --- | --- | --- |
| `solspire/platform_entity_envelope.py` | #910, #911 | **textual**, on one line: `BOUND_TYPES` is appended to by each. Union resolves it; the composed set is `… ASSET, RESOURCE, PRODUCTION`. |
| `tests/test_platform_entity_envelope.py` | #910, #911 | **textual**, the same two lists — the `producers` dict and the parametrize tuple |
| `tests/test_arkadia_one_foundation_acceptance.py` | #909, #910, #911 | **textual**, the `payloads` dict |
| `docs/programme/ARK-ECOSYSTEM-001-REGISTER.md` | #909–#912 | end-of-file appends |

The composition rule is one sentence: **the last of #910/#911/this branch to merge
must re-derive `BOUND_TYPES`, `CONFORMANCE_PRODUCERS` and `LEGACY_KEYS` from the
composed source rather than re-apply its own literal**, because the composed tree
binds nine types and each branch's literal names only its own additions. The two
coverage guards make that mandatory rather than advisory: a composed tree whose
lists disagree with its producers fails, naming the producer.

## 7. What this does not do

- **No product capability and no product was touched.** Media OS and Farm OS are
  unchanged; their adapters still do not call the platform's Production routes, so
  §D.2/§D.3 proof item 6 ("project and production discovery") remains **unproven by
  execution**. What this establishes is that the entity they must discover now
  publishes a contract they can rely on.
- **No gate was closed.** CONTRACT-01/02 remain unratified, so nothing is
  `ACCEPTED`; G6's deployed leg is unmeasured; G7, G8, G9 and G10 stay open.
- **`PERSON` and `EVENT` remain unbound** and were deliberately not invented:
  neither has a surface, a consumer, or a directive clause that requires it.
- **No merge, no deployment, no data mutation, no credential change, no acceptance.**

## 8. Queue state at the end of this pulse (measured)

| Repository | `main` | Open drafts | Note |
| --- | --- | --- | --- |
| Arkadia | `b2ad91ef` | **4** (#909–#912) + this branch | `main` red on 4 checks: 3 repaired by #909, 1 needs deployment authority |
| church-media-os | not re-measured this pulse | — | untouched |
| rhema-farm-os | not re-measured this pulse | — | untouched |

## 9. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
**PULSE:** 97
**SANDBOX:** fresh session; live `main`, the four open heads and all three repositories re-read before any mutation
**DELIVERABLE:** Arkadia One (Deliverable 1) — universal entity coverage
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `39f87903c85edbac9b7ab8987924b7c896732486` (#911's head, on the #909→#910→#911 stack)
**FINAL SHA:** this branch's head (recorded in the PR; a document cannot contain its own hash)
**BOUNDED MOVE:** bind the universal `PRODUCTION` envelope — the last unbound universal type
that has a live surface and two consuming adapters — with provenance that is a measurement,
a lifecycle that tracks the row rather than its creation, one envelope across create/list/read,
and complete coverage lists in the oracle that proves `BOUND_TYPES`.
**IMPLEMENTATION:** `platform_production_entity.py` attaches its envelope; `PRODUCTION` added to
`BOUND_TYPES`; the `production` producer, its conformance parametrization and its `LEGACY_KEYS`
pin added; the three previously-omitted entities added to both lists; two coverage guards added;
the composed-platform contract observes a `PRODUCTION` payload.
**TESTS:** 53 passed (envelope oracle), 125 passed (composed-platform contract), 196 passed across
the three affected suites; 8 live controls, each reddening exactly its node, every file restored
byte-identically; architecture **1 failed / 10 passed** (pre-existing — `docs/programme/evidence/
pulse-82/legacy-db-probe.py` is read as production code); CP10 mutation boundary **PASS**;
`py_compile` clean; `api/main.py` **2600** lines (at budget, untouched).
**CI:** not yet measured at this head — the check-runs are read after the push and recorded in the
PR body. G5 is **UNKNOWN** until then, not claimed.
**PR:** draft, base `feat/platform-resource-entity-01` (#911), continuing the linear stack.
**EVIDENCE:** `docs/programme/evidence/pulse-97/` (`controls.txt`, `regression.txt`,
`regression-node-set.txt`, `architecture.txt`, `boundary-inventory.txt`).
**GATES CLOSED:** none.
**GATES OPEN:** G1/G2/G3/G4 advanced; G5 UNKNOWN at head; G6 deployed leg unmeasured; G7, G8, G9,
G10 open; CONTRACT-01/02 unratified.
**BLOCKERS:** §F rank 1 (F-2 — a pinned contract, reserved to the owner); rank 2 (contract
ratification); rank 3 (three of `main`'s four red checks repaired on #909 and awaiting human
merges; the fourth is deployment drift); rank 4 (only `PERSON` and `EVENT` remain, and neither has
a surface or a consumer, so directive §D.1 item 8 is now **complete for every entity that exists**).
**NEXT PULSE:** the pre-existing architecture failure. `docs/programme/evidence/pulse-82/
legacy-db-probe.py` is a committed *evidence* script that the layer scanner reads as production
code, so `tests/architecture` is red on `main` for a reason unrelated to the layer model — decide
whether evidence scripts belong in the scanner's domain or in an exclusion, rather than registering
debt for a probe. It is rank 3, unclaimed by any open head, and it is the only remaining red gate
that is both attributable to engineering and not reserved.
**AUTHORITY REQUIRED:** merges of #909, #910, #911 and this branch, **in that order** (human-only
under GOV-03/GOV-04); ratification of CONTRACT-01/02; the F-2 dev-mode authorization decision;
deployment authority for the `Deployed revision is the pushed revision` drift; a decision on branch
protection / required checks for `main`, since #908 merged five red check-runs and nothing
prevented it; any commissioning act.
**STATUS:** COMPLETE for the bounded move; no gate closed, nothing merged, nothing deployed.
