# Pulse 101 — the last unbound universal entity, and the gate that must execute it

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 101
**Sandbox:** fresh session; all three canonical repositories, the open queue and the
CI state re-read from GitHub before any mutation
**Deliverable:** Arkadia One (Deliverable 1) — universal entity coverage
**Directive §J report:** section 9

---

## 1. Pulse-start re-verification

Measured from GitHub at the start of this pulse, not inherited:

| Repository | `main` | CI |
| --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `08898620a964f561410e5e600a8e48ca3dc6fc47` | green |
| `Arkadia-Oversoul-Prism/church-media-os` | `93acb10fec9466e01aef5335882129c1b4e31717` | green |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `8c6c6ac8bdc12fde404cd7c346ca11f01934f3ef` | **red** (`validate`, `validate-and-test`) |

Open draft pull requests against Arkadia: **#914** (pulse 98), **#915** (pulse 99),
**#916** (pulse 100). Farm OS carries **#28**, mergeable and green.

**Correction to the register, stated rather than silently applied.** The register on
`main` records pulse records through **96**. Pulses **97–100 exist only on open
branches**, and #913 was merged into the feature branch
`feat/platform-resource-entity-01`, **not** into `main`. The register's phrasing
implies otherwise. This pulse does not rewrite those entries; it records the
discrepancy here and in the register section it appends.

## 2. Move selection (directive §F)

Ranked by §F, the highest-priority blocker whose dependencies are satisfied:

| Rank | Blocker | Disposition |
| --- | --- | --- |
| 1 | Security / data-integrity | none open in the universal layer |
| 2 | Architectural dependency | **`EVENT` is the last unbound universal type** — chosen |
| 3 | Broken build / migration | Farm OS `main` is red; owned by Farm OS PR #28, not by this pulse |
| 4 | Missing universal capability | `ASSET`/`RESOURCE`/`PRODUCTION` owned by the entity-integration slice; `PERSON` by #916 |

`UNIVERSAL_TYPES` names eleven. On `main` six are bound. `ASSET`, `RESOURCE` and
`PRODUCTION` are carried by the open entity-integration slice and `PERSON` by its own.
**Nothing in the queue produced an `EVENT`**, so section D.1 item 8 could not be
satisfied, and section E item 9 had no record to make visible. Both read-only proof
lists require it: D.2 item 8 and D.3 item 7.

## 3. The bounded move

Bind `EVENT`: a manager, a durable table, four workspace-scoped operations, an
envelope binding, and a guard that a gate actually executes.

`BOUND_TYPES` 6 → 7. Composed operations **431 → 435**.

## 4. Three decisions that were judgement, not mechanics

**Recording is open to any member; superseding is administrative.** An event asserts
nothing about entitlement — it reports that something happened — whereas retiring a
record changes what the platform presents as current. `create` therefore requires an
active role and `supersede` requires an administrator. Asserted in
`test_superseding_is_administrative_while_recording_is_not`.

**An event is append-only, so there is no edit and no delete.** A record of what
happened that can be rewritten is not provenance. A correction is a *new* event and
`supersede` records the link without touching the superseded row's content. The
route table is read directly to prove no `PATCH`/`PUT`/`DELETE` is published.

**`event_type` is normalised to lower case rather than refused.** The token is a
vocabulary identifier, not free text, so `Farm.Harvest.Recorded` and
`farm.harvest.recorded` must not become two events in a filter or a cross-product
match. The first draft of the guard asserted rejection; the measurement showed
normalisation, and the assertion was corrected to match the behaviour rather than
the behaviour changed to match a guess.

## 5. What the measurement found

**Boundary inventory re-derived from the live schema**, not hand-written:
`added=4 changed=0 removed=0`, 431 → 435, and after the fixture update
`live=435 pinned=435, added=0 changed=0 removed=0`. The fixture diff is
**32 insertions, 0 deletions** — an addition, not a rewrite.

**Gate steps:** 209 passed, 1 skipped.

**Event guard:** 30 passed.

**Three live negative controls**, each run against the real file and restored
byte-identically (verified with `sha256sum -c`):

| Control | Result |
| --- | --- |
| Remove the executing step from the real workflow | 1 failed — exactly the wiring node |
| Drop the guard from both `paths` filters | 2 failed — both selection nodes |
| Keep `EVENT` in `BOUND_TYPES`, remove its producer | 1 failed — the envelope oracle |

## 6. Regression, by node identity

Same environment, same command, both trees:

| | `main` `08898620` | branch `1d31a623` |
| --- | --- | --- |
| outcome | 12 failed / 6864 passed / 44 skipped / 1 error | 12 failed / 6900 passed / 43 skipped / 1 error |
| collected | 6921 | 6956 (**+35**) |
| failing/error nodes | 13 | 13 |
| node-set sha256 | `40f0231e…` | `40f0231e…` |

**Nodes only on the branch: 0. Nodes only on `main`: 0.** The `+35` collected is
attributable exactly: 30 new guard nodes, 1 new wiring node, 4 operations the
security-contract parametrization gains from the boundary fixture.

The `+36` passed carries one conditional skip→pass in
`tests/test_engineering_lab_test_boundary.py` — its skip branch fires when a container
runtime is reachable. That module passes **41/41 in isolation on both trees**, so the
flip is session state, not this change. A skip→pass is the safe direction and cannot
be a regression.

`main`'s 13 failing/error nodes are all pre-existing and none is touched here: the
CE-01 `weaver.autonomy` collision (sovereign-reserved), the pulse-82 evidence probe
layer inversion (owned by #914), `test_no_firebase_persistence_in_gate`, and ten
`test_mission_lifecycle_adapter_contract.py` nodes that need
`web/arkadia_console/node_modules/typescript`.

`api/main.py` is **untouched** — 2600 lines, compiles.

## 7. What this does not do

- It does not claim section D.1 item 8 as closed. `EVENT` now has a producer; the
  remaining four unbound types are owned by other branches. Four of eleven are still
  unbound on `main`.
- It does not claim G5. No CI run exists on this commit yet.
- It does not claim G6 or G7. A passing entity guard is not an adapter round trip
  against a real Farm OS or Media OS instance.
- It does not merge, deploy or accept anything.

## 8. Queue state at the end of this pulse (measured)

Open draft pull requests: **#914**, **#915**, **#916**, and this pulse's branch.
`main` is unchanged at `08898620`. No merge was performed, and none is authorised to
this pulse.

## 9. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**PULSE:** 101
**SANDBOX:** fresh session — three repositories, queue and CI re-read from GitHub
**DELIVERABLE:** Arkadia One (Deliverable 1) — universal entity contracts
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `08898620a964f561410e5e600a8e48ca3dc6fc47`
**FINAL SHA:** `1d31a623` on `feat/platform-event-entity-01` (plus this record)
**BOUNDED MOVE:** bind `EVENT`, the last universal type with no producer
**IMPLEMENTATION:** `solspire/platform_event_entity.py` (new); 4 operations on
`solspire/platform_workspace_router.py`; `BOUND_TYPES` 6 → 7; guard suite; envelope
and foundation oracles extended; boundary fixture 431 → 435; gate wired in both
`paths` filters and an executing step
**TESTS:** event guard 30 passed; gate steps 209 passed / 1 skipped; boundary
inventory 435 = 435 with 0 drift; full suite measured on both trees with an identical
13-node failing/error set
**CI:** not yet run on this commit — **NOT CLAIMED**
**PR:** draft, this branch
**EVIDENCE:** `docs/programme/evidence/pulse-101/`
**GATES CLOSED:** G1, G2, G3, G4
**GATES OPEN:** G5 (no run on this commit), G6, G7, G8, G9, G10
**BLOCKERS:** Farm OS `main` is red (owned by Farm OS #28); four universal types
still unbound on `main` (owned by #915/#916 and the entity-integration slice); the
pulse register on `main` lags pulses 97–100, which exist only on open branches
**NEXT PULSE:** `ASSET`/`RESOURCE` are the next unbound universal types whose
dependencies are satisfied once the entity-integration slice lands; if it has not,
bind the remaining proof-list gap in the Farm OS adapter read path
**AUTHORITY REQUIRED:** merge of this and any preceding entity PR — human-only
**STATUS:** PARTIAL — bounded move complete and verified; merge, CI on the pushed
commit, integration proof and acceptance all remain open
