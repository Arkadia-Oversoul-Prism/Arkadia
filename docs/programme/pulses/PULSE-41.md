# Pulse 41 — the universal Project entity, so a workspace can enumerate its own work

**Date:** 2026-12-29
**Deliverable:** Arkadia One (Deliverable 1) — universal entity contracts
**Repository changed:** `Arkadia-Oversoul-Prism/Arkadia`
**Programme record:** this repository (`Arkadia-Oversoul-Prism/Arkadia`)
**Authority:** none exercised. No merge, deployment, production data access, credential
change or acceptance. CONTRACT-01 and CONTRACT-02 remain unratified.

---

## 1. Pulse-start re-verification

| Claim inherited from pulse 40's context | How re-measured | Result |
| --- | --- | --- |
| `main` = `accd44b8` | `git ls-remote origin main` | **confirmed** |
| #855 (pulse 39, audit-trail read) is this branch's base at `7f6f8195` | `git log --oneline origin/feat/platform-audit-trail-read-01` | **confirmed** |
| OpenAPI boundary: `main` 390, `security/credential-route-authorization-01` 389, #855 392 | `len(json.load(fixture))` per branch | **confirmed** — and my base measures **392**, so the seven new operations take it to **399** |
| `api/main.py` at its 2600-line budget | `wc -l api/main.py` | **confirmed** — 2600. The route table was not touched |

**Finding — the universal entity list was a stated gap, not a hidden one.** The register and
the foundation acceptance matrix both recorded Project/Task/Approval/Asset/Resource/Production/
Deliverable as absent, and capability 6 ("Workspace and project lifecycle") was `PARTIAL` with
the gap "there is no platform-level project entity". The detector for that gap was
`_no_platform_route("/projects")` — an absence assertion, which is the weakest possible
evidence. It is replaced by two executable journeys in this pulse.

## 2. Move selection

Directive section F ranking applied to the measured blockers:

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security / data-integrity policy: non-human caller identity, entitlement source | No — owner decision |
| 2 | CONTRACT-01 / CONTRACT-02 unratified | No — owner decision |
| 3 | Broken build pipelines: Media OS `main`, Farm OS `main` | No — repairs already open (#20, #14); nothing to add without duplicating them |
| 4 | **Missing universal capability: no platform project entity** | **Yes, and implemented** |
| 5 | Integration contracts — the deployed leg for both adapters (G6) | Blocked on deployment authority |
| 6 | Product acceptance suites tied to the domain lists | Larger than one pulse |
| 7 | Adapter runbook / platform recovery procedure | Documentation-only; directive §A forbids substituting prose for the system |

Rank 4 selected: it is the highest-ranked eligible item whose dependencies (organisation
workspaces, product registry, audit trail) are all merged or in review.

## 3. What was built

`solspire/platform_project_entity.py` (store, schema, domain errors) plus seven operations on
the platform router that is already mounted at `/api/platform/v1`:

| Operation | Authorization |
| --- | --- |
| `GET /organisation-workspaces/{id}/projects` | any ACTIVE member |
| `POST /organisation-workspaces/{id}/projects` | ADMIN or OWNER |
| `GET /organisation-workspaces/{id}/projects/{project_id}` | any ACTIVE member |
| `PATCH .../{project_id}` (rename, `If-Match` required) | ADMIN or OWNER |
| `POST .../{project_id}/suspend` | ADMIN or OWNER |
| `POST .../{project_id}/restore` | ADMIN or OWNER |
| `POST .../{project_id}/archive` | ADMIN or OWNER |

Design decisions that are load-bearing rather than cosmetic:

- **The platform owns identity and lifecycle; the product keeps the work.** A project row has
  no brief, media, cost or harvest field. A product may declare `source_product` +
  `external_ref`; the platform never dereferences it. This is the directive §E boundary
  ("Media OS and Farm OS remain authoritative for their domain records") expressed as a schema
  rather than as a convention, and `test_the_universal_entity_stores_no_product_domain_data`
  asserts it against the live table.
- **A declaration is not an integration.** `source_product` must be a *registered* product,
  *installed* in *that* workspace, and not suspended — otherwise the platform would let a
  project row imply an integration that does not exist. An `external_ref` without a
  `source_product` is rejected, because the platform does not invent the owner of a record.
- **Concealment matches the workspace read path.** A project in another workspace is the same
  `404 WORKSPACE_NOT_FOUND` as an absent one; a suspended workspace fails closed for its own
  administrator; a *suspended project* stays readable, because members are the ones who
  restore it. A refusal that is distinguishable from an absence leaks existence.
- **Lifecycle is a table, not a flag.** `ACTIVE → SUSPENDED → ACTIVE`, `ACTIVE|SUSPENDED →
  ARCHIVED`, and `ARCHIVED` is terminal. Anything else is `409`, so a later route cannot move
  a project into a state the table does not allow.
- **Every mutation is audited through the single `record_audit_event` path**, which means the
  pulse-39 read surface and its hash chain cover these operations with no extra work — and a
  refused mutation writes nothing, so the trail never claims an act that did not happen.

## 4. Two corrections made during implementation, both recorded rather than smoothed over

1. **A nested `include_router` publishes nothing on this FastAPI version.** The first cut put
   the routes in `solspire/platform_project_router.py` and composed it with
   `router.include_router(...)`. Measured: `len([r for r in app.routes if '/projects' in r.path])
   == 0`, because this version keeps an `_IncludedRouter` entry and resolves it later, so the
   derived gates (`_published_routes()`, the anonymous-caller parametrization, the idempotency
   guard) would have seen *nothing*. The routes are declared on the existing router instead.
   This is the same class as the recorded "a guard that is silent on both the defect and its
   absence is not a guard": an operation nobody can enumerate is not published.
2. **`suspend` initially allowed `ARCHIVED → SUSPENDED`**, which contradicts "archive is
   terminal". The lifecycle test caught it; `permitted_from` is now `{"ACTIVE"}`.

## 5. Tests

| Command | Result |
| --- | --- |
| `pytest tests/test_platform_project_entity.py -q` | **15 passed** |
| `pytest tests/test_arkadia_one_foundation_acceptance.py -q` | **66 passed, 1 skipped** |
| platform + architecture regression (8 modules) | **137 passed, 2 skipped** |
| `pytest tests/test_openapi_boundary_determinism.py tests/test_openapi_security_production_contract.py -q` | **5 passed** |
| full suite, `-rEf --continue-on-collection-errors`, both trees | failing/error **node set identical**, 12 nodes, sha256 `650b48ac…` |

`--collect-only` 6398 → 6422 = **+24**, exactly the 15 new module nodes plus the 9 the
foundation acceptance module gains (7 anonymous-caller parametrizations + 2 journeys). The
`+25 passed / -1 skipped` split contains one skip that became a pass; it is **not attributed**
and cannot mask a regression, because no node moved into the failing/error set.

Negative controls (verbatim in `docs/programme/evidence/pulse-41/negative-controls.txt`, each
file restored byte-identically):

| Control | Expected | Measured |
| --- | --- | --- |
| Remove the seven routes | the project detectors redden | **17 failed, 57 passed, 1 skipped** |
| Drop `AND workspace_id=?` from the project read | exactly the two isolation detectors redden | **2 failed** (the two, and only the two) |
| Plant `payload TEXT` in the DDL **and** `_COLUMNS` | the domain-data guard reddens while the column-set equality holds | **1 failed** (the domain-data guard) |
| Positive control on the repaired tree | green | **81 passed, 1 skipped** |

## 6. Gates

| Gate | State | Why |
| --- | --- | --- |
| G1 architecture | **CLOSED for this slice** | No new layer edge: the entity module imports the workspace manager, the audit helper and the product registry, all already used by the platform router. `api/main.py` untouched at its budget. |
| G2 implementation | **CLOSED for this slice** | Seven operations, a durable schema, a lifecycle table, an audit trail. Not a mock: `TestClient` drives the real router against a real SQLite store. |
| G3 security | **CLOSED for this slice, with a stated limit** | Server-enforced authorization at the handler, tenant isolation with an indistinguishable 404, concealment of a suspended workspace, and an anonymous-caller parametrization derived from the live route table. **Limit:** the PostgreSQL leg is not exercised in this sandbox. |
| G4 testing | **CLOSED for this slice** | 15 + 9 nodes, four controls, node-set parity with the base tree. |
| G5 CI | **OPEN at pulse close** | Head pushed; the exact-head check-runs are recorded in `docs/programme/evidence/pulse-41/ci-at-head.txt` and are not extrapolated from a local run. |
| G6 integration | **OPEN** | No product adapter is involved in a project entity. The read-only adapters (#14 / #20) are unchanged, and nothing here proves a deployed leg. |
| G7 operational acceptance | **OPEN** | No authorised test identity has exercised this in a deployed environment. |
| G8 documentation | **PARTIAL** | The entity, its lifecycle and its authorization are recorded here and in register §0.7. CONTRACT-02 does not yet carry a §5.7 for the entity. |
| G9 human acceptance | **OPEN** | Human-only. |
| G10 commissioning | **NOT CLAIMED** | Deployment is not authorised. |

State: **DESIGNED → IMPLEMENTED → TESTED**. Not `ACCEPTED`, not `DELIVERED` (unmerged), not
`COMMISSIONED`.

## 7. Queue composition, measured

`git merge --no-commit --no-ff origin/security/credential-read-authorization-01` in a detached
worktree at `25c74f10` conflicts on **two** paths, both documentation lines:

- `docs/programme/ARK-ECOSYSTEM-001-REGISTER.md` — every pulse appends its own §0.x at the same
  place;
- `tests/test_openapi_boundary_determinism.py` — the count docstring and the `len(live) ==`
  constant.

`tests/fixtures/openapi_auth_boundaries.json` **auto-merges** to 399 entries carrying both
#856's four in-place reclassifications and these seven additions. With both documentation
conflicts resolved (this branch's §0.7 + count 399, #856's reclassification paragraph kept), the
composed tree is **170 passed, 2 skipped** across the platform, credential and OpenAPI guards.

So the Arkadia queue is semantically composable and its only friction is the append-only
register convention. That convention is recorded again here rather than repaired, because
changing it does not help the six branches already using §0.4–§0.7.

## 8. What has NOT changed

CONTRACT-01 and CONTRACT-02 remain unratified, so no deliverable can be `ACCEPTED`; G6's
deployed leg is unmeasured for both products; no authorised identity has exercised a product
workflow; G9 and G10 remain human-only. Eight of the ten universal entities the directive names
(Person, Task, Asset, Resource, Production, Approval, Deliverable — and a shared entity
envelope) still have no contract, which is why capability 8 moves to `PARTIAL` rather than
`PRESENT`. A capability on a branch is not a capability `main` has, and a merge is not an
acceptance.
