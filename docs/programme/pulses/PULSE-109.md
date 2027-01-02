# Pulse 109 — `PERSON` was the last universal type with a manager and no address

**Programme:** Arkadia Ecosystem Integration Programme
**Deliverable:** Arkadia One (universal foundation)
**Repository:** `Arkadia-Oversoul-Prism/Arkadia`
**Base SHA:** `86694c170d7881cc1252822179adf4c2a41df223` (head of #930, stacked on #928)
**Date:** 2027-01-02

## 1. State reconstructed before any change

| Fact | Measurement |
| --- | --- |
| `main` | `c49f6e6d` |
| `main` imports | **no** — `solspire/platform_workspace_router.py:1554`, `SyntaxError: expected 'except' or 'finally' block`; **1** syntax error across **956** tracked `.py` files (measured by compiling every tracked file) |
| Open PRs | 7 — #924 (diagnosis), #926 (docs), #927 & #928 (competing R-01 repairs), #929 (withdraw EVENT), #930 (EVENT mount, stacked on #928), #931 (CI job restore) |
| Register sections present | §19 (pulse 98) on `main`; §33 (#928), §34 (#930) in this branch's ancestry |

`main` does not import, so no measurement of any surface is possible on it. The rank-3
blocker is real and **already claimed**: #927 restores the `except` clause only; #928
restores the clause, `CreateEventBody` (undefined on `main` — verified: `grep` finds the
use at `:1536` and no definition) and the `_events()` accessor (also undefined on `main` —
`grep` finds the call at `:1546` and no definition). #928 is the complete repair of the
three, so **no repair PR was authored by this pulse**. Authoring a fourth would be the
duplicate the directive forbids.

## 2. Move selection (directive §F)

Ranked blockers, and why each rank was or was not the eligible move:

| Rank | Blocker | Disposition |
| --- | --- | --- |
| 1 | Security — F-2 dev-mode JWT verification | owner-reserved, untouched |
| 2 | Architectural — CONTRACT-01/02 unratified | owner authority |
| 3 | Broken build — `main` does not import | **claimed** by #928 (R-01) |
| 4 | Missing universal capabilities | **selected** — the unclaimed half |
| 5 | Integration contracts / product workflows | claimed by Media #30, Farm #28/#29 |

#930 completed the EVENT half of the §33.8 move and named the remainder in its own words:
"Mount the six `PERSON` operations and bind `PERSON` — the other half of register §33.8,
and now the only remaining …". It did not claim it. `PlatformPersonManager` already
implements exactly six operations (`create`, `list_for_workspace`, `get`, `update`,
`deactivate`, `reactivate`), and the adjudicated boundary fixture
`tests/fixtures/openapi_auth_boundaries.json` pins exactly six `/people` operations. The
manager and the adjudication existed; the routes did not.

**Why the branch is stacked rather than based on `main`:** the PERSON routes are appended to
`solspire/platform_workspace_router.py`, the file #928 and #930 both own, and they cannot be
measured on `main` because `main` does not import. Basing on #930's head is the composition
that neither duplicates a repair nor conflicts. The stack hazard is real and recorded as a
blocker in §7 — a stacked PR does not reach `main` on its own.

## 3. The bounded move

- `solspire/platform_workspace_router.py`, **+142**: `CreatePersonBody` and
  `UpdatePersonBody` (`extra="forbid"`, so a caller cannot supply its own workspace,
  lifecycle or version), the `_people()` accessor, and the six routes — `GET …/people`,
  `POST …/people` (201, idempotent), `GET …/people/{person_id}`,
  `PATCH …/people/{person_id}` (`If-Match`), `POST …/people/{person_id}/deactivate`,
  `POST …/people/{person_id}/reactivate`. **No route was removed or renamed.**
- `solspire/platform_entity_envelope.py`, **+1/−1**: `PERSON` appended to `BOUND_TYPES`.
- `tests/test_platform_entity_envelope.py`, **+100/−2**: the conformance fixture could not
  build — it referenced `lab.asset`, `lab.resource` and `lab.production`, none of which were
  defined, and `EVENT` was bound by #930 with no producer in the fixture at all. Four
  producers added (`asset`, `resource`, `production`, `person`), `event` and `person`
  registered in `CONFORMANCE_PRODUCERS` and `LEGACY_KEYS`, and the bound-type equivalence
  extracted into `_bound_type_gap()` so both directions have a control.

**A claim this pulse had to make provable first.** `BOUND_TYPES` named eleven types while the
fixture that proves "every named type has a producer, and every producer is named" could not
build, so the equivalence was unprovable for *every* type on the tree — not only for `PERSON`.
Repairing the fixture is a precondition of the move, not scope expansion: without it the
`PERSON` binding would be a declaration with no measurement behind it.

## 4. Tests

| Check | Result |
| --- | --- |
| tracked files compiling | 956 / 956 (base: 955 / 956) |
| OpenAPI boundary fixture | served **460**, pinned **460**, missing **0** (base: 454 / 460 / 6) |
| `test_platform_entity_envelope.py` | **59 passed** (base: 2 failed / 35 errors) |
| `test_platform_person_entity.py` | **28 passed** (base: 27 failed + errors — every one a 404) |
| `test_platform_workspace_router.py` | **6 passed** |
| `tests/test_openapi_*` (boundary + determinism) | **5 passed** (base: 2 failed) |
| boot-syntax + wiring + global-reference + envelope | **79 passed** |
| `tests/architecture` | **15 passed** |
| CP10 mutation boundary judge | **PASS** (exit 0) |
| platform-wide selection (`-k platform`, `-rEf --continue-on-collection-errors`) | base **70 nodes** (`43259a2c…`) → branch **5 nodes** (`6cf86a7f…`), **zero nodes only on branch** |

The 5 remaining nodes are not this pulse's: four are
`tests/test_platform_adapter_conformance_ci_wiring.py` (the job #931 restores) and one is the
ERROR on `tests/test_autonomy.py`, the sovereign-reserved CE-01 `weaver.autonomy`
module-vs-package collision. Evidence:
[`../evidence/pulse-109/`](../evidence/pulse-109/).

### 4a. The capability row's own evidence node was red

CI selected the composed-route gate on this diff and it failed — not on the routes, but on
`tests/test_arkadia_one_foundation_acceptance.py::test_every_universal_entity_carries_the_shared_envelope`,
the node the `Universal entity contracts` capability row **cites as its evidence**. It asserts
`observed & UNIVERSAL_TYPES == BOUND_TYPES` against a hand-written dict of eleven payloads and
listed neither `EVENT` (#930) nor `PERSON`. So the node that certifies the capability was red
while the row claimed `PRESENT` — the row contradicted its own evidence, and had done since #930.
The dict now builds all thirteen payloads through the real router, so the assertion is about what
the platform emits rather than about the list written beside it. `134 passed` (was 133 passed /
1 failed).

This was found by CI, not by the local gate list: `-k platform` does not select that module,
which is why §4's selection comparison could not see it. A local selection is a subset, and the
node that fails can live outside it.

## 5. Controls — proved on the live tree, not on a synthetic copy

1. **Unbind `PERSON`** (edit `BOUND_TYPES` only) → **3 failed**: the equivalence node, the
   named-type control, and `test_the_unbound_types_and_the_capability_row_agree`. Restored
   byte-identically → 59 passed.
2. **Unmount the six routes** (`git checkout` the base router) → **6 failed / 23 errors**,
   including `test_the_composed_route_table_serves_the_six_person_operations`. Restored →
   green.

The second control is the guard that already existed and was red on the tree: a route-table
assertion listing exactly these six operations. It is not a guard this pulse invented to
agree with itself.

## 6. What this closes, and what it does not

**Closes:** directive D.1 item 8 (`Universal entity contracts`) now has all eleven types
bound **and** produced, with the equivalence measured in both directions and the capability
row's `PRESENT` claim true rather than aspirational. The platform serves every operation its
adjudicated boundary pins, and none it does not.

**Does not close:** `main` is still unimportable until #928 merges — this branch inherits that
repair, it does not replace it. G6's deployed leg is unmeasured. CONTRACT-01/02 remain
unratified, so no deliverable is `ACCEPTED`. G7, G8, G9 and G10 are open. A green branch is
not a merge, and a bound type is not an accepted capability.

## 7. Blockers and the next eligible move

1. **Merge of #928 → #930 → this branch, in that order** — human-only (GOV-03/GOV-04). Nothing
   here reaches `main` without it, and stacking is why pulse 98 recorded an orphaned stack.
2. **Branch protection / required checks on `main`** — repository settings, human. #917 merged
   with 12–13 red checks because nothing required them.
3. **The four `test_platform_adapter_conformance_ci_wiring.py` nodes** — claimed by #931.
4. **Production is 9 commits behind `main`** and predates the syntax error, so production has
   never served a broken revision; deploying current `main` would. G10 is human-only.

**Next eligible bounded move:** the **Media OS read-only adapter proof** against the real
platform API (G6's undemonstrated leg). With `PERSON` bound, §D.2's identity-mapping proof item
now has a surface to map onto, and Media OS is the only deliverable with a green `main` and no
queue contention. It is a rank-5 move and is measurable only after this one.

## 8. Status

**PARTIAL** — the move is implemented, tested and controlled; the gates it depends on (merge,
branch protection, deployment) are human-authority boundaries this pulse may not cross.
