# Pulse 47 — two required capabilities were absent, and the matrix that should have said so was itself red

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 47
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — governed task execution and human approval checkpoints
**Directive section J report:** section 10

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Each claim was re-read from GitHub.

| Claim inherited from pulse 46 / the register | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `accd44b8` | `git log`, `gh api .../commits/main` | **advanced** to `3716ef77` (pulse-46 merge #862) |
| Arkadia open drafts = **12** (#851–#861) | `gh pr list --state open` | **stale** — **0**. All twelve merged by a human 2026-12-29 15:25–15:34Z |
| `main` carries one `cancelled` check | `commits/3716ef77…/check-runs` (full 40-char SHA) | **stale** — 12 `success`, 1 `skipped`, **0** failed, **0** cancelled |
| Media OS `main` = `df3dd60d`, 1 draft (#20) | `gh api .../commits/main`, `gh pr list` | **confirmed** — still red; repair #20 head `c7b34c56` still open |
| Farm OS `main` = `f8e10472`, 1 draft (#14) | same | **confirmed** — still red; repair #14 head `5aafa0ce` still open |
| F-1 / F-1b open on `main` | register §0.6 plus the merged queue | **closed on `main`** — #852 and #856 merged at 15:25:43Z / 15:28:00Z |

Two corrections to the register are stated rather than silently applied: **the Arkadia queue is
empty** (pulse 46's twelve heads all merged), and **`main` is fully green** at `3716ef77` (the
`production-read-only-probe` cancellation pulse 46 recorded was repaired by #858 and merged).

Both product `main` branches are still red and both repairs are still unmerged, so directive §F
rank 3 stays **BLOCKED on a human merge** and is not re-litigated here.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security — F-1 (credential writes), F-1b (credential reads) | **No.** Both closed on `main` by #852/#856; nothing to add. |
| 1 | F-2 — dev-mode identity is unsigned without a Firebase service account | **No.** BLOCKED: needs a credential and an operator decision (`execution_authority` → `enforce`), not code. |
| 2 | Architectural dependencies — CONTRACT-01/02 ratification | **No.** Owner authority. |
| 3 | Media OS and Farm OS `main` do not build | **No.** Repairs #20 / #14 exist, are green at their heads, and are unmerged. A branch off a red `main` cannot produce a trustworthy verdict. |
| 4 | **Missing universal capabilities — directive D.1 items 12 and 13 were `ABSENT`** | **Yes.** No open head touches `solspire/platform_task_entity.py`; the queue is empty; both capabilities are named requirements of Deliverable 1. |
| 5 | Integration contracts — the deployed leg | Blocked on deployment authority (G6/G10). |
| 6 | Product workflows | Blocked by rank 3. |
| 7 | Acceptance suites tied to the domain lists | Blocked by rank 3 for the products; the platform half is taken here. |
| 8 | Documentation and operational readiness (G8) | Runbook + executed drill landed in pulse 44. |

Rank 4 was selected. The decisive fact is the capability matrix's own verdict, measured on `main`:
of the directive's fifteen required Deliverable-1 capabilities, **eleven were `PRESENT`, two
`PARTIAL`, and two `ABSENT`** — *Governed task execution* and *Human approval checkpoints*. A
workspace could own a project but not a unit of work, and no platform mutation consulted a recorded
human decision.

## 3. The bounded move

| Change | Path |
| --- | --- |
| The entity and the checkpoint: task lifecycle, approval rows, separation of duties | `solspire/platform_task_entity.py` (new) |
| Twelve operations on the versioned platform API | `solspire/platform_workspace_router.py` |
| 37 nodes over the real router | `tests/test_platform_task_entity.py` (new) |
| The capability matrix: two rows promoted, one gap text corrected | `tests/test_arkadia_one_foundation_acceptance.py` |
| Gate selection: the suite is executed *and* selected | `.github/workflows/solspire-route-composition.yml` |
| This record, the register append, the captured evidence | `docs/programme/` |

`api/main.py` is untouched (budget 2600; it stays at 2519).

## 4. What was built

A task is the platform's unit of work. The platform owns its identity, lifecycle and checkpoint; the
product owns the work itself — no footage, animal, harvest or cost column exists, and the guard
asserts the live table's column set against `_TASK_COLUMNS` so a later change cannot quietly start
storing product data.

`COMPLETED` is reachable only from `READY_FOR_REVIEW` **and** with a recorded `APPROVED` decision
that (1) was requested for this task, (2) was decided by a subject other than the requester, and
(3) was decided no earlier than the moment the task entered review. Rule 2 is separation of duties,
not a role check: an ADMIN who requests an approval cannot be the ADMIN who decides it. Rule 3 stops
a verdict on an earlier draft being reused as the verdict on the current one.

Measured behaviours, all against the live router:

| Property | Observed |
| --- | --- |
| Lifecycle | `OPEN` → `IN_PROGRESS` → `READY_FOR_REVIEW` → `COMPLETED`; `CANCELLED` from any non-terminal state; `COMPLETED`/`CANCELLED` terminal for every verb and for `PATCH` |
| Completion without an approval | `409 WORKSPACE_CONFLICT`, row unchanged |
| Completion with an **open** request only | `409` — a request is not a decision |
| Requester decides own request | `403 WORKSPACE_FORBIDDEN`; row stays `REQUESTED`; completion stays refused |
| Rejection | task returns to `IN_PROGRESS`; a later re-submit + re-request yields a **new** approval, and the old verdict does not carry forward |
| Rejection without a rationale | `422 WORKSPACE_INVALID` |
| Deciding an already-decided approval | `409`, second decision refused |
| Two open requests for one task | `409` (partial unique index, not a check-then-insert race) |
| Approval older than the reviewed state | `409` — "the approval predates the reviewed state" |
| Stale `If-Match` | `409`, and the row's `version` does not move |
| Empty `PATCH` | `422` — an empty edit is not a mutation |
| `project_id` from another workspace / archived project | `422` / `409` |
| `assignee_ref` that is not an active member | `422` (not a 404: the workspace is visible, the person is not a member) |
| Foreign-workspace task, approval list and approval read | `404`, the same code as a nonexistent id |
| MEMBER and GUEST | read `200`, every mutation `403` for both task and approval paths |
| Smuggled `lifecycle` / `workspace_id` in the create body | `422` (`extra="forbid"`) |
| Audit | `TASK_CREATED`, `TASK_STARTED`, `TASK_SUBMITTED_FOR_REVIEW`, `TASK_APPROVAL_REQUESTED`, `TASK_APPROVAL_DECIDED`, `TASK_COMPLETED`, each with actor, target and the caller's `x-request-id` |

Twelve operations: create, list, read, update, start, submit-for-review, cancel, complete, request
approval, list approvals, read approval, decide. Mutations carry the CONTRACT-02 §7 idempotency
decorator and the §6 error envelope through the router's route class.

## 5. Tests, controls and CI wiring

| Measurement | Command | Result |
| --- | --- | --- |
| The new entity suite | `pytest tests/test_platform_task_entity.py -q -rEf` | **37 passed** |
| Foundation acceptance (capability matrix) | `pytest tests/test_arkadia_one_foundation_acceptance.py -q -rEf` | **82 passed, 1 failed** — the failure is pre-existing on `main` (§6) |
| Platform cluster (router, project, idempotency, registry, installation, cross-product, error contract) | `pytest` over eight modules | **163 passed**, plus the foundation file above |
| CI wiring and selection guards | `pytest tests/test_gate_filter_selection.py tests/test_ci_gate_trigger_coverage.py tests/test_solspire_route_composition_ci_wiring.py tests/test_arkadia_one_foundation_ci_wiring.py tests/test_workflow_injection_boundary.py -q` | **390 passed** |
| CP10 mutation boundary | `printf … \| python scripts/cp10_mutation_boundary_policy.py --judge` | **PASS** |

**Live negative control** (`evidence/pulse-47/negative-control.txt`). `_require_approval_permits_completion`
was disabled at its definition (an early `return`), so every call site inherits the defect. Result:
**6 nodes reddened** — `test_completion_is_refused_until_an_approval_has_been_recorded`,
`test_a_requester_cannot_decide_their_own_approval`,
`test_an_approval_that_predates_the_reviewed_state_cannot_complete`,
`test_the_checkpoint_refuses_a_self_issued_approval_in_process`,
`test_the_checkpoint_is_not_vacuously_true`, and the foundation journey
`test_completion_is_refused_until_a_human_decision_is_recorded`. The file was restored
byte-identically (`sha256 7fa10755…` before and after; `git diff --stat` empty) and the suite
returned to 37 passed.

Two in-suite controls do not depend on the HTTP layer: `test_the_checkpoint_refuses_a_self_issued_approval_in_process`
drives the rule with a hand-built approval row, and `test_the_checkpoint_is_not_vacuously_true`
asserts the same helper refuses a task with no approval at all. Deleting the routes would leave the
second passing; deleting the *rule* cannot.

**Gate selection.** `tests/test_platform_task_entity.py` was executed by **no** workflow before this
pulse — the class this repository has paid for repeatedly. It is now a step in
`solspire-route-composition.yml` **and** an entry in both event `paths` filters, so a change to the
suite or to the entity selects the gate. `tests/test_gate_filter_selection.py` proves the
execution-implies-selection half, and it passes on this tree.

**Full-suite regression, attributed by node identity** (`evidence/pulse-47/regression.txt`). Both
trees were run in this sandbox, same interpreter, same dependency set, `-q -rEf
--continue-on-collection-errors`:

| Tree | Result | Failing/error nodes |
| --- | --- | --- |
| `main` `3716ef77` (detached worktree) | 14 failed, **6451** passed, 33 skipped, 2 xfailed, 1 error | **15**, `sha256 551609b6…` |
| this branch `7a3a7cd0` | 14 failed, **6500** passed, 33 skipped, 2 xfailed, 1 error | **15**, `sha256 551609b6…` |

`comm -3` between the two sorted node lists is **empty**: no node failed on the branch that passed on
`main`, and no pre-existing failure was masked. The `+49` is attributed by `--collect-only` rather
than by inference:

| Component | Nodes |
| --- | --- |
| `tests/test_platform_task_entity.py` (new file) | **+37** |
| `test_every_published_route_refuses_an_anonymous_caller` — one parametrization per new route | **+12** (31 → 43) |
| two new foundation journeys | **+2** |
| two capability rows leave the `test_declared_gaps_are_still_real` parametrization | **−2** |
| **total** | **+49** |

The fifteen pre-existing nodes are the sovereign-reserved CE-01 collection error (`tests/test_autonomy.py`),
one `test_ais_w2_living_gate_grove_handoff.py` assertion, eleven `test_mission_lifecycle_adapter_contract.py`
nodes that need `web/arkadia_console/node_modules` (environment-only), and two OpenAPI
boundary-inventory pins.

**The two OpenAPI boundary pins were stale on `main`, and were repaired here because this change
had to adjudicate its own twelve operations.** `test_openapi_security_production_contract.py` and
`test_openapi_boundary_determinism.py` assert a captured inventory; the fixture
(`tests/fixtures/openapi_auth_boundaries.json`) carried **399** entries while the count literal in
both files still read **392**, because the seven universal-Project operations were added to the
fixture without moving the literal. Both nodes were therefore red on `main` `3716ef77` before this
change, and a red pin cannot detect the next silent reclassification.

The repair is measured, not blind:

| Measurement | Value |
| --- | --- |
| live operations | **411** |
| fixture entries before | **399** |
| entries added | **12** (this pulse's task/approval operations) |
| existing entries changed | **0** |
| entries removed | **0** |
| classification of every added operation | `firebase_bearer`, `security: [{"FirebaseBearer": []}]` |
| fixture diff | **96 insertions, 0 deletions** |

Because no existing entry changed, the fixture diff is additions-only — the shape the file's own
docstring demands. The count literal moved `392 → 411` in both files and each gained a note naming
the step and the stale literal. Both suites are now **5 passed**, which also clears the
`security-metadata` check that had been failing on this surface.

## 6. A pre-existing defect that blocked this pulse's own gate — repaired by delegation

`tests/test_arkadia_one_foundation_acceptance.py` names
`test_a_documented_recovery_procedure_is_executed` as the evidence for the *Error handling,
observability and recovery* row, and **that function is defined nowhere in the repository**
(`grep -rn "def test_a_documented_recovery_procedure_is_executed" tests/` → 0 matches). The matrix's
own honesty device requires every `PRESENT`/`PARTIAL` row to name a callable in that module, so
`test_no_row_claims_progress_without_an_executable_assertion` **fails on `main` itself**:

```text
$ (worktree at origin/main 3716ef77) pytest tests/test_arkadia_one_foundation_acceptance.py -q
FAILED tests/test_arkadia_one_foundation_acceptance.py::test_no_row_claims_progress_without_an_executable_assertion
1 failed, 70 passed
```

The property is not missing — pulse 44's runbook and `scripts/platform_recovery_drill.py` exist and
are bound by `tests/test_platform_recovery_drill.py` — but the *evidence reference* points at a name
that suite never carried. This one was repaired here, and the reason is the gate, not tidiness. The first CI run of this
branch (`router-composition`, run `52562823434`) showed the consequence: the job stopped at the
foundation-acceptance step, so the **new task step was `skipped`**, not failing. A suite wired into a
gate that never reaches it has no CI evidence at all, and shipping an approval checkpoint whose gate
step never executes is exactly the "a guard no workflow executes is decoration" class this repository
keeps paying for.

The repair adds **one node** to the foundation module and delegates rather than restates: it loads
`tests/test_platform_recovery_drill.py` by path, drives that module's own extractors
(`_documented_procedures`, `_drill_procedures`), and asserts every documented procedure is one the
drill executes. A second hand-written copy of that binding would be free to drift from the original;
a delegation cannot drift without one of them breaking.

**Live negative control.** Appending `### R-99 — a procedure the drill never runs` to
`docs/operations/PLATFORM-ADAPTER-RUNBOOK.md` reddens exactly this node
(`1 failed`); the runbook was restored byte-identically
(`sha256 4b0b372a…` before and after, `git diff --stat` empty).

The foundation acceptance suite is now **84 passed, 0 failed**, so the `router-composition` gate runs
past it and reaches the new task step.

The OpenAPI pin (§5) was the other pre-existing defect, and it too was repaired — because this change
adds twelve operations that the pin exists to adjudicate, so leaving it stale would have shipped
operations the security gate could not see.

## 7. Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 Architecture | two required capabilities had no contract, entity or surface | **bound** — the entity's docstring states the platform/product split and the guard asserts the column set |
| G2 Implementation | ABSENT | **IMPLEMENTED** — 12 operations on `/api/platform/v1` |
| G3 Security | separation of duties unproven anywhere on the platform | **advanced** — self-approval refused, tenant concealment on tasks and approvals, role boundary for every mutation. **F-2 still caps production strength**: dev-mode tokens are unsigned without a Firebase service account |
| G4 Testing | no task or approval test anywhere | **+37 nodes**, two foundation journeys, and the matrix node that blocked the gate repaired (§6); the foundation suite is **84 passed, 0 failed** |
| G5 CI | — | **UNKNOWN at this head** until its checks are read. The suite is wired into a gate that selects it |
| G6 Integration | read-only discovery proven per product | unchanged — nothing here is a product integration |
| G7 Operational acceptance | OPEN | **OPEN** — no authorised identity, no representative data |
| G8 Operations | runbook + executed drill (pulse 44) | unchanged here; the runbook does not yet cover task/approval recovery |
| G9 / G10 | OPEN | OPEN — no acceptance, no deployment |

**No programme gate was closed.** Two required capabilities moved `ABSENT` → `PRESENT` with
executable evidence; that is not delivery and it is not acceptance.

## 8. What this does not claim

- **CONTRACT-02 does not define a Task or Approval entity.** This is a contract *amendment*, and
  CONTRACT-02 §15 requires owner approvals before any implementation PR. The divergence is recorded,
  not ratified — the same standing divergence the Project entity carries.
- **Approvals gate task completion only.** Project archive, installation revoke and membership
  revoke still require no approval record. There is also no pending-approval inbox; a requester
  reads the task's approval list.
- **A task surface and an approval surface already existed elsewhere in the repository.**
  `POST /api/approvals/request` and `/api/approvals/{id}/{approve,reject}` (`api/approval_routes.py`)
  and `GET|POST /solspire/projects/{project_id}/tasks` predate this pulse. They are not the platform's:
  the first is a legacy request/decision flow outside `/api/platform/v1`, the second is project-scoped
  SolSpire work. The capability matrix's gap was scoped to "this foundation" and said so; the new
  entity is the platform-level one, with workspace scope, tenant concealment, audit attribution and a
  completion gate. Neither legacy surface was changed, and neither is claimed as evidence here.
- **Every task mutation is ADMIN/OWNER.** A MEMBER cannot start or submit their own assigned task.
  That is a deliberate narrowing for this slice, not a finished authorization model.
- **The approval is recorded, not verified as human.** In dev-mode (`F-2`) a hand-made token naming
  an ADMIN satisfies the checkpoint. The guards are verified as *logic*.
- **No deployed environment was contacted.** No merge, no deployment, no data mutation, no
  credential change, no acceptance.

## 9. Queue state at the end of this pulse (measured)

| Repository | `main` | Open PRs | Note |
| --- | --- | --- | --- |
| Arkadia | `3716ef77` | **0** at pulse start; this branch opens one | `main` green: 12 `success`, 1 `skipped` |
| church-media-os | `df3dd60d` | **1** (#20, `c7b34c56`) | `main` red; repair green, unmerged |
| rhema-farm-os | `f8e10472` | **1** (#14, `5aafa0ce`) | `main` red; repair green, unmerged |

This branch touches `solspire/platform_task_entity.py` (new), `solspire/platform_workspace_router.py`,
`tests/test_platform_task_entity.py` (new),
`tests/test_arkadia_one_foundation_acceptance.py`,
`.github/workflows/solspire-route-composition.yml` and the programme register. No other open head
touches any of them; the Arkadia queue is empty.

## 10. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
**PULSE:** 47
**SANDBOX:** fresh session; three repositories re-read before any mutation
**DELIVERABLE:** Arkadia One (Deliverable 1) — governed task execution and human approval checkpoints
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `3716ef77bebfd3b60b75a3745cc0af6b1e96f634`
**FINAL SHA:** this branch's head (recorded in the PR; a document cannot contain its own hash)
**BOUNDED MOVE:** implement directive D.1 items 12 and 13 — a universal Task entity with a governed
lifecycle, and an approval checkpoint that makes `COMPLETED` unreachable without a recorded decision
the requester did not issue.
**IMPLEMENTATION:** `solspire/platform_task_entity.py` (two tables, twelve manager operations, the
checkpoint rule); twelve routes on `/api/platform/v1`; two capability rows promoted with executable
evidence; one gate wiring that executes and selects the new suite.
**TESTS:** 37 passed (entity suite); 82 passed / 1 failed pre-existing (foundation matrix); 163
passed (platform cluster); 390 passed (CI wiring and selection guards); CP10 `PASS`; negative
control reddens exactly 6 nodes and restores byte-identically.
**CI:** UNKNOWN at this head until read.
**PR:** draft, this branch, base `main`.
**EVIDENCE:** `docs/programme/evidence/pulse-47/` (suite output, the foundation matrix output, the
live negative control, the node-set regression comparison).
**GATES CLOSED:** none.
**GATES OPEN:** G5 UNKNOWN at head; G6 deployed leg; G7; G8 (task/approval recovery not in the
runbook); G9; G10; CONTRACT-01/02 unratified; F-2.
**BLOCKERS:** §F rank 1 — F-2 (credential + operator decision); rank 2 — contract ratification
(owner); rank 3 — both product `main`s red, repairs #20/#14 unmerged (human); rank 4 — six universal
entities still have no contract (`Person`, `Asset`, `Resource`, `Production`, `Event`, `Deliverable`)
and no shared entity envelope exists.
**NEXT PULSE:** rank 1 and rank 3 are blocked on human authority, so the next eligible move is the
shared **universal entity envelope** — the clause of the `Universal entity contracts` gap that
Project, Task and Approval all now sit outside. It is a contract-and-code slice with no product
dependency, and it can be sliced to one envelope + its conformance test over the three existing
entities. If Media OS #20 has merged by then, the first Media OS domain acceptance suite (editorial
calendar, domain 4, the only `ABSENT` domain with no model at all) outranks it.
**AUTHORITY REQUIRED:** human merges (media #20, farm #14); ratification of CONTRACT-01/02 and of
the Task/Approval amendment; the F-2 credential decision; any deployment or commissioning act.
**STATUS:** COMPLETE (the bounded move landed on a branch, tested, with controls). Not merged, not
deployed, not accepted.
