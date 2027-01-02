# Pulse 107 — the EVENT entity had one operation and its tests required four

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 107
**Deliverable:** Arkadia One (Deliverable 1) — universal entity contracts, §D.1 item 8
**Measured:** 2027-01-02, `Arkadia` `main` `c49f6e6d`, base `#928` head `fe0109a1`
**Status:** PARTIAL — implementation and tests complete; merge is human-only

---

## 1. State reconstructed before any change

The pulse began by verifying, not trusting, the previous checkpoint.

| Fact | Measurement |
| --- | --- |
| `main` | `c49f6e6d` (equal to live `origin/main`) |
| Open PRs | 4, all drafts: #924, #926, #927, #928 |
| `main` compiles | **NO** — `SyntaxError: expected 'except' or 'finally' block` at `solspire/platform_workspace_router.py:1554` |
| Syntax errors across all tracked `.py` | exactly **1** (of 956 files) |

`059d01af` (PR #917) added `record_event` with a `try:` and no `except`, so the next route
decorator landed inside the `try` body. `main` therefore did not import, and the previous
pulse's record of ~296 broken test nodes follows from that single defect.

## 2. The measurement that decided the pulse: two repairs, only one sound

Two open drafts claim to repair it. Both were measured on their own trees.

| Property | `main` `c49f6e6d` | #927 `bcd40b6b` | #928 `fe0109a1` |
| --- | --- | --- | --- |
| `py_compile` | **SyntaxError** | clean | clean |
| `import api.main` | fails | OK | OK |
| EVENT `dependant.body_params` | n/a | **`[]`** | `['body']` |
| EVENT `dependant.query_params` | n/a | **`['body']`** | `[]` |
| `_events` in module | no | **no** | yes |
| `CreateEventBody` in module | no | **no** | yes |

Reproduce on any tree:

```
python -c "
from solspire.platform_workspace_router import router
for r in router.routes:
    if getattr(r,'path','').endswith('/events'):
        print([p.name for p in r.dependant.body_params],
              [p.name for p in r.dependant.query_params])"
```

`#927` (+4/−0) restores importability and leaves the route **dead**. Because the module uses
`from __future__ import annotations`, the unresolvable `CreateEventBody` annotation is a string,
never a runtime name load: FastAPI falls back to binding `body` as a **query parameter**, so the
route publishes, compiles, imports and answers `422 {"field": "query.body"}` for every correct
caller. `_events` is separately a `NameError` at execution.

**Verdict: #928 is the sound repair. #927 is a strict subset of it and should be closed as
superseded, not merged.** This is recorded because #927 carries the smaller, more attractive diff
and nothing in its own evidence could detect the defect it leaves behind.

## 3. The bounded move

`#928` makes `record_event` execute but leaves the EVENT entity with **one** of the four
operations its own test module requires. `PlatformEventManager` already implemented
`list_for_workspace`, `get` and `supersede` — only the HTTP surface never landed — and `EVENT`
was absent from `BOUND_TYPES`.

Changed, two files, +72/−1:

- `solspire/platform_workspace_router.py` — `SupersedeEventBody` (`extra="forbid"`, so a caller
  cannot supply its own scope, lifecycle or version) and three routes:
  - `GET  …/organisation-workspaces/{workspace_id}/events` → `{"items", "contract_version"}`,
    filters `project_id`, `production_id`, `deliverable_id`
  - `GET  …/events/{event_id}` → `{"event", "contract_version"}`
  - `POST …/events/{event_id}/supersede` → `{"event", "contract_version"}`
- `solspire/platform_entity_envelope.py` — `EVENT` appended to `BOUND_TYPES`.

Each route follows its sibling entity's shape exactly (`_assets`, `_deliverables`):
`except WorkspaceError as exc: _raise(exc)` for the mapping, and no new error vocabulary.

**Nothing was removed, renamed or migrated.** No schema change, no data mutation.

The entity stays append-only, and the existing detector
(`test_no_edit_or_delete_operation_is_published_for_an_event`) scans *every* `/events` path for
`PATCH`/`PUT`/`DELETE`. It is silent on the routes this pulse added, so the property is enforced
against the new surface rather than merely asserted before it.

## 4. Tests

```
python -m pytest tests/test_platform_event_entity.py tests/test_platform_workspace_router.py -q
```
**35 passed** (base: **11 failed / 24 passed**).

```
python -m pytest tests/test_boot_syntax_boundary.py \
                 tests/test_python_global_reference_integrity.py tests/architecture -q
```
**28 passed.**

```
python -m pytest tests/ -q -rEf -k platform --continue-on-collection-errors
```
branch **70** failing/error nodes, base **81**.

## 5. Regression, attributed by node identity

Sorted `FAILED`/`ERROR` node sets from the two trees, `comm`-ed:

- only-on-branch (new): **none**
- only-on-base (fixed): **11**, all `tests/test_platform_event_entity.py`

The 70 remaining nodes decompose by file, all red on the base tree before this change:

| File | Nodes |
| --- | --- |
| `tests/test_platform_entity_envelope.py` | 38 |
| `tests/test_platform_person_entity.py` | 27 (4 failed / 23 errors) |
| `tests/test_platform_adapter_conformance_ci_wiring.py` | 4 |
| `tests/test_autonomy.py` (collection) | 1 |

`tests/test_autonomy.py` is the sovereign-reserved CE-01 `weaver.autonomy` module/package
collision. The count is not the claim; the empty only-on-branch set is.

## 6. The node that stayed red, and why its message got smaller

`tests/test_platform_entity_envelope.py::test_the_unbound_types_and_the_capability_row_agree` is a
one-directional tripwire that asserts a gap exists while the capability row claims `PRESENT`. It is
red on both trees, but the message moved from

```
('PERSON', 'EVENT') publish no envelope, so the row may not claim PRESENT
```

to

```
('PERSON',) publish no envelope, so the row may not claim PRESENT
```

`EVENT` is therefore provably bound and `PERSON` is provably the last universal type without a
producer. Recorded as a **reduced-scope pre-existing failure** — not as fixed. The capability row
was deliberately **not** edited to make it pass.

## 7. Gates

| Gate | State | Basis |
| --- | --- | --- |
| G1 Architecture | **PASS for this change** | architecture suite 28 passed; CP10 boundary judge `PASS` |
| G2 Implementation | **PASS** | four EVENT operations served; `import api.main` OK; 86 platform routes |
| G3 Security | **NOT CLAIMED** | routes use the existing `require_auth` + workspace-role checks, and cross-tenant and anonymous refusals are asserted by the tests that now pass — but F-2 dev-mode signature verification is owner-reserved and unmeasured |
| G4 Testing | **PASS for this module** | 35 passed; zero new failing nodes |
| G5 CI | **13 success / 3 failure**, all three pre-existing | see §7.1 |
| G6 Integration | **NOT CLAIMED** | no deployed leg; loopback only |
| G7 Operational acceptance | **OPEN** | requires authorised identities and representative data |
| G8 Documentation | **PARTIAL** | register §34 + this record |
| G9 Human acceptance | **OPEN** | human-only |
| G10 Commissioning | **OPEN** | human-only |

### 7.1 CI, attributed against the base head rather than against zero

On the final head `c82070a1` (and identically on the code head `98b1eebd`): **13 success,
3 failure**. The base head `fe0109a1` carries the **identical three** failures, so none is
attributable to this branch:

```
failure  security-metadata
failure  adapter-conformance
failure  router-composition
```

`boot-syntax` — the guard that would have caught the defect this stack repairs — is **success** on
both. `register-integrity` is success.

`security-metadata` fails on
`test_openapi_boundary_determinism.py::test_every_composed_operation_keeps_its_adjudicated_boundary`
because the composed application serves fewer operations than the boundary fixture pins. That is a
**pre-existing reduced-scope failure**, and this pulse moved it 9 → 6 (see §7.2).

### 7.2 The boundary fixture adjudicated these routes before they existed

`tests/fixtures/openapi_auth_boundaries.json` pins **460** operations.

| Tree | Operations served | Gap |
| --- | --- | --- |
| base `fe0109a1` | **451** (measured) | 9 |
| this branch `98b1eebd` | **454** (measured) | **6** |

`grep -c people tests/fixtures/openapi_auth_boundaries.json` → **6**, so the remaining gap is
exactly the six `people` operations the fixture adjudicates and no route serves.

All three operations this pulse mounted are present in the fixture **verbatim**, including the
supersede path:

```
GET  /api/platform/v1/organisation-workspaces/{workspace_id}/events
GET  /api/platform/v1/organisation-workspaces/{workspace_id}/events/{event_id}
POST /api/platform/v1/organisation-workspaces/{workspace_id}/events/{event_id}/supersede
```

So the implementation was written to a contract that pre-existed it and the fixture was **not**
regenerated to accommodate it. The three passing nodes in that module are the per-operation boundary
assertions, which now cover the new operations and find their adjudicated auth boundary intact.

**The fixture must not be regenerated to clear this node.** Regenerating would delete the six
`people` entries and so delete the only record that those operations are owed. The failure is the
contract reporting an incomplete application, which is the correct direction.

## 8. Why this branch is stacked, and the merge order

The EVENT routes belong immediately after `record_event`, which is where the unclosed `try` is, so
the surface **cannot** be mounted on `main` — the file cannot parse. The dependency on `#928` is
real, not stylistic. This branch is based on `#928`'s head and its PR targets that branch.

**Merge order: `#928` first, then retarget this PR to `main` and rebase.** This is a *declared*
stack. The programme's recorded orphaned-stack defect (#910/#911/#913 merged into parent branches
and never reached `main`) came from stacking that was neither declared nor retargeted.

## 9. What this does not claim

- No merge, deployment, production write, credential change or acceptance.
- No claim that `main` is repaired: `main` remains unimportable until `#928` merges.
- No claim that the universal entity contracts are complete: `PERSON` remains unbound, and the
  capability row's `PRESENT` claim is still inaccurate.
- No claim that production is affected: production serves `08898620`, which predates the syntax
  error, so it has stayed healthy while `main` was not deployable.

## 10. Next eligible bounded move

**Mount the six `PERSON` operations and bind `PERSON`** — the other half of register §33.8, and now
the only remaining unbound universal type. 27 red nodes already exist waiting on that surface, so
the move is measurable and its acceptance criteria are written.
