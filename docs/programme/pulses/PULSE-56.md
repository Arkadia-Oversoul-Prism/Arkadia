# Pulse 56 — the media product could cut a picture but could not say who cut it

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 56
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Media OS (Deliverable 2) — domain 8, post-production workflows
**Directive section J report:** section 8

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Every claim below was re-read from GitHub, with the full
40-character SHA wherever a revision was involved.

| Claim inherited from pulse 55 / the register | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `3716ef77` | `git rev-parse origin/main` after `git fetch`, plus `commits/main` | **confirmed** `3716ef77bebfd3b60b75a3745cc0af6b1e96f634` |
| Arkadia open drafts = eight (#863–#870) | `gh pr list --state open` | **stale** — **nine** (#863–#871). Pulse 55's record PR #871 is the ninth |
| Arkadia `main` CI green | `commits/3716ef77…/check-runs` | **confirmed** — 18 runs: **17 `success`**, 1 `skipped`, **0 `failure`** |
| Media OS `main` = `df3dd60d`, red | `commits/main` + `check-runs` | **confirmed** — 2 runs, **both `failure`** |
| Farm OS `main` = `f8e10472`, red | same | **confirmed** — 3 runs: 2 `failure` (`validate`, `validate-and-test`), 1 `success` (`backup`) |
| Media stack `main → #20 → #21 → #22 → #23` | `pulls/{20,21,22,23}.baseRefName` | **confirmed**; #23's head `8f25b66` carries 3/3 `success` |
| Farm stack `main → #14 → #15 → #16` | same | **confirmed**; #16's head `84fa66c` carries 3/3 `success` |
| Deepest Arkadia head #871 green | `commits/bd00e6c1…/check-runs` | **confirmed** — 7/7 `success` |

One correction, stated rather than silently applied: the Arkadia queue is **nine** drafts, not eight.
Pulse 55 could not count its own record PR, and this pulse's predecessor could not count its own
record PR either — so the queue is always one deeper than the last pulse could see.

Two environment facts were established before any code was written, because a measurement is only
worth what its environment supports:

- This automation sandbox injects `DATABASE_URL`/`TEST_DATABASE_URL` pointing at an unrelated
  database (`personal_writer`). Church Media OS's `src/lib/db/safety.ts` correctly refuses it, and
  the `prisma` CLI silently picked it up until `DATABASE_URL` was overridden explicitly.
- No PostgreSQL and no Docker daemon were present. PostgreSQL **17.12** was installed locally and the
  test database created, after which the documented baseline reproduced **exactly**.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security / data integrity | **No — closed.** F-1 and F-1b are merged on `main`; F-2 (dev-mode unsigned identity) is a Firebase/operator decision. |
| 2 | Contract ratification (CONTRACT-01/02) | **No** — owner authority. |
| 3 | Broken product pipelines | **No.** Both repairs are green at their heads and unmerged: Media `#20`, Farm `#14`. BLOCKED on a human merge. |
| 4 | Missing universal capabilities | **No — occupied.** Matrix rows 8, 12, 13, 14 are claimed by open heads `#863`–`#866`; a parallel branch would compete on the same files. |
| 5 | Missing integration contracts | **No** — the entitlement source and machine identity are owner decisions (CONTRACT-02 §4.2, §13). |
| 6 | **Incomplete product workflows** | **Yes.** Media domain 8 measured `PARTIAL` at the stack head and no open head touches it. |
| 7–8 | Acceptance tests, operations | Blocked behind rank 3 for a trustworthy verdict, or contended. |

Rank 6 was selected. The decisive fact is not that the domain was believed incomplete: it is that
**the pipeline does not exist at all** between an upload and a review, so a media product that
records every review decision still cannot say who edited, coloured, mixed or finished the picture.

Domain 10's transport was considered and rejected as the move: `DISPATCH_ADAPTER` is
`NOT_CONFIGURED` because no publishing transport is configured, and implementing a transport requires
external credentials this sandbox does not hold. Building a stub would have been exactly the "mock
integration" the directive forbids.

## 3. The bounded move

One product domain, one repository, plus the surfaces that make it operable.

| Change | Path |
| --- | --- |
| Schema: `PostProductionRun`, `PostProductionStageRecord`, 2 enums, 3 back-relations | `prisma/schema.prisma` |
| Additive migration (2 enums, 2 tables, 5 indexes, 8 FKs) | `prisma/migrations/20261231090000_post_production/` |
| Domain module: derivation, guards, abandonment, review handoff | `src/lib/domain/post-production.ts` |
| Finder | `src/lib/domain/guards.ts` |
| Permissions `post_production.read` / `.manage` / `.signoff` | `src/lib/auth/policy.ts` |
| Zod contracts | `src/lib/validation/schemas.ts` |
| Server actions | `src/app/actions/post-production.ts` |
| Register + run detail surfaces, nav entry, status labels | `src/app/(app)/post-production/`, `src/components/shell/nav.ts`, `src/components/domain/status-pill.tsx` |
| Media detail panel (read-only) | `src/app/(app)/media/[id]/page.tsx`, `src/lib/domain/media.ts` |
| 27 integration nodes | `tests/integration/post-production.test.ts` |

The design choices that are properties rather than preferences:

- **The pipeline is not stored.** `derivePipeline()` recomputes `BLOCKED / PENDING / COMPLETE / STALE`
  from the append-only records on every read, so a surface cannot claim more than the records
  support. An unrecorded stage reads as pending, never as done — unknown is not zero.
- **The stages are a dependency graph, not a line.** `ingest → edit → {graphics, colour, audio mix} →
  finish → quality control`. Colour, graphics and the mix are siblings and may be recorded in any
  order once the picture is cut, which is how the work actually runs.
- **`STALE` is a distinct state from `COMPLETE`.** Re-cut the picture and the graphics built against
  the old cut must be redone; the stage is reported out of date rather than silently satisfied, and
  the next-action pointer names it.
- **Quality control is bound to a media version.** `signedOffVersionNumber` is compared against the
  asset's current version at handoff, so a new version cannot inherit an earlier sign-off. This is
  what "review-to-render handoff" means in practice, and it is the property that makes an approval
  mean something.
- **Separation of duties.** The person who recorded `FINISH` cannot record `QUALITY_CHECK` on that
  run, mirroring the delivered/accepted rule in domain 3; `QUALITY_CHECK` also needs
  `post_production.signoff`, which volunteers do not hold.
- **One entry path to `REVIEW`.** The handoff calls `transitionMedia`, so the lifecycle map stays the
  single authority and this module adds a precondition rather than a second route to the same state.
- **Ownership rule mirrors the existing one.** Craft work is open to the run's owner and to the
  asset's department scope, exactly as `addMediaVersion` treats a new version; governance acts
  (handing to review) stay department-scoped.

## 4. What the measurement found

```
base  8f25b66e47e03df0051a2f2764b93f7f6cbac50a   (PR #23 head)
head  01b60b2bc2db9d0fd6ee0a71548ba89d7e814c30   (PR #24)

baseline (base)   npm test -> 25 files passed | 280 tests passed
npx prisma validate        -> valid
npx prisma migrate deploy  -> All migrations have been successfully applied
npm run typecheck          -> clean
npm run lint               -> clean
npm test                   -> 26 files passed | 307 tests passed
npm run build              -> EXIT=0; ƒ /post-production 1.63 kB, ƒ /post-production/[id] 1.58 kB
```

Attribution measured, not inferred: baseline **280** (which reproduces pulse 55's recorded figure
exactly, so the environment is trustworthy) → branch **307**. The `+27` is exactly the new file's
node count.

Migration additivity measured, not assumed:
`grep -inE "DROP |ALTER COLUMN|DELETE FROM|TRUNCATE|RENAME " <migration>.sql` → no match.

### Negative controls

Each mutation was applied to production code, measured, and restored; the module restores to
**sha256 `24f92c6d54d640446c72c24308ec69f3acdc8e5eccedb798ca88436d44e3084b`** and the unmutated
suite re-runs **27/27**.

| Control | Mutation | Observed |
| --- | --- | --- |
| A | version-binding comparison removed from the handoff | `1 failed \| 26 passed` — exactly the earlier-version node |
| B | self-sign-off rule removed | `1 failed \| 26 passed` — exactly the finish/QC separation node |
| C | `STALE` derivation removed | `3 failed \| 24 passed` — the three staleness-dependent nodes |
| D | ownership/department scope removed | `1 failed \| 26 passed` — exactly the cross-owner node |
| E | single-open-run guard removed | `1 failed \| 26 passed` — exactly the duplicate-run node |

**The harness failed on its first run and the failure is recorded, not hidden.** Each restore used
`git checkout -- <path>` against a file that was **untracked on this branch**, so the restore silently
did nothing and every mutation stacked on the previous one. Control A's reading was valid; B–E's
readings described five simultaneous mutations and were worthless. The harness now restores from a
saved pristine copy and asserts the sha256 before and after every control. A control that cannot be
restored is not a control.

## 5. The domain table, re-measured rather than inherited

Pulse 55 recorded that the register's Media OS domain table (§2) was stale on four rows and deferred
re-deriving it. This pulse re-measured the whole table against the tree at `01b60b2`, and the
measurement is what selected the move. Evidence per row is the artefact named in it; `PRESENT` still
means a model **and** a server-side path **and** a test.

| # | Required domain | State at `01b60b2` | Evidence |
| --- | --- | --- | --- |
| 1 | Organisation and workspace management | PRESENT (single workspace) | `Institution`, `Membership`, `Role`; `src/lib/auth/context.ts`; `tests/integration/authorization.test.ts`. Still one institution per user — there is no multi-workspace switcher |
| 2 | Departments, people, teams and permissions | PRESENT | `Department`, `User`, `Membership`, `Role`; `src/lib/auth/policy.ts` (50 permissions × 5 roles); `/volunteers`, `/settings` |
| 3 | Production projects and briefs | PRESENT (was PARTIAL) | `Project`, `CreativeBrief`, `ProjectDeliverable`; `src/lib/domain/projects.ts`; `tests/integration/projects.test.ts` |
| 4 | Editorial calendars and scheduling | PRESENT (register said ABSENT) | `EditorialEntry`; `prisma/migrations/20261227120000_editorial_calendar`; `src/lib/domain/editorial.ts`; `tests/integration/editorial-calendar.test.ts`; `/calendar` |
| 5 | Production planning and task management | PRESENT | `ProductionTask`, `TaskNote`; `src/lib/domain/tasks.ts`; `tests/integration/tasks.test.ts` |
| 6 | Equipment and resource management | PRESENT | `Equipment`, `EquipmentCustody`, `MaintenanceRecord`, `Incident`; `src/lib/domain/equipment.ts`; `tests/integration/equipment.test.ts` |
| 7 | Media asset library and metadata | PRESENT | `MediaAsset`, `MediaVersion`; `src/lib/domain/media.ts`; `tests/integration/media.test.ts`; storage drivers |
| 8 | Post-production workflows | **IMPLEMENTED + TESTED on PR #24** (was PARTIAL) | `PostProductionRun`, `PostProductionStageRecord`; `src/lib/domain/post-production.ts`; `tests/integration/post-production.test.ts` (27 nodes); `/post-production` |
| 9 | Review, revision and approvals | PRESENT | `MediaReview`; `src/lib/domain/media-review` path via `src/lib/domain/media.ts`; `tests/integration/media-review.test.ts` |
| 10 | Publishing and distribution integrations | PARTIAL | `DistributionDestination`, `DistributionRecord`; `src/lib/domain/distribution.ts`; `tests/integration/distribution.test.ts`. `DISPATCH_ADAPTER` is **`NOT_CONFIGURED`**: deliveries are recorded after they happen, nothing leaves the system |
| 11 | Reporting and analytics | PRESENT (operational) / PARTIAL (analytics) | `src/lib/domain/reports.ts`; `/reports`. No time-series or trend analysis |
| 12 | Operational finance and costing | PRESENT (register said ABSENT) | `Budget`, `BudgetLine`, `CostEntry`; `prisma/migrations/20261230120000_operational_finance`; `src/lib/domain/finance.ts`; `tests/integration/finance.test.ts` |
| 13 | Auditability and data protection | PRESENT (was PARTIAL) | `ActivityEvent`; `RetentionPolicy`, `DataSubjectRequest`, `RedactionEntry`; `prisma/migrations/20261230051201_data_protection`; `src/lib/domain/data-protection.ts`; `tests/integration/data-protection.test.ts` |

Counts: **11 PRESENT / 2 PARTIAL / 0 ABSENT** at `01b60b2`, against the register's pulse-05 figure of
6 / 3 / 3 (also at an older revision). The three rows the register called `ABSENT` — 4, 10, 12 — are
now: two `PRESENT` and one `PARTIAL` on its transport, not on its record. **A stale audit is not a
conservative audit**: it understated the product by six domains.

## 6. What this pulse did not do

- It did not merge anything. Nine Arkadia drafts, five Media drafts and three Farm drafts remain open;
  merge execution is a human decision (GOV-04).
- It did not repair Media OS `main`. `main` stays red until a human merges `#20`, and PR #24 is stacked
  on `#23` so the whole stack must land in order.
- It did not implement domain 10's transport, domain 11's analytics half, or domain 8's assignment of
  stage work to a specific person (a run records *who* completed a stage; it does not schedule them).
- It did not touch Arkadia One, the platform adapter contract, `api/main.py`, or any capability row.
- It did not close a programme gate: domain 8 moves `PARTIAL → IMPLEMENTED + TESTED` **on an unmerged
  branch**.
- It did not re-derive the **Farm OS** domain table, which pulse 55 correctly noted is older than
  Media's. That remains the recommended next measurement.

**One pre-existing defect was found and deliberately not repaired.** The `btn btn-secondary btn-sm`
classes used by several existing pages (`calendar`, `projects`, `media`) are **not defined** in
`src/app/globals.css`, so those links render unclassed. The new surfaces use the same convention as
their siblings rather than inventing a third look; fixing the missing component classes is a
cross-cutting UI change that does not belong inside a domain slice.

## 7. Register append

`docs/programme/ARK-ECOSYSTEM-001-REGISTER.md` §20 records this pulse's measured state, the
re-derived Media domain table and the transport finding. Sections 11 and 12 were left byte-identical,
per the same rule pulses 54 and 55 applied.

## 8. Directive section J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme
**PULSE:** 56
**SANDBOX:** fresh session; no inherited state
**DELIVERABLE:** Media OS (Deliverable 2) — domain 8, post-production workflows
**REPOSITORY:** `Arkadia-Oversoul-Prism/church-media-os` (code), `Arkadia-Oversoul-Prism/Arkadia` (record)
**BASE SHA:** `8f25b66e47e03df0051a2f2764b93f7f6cbac50a` (Media `#23` head) / `3716ef77bebfd3b60b75a3745cc0af6b1e96f634` (Arkadia `main`)
**FINAL SHA:** Media `01b60b2bc2db9d0fd6ee0a71548ba89d7e814c30` (PR **#24**); Arkadia — the commit carrying this record
**BOUNDED MOVE:** implement domain 8 — a craft pipeline recorded as append-only stage completions, derived into `BLOCKED/PENDING/COMPLETE/STALE` on every read, with a quality-control sign-off bound to the media version it checked and a review handoff that reuses the existing lifecycle map
**IMPLEMENTATION:** 2 models + 2 enums + additive migration; derivation module with a stage dependency graph; 3 permissions; 4 Zod contracts; 4 server actions; `/post-production` and `/post-production/[id]`; nav entry; media-detail panel; 27 integration nodes
**TESTS:** `npm test` **307/307** (baseline 280, +27 attributed by count and by file); `tsc` and `lint` clean; production build EXIT=0 with both routes emitted; five negative controls, restore verified by sha256
**CI:** Media `01b60b2` — **`validate` success**, **`Typecheck, lint, tests, build` success**, `Vercel Preview Comments` success (read after push, on the exact head). The commit **status** roll-up still reports `failure` because `Vercel=failure` reproduces on Media `main` (`df3dd60d`) and on every head in the stack (#20 `c7b34c56`, #21 `586bfa44`, #22 `90a95ecb`, #23 `8f25b66e`), so it is pre-existing and not attributable to this branch. A green check-run set is not a green commit status, and neither is a merge.
**PR:** **#24** (draft, base `feat/mediaos-production-projects-01`, i.e. stacked on `#23` → `#22` → `#21` → `#20` → `main`) — new; plus this record PR
**EVIDENCE:** `docs/programme/evidence/pulse-56/measurements.txt` (this repository); this file and register §20
**GATES CLOSED:** none. Domain 8 moves `PARTIAL → IMPLEMENTED + TESTED` on an unmerged branch
**GATES OPEN:** G1 (schema/admin review outstanding), G6 (deployed leg unmeasured), G7, G8, G9, G10
**BLOCKERS:** Media and Farm `main` red pending human merges (`#20` → `#23` → `#24`, and `#14` → `#16`); CONTRACT-01/02 unratified; no machine identity; no authorised identity has exercised a product workflow; domain 10 has no transport; the Farm OS domain table has not been re-derived since pulse 06
**NEXT PULSE:** re-derive the **Farm OS** domain table row by row at the head of its stack (`#16`) and record it as a measurement section, because Farm's audit is older than Media's and the remaining Farm work cannot be ranked until the table is true. If a product slice is preferred instead, Farm OS domains 5 (canine operations), 8 (procurement), 9 (workforce) and 13 (reporting/forecasting) are the recorded `PARTIAL` rows.
**AUTHORITY REQUIRED:** human merge of Media `#20` → `#21` → `#22` → `#23` → `#24` and Farm `#14` → `#15` → `#16`; ratification of CONTRACT-01/02; the machine-identity decision
**STATUS:** COMPLETE
