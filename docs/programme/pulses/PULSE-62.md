# Pulse 62 — Farm OS shipped a one-command data-loss path, and the ledger had stopped shipping code

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 62
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Farm OS (Deliverable 3) — data integrity prerequisite
**Directive section J report:** section 9

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Each claim was re-read from GitHub.

| Claim inherited from pulse 61 / the register | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `3716ef77` | `gh api .../commits/main` | **confirmed**, unchanged |
| Arkadia open drafts = 14 (#863–#876) | `gh pr list --state open` | **stale** — **15** (#863–#877) |
| Media OS `main` = `df3dd60d`, 6 drafts | `gh api .../check-runs` | **confirmed** — `Typecheck, lint, tests, build: failure`, `validate: failure` |
| Farm OS `main` = `f8e10472`, 7 drafts | same | **confirmed** — `validate-and-test: failure`, `validate: failure` |
| Farm repairs #14–#20 exist and are green | `gh pr list` | **confirmed** — all `CLEAN`, all draft, all unmerged |

## 2. A defect in the programme record itself

Pulses **51–61** (PRs #867–#877) each touch **only** `docs/programme/**`. Checked with
`gh pr view <n> --json files` for all fifteen open heads: eleven consecutive pulses produced register
sections and pulse records and **no code, test or workflow change**. The product-domain work they
report is correctly placed in the product repositories, but it is entirely unmerged and both product
`main`s are red.

That is the failure mode directive §A names directly: *"Do not merely produce plans, READINESS screens,
mock integrations, documentation-only implementations or claims of completion."* A ledger that keeps
appending status while nothing lands is not progress. This pulse therefore executes the rank-1 item
pulse 61 had already discovered and deliberately left undone.

## 3. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | **Security / data integrity** — pulse 61's own recorded finding: Farm OS `tests/atomicity/*` run `prisma migrate reset --force` against an inherited `DATABASE_URL`, and Farm OS has no database-safety guard | **Yes.** No open PR in either product touches the atomicity harness or adds a guard. |
| 2 | Architectural dependencies — CONTRACT-01/02 ratification | No — owner authority. |
| 3 | Broken pipelines — both product `main`s red | No — repairs #20 / #14 exist, are green, and are unmerged. BLOCKED on human merge. |
| 4 | Missing universal capabilities | No — rows claimed by open Arkadia heads (#864–#866). |
| 5–8 | Integration proofs, product workflows, acceptance, ops docs | Blocked by rank 3 or contended. |

Rank 1 selected. The decisive fact is not that the hazard was suspected — it is that this sandbox
**actually carries** a `DATABASE_URL` pointing at an unrelated remote Neon database
(`...pooler.c-10.eu-central-1.aws.neon.tech/personal_writer`), and the repository's own test command
would have reset it.

## 4. The bounded move

One property, one guard, every write path. Repository `Arkadia-Oversoul-Prism/rhema-farm-os`, branch
`gate/safety-01-farm-database-write-guard` off `main` `f8e10472`, head `6540e6f1`.

| Change | Path |
| --- | --- |
| The guard (single implementation, ESM + `.d.mts`) | `src/lib/db/safety.mjs` (new) |
| The only place the reset argv exists | `resetTestDatabase()` in the same module |
| Three destructive resets routed through it | `tests/atomicity/{audit,facilities,historical-import}.test.ts` |
| The schema-writing path | `tests/atomicity/arkadia-integration-readers.test.ts` |
| Seed refuses a foreign database | `prisma/seed.ts` |
| Backup admin connection | `tests/backup/backup.test.mjs` |
| Harness drops its private copy of the check | `tests/e2e/harness.mjs` |
| Behaviour + structural guards | `tests/unit/database-safety.test.ts`, `tests/unit/destructive-database-paths.test.ts` (new) |

The structural guard derives its domain from the repository at test time rather than naming files, so a
future suite that copies a `migrate reset` fails until it is guarded. `scripts/production-migrations.mjs`
is exempted because it already requires `VERCEL_ENV=production`, the exact production host, and the
dedicated migrator role — and the exemption is itself asserted, so it cannot silently become a hole.

## 5. What the measurement found

**The hazard is real and the repair is effective.** Both polarities were measured live, on loopback.

| Measurement | Result |
| --- | --- |
| Guard refuses the platform-injected URL | `UnsafeDatabaseError`, reason: foreign database `personal_writer` |
| Pre-change shape on a loopback DB named `personal_writer` | command exited 0 and the sentinel table **was destroyed** |
| Guarded shape on the same URL | refused; sentinel row **intact** |
| Whole atomicity suite pointed at that database | 62 fail closed, sentinel survives |
| Legitimate local run | atomicity **62/62 pass**; unit **165/165**; seed exit 0 |
| Structural scan with a planted unguarded reset | **2 of 5 nodes red**, naming the file; restored byte-identically → 5 pass |

## 6. Tests and regression (by node identity, not counts)

| Tree | Unit | Acceptance | Typecheck |
| --- | --- | --- | --- |
| farm `main` `f8e10472` | 144 pass / 0 fail | 23 pass / 1 fail | 4 errors, `sha256 f6c0fde8…` |
| branch `6540e6f1` | 165 pass / 0 fail | 23 pass / 1 fail | 4 errors, `sha256 f6c0fde8…` |

`comm -3` on the typecheck sets is empty. The `+21` unit nodes are exactly the two new files (16 + 5).
The single acceptance failure and all four typecheck errors are **pre-existing on `main`**, live in
files this change does not touch (`scripts/arkadia-integration-proof.ts` among them), and are owned by
the main-restoration PR #14.

A correction recorded rather than smoothed over: an intermediate typecheck reading of 512 was taken
before `prisma generate` and therefore counted missing Prisma types. It is superseded by the 4/4
identical measurement and must not be cited.

## 7. What this does not claim

- **Farm `main` is still red.** This branch adds no failure, but it also cannot make the pipeline green
  — #14 must land first. The branch is a draft and unmerged.
- **This is a data-loss guard, not a domain capability.** No Food/Media/Farm domain row moved.
- **No deployed environment was contacted.** No production or staging database was reached; the remote
  `DATABASE_URL` was only ever handed to a pure-logic validator and never connected to.
- **No merge, no deployment, no data mutation, no credential change, no acceptance.**

## 8. Queue state at the end of this pulse (measured)

| Repository | `main` | Open drafts | Note |
| --- | --- | --- | --- |
| Arkadia | `3716ef77` | **15** (#863–#877) + this record PR | |
| church-media-os | `df3dd60d` | **6** (#20–#25) | `main` red; all unmerged |
| rhema-farm-os | `f8e10472` | **7** (#14–#20) + this branch | `main` red; #14 is the repair |

## 9. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
**PULSE:** 62
**SANDBOX:** fresh session; three repositories re-read from GitHub before any mutation
**DELIVERABLE:** Farm OS (Deliverable 3) — data-integrity prerequisite for G3
**REPOSITORY:** `Arkadia-Oversoul-Prism/rhema-farm-os` (code) + `Arkadia-Oversoul-Prism/Arkadia` (record)
**BASE SHA:** farm `main` `f8e10472`; Arkadia `main` `3716ef77`
**FINAL SHA:** farm branch `6540e6f1`; this record PR's head (a register cannot contain its own hash)
**BOUNDED MOVE:** remove Farm OS's data-loss path — make every database-writing code path fail closed
unless it targets a database this product is permitted to write to.
**IMPLEMENTATION:** one guard module; the reset argv moved into it; five call sites wired; seed and
backup admin connection guarded; e2e harness de-duplicated; two new suites (behaviour + repository-wide
structural scan).
**TESTS:** unit 165/165; atomicity 62/62 on a local PostgreSQL 17; acceptance 23/24 (identical failure
on `main`); typecheck error set identical to `main` (4/4, `sha256 f6c0fde8…`).
**CI:** **measured** at `6540e6f1` (farm PR #21). `validate-and-test` and `validate` are both **failure**,
for exactly one reason: the `Typecheck` step reports the **same four pre-existing errors** in
`scripts/arkadia-integration-proof.ts` that `main` carries (run `52757687559`, `52757687547`). CI therefore
independently corroborates the local 4/4 identical-error-set measurement from a different instrument.

  A consequence worth stating plainly: because `Typecheck` precedes the suites in `validate.yml`,
  **`test:atomic`, `test:e2e` and `test:backup` do not execute on any branch until #14 lands** — the pipeline
  is blocked upstream, not by this change. The only evidence for the atomicity path at this head is the
  local run (62/62 against a real PostgreSQL 17). CI green is **NOT CLAIMED** for this branch.
**PR:** farm draft PR on `gate/safety-01-farm-database-write-guard`; this Arkadia record PR, base `main`.
**EVIDENCE:** `docs/programme/evidence/pulse-62/` (`measurements.txt`, `negative-controls.md`,
`regression.md`).
**GATES CLOSED:** none.
**GATES OPEN:** G1/G3/G4 advanced for Farm OS's data-integrity boundary; G5 UNKNOWN at head; G6 deployed
leg unmeasured; G7, G8, G9, G10 open; CONTRACT-01/02 unratified.
**BLOCKERS:** rank 1 security repairs in Arkadia unmerged (#852, #856); rank 3 both product pipelines
red with green repairs unmerged (media #20, farm #14); rank 2 contract ratification is owner authority.
**NEXT PULSE:** rank 1 remains blocked on human merges, so take the next unclaimed data-integrity item on
the same boundary — the eight Farm OS models that reach a tenant only through a nullable `divisionId`
(`Order`, `Product`, `Transaction`, `Asset`, `Media`, `FinishedGood`, `StockMovement`, `AuditEvent`) plus
`Supplier`, which pulse 61 found and left. Slice exactly one model, with a backfill that refuses to guess
an owner, and *after* #14 merges if possible so the verdict is measured off a green base.
**AUTHORITY REQUIRED:** human merges (Arkadia #852, #855–#861 and the record queue; media #20–#25; farm
#14–#20); ratification of CONTRACT-01/02; any deployment or commissioning act.
**STATUS:** COMPLETE (the bounded move landed on a branch, tested, with live controls). Not merged, not
deployed, not accepted.
