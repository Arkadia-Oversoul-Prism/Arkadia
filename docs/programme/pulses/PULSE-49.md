# Pulse 49 — the Organisation entity, projected over the row it already is

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 49
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — universal entity contracts (directive D.1 item 8)
**Directive section J report:** section 9

---

## 1. Pulse-start re-verification

Nothing inherited was carried over as fact.

| Claim inherited from pulse 48 / the register | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `3716ef77` | `git fetch` + `git rev-parse origin/main` | **confirmed** — unchanged |
| Arkadia open drafts = 2 (#863, #864) | `gh pr list --state open` | **confirmed** — #863 head `4f9a4ebe` (base `main`), #864 head `a2e25f05` (base = #863's branch) |
| Both PRs mergeable | `gh api pulls/{863,864}` | **confirmed** — `mergeable: true`, both still `draft` |
| Media OS `main` = `df3dd60d`, #20 open | `gh pr list` | **confirmed** — #20 `fix/mediaos-restore-merge-loss-01`, draft |
| Farm OS `main` = `f8e10472`, #14 open | `gh pr list` | **confirmed** — #14 `fix/farmos-proof-script-typecheck-01`, draft |

Both product `main` branches are still red and both repairs are still unmerged, so directive §F
rank 3 (broken build and migration pipelines) stays **BLOCKED on a human merge** — a green repair
is not a repaired pipeline. Ranks 1 and 2 remain human-blocked (contract ratification, machine
identity). That leaves the platform's own remaining capability gaps as the highest eligible work,
which is where pulse 48 stopped.

## 2. Why this move, and why it was eligible

Directive §F ranks missing universal capabilities (rank 4) above missing integration contracts
(rank 5) and incomplete product workflows (rank 6). Pulse 48 left the `Universal entity contracts`
row `PARTIAL` with seven of the directive's entities unbuilt and named the dependency order:
Organisation first, "because Person, membership-derived identity, Asset and Resource all
presuppose it" (PULSE-48 §10).

The gap was specific, not rhetorical. `ORGANISATION` sat in `UNIVERSAL_TYPES` but not in
`BOUND_TYPES`, so:

- `unbound_universal_types()` returned **seven** names, `ORGANISATION` among them;
- the only way to read an organisation was `GET /me/workspaces` and filter on a discriminator,
  which means the caller had to know that an organisation *is* a workspace before it could read one;
- `platform_entity_envelope`'s own comment recorded that the type "stays unbound until a distinct
  organisation entity exists".

## 3. The bounded move

**Publish the Organisation as a universal entity — as a projection over the row it already is.**

`solspire/platform_organisation_entity.py` (new) exposes
`organisation_from_workspace(payload)`, which reads the payload
`OrganisationWorkspaceManager.list_for_subject` / `get_for_subject` already returns and emits an
`ORGANISATION` envelope. It **refuses** a payload whose `workspace_type` is not `ORGANISATION`
(`NotAnOrganisation`) rather than relabelling it, so a personal workspace can never be published
as an organisation.

Three operations are published on the existing `/api/platform/v1` router — in
`platform_workspace_router.py`, not a second router module, for the reason that file already
records (a nested `include_router` is not flattened into the composed route table by this FastAPI
version):

| Operation | Authority | Notes |
| --- | --- | --- |
| `GET /organisations` | any authenticated subject | active organisations the caller is an active member of; a personal workspace is not one |
| `GET /organisations/{id}` | active member | a non-member is refused **exactly** as an absent id |
| `PATCH /organisations/{id}` | ADMIN or OWNER | `If-Match` required; delegates to the audited `update_display_name` |

### Why a projection rather than a new entity store

An organisation is stored as a workspace of class `ORGANISATION` (CONTRACT-02 §5.2). Creating a
second table would have given the platform two answers to "what is this organisation called", and
the drift would be silent. The projection reads the payload the workspace surface returns, so the
two views cannot disagree — and the suite asserts that directly rather than asserting that two
constants were written consistently (`test_the_organisation_entity_is_the_workspace_row_not_a_second_record`).

### Why the rename delegates instead of writing

Delegating to `update_display_name` means the organisation surface inherits the existing
authority rule (ADMIN/OWNER), the existing optimistic-concurrency check and the existing
`WORKSPACE_UPDATED` audit event. A second write path would have needed its own copy of all three,
and the copy is where the rules diverge. The suite proves the delegation end to end: a rename
through `/organisations/{id}` is visible through `/organisation-workspaces/{id}`, advances the
shared version, and appears in the shared audit trail.

## 4. What changed, file by file

| Path | Change |
| --- | --- |
| `solspire/platform_organisation_entity.py` | **new** — the projection and its refusal |
| `solspire/platform_entity_envelope.py` | `ORGANISATION` added to `BOUND_TYPES`; the comment that deferred it updated |
| `solspire/platform_workspace_router.py` | three routes + `UpdateOrganisationBody` + `_organisation()` |
| `tests/test_platform_organisation_entity.py` | **new** — 14 nodes |
| `tests/test_platform_entity_envelope.py` | organisation producer added to the fixture, its pinned key set, and the parametrized conformance list |
| `tests/test_arkadia_one_foundation_acceptance.py` | capability row rewritten (7 → 6 gaps); `_platform_sources()` includes the new module; the envelope journey reads the organisation surface |
| `tests/test_openapi_security_production_contract.py` | operation inventory 411 → 414; the three new operations added to the platform bearer-boundary set |
| `tests/fixtures/openapi_auth_boundaries.json` | regenerated: **3 added, 0 removed, 0 reclassified**, all `firebase_bearer` (`24 insertions(+)`) |
| `tests/test_openapi_boundary_determinism.py` | pin literal and docstring moved to the 414 inventory, recording the `411 -> 414` step |
| `tests/test_platform_entity_envelope_ci_wiring.py` | the gate is now judged to execute **and** select the organisation oracle too |
| `.github/workflows/solspire-route-composition.yml` | the oracle added to both `paths` filters and to its own executing step |

`api/main.py` is untouched (2600-line budget), and no product adapter changed.

## 5. Tests, with observed results

| Evidence | Command | Result |
| --- | --- | --- |
| Organisation entity oracle | `pytest tests/test_platform_organisation_entity.py -q` | **14 passed** |
| Envelope oracle | `pytest tests/test_platform_entity_envelope.py -q` | **38 passed** (was 36) |
| Wiring guard | `pytest tests/test_platform_entity_envelope_ci_wiring.py -q` | **10 passed** |
| Foundation acceptance (matrix + journeys) | `pytest tests/test_arkadia_one_foundation_acceptance.py -q` | **88 passed** (was 85) |
| OpenAPI security contract | `pytest tests/test_openapi_security_production_contract.py -q` | **4 passed** |
| Wider platform cluster | `pytest tests/ -k "platform or solspire_route_composition" --continue-on-collection-errors` | **413 passed, 3 skipped, 1 pre-existing collection error** |
| CI-wiring / filter-selection corpus | five guards incl. `test_gate_filter_selection.py` | **332 passed** |
| Architecture | `pytest tests/architecture -q` | **11 passed** |
| Mutation boundary | `scripts/cp10_mutation_boundary_policy.py --judge` over the changed paths | **PASS** |
| Boot code | `python -m py_compile` on every changed module | ok |

The one collection error is the CE-01 `weaver.autonomy` module-vs-package collision, reserved to
the sovereign and unchanged by this pulse.

**The `+5` collected nodes are attributed by identity, not inferred from the total.** Measured with
`--collect-only` on the same two files at the branch head (126) and at base `a2e25f05` in a
detached worktree (121): `tests/test_platform_entity_envelope.py` gains **2** (one conformance
parametrization and one pinned-key-set parametrization) and
`tests/test_arkadia_one_foundation_acceptance.py` gains **3** — which are exactly
`test_every_published_route_refuses_an_anonymous_caller` picking up the three new operations from
its own derived route table. That last one is worth stating plainly: the anonymous-caller gate
covers the new routes because it derives its domain from the published OpenAPI document rather
than from a hand-written list, so no separate wiring was needed for it.

## 6. Negative controls (each restored byte-identically)

A guard that cannot fail is not a guard, so each property was made to fail on purpose.

| Control | Mutation | Observed |
| --- | --- | --- |
| **C1 — gate step deleted** | removed the organisation step from the real `solspire-route-composition.yml` | `test_the_wired_gate_also_executes_and_selects_the_organisation_oracle` → **1 failed, 9 passed**; restored → **10 passed** |
| **C2 — revision invented** | `revision=payload.get("version")` → `revision=1` in the projection | **1 failed** (`assert 1 == 2`); restored → **14 passed** |
| **C3 — tenant scoping dropped** | removed `m.subject_ref=?` from `get_for_subject` | **1 failed** (`assert 200 == 404` — a stranger read a foreign organisation); restored → **14 passed** |

**C2 found a real weakness in the first draft of the suite.** The envelope test asserted
`body["revision"] == organisation["version"]` on a *freshly created* workspace, whose version is
1 — so a producer hardcoding `1` passed it. The test now renames first, which makes the row's
version disagree with any constant, and the control bites. This is recorded rather than quietly
fixed: the original assertion was not wrong, it was unfalsifiable.

## 6a. Full suite, and the one failure that was this pulse's

One full-suite pass per pulse is the contract, so the baseline is a targeted re-run at base rather
than a second full pass.

```
PYTHONPATH=$PWD/archive/legacy_python python -m pytest tests/ -q -rEf --continue-on-collection-errors
12 failed, 6569 passed, 33 skipped, 2 xfailed, 1 error in 433.84s
```

Exactly **one** of the 13 nodes was attributable to this pulse:
`test_openapi_boundary_determinism.py::test_every_composed_operation_keeps_its_adjudicated_boundary`
read `assert 414 == 411`, because the pin held a 411-operation inventory and the pulse adds three.
That is the pin doing its job — "adding an operation is a deliberate act: regenerate this fixture
and review the diff". The fixture was regenerated as **additions only** (3 added, 0 removed,
0 reclassified, all `firebase_bearer`), the literal and docstring moved in the same change, and the
file re-runs **4 passed**.

The other 12 nodes are pre-existing and environment-limited (10 in
`test_mission_lifecycle_adapter_contract.py` need `web/arkadia_console/node_modules/typescript`,
1 in `test_ais_w2_living_gate_grove_handoff.py`, and the CE-01 collection error). Proven by node
identity: the same two files at base `a2e25f05` and on the branch both read **11 failed, 9 passed**,
and the sorted node lists hash identically (`7219c73d…`). Detail:
`docs/programme/evidence/pulse-49/REGRESSION.md`.

## 7. What this does not establish

- **The row stays `PARTIAL`.** Six universal entities still have no contract: `Person`, `Asset`,
  `Resource`, `Production`, `Event`, `Deliverable`. `unbound_universal_types()` is the detector,
  and `test_declared_gaps_are_still_real` fails if the row claims a gap that has closed.
- **`Organisation` is a contract amendment, not a ratified contract.** CONTRACT-01 and CONTRACT-02
  remain unratified, so no deliverable can reach `ACCEPTED` and **no gate was closed**.
- **The entity is a projection, not an organisation lifecycle.** Suspension, restore, ownership
  transfer and membership remain on `/organisation-workspaces`; this pulse did not duplicate them,
  which is the point.
- **G6's deployed leg is unmeasured** for both products, Firebase token-signature verification
  remains BLOCKED (no service account), and G7–G10 are open.
- **Both product `main` branches remain red** until a human merges #20 and #14.

## 8. Composition

The branch is stacked on pulse 48's head `a2e25f05` (#864), which is itself stacked on #863. Merge
order is **#863 → #864 → this branch**. Branching from `main` would have produced conflicts in the
three files both pulses edit (the envelope module, the foundation acceptance matrix, the register)
whose resolution depends on merge order. If any of the stack is squash-merged, rebase the next
branch onto `main`; the content is a superset, so the rebase is mechanical but the ancestry will
not contain the squashed commits.

## 9. Directive section J report

```
PROGRAMME:   Arkadia Ecosystem Integration Programme
PULSE:       49
SANDBOX:     fresh session (this one); all three repositories re-read from GitHub before any edit
DELIVERABLE: Arkadia One (Deliverable 1) — universal entity contracts
REPOSITORY:  Arkadia-Oversoul-Prism/Arkadia
BASE SHA:    a2e25f05 (pulse 48 head, #864) — stacked; Arkadia main = 3716ef77
FINAL SHA:   recorded on the PR for this branch
BOUNDED MOVE: publish the Organisation universal entity as a projection over the
             workspace row it is stored as, and close one of the seven declared
             universal-entity gaps
IMPLEMENTATION: solspire/platform_organisation_entity.py (new); ORGANISATION bound
             in platform_entity_envelope.BOUND_TYPES; three operations on
             /api/platform/v1 (list, read, rename); capability row rewritten;
             operation inventory 411 -> 414; gate step + both path filters
             widened; wiring guard extended to judge the new oracle
TESTS:       organisation 14 passed; envelope 38; wiring 10; foundation 88;
             openapi 4; platform cluster 413 passed/3 skipped/1 pre-existing
             collection error; wiring corpus 332; architecture 11/11; py_compile ok;
             CP10 PASS
CI:          measured on the pushed head — see section 10
FULL SUITE:  12 failed / 6569 passed / 33 skipped / 2 xfailed / 1 error at
             845a7b40; 1 of the 13 nodes was this pulse's (the 411-operation
             boundary pin) and is repaired by regenerating the fixture as
             additions only; the other 12 are identical at base a2e25f05
PR:          draft, stacked on #864 (base = prog/pulse-48-universal-entity-envelope-01)
EVIDENCE:    docs/programme/evidence/pulse-49/ (three control transcripts + EVIDENCE.md),
             docs/programme/pulses/PULSE-49.md, register §14
GATES CLOSED: none
GATES OPEN:  G1 (design, not ratified), G2 (implemented + tested), G3 (tested, not
             audited), G4 (unit/integration pass), G5 (green on the exact head),
             G6-G10
BLOCKERS:    CONTRACT-01/02 unratified; six universal entities unbuilt; product
             main branches red pending human merges of #20/#14; Firebase
             token-signature verification BLOCKED (no service account)
NEXT PULSE:  Person — the next entity in the dependency order, and the first one
             that needs a decision rather than a projection: identity today is a
             Firebase uid plus a membership row, so a Person contract must say
             whether it is derived per workspace or per subject, which is a
             contract question for the owner
AUTHORITY REQUIRED: merge of #863, #864 then this branch (human); ratification of
             CONTRACT-01/02; approval of the Task/Approval and Organisation
             contract amendments
STATUS:      PARTIAL (bounded move complete and verified; no gate closed)
```

## 10. CI on the pushed head

Recorded in the PR and in `docs/programme/evidence/pulse-49/regression-ci.txt`. A green branch is
not a merge and a green gate is not an acceptance.
