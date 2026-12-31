# Pulse 49 evidence — the Organisation universal entity

Bounded move: directive D.1 item 8 (`Universal entity contracts`), the first of the seven entities
pulse 48 left unbuilt. Branch `prog/pulse-49-organisation-entity-01`, stacked on pulse 48's head
`a2e25f05` (#864), which is stacked on #863. Arkadia `main` at measurement time `3716ef77`.

## What was measured, and with what

| Evidence | Command | Result |
| --- | --- | --- |
| Organisation entity oracle (new) | `pytest tests/test_platform_organisation_entity.py -q` | **14 passed** |
| Envelope oracle | `pytest tests/test_platform_entity_envelope.py -q` | **38 passed** (36 at base) |
| Wiring guard | `pytest tests/test_platform_entity_envelope_ci_wiring.py -q` | **10 passed** (9 at base) |
| Foundation acceptance (matrix + journeys) | `pytest tests/test_arkadia_one_foundation_acceptance.py -q` | **88 passed** (85 at base) |
| OpenAPI security contract | `pytest tests/test_openapi_security_production_contract.py -q` | **1 passed** (inventory 411 → 414) |
| Wider platform cluster | `pytest tests/ -k "platform or solspire_route_composition" -q -rEf --continue-on-collection-errors` | **413 passed, 3 skipped, 1 pre-existing collection error** |
| CI-wiring / filter-selection corpus | `test_platform_entity_envelope_ci_wiring`, `test_solspire_route_composition_ci_wiring`, `test_arkadia_one_foundation_ci_wiring`, `test_gate_filter_selection`, `test_ci_gate_trigger_coverage` | **332 passed** |
| Architecture | `pytest tests/architecture -q` | **11 passed** |
| Boot code | `python -m py_compile` on every changed module | ok |
| Mutation boundary | `git status --porcelain \| python scripts/cp10_mutation_boundary_policy.py --judge` | **PASS** |
| Full suite (one pass, clean tree) | `pytest tests/ -q -rEf --continue-on-collection-errors` | **12 failed / 6569 passed / 33 skipped / 2 xfailed / 1 error** — see `REGRESSION.md` |
| Boundary pin re-run after fixture regeneration | `pytest tests/test_openapi_boundary_determinism.py -q` | **4 passed** |

The one collection error is CE-01 (`weaver.autonomy` module-vs-package collision), reserved to the
sovereign and untouched by this pulse.

## Collected-node attribution (`+5`)

Measured with `--collect-only` on the two files the pulse edits, at the branch head (126) and at
base `a2e25f05` in a detached worktree (121):

| File | Nodes | Where they come from |
| --- | --- | --- |
| `tests/test_platform_entity_envelope.py` | **+2** | one conformance parametrization + one pinned-key-set parametrization for the new producer |
| `tests/test_arkadia_one_foundation_acceptance.py` | **+3** | `test_every_published_route_refuses_an_anonymous_caller` deriving the three new operations from the published OpenAPI document |

The second row is the useful one: the anonymous-caller gate needed **no** wiring change because it
derives its domain from the route table. A hand-written list would have had to be extended, which
is exactly the drift class this repository has recorded repeatedly.

## Negative controls

Each control mutates the real file, runs the judge, then restores the file byte-identically and
proves the restore. Re-runnable with `bash docs/programme/evidence/pulse-49/run-controls.sh`.

| Control | Mutation | Observed | Restored |
| --- | --- | --- | --- |
| C1 | organisation step removed from `solspire-route-composition.yml` | **1 failed, 9 passed** — `test_the_wired_gate_also_executes_and_selects_the_organisation_oracle` | **10 passed**, workflow diff back to the pulse's own `19 insertions` |
| C2 | `revision=payload.get("version")` → `revision=1` | **1 failed** — `assert 1 == 2` in the envelope test | **14 passed**, empty diff |
| C3 | `m.subject_ref=?` removed from `get_for_subject` | **1 failed** — `assert 200 == 404`: a stranger read a foreign organisation | **14 passed**, empty diff on a file the pulse never changes |

**C2 is the control that changed the deliverable.** The first draft asserted the envelope revision
on a freshly created workspace, whose version is `1`, so a producer hardcoding `1` passed. The test
now renames first, which makes the row's version disagree with any constant. The original assertion
was not wrong; it was unfalsifiable. Recorded rather than quietly repaired.

C3 is worth naming for what it shows about the pre-existing substrate: dropping the subject filter
does not merely expose the organisation surface, it exposes every workspace read, because the
projection inherits the manager's scoping rather than re-implementing it.

## Files

| Path | Change |
| --- | --- |
| `solspire/platform_organisation_entity.py` | new — the projection, `ORGANISATION_CLASS`, `NotAnOrganisation` |
| `solspire/platform_entity_envelope.py` | `ORGANISATION` in `BOUND_TYPES`; the deferral comment updated |
| `solspire/platform_workspace_router.py` | `GET /organisations`, `GET /organisations/{id}`, `PATCH /organisations/{id}` |
| `tests/test_platform_organisation_entity.py` | new — 14 nodes (`nodes-organisation.txt`) |
| `tests/test_platform_entity_envelope.py` | organisation producer, pinned keys, conformance parametrization |
| `tests/test_arkadia_one_foundation_acceptance.py` | capability row 7 → 6 gaps; `_platform_sources()`; envelope journey |
| `tests/test_openapi_security_production_contract.py` | 411 → 414; three operations in the bearer-boundary set |
| `tests/test_platform_entity_envelope_ci_wiring.py` | judges the new oracle's execution **and** selection |
| `.github/workflows/solspire-route-composition.yml` | both `paths` filters + a dedicated executing step |
| `tests/fixtures/openapi_auth_boundaries.json` | regenerated: 3 added, 0 removed, 0 reclassified, all `firebase_bearer` |
| `tests/test_openapi_boundary_determinism.py` | pin literal + docstring moved to the 414 inventory |

`api/main.py` is untouched and stays under the 2600-line budget. No product adapter changed.

## What this does not establish

- The `Universal entity contracts` row stays **`PARTIAL`**: `Person`, `Asset`, `Resource`,
  `Production`, `Event`, `Deliverable` remain unbuilt, and `test_declared_gaps_are_still_real`
  fails if the row claims a gap that has closed.
- `Organisation` is a **contract amendment awaiting owner review**, not a ratified contract.
  CONTRACT-01 and CONTRACT-02 remain unratified, so nothing can reach `ACCEPTED`.
- **No gate was closed.** G6's deployed leg is unmeasured for both products, Firebase
  token-signature verification is BLOCKED, and G7–G10 are open.
- Both product `main` branches remain red until a human merges #20 and #14.
