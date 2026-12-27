<!-- Extracted verbatim from p817 (docs/programme/ARK-ECOSYSTEM-001-REGISTER.md), the branch that owns this pulse.
     Append-only: later pulses must not edit this file. -->

## Pulse 06 — Farm OS domain audit + land/facilities register — 2026-12-27

**PROGRAMME:** Arkadia Ecosystem Integration Programme
**PULSE:** 06
**SANDBOX:** fresh automation session — all three repositories re-read from GitHub, nothing carried
over from pulse 05's sandbox
**DELIVERABLE:** Farm OS (Deliverable 3) — plus this register
**REPOSITORY:** `Arkadia-Oversoul-Prism/rhema-farm-os`
**BASE SHA:** `241ae03c` — verified with `git ls-remote` at pulse start
**FINAL SHA:** `3371508` on `feat/facilities-land-register`
**PR:** **#11** (draft); this register update rides on **#817**, stacked on **#816**

**WHY THIS MOVE.** Pulse 05's §8 prescribed pulse 06 as the Farm OS audit, and nothing at pulse start
changed that: Deliverable 3 had zero measured coverage, the repository is independent of the two open
Arkadia PRs (no stacked-branch anti-pattern), and it needs no credential, entitlement or tenant
decision. Section F ranks missing universal capabilities above incomplete product workflows, but every
remaining Deliverable-1 gap is either implemented-and-awaiting-merge (#813) or reserved to the owner
(entitlement source, non-human identity, contract ratification), so the highest-ranked *eligible* move
is product-side.

**BOUNDED MOVE:** the first measured audit of the 15 Farm OS domains, then implementation of exactly
one `ABSENT` domain — the one the audit chose.

**MEASURED AUDIT** (models, routes/services and tests that exist at `241ae03c`; `PRESENT` requires all
three)

| # | Domain | Status | Evidence |
| --- | --- | --- | --- |
| 1 | Farm organisation and divisions | PRESENT | `Organisation`, `Division`, `DivisionAccess`; `api/divisions`, `api/users/access`; `lib/permissions.ts`; `tests/unit/permissions.test.ts` |
| 2 | Land, facilities, infrastructure | **ABSENT** -> implemented | `facilities` 0 files, `infrastructure` 1 file; `Location` was name + free-text `kind`; PR #11 |
| 3 | Aquaculture | PRESENT | 14 aqua models; `api/aquaculture/*`; `operations/aquaculture`; e2e "C" and "K"; 4 unit suites |
| 4 | Rabbitry | PRESENT | `Animal`, `AnimalGroup`, `Breed`, `BreedingEvent`, `Litter`; `api/breedings`, `api/litters`; e2e "A" |
| 5 | Canine operations | PARTIAL | `operations/canine` + `Species.DOG` + breeding; no pedigree, certification or training records |
| 6 | Feed mill | PRESENT | `Supplier`, `Ingredient`, `Recipe`, `ProductionBatch`, `QualityRecord`, `FinishedGood`; `api/feed/*`; e2e "B" and "J" |
| 7 | Inventory and stock | PARTIAL | `StockMovement` + ingredient stock + `Asset`; no general item or warehouse ledger |
| 8 | Procurement and suppliers | PARTIAL | `Supplier` + `api/feed/suppliers`; `procurement` 0 files; no purchase order, supplier invoice or approval workflow |
| 9 | Workforce and responsibilities | PARTIAL | `User`, `Role`, `DivisionAccess`, `Task` + `api/tasks`; `training`, `roster`, `competenc` 0 files — no shifts, competencies or training records |
| 10 | Finance and costing | PRESENT | `FinancialAccount`, `FinancialCategory`, `Transaction`; review + reverse routes; e2e "H"; costing per production unit is absent and not claimed |
| 11 | Production and harvest records | PARTIAL | cycles, mortality, holdings, RECON harvest fixtures; `harvest` appears only in `lib/historical-import.ts`, so there is no harvest record model |
| 12 | Historical data and traceability | PRESENT | `HistoricalImportBatch`/`Item`/`ReconstructionRecord`/`ArchiveRecord`; `lib/historical-import.ts`; `tests/atomicity/historical-import.test.ts` |
| 13 | Reporting and forecasting | PARTIAL | `DailyReport` + `api/summary` + review; `forecast` 0 files |
| 14 | AI-assisted capture with human verification | PARTIAL | the human-verified import half exists (approve/execute + `VerificationStatus`); `openai`/`anthropic`/`gemini`/`llm` 0 files in `src/`, so AI-assist is ABSENT |
| 15 | Auditability and provenance | PRESENT | `AuditEvent`, `api/audit`, `tests/unit/audit-coverage.test.ts` action inventory, `tests/atomicity/audit.test.ts` |

**6 PRESENT / 8 PARTIAL / 1 ABSENT.** The audit is a repository measurement, not an acceptance
claim: no authorised identity has exercised any of these domains in this programme (G7 stays open).

**IMPLEMENTATION (domain 2).** Extending `Location` rather than adding a second register is the
load-bearing design decision: a pond is both a facility and an aquaculture unit's location, so a
parallel table would have split the site inventory.

- Migration `20261227011000_facility_land_register` — additive only: `FacilityType`,
  `FacilityStatus`, `MaintenanceKind`; nullable `areaHectares`, `nominalCapacity`, `capacityUnit`,
  `parentId`; `status` defaulted `OPERATIONAL`; new `FacilityMaintenance`. Nothing dropped, retyped or
  back-filled.
- Hierarchy enforced in the service: same division, no self-parent, no loops, no cross-division parent.
- Decommissioning refused while the facility holds active aquaculture units, live animals
  (`AVAILABLE|RESERVED|BREEDING|GROWER|QUARANTINE`) or sub-facilities still in service.
- **Unknown is not zero** implemented as arithmetic, not prose: a missing area or capacity is `null`,
  counted separately in the register summary and never aggregated; capacities in different units are
  reported per unit; a capacity without a unit (or a unit without a capacity) is a `400`.
- **Provenance**: maintenance enters `PENDING`; only `asset:verify` may decide it; an evidence
  reference is mandatory; a decided record cannot be re-decided (`409`). The operator who recorded the
  work cannot confirm it — the directive's "human-confirmed" state is a separate act from "recorded".
- Surfaces: `lib/services/facilities.ts`, `lib/facility-metrics.ts`, `lib/facility-validation.ts`
  (pure, unit-testable), 5 API routes, `/operations/facilities` page, operations-index link, 4 server
  actions. Input parsing is `strict()`, so a smuggled `divisionId` or `verification` is rejected.

**TESTS (observed in this sandbox on `3371508`)**

| Command | Outcome |
| --- | --- |
| `npx prisma validate` | schema valid |
| `npm run typecheck` | clean |
| `npm run test:unit` | **61 passed / 0 failed** (14 new) |
| `node --import tsx --test tests/atomicity/facilities.test.ts` (PostgreSQL 17 container) | **8 passed / 0 failed** |
| `npm run build` | compiled; `/operations/facilities` present in the route table |

Database suite coverage: audited create; unknown extent preserved as `null` with an explicit
assertion that it is not serialised as `0`; capacity/unit pairing with no partial write; hierarchy
loop and cross-division rejection; decommission refusal then success; maintenance `PENDING` -> `403`
for the recorder -> mandatory evidence -> single decision -> `409`; division isolation on read, detail,
create, update and maintenance; audit-trigger rollback proving the write and its audit row are atomic.

**UPGRADE PATH PROVEN ON A POPULATED DATABASE.** Legacy migrations applied to a fresh database, a
legacy `Location` row inserted (`name`, `kind='FARM'`, `notes`), then this migration applied: the row
survived with `status='OPERATIONAL'` and null facility attributes. A migration that has only ever run
against an empty database is not evidence of a backward-compatible migration.

**TWO FINDINGS RECORDED, NOT REPAIRED.**

1. **Pre-existing migration-history drift.** `prisma migrate diff --from-migrations prisma/migrations
   --to-schema-datamodel` reports FK re-creation on `AquacultureHolding`/`AquacultureHoldingsSnapshot`/
   `AquacultureStockCohort` plus four index renames **against the unmodified schema too**, i.e. the
   committed migration history does not reproduce the committed schema regardless of this change. It
   was excluded from this migration deliberately; folding it in would have made an unrelated,
   live-table change ride on a feature PR.
2. **Farm CI does not run the database or e2e suites.** `ci.yml` and `validate.yml` run `prisma
   validate`, `generate`, `typecheck` and unit tests only, so the 8 database tests above are local
   evidence and cannot be CI evidence until the gate gains a PostgreSQL service. That is a bounded,
   separately-authorisable change and was not made here.

**A WORKFLOW DEFECT FOUND BY WATCHING OUR OWN GATE.** At head `f1bc285f` (docs-only: one paragraph
added to this file) `beta-beta-02-hausa` failed and `bundle-beta-evidence` failed; `beta-beta-01-english`
passed. Rerunning the failed jobs made `beta-beta-02-hausa` pass and `native-arkadia-golden-workflow`
pass, while `bundle-beta-evidence` failed again **in 5 s**. Its log explains why:
`statuses: {'beta-01-english.json': 'PASS', 'beta-02-hausa.json': 'FAILED'}` — the job validates the
**evidence artifact uploaded by the first attempt** of the run, so rerunning the bundle job alone can
never see the successful retry. Consequence: a rerun of a *single* job in that workflow is not a repair;
only a fresh whole-workflow run re-collects both artifacts. This is the same family as the §5.2
"failure that migrates between jobs on an unchanged tree" — the tree is not the variable. Classified as
a workflow-artifact property, **not** attributable to any pulse's diff, and recorded rather than chased
with further empty commits.

**THIS REGISTER PR'S OWN CHECKS.** The docs-only PR that carries this section (#817) reported **7/7
checks successful, 0 failing, 0 pending** at head `d4e443e8` — full-history secret scan, the four
`N-ATLAS external beta validation` jobs, provider forensics and root-doc host currency. The claim is
scoped to that head on purpose: a commit that edits this file produces a new head, and each head needs
its own read. Recorded because an unmerged register is only trustworthy if its own gate is read.

**REGISTER / CHECKPOINT CURRENCY.** This pulse's register update is **stacked on #816** (pulse 05's
register PR) because both edit this file; merge order is **#816 then #817**. `main`'s copy of this
register still describes pulse 03b, and #813 carries pulse 04's record, so `main` remains one or more
pulses behind until those merge. Recording the gap is the honest option; silently "fixing" it by
rewriting `main`'s file would create a conflicting second register.

**GATES CLOSED:** **G5 for `3371508`** — all four checks on the head are `pass`: `validate` (2m5s),
`validate-and-test` (34s), `Vercel` and `Vercel Preview Comments`. This was re-read *after* the first
draft of this section, which had recorded `validate` as pending; that draft was corrected rather than
left standing. (G5 does not close G4's gap: the CI job still runs no database or e2e suite, blocker 9
below.) At programme level, no gate closed. G2 for Farm OS domain 2 moves ABSENT -> IMPLEMENTED + TESTED.
G3 gained: unknown-preserving arithmetic, mandatory evidence on a management decision, single-decision
records, division isolation, audit atomicity. G4 gained 22 nodes (14 unit + 8 database). M9 is
IN PROGRESS.
**GATES OPEN:** G1, G2 (11 remaining Farm domains, entitlement source, idempotency merge, non-human
identity, installation `SUSPENDED`, both adapters), G3 (pen-test, rate limiting, machine identity), G4
for anything only exercised by the database and e2e suites (blocker 9 — those run in no CI job), G6,
G7, G8, G9, G10.

**AUTHORITY REQUIRED:** merge of #11 (and #813, #816, #12); everything in §9.

**STATUS: COMPLETE** for the bounded move. No gate was marked closed without evidence, and the
programme is not complete.
