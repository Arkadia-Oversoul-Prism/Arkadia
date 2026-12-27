# Arkadia Ecosystem Integration Programme — Canonical Register

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Directive form:** OpenHands × Hourly Weaver × Fresh-Sandbox Closure
**Register owner:** Arkadia (`Arkadia-Oversoul-Prism/Arkadia`), canonical location `docs/programme/`
**Last updated:** pulse 05 (Media OS review/approval domain), 2026-12-27
**Authority:** this register records state. It grants nothing. Merge, deployment, data mutation,
credential rotation and commissioning remain human decisions.

State vocabulary (never collapsed): `DESIGNED -> IMPLEMENTED -> TESTED -> ACCEPTED -> DELIVERED ->
COMMISSIONED`. A contract is not an endpoint; an endpoint is not acceptance; green CI is not
commissioning.

---

## 1. Repository state at this pulse

Verified against GitHub on 2026-12-27 by pulse 05 (`git ls-remote` + `gh pr list`), not carried over
from prior checkpoints.

| Repository | Branch | Commit | Verification |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `main` | `a64b7a9c` | advanced by #814 and a mobile fix after `3f74ac9e` |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `main` | `241ae03c` | advanced from `aa422a4b` |
| `Arkadia-Oversoul-Prism/church-media-os` | `main` | `f53fe438` | #11 merged; `CI` and validation **success** on main |
| `Arkadia-Oversoul-Prism/Arkadia` | `feat/platform-product-registry-01` | `8b42c9ad` | PR **#811** — **MERGED** as `5c549348` |
| `Arkadia-Oversoul-Prism/Arkadia` | `feat/platform-identity-introspection-01` | `8bba4464` | PR **#812** — **MERGED** as `3f74ac9e` (rebased; original head `1d6340b4`) |
| `Arkadia-Oversoul-Prism/Arkadia` | `feat/platform-idempotency-01` | `39d665cb` | PR **#813** — draft, **open**, 2 commits behind `main` |
| `Arkadia-Oversoul-Prism/church-media-os` | `feat/mediaos-review-approval-domain` | `fded572` | PR **#12** — draft, **open**, this pulse |

Open PRs at pulse-05 start: Arkadia **1** (draft **#813**), church-media-os **0**, rhema-farm-os
**1** (draft **#7**). All three facts were re-read from `gh pr list` and `git ls-remote` at pulse
start; nothing in this section is carried over from a previous sandbox.

**Finding — the register's currency depends on an unmerged PR.** Pulse 04 recorded its own work in
this document *on the `feat/platform-idempotency-01` branch*, so `main`'s copy still describes pulse
03b while #813 is open. Anyone reading `main` therefore reads a register that is one pulse behind the
programme. Pulse 05 read the branch copy (`git show origin/feat/platform-idempotency-01:docs/...`) to
reconstruct pulse 04 and states the gap here instead of silently "correcting" it: until #813 merges,
`main` is not the current register.

**#813's check-runs on `39d665cb`:** 17 `success`, 1 `skipped` (`native-arkadia-golden-workflow`), 2
`failure` (`beta-beta-01-english`, `bundle-beta-evidence`). Both failures belong to the
`N-ATLAS external beta validation` workflow, which this register already classifies as a property of
the live external provider rather than of the tree (§5.2). Pulse 05 did not re-verify that
classification and does not claim #813 is green: G5 for #813 is **UNKNOWN** at this revision.

**Sandbox environment hazard, recorded because it will recur.** This automation sandbox injects
`DATABASE_URL` *and* `TEST_DATABASE_URL` pointing at an unrelated database. Church Media OS's
`src/lib/db/safety.ts` correctly refuses it (`Refusing to use database "personal_writer"`), so the
suite and `db:migrate` must be run with both variables unset (`env -u DATABASE_URL -u
TEST_DATABASE_URL …`) so the repository's own `.env` applies. PostgreSQL 17 for the tests was run as
a disposable `postgres:17` container via `sudo docker` (the daemon is not started by default). None
of this touches a real database. Pulse 03 re-verified pulse 02's claims with `git ls-remote`
and the check-run APIs before doing any work: `main` `6bfaa083`, #810 `a10e468f`, #811 `8b42c9ad`
with **20/20** check-runs `success`, Media `main` `a0cc17cc` with its known failing `CI` run,
PR **#11** head `963ae91e` green, Farm `main` `aa422a4b`, PR **#7** head `ecad5647`. Nothing in
pulse 02's record was contradicted.

A document cannot contain its own hash. Pulse 01's register commit is `8eefddb6`; pulse 02's are the
commits after it on this branch. Row values above are the state observed when the pulse started, and
the CI evidence in section 5.3 was read afterwards against PR #811's head `8b42c9ad`.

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
| `GET /api/platform/v1/me` | CONTRACT-02 section 5.1 | IMPLEMENTED + TESTED (`solspire/platform_workspace_router.py`, `1d6340b4`, PR #812) | TESTED (13 new nodes) | canonical serialization frozen to `canonical_subject_ref()` — the key `workspace_memberships` uses — so introspection cannot hand out an unresolvable reference |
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
- Integration adapter to Arkadia One: **NOT IMPLEMENTED**.

**Domain audit (pulse 05, measured against `f53fe438`).** Each row cites the artefact the claim
rests on. `PRESENT` means a model *and* a server-side path *and* a test exist; `PARTIAL` means some of
those are missing; `ABSENT` means the domain has no model at all. Nothing here is inferred from the
merged "premium operations" work or from page copy.

| # | Required domain | State | Evidence |
| --- | --- | --- | --- |
| 1 | Organisation and workspace management | PRESENT | `Institution`, `Membership`, `Role` models; `src/lib/auth/context.ts`; `app/setup`; `tests/integration/authorization.test.ts`. One institution per user (`User.activeInstitutionId`) — there is no multi-workspace switcher |
| 2 | Departments, people, teams and permissions | PRESENT | `Department`, `User`, `Membership`, `Role`; `src/lib/auth/policy.ts` (35 permissions × 5 roles); `app/(app)/volunteers`, `app/(app)/settings` |
| 3 | Production projects and briefs | PARTIAL | `Service` (a service *event*) + `ProductionTask`; `app/actions/production.ts`. **No project or brief entity**: nothing carries a creative brief, deliverables or a project lifecycle |
| 4 | Editorial calendars and scheduling | ABSENT | `grep -rn calendar src/app` matches only the page eyebrow "Service calendar" over a service list. Scheduling exists only as `PublishingStatus.SCHEDULED` (an unused enum value); there is no calendar model or scheduling surface |
| 5 | Production planning and task management | PRESENT | `ProductionTask`, `TaskNote`; `src/lib/domain/tasks.ts`; `tests/integration/tasks.test.ts` |
| 6 | Equipment and resource management | PRESENT | `Equipment`, `EquipmentCustody`, `MaintenanceRecord`, `Incident`, `ServiceEquipment`; `src/lib/domain/equipment.ts`; `tests/integration/equipment.test.ts` |
| 7 | Media asset library and metadata | PRESENT | `MediaAsset`, `MediaVersion`; `src/lib/domain/media.ts`; storage drivers (`src/lib/storage/{local,s3}.ts`); `app/api/files/[versionId]`; `tests/integration/media.test.ts` |
| 8 | Post-production workflows | PARTIAL | Version upload with a note, re-entry to `REVIEW`, immutable original (`addMediaVersion`). No editing/render stage tracking, no review-to-render handoff |
| 9 | Review, revision and approvals | **PRESENT after PR #12** (was PARTIAL) | Before: `MediaLifecycle.REVIEW/APPROVED` plus an `approvedById`/`approvedAt` stamp only — no decision record, no rationale, no route back to the author. After: `MediaReview` bound to the reviewed `MediaVersion`, mandatory rationale for change requests, append-only history, `tests/integration/media-review.test.ts` (11 nodes) |
| 10 | Publishing and distribution integrations | ABSENT | `PublishingStatus` and the `PUBLISHED` transition only. No channel, destination, schedule or distribution adapter; nothing leaves the system |
| 11 | Reporting and analytics | PRESENT (operational), PARTIAL (analytics) | `src/lib/domain/reports.ts`, `app/(app)/reports` — completion, equipment condition, incidents, participation, media lifecycle, plus an explicit "what these reports do not measure" panel. No time-series/trend analysis |
| 12 | Operational finance and costing | ABSENT | No `budget`, `cost` or `finance` model in `prisma/schema.prisma`; `Institution.currency` is the only money-adjacent field |
| 13 | Auditability and data protection | PRESENT (audit), PARTIAL (protection) | `ActivityEvent` + `src/lib/activity.ts` written inside the same transaction as every mutation; `canViewContactDetails` restricts personal contact data by role. No retention, export or erasure policy |

Summary: **6 PRESENT, 3 PARTIAL, 3 ABSENT** before this pulse; domain 9 moves to PRESENT with PR #12.
The three ABSENT domains are editorial calendar/scheduling (4), publishing/distribution (10) and
operational finance/costing (12) — all of them real product work, none of them blocked by a human
decision.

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
| M3 | Versioned `/api/platform/v1` read surface for workspaces and identity introspection | IMPLEMENTED + TESTED (identity introspection on PR #812) |
| M4 | Product registry and installation (server-enforced, org-scoped) | IMPLEMENTED + TESTED, read-only slice (PR #811) — entitlement source, idempotency keys and non-human identity still open |
| M5 | Media OS read-only integration proof | NOT STARTED |
| M6 | Farm OS read-only integration proof | NOT STARTED |
| M7 | Governed cross-product visibility and orchestration | NOT STARTED |
| M8 | Media OS domain coverage against the 13 required domains | IN PROGRESS — audited (6 PRESENT / 3 PARTIAL / 3 ABSENT at `f53fe438`); domain 9 implemented on PR #12; domains 4, 10, 12 absent |

Dependencies: M4 -> M5, M4 -> M6; M5  and  M6 -> M7. M1 human review gates nothing technically but
gates any claim of acceptance for M2/M3.

---

## 4. Gate evidence ledger

| Gate | Status | Evidence |
| --- | --- | --- |
| G1 Architecture | PARTIAL | CONTRACT-01/02 merged; both self-declare PROPOSED and unauthorised for implementation. The registry extends the same store and the same authorization primitives rather than creating a second authority |
| G2 Implementation | PARTIAL | organisation-workspace slice, the product registry and identity introspection are real; idempotency keys exist only on the unmerged PR #813; entitlement source, non-human identity, the `SUSPENDED` installation endpoint and both adapters are absent. On the product side, Media OS domain 9 (review/revision/approvals) is implemented on PR #12 |
| G3 Security | PARTIAL | 28 new nodes across pulses 02 and 03 cover cross-organisation concealment, admin-only mutation, smuggled scope fields, revoked membership, suspended workspace, immediate revocation, forged authorization claims, fail-closed subject resolution and non-cacheable identity responses. No pen-test, no rate limiting, no machine identity |
| G4 Testing | PARTIAL | platform suites re-run each pulse (52 workspace nodes, 15 registry nodes, 13 identity nodes — all green); Media OS **67/67** on `f53fe438` and **78/78** on PR #12, both against real PostgreSQL 17; the Farm OS domain suites have still never been audited |
| G5 CI | Media OS: CLOSED for PR #11 head `963ae91e` (`CI` pass, `validate` pass) and for PR #12 head `d69c13b` (`validate`, `Typecheck, lint, tests, build` and `Vercel Preview Comments` all `success`; the `Vercel` deployment status fails on the documented Preview-environment gap, reproduced identically on `main` without `DATABASE_URL`); **UNKNOWN** for Arkadia #813 (two live-provider failures). Arkadia main `a64b7a9c` not re-measured this pulse. Arkadia: **CLOSED** for PR #812 head `1d6340b4` — **20/20** check-runs `SUCCESS`, including `test`, `persistence-contract` (the identity suite under real PostgreSQL), `boundary`, `security-metadata` and `posture-currency`; also CLOSED for PR #811 head `8b42c9ad` (**20/20**). Farm OS `main` green | see sections 5.1, 5.2 and 5.3 |
| G6 Integration | OPEN | no adapter exists |
| G7 Operational acceptance | OPEN | no authorised identity has exercised an integrated workflow |
| G8 Documentation | PARTIAL | contracts + this register; no adapter runbook, no recovery procedure for the platform |
| G9 Human acceptance | OPEN | no owner review recorded |
| G10 Commissioning | OPEN | no deployment or production change requested |

---

## 5. Pulse ledger

Newest first. Each pulse begins by re-verifying the previous one against GitHub; a claim this
document makes is only as good as the evidence cited beside it.

### 5.5 Pulse 05 — Media OS domain audit + review/approval domain — 2026-12-27

**PROGRAMME:** Arkadia Ecosystem Integration Programme
**PULSE:** 05
**SANDBOX:** fresh automation session (no pre-cloned state; all three repositories re-read from
GitHub, nothing carried over from pulse 04's sandbox)
**DELIVERABLE:** Media OS (Deliverable 2)
**REPOSITORIES:** `Arkadia-Oversoul-Prism/church-media-os` (implementation), `Arkadia-Oversoul-Prism/Arkadia` (this register)
**BASE SHA:** church-media-os `f53fe438f4294d2d4c30e54731b13b51b871413d`; Arkadia `a64b7a9cb90819b3ddb56b9e69004da701a7aa30`
**FINAL SHA:** church-media-os `fded572` → `d69c13b` on `feat/mediaos-review-approval-domain`; this register's own commit on `docs/programme-register-pulse-05`
**PR:** church-media-os **#12** (draft); this register update is a second draft PR

**RE-RANKING AT PULSE START.** Section F ranks security/data-integrity first, and pulse 04 spent its
whole budget there: idempotency keys are implemented on draft PR **#813** and its checks are 17
`success` / 1 `skipped` / 2 provider failures. That work is *done and unmerged*; merging is a human
act, so no further agent move can advance item 1. Items 2 (contract ratification), 4 (Vercel Preview
environment), 5 (entitlement source) and 1's remaining half (non-human identity contract) are all
human decisions. Under section F the highest-ranked **eligible** move is therefore item 7 — unaudited
product scope — which this register had never measured for either product. Deliverable 2 and 3 both
sat at "domain coverage not audited", so a fifth foundation pulse would have left the two product
vertical at zero measured progress.

**BOUNDED MOVE.** Audit the 13 required Media OS domains against the real application, then implement
the single highest-value `ABSENT`/`PARTIAL` domain. Section 2 carries the resulting domain × evidence
table (6 `PRESENT`, 3 `PARTIAL`, 3 `ABSENT`). Domain 9 — **review, revision and approvals** — was
chosen over the three `ABSENT` domains because the absence was a *workflow* hole in a surface that
already exists (an asset can reach `REVIEW` but cannot be sent back), it needs no new external
integration, and it strengthens the audit trail every other domain depends on.

**IMPLEMENTATION (church-media-os)**

- `prisma/schema.prisma`: `ReviewDecision` enum and `MediaReview` model — decision, rationale,
  reviewer, and the **exact `MediaVersion` reviewed** (`mediaVersionId` + `versionNumber`), with
  `onDelete: Cascade` from the asset and `Restrict` from the version so a reviewed version cannot
  vanish under its decision. Additive migration `20261227001147_media_reviews`: one enum, one table,
  three indexes, four FKs. No column drops, no enum change, no data rewrite.
- `src/lib/domain/media.ts`: `REVIEW → ORIGINAL` added to the transition map as a recorded
  *changes requested* decision (the only exit from `REVIEW` before this was approval or archive). Both
  decisions now run through `transitionMedia`: `media.approve` permission, department scope, a
  mandatory ≥ 10-character rationale for change requests, a latest-version lookup inside the
  transaction, an optimistic `lifecycle: "REVIEW"` predicate on the update, one `MediaReview` row and
  one `ActivityEvent` in the same transaction.
- `src/app/actions/media.ts`: `decideMediaReviewAction` maps the reviewer's choice onto
  `APPROVED`/`ORIGINAL` and calls the same domain function — there is no second path into the state
  machine.
- `src/app/(app)/media/[id]/page.tsx`: decision form (approve / request changes + note) shown only in
  `REVIEW` to roles holding `media.approve`, plus an append-only **Review history** card showing
  decision, version, reviewer, time and a `Self-reviewed` badge.
- Deliberate design choice, stated so it is not mistaken for an omission: **self-review is labelled,
  not blocked.** A single-operator church must still be able to approve its own work; blocking it
  would have broken a real workflow and hidden nothing. The fact is recorded in the activity metadata
  (`reviewerIsUploader`) and surfaced in the UI.

**TESTS (real PostgreSQL 17 in a disposable `postgres:17` container, no mocks)**

| Command | Outcome |
| --- | --- |
| `npm test` on `f53fe438` (baseline, before any change) | **67 passed / 67** |
| `npm test` on the branch | **78 passed / 78** (12 files) |
| `npm run typecheck` | clean |
| `npm run lint` | clean |
| `npm run build` | compiled; route table emitted |

`tests/integration/media-review.test.ts` — 11 nodes: approval bound to the reviewed version; missing
or short rationale refused with a 422 field error and no row written; changes requested returns the
asset to its author and history reads `[CHANGES_REQUESTED v1, APPROVED v2]` with the first row
unmodified; approval is not inherited by a new version (and publishing is refused until re-approved);
a decision on a non-`REVIEW` asset is a 409; two concurrent reviewers produce one decision and one
row; `VOLUNTEER`/`VIEWER` refused; department leads confined to their department and to
department-scoped assets; another institution's asset is `NotFoundError` on decide and `null` on read;
self-review recorded in the audit metadata; the detail read exposes the history with the reviewer name.

**NEGATIVE CONTROLS** (each mutates `src/lib/domain/media.ts`, runs one node, restores the file
byte-identically — `diff -q` clean): removing `REVIEW → ORIGINAL` reddens the changes-requested node;
removing the rationale requirement reddens the validation node; binding the review to the *first*
version instead of the latest reddens the version-binding node. **One control did not discriminate and
is recorded rather than hidden:** removing the `lifecycle: "REVIEW"` predicate from the guarded
update left the concurrency node passing, because the losing caller usually reads the post-commit
lifecycle and is rejected by the transition check. That predicate is defence in depth against the
true interleaving, not a test-proven path; the test comment says so.

**A SECOND, UNPLANNED DEFECT WAS REPAIRED AND IS DECLARED.** PR #12's first CI run failed
`validate` on `tests/unit/firebase-session.test.ts::rejects a modified cookie` — a node this pulse
never touched. Measured on unmodified `main` `f53fe438`: **2 failures in 40 runs (~5%)**, so every PR
in this repository carried a random red gate. Cause: the node flipped the last base64url character of
the cookie, i.e. of the 43-character HMAC, whose final character carries only two unused bits — `a`
and `b` decode to byte-identical signatures, so the tampered cookie is *correctly* accepted. The node
now tampers with the payload, a significant signature character and a trailing segment; measured
**0 failures in 40 runs** after the change, and deleting the `timingSafeEqual` check reddens it (so it
still tests the HMAC). This is section F item 3 (broken test pipeline), which ranks above the product
work this pulse chose, and it is a test-only change inside the same repository.

**CI:** church-media-os `#12` head `d69c13b3f89886813242fd976c9c26fc90bd976a` — `validate`
**pass**, `Typecheck, lint, tests, build` **pass**, `Vercel Preview Comments` **pass**. The `Vercel`
**deployment** status is `fail`, and it is classified as the documented Preview-environment gap
(blocker 4), not as a defect of this branch: built locally with no `DATABASE_URL` at all, both
`main` `f53fe438` and this branch fail identically (`exit 1`, `UnsafeDatabaseError: DATABASE_URL is
not set` raised from `.next/server/app/api/auth/demo`). `main`'s own Vercel status is `success`
because main is deployed to the environment that *has* the variable. Arkadia `main` `a64b7a9c` was
not re-measured this pulse.

**ENVIRONMENT NOTE.** The automation sandbox injects `DATABASE_URL`/`TEST_DATABASE_URL` for an
unrelated database; `src/lib/db/safety.ts` refuses it and the tests must be run with both unset. After
checking out `main` to measure the flake, `prisma generate` must be re-run on the branch — a stale
client (no `mediaReview` delegate) produced 13 spurious failures that were mistaken for a regression
for one run. Both facts are recorded because they will recur.

**GATES CLOSED:** **G5 for church-media-os PR #12 head `d69c13b`** (every GitHub Actions check
`success` on the exact submitted head). At programme level nothing closed. **G2** for Media OS domain
9 moved from PARTIAL to IMPLEMENTED; **G4** gained 11 nodes against real PostgreSQL plus a de-flaked
node; the Media OS test pipeline defect (random ~5% red `validate`) is closed on evidence.
**GATES OPEN:** G1, G2 (entitlement source, non-human identity, `SUSPENDED` installation endpoint,
both adapters; Media OS domains 4, 10, 12 and the `PARTIAL` halves of 3, 8, 11, 13), G3, G6, G7, G8,
G9, G10.

**AUTHORITY REQUIRED:** merges of church-media-os #12, Arkadia #813 and this register PR; the four
human decisions in section 9.

**STATUS: COMPLETE** for the bounded move.

### 5.1 Pulse 03b — merge execution under explicit owner authorization — 2026-12-26

**PROGRAMME:** Arkadia Ecosystem Integration Programme
**PULSE:** 03b (same sandbox as pulse 03, merge-only)
**AUTHORITY:** the owner wrote "merges of #812, #811, #810 and #11 authorized". That authorises the
four merges and nothing else: no deployment, no data mutation, no credential action, no
commissioning. rhema-farm-os **#7** was not authorised and was left untouched.
**REPOSITORIES:** `Arkadia-Oversoul-Prism/Arkadia`, `Arkadia-Oversoul-Prism/church-media-os`
**BASE SHA:** Arkadia `6bfaa083`, church-media-os `a0cc17cc`
**FINAL SHA:** Arkadia `3f74ac9e`, church-media-os `f53fe438`

**BOUNDED MOVE:** merge the four authorised PRs, in dependency order, with the exact head verified
and its checks read before each merge.

**MERGE RECORD**

| PR | Repo | Head verified | Checks at merge | Result |
| --- | --- | --- | --- | --- |
| #811 | Arkadia | `8b42c9ad` | 20/20 `SUCCESS` | merged `5c549348` |
| #812 | Arkadia | `1d6340b4` → rebased `8bba4464` | 20/20 `SUCCESS` on the rebased head | merged `3f74ac9e` |
| #11 | church-media-os | `963ae91e` | `CI`, validation, Vercel comments `SUCCESS` | merged `f53fe438` |
| #810 | Arkadia | this commit | see the PR | merged last, so it records final `main` |

**THE COMPOSITION DEFECT THE ORDER EXPOSED, AND HOW IT WAS HANDLED.** #811 and #812 both re-pinned
the same OpenAPI inventory and both edited the same assertion lines, so merging #811 first turned
#812 `CONFLICTING` within seconds. The conflict was not resolved by choosing a side:

1. The branch was rebased onto `5c549348` and every conflict read individually.
2. The inventory figure was re-derived from the **composed application**, not from arithmetic:
   `#811` took the tree from 381 to **386** (five registry operations, not the fifteen the pulse-02
   sweep implied), so `/me` makes **387**. Both count pins were set to 387.
3. The fixture was regenerated from the composed app and compared to the auto-merged file:
   **byte-identical**. The pin is therefore a measurement; the textual auto-merge happened to be
   right, and the register says so rather than claiming a repair was needed.
4. `solspire-postgres-persistence.yml` was resolved as a **union**, so the gate runs registry **and**
   identity suites rather than one silently replacing the other.
5. `/me` now returns the shared `CONTRACT_VERSION` instead of a second `"1"` literal — the rebase
   would otherwise have introduced exactly the two-sources-of-truth drift this programme keeps
   finding.
6. Composed-tree evidence before pushing: **261 passed** (identity + registry + workspace + manager
   + both pins + route composition + trigger coverage), **24 passed** (architecture + gov04), CP10
   judge **PASS**, and 20/20 checks green on the rebased head before the merge.

**POST-MERGE VERIFICATION.** church-media-os `main` `f53fe438` now runs `CI` **success** and
validation **success**; `a0cc17cc` failed `CI` identically to the registered defect, so the repair is
proven on `main`, not just on the branch. Arkadia `main` `3f74ac9e` carries the merged slices; its
post-merge check-runs were still settling when this register commit was written, so they are recorded
as *pending* rather than claimed green.

**GATES CLOSED:** G5 for `5c549348`, `8bba4464`/`3f74ac9e` and `963ae91e`; the platform registry
slice and the identity slice move IMPLEMENTED + TESTED → **DELIVERED** (in `main`). Blocker 3
(broken Media OS pipeline) closes on evidence: green `CI` on `main`.
**GATES OPEN:** G1, G2 (entitlement source, idempotency keys, non-human identity, installation
`SUSPENDED`, both adapters), G3 (rate limiting, pen-test, machine identity), G6, G7, G8, G9, G10.

**STATUS: COMPLETE** for the bounded move.

### 5.2 Pulse 03 — 2026-12-26

**PROGRAMME:** Arkadia Ecosystem Integration Programme
**PULSE:** 03
**SANDBOX:** fresh automation session (no pre-cloned state; all three repositories re-read from
GitHub, nothing carried over from pulse 02's sandbox)
**DELIVERABLE:** Arkadia One (universal foundation)
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `6bfaa083947de26b8748c7d6644e7573d1ae25b3` — verified with `git ls-remote` at pulse start
**FINAL SHA:** `1d6340b4` on `feat/platform-identity-introspection-01`
**PR:** **#812** (draft); this register update rides on **#810**

**RE-RANKING AT PULSE START, AND WHY PULSE 02's RECOMMENDATION WAS NOT FOLLOWED VERBATIM.**
Pulse 02 section 8 recommended a Media OS domain audit plus one missing domain. Two measured facts
changed the ranking, so the departure is recorded rather than silent:

1. Directive section F ranks *missing universal capabilities* (item 4) above *incomplete product
   workflows* (item 6), and section D makes Deliverable 1 the foundation Deliverables 2 and 3
   depend on. `/api/platform/v1/me` is specified in CONTRACT-02 section 5.1 and was unbuilt.
2. Media OS `CI` is still red on `main`: `a0cc17cc` carries one failing check-run, and the `verify`
   job in `.github/workflows/ci.yml` sets `DATABASE_URL` to `127.0.0.1:5432` without declaring a
   PostgreSQL service. A Media OS implementation pulse therefore cannot reach **G5** on its own
   branch without duplicating #11 or stacking on it — both of which this programme treats as
   defects to avoid, not conveniences.

Blocker 6 was therefore promoted above blocker 7. The Media OS domain audit and the first missing
domain stay open, unchanged, as the next product-side move.

**BOUNDED MOVE:** implement identity introspection at `GET /api/platform/v1/me`
(CONTRACT-02 section 5.1), freezing one canonical subject serialization, on the Arkadia tree whose
CI is green.

**IMPLEMENTATION**

- `solspire/platform_workspace_router.py`: `GET /me` returns `subject_ref`, `provider`, `email`,
  `email_verified`, `contract_version` and sets `Cache-Control: no-store`. A blank subject returns
  401 `subject_unresolved` instead of a placeholder identity.
- `solspire/organisation_workspace_manager.py`: new `canonical_subject_ref()`; `create()`,
  `list_for_subject()` and `get_for_subject()` now share it. This is the whole point of the slice:
  the reference `/me` returns is the exact key membership rows use, so the two surfaces cannot
  drift onto different serializations.
- `email_verified` requires the boolean `true`. A claim value of the string `"false"` is *not*
  coerced into a verified address; fail-closed beats convenient.
- The response carries no authorization: `role`, `access_level`, `status` and any forged claim on
  the `user` dict are asserted absent from the serialized body.
- OpenAPI auth-boundary inventory re-pinned **381 -> 382**, additions only, all `firebase_bearer`,
  no existing operation reclassified. Both count pins and the named-route inventory set were
  updated in the same commit.
- `solspire-postgres-persistence.yml` now selects and runs the new suite, so the dual-dialect
  proof is CI evidence, not a local claim.

**TESTS (local, SQLite, this branch)**

| Command | Outcome |
| --- | --- |
| `pytest tests/test_platform_identity_introspection.py` | **13 passed** |
| `pytest …test_platform_identity_introspection.py …test_openapi_boundary_determinism.py …test_openapi_security_production_contract.py …test_platform_workspace_router.py …test_organisation_workspace_manager.py` | **35 passed** |
| `pytest tests/architecture tests/test_gov04_platform_preconditions.py tests/test_platform_workspace_router.py` | **27 passed** |
| `pytest tests/test_ci_gate_trigger_coverage.py tests/test_gate_filter_selection.py` | **274 passed** |
| `pytest tests/ -q -rEf --continue-on-collection-errors` | **19 failed / 5840 passed / 30 skipped / 2 xfailed / 1 error** in 362 s |
| `git diff --name-only main \| python scripts/cp10_mutation_boundary_policy.py --judge` | **PASS** |

**Attribution, measured in this sandbox rather than assumed.** A pristine `6bfaa083` worktree run
over the nine files containing the failures reports **18 failed + 1 error**; this branch's
identical nine-file run reports **18 failed + 1 error** — the same node set. The passed counts are
not comparable across trees (dependency-set dependent) and are not used as evidence.

One node appears **only** in the full-suite run:
`tests/test_console_posture_currency.py::test_the_map_derivation_point_is_a_real_commit`. It passes
in isolation on both trees (**32 passed** each) and passes in an identical 81-module ordered
prefix run on this branch. It reads `MAP_DERIVED_FROM=ae847dd` from `web/console/src/lib/revision.ts`,
which this branch does not touch, and `git cat-file -e ae847dd^{commit}` succeeds locally. Ten of the
nineteen failures are the known `test_mission_lifecycle_adapter_contract.py` environment gap and the
single error is the sovereign-reserved CE-01 `weaver.autonomy` collision. **The polluter was not
identified** — that is recorded as an open question, not as a resolved non-regression. Treat this
node as an unisolated full-suite side effect until someone bisects it; do not cite it against any
branch.

**CI:** **20/20 check-runs `SUCCESS` on `1d6340b4caf54ed1957646a67a121ccb554f9930`** — `test`
(full suite), `persistence-contract` (the new suite under real PostgreSQL), `boundary`,
`security-metadata`, `router-composition`, `posture-currency`, `trigger-coverage`, `boot-syntax`,
`baseline-fingerprint`, `stellar-contract`, `mvp2-validation`, `identity-governance`,
`verdict-step-integrity`, `provider-forensics`, `beta-beta-01-english`, `beta-beta-02-hausa`,
`bundle-beta-evidence`, `native-arkadia-golden-workflow`, `console-contract` and the full-history
secret scan. Two notes for future attribution: `posture-currency` is **green in CI**, which
independently confirms the extra full-suite node above was a sandbox artifact rather than a property
of the tree; and `test` being green while the sandbox reported 19 failures is the known dependency-set
gap, so node identity — never totals — is the comparable quantity.

**EVIDENCE:** this section; PR **#812**; `tests/test_platform_identity_introspection.py`; the
regenerated `tests/fixtures/openapi_auth_boundaries.json`; the check-run list for `1d6340b4`.

**Note on this register's own PR.** #810's head is `UNSTABLE`, and the cause is the live external
provider, measured twice on the same commit. On `378fdb10` the workflow `N-ATLAS external beta
validation` failed with `RUN_FAILED: external runtime did not return usable inference` in
`beta-01-english` (and `bundle-beta-evidence` then failed only because that evidence file said
FAILED). Rerunning the failed jobs on that same commit turned both green and moved the failure to
`native-arkadia-golden-workflow` with
`ModelUnavailable: N-ATLaS Gradio runtime error: provider emitted error event with null/empty data`.
The same workflow was green two commits earlier at `600052d0`. A failure that migrates between jobs
on an unchanged tree is a property of the provider, never of the tree; do not cite this workflow's
result as evidence about a commit.

**GATES CLOSED:** **G5** for `1d6340b4` (20/20 `SUCCESS`). G2 for CONTRACT-02 section 5.1 moved from
absent to IMPLEMENTED + TESTED; G3 gained forged-claim, fail-closed-subject and no-store properties;
G4 evidence refreshed. No programme-level deliverable gate closed.
**GATES OPEN:** G1, G2 (entitlement source, idempotency keys, non-human identity, installation
`SUSPENDED` endpoint, both adapters), G3 (rate limiting, pen-test, machine identity), G6, G7, G8 (no
adapter runbook), G9, G10.

**AUTHORITY REQUIRED:** merge of #812 (and the still-open #810/#811/#11); everything in section 9.

**STATUS: COMPLETE** for the bounded move. The programme is not complete and no gate was marked
closed that lacks evidence.

### 5.3 Pulse 02 — 2026-12-26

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

### 5.4 Pulse 01 re-verification — executed at the start of pulse 02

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

Re-ranked by pulse 05. Item 3 is closed (Media OS pipeline) and a *second* pipeline defect found in
this pulse — a ~5% random `validate` failure in church-media-os — is closed on the same branch.
Items 1, 2, 4 and 5 still need a human decision, and item 1's implementation is complete on unmerged
PR #813. Under directive section F the highest-ranked *eligible* move is item 7, which pulse 05 began
for Media OS; the Farm OS half is untouched.

1. **SECURITY / DATA INTEGRITY — narrowed, still open (human authority).** A product can now be
   scoped to a workspace, read back and revoked (PR #811). Still absent: any contract for a
   non-human caller (CONTRACT-02 section 4.2 deliberately selects no credential format), any rate
   limiting. Idempotency keys for mutating requests are **implemented on unmerged PR #813** (pulse
   04), so this item is now blocked on a merge rather than on engineering. Adapters that run without
   a human present cannot be built until the owner selects a machine-identity contract.
2. **GOVERNANCE — open, and now sharper (human authority).** CONTRACT-01 and CONTRACT-02 both
   declare "Implementation authority: NONE / HUMAN REVIEW REQUIRED". Three slices (organisation
   workspaces, product registry, identity introspection) are now in `main`, merged under an explicit
   owner authorisation for *those merges*. Authorising a merge is not ratifying a contract, and it is
   not G9 acceptance: the owner must still ratify the contracts as the governing design or record
   the divergence. Until then M2/M3/M4 are DELIVERED but can never be ACCEPTED. Say it plainly in the
   next report rather than letting "merged" read as "accepted".
3. **BROKEN PIPELINE — CLOSED on evidence.** Media OS `CI` was red on `church-media-os` `main`
   since at least `73948c6e`. #11 merged as `f53fe438`; `main` now runs `CI` **success** and
   validation **success**, while `a0cc17cc` still shows the original failure. A Media OS branch can
   therefore reach G5 again, which removes the reason pulse 03 deferred the Deliverable 2 work.
   Pulse 05 found and repaired a second pipeline defect in the same repository: a ~5% random
   `validate` failure from a base64url tamper test (see §5.5). Closed on PR #12 with a 40-run
   measurement on both sides.
4. **ENVIRONMENT — open (human authority).** Vercel **Preview** deployments fail for Media OS
   because the Preview environment has no `DATABASE_URL`; `next build` refuses to collect page data
   for `/api/auth/demo` (`UnsafeDatabaseError`). Reproduced locally by building without the
   variable; prior commit `ef8c20e8` failed identically, so it is not attributable to PR #11.
   Fixing it needs Vercel project settings access. Previews cannot be used as acceptance evidence
   until it is closed.
5. **ENTITLEMENT SOURCE — open (human authority, new).** The registry's catalogue is the entitlement
   source today: any workspace administrator may install any registered product. CONTRACT-02
   section 13 item 3 reserves that decision. Do not read the slice as an entitlement model.
6. **MISSING INTEGRATION SURFACE — narrowed, still open (technical, partly eligible).**
   `GET /api/platform/v1/me` is now IMPLEMENTED + TESTED on PR #812. Still unbuilt: idempotency keys
   for mutating requests (CONTRACT-02 section 7 requires them on *every* mutation, binding subject,
   operation and request digest, replay returning the original result and a different digest
   returning 409), the installation `SUSPENDED` endpoint, and an entitlement source. Note for the
   next pulse: idempotency is not a per-endpoint decoration — see the design warning in section 8.
7. **UNAUDITED PRODUCT SCOPE — Media OS now measured, Farm OS still open (technical, eligible).**
   Pulse 05 audited the 13 Media OS domains against `f53fe438` (section 2): **6 PRESENT, 3 PARTIAL,
   3 ABSENT**, and implemented domain 9 on PR #12. The three `ABSENT` domains are editorial
   calendar/scheduling (4), publishing/distribution (10) and operational finance/costing (12); the
   `PARTIAL` ones are project/brief (3), post-production stages (8), analytics depth (11) and data
   protection (13). **The 15 Farm OS domains have still never been audited** — the same method
   applies directly and is the highest-value remaining eligible move.

Errata on earlier checkpoints: pulse 01 found **no** open PRs in Arkadia (earlier checkpoints
counted 49–51) and `main` advanced from `fd0a4fdc` to `6bfaa083` with #803–#809 merged. The
programme state is materially different from the 2026-11/12 checkpoints.

---

## 8. Next eligible bounded move

**Pulse 06 — audit the 15 Farm OS domains against `rhema-farm-os` and implement the highest-value
`ABSENT`/`PARTIAL` one, exactly as pulse 05 did for Media OS.** Rationale, in section-F terms:

- Deliverable 3 has **zero measured coverage**. Every claim about Farm OS in this register is
  inherited prose ("production migration pipeline merged", "provenance-aware records") and none of it
  has been checked against the repository since the programme began. Media OS at least had a CI
  repair and now a domain audit.
- The method is now proven end to end and cheap to repeat: enumerate the Prisma models and server
  paths, classify each required domain `PRESENT`/`PARTIAL`/`ABSENT` with file references, then pick
  one domain and implement it with tests against real PostgreSQL.
- It is not blocked. The Farm OS repo is independent, its `main` (`241ae03c`) is green, and no
  entitlement, credential or tenant-mapping decision is involved.

Farm-specific constraints that the audit must respect (directive section D, Deliverable 3):

1. **Unknown is not zero.** Provenance must distinguish primary source, normalised, photographic,
   derived, reconstructed, human-confirmed and unknown/unverified records; an AI-reconstructed record
   must never silently become confirmed operational data.
2. **The executive and operational authority model is preserved** — the Chief of Operations is not
   confined to one division.
3. Church-specific Media OS workflows are irrelevant here; Farm OS divisions (aquaculture, rabbitry,
   canine operations, feed mill) are the equivalents to keep intact.

Second candidate, if Farm OS turns out to be blocked on something this sandbox cannot resolve:
**Media OS domain 12 (operational finance and costing)** — entirely absent, no human decision needed,
and it is the domain most likely to be needed before either product can be operated commercially. Do
not start both in one pulse.

**Still blocked, not merely later:** M5 and M6 (the read-only adapters) remain BLOCKED on blocker 2
(contract ratification) and on the controlled tenant-mapping write (CONTRACT-02 §5.5 and §11 Slice 1),
which the directive reserves to human authority. Pulse 05 changed nothing about that.

## 9. Human approval requirements

- **Merges granted 2026-12-26** for #812, #811, #810 and #11; executed in pulse 03b. Nothing else was
  authorised: rhema-farm-os #7 is still unmerged, and no deployment or commissioning happened.
- **Newly awaiting a human decision (pulse 05):** merge of church-media-os **#12** (Media OS review /
  approval domain), merge of Arkadia **#813** (idempotency, pulse 04), and merge of this register PR.
  None of the three was merged, marked ready, or auto-merged by an agent.
- Ratification or rejection of CONTRACT-01 / CONTRACT-02 as governing design (blocker 2).
- Decision on the installation entitlement source (blocker 5) and on the credential model for
  non-human callers (blocker 1).
- Vercel Preview environment configuration (blocker 4) — needs project settings access.
- Approval of the explicit tenant mapping when an adapter pulse reaches it.
- Any deployment, production data access, or commissioning act (G9, G10).
