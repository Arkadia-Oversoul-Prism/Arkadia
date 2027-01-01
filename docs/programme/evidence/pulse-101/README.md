# Pulse 101 evidence — the universal EVENT entity

Bounded move: bind `EVENT`, the last of the eleven universal entity types named by
directive section D.1 that had no producer.

## Why this entity, and why now

`UNIVERSAL_TYPES` names eleven types. On `main` at `08898620` six were bound
(`ORGANISATION`, `WORKSPACE`, `PROJECT`, `TASK`, `APPROVAL`, `DELIVERABLE`).
`ASSET`, `RESOURCE` and `PRODUCTION` are carried by the open entity-integration
slice and `PERSON` by its own. **`EVENT` had no producer anywhere in the queue**, so
section D.1 item 8 ("universal entity contracts") could not be satisfied and section
E item 9 ("governed cross-product visibility") had no record to make visible.

Both read-only proof lists require it before an integration can be accepted:
D.2 item 8 ("approval and deliverable visibility") and D.3 item 7 ("event and
deliverable visibility").

## What was built

| File | Change |
| --- | --- |
| `solspire/platform_event_entity.py` | new — `PlatformEvent`, `PlatformEventManager`, `ensure_schema`, `create`, `list_for_workspace`, `get`, `supersede` |
| `solspire/platform_workspace_router.py` | 4 operations + lifespan `ensure_schema` |
| `solspire/platform_entity_envelope.py` | `BOUND_TYPES` 6 → 7 |
| `tests/test_platform_event_entity.py` | new — 30 nodes |
| `tests/test_platform_entity_envelope.py` | EVENT producer added to the live oracle |
| `tests/test_arkadia_one_foundation_acceptance.py` | EVENT added to the payload set |
| `tests/fixtures/openapi_auth_boundaries.json` | 431 → 435 (derived, additions only) |
| `tests/test_platform_adapter_conformance_ci_wiring.py` | EVENT input + wiring node |
| `.github/workflows/platform-adapter-conformance.yml` | guard in both `paths` filters and an executing step |

## The boundary this entity keeps

The platform owns **identity, sequence and provenance**; the product owns **the
detail**. An event is a *reference to something that happened*, not a copy of it, so
the platform does not become a second copy of every product's operational data.

`_COLUMNS` is asserted against `PRAGMA table_info(platform_events)` by
`test_the_universal_row_carries_no_product_domain_data`, so a later change cannot
quietly start storing a payload, weight, count or amount on the universal row.

Three invariants are specific to this entity:

1. **Append-only.** No `PATCH`, `PUT` or `DELETE` operation is published for
   `/events` (`test_no_edit_or_delete_operation_is_published_for_an_event` reads the
   live route table). A correction is a *new* event and the original stays readable.
2. **A superseding event must be recorded after the event it corrects.** Otherwise a
   caller could file a correction that predates what it corrects, which would make
   the ordering of the record meaningless.
3. **An occurrence cannot be in the future** (`FUTURE_TOLERANCE_SECONDS = 300` for
   clock skew). An occurrence that has not happened is not an observation.

Every reference (project, production, deliverable) and every read is
workspace-scoped, so a foreign id is the same `404` as an absent one.

## Files in this directory

| File | Contents |
| --- | --- |
| `event-guard.txt` | `tests/test_platform_event_entity.py` — **30 passed** |
| `gate-steps.txt` | every step the adapter-conformance gate executes — **209 passed, 1 skipped** |
| `boundary-inventory.txt` | live composed schema re-derived against the pinned fixture — **435 = 435, 0 added / 0 changed / 0 removed** |
| `regression.txt` | full-suite measurement on both trees, node-set delta, and the `+35` collected attribution |
| `failing-error-nodes-main.txt` | the 13 failing/error nodes on `main` |
| `failing-error-nodes-branch.txt` | the 13 failing/error nodes on this branch — **identical set, identical sha256** |
| `control-1-step-removed.txt` | live control: removing the executing step reddens exactly the wiring node |
| `control-2-filter-omission.txt` | live control: dropping the guard from both `paths` filters reddens both selection nodes |
| `control-3-declared-without-producer.txt` | control: keeping `EVENT` in `BOUND_TYPES` without a producer reddens the envelope oracle |

## Regression

Measured in this environment, both trees, same command
(`-q -rEf --continue-on-collection-errors`):

| | `main` `08898620` | branch `1d31a623` |
| --- | --- | --- |
| outcome | 12 failed / 6864 passed / 44 skipped / 1 error | 12 failed / 6900 passed / 43 skipped / 1 error |
| collected | 6921 | 6956 (**+35**) |
| failing/error nodes | 13 | 13 |
| node-set sha256 | `40f0231e…` | `40f0231e…` |

`only-on-main = 0`, `only-on-branch = 0`. The `+35` collected is exactly the 30 new
guard nodes, the 1 new wiring node, and the 4 operations the security-contract
parametrization gains from the boundary fixture.

The `+36` passed includes one conditional skip→pass in
`tests/test_engineering_lab_test_boundary.py`, whose skip branch fires when a
container runtime is reachable in that session. That module passes **41/41 in
isolation on both trees**, so the flip is session state and not attributable to this
change. A skip→pass cannot be a regression.

## Gates

**Closed by this pulse:** G1 (architecture — the new module introduces no layer
inversion; the one architecture failure is the pre-existing pulse-82 evidence probe
owned by #914), G2 (implementation — four real operations on the composed app), G3
(security — workspace scoping, installation gating, tenant isolation and append-only
all asserted), G4 (testing — 30 new nodes plus three live negative controls).

**Not claimed:** G5 (CI — no run exists on this commit yet), G6/G7 (integration and
operational acceptance need a real Farm OS / Media OS adapter round trip), G8–G10.

Nothing here is deployed, merged or accepted.
