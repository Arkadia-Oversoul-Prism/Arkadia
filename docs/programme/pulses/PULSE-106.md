# Pulse 106 — `main` did not import, and the revision production serves is nine commits behind it

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 106
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — a broken build pipeline outranks new capability
**Directive §J report:** section 6

---

## 1. Pulse-start re-verification (nothing inherited)

| Claim inherited from pulse 105 | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `08898620` | `git/ref/heads/main` + local `rev-parse` | **superseded** — `c49f6e6d` (9 commits later) |
| Arkadia open PRs = 7 (#914–#920) | `pulls?state=open` | **superseded** — **2** (#924, #926), both drafts |
| Media OS `main` = `93acb10f`, #30 open | `git/ref/heads/main` | **unchanged** — `93acb10f`, #30 open, draft |
| Farm OS `main` = `8c6c6ac`, #28/#29 open | `git/ref/heads/main` | **unchanged** — `8c6c6ac`, #28 and #29 open, both drafts |
| Register on `main` reaches §19 (pulse 98) | `grep '^## '` | **unchanged** — pulses 99–105 append on their own branches |

The queue is **four drafts, zero ready-for-review**, and `main` carries **one** open engineering
defect that outranks all of them.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security — F-2 dev-mode JWT verification | **No.** Authorization-model change, reserved to the owner. |
| 2 | Architectural — CONTRACT-01/02 ratification | No — owner authority. |
| 3 | **Broken build pipeline — `main` does not import** | **Yes.** Measured below. Nothing claimed it. |
| 4 | Missing universal capabilities (EVENT/PERSON surfaces) | No — it *depends* on rank 3; nothing can be measured until the app imports. |
| 5 | Missing integration contracts | No — pulse 105 executed the Farm proof; Media half is recorded. |
| 6 | Incomplete product workflows | No — claimed by Media #30, Farm #28/#29. |

Rank 3 was taken because it is the highest-ranked free item **and** because rank 4 is not
measurable while it stands: 35 test modules could not collect.

## 3. The measurement, first

`python -m py_compile solspire/platform_workspace_router.py`

```
File "solspire/platform_workspace_router.py", line 1554
    @router.post(".../assets/{asset_id}/maintenance")
SyntaxError: expected 'except' or 'finally' block
```

**One** syntax error across **956** tracked Python files — the defect is scoped, not systemic.

`git log` traces it to `059d01af` (PR #917, "Bind the universal EVENT entity"). That commit
added `record_event` with a `try:` body and **no** `except`, and the next route decorator landed
inside the `try`. `git log -S"except WorkspaceError as exc:"` does **not** list it, so the clause
was never written rather than deleted — the commit is incomplete, not a bad merge resolution.

`commits/059d01af/check-runs` shows the commit merged with **12 failing checks**, `boot-syntax`
among them. The guard worked. Nothing required it to pass: all three repositories have no branch
protection and no ruleset. That is the governance finding AO-INTEGRITY-01 (#924) already recorded;
it is not repaired here and is not repairable by an agent.

## 4. The bounded move

**Restore `main`'s importability, and remove the two undefined globals the same commit left in the
same handler so the repaired route is not a runtime landmine.**

### 4.1 The clause alone is not enough

Restoring `except WorkspaceError as exc: _raise(exc)` makes the module compile. It does not make
the handler work. Two names the handler references were never defined anywhere in the repository:

| Name | Referenced at | Defined |
| --- | --- | --- |
| `_events` | `platform_workspace_router.py:1546` | nowhere |
| `CreateEventBody` | `platform_workspace_router.py:1536` | nowhere |

`tests/test_python_global_reference_integrity.py` catches the first. **Nothing caught the second**,
and the reason is worth stating precisely: `CreateEventBody` appears only as a *type annotation*,
and the module uses `from __future__ import annotations`, so it is a string that is never a
runtime name load. FastAPI could not resolve it and did not fail — it **silently bound the request
body as a query parameter named `body`**.

Reproduced on a synthetic router, exactly:

```
synthetic body params: []
synthetic query params: ['body']
```

So the published operation would have answered `422` with `{"field":"query.body"}` for every
caller that correctly sent a JSON body. The route existed, compiled, imported, and could not be
used. `compile()` passes, the global-reference guard passes, and the route table shows the
operation. **No guard in the repository saw this.**

### 4.2 The change

`solspire/platform_workspace_router.py`, three additions, no route added or removed:

- `except WorkspaceError as exc: _raise(exc)` on `record_event` — the R-01 remediation named by
  AO-INTEGRITY-01 register 06;
- `CreateEventBody` — derived from `PlatformEventManager.create`'s own keyword signature, with
  `extra="forbid"` and the field limits its siblings use, so a client-supplied scope, lifecycle,
  recorder or sequence field is a `422` rather than a silently ignored value;
- `_events()` — the accessor every sibling entity has (`_assets`, `_projects`, `_deliverables`,
  `_resources`), returning the already-imported `get_event_manager()`.

### 4.3 The guard for the class, with a negative control

`tests/test_platform_workspace_router.py` gains `_degraded_bodies()`, which reports every route
that declares a `body` parameter FastAPI bound as something other than a body, and two tests: the
live router must report none, and a synthetic router carrying an unresolvable annotation must be
reported. The negative control runs the detector against **the real file** with the model removed.

## 5. Verification

| Check | Result |
| --- | --- |
| `py_compile` on the router | OK |
| `import api.main` | **OK**, 64 routes (was: `SyntaxError`) |
| boot-syntax + wiring + global-reference | **20 passed** (was 1 failed / 19 passed) |
| `test_platform_workspace_router.py` | **5 passed** (was 3) |
| `test_platform_event_entity.py` | **19 passed / 11 failed** (was 12 passed / 18 failed) |
| Negative control A — `main`'s blob restored | collection **interrupted** by the syntax error |
| Negative control B — `except` kept, model removed | compiles; guard reddens on **exactly** `['POST'] /api/platform/v1/organisation-workspaces/{workspace_id}/events` |
| CP10 mutation boundary judge | **PASS** |
| Route decorators added / removed | **0 / 0** |

### 5.1 Full suite, same environment, both trees

`PYTHONPATH=$PWD/archive/legacy_python python -m pytest tests/ -q -rEf --continue-on-collection-errors`

| Tree | Outcome | Failing/error nodes | Modules that could not collect |
| --- | --- | --- | --- |
| `main` `c49f6e6d` | 121 failed, 6136 passed, 43 skipped, 2 xfailed, 190 errors | **311** | **35** |
| this branch | 35 failed, 6959 passed, 43 skipped, 2 xfailed, 59 errors | **94** | **1** |

**+823 tests execute.** The single remaining uncollectable module is `tests/test_autonomy.py`, the
CE-01 `weaver.autonomy` module-vs-package collision reserved to the sovereign — unchanged by this
pulse.

**The 78 nodes that appear only on this branch are not regressions.** They are pre-existing
defects in modules that could not collect on `main`, so their individual nodes did not exist to be
counted:

| Module | Newly visible nodes |
| --- | --- |
| `test_platform_entity_envelope.py` | 38 |
| `test_platform_person_entity.py` | 27 |
| `test_platform_event_entity.py` | 11 |
| `test_openapi_security_production_contract.py` | 1 |
| `test_openapi_boundary_determinism.py` | 1 |

295 nodes leave the failing set and 78 become visible; the honest statement is "the repair made 34
modules measurable again", not "217 nodes were repaired".

### 5.2 The two OpenAPI failures are pre-existing and now attributable

Both assert that every composed operation has an adjudicated security boundary. The fixture pins
**460** operations; the application serves **451**. This diff adds **zero** route decorators, so
the inventory is unchanged — the gap was unmeasurable on `main` because the schema could not be
built at all.

The nine unserved-but-adjudicated operations name the next move exactly:

```
GET   /api/platform/v1/organisation-workspaces/{workspace_id}/events
GET   /api/platform/v1/organisation-workspaces/{workspace_id}/events/{event_id}
POST  /api/platform/v1/organisation-workspaces/{workspace_id}/events/{event_id}/supersede
POST  /api/platform/v1/organisation-workspaces/{workspace_id}/people
GET   /api/platform/v1/organisation-workspaces/{workspace_id}/people
GET   /api/platform/v1/organisation-workspaces/{workspace_id}/people/{person_id}
PATCH /api/platform/v1/organisation-workspaces/{workspace_id}/people/{person_id}
POST  /api/platform/v1/organisation-workspaces/{workspace_id}/people/{person_id}/deactivate
POST  /api/platform/v1/organisation-workspaces/{workspace_id}/people/{person_id}/reactivate
```

Three are the EVENT read/supersede surface and six are the whole PERSON surface — the two
universal entities whose merges landed their managers and their adjudicated boundaries but not
their routes.

## 6. Deployment boundary (read-only observation)

`GET https://arkadia-qzu4.onrender.com/api/version` returns
`source_revision = 08898620a964f561410e5e600a8e48ca3dc6fc47`, and `/health` returns `200`.

- `08898620` **is** an ancestor of `main`; `main` is **9 commits ahead** of it. The
  `Deployed revision is the pushed revision` check on `main` is `failure` for that reason.
- `08898620` **predates** `059d01af`, so the syntax error **never reached production**. Production
  has been serving a working revision throughout.
- Consequence: `main` was **not deployable**. Deploying `main` as it stood would have reproduced
  the P1-A boot failure exactly. This repair is a precondition for the next deployment, not a
  cosmetic cleanup.

No deployment was performed, requested or prepared. G10 stays open and human-only.

## 7. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**PULSE:** 106
**SANDBOX:** fresh session; `main`, the open queues, CI and the runtime revision re-read before any mutation
**DELIVERABLE:** Arkadia One (Deliverable 1)
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `c49f6e6dd1e72d6aa4fa59670efc06942353ed4e`
**FINAL SHA:** see the branch `fix/ao-integrity-r01-event-except` and its PR
**BOUNDED MOVE:** restore `main`'s importability and the coherence of the `record_event` handler
the same commit left incomplete, with a guard for the silent request-binding degradation that no
existing guard could see.
**IMPLEMENTATION:** `solspire/platform_workspace_router.py` +28 lines (`except` clause,
`CreateEventBody`, `_events()`); `tests/test_platform_workspace_router.py` +56 lines (detector, live
assertion, synthetic negative control). No route added or removed; no migration; no schema change.
**TESTS:** §5. Full suite measured on both trees in this environment.
**CI:** read after the push; G5 is **UNKNOWN** until then, not claimed.
**PR:** `Arkadia-Oversoul-Prism/Arkadia` — draft, base `main`.
**EVIDENCE:** this record and register §33.
**GATES CLOSED:** none.
**GATES OPEN:** G5 (this head); G6 deployed leg (PARTIAL, pulse 105); G7, G8, G9, G10;
CONTRACT-01/02 unratified.
**BLOCKERS:** human merges of Arkadia #924/#926 and this PR, Media #30, Farm #28/#29; branch
protection for `main` (a merge of a 12-red commit is what produced this pulse); deployment
authority for G6's deployed leg and G10; CONTRACT-01/02 ratification; the F-2 decision.
**NEXT PULSE:** mount the **nine adjudicated-but-unserved operations** — the EVENT read/supersede
triple and the six PERSON operations — and bind `EVENT` and `PERSON` in `BOUND_TYPES`. That is the
one move that turns the 460-operation fixture green, closes the two OpenAPI nodes, and clears the
38 envelope and 27 PERSON nodes now visible. It is measurable only because of this pulse.
**AUTHORITY REQUIRED:** merges (human-only under GOV-03/GOV-04); branch protection or required
checks for `main`; deployment authority; CONTRACT-01/02 ratification.
**STATUS:** COMPLETE for the bounded move; no gate closed, nothing merged, nothing deployed.
