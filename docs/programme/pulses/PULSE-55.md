# Pulse 55 — the production had a calendar but no project to describe, and the domain audit that said so had itself gone stale

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 55
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Media OS (Deliverable 2) — domain 3, production projects and briefs
**Directive section J report:** section 8

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Every claim below was re-read from GitHub, with the full
40-character SHA wherever a revision was involved.

| Claim inherited from pulse 54 / the register | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `3716ef77` | `git rev-parse origin/main` after `git fetch` | **confirmed** `3716ef77bebfd3b60b75a3745cc0af6b1e96f634` |
| Arkadia open drafts = seven (#863–#869) | `gh pr list --state open` | **stale** — **eight** (#863–#870). Pulse 54's record PR #870 is the eighth |
| #863–#866 are a stack | `git merge-base --is-ancestor` / `git rev-list --count base..head` | **confirmed** — one base (`3716ef77`), 3 / 6 / 8 / 10 commits ahead: each contains its predecessor |
| #867–#870 branch from `main` | same | **confirmed** — 3 / 2 / 3 / 2 commits ahead of `3716ef77`, none contains another |
| Arkadia `main` CI | `commits/3716ef77…/check-runs` | 18 runs: **17 `success`**, 1 `skipped`, **0 failure** |
| Media OS `main` = `df3dd60d`, red | `commits/main` + `check-runs` | **confirmed** — 2 runs, **both `failure`** |
| Farm OS `main` = `f8e10472`, red | same | **confirmed** — 3 runs, **2 `failure`**, 1 `success` |
| Media `#20` / `#21` / `#22` stacked, unmerged | `pulls/{20,21,22}.baseRefName` | **confirmed** — `main → #20 → #21 → #22`; #22's head `90a95ec` carries 3/3 `success` |
| Farm `#14` / `#15` / `#16` stacked | `pulls/{14,15,16}.baseRefName` | **confirmed** — `main → #14 → #15 → #16` |

One correction, stated rather than silently applied: the Arkadia queue is **eight** drafts, not
seven. Pulse 54 could not count its own record PR because that PR did not exist when it measured.

**A second correction, and the reason this pulse's audit is re-derived rather than inherited.** The
register's Media domain table (§2, "Domain audit (pulse 05, measured against `f53fe438`)") still
records domains **4, 10 and 12 as `ABSENT`**, and domain 13 as `PARTIAL (protection)`. The tree at
`#22`'s head contradicts that on four rows: `EditorialEntry` + `prisma/migrations/20261227120000_editorial_calendar`
exist (domain 4), `DistributionDestination`/`DistributionRecord` + `20261228090000_distribution_records`
exist (domain 10), `Budget`/`BudgetLine`/`CostEntry` + `20261230120000_operational_finance` exist
(domain 12, from #21), and `RetentionPolicy`/`DataSubjectRequest`/`RedactionEntry` +
`20261230051201_data_protection` exist (domain 13, from #22). The audit was correct when it was
taken and wrong now. It is recorded here, not rewritten in place.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security / data integrity | **No — closed.** F-1 and F-1b are merged on `main`; F-2 (dev-mode unsigned identity) is an operator/Firebase decision, not code. |
| 2 | Contract ratification (CONTRACT-01/02) | **No** — owner authority. |
| 3 | Broken product pipelines | **No.** Both repairs are green at their heads and unmerged: Media `#20` `c7b34c56`, Farm `#14` `5aafa0ce`. BLOCKED on a human merge. |
| 4 | Missing universal capabilities | **No — occupied.** Matrix rows 8, 12, 13, 14 are claimed by open heads `#863`–`#866`; a parallel branch would compete on the same files (`tests/test_arkadia_one_foundation_acceptance.py`, the workspace router), which §D forbids. |
| 5 | Missing integration contracts | **No** — the entitlement source and machine identity are owner decisions (CONTRACT-02 §4.2, §13). |
| 6 | **Incomplete product workflows** | **Yes.** Media domain 3 measures `PARTIAL` at `#22`'s head — a `Service` event and `ProductionTask` exist, but nothing carries a creative brief, a deliverable list or a project lifecycle — and no open head touches it. |
| 7–8 | Acceptance tests, operations | Blocked behind rank 3 for a trustworthy verdict, or contended. |

Rank 6 was selected. The decisive fact is not that the domain was believed missing: it is that the
audit naming it had gone stale in four other rows, so the state was **re-measured from the tree**
before a slice was chosen.

## 3. The bounded move

One product domain, one repository, plus the gate that will judge it.

| Change | Path |
| --- | --- |
| Schema: `Project`, `CreativeBrief`, `ProjectDeliverable`, 3 enums, nullable `ProductionTask.projectId` | `prisma/schema.prisma` |
| Additive migration (3 enums, 3 tables, 1 nullable column, indexes) | `prisma/migrations/20261230061043_production_projects/` |
| Domain module: two transition maps, previews, brief revisions, deliverable evidence and acceptance | `src/lib/domain/projects.ts` |
| Finders | `src/lib/domain/guards.ts` |
| Permissions `project.read` / `project.create` / `project.manage` | `src/lib/auth/policy.ts` |
| Zod contracts | `src/lib/validation/schemas.ts` |
| Server actions | `src/app/actions/projects.ts` |
| Register and detail surfaces, nav entry, status labels | `src/app/(app)/projects/`, `src/components/shell/nav.ts`, `src/components/domain/status-pill.tsx` |
| 23 integration nodes | `tests/integration/projects.test.ts` |
| This record and the register append | `docs/programme/` |

The design choices that are properties rather than preferences:

- **Briefs are append-only revisions.** A revision records what was asked for at the time; editing
  the previous row would destroy the record of what the team was actually working to.
- **Delivery carries evidence; acceptance needs a second pair of eyes.** `PLANNED → DELIVERED`
  requires a linked asset or a note, and the person who delivered a record cannot also accept it.
- **The lifecycle is a declared map.** Illegal edges are refused with a reason instead of being
  silently ignored, and `COMPLETE`/`CANCELLED` are terminal.

## 4. What the measurement found

```
branch head  8f25b66e47e03df0051a2f2764b93f7f6cbac50a   (base: #22 head 90a95ecb)
npx prisma validate        -> valid
npx prisma migrate deploy  -> All migrations have been successfully applied
npm run typecheck          -> clean
npm run lint               -> clean
npm test                   -> 25 files passed | 280 tests passed
npm run build              -> Compiled successfully; ƒ /projects 1.63 kB, ƒ /projects/[id] 1.58 kB
```

Attribution measured, not inferred: baseline **257 passed** (pulse 54's recorded figure
reproduces), branch **280 passed** — delta **+23**, exactly the new file's node count.

Migration additivity measured, not assumed:
`grep -inE "DROP |ALTER COLUMN|DELETE FROM|TRUNCATE|RENAME " <migration>.sql` → no match.

### Negative controls

Each mutation was applied to production code, measured, and restored byte-identically.

| Control | Mutation | Observed |
| --- | --- | --- |
| A | self-acceptance guard removed | `1 failed \| 22 passed (23)` — exactly the self-acceptance node |
| B | brief requirement removed from `DRAFT → PLANNED` | `1 failed \| 22 passed (23)` — exactly the no-brief node |
| C | `ACCEPTED` added to `PLANNED`'s deliverable edges | `1 failed \| 22 passed (23)` — exactly the illegal-move node |
| D | institution filter dropped from `findProject` | `1 failed \| 22 passed (23)` — exactly the tenant-isolation node |

**Control B earned its keep.** On the first attempt it read `23 passed`: the no-brief node passed
*with the requirement removed*, because the empty-deliverable check refused the same transition. The
node asserted a refusal, not the refusal. It now records a deliverable first so the brief is the
only missing prerequisite, and the control reddens it (second commit `8f25b66`). A control that only
asserts "something refused" cannot tell two guards apart.

## 5. The audit defect this pulse did not repair

The register's Media domain table is stale on four rows (§1). Re-deriving the whole table is a
separate bounded move: it needs the same evidence-per-row treatment this pulse gave domain 3, and
folding it into a domain implementation would make a code change and a measurement change
indistinguishable in review. Recorded as the next eligible move below.

## 6. What this pulse did not do

- It did not merge anything. All eight Arkadia drafts, all four Media drafts and all three Farm
  drafts remain open; merge execution is a human decision.
- It did not repair Media OS `main`. `main` stays red until a human merges `#20`.
- It did not re-derive the other twelve Media domain rows, and does not claim their states are
  current — it records that four of them are demonstrably stale.
- It did not implement domain 8 (post-production render/edit stage tracking), domain 10's transport
  (`DISPATCH_ADAPTER` is still `NOT_CONFIGURED`), or domain 11's analytics half.
- It did not touch `api/main.py`, the platform adapter contract, or any Arkadia One capability row.
- It did not close a programme gate: domain 3 moves `PARTIAL → IMPLEMENTED + TESTED` **on an
  unmerged branch**.

## 7. Register append

`docs/programme/ARK-ECOSYSTEM-001-REGISTER.md` §19 records this pulse's measured state, the
re-derived domain-3 row, and the audit-staleness finding. Sections 11 and 12 were left
byte-identical, per the same rule pulse 54 applied to section 12.

## 8. Directive section J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme
**PULSE:** 55
**SANDBOX:** fresh session; no inherited state
**DELIVERABLE:** Media OS (Deliverable 2) — domain 3, production projects and briefs
**REPOSITORY:** `Arkadia-Oversoul-Prism/church-media-os` (code), `Arkadia-Oversoul-Prism/Arkadia` (record)
**BASE SHA:** `90a95ecb7746ad0665f046404424c9e90ac23bfb` (Media `#22` head) / `3716ef77bebfd3b60b75a3745cc0af6b1e96f634` (Arkadia `main`)
**FINAL SHA:** Media `8f25b66e47e03df0051a2f2764b93f7f6cbac50a` (PR **#23**); Arkadia — the commit carrying this record
**BOUNDED MOVE:** implement domain 3 — a project entity, an append-only creative brief chain, a deliverable ledger with evidence-bearing delivery and second-person acceptance, and a guarded lifecycle
**IMPLEMENTATION:** 3 models + 3 enums + additive migration; domain module with two transition maps; 3 permissions; 6 Zod contracts; 6 server actions; `/projects` and `/projects/[id]` surfaces; nav entry; nullable `ProductionTask.projectId`
**TESTS:** `npm test` **280/280** (baseline 257, +23 attributed by count and by file); `tsc` and `lint` clean; production build EXIT=0 with both routes emitted; four negative controls
**CI:** Media `8f25b66` check-runs **3/3 `success`** — `Typecheck, lint, tests, build` (migrations against an isolated PostgreSQL service, unit and integration suites, production build), `validate`, `Vercel Preview Comments`. The commit **status** roll-up is `failure`, and the failing context is `Vercel` — which is `failure` on media `main` `df3dd60d`, on `#21`'s head `586bfa44` and on `#22`'s head `90a95ec` alike (all three measured this pulse). It is therefore pre-existing across the whole stack, not attributable to this branch, and it is recorded rather than explained away. A green check-run set is not a green commit status, and neither is a merge.
**PR:** **#23** (draft, base `feat/mediaos-data-protection-domain-01`, i.e. stacked on `#22` → `#21` → `#20` → `main`) — new; plus this record PR
**EVIDENCE:** `docs/programme/evidence/pulse-55/measurements.txt` (this repository); this file and register §19; the PR body carries the before/after and the control matrix
**GATES CLOSED:** none. Domain 3 moves `PARTIAL → IMPLEMENTED + TESTED` on an unmerged branch
**GATES OPEN:** G1 (schema/admin review outstanding), G5 (CI read after push), G6 (deployed leg unmeasured), G7, G8, G9, G10
**BLOCKERS:** Media and Farm `main` red pending human merges (`#20`, `#14`); CONTRACT-01/02 unratified; no machine identity; no authorised identity has exercised a product workflow; the register's Media domain table is stale on four rows
**NEXT PULSE:** re-derive the Media domain table row by row at the head of the stack (`#23`) and record it as a measurement section — four rows are demonstrably stale, and the remaining domain work cannot be ranked until the table is true. If a product slice is preferred instead: Farm OS domains 5 (canine operations), 8 (procurement), 9 (workforce) and 13 (reporting/forecasting) remain `PARTIAL`, and Farm's own audit is older than Media's
**AUTHORITY REQUIRED:** human merge of `#20` → `#21` → `#22` → `#23`; ratification of CONTRACT-01/02; the machine-identity decision
**STATUS:** COMPLETE
