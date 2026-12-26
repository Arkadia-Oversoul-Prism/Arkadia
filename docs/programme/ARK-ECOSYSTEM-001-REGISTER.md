# Arkadia Ecosystem Integration Programme — Canonical Register

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Directive form:** OpenHands × Hourly Weaver × Fresh-Sandbox Closure
**Register owner:** Arkadia (`Arkadia-Oversoul-Prism/Arkadia`), canonical location `docs/programme/`
**Last updated:** pulse 01, 2026-12-26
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

Open PRs at pulse start: Arkadia **0**, church-media-os **0**, rhema-farm-os **1** (draft **#7**,
`docs/production-recovery-audit`).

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
| Product registration / installation | CONTRACT-02 | **NOT IMPLEMENTED** | — | no registry, no product scopes |
| Integration authentication + revocation | CONTRACT-02 section 4.2 | **NOT IMPLEMENTED** | — | contract deliberately selects no machine credential |
| Tenant isolation proof across products | CONTRACT-02 | **NOT IMPLEMENTED** | — | no adapter exists to prove it |

Both contracts (`ARKADIA-ORGANISATIONAL-WORKSPACE-CONTRACT-01`,
`ARKADIA-PRODUCT-INTEGRATION-CONTRACTS-02`) still declare **Implementation authority: NONE** and
**HUMAN REVIEW REQUIRED**. Code outran the contracts: the organisation-workspace slice described
in CONTRACT-01 is implemented while CONTRACT-02's section 5 API surface is largely unbuilt. That gap is a
governance finding in its own right (see section 6).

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
| M4 | Product registry and installation (server-enforced, org-scoped) | NOT STARTED |
| M5 | Media OS read-only integration proof | NOT STARTED |
| M6 | Farm OS read-only integration proof | NOT STARTED |
| M7 | Governed cross-product visibility and orchestration | NOT STARTED |

Dependencies: M4 -> M5, M4 -> M6; M5  and  M6 -> M7. M1 human review gates nothing technically but
gates any claim of acceptance for M2/M3.

---

## 4. Gate evidence ledger

| Gate | Status | Evidence |
| --- | --- | --- |
| G1 Architecture | PARTIAL | CONTRACT-01/02 merged; both self-declare PROPOSED and unauthorised for implementation |
| G2 Implementation | PARTIAL | organisation-workspace slice real; product registry, `/me`, adapters absent |
| G3 Security | PARTIAL | workspace tests cover hidden-vs-forbidden, role checks, one-time invitation tokens; **not re-run this pulse** on the platform tree |
| G4 Testing | PARTIAL | Media OS **67/67** locally against real PostgreSQL 17; platform and product domain suites not run this pulse |
| G5 CI | Media OS: CLOSED for PR #11 head `963ae91e` (`CI` pass, `validate` pass). Arkadia `main` green (samples). Farm OS `main` green | see section 5 |
| G6 Integration | OPEN | no adapter exists |
| G7 Operational acceptance | OPEN | no authorised identity has exercised an integrated workflow |
| G8 Documentation | PARTIAL | contracts + this register; no adapter runbook, no recovery procedure for the platform |
| G9 Human acceptance | OPEN | no owner review recorded |
| G10 Commissioning | OPEN | no deployment or production change requested |

---

## 5. Pulse 01 — 2026-12-26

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

## 6. Blockers, ranked by directive section F

1. **SECURITY / DATA INTEGRITY (open, unspecified):** no product registry exists, therefore no
   scoped, revocable non-human identity exists. Every future adapter would either forward a human
   token or invent trust. CONTRACT-02 section 4.2 explicitly defers selecting a credential format —
   a decision that needs owner sign-off before adapters are built.
2. **GOVERNANCE (open):** CONTRACT-01 and CONTRACT-02 declare "Implementation authority: NONE /
   HUMAN REVIEW REQUIRED", yet the organisation-workspace implementation has landed. The owner
   must either ratify the contracts as the governing design or record divergence. Until then M2/M3
   can be IMPLEMENTED and TESTED but never ACCEPTED.
3. **BROKEN PIPELINE (fixed this pulse, awaiting merge):** Media OS `CI` red since 2026-12-18;
   repaired on PR #11.
4. **ENVIRONMENT (open, human authority):** Vercel **Preview** deployments fail for this project
   because the Preview environment has no `DATABASE_URL`; `next build` refuses to collect page data
   for `/api/auth/demo` (`UnsafeDatabaseError`). Reproduced locally by building without the
   variable. Prior branch commit `ef8c20e8` failed the same way, so this is not attributable to
   PR #11. Fixing it requires Vercel project settings access. Arkadia/Media/Farm previews cannot
   be used as acceptance evidence until this is closed.
5. **MISSING UNIVERSAL CAPABILITY (eligible next):** product registry + installation + revocation
   (M4). Depends only on work already merged.
6. **MISSING INTEGRATION CONTRACT DETAIL:** `/api/platform/v1/me` is specified but unbuilt; the
   adapter-facing surface is otherwise undefined in code.
7. **UNAUDITED PRODUCT SCOPE:** the 13 Media OS domains and the 15 Farm OS domains have not been
   checked against reality in this programme yet; "premium operations" merges are not evidence of
   domain completeness.

Errata on earlier checkpoints: this pulse found **no** open PRs in Arkadia (earlier checkpoints
counted 49–51) and `main` advanced from `fd0a4fdc` to `6bfaa083` with #803–#809 merged. The
programme state is materially different from the 2026-11/12 checkpoints.

---

## 7. Next eligible bounded move

**Pulse 02 — M4, product registry (read-only slice only):** implement server-enforced product
registration and listing at `/api/platform/v1` — product identity, organisation association,
installation state, and revocation — bound to authenticated organisation administrators, with no
machine credential yet and no product adapter. Tests must prove: cross-organisation reads are 404,
non-admin writes are 403, revocation is immediate and audited, and no client-supplied organisation
or role value is trusted. This unblocks both adapters without pre-empting the credential decision.

Prerequisite for any adapter pulse: owner decision on section 6 items 1 and 2.

---

## 8. Human approval requirements

- Merge authority for PR #11 (Media OS CI repair) and this register PR.
- Ratification or rejection of CONTRACT-01 / CONTRACT-02 as governing design (blocker 2).
- Decision on integration credential model for non-human callers (blocker 1).
- Vercel Preview environment configuration (blocker 4) — needs project settings access.
- Any deployment, production data access, or commissioning act (G9, G10).
