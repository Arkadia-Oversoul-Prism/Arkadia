# Pulse 48 — the entity contracts existed six times over, and none of them shared a shape

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 48
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — universal entity contracts (directive D.1 item 8)
**Directive section J report:** section 9

---

## 1. Pulse-start re-verification

Nothing inherited was carried over as fact.

| Claim inherited from pulse 47 / the register | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `3716ef77` | `gh api repos/…/commits/main` | **confirmed** — unchanged |
| Arkadia open drafts = 1 (#863, pulse 47) | `gh pr list --state open` | **confirmed** — #863 head `4f9a4ebe`, draft, `CLEAN` |
| Media OS `main` = `df3dd60d`, #20 open | same | **confirmed** — head `c7b34c56`, draft |
| Farm OS `main` = `f8e10472`, #14 open | same | **confirmed** — head `5aafa0ce`, draft |
| `main` green at `3716ef77` | `commits/<full sha>/check-runs` | **confirmed** by pulse 47; not re-run here |

Both product `main` branches are still red and both repairs are still unmerged, so directive §F
rank 3 stays **BLOCKED on a human merge**. Ranks 1 and 2 are unchanged from pulse 47 and remain
human-blocked or unratified. That leaves the platform's own remaining capability gaps as the
highest eligible work.

## 2. Why this move, and why it was eligible

Directive §F ranks missing universal capabilities (rank 4) above missing integration contracts
(rank 5) and incomplete product workflows (rank 6). The capability matrix in
`tests/test_arkadia_one_foundation_acceptance.py` is the programme's own inventory of Deliverable-1
capabilities, and exactly one row was a **stated gap the platform could close without a contract
amendment**: `Universal entity contracts` (`PARTIAL`).

The gap was not hypothetical. Six platform entities existed and each published its own shape:

| Entity | Type discriminator | State field | Actor field |
| --- | --- | --- | --- |
| Workspace | `workspace_type` | `lifecycle` | `created_by` |
| Membership | — | `status` | `created_by` |
| Installation | — | `state` | `installed_by` (**never projected**) |
| Project | `entity_type` | `lifecycle` | `created_by` |
| Task | `entity_type` | `lifecycle` | `created_by` |
| Approval | `entity_type` | `state` | `requested_by` / `decided_by` |

A product adapter therefore had to branch on which entity it was holding before it could ask "what
type is this, what state is it in, and who made it". Directive D.1 item 8 asks for the opposite:
one universal contract, specialised extensions for product-specific operational data.

## 3. What was built

`solspire/platform_entity_envelope.py` publishes one namespaced `entity_envelope`:

```json
{"entity_envelope": {
  "version": "arkadia.entity-envelope/1.0",
  "type": "PROJECT",
  "id": "...", "workspace_id": "...",
  "lifecycle": "ACTIVE",
  "revision": 4, "revision_tracked": true,
  "provenance": {"source": "PRODUCT", "visibility": "VISIBLE",
                 "created_by": "firebase:owner",
                 "external_ref": "mrc-1", "observed_at": "..."}}}
```

Adopted in every serializer the platform publishes, **additively** — the envelope is one new key,
and every pre-existing key keeps its name and its value:

- `Workspace.to_dict` and `WorkspaceMembership.to_dict` (`solspire/organisation_workspace_manager.py`)
- `ProductInstallation.to_dict` (`solspire/platform_product_registry.py`)
- `PlatformProject.to_dict` (`solspire/platform_project_entity.py`)
- `PlatformTask.to_dict` and `PlatformTaskApproval.to_dict` (`solspire/platform_task_entity.py`)
- the personal-workspace projection in `list_my_workspaces` (`solspire/platform_workspace_router.py`)

Three design decisions are load-bearing rather than cosmetic:

1. **Unknown is not zero, and it is not one either.** An approval has no revision counter and the
   personal workspace predates one. Both publish `revision: null` with `revision_tracked: false`
   instead of a claimed revision of 1. A consumer that needs a counter can tell "untracked" from
   "revision 1".
2. **Withholding is a rule, not a convention.** An installation does not tell ordinary members who
   installed it - the payload never carried `installed_by`. The envelope states
   `visibility: "WITHHELD"` with `created_by: null`, and `violations()` **rejects** the combination
   of `WITHHELD` and an actor, so a producer that decides to withhold and then leaks the value fails
   its own contract.
3. **The platform does not invent ownership.** `provenance.source` is `PRODUCT` only when the record
   declares a `source_product`; otherwise `PLATFORM`. No entity is labelled product-owned because a
   product happens to be installed.

## 4. Tests

Commands and observed results. Every number is a measurement from this sandbox, not an estimate.

| Command | Result |
| --- | --- |
| `python3 -m pytest tests/test_platform_entity_envelope.py -q` | **36 passed** |
| `python3 -m pytest tests/test_platform_entity_envelope_ci_wiring.py -q` | **9 passed** |
| `python3 -m pytest tests/test_arkadia_one_foundation_acceptance.py -q` | **85 passed** (84 + 1 new evidence node) |
| gate step set (envelope, wiring, foundation, workspace router, payload contract, route composition) | **182 passed** |
| wider platform cluster (integration proof, isolation, conformance, idempotency, error contract, identity, recovery drill) | **122 passed, 2 skipped** |
| `tests/test_openapi_boundary_determinism.py` + `tests/test_openapi_security_production_contract.py` + `tests/architecture` | **16 passed** |
| `python3 -m py_compile api/main.py` | **ok** |
| `scripts/cp10_mutation_boundary_policy.py --judge` (new paths) | **PASS** |
| full suite, `PYTHONPATH=$PWD/archive/legacy_python pytest tests/ -q -rEf --continue-on-collection-errors` | **13 failed, 6548 passed, 33 skipped, 2 xfailed, 1 error** (427 s) |
| node-set comparison vs base `4f9a4ebe`, clean trees, same environment | **12 nodes, identical** — `comm -3` empty, both digests `650b48ac…` |

Two of the thirteen full-suite failures are a **working-tree artifact, not code**:
`tests/test_d9_offline_demonstration.py` asserts a clean repository, and the run started before
this pulse's changes were committed, so it failed by construction for the run's whole duration.
Both pass on the committed tree. The remaining twelve nodes are the documented pre-existing set —
the CE-01 `weaver.autonomy` collection error (sovereign-reserved) and ten
`test_mission_lifecycle_adapter_contract` nodes that need
`web/arkadia_console/node_modules/typescript`, which is not installed here — and they are
**identical on the base commit**, measured in a detached worktree. Transcripts:
`docs/programme/evidence/pulse-48/regression.txt`.

The oracle has two independent halves, and neither implies the other:

- **The detector can fail.** Fourteen negative controls feed `violations()` the defects it exists to
  catch: a missing field, an unknown extra field, an unsupported version, a type outside the
  vocabulary, a lowercase lifecycle, a tracked revision that is zero/negative/string/boolean, an
  untracked revision that claims a number, a `VISIBLE` provenance with no actor, a **`WITHHELD`
  provenance that still carries an actor**, an unknown source, an unknown visibility, and a
  provenance shape change.
- **The live payloads conform.** The producers are driven through the real router against real
  stores; each payload is judged by the same `violations()` a consumer would use; the declared
  `BOUND_TYPES` is compared against the types the payloads **emit** (read from the payload, not from
  the test's own label), in both directions; and each producer's published key set is pinned to its
  exact pre-envelope set, so a rename is a failure here rather than a broken adapter later.

## 5. Negative controls (live, on the real files)

Each control plants a defect in the working tree, runs the suites, and restores the file; the
restored blob is verified by `sha256sum` against a pre-control snapshot. Outputs are stored verbatim
in `docs/programme/evidence/pulse-48/`.

| Control | Planted defect | Nodes that reddened |
| --- | --- | --- |
| `control-01-no-envelope-on-project.txt` | `PlatformProject.to_dict` reverted to its pre-envelope dict | **8** (both `project.*` live conformance nodes, product-provenance, untracked-revision, bound-types, version, identity, foundation evidence) |
| `control-02-withheld-provenance-leak.txt` | installation publishes `created_by=self.installed_by` while claiming `WITHHELD` | **3** (installation conformance, the withholding rule, foundation evidence) |
| `control-03-matrix-gap-detector.txt` | `BOUND_TYPES = UNIVERSAL_TYPES` (claim the gap closed) | **4** (`test_declared_gaps_are_still_real[Universal entity contracts]`, foundation evidence, bound-types, unbound-names) |
| `control-04-gate-step-removed.txt` | the gate's envelope step deleted, filters kept | **1** (`test_at_least_one_gate_both_names_and_selects_the_oracle`) |
| `control-05-gate-filter-narrowed.txt` | the step kept, both `paths` filters narrowed | **2** (`test_at_least_one_gate_both_names_and_selects_the_oracle`, `test_every_naming_workflow_also_selects_the_oracle[solspire-route-composition.yml]`) |

Control 1 was **re-run after the first pass**: the first cut of
`test_the_declared_bound_types_are_exactly_the_ones_a_producer_emits` read the type from the test's
own fixture label, so it agreed with a label instead of measuring the payload and stayed green while
the project published no envelope at all. The oracle was corrected to read the emitted type, and the
control then reddened it. A guard that agrees with the fixture next to it is not a guard.

## 6. Gate wiring

`tests/test_platform_entity_envelope.py` is executed by
`.github/workflows/solspire-route-composition.yml` in a step of its own, and named in **both** the
`pull_request` and `push` path filters (12 paths each, verified symmetric). The wiring guard
`tests/test_platform_entity_envelope_ci_wiring.py` states five properties over the live corpus:

1. at least one workflow **names** the oracle in a pytest step and selects it by path — either alone
   is decoration;
2. every workflow that names it also selects it on both events;
3. the wired gate can fail (no step- or job-level `continue-on-error`, no `if: false`);
4. the gate also names and selects **this judge**, so a rewrite of the judge is judged;
5. the wired gate is dispatchable (`workflow_dispatch`), so the oracle can be run against an exact
   revision that changes nothing under `solspire/`.

The guard scopes property 2 to **named** execution, not directory-reached execution. The first cut
used the foundation guard's `executes()`, which counts `pytest tests/` as execution, and it reddened
on `provider-routing.yml` and `sg-02-fe-2-v.yml` — broad reporting surfaces that cannot path-select
every test file. That is the repository's canonical rule
(`tests/test_gate_filter_selection.py` deliberately excludes directory arguments), so the guard was
re-scoped rather than the workflows widened. A positive control
(`test_a_directory_argument_is_not_a_naming`) keeps the rule from over-reaching.

## 7. Capability matrix

The row stays **`PARTIAL`** and its evidence node changed from the pulse-46
`test_a_project_is_created_and_moves_through_its_own_lifecycle` to the new
`test_every_universal_entity_carries_the_shared_envelope`, which drives the real router and asserts
the envelope on all six live payloads plus the declared bound set.

Seven of the directive's entities still have no universal contract: **Organisation** (modelled today
as a workspace of class `ORGANISATION`, so it carries the `WORKSPACE` envelope and no distinct entity
of its own), **Person**, **Asset**, **Resource**, **Production**, **Event**, **Deliverable**.

The gap detector was rewritten from prose to measurement: it reads the contract module and asks how
many universal types have no producer, so the row cannot keep claiming a gap that has closed
(control 3 proves it reddens when the claim becomes false). Promoting the row to `PRESENT` would
require the seven remaining entities, not an envelope on the six that exist.

## 8. What this pulse did not do

- **No gate was closed.** A shared envelope is not an accepted contract. CONTRACT-01 and CONTRACT-02
  remain unratified, so no deliverable can be `ACCEPTED`.
- **No merge, no deployment, no acceptance.** The branch is a draft; merges are human authority.
- **No adapter change.** The envelope is additive, and `_require_enabled_installation` /
  tenant-scoping / authorization are untouched - the six live payloads are the ones the existing
  suite already drives, and their non-envelope keys are pinned to their pre-envelope values.
- **No new route.** `api/main.py` is untouched; the platform surface is unchanged in size.
- **The Task/Approval entities are still a contract amendment** awaiting owner approval (pulse 47);
  this pulse made their payloads consistent, it did not ratify them.

## 9. Directive section J report

```
PROGRAMME:   Arkadia Ecosystem Integration Programme
PULSE:       48
SANDBOX:     fresh session (this one); state re-read from GitHub before any edit
DELIVERABLE: Arkadia One (Deliverable 1) — universal entity contracts
REPOSITORY:  Arkadia-Oversoul-Prism/Arkadia
BASE SHA:    4f9a4ebe (pulse 47 head, #863) — stacked; Arkadia main = 3716ef77
FINAL SHA:   ca9d22e9 + the evidence commit that follows it (this branch's head
             is recorded on PR #864)
BOUNDED MOVE: publish one versioned entity envelope on every platform entity and
             replace the `Universal entity contracts` row's prose gap with a
             measured one
IMPLEMENTATION: solspire/platform_entity_envelope.py (new); envelope adopted in
             organisation_workspace_manager.py, platform_product_registry.py,
             platform_project_entity.py, platform_task_entity.py,
             platform_workspace_router.py; matrix row + gap detector rewritten;
             two new test files; gate step + both path filters widened
TESTS:       envelope 36 passed; wiring 9 passed; foundation 85 passed; gate step
             set 182 passed; platform cluster 122 passed/2 skipped; openapi +
             architecture 16 passed; py_compile ok; CP10 PASS
CI:          head ca9d22e9 — every check `pass`, including `router-composition`
             (the gate this pulse wired, so its new step executed in CI). Two beta
             checks failed on the first run and passed on `gh run rerun --failed`;
             that workflow has no `paths` filter and calls a live external runtime,
             and its sibling passed in the same run, so the failure is proven
             intermittent rather than reconciled.
PR:          #864, draft, stacked on #863 (base = prog/pulse-47-governed-task-execution-01)
EVIDENCE:    docs/programme/evidence/pulse-48/ (five control transcripts +
             EVIDENCE.md), docs/programme/pulses/PULSE-48.md,
             docs/programme/ARK-ECOSYSTEM-001-REGISTER.md §13
GATES CLOSED: none
GATES OPEN:  G1 (design, not ratified), G2 (implemented + tested), G3 (tested, not
             audited), G4 (unit/integration pass), G5 (green on the exact head), G6-G10
BLOCKERS:    CONTRACT-01/02 unratified; seven universal entities unbuilt; product
             main branches red pending human merges of #20/#14; Firebase
             token-signature verification BLOCKED (no service account)
NEXT PULSE:  Promote the `Organisation` entity — the one remaining universal type
             that is already modelled but has no contract of its own — behind
             /api/platform/v1/organisations, reusing the workspace of class
             ORGANISATION rather than duplicating its storage
AUTHORITY REQUIRED: merge of #863 then this branch (human); ratification of
             CONTRACT-01/02; approval of the Task/Approval contract amendment
STATUS:      PARTIAL (bounded move complete and verified; no gate closed)
```

## 10. Next eligible move

`Organisation` is the only remaining universal type that is **already modelled** — a workspace of
class `ORGANISATION` — so giving it a contract of its own is a projection over existing storage
rather than a new subsystem, and it is the first of the seven gaps in dependency order (Person,
membership-derived identity, Asset and Resource all presuppose it). It needs no ratification to
*implement*, but its shape becomes part of the contract, so the pulse that builds it should present
the shape for owner review rather than declare it accepted.
