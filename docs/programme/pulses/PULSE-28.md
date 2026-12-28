# Pulse 28 — 2026-12-28 — Publishing and distribution records, the last ABSENT Media OS domain that needed no human decision

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 28
**Sandbox:** fresh automation session; all three canonical repositories re-read from GitHub before any
work, no state inherited from a previous sandbox
**Deliverable:** 2 — Media OS (`church-media-os`)
**Directive section J report:** section 11 below

This record is append-only. It does not edit `ARK-ECOSYSTEM-001-REGISTER.md`, for the reason in
section 10 — the same reason pulses 16 to 27 gave.

---

## 1. Re-verification of pulse 27, before any work

| Pulse 27 claim | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `bbf6e67a` | `git ls-remote origin main` and `git rev-parse origin/main` | **confirmed** `bbf6e67a480377734d691d0b437d393d975c590b` |
| church-media-os `main` = `f53fe438` | GitHub commits API | **confirmed** `f53fe438f4294d2d4c30e54731b13b51b871413d` |
| rhema-farm-os `main` = `241ae03c` | GitHub commits API | **confirmed** `241ae03cbc255985d68080d44a46b13ed4f5f78a` |
| 20 open programme drafts before its own | `gh pr list --state open` on all three repositories | **21** before this pulse's pull request: Arkadia 11 (`#828`–`#838`), church-media-os 6 (`#12`–`#17`), rhema-farm-os 4 (`#7`, `#11`–`#13`). Pulse 27 opened `#838` after its own count, so the figures agree |
| `#838` is an open draft at `18e6280c` | `GET /pulls/838` | **confirmed** — `open`, `merged: false`, head `18e6280c933a6ee3ae37249bd52c0caa7d01544e` |
| Arkadia `main` red on 3 platform nodes; `#830` repairs them | `GET /pulls/830` | **`#830` still open, unmerged**. The node measurement was **not** re-run this pulse: this sandbox has no `pytest` installed and installing the full Arkadia dependency set is not this pulse's move. Recorded as **NOT RE-MEASURED**, not as confirmed and not as refuted |

Nothing in pulse 27's record was contradicted. Its §11 (register reconciliation owed) is carried
forward unchanged in section 10.

## 2. Move selection

Directive section F ranking, applied to the blockers as measured rather than as summarised.

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Non-human caller credential, entitlement source, rate-limit policy, anonymous key-write surface | **No** — owner decision |
| 2 | CONTRACT-01/02 unratified; 21 open drafts; nothing merged since `#827` | **No** — merge execution is human-only; a 22nd implementation lane on the platform is forbidden |
| 3 | Arkadia `main` red on 3 platform nodes | **No** — repaired by open draft `#830`; a duplicate repair is forbidden |
| 4 | Media OS domain 10 (publishing/distribution) — `ABSENT`, and pulse 27's named next move | **Yes** — needs no human decision and touches no file `#14`'s adapter opens |
| 5 | Tenant mapping (§5.5) before cross-product domain records | **No** — human authority |
| 6 | G7 operational acceptance (authorised identities, real database) | **No** — human/environment |
| 7 | Universal entity projections (project / task / approval) | Yes, but needs a design decision CONTRACT-02 does not answer |

Rank 4 was selected, exactly as pulse 27 recommended. No other move was attempted, and no Arkadia
platform file was touched.

## 3. The domain state before this pulse, measured

Pulse 05's audit recorded domain 10 as `ABSENT`, and that verdict was re-derived here rather than
inherited:

```
$ grep -n "PublishingStatus" -A 6 prisma/schema.prisma      # the only publishing vocabulary
enum PublishingStatus { UNPUBLISHED  SCHEDULED  PUBLISHED  WITHDRAWN }

$ git grep -ln "destination\|channelRef\|distribution" -- prisma/schema.prisma src/lib/domain src/app
src/lib/domain/editorial.ts        # EditorialChannel only: an intent, not a delivery
```

`PublishingStatus` was a status flag on `MediaAsset` with no destination, no delivery record, no
evidence reference and no withdrawal history. The editorial calendar (open `#13`, composed into
`#17`) schedules *intent* on a channel and flips a status to `PUBLISHED`; it records nothing about
where a delivered copy actually went. So the domain is genuinely `ABSENT`, and the calendar is not a
substitute for it.

## 4. What was built

Application: `church-media-os`, branch `feat/mediaos-distribution-records-01`, base
`feat/mediaos-review-and-calendar-composed-01` (`173dc44`).

### Schema and migration

`prisma/migrations/20261228090000_distribution_records/migration.sql` (generated with
`prisma migrate diff --from-migrations --to-schema-datamodel`, so the migration and the datamodel
cannot drift), adding:

| Model | Fields that carry the domain |
| --- | --- |
| `DistributionDestination` | `institutionId`, `channel` (`EditorialChannel` — the calendar's own vocabulary, not a second one), `name`, `externalRef?`, `status` (`ACTIVE`/`DISABLED`), `notes?`, `createdById`, `isDemo`; unique `(institutionId, channel, name)` |
| `DistributionRecord` | `destinationId`, `mediaAssetId`, **`mediaVersionId`**, `editorialEntryId?`, `deliveryMode`, `state` (`RECORDED`/`WITHDRAWN`), `evidenceRef?`, `note?`, `deliveredAt?`, `withdrawnAt?`, `withdrawalReason?`, `recordedById`; unique `(destinationId, mediaVersionId)` |

New enums: `DistributionDestinationStatus`, `DistributionRecordState`, `DeliveryMode`
(`MANUAL`/`AUTOMATED`).

Two absences are load-bearing and are stored as `null` rather than as defaults: a destination's
`externalRef` when the platform identifier was never recorded, and a delivery's `evidenceRef` when
nobody recorded where the copy can be found. **Unknown is not zero**, and the two tests that name
these (`keeps a missing evidence reference as null rather than inventing one`,
`registers a destination and records the absent external reference as null`) fail if a default is
introduced.

### Server-side enforcement — `src/lib/domain/distribution.ts`

| Rule | Implementation |
| --- | --- |
| Read vs mutate | `distribution.read` for every read (all five roles), `distribution.manage` for every mutation (OWNER/ADMIN only). A department lead gets read and is **refused** a destination change; a volunteer is refused a delivery |
| Destination state | a `DISABLED` destination refuses a new record; re-enabling is audited |
| Media lifecycle | `APPROVED`/`PUBLISHED` accepted; `ORIGINAL`/`REVIEW`/`ARCHIVED` refused with the lifecycle named in the message |
| Version binding | the `mediaVersionId` must belong to the asset **and** the institution, else `NotFoundError` |
| Calendar binding | a linked `EditorialEntry` must not schedule a different asset |
| Duplicate delivery | refused; a **withdrawn** version cannot be re-recorded (a re-publish is a new version, which is what the unique index encodes) |
| Automated dispatch | `DeliveryMode.AUTOMATED` → `409 DISPATCH_NOT_CONFIGURED`, and **no row is written** |
| Auditability | `distribution.destination_created`, `.destination_enabled/.destination_disabled`, `.recorded`, `.withdrawn` — each inside the mutation's own transaction |
| Tenant isolation | every query is scoped by `institutionId`; a foreign destination or record is `NotFoundError`, and a cross-institution delivery cannot be recorded |

### Surface

`/distribution` (Operations group in the nav): destinations with enable/disable, a delivery form
bound to one exact version (a single `assetId:versionId` picker split in the server action, so the
form cannot submit an asset with a version that is not its own), state/channel filters, the records
table with withdrawal + reason, and an "approved and not yet delivered" list.

The page states the honest position in its own copy: *"A delivery is recorded after it happens; this
system does not transmit anything itself."*

## 5. Verification, measured

| Command | Result |
| --- | --- |
| `npx vitest run tests/integration/distribution.test.ts` | **20 passed** |
| negative control A — the lifecycle gate deleted from `recordDistribution` | **3 failed / 17 passed**, exactly `refuses media that is not approved…`, `…still awaiting review`, `refuses automated dispatch…`; source restored byte-identically, **20 passed** |
| negative control B — `assertDeliveryModeSupported` call deleted | the automated-dispatch node reddens; restored |
| `npm test` (whole suite against a disposable `postgres:16`) | **17 files / 133 tests passed** — 113 on the base head, so `+20` is exactly this file |
| `npm run typecheck` | clean |
| `npm run lint` | clean (one unused-binding warning found and removed rather than suppressed) |
| `npm run build` | succeeds; `/distribution` appears in the route table |
| `npx prisma migrate deploy` on the disposable database | all four migrations apply |

**Environment hazard, recorded because it will recur.** This automation sandbox injects
`DATABASE_URL` for an unrelated database (`personal_writer`) merely because the variable name appears
in a command. `src/lib/db/safety.ts` correctly refuses it, so tests, migrations and the production
build must run with that variable unset and `CHURCH_MEDIA_OS_DATABASE_URL` pointed at the disposable
local database. The first build attempt failed exactly this way; the failure was the guard working,
not a defect. No real database was touched at any point.

## 6. The pull request is stacked, and its own gate will not run — stated, not hidden

`church-media-os` **#18**, draft, head `53b6ad7d`, base `173dc44` (`#17`'s head — not `main`).

Base choice: `prisma/schema.prisma`, `src/lib/auth/policy.ts`, `src/lib/validation/schemas.ts` and
`src/components/shell/nav.ts` are extended by `#12`/`#13`, which `#17` composes. Branching from
`main` would create a competing schema region and textual conflicts — the composition cost pulse 08
was created to stop paying twice.

Cost, measured rather than assumed: at this base both `ci.yml` and `validate.yml` still declare
`pull_request.branches: [main]`, so GitHub will run **no gate** on this stacked pull request:

```
$ grep -n "branches" .github/workflows/ci.yml .github/workflows/validate.yml
.github/workflows/ci.yml:5:    branches: [main]
.github/workflows/ci.yml:7:    branches: [main]
.github/workflows/validate.yml:5:    branches: [main]
.github/workflows/validate.yml:7:    branches: [main, 'demo/**']
```

That defect is repaired on open pull request **#16**; duplicating it here would be a competing
implementation of the same fix. **G5 for `#18` is therefore `NOT SELECTED`, not green.** The table in
section 5 is a local execution of the same command set CI runs, and is offered as such.

## 7. Gates

| Gate | Movement |
| --- | --- |
| G1 Architecture | **advanced** — domain 10 now has a model; the delivery vocabulary reuses `EditorialChannel` instead of introducing a parallel channel enum |
| G2 Implementation | **advanced** — model + server paths + page exist; the requirement text ("nothing leaves the system") is now enforced and testable rather than accidental |
| G3 Security | **advanced (measured)** — permission split, tenant isolation, lifecycle gate and the automated-dispatch refusal are exercised by tests in both polarities. No pen test; machine identity and entitlement source unchanged |
| G4 Testing | **advanced** — 20 new nodes, with two negative controls proving they bind to the guards they name |
| G5 CI | **OPEN, and not claimable** — the stacked base is base-filtered; `#16` must land and the base be retargeted before any CI result exists |
| G6 Integration | **not moved** — no adapter was drawn onto distribution, and `adapter_state` was not touched |
| G7 Operational acceptance | **OPEN** — no authorised identity, no representative production data |
| G8 Documentation | **advanced** — the PR body and this record carry the reproduction commands and the environment hazard |
| G9 Human acceptance | **OPEN** |
| G10 Commissioning | **OPEN** — nothing deployed |

**Nothing is `DELIVERED`.** No merge occurred. Media OS domain 10 now moves from `ABSENT` to
`IMPLEMENTED + TESTED` on an unmerged branch.

## 8. Blockers, re-ranked

1. **SECURITY / DATA INTEGRITY (human).** Non-human caller credential, entitlement source, rate-limit
   policy, and the anonymous key-write surface in `api/key_routes.py`. Unchanged.
2. **GOVERNANCE (human).** CONTRACT-01/02 unratified; §15's seven approvals outstanding. Every merged
   slice stays `DELIVERED` at most.
3. **QUEUE (human merge).** 22 open drafts, none merged since `#827`. Media OS chain is now
   `#16` (CI selection) → `#17` (domains 9 + 4) → `#18` (domain 10). `#18` cannot be gate-verified
   until `#16` lands.
4. **PIPELINE (human merge).** Arkadia `main` red on 3 platform nodes; `#830` repairs them and must
   merge first. Not re-measured this pulse (section 1).
5. **ENFORCEMENT (human).** No branch protection and no rulesets in any of the three repositories, so
   a red check does not block a merge.
6. **ENVIRONMENT (human).** Media Vercel Preview lacks a `DATABASE_URL`. Not attributable to a PR.
7. **TENANT MAPPING (human, §5.5).** Still the gate before cross-product domain records.
8. **MISSING UNIVERSAL CAPABILITY.** Platform-owned project / task / approval projection — a design
   decision.
9. **DOCUMENTATION / OPERATIONS.** Adapter runbook per product, platform recovery procedure, retention
   statement.

## 9. Next eligible bounded move

**Pulse 29 — Media OS domain 12 (operational finance and costing).** It is the last `ABSENT` domain
in pulse 05's audit that needs no human decision, and it is the domain furthest from every open
Media OS branch's file set (no `#14` adapter file, no `#17` calendar file). It must not touch the
register, and it must not re-derive the schema region `#18` now owns without composing.

The alternative, deferred: extend pulse 27's live-exchange harness to the Media OS adapter (`#14`),
which would strengthen §E evidence for the second product. Deferred because Media OS already has a
live proof at pulse 13, and a `ABSENT` domain is worth more than a second observation of the same
behaviour.

What must **not** happen: a second Media OS adapter PR; a duplicate of `#16` or `#830`; any
`adapter_state` change without a live conformance run; any weakening of a check to make a product
pass; a 23rd draft that rewrites the register.

## 10. Register reconciliation owed

`main`'s `ARK-ECOSYSTEM-001-REGISTER.md` still describes pulse 03b. Pulses 04–28 live only on
branches. Open drafts **#828** and **#829** already edit that file, and pulses 16–27 each declined to
add a third editor; this pulse does the same. The reconciliation stays owed as **one** bounded move,
and its content is now larger, not smaller:

- §0 header table (three repositories at `bbf6e67a` / `f53fe438` / `241ae03c`);
- §2 capability table — installation `SUSPENDED`/`RESUME`, idempotency, `/api/platform/v1/me`,
  `api/rate_limit.py` and the platform payload contract exist on `main` or on named branches but are
  recorded absent;
- §2 Deliverable 2 domain table — domain 9 (review) and domain 4 (calendar) are on `#17`, domain 10
  (publishing/distribution) is on `#18`; the pulse-05 counts (`6 PRESENT / 3 PARTIAL / 3 ABSENT`) no
  longer describe the branches;
- §5 pulse ledger rows for pulses 12–28;
- §6/§7/§8 — the file contains two `## 7` headings and two `## 8` headings and no `## 9`;
- §9 queue inventory (22 open drafts, one of which supersedes two).

## 11. Directive section J report

```
PROGRAMME: Arkadia Ecosystem Integration Programme
PULSE:     28
SANDBOX:   fresh session; three canonical repositories re-read from GitHub, no state inherited
DELIVERABLE: Media OS (Deliverable 2) — domain 10, publishing and distribution
REPOSITORY: Arkadia-Oversoul-Prism/church-media-os
BASE SHA:  173dc44b00660397c7568c487bf0a85edb2572e1 (PR #17 head; main is f53fe438f4294d2d4c30e54731b13b51b871413d)
FINAL SHA: 53b6ad7dd611cbd2e156484534e206921376a479
BOUNDED MOVE: implement the ABSENT publishing/distribution domain as a record domain with
              server-enforced gates, an audit trail, a UI surface, and negative controls
IMPLEMENTATION: prisma/schema.prisma (2 models, 3 enums, back-relations);
              prisma/migrations/20261228090000_distribution_records/migration.sql;
              src/lib/domain/distribution.ts; src/lib/domain/guards.ts;
              src/lib/auth/policy.ts (distribution.read/manage); src/lib/validation/schemas.ts;
              src/app/actions/distribution.ts; src/app/(app)/distribution/page.tsx;
              src/components/shell/nav.ts; tests/integration/distribution.test.ts
TESTS:        new file 20 passed; negative controls 3 failed / 17 passed then restored;
              full suite 133 passed (113 at base, +20); typecheck clean; lint clean;
              production build succeeds and emits /distribution; migrate deploy applies 4 migrations
CI:          NOT SELECTED — stacked base is base-filtered (ci.yml/validate.yml still
              pull_request.branches:[main]); repair is open #16, not duplicated here
PR:          church-media-os #18 (draft), base feat/mediaos-review-and-calendar-composed-01
EVIDENCE:     this record; the pull request body; local logs for the runs above
GATES CLOSED: none at programme level
GATES OPEN:   G5 (no CI at this base; #16 must land), G6 (deployment/authorised identity half),
              G7, G9, G10, plus contract ratification
BLOCKERS:     contract ratification; 22 unmerged drafts; Arkadia main red pending #830;
              no branch protection; tenant mapping (§5.5); universal projections; adapter runbook
NEXT PULSE:   Media OS domain 12 — operational finance and costing
AUTHORITY REQUIRED: merges of #16, #17, #18, #830 and the rest of the queue; branch protection;
              CONTRACT-01/02 ratification and §15 approvals; entitlement and unattended-credential
              decisions; the §5.5 tenant mapping; Vercel Preview configuration; every deployment,
              production data access and commissioning act
STATUS:       COMPLETE for the bounded move. The programme is not complete; nothing is DELIVERED,
              ACCEPTED or COMMISSIONED.
```

## 12. Post-push observations (append-only)

Recorded after the two pull requests existed, because both are measurements rather than intentions.

| Observation | Measurement | Result |
| --- | --- | --- |
| `#18`'s head is not gate-selected | `GET /commits/53b6ad7d/check-runs` | **one** check-run, `Vercel Preview Comments` (success). No `CI`, no `validate`. Section 6 predicted this from the workflow filters; this is the observation that confirms it, so **G5 for `#18` is `NOT SELECTED`** on evidence, not only on reading |
| `#18` is mergeable against its stacked base | `gh pr view 18 --json mergeable,baseRefName` | `MERGEABLE`, base `feat/mediaos-review-and-calendar-composed-01` |
| This record's own pull request | `GET /commits/46080c91/check-runs` | `Full-history secret scan`, `root-doc-deployment-host`, `beta-beta-01-english`, `beta-beta-02-hausa`, `bundle-beta-evidence`, `provider-forensics` **success**; `native-arkadia-golden-workflow` in progress (the workflow this register already classifies as a property of the live external provider, §5.2) |

The distinction worth keeping: `MERGEABLE` is a textual fact about a base, and a green `Vercel Preview
Comments` check is a comment-poster, not a test suite. Neither is gate evidence for Media OS.

Re-read at the end of the pulse: all **seven** check-runs on `e45adecd` are `completed/success`,
including `native-arkadia-golden-workflow`, which was still in progress in the row above. The earlier
row is kept verbatim rather than edited: it records what was true when it was read.
