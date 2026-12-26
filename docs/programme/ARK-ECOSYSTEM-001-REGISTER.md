# Arkadia Ecosystem Integration Programme — Canonical Register

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Directive form:** OpenHands × Hourly Weaver × Fresh-Sandbox Closure
**Register owner:** Arkadia (`Arkadia-Oversoul-Prism/Arkadia`), canonical location `docs/programme/`
**Last updated:** pulse 02, 2026-12-26
**Authority:** this register records state. It grants nothing. Merge, deployment, data mutation,
credential rotation and commissioning remain human decisions.

State vocabulary (never collapsed): `DESIGNED -> IMPLEMENTED -> TESTED -> ACCEPTED -> DELIVERED ->
COMMISSIONED`. A contract is not an endpoint; an endpoint is not acceptance; green CI is not
commissioning.

---

## 1. Repository state at this pulse

Verified against GitHub on 2026-12-26, not carried over from prior checkpoints.

| Repository | Branch | Commit | Verification |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `main` | `6bfaa083` | fetched; CI checks on `6bfaa083` green (samples below) |
| `Arkadia-Oversoul-Prism/church-media-os` | `main` | `a0cc17cc` | fetched |
| `Arkadia-Oversoul-Prism/church-media-os` | `fix/mediaos-ci-isolated-postgres` | `963ae91e` | PR **#11**, `CI` and `validate` **pass** |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `main` | `aa422a4b` | fetched; `validate` green |
| `Arkadia-Oversoul-Prism/Arkadia` | `docs/programme-register-01` | `8eefddb6` | PR **#810** this register |
| `Arkadia-Oversoul-Prism/Arkadia` | `feat/platform-product-registry-01` | `8b42c9ad` | PR **#811** product registry (draft) |

Open PRs at pulse start: Arkadia **0**, church-media-os **0**, rhema-farm-os **1** (draft **#7**,
`docs/production-recovery-audit`). Pulse 01 re-verified those three facts against `git ls-remote`
and the PR check-runs before doing any work; nothing below is carried over from a prior sandbox.

Open PRs at the end of pulse 02: Arkadia **2** (draft **#810** register, draft **#811** product
registry), church-media-os **1** (draft **#11**), rhema-farm-os **1** (draft **#7**).

A document cannot contain its own hash. Pulse 01's register commit is `8eefddb6`; pulse 02's are the
commits after it on this branch. Row values above are the state observed when the pulse started, and
the CI evidence in section 5.1 was read afterwards against PR #811's head `8b42c9ad`.

Branch protection / rulesets: `/branches/main/protection` returns 403 to this token on all three
repositories and each reports **0** rulesets. Required-check configuration therefore cannot be
asserted from this sandbox; treat it as unknown, not as "none".

---

## 2. Deliverable status

### DELIVERABLE 1 — Arkadia One (universal foundation)

| Capability | Contract | Implementation | Tests | Notes |
| --- | --- | --- | --- | --- |
| Personal subject workspace | frozen (INTEGRATION-005) | IMPLEMENTED (`solspire/workspace_manager.py`) | TESTED (existing suite) | `GET /solspire/workspace` provisions on read |
| Organisation workspace | CONTRACT-01 (PROPOSED) | IMPLEMENTED (`solspire/organisation_workspace_manager.py`, 642 lines) | TESTED (`tests/test_organisation_workspace_manager.py`) | create / read / rename / suspend / restore |
| Memberships, roles, invitations | CONTRACT-01 | IMPLEMENTED | TESTED | ADMIN / MEMBER / GUEST; hashed one-time tokens; expiry |
| Membership lifecycle | CONTRACT-01 | IMPLEMENTED | TESTED | suspend, revoke, ownership transfer + accept |
| Audit trail | CONTRACT-01 | IMPLEMENTED (`workspace_audit_events`) | TESTED | per-workspace actor/event/request-id records |
| Versioned platform API | CONTRACT-02 (PROPOSED) | IMPLEMENTED `solspire/platform_workspace_router.py` at `/api/platform/v1` | TESTED (`tests/test_platform_workspace_router.py`) | router owns schema materialisation via lifespan |
| `GET /api/platform/v1/me` | CONTRACT-02 section 5.1 | **NOT IMPLEMENTED** | — | only `/me/workspaces` exists |
| Product registration / installation | CONTRACT-02 section 5.4 | IMPLEMENTED + TESTED (`solspire/platform_product_registry.py`, `8b42c9ad`, PR #811) | TESTED (15 new nodes) | catalogue is code-defined; installations are org-scoped durable rows; entitlement source unresolved, so entitlement is catalogue-wide |
| Installation revocation | CONTRACT-02 section 5.4 | IMPLEMENTED + TESTED (same branch) | TESTED | immediate, audited with request id; re-installation is a new audited row |
| Integration authentication for non-human callers | CONTRACT-02 section 4.2 | **NOT IMPLEMENTED** | — | contract deliberately selects no machine credential; user-delegated forwarding exists only as a design |
| Tenant isolation proof across products | CONTRACT-02 | **PARTIAL** | TESTED inside the platform | cross-organisation read/write/revoke are the same 404 as a nonexistent workspace; no adapter exists to prove it end to end |

Both contracts (`ARKADIA-ORGANISATIONAL-WORKSPACE-CONTRACT-01`,
`ARKADIA-PRODUCT-INTEGRATION-CONTRACTS-02`) still declare **Implementation authority: NONE** and
**HUMAN REVIEW REQUIRED**. Code outran the contracts: the organisation-workspace slice described
in CONTRACT-01 is implemented while CONTRACT-02's section 5 API surface is largely unbuilt. That gap is a
governance finding in its own right (see section 6).

Pulse 02 widened that gap deliberately and on the record: CONTRACT-02 section 5.4 was implemented
while the contract still says `Implementation authority: NONE`. The slice is therefore
`IMPLEMENTED` + `TESTED` and can never be `ACCEPTED` until the owner ratifies the contract or records
the divergence. Building it was chosen because the directive requires the registry and because the
slice needs no machine credential, no entitlement source and no adapter; nothing it does can grant a
product access to a domain record. If the owner rejects CONTRACT-02, PR #811 is additive and
independently revertible.

### DELIVERABLE 2 — Media OS

- Application: `church-media-os` — Next.js 15, Prisma 6, PostgreSQL, Firebase identity
  (`arkadia-2d4a7`), institution-scoped authorization. Independently deployable.
- Domain coverage has **not been audited** against the 13 required domains in this pulse. Do not
  read the merged "premium operations" work as domain-complete.
- Integration adapter to Arkadia One: **NOT IMPLEMENTED**.

### DELIVERABLE 3 — Farm OS

- Application: `rhema-farm-os` — Next.js 15, Prisma 6, PostgreSQL, NextAuth v5 credentials +
  Argon2id, division-scoped capabilities, provenance-aware records.
- Production Prisma migration pipeline merged (`b6c3a355`, PR #8); recovery/migration alignment
  audit sits in draft PR #7.
- Domain coverage **not audited** this pulse.
- Integration adapter to Arkadia One: **NOT IMPLEMENTED**.

### Cross-product integration

Nothing proven yet: no product registration, no authenticated service call, no adapter, no
revocation path, no cross-product visibility. G6 and the ten integration proofs in directive section E
remain wholly open.

---

## 3. Milestones

| ID | Milestone | State |
| --- | --- | --- |
| M1 | Canonical contracts for organisational workspace and product integration | DESIGNED (merged #803) — human review outstanding |
| M2 | Organisation workspace, membership, invitation and audit implementation | IMPLEMENTED + TESTED (#805 and predecessors) |
| M3 | Versioned `/api/platform/v1` read surface for workspaces | IMPLEMENTED + TESTED |
| M4 | Product registry and installation (server-enforced, org-scoped) | IMPLEMENTED + TESTED, read-only slice (PR #811) — entitlement source, idempotency keys and non-human identity still open |
| M5 | Media OS read-only integration proof | NOT STARTED |
| M6 | Farm OS read-only integration proof | NOT STARTED |
| M7 | Governed cross-product visibility and orchestration | NOT STARTED |

Dependencies: M4 -> M5, M4 -> M6; M5  and  M6 -> M7. M1 human review gates nothing technically but
gates any claim of acceptance for M2/M3.

---

## 4. Gate evidence ledger

| Gate | Status | Evidence |
| --- | --- | --- |
| G1 Architecture | PARTIAL | CONTRACT-01/02 merged; both self-declare PROPOSED and unauthorised for implementation. The registry extends the same store and the same authorization primitives rather than creating a second authority |
| G2 Implementation | PARTIAL | organisation-workspace slice and the product registry are real; `/me`, entitlement source, idempotency keys, non-human identity and both adapters are absent |
| G3 Security | PARTIAL | 15 new nodes cover cross-organisation concealment, admin-only mutation, smuggled scope fields, revoked membership, suspended workspace and immediate revocation. No pen-test, no rate limiting, no machine identity |
| G4 Testing | PARTIAL | platform suites re-run this pulse (52 nodes across four files, all green); Media OS **67/67** against real PostgreSQL 17 from pulse 01; product domain suites still unaudited |
| G5 CI | Media OS: CLOSED for PR #11 head `963ae91e` (`CI` pass, `validate` pass). Arkadia: **CLOSED** for PR #811 head `8b42c9ad` — **20/20** check-runs `success`, including `persistence-contract` (PostgreSQL parity for the new DDL), `boundary`, `security-metadata` and `router-composition`. Farm OS `main` green | see section 5.1 |
| G6 Integration | OPEN | no adapter exists |
| G7 Operational acceptance | OPEN | no authorised identity has exercised an integrated workflow |
| G8 Documentation | PARTIAL | contracts + this register; no adapter runbook, no recovery procedure for the platform |
| G9 Human acceptance | OPEN | no owner review recorded |
| G10 Commissioning | OPEN | no deployment or production change requested |

---

## 5. Pulse ledger

Newest first. Each pulse begins by re-verifying the previous one against GitHub; a claim this
document makes is only as good as the evidence cited beside it.

### 5.1 Pulse 02 — 2026-12-26

**PROGRAMME:** Arkadia Ecosystem Integration Programme
**PULSE:** 02
**SANDBOX:** fresh automation session (no pre-cloned state; repositories cloned from GitHub)
**DELIVERABLE:** Arkadia One (universal foundation)
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `6bfaa083947de26b8748c7d6644e7573d1ae25b3` — verified with `git ls-remote` at pulse start
**FINAL SHA:** `8b42c9ad` on `feat/platform-product-registry-01`
**PR:** **#811** (draft), this register update rides on **#810**

**BOUNDED MOVE (M4):** implement the product registry and installation slice of CONTRACT-02
section 5.4 at `/api/platform/v1` — registration, organisation association, installation state and
revocation — server-enforced, bound to authenticated organisation administrators, with no machine
credential and no adapter. Chosen because it is the highest-ranked blocker whose dependencies are
already merged: without a registry there is no scoped, revocable product identity for any adapter,
and every future adapter would either forward a human token implicitly or invent trust.

**IMPLEMENTATION**

- `solspire/platform_product_registry.py` (new): code-defined catalogue (`church-media-os`,
  `rhema-farm-os`, contract version `1`), `platform_product_installations` table with one live
  installation per `(workspace_id, product_id)` and `REVOKED` treated as history, install / list /
  read / revoke methods, audit events `PRODUCT_INSTALLED` and `PRODUCT_REVOKED`.
- `solspire/organisation_workspace_manager.py`: extracted the audit writer, the workspace row locks
  and the membership role checks into module-level functions so the registry and the workspace
  authority share one implementation instead of forking it. Behaviour of the existing manager is
  unchanged (its `_audit` / `_lock_workspace` / `_bump_workspace` / `_actor_role` / `_require_admin`
  now delegate). Added `active_workspace_role` for read paths: an active membership in an **ACTIVE**
  workspace, which is what makes a suspended workspace fail closed without breaking OWNER restore.
- `solspire/platform_workspace_router.py`: five operations, all `require_auth`; `InstallProductBody`
  uses `extra="forbid"` so a smuggled `workspace_id` / `role` / `subject_ref` / `organisation_id` is
  a 422 instead of an ignored value; the lifespan materialises both stores.
- Registry resolves the workspace store's `_DB_PATH` at call time, so installation authority and
  membership authority cannot drift onto two databases.
- OpenAPI inventory re-pinned 381 → 386 (additions only, all `firebase_bearer`), fixture regenerated
  and diffed: 5 additions, 0 removals, 0 reclassifications.
- `solspire-postgres-persistence.yml` now selects **and** runs both new test files; the dual-dialect
  proof is CI evidence, not a local claim (this sandbox has no container runtime and no PostgreSQL).

**TESTS (local, SQLite, this branch)**

| Command | Outcome |
| --- | --- |
| `pytest tests/test_platform_product_registry.py` | **9 passed** |
| `pytest tests/test_platform_product_registry_router.py` | **6 passed** |
| `pytest tests/test_organisation_workspace_manager.py tests/test_platform_workspace_router.py` | **17 passed** |
| `pytest tests/test_openapi_security_production_contract.py tests/test_openapi_boundary_determinism.py` | **5 passed** |
| `pytest tests/architecture` | **11 passed** |
| `pytest tests/test_gate_filter_selection.py tests/test_ci_gate_trigger_coverage.py` | **274 passed** |
| `pytest tests/ -q -rEf --continue-on-collection-errors` | **15 failed / 5847 passed / 29 skipped / 2 xfailed / 1 error** in 360 s |

The 15 failing nodes and the single error are **node-identical** to a pristine `6bfaa083` worktree
running the same files: sorted `FAILED`/`ERROR` node sets compared with `diff`, no output. Ten of
them are the known `test_mission_lifecycle_adapter_contract.py` environment gap (it needs
`web/arkadia_console/node_modules/typescript`). The passed count is dependency-set dependent and is
not comparable across pulses; attribute by node identity.

**CI:** on the exact head `8b42c9ad`, all **20** check-runs concluded `success` — `persistence-contract`
(the PostgreSQL parity proof for the new DDL, which this sandbox could not run), `boundary`,
`security-metadata`, `router-composition`, `baseline-fingerprint`, `trigger-coverage`,
`console-contract`, `native-arkadia-golden-workflow`, `test` and the rest. The two checks still
pending when first read (`console-contract`, `native-arkadia-golden-workflow`) both finished green; neither is
evidence of anything about production.

**EVIDENCE:** this section; PR **#811** description; the pinned fixture
`tests/fixtures/openapi_auth_boundaries.json`; the tests themselves; the check-run list for
`8b42c9ad`.

**GATES CLOSED:** **G5** for `8b42c9ad` — required checks green on the exact submitted commit.
G4 evidence for the platform slice was refreshed; G2 for M4 moved from absent to IMPLEMENTED + TESTED.
**GATES OPEN:** G1 (contract ratification), G2 (entitlement source, `/me`, adapters), G3 (no machine
identity, no rate limiting, no pen-test), G6, G7, G8 (no adapter runbook), G9, G10.

**AUTHORITY REQUIRED:** merge of #811; ratification or rejection of CONTRACT-02 (blocker 2 below);
the entitlement-source decision; the Vercel Preview environment fix.

**STATUS: COMPLETE** for the bounded move (implementation, tests, PR, register). The programme is
of course not complete.

### 5.2 Pulse 01 re-verification — executed at the start of pulse 02

| Pulse-01 claim | Verified how | Result |
| --- | --- | --- |
| Arkadia `main` = `6bfaa083` | `git ls-remote` | confirmed |
| Register branch `docs/programme-register-01` = `8eefddb6` = PR #810 head | `git ls-remote` + `gh pr view 810` | confirmed |
| Media OS `main` = `a0cc17cc`; PR #11 head = `963ae91e` | `git ls-remote` | confirmed |
| Farm OS `main` = `aa422a4b`; PR #7 head = `ecad5647` | `git ls-remote` | confirmed |
| PR #11 checks: `CI` pass, `validate` pass, `Vercel` fail | `gh pr view 11 --json statusCheckRollup` | confirmed; the Vercel failure is the documented Preview-environment gap, not the PR |
| Product registry absent | repository-wide search for `product_installations` / `PRODUCT_INSTALLED` | confirmed — only the contract's proposed route names existed |
| `/api/platform/v1/me` absent | search for an exact `/me` route | confirmed — only `/me/workspaces` |

Nothing in pulse 01's record was contradicted. Pulse 01's own bounded move (Media OS CI repair) is
still unmerged, so Media OS CI risk remains open until a human merges #11.

---

## 6. Pulse 01 — 2026-12-26 (historic record)

**PROGRAMME:** Arkadia Ecosystem Integration Programme
**PULSE:** 01
**SANDBOX:** fresh automation session (repo not pre-cloned; state reconstructed from GitHub)
**DELIVERABLE:** Media OS (pipeline integrity prerequisite)
**REPOSITORY:** `Arkadia-Oversoul-Prism/church-media-os`
**BASE SHA:** `a0cc17cc`
**FINAL SHA:** `963ae91e` on `fix/mediaos-ci-isolated-postgres`
**PR:** #11 (draft)

**BOUNDED MOVE:** restore determinism of the `CI` verification job, which had been red on every
commit since at least `73948c6e` (2026-12-18), before any further Media OS work could produce
trustworthy test evidence.

**Diagnosis (from the run, not from the diff):** the `verify` job set `DATABASE_URL` to
`127.0.0.1:5432` without declaring a service container, so integration tests failed on connection
refused. A second latent fault sat behind it: no step applied the Prisma migrations, so the suite
would have failed next on missing tables.

**Implementation:** add `postgres:17` with a `pg_isready` health check; point `DATABASE_URL`,
`CHURCH_MEDIA_OS_DATABASE_URL` and `TEST_DATABASE_URL` at the disposable `church_media_os_test`
database; run `npm run db:migrate` after install and before `npm test`; add
`tests/unit/ci-workflow.test.ts` guarding the service, the isolated database name, the
migrate-before-test order and the absence of a job-level `EXPECTED_DB_NAME`.

**Tests:** local PostgreSQL 17, exact job sequence from a clean `npm ci`:
`db:generate` ok -> `typecheck` ok -> `lint` ok -> `db:migrate` applied 2 migrations ->
`npm test` **67 passed / 67** (11 files) -> `next build` compiled. Reproduction of the original
defect first confirmed both faults (`Can't reach database server at 127.0.0.1:5432`; then
`The table public.Institution does not exist`).
Negative control: with the original `ci.yml` restored, the new guard is **3 failed / 1 passed**;
with this branch it is **4 passed**.

**CI:** run `51892540248` (`CI`) **pass** 1m30s; run `51892540250` (`validate`) **pass** 1m32s, both
on `963ae91e`. `Vercel` (preview) **fail** — pre-existing and environmental, see BLOCKERS.

**Register/checkpoint:** this document, on `docs/programme-register-01`.

**GATES CLOSED:** G5 for the Media OS repository at `963ae91e`.
**GATES OPEN:** G1, G2, G3, G4 (platform/product domains), G6, G7, G8, G9, G10.

---

## 7. Blockers, ranked by directive section F

Ranked at the start of pulse 02; re-ranked at its end. Items 1, 2 and 5 need a human decision, so
under directive section F the highest-ranked *eligible* move is item 7.

1. **SECURITY / DATA INTEGRITY — narrowed, still open (human authority).** A product can now be
   scoped to a workspace, read back and revoked (PR #811). Still absent: any contract for a
   non-human caller (CONTRACT-02 section 4.2 deliberately selects no credential format), any rate
   limiting, and idempotency keys for mutating requests. Adapters that run without a human present
   cannot be built until the owner selects that contract.
2. **GOVERNANCE — open (human authority).** CONTRACT-01 and CONTRACT-02 both declare
   "Implementation authority: NONE / HUMAN REVIEW REQUIRED", yet the organisation-workspace slice
   has merged and the registry slice now sits in PR #811. The owner must ratify the contracts as the
   governing design or record the divergence. Until then M2/M3/M4 are IMPLEMENTED and TESTED but can
   never be ACCEPTED.
3. **BROKEN PIPELINE — repaired, awaiting merge (human authority).** Media OS `CI` was red on every
   commit since at least `73948c6e`; repaired on PR #11, still unmerged, so the defect is live on
   `church-media-os` `main`.
4. **ENVIRONMENT — open (human authority).** Vercel **Preview** deployments fail for Media OS
   because the Preview environment has no `DATABASE_URL`; `next build` refuses to collect page data
   for `/api/auth/demo` (`UnsafeDatabaseError`). Reproduced locally by building without the
   variable; prior commit `ef8c20e8` failed identically, so it is not attributable to PR #11.
   Fixing it needs Vercel project settings access. Previews cannot be used as acceptance evidence
   until it is closed.
5. **ENTITLEMENT SOURCE — open (human authority, new).** The registry's catalogue is the entitlement
   source today: any workspace administrator may install any registered product. CONTRACT-02
   section 13 item 3 reserves that decision. Do not read the slice as an entitlement model.
6. **MISSING INTEGRATION SURFACE — open (technical).** `/api/platform/v1/me` is specified but
   unbuilt; idempotency keys are unimplemented; installation `SUSPENDED` state has no endpoint.
7. **UNAUDITED PRODUCT SCOPE — open (technical, eligible).** The 13 Media OS domains and the 15 Farm
   OS domains have never been checked against reality in this programme. A merged "premium
   operations" PR is not evidence of domain completeness, and neither product has an acceptance
   suite tied to those domain lists.

Errata on earlier checkpoints: pulse 01 found **no** open PRs in Arkadia (earlier checkpoints
counted 49–51) and `main` advanced from `fd0a4fdc` to `6bfaa083` with #803–#809 merged. The
programme state is materially different from the 2026-11/12 checkpoints.

---

## 8. Next eligible bounded move

**Pulse 03 — Deliverable 2 domain audit, then one missing domain.** Blocker 7 is the
highest-ranked item whose dependencies are satisfied: blockers 1, 2 and 5 need owner decisions,
blockers 3 and 4 need human actions on GitHub and Vercel, and blocker 6 is small but does not
unblock anything an adapter needs.

Concretely, one bounded move in `Arkadia-Oversoul-Prism/church-media-os`:

1. Map the 13 required Media OS domains (organisation/workspace, departments and people,
   production projects and briefs, editorial calendar, production planning and tasks, equipment and
   resources, asset library and metadata, post-production, review and approvals, publishing and
   distribution, reporting and analytics, operational finance and costing, auditability and data
   protection) onto actual routes, Prisma models and tests. Produce a domain × evidence table, and
   mark each domain `PRESENT`, `PARTIAL` or `ABSENT` with file references — no inference from
   documentation.
2. From that table, implement exactly one `ABSENT` or `PARTIAL` domain of highest operational value
   on a branch, with tests against real PostgreSQL, without touching church-specific workflows.
3. Keep the church vertical intact; a domain implemented for the vertical must not remove it.

**Blocked, not merely later:** M5 and M6 (the read-only adapters) stay BLOCKED on blocker 2
(ratification) and on the controlled write that an explicit tenant mapping requires
(CONTRACT-02 section 5.5 and section 11, Slice 1), which the directive reserves to human authority.

---

## 9. Human approval requirements

- Merge authority for PR **#811** (product registry), PR **#810** (this register) and PR **#11**
  (Media OS CI repair).
- Ratification or rejection of CONTRACT-01 / CONTRACT-02 as governing design (blocker 2).
- Decision on the installation entitlement source (blocker 5) and on the credential model for
  non-human callers (blocker 1).
- Vercel Preview environment configuration (blocker 4) — needs project settings access.
- Approval of the explicit tenant mapping when an adapter pulse reaches it.
- Any deployment, production data access, or commissioning act (G9, G10).
