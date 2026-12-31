# Pulse 50 — suspension was a one-way door, and the runbook said so

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 50
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — recovery, directive D.1 item 14
**Directive section J report:** section 9

---

## 1. Pulse-start re-verification

Nothing inherited was carried over as fact.

| Claim inherited from pulse 49 / the register | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `3716ef77` | `git fetch` + `git rev-parse origin/main` | **confirmed** — `3716ef77bebfd3b60b75a3745cc0af6b1e96f634`, unchanged |
| Arkadia open drafts = 3 (#863, #864, #865) | `gh pr list --state open` | **confirmed** — #863 head `4f9a4ebe` (base `main`), #864 head `a2e25f05`, #865 head `b038fdf1` (base = #864's branch) |
| All three mergeable | `gh pr list --json mergeable` | **confirmed** — `MERGEABLE`, all still `draft` |
| The capability matrix row for recovery names a live gap | read `tests/test_arkadia_one_foundation_acceptance.py` | **confirmed** — the row is `PARTIAL` and its stated gap is *"there is no platform-native restore for a SUSPENDED membership"* |

Rank 1 (security and data integrity) and rank 2 (architectural dependencies) remain human-blocked:
CONTRACT-01/CONTRACT-02 are unratified and no machine identity exists. Rank 3 (broken build and
migration pipelines) is blocked on a human merge of the two product repairs. That leaves rank 4 —
missing universal capabilities — as the highest eligible work, which is where pulse 49 stopped.

## 2. Why this move, and why it was eligible

Directive D.1 item 14 is *"error handling, observability and recovery"*. The matrix row for it was
`PARTIAL` and named a specific, measurable absence rather than a rhetorical one:

> Recovery is procedural, not a platform capability: there is no platform-native restore for a
> `SUSPENDED` membership (recovery is re-invitation, which yields a new membership row)…

That is asymmetric with the rest of the lifecycle. `organisation-workspaces/{id}/restore` and the
project restore both exist; installation suspension has `resume`. Membership suspension had only
`change_membership_status`, which accepted `SUSPENDED` and `REVOKED` and nothing else — so a
suspended member could never return to `ACTIVE` through the platform.

The consequence is not cosmetic. Recovery was re-invitation, which **mints a new membership id**.
A person suspended by mistake for ten minutes came back with a different membership: the audit
trail split across two rows, and every product-side reference to the old id was silently orphaned.
An operator following the runbook was told to accept that, because the runbook documented the
absence as a permanent limitation.

Measured before any change (evidence `control-c0-prefix-tree.txt`):

```
16 failed, 1 passed
FAILED ...::test_a_suspended_member_is_restored_to_active_with_the_same_membership_id
FAILED ...::test_an_administrator_can_discover_the_suspended_rows_to_restore
```

The single passing node is the one that asserts a *refusal* (an unknown `status` filter is
rejected), which is the shape a guard suite should have: a defect is not proven by everything
failing.

## 3. The bounded move

One capability, in four coupled parts. They are coupled because any three alone leave the fourth
false — and the repository's own drill proved that before the change was committed (§6a).

1. **`OrganisationWorkspaceManager.restore_membership`** — the `SUSPENDED → ACTIVE` transition,
   preserving the membership id.
2. **`GET .../members?status=`** — the discovery half. A suspended row leaves the `ACTIVE` listing,
   so without a filter the administrator who must restore a membership cannot name it.
3. **`POST .../members/{membership_id}/restore`** — the route, with the same `_raise` error mapping
   as every other workspace mutation.
4. **The documented procedure** — runbook §6 R-7 and the drill that executes it, which previously
   asserted that the restore returned `404`.

### Why `SUSPENDED → ACTIVE` only, and never from `REVOKED`

Suspension is the reversible half of the lifecycle; revocation is the deliberate withdrawal of
access. The platform already made this decision once, for installations: a revoked installation is
reinstated as a **new** installation row, not revived. Reviving a revocation would void the act —
an audit trail would record that access was withdrawn and then show the same row carrying on.

So `REVOKED` is terminal here too, and the guard suite asserts it. Recovery from revocation stays
re-invitation, with the same new-row consequence, and the runbook still says so.

### Why the identity is preserved

The restore updates the existing row (`version = version + 1`, audited as `MEMBERSHIP_RESTORED`
with `previous_status`), so the person's history stays attached to one membership. That is the
entire value of the capability over re-invitation, and it is what the first guard node asserts.

### Why the second-`ACTIVE`-row case is a typed conflict

`workspace_memberships` admits one `ACTIVE` row per `(workspace, subject)` through a partial unique
index. A subject suspended, then re-invited, then restored would produce two live memberships: the
naive `UPDATE` raises `sqlite3.IntegrityError` — a 500, not a refusal. The guard converts it to
`409 WORKSPACE_CONFLICT` before the write. Control C1 removes that guard and the database's own
`UNIQUE constraint failed` is what surfaces, which is how we know the guard is load-bearing rather
than decorative.

### Why the workspace must be `ACTIVE`

Every membership transition serialises through the workspace row (`_bump_workspace` →
`lock_active_workspace`), so a suspended workspace refuses the restore with a concealed `404`,
exactly as `suspend` and `revoke` already do. That is the correct order of recovery — a workspace
closed for investigation must not be edited from inside it — and the guard suite pins it rather
than working around it. The first draft of that test assumed the opposite and was wrong; the
implementation was not.

## 4. What changed, file by file

| File | Change |
| --- | --- |
| `solspire/organisation_workspace_manager.py` | `restore_membership()` (+94 lines): actor role, target lookup, `REVOKED` refusal, `not SUSPENDED` refusal, `ADMIN`-restoring-`ADMIN` refusal, single-`ACTIVE`-row refusal, guarded `UPDATE`, `MEMBERSHIP_RESTORED` audit, re-read. `list_members()` gained `status` (`ACTIVE` default, `ALL`, or one of the four states; anything else is `WORKSPACE_INVALID`). |
| `solspire/platform_workspace_router.py` | `POST .../members/{membership_id}/restore` (`@idempotent`, `require_auth`), returning the restored membership so the caller has the advanced `version`; `GET .../members` gained the `status` query parameter. |
| `tests/test_platform_membership_restore.py` | **new**, 17 nodes. |
| `tests/test_arkadia_one_foundation_acceptance.py` | one new executable node driving recovery end to end; the recovery row's evidence list and gap text updated. |
| `scripts/platform_recovery_drill.py` | R-7 rewritten: it now drives the restore and then proves its limit (a revoked membership refuses it, `409`). |
| `docs/operations/PLATFORM-ADAPTER-RUNBOOK.md` | §6 R-7 rewritten as the restore procedure; §8 limitation 1 corrected; §8 limitation 3 corrected (see §6b). |
| `.github/workflows/solspire-route-composition.yml` | executes the new guard and selects it in **both** event filters. |
| `tests/fixtures/openapi_auth_boundaries.json` | one operation added, `firebase_bearer` (measured: 1 added, 0 removed, 0 changed). |
| `tests/test_openapi_boundary_determinism.py`, `tests/test_openapi_security_production_contract.py` | `414 → 415`, and the new route added to the platform-workspace operation set. |

`api/main.py` was not touched (budget unchanged).

## 5. Tests, with observed results

| Command | Result | Artifact |
| --- | --- | --- |
| `pytest tests/test_platform_membership_restore.py -q` | **17 passed** | `membership-suite.txt` |
| `pytest tests/test_platform_recovery_drill.py -q` | **10 passed** | `recovery-drill.txt` |
| `pytest tests/test_arkadia_one_foundation_acceptance.py -q` | **90 passed** (88 at base; +2 = the new node and the new route's anonymous-caller parametrization) | `foundation-suite.txt` |
| `pytest tests/test_openapi_boundary_determinism.py tests/test_openapi_security_production_contract.py -q` | **5 passed** | `openapi-pins.txt` |
| `pytest tests/test_gate_filter_selection.py tests/test_arkadia_one_foundation_ci_wiring.py tests/test_solspire_route_composition_ci_wiring.py tests/test_ci_gate_trigger_coverage.py tests/test_workflow_injection_boundary.py tests/test_ci_verdict_step_integrity.py -q` | **425 passed** | `gate-guards.txt` |
| `pytest tests/architecture -q` | **11 passed** | `architecture.txt` |
| `printf … \| python scripts/cp10_mutation_boundary_policy.py --judge` | **PASS** | §7 |
| platform/solspire/gate cluster, base tree vs branch | **1410 → 1429 passed**, failing/error node sets **identical** (`sha256 b8e10be9…`, 2 nodes) | `node-set-comparison.txt` |

The two nodes in the identical failing/error set are both pre-existing and neither is attributable:

* `tests/test_autonomy.py` — the CE-01 `weaver.autonomy` module-vs-package collision, reserved to
  the sovereign;
* `tests/test_mission_lifecycle_adapter_contract.py::test_a_verification_verdict_marks_verify_done`
  — environment-only: `web/arkadia_console/node_modules/typescript` is not installed in this
  sandbox (`AssertionError: the repository TypeScript compiler is missing at …`).

## 6. Negative controls (each restored byte-identically)

Five controls, one artifact each. Every one reddens **exactly one** node and no other.

| Control | Mutation | Observed | Artifact |
| --- | --- | --- | --- |
| **C0** | manager + router reverted, guard suite kept | `16 failed, 1 passed` | `control-c0-prefix-tree.txt` |
| **C1** | single-`ACTIVE`-row guard removed | `1 failed` — and the failure is the database's `UNIQUE constraint failed: workspace_memberships.workspace_id, workspace_memberships.subject_ref`, i.e. an unhandled 500 | `control-c1-two-active-rows.txt` |
| **C2** | revocation made revivable at all three enforcement points | `1 failed` | `control-c2-revocation-terminal.txt` |
| **C3** | `ADMIN`-may-not-restore-`ADMIN` rule removed | `1 failed` | `control-c3-admin-separation.txt` |
| **C4** | listing filter ignored (every state returned as `ACTIVE`) | `1 failed` | `control-c4-discovery-filter.txt` |

**C2 was wrong on the first attempt and the mistake is worth keeping.** Disabling only the explicit
`REVOKED` branch left the control *passing*, because the terminal rule is enforced three times
over: the explicit branch, the `!= "SUSPENDED"` status check, and the `WHERE … status='SUSPENDED'`
predicate on the `UPDATE`. A control that disables one of three layers proves nothing about the
other two, so the recorded control disables all three. The redundancy is the property.

### 6a. The repository's own drill caught the fourth part before this pulse committed it

`pytest tests/test_platform_recovery_drill.py` failed with the capability implemented and the
documented procedure not yet updated:

```
FAIL R-7  Member suspended by mistake
  the runbook documents that no membership restore exists; the platform now serves one,
  so the procedure and the runbook are both stale (observed 200)
```

That is the runbook binding working exactly as designed — the procedure is *executed*, not merely
described, so a platform change that invalidates an operator's documented recovery path cannot ship
quietly. R-7 and runbook §6 were updated in the same change, and R-7 now proves the limit of the
capability as well as the capability.

### 6b. A second, independent documentation defect found while correcting the first

Runbook §8 limitation 3 claimed *"the audit trail has no read API … an operator can only read them
from the store"*. That is false: `GET .../{workspace_id}/audit` and `.../audit/verification` have
been served since pulse 39, and the matrix row for *audit trails and provenance* is `PRESENT` with
an executable assertion. An operator reading §8 would have escalated to the store for something the
platform answers. Corrected to state what is actually true — readable and verifiable by a workspace
administrator, no bulk export, no cross-workspace read. Recorded here rather than folded into the
membership change as if it were part of it.

## 7. What this does not establish

* **No gate was closed.** G1–G5 are met for this slice (contracts, implementation, authorization,
  tests, and CI to be measured on the pushed head). G6's deployed leg is unmeasured, and G7, G8, G9
  and G10 remain open.
* **The capability is not `ACCEPTED`.** CONTRACT-01 and CONTRACT-02 are unratified, so a new
  platform operation is an amendment **awaiting owner approval**, exactly as the Task, Organisation
  and envelope surfaces are.
* **The row stays `PARTIAL`.** What remains is *unattended* recovery: with no machine identity, a
  session cannot be recovered without a human caller. That is the same absence item 10 records.
* **No UI.** The console does not yet expose member suspension or restore. The API is the
  deliverable here; a console surface is separate work and is not claimed.
* **No machine identity, no entitlement model, no rate limiting** — unchanged by this pulse.

## 8. Composition

This branch is stacked, not branched from `main`: base = `prog/pulse-49-organisation-entity-01`
(`b038fdf1`), which is #865 ← #864 ← #863 ← `main` `3716ef77`. Merge order is human-only and
strictly bottom-up; merging this branch before #863 lands would carry three pulses' work in one
merge.

## 9. Directive section J report

| Field | Value |
| --- | --- |
| **PROGRAMME** | Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`) |
| **PULSE** | 50 |
| **SANDBOX** | fresh session; state reconstructed from GitHub and repository evidence |
| **DELIVERABLE** | Arkadia One (Deliverable 1) — recovery, directive D.1 item 14 |
| **REPOSITORY** | `Arkadia-Oversoul-Prism/Arkadia` |
| **BASE SHA** | `b038fdf125627afb87dc2267261fce1985e567ff` (`prog/pulse-49-organisation-entity-01`) |
| **FINAL SHA** | recorded in §10 and in the register |
| **BOUNDED MOVE** | make membership suspension reversible: restore transition, discovery filter, route, documented procedure, and the gate wiring that executes its guard |
| **IMPLEMENTATION** | §4 |
| **TESTS** | §5 — 17 new nodes; 90 foundation; 10 drill; 425 gate guards; 11 architecture; cluster 1429 passed with an identical failing/error node set |
| **CI** | §10 |
| **PR** | opened as a draft, based on `prog/pulse-49-organisation-entity-01` |
| **EVIDENCE** | `docs/programme/evidence/pulse-50/` |
| **GATES CLOSED** | none |
| **GATES OPEN** | G6 (deployed leg), G7, G8, G9, G10; contract ratification (human) |
| **BLOCKERS** | CONTRACT-01/02 ratification; machine identity; product merges #20 and #14; Firebase token-signature verification; no commissioning authority |
| **NEXT PULSE** | rank 4 again: the next unbound universal entity (`Person`, `Asset`, `Resource`, `Production`, `Event`, `Deliverable`), or the observability half of item 14 — the audit trail is readable but not exportable |
| **AUTHORITY REQUIRED** | contract ratification for the new operation; human merge of the stack |
| **STATUS** | **PARTIAL** — the capability is implemented, tested and wired; acceptance, deployment and commissioning are not claimed |

## 10. CI on the pushed head

Head `3627d2e7ab04e329a818faa932a48e49eb143560`. **22 of 22 check-runs `completed/success`**,
including `Full-history secret scan`, `router-composition`, `console-contract`, `test`,
`trigger-coverage`, `verdict-step-integrity`, `boot-syntax`, `baseline-fingerprint` and
`boundary`.

The gate this pulse wired is the one that matters, and it is **runtime-proven rather than
source-asserted**. Run `52654538302`, job `162947664703`, step **14**:

```
Membership restore lifecycle   17 passed in 1.85s
```

Before this pulse that workflow did not name the suite at all, so a change to the membership
lifecycle would have run no gate. The step number (14 of 15) is the evidence that the wiring is
executed, not merely present in the file.

Full suite on this head, measured once:

```
11 failed, 6589 passed, 33 skipped, 2 xfailed, 1 error in 436.72s
```

12 failing/error nodes, each independently explained and none attributable to this change:

| Nodes | Cause |
| --- | --- |
| 10 × `tests/test_mission_lifecycle_adapter_contract.py` | environment-only: `web/arkadia_console/node_modules/typescript` is absent in this sandbox |
| `tests/test_ais_w2_living_gate_grove_handoff.py::test_no_firebase_persistence_in_gate` | a recorded, deliberately-failing stale assertion — its own docstring says so and cites `docs/control-plane/evidence/gate-hygiene-baseline-stale-assertion-repair-living-gate-06/` |
| `tests/test_autonomy.py` (collection `ERROR`) | CE-01 `weaver.autonomy` module-vs-package collision, reserved to the sovereign |

This pulse did not touch the Living Gate, `api/main.py`, or the mission-lifecycle adapter.
