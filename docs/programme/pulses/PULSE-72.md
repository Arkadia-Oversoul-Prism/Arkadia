# Pulse 72 — Media OS domain 11 could count, not trend; and the previous pulse's recommended move was reserved

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 72
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Media OS (Deliverable 2) — domain 11, reporting and analytics
**Directive section J report:** section 9

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Each claim was re-read from GitHub at the start of this pulse.

| Claim inherited from pulse 71 / the register | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` | `git fetch` + `gh api .../commits/main` | `3716ef77` — **matches** the register's §12.1 reading |
| Arkadia open drafts = **24** (#863–#886) | `gh pr list --state open` | **stale** — **25** (#863–#887); pulse 71's own PR is the 25th |
| `main` is red on three of its own gate nodes | ran the three suites locally | **confirmed**: `3 failed, 3 passed` — `test_openapi_boundary_determinism`, `test_openapi_security_production_contract`, `test_arkadia_one_foundation_acceptance::test_no_row_claims_progress_without_an_executable_assertion` |
| `main`'s CI is green | `commits/3716ef77.../check-runs` | **confirmed** — 18 `success`, 3 `skipped`, 0 `failure`. Both red gates are path-filtered and did not run at this revision, so the green is true and misleading |
| Media OS `main` = `df3dd60d`, open drafts #20–#25 | `gh api` + `gh pr list` | **confirmed**, and **all six heads carry all three checks `success`** |
| Farm OS `main` = `f8e10472`, open drafts #14–#23 | same | **confirmed** |

**One correction to the register, stated rather than silently applied.** Pulse 71's §12.1 records 24
open Arkadia drafts; the live count is 25, because #887 (pulse 71's own branch) is one of them. A
queue count taken while the pulse's own PR is open is off by one in the same direction every time.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | **Security / data integrity** — F-1 and F-1b | **No.** Both merged (`#852`, `#856`). Nothing open and unclaimed on this rank. |
| 2 | Architectural dependencies — CONTRACT-01/02 ratification | **No** — owner authority. |
| 3 | **Broken pipelines** — Arkadia `main` red on 3 gate nodes; both product `main`s red | **No.** Every repair exists and is green on its own head (#887, media #20, farm #14) and is **unmerged**. A second branch on the same files would be a competing implementation. BLOCKED on human merge. |
| 4 | Missing universal capabilities | **No — occupied.** All fifteen Arkadia One capability rows are claimed by an open head (#863 carries rows 13 and 14). |
| 5 | Missing integration proofs (§E) | **No — claimed.** #881 (contract-version negotiation) and #882 (failure isolation) hold the open slices; pulse 46's cross-product isolation is on `main`. |
| 6 | **Incomplete product workflows** — a required domain still `PARTIAL` and claimed by no head | **Yes.** |
| 7–8 | Acceptance suites, ops docs | Rank 6 outranks them, and Media's domain 11 had **no test at all**. |

### The recommended move was not eligible, and the reason matters

Pulse 71's `NEXT PULSE` line named `test_no_firebase_persistence_in_gate` as "the one genuine unowned
tree-debt node on `main`". Re-read against the node itself, that is wrong:

```
tests/test_ais_w2_living_gate_grove_handoff.py:117
    FINDING F-01 — this node is a PROXY-INVALIDATION awaiting a sovereign decision, not
    stale-assertion drift, and it is deliberately left failing here. … re-pinning would
    loosen a persistence boundary, which is a governance call, not test hygiene.
```

The node is a **reserved** failure, not unowned debt. Repairing it would be an agent loosening a
persistence boundary. It is recorded here as `HUMAN_AUTHORITY_REQUIRED`, not as work.

**Rank 6 was therefore selected**, and the measurement that decided *which* domain is in §3.

## 3. The gap, measured rather than inherited

The register's Media table (§20.1) was re-derived at `01b60b2` by pulse 56: **11 PRESENT / 2 PARTIAL
/ 0 ABSENT**. Domain 10 (publishing and distribution) is closed by #25's transport. Domain 11
(reporting and analytics) was recorded `PARTIAL — "no time-series or trend analysis"` and is claimed
by no open head.

Reading the tree at the stack tip `1e78466a`:

```
src/lib/domain/reports.ts            284 lines, every figure a single window aggregate
src/app/(app)/reports/page.tsx       412 lines, six StatTiles and eight cards
tests/integration/reports.test.ts    ABSENT  ← the domain had no test at all
```

So the product could answer *how many* and not *which way*:

```
  media: { approved: 4, published: 3 }     ← recovering month or collapsing month?
```

## 4. The bounded move

| Change | Path |
| --- | --- |
| Pure series arithmetic — bucketing, day-in-zone assignment, half comparison, trend | `src/lib/domain/report-series.ts` (new) |
| Five measures wired into the read model, tenant-scoped, same window predicate as the aggregates they explain | `src/lib/domain/reports.ts` |
| A **Momentum** card | `src/app/(app)/reports/page.tsx` |
| 8 unit + 10 integration nodes; the domain's first tests | `tests/unit/report-series.test.ts`, `tests/integration/reports.test.ts` |
| This record, the register append, the captured evidence | `docs/programme/` |

Two rules are load-bearing and are pinned by tests rather than by prose:

1. **The bucket boundary is the institution's calendar day, not UTC's.** `2026-01-01T23:30Z` is
   `2026-01-02T00:30` in `Africa/Lagos` and counts in the `2026-01-02` bucket — the day the operator
   reads off the rota.
2. **An undefined change is not a zero change.** A window whose first half holds no observations
   reports `direction: UNKNOWN` with `percentChange: null`, never `FLAT` and never `0%`. This is the
   programme's existing "unknown is not zero" rule applied to a rate rather than to a quantity.

The series is not a second, independently-computed opinion: each measure's total is asserted equal to
the aggregate it explains, and to the sum of its own buckets, and to the sum of the trend's two
halves. The three computations cannot drift apart without a test failing.

## 5. Measured

Environment: disposable `postgres:17` container on `127.0.0.1:5432`, CI's env contract reproduced
verbatim, the sandbox's ambient `DATABASE_URL` overridden. No hosted database, no production data, no
deployment.

| Command | Baseline `1e78466a` | This branch `eb494e0` |
| --- | --- | --- |
| `npx vitest run` | **331 passed / 28 files** | **349 passed / 30 files** |
| `npx tsc --noEmit` | clean | clean (`exit=0`) |
| `npx eslint .` | clean | clean (`exit=0`) |
| `npm run build` | — | `exit=0`, `/reports` emitted |
| `npm run db:migrate` | — | no new migration; the slice reads existing timestamps only |

The `+18` is attributed by file, not by subtraction: 8 unit nodes in `tests/unit/report-series.test.ts`
and 10 integration nodes in `tests/integration/reports.test.ts`, which are the two new files.

Evidence: `evidence/pulse-72/media-suite.txt`, `media-static.txt`, `media-build-tail.txt`,
`media-negative-controls.txt`.

### CI at the submitted head, read rather than inferred

`church-media-os#26` head `eb494e07` — three checks:

| Check | Result | Classification |
| --- | --- | --- |
| `validate` | **success** | — |
| `Typecheck, lint, tests, build` | **failure** | **NOT ATTRIBUTABLE** — see below |
| `Vercel Preview Comments` / `Vercel` status | success / **failure** | `failure` on the base `1e78466a` **and** on `main` `df3dd60d` — pre-existing |

The failing step is the **last** one, `Production build`, and the error is a build-time fetch of
Google Fonts:

```
An error occurred in `next/font`.
TypeError: Cannot read properties of null (reading '1')
  at .../@next/font/dist/google/loader.js:122:78
  at async nextFontGoogleFontLoader (.../loader.js:104:33)
```

Every step before it passed in the same job — install, `db:generate`, `typecheck`, `lint`,
`db:migrate`, and **349 tests**. Three independent facts put the failure outside this diff:

1. the failing file is `src/app/layout.tsx` (`next/font/google` for Inter and Newsreader), which this
   diff does not touch;
2. the build has an **unconditional** build-time dependency on that CDN, and the **base** tree
   `1e78466a` fails the same step when the host is unreachable — reproduced locally by pointing
   `fonts.googleapis.com` and `fonts.gstatic.com` at `127.0.0.1`, then restored;
3. the base's CI passed this same job at `2026-12-30T09:18Z`, so the fetch normally succeeds; today
   the runner receives an unparseable response rather than no response.

The job was re-run **once** — not until green — and failed identically at `04:33:14Z` vs `04:29:53Z`.

**Not measured, and therefore not claimed:** that the base would also fail this job on the GitHub
runner *today*. `ci.yml` carries no `workflow_dispatch`, and this pulse deliberately did not open a
control PR to force an execution at the base revision, because a duplicate head is exactly what §H
forbids without a documented reason. The bounded repair — self-hosting the two families with
`next/font/local` so the product build has no third-party CDN dependency — is **proposed, not
performed**: it is a separate slice, and this pulse's move is complete without it.

Evidence: `evidence/pulse-72/media-ci-classification.txt`.

## 6. Negative controls

Four plants, each restored to a verified sha256 (`report-series.ts` `3dc00f42…`, `reports.ts`
`4110692a…`) afterwards.

| # | Planted defect | Reddened |
| --- | --- | --- |
| 1 | zero baseline reported as `FLAT` / `0%` | **3** — unit unknown-trend, integration unknown-trend, all-zero-institution |
| 2 | the `productionTask` series query loses its `institutionId` predicate | **1** — the tenant-isolation node, exactly |
| 3 | the last bucket never counts its records | **1** — the `Σ buckets == total` invariant |
| 4 | the `incidents` measure removed from the read model | **3** — including the declared-measure-set pin, so a silent removal is visible |

**A control that hangs is not a control.** The first attempt at control 3 clamped the bucket loop's
upper bound with `addDays(toDay, -1)`, which makes `start` never advance past `toDay`; the run OOMed
after 93 s instead of failing. It was replaced with the counting-side plant above, which fails
cleanly in 7 ms. Recorded because a non-terminating plant is indistinguishable from a slow suite, and
this programme has already been bitten by a green that meant nothing.

## 7. Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 Architecture | domain 11 unmodelled | the series reuses `editorial-window`'s zone helpers; no second timezone implementation, no Prisma in the pure module |
| G2 Implementation | reporting could count only | **trend + series on `/reports`** |
| G3 Security | — | every new query is tenant-scoped; control 2 proves the isolation node detects its absence |
| G4 Testing | domain 11 had **no test** | **+18 nodes**, four controls |
| G5 CI | — | **FAILED on one check, NOT ATTRIBUTABLE.** `validate` green; `Production build` fails on a Google Fonts fetch that the base tree also needs and that this diff does not touch. A green gate is not claimed |
| G6 Integration | — | unchanged by this slice |
| G7 Operational acceptance | OPEN | **OPEN** — no authorised identity, no representative data |
| G8 Operations | — | the read model's `unavailable` list now declares the trend's definition and that it is not a forecast |
| G9 / G10 | OPEN | OPEN — no acceptance, no deployment |

**No programme gate was closed.** Domain 11 is `IMPLEMENTED → TESTED` on an unmerged branch; that is
not `ACCEPTED`, `DELIVERED` or `COMMISSIONED`.

## 8. What this does not claim

- **Not a forecast.** There is no seasonality model and no projection; the read model says so.
- **Domain 11 is not `PRESENT` by anyone's measurement yet.** The register's table is prose derived by
  an agent. Media OS has no executable domain contract of the kind Farm OS carries
  (`tests/acceptance/domain-contract.ts`), so "13/13" would be a claim, not a measurement. Closing
  that asymmetry is a separate bounded slice and is recommended below.
- **No merge, no deployment, no production data, no credential change, no acceptance.**
- **No gate closed.** CONTRACT-01/02 remain unratified.

## 9. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**PULSE:** 72
**SANDBOX:** fresh session; three repositories re-read before any mutation
**DELIVERABLE:** Media OS (Deliverable 2) — domain 11, reporting and analytics
**REPOSITORY:** `Arkadia-Oversoul-Prism/church-media-os` (product change) and
`Arkadia-Oversoul-Prism/Arkadia` (register + this record)
**BASE SHA:** Media `1e78466a` (stack tip, PR #25); Arkadia `3716ef77` (`main`)
**FINAL SHA:** Media `eb494e07`; Arkadia — this branch's head (recorded in the PR; the register cannot
contain its own hash)
**BOUNDED MOVE:** give Media OS domain 11 a time series and a trend, and give the domain its first
tests.
**IMPLEMENTATION:** `report-series.ts` (pure), five measures wired into `getOperationalReports`, a
Momentum card, 18 test nodes.
**TESTS:** Media suite **349 passed / 30 files** (baseline 331 / 28); `tsc` and `eslint` clean;
production build `exit=0`. Four negative controls.
**CI:** Media PR #26 head `eb494e07` — `validate` success; `Typecheck, lint, tests, build` **failure**
at the `Production build` step on a build-time Google Fonts fetch, classified **NOT ATTRIBUTABLE**
with three independent measurements, one re-run, and one leg explicitly left unmeasured (§5).
**PR:** [`church-media-os#26`](https://github.com/Arkadia-Oversoul-Prism/church-media-os/pull/26),
draft, base `feat/mediaos-distribution-transport-01`; plus this Arkadia record.
**EVIDENCE:** `docs/programme/evidence/pulse-72/` · this record
**GATES CLOSED:** none.
**GATES OPEN:** G5 unread at this head; G6 deployed leg, G7, G8, G9, G10 open; CONTRACT-01/02
unratified.
**BLOCKERS:** every Arkadia merge (#863–#887), the two product repairs (media #20, farm #14), the
`#884`/`#885` queue-structure decision, and CONTRACT ratification are human decisions. Rank 3 is
BLOCKED on those, not on engineering.
**NEXT PULSE:** two candidates, in rank order. **Rank 3 first:** self-host Media OS's two font families
with `next/font/local`, so the product build stops depending on a third-party CDN — today that
dependency reddens the build step of every Media head, and it is the only check standing between this
queue and a green gate. **Then rank 6:** give Media OS the executable domain contract Farm OS already
has (`tests/acceptance/domain-contract.ts` resolves each domain's state from `schema.prisma`,
`src/app/api/**/route.ts` and the test tree), so the 13-domain claim is measured rather than typed.
**AUTHORITY REQUIRED:** every merge; ratification; the queue-structure decision; the
`test_no_firebase_persistence_in_gate` governance call; any deployment or commissioning act.
**STATUS:** COMPLETE (the bounded move landed on a branch, tested, with four controls). Not merged,
not deployed, not accepted.
