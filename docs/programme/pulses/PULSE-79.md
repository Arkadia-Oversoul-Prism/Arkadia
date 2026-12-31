# Pulse 79 — Farm OS domain 13: a forecast path that refuses to invent a number

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Date:** 2026-12-31
**Deliverable:** Farm OS (Deliverable 3), directive domain 13 — *reporting and forecasting*
**Repository under change:** `Arkadia-Oversoul-Prism/rhema-farm-os`
**Record repository:** `Arkadia-Oversoul-Prism/Arkadia` (this branch)

## 1. State reconstructed before any mutation

Three repositories re-read from GitHub at pulse start, not carried over from a checkpoint.

| Repository | `main` | Open drafts | Note |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `3716ef77` | **32** (`#863`–`#894`) | `main` is the pulse-46 merge; pulses 47–78 exist only on unmerged branches |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **10** (`#20`–`#29`) | `main` red; `#20` is its green repair |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **12** (`#14`–`#25`) | `main` red; the queue is a stack, not a line |

The pulse-78 record (`#894`) recommended "Farm domain 13 (reporting and forecasting) **or** domain 9
(workforce), both product-owned and neither waits on a human". Pulse 77's own title is a warning
that a recommended next move had already been satisfied, so the recommendation was **verified
against the executable contract** rather than trusted:

```
id: 13, state: "PARTIAL",
requires: { models: ["DailyReport","Forecast"], routes: ["daily-reports","summary"], tests: [E2E] },
gap: ["Daily reports and summaries only; no forecast path at all"]
```

`grep -n "^model" prisma/schema.prisma` at the stack top `3769966` lists `DailyReport` and **no
`Forecast`**; `find src/app/api -name route.ts` lists **no** forecast route. The gap was accurate,
so the recommended move was still open.

## 2. Bounded move

Close Farm domain 13's recorded gap: give the product a forecast path, and make its honesty
properties executable rather than documented.

## 3. What was built

| Layer | File | Substance |
| --- | --- | --- |
| Model | `prisma/schema.prisma` | `Forecast` + `ForecastMetric`, `ForecastMethod`, `ForecastState`; relations on `Division` and `User` |
| Migration | `prisma/migrations/20270103120000_farm_forecasts/` | additive: three enums, one table, two indexes, two FKs |
| Pure rules | `src/lib/forecast-rules.ts` | `assessBasis`, `project`, `dominantUnit`, `describeAssumption` — no DB, no clock |
| Service | `src/lib/services/forecasting.ts` | `generateForecast`, `listForecasts`, `readForecast`; sampling, projection, audit |
| Routes | `src/app/api/forecasts/route.ts`, `.../[id]/route.ts` | `GET`/`POST` list+generate, `GET` one |
| Proofs | `tests/unit/forecast-rules.test.ts` (13), `tests/atomicity/forecasts.test.ts` (12) | rules and database behaviour |
| Contract | `tests/acceptance/domain-contract.ts` | domain 13 `PARTIAL` → `PRESENT`; floor 13 → 14 |
| Doc | `docs/programme/DOMAIN-13-REPORTING-AND-FORECASTING.md` | decisions and what is still open |

### The three properties, and why they are the substance of the slice

1. **A day nobody reported on is not a day of zero.** The sample is the set of days the division
   filed a daily report. A calendar day with no report is absent from the sample, not filled with
   `0`; coverage (`observedDays / expectedDays`) is stored and returned rather than assumed away.
2. **A basis that cannot support a projection produces no number.** Under 7 observed days or under
   50% coverage, the row is persisted with `state = INSUFFICIENT`, every numeric column `NULL`, and
   a `gap` naming the shortfall. A null projection is distinguishable from a projection of zero.
3. **Derived is not confirmed.** Generation writes no harvest, report or stock movement (proved by
   counting those tables around a generation). The row stores the daily sample, the fitted values
   and the assumption, so the number can be re-derived and challenged.

Excluded-and-counted rather than summed as zero: `HarvestRecord.quantityStatus = UNKNOWN` (an
unweighed harvest is not a harvest of nothing) and `AquacultureFeedingEvent.status = NOT_FED` (that
row's quantity is what was withheld, not consumed).

## 4. Tests — measured, then CI-verified

Local environment: disposable `postgres:17` container via `sudo docker`; `DATABASE_URL` and
`TEST_DATABASE_URL` both overridden to it, because this sandbox injects unrelated values.

| Gate | Command | Local | CI (`validate`, run `52954450862`) |
| --- | --- | --- | --- |
| Schema | `npx prisma validate` | valid | — |
| Migration | `npx prisma migrate deploy` | applied | `Applying migration 20270103120000_farm_forecasts` |
| Types | `npm run typecheck` | clean | in `validate-and-test` |
| Unit | `npm run test:unit` | 271 passed | `# tests 271 / # pass 271 / # fail 0` |
| Acceptance | `npm run test:acceptance` | 24 passed | `# tests 24 / # pass 24 / # fail 0` |
| Atomicity | `tests/atomicity/*` | 182 passed | `# tests 182 / # pass 182 / # fail 0` |
| End to end | `tests/e2e/*` | 16 passed | `# tests 16 / # pass 16 / # fail 0` |
| Build | `npm run build` | success | emits `/api/forecasts`, `/api/forecasts/[id]` |

Baselines were 258 unit and 170 atomicity at the stack top, so the deltas are exactly the new
files' 13 and 12 nodes. The CI log names the new nodes rather than only reporting a green job:
`ok 97 - generating a forecast writes no operational record`,
`ok 98 - every generated forecast carries exactly one audit event naming its division`.

### Negative controls (both restored byte-identically)

- Dropping the `quantityStatus = UNKNOWN` exclusion from the harvest sampler reddens exactly **2**
  nodes — the projection and the stored-basis assertions. The fixture carries a `quantity: 99` row
  whose status says it was never established, so the status, not the number, decides.
- Making `assessBasis` always usable reddens **1** database node and **3** rule nodes.

## 5. CI

Head `68eebc519593902de2b3c7058c38f41425a0c799`. **3/3 check-runs `success`**: `validate`,
`validate-and-test` (`ci.yml`), `Vercel Preview Comments`. Read from the step log, not the
conclusion. `validate.yml` is the one that executes the database suites and the build; a green
`validate-and-test` alone would have said nothing about the 182 atomicity nodes.

## 6. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
**PULSE:** 79
**SANDBOX:** fresh session; three repositories re-read before any mutation
**DELIVERABLE:** Farm OS (Deliverable 3) — domain 13, reporting and forecasting
**REPOSITORY:** `Arkadia-Oversoul-Prism/rhema-farm-os` (code); this repository (record)
**BASE SHA:** `3769966` (Farm `#25` head); Arkadia `main` `3716ef77` untouched
**FINAL SHA:** `68eebc519593902de2b3c7058c38f41425a0c799` (PR `rhema-farm-os` **#26**)
**BOUNDED MOVE:** close Farm domain 13's recorded gap with a forecast path whose insufficient-data
and provenance properties are enforced, and advance the domain to `PRESENT` in the executable
contract.
**IMPLEMENTATION:** one additive model + migration, four pure rules, a service with an
`INSUFFICIENT`-honest read model, two routes, two guard files (25 nodes), the contract and floor
advance, one audit action registered, one domain record.
**TESTS:** unit 258 → 271; acceptance 24; atomicity 170 → 182; e2e 16; typecheck 0 errors; build 0
errors; two negative controls.
**CI:** **VERIFIED green at the exact head** — 3/3 check-runs `success`, with the migration, the
built routes and the new nodes read from the step log.
**PR:** `rhema-farm-os` **#26** (draft, stacked on `#25`); this branch (draft, off `main`)
**EVIDENCE:** `docs/programme/evidence/pulse-79/`
**GATES CLOSED:** none
**GATES OPEN:** G5 is green for this head but the PR is unmerged, so nothing is delivered; G6
deployed leg unmeasured; G7, G8, G9, G10 open; CONTRACT-01/02 unratified; Farm domains 9 and 13
— 13 is now `PRESENT`, 9 remains `PARTIAL`.
**BLOCKERS:** rank 3 (both product `main`s red, repairs unmerged — human merge); rank 2 (contract
ratification); rank 4 (six universal entities need a CONTRACT decision, not a slice); structural
(the Arkadia register on `main` is 32 pulses behind the programme).
**NEXT PULSE:** Farm domain 9 (workforce, roster, competencies) — the only remaining `PARTIAL`
domain, stacked on this head.
**AUTHORITY REQUIRED:** human merges (Arkadia `#863`–`#894`, media `#20`–`#29`, farm `#14`–`#26` in
stack order); ratification of CONTRACT-01/02; the entitlement-source and machine-identity
decisions; any deployment, data mutation or commissioning act.
**STATUS:** COMPLETE (the bounded move landed on a branch, tested, CI-verified, with controls).
Not merged, not deployed, not accepted.

## 7. What this pulse did not do

No merge, no deployment, no production data mutation, no credential change, no acceptance. The
database was a disposable container and was removed with it. No gate at programme level was closed:
a `PRESENT` domain means the evidence resolves, not that the capability is accepted.
