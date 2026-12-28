# Pulse 26 — Media OS domain composition: #12 + #13 on one exact head

**Programme:** `ARK-ECOSYSTEM-001` — Arkadia Ecosystem Integration Programme
**Deliverable:** 2 — Media OS
**Repository:** `Arkadia-Oversoul-Prism/church-media-os`
**Base:** `main` `f53fe438f4294d2d4c30e54731b13b51b871413d` (verified by `git ls-remote` at pulse start)
**Pulse head:** `feat/mediaos-review-and-calendar-composed-01` — see §7 for the exact SHA
**Pull request:** church-media-os **#17** (draft)
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub; no state inherited
from a prior sandbox

State vocabulary, unchanged: `DESIGNED -> IMPLEMENTED -> TESTED -> ACCEPTED -> DELIVERED ->
COMMISSIONED`. This pulse reaches `IMPLEMENTED + TESTED` for two composed domains in one head. It
does not reach `DELIVERED` (unmerged) and cannot reach `ACCEPTED` (human act).

---

## 1. Starting state, re-derived from GitHub

| Repository | Ref observed | SHA | How |
| --- | --- | --- | --- |
| Arkadia | `main` | `bbf6e67a480377734d691d0b437d393d975c590b` | `git ls-remote` |
| church-media-os | `main` | `f53fe438f4294d2d4c30e54731b13b51b871413d` | `git ls-remote` |
| church-media-os | `refs/pull/12/head` | `d69c13b3f89886813242fd976c9c26fc90bd976a` | `git ls-remote` |
| church-media-os | `refs/pull/13/head` | `9c3ebb3645d775b3050996697fe4eddbe7765723` | `git ls-remote` |
| rhema-farm-os | `main` | `241ae03cbc255985d68080d44a46b13ed4f5f78a` | `git ls-remote` |

Open pull requests at pulse start (re-read, not carried over): Arkadia **9** drafts (#828–#836),
church-media-os **5** drafts (#12, #13, #14, #15, #16), rhema-farm-os **4** (#7, #11, #12, #13).
Nothing was merged between pulse 25's head `bbf6e67a` and this pulse's start; `main` is unchanged.

**Pulse 25's claim was re-verified, not inherited.** Its recommendation named #12 + #13 composition
as the next eligible bounded move and recorded that the two pull requests *conflict* on two files.
§3 measures that claim directly.

---

## 2. The bounded move

Compose Media OS #12 (media review decisions) and #13 (editorial calendar) into one exact head, prove
both domains against a real PostgreSQL instance, and prove the composed schema and migration order
are sound — without touching a church-specific workflow, a permission, a migration or a page beyond
what the two slices already carry.

One bounded move. No second lane. No Arkadia implementation draft was opened (nine remain unmerged).

---

## 3. Correction: the recorded conflict does not reproduce

Pulse 25 recorded a textual conflict between #12 and #13 on `prisma/schema.prisma` and
`src/lib/validation/schemas.ts`. Both files **are** touched by both pull requests, but the edits do
not conflict:

| # | Measurement | Command / result |
| --- | --- | --- |
| 1 | Both touch the two files | `git diff --stat origin/main...pr12` → 1 line in `schemas.ts`; `...pr13` → 34 lines |
| 2 | Merge is textually clean | `git merge pr13` on the #12 branch → 0 unmerged paths (`git ls-files -u` empty) |
| 3 | Composition is order-independent | #12→#13 and #13→#12 both yield tree `9c5b9ab1440ef7953e3ea7372cebcded93a70683` |
| 4 | Migrations are additive and disjoint | `media_reviews` creates only `MediaReview`; `editorial_calendar` creates only `EditorialEntry`; no shared-table `ALTER` |

The edits are in different regions: #12 adds `rationale` to `mediaTransitionSchema`, #13 adds the
`EditorialChannel` import and six editorial schemas. Composition hazard was semantic, not textual.

This is recorded as a **correction**, not a reconciliation: pulse 25's statement was measured on a
different tree state and does not hold at `f53fe438`. The bounding conclusion it drew (compose, do
not force-push, do not open a competing PR) still stands and was followed.

---

## 4. Implementation

Three commits on `feat/mediaos-review-and-calendar-composed-01`:

| Commit | Content | Provenance |
| --- | --- | --- |
| `7568aa6` | review decisions bound to the reviewed `MediaVersion`; append-only `MediaReview`; mandatory rationale for change requests; admin approval stamp | squashed from #12 @ `d69c13b3` |
| `4695ab8` | `EditorialEntry` + `EditorialChannel`/`EditorialStatus`; approval-gated publication slots; calendar page, actions, nav, `calendar.*` permissions, timezone-correct slot windows | squashed from #13 @ `9c3ebb36` |
| `173dc44` | `tests/integration/composed-review-calendar.test.ts` — 5 nodes binding the two domains | this pulse |

21 files, +2287/−21. No file from either slice was rewritten during composition; the only new file
is the guard.

---

## 5. Verification against real PostgreSQL 17

Disposable `postgres:17` container on `127.0.0.1:5432` (`church_media_os_test`), started with
`sudo docker`; no production or hosted database was contacted.

```
Applying migration `20261217112401_init`
Applying migration `20261217112447_service_notes`
Applying migration `20261227001147_media_reviews`
Applying migration `20261227120000_editorial_calendar`
All migrations have been successfully applied.

npx prisma migrate diff --from-url $DATABASE_URL --to-schema-datamodel prisma/schema.prisma --exit-code
No difference detected.   (exit 0)
```

`No difference detected` is the load-bearing result: the four migrations reproduce the composed
schema exactly, so there is no shadow drift between DDL and `schema.prisma`.

| Command | `main` `f53fe438` | composed head |
| --- | --- | --- |
| `npm run typecheck` | not re-run (baseline assumed green; `CI` success on `main`) | clean |
| `npm run lint` | — | clean |
| `npm test` | **11 files / 67 passed** | **16 files / 113 passed** |
| `npm run build` | — | exit 0, `/calendar` route emitted |
| `prisma validate` | — | valid |

**Attribution by node identity, not by the count delta.** The `+5` files / `+46` nodes decompose
exactly, measured per file with `vitest list` on the composed tree:

| File | Nodes | Owner |
| --- | --- | --- |
| `tests/integration/media-review.test.ts` | 11 | #12 |
| `tests/integration/editorial-calendar.test.ts` | 16 | #13 |
| `tests/unit/editorial-window.test.ts` | 10 | #13 |
| `tests/unit/timezone-midnight.test.ts` | 4 | #13 |
| `tests/integration/composed-review-calendar.test.ts` | 5 | this pulse |

`tests/unit/firebase-session.test.ts` is edited by #12 but keeps its 4 nodes (it de-flakes a tamper
test; it does not add one). 11 + 16 + 10 + 4 + 5 = 46, which is exactly the measured delta.

---

## 6. The guard and its live negative controls

`tests/integration/composed-review-calendar.test.ts` (5 nodes):

1. an asset can hold a publication slot only after a **review decision** records the approval, and the
   calendar entry links to that same asset — with both `media.approved` and `editorial.scheduled`
   activity rows present;
2. a `MediaReview` and an `EditorialEntry` written in **one** `prisma.$transaction` roll back
   together — one datasource, not two;
3. one migration per domain, `media_reviews` before `editorial_calendar`;
4. each of the two migrations creates **exactly one** table and the sets are disjoint;
5. no migration creates a table `schema.prisma` does not declare.

Each was proven to bite against the real tree and the tree was restored byte-identically:

| Negative control | Result | Restore |
| --- | --- | --- |
| `20261227120000_editorial_calendar/` moved out of `prisma/migrations/` | **3 failed / 2 passed** — exactly nodes 3, 4, 5 | `sha256sum -c` → OK |
| `model EditorialEntry { … }` stripped from `prisma/schema.prisma` | **1 failed / 4 passed** — exactly node 5 | `sha256sum -c` → OK |
| restored tree | **5 passed** | — |

A guard that stays green under both controls would not be a guard; this one reddens on each defect
and only on the nodes that name it.

---

## 7. CI — measured on the pushed head, from the step logs

`#17` head `173dc44b00660397c7568c487bf0a85edb2572e1`, `mergeable = MERGEABLE`.

| Check | Result | Evidence |
| --- | --- | --- |
| `Typecheck, lint, tests, build` (`ci.yml`, run `52245933279`) | **success** (1m52s) | step log below |
| `validate` (`validate.yml`, run `52245933268`) | **success** (1m43s) | job conclusion |
| `Vercel Preview Comments` | pass | comment bot, not a build gate |
| `Vercel` (Preview deployment) | failure | **environmental, not attributable** — see below |

The job conclusion alone is not the evidence; the step log is. Read from run `52245933279`:

```
Apply migrations to the isolated PostgreSQL service
  Applying migration `20261227120000_editorial_calendar`
  All migrations have been successfully applied.
Unit and integration tests
  ✓ tests/integration/editorial-calendar.test.ts (16 tests)
  ✓ tests/integration/composed-review-calendar.test.ts (5 tests)
  Test Files  16 passed (16)
  Tests  113 passed (113)
Production build
  ✓ Compiled successfully in 8.5s
  ├ ƒ /calendar   1.56 kB   108 kB
```

`113 passed` on GitHub's runner is byte-identical to the local measurement (§5), so the local
PostgreSQL proof transfers to CI rather than being a sandbox artefact.

**Why the Vercel failure is not this head's.** The control is the other open heads: `Vercel` is
`failure` on **#13** `9c3ebb36`, **#14** `3f74ea7c`, **#15** `d022f1b8` and **#16** `15d323d5` — and
#16 changes only `.github/workflows/`. Meanwhile `Vercel` on `main` `f53fe438` is `success`, because
`main` only ever deploys the Production environment (which has `DATABASE_URL`) while Preview does not.
A failure present on a workflow-only pull request and absent from `main` is a property of the Preview
environment, i.e. register blocker 5, not of any diff. It is recorded, not dismissed, and it is not
repaired here: Preview configuration needs project-settings access the programme does not have.

The `CI` workflow typechecks, lints, migrates an isolated PostgreSQL service, runs `npm test` and
builds — every command this pulse ran locally, on a runner the programme does not control.

**The record's own pull request** (`#837`, docs-only) carried **7/7** check-runs `success` at head
`1e7eaa6f` (`Full-history secret scan`, `beta-beta-01-english`, `beta-beta-02-hausa`,
`bundle-beta-evidence`, `native-arkadia-golden-workflow`, `provider-forensics`,
`root-doc-deployment-host`). A later docs-only append to this file moves the tip; that claim is scoped
to the head named, and a documentation append does not change the class of change — an equality
assertion against the *current* tip would be unsatisfiable for the commit that records it.

---

## 8. Gates

| Gate | State |
| --- | --- |
| G1 Architecture | **PASS** — additive schema; each domain keeps its own authority; no cross-product dependency introduced |
| G2 Implementation | **PASS** for both domains in one composed application; no church-specific workflow altered |
| G3 Security | **Advanced, not closed** — server-enforced per-domain permissions, forbidden-path and cross-tenant negatives in both suites; no pen test; platform machine identity / entitlement source remain owner decisions |
| G4 Testing | **PASS** — real PostgreSQL 17, 113 nodes, two live negative controls |
| G5 CI | **PASS for the pushed head** `173dc44b`: `ci.yml` and `validate` success, and the `ci.yml` step log reports `Tests 113 passed (113)` and the `/calendar` route in the build. The Vercel Preview failure is environmental and is proven so by four control heads (§7). Not claimed as programme-wide |
| G6 Integration | no movement — the Media OS→Arkadia One adapter is #14 and does not contain these domains |
| G7 Operational acceptance | **OPEN** — no real identity, no representative production data, no deployed workflow exercised |
| G8 Documentation | this record + evidence; adapter runbook, platform recovery procedure and retention statement still owed |
| G9 Human acceptance | **OPEN** |
| G10 Commissioning | **OPEN** — nothing deployed, nothing requested |

Deliverable 2 domain coverage after this head, measured against §2 of the register: review/approval
(domain 9) and editorial calendar/scheduling (domain 4) both move from `PARTIAL`/`ABSENT` to
`IMPLEMENTED + TESTED` **on an unmerged head**. Merged counts do not change until a human merges.

---

## 9. Blockers, re-ranked (directive section F)

1. **SECURITY / DATA INTEGRITY (human).** Non-human caller credential, entitlement source, rate-limit
   policy, and the anonymous key-write surface in Arkadia (`api/key_routes.py` falls back to
   community/env targets for anonymous callers — source-level, runtime effect NOT TESTED). Unchanged;
   nothing in this pulse touches it.
2. **GOVERNANCE (human).** CONTRACT-01/02 unratified; §15's seven approvals outstanding. Every merged
   slice stays `DELIVERED` at most.
3. **PIPELINE (mixed).** Arkadia `main` still carries the #818 envelope regression
   (`tests/test_platform_idempotency.py` 3 failed at `bbf6e67a`), repaired by draft **#830**, which
   must merge before pulse 25's monitoring repair. Media OS `main` is green and its own CI now has
   both a PostgreSQL service and correct trigger scope (#11, #16).
4. **ENFORCEMENT (human).** `main` has no branch protection and no rulesets in any of the three
   repositories; a red check does not block a merge (#818 merged red).
5. **ENVIRONMENT (human).** Media OS Vercel Preview lacks `DATABASE_URL`. Not attributable to a PR.
6. **QUEUE (human merge).** Media OS now has **6** open drafts and one of them (#17) contains two of
   the others. Merging #17 makes #12 and #13 redundant; leaving all six open keeps the queue growing.
7. **MISSING UNIVERSAL CAPABILITY.** Platform-owned project/task/approval projection — design
   decision, unchanged.
8. **DOCUMENTATION / OPERATIONS.** Adapter runbook, platform recovery procedure, retention statement.

---

## 10. Next eligible bounded move

1. **Merge order, human.** `#830` (Arkadia) first, then #831/#833/#834/#835/#836 as their own
   evidence allows; Media OS **#17** supersedes #12 and #13, so closing them with #17 is the
   queue-reducing move — but the merge itself is the owner's.
2. **Next technical move — Media OS domain 10 (publishing and distribution) or 12 (operational
   finance and costing).** Both are the remaining `ABSENT` domains of Deliverable 2 and neither needs
   a human decision. Ranked by section F, `finance/costing` is broader and `publishing/distribution`
   is closer to the integration surface the adapter (#14) will need; **publishing/distribution** is
   the recommended next bounded move, because a distribution record is what a delivery integration
   would consume, and it does not touch any file #14 opens.
3. **Not this pulse's work, and not to be started:** a tenth Arkadia implementation draft, a
   duplicate of #830, a force-push to #13, or any adapter write path (blocked on ratification and on
   the explicit tenant mapping).

---

## 11. Register reconciliation owed

`main`'s `ARK-ECOSYSTEM-001-REGISTER.md` still describes pulse 03b, and pulses 04–26 live only on
branches. Two open drafts (**#828**, **#829**) already edit that file, so a third editor would create
the composition conflict pulse 08 existed to stop. This record is therefore a new file, conflict-free
against every open pull request, and the reconciliation stays owed as one bounded move:

- §0 header table (repositories/PRs at `bbf6e67a`);
- §2 capability table — `SUSPENDED`/`RESUME` installation routes, idempotency and `api/rate_limit.py`
  are recorded as absent but exist on `main`;
- §5 pulse ledger rows for pulses 12–26;
- §6/§7/§8 — the file contains **two** `## 7` and **two** `## 8` headings and no `## 9`, so the
  numbered structure is itself duplicated drift;
- §9 queue inventory (17 open drafts across the three repositories, one of which supersedes two).

A structural repair of the duplicated headings is part of that same move, not a separate one.

---

## 12. Directive section J report

```
PROGRAMME: Arkadia Ecosystem Integration Programme
PULSE:     26
SANDBOX:   fresh session; three canonical repositories re-read from GitHub, no state inherited
DELIVERABLE: Media OS
REPOSITORY: Arkadia-Oversoul-Prism/church-media-os
BASE SHA:  f53fe438f4294d2d4c30e54731b13b51b871413d
FINAL SHA: the commit carrying this file on prog/pulse-26-mediaos-domain-composition-01; the
           product head it records is 173dc44b00660397c7568c487bf0a85edb2572e1
BOUNDED MOVE: compose #12 (review decisions) and #13 (editorial calendar) into one exact head and
              prove the composed schema, migration order and both domains against real PostgreSQL
IMPLEMENTATION: church-media-os branch feat/mediaos-review-and-calendar-composed-01 - two composed
              slices (21 files, +2287/-21) plus tests/integration/composed-review-calendar.test.ts
              (5 nodes); no file from either slice rewritten
TESTS:        main f53fe438 -> 11 files / 67 passed
              composed head  -> 16 files / 113 passed (delta +5 files / +46 nodes, attributed
                per file with vitest list: 11 + 16 + 10 + 4 + 5)
              migrations applied in timestamp order on postgres:17; prisma migrate diff ->
                "No difference detected"
              typecheck clean; lint clean; build exit 0 with the /calendar route
              negative controls: migration removed -> 3 failed/2 passed (exactly nodes 3-5);
                model stripped -> 1 failed/4 passed (exactly node 5); both restored sha256-verified
CI:           run 52245933279 (ci.yml) success - step log "Tests 113 passed (113)", 16 files,
              migrations applied, build compiled with /calendar; run 52245933268 (validate) success;
              Vercel Preview failure environmental (control: #13/#14/#15/#16 all fail, #16 is
              workflow-only; main's Production Vercel status success)
PR:           church-media-os #17 (draft). Supersedes the content of #12 and #13 without merging
              either
EVIDENCE:     docs/control-plane/evidence/prog-pulse-26-mediaos-domain-composition-01/EVIDENCE.md
GATES CLOSED: G1, G2, G4 for the composed Media OS domains
GATES OPEN:   G3 (pen test, machine identity, entitlement), G5 beyond the measured head, G6, G7,
              G8, G9, G10, plus contract ratification
BLOCKERS:     contract ratification; 17 unmerged drafts; Arkadia main red pending #830; no branch
              protection anywhere; Vercel Preview environment; universal projections; runbook and
              recovery procedure
NEXT PULSE:   Media OS domain 10 - publishing and distribution records - as the ABSENT domain
              closest to the integration surface, on a branch that does not touch #14's files
AUTHORITY REQUIRED: merge of #17 (and disposal of #12/#13); merge of #830 and the Arkadia queue;
              branch protection; CONTRACT-01/02 ratification and section 15 approvals;
              entitlement-source and unattended-credential decisions; Vercel Preview configuration;
              every deployment, production data access and commissioning act
STATUS:       COMPLETE for the bounded move. The programme is not complete; nothing is DELIVERED,
              ACCEPTED or COMMISSIONED.
```
