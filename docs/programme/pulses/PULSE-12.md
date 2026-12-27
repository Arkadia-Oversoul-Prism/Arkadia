<!-- Append-only pulse record. Later pulses must not edit this file; a correction is a new record that names it. -->

## Pulse 12 — Media OS editorial calendar (domain 4) — 2026-12-27

**PROGRAMME:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**PULSE:** 12
**SANDBOX:** fresh automation session — no pre-cloned state; all three repositories re-read from
GitHub, nothing carried over from pulse 11's sandbox
**DELIVERABLE:** Media OS (Deliverable 2)
**REPOSITORY:** `Arkadia-Oversoul-Prism/church-media-os` (implementation); `Arkadia-Oversoul-Prism/Arkadia` (this record)
**BASE SHA:** church-media-os `f53fe438f4294d2d4c30e54731b13b51b871413d`; Arkadia `a64b7a9cb90819b3ddb56b9e69004da701a7aa30`
**FINAL SHA:** church-media-os `9c3ebb3645d775b3050996697fe4eddbe7765723` on `feat/mediaos-editorial-calendar` (`a449231` is superseded by the repair in §5)
**PR:** church-media-os **#13** (draft)

### 1. Re-verification of pulse 11, before any work

| Pulse-11 claim | Verified how | Result |
| --- | --- | --- |
| Arkadia `main` = `a64b7a9c` | `git ls-remote origin main` | confirmed, unchanged |
| #822 (composed queue) head `10ad774b`, 24/24 checks green | `commits/10ad774b…/check-runs?per_page=100` | confirmed — **24/24 `success`**, including `persistence-contract`, `router-composition`, `console-contract`, `native-arkadia-golden-workflow` |
| `main` carries no platform slice; the foundation exists only on branches | `git log --oneline 3f74ac9e..origin/main` | confirmed — only `#810` register, `#814` engineering maturity and a mobile fix landed after the pulse-03b merges |
| Arkadia open PRs = 7 drafts | `gh pr list --state open` | **changed to 8** — #822 was opened by pulse 11 itself |
| church-media-os `main` = `f53fe438` | `git ls-remote` | confirmed |
| rhema-farm-os `main` = `241ae03c` | `git ls-remote` | confirmed |

Nothing in pulse 11's record was contradicted. Its central finding is real and still true:
**every Arkadia One capability built in pulses 04–10 is unmerged**, and #822 is the single exact head
that carries them.

### 2. Move selection under directive section F

Ranked blockers at pulse start (register §6), and why none of the higher ones was eligible:

1. **Governance / ratification** (CONTRACT-01, CONTRACT-02 §15) — human. Hard-blocks M5, M6, M7.
2. **Security / data integrity** — what remains is human decision (entitlement source, non-human
   caller contract, rate-limit policy); the buildable half (idempotency, error envelope, rate limit)
   is implemented and sitting in #822.
3. **Composition** — reconciled by pulse 11, awaiting a human merge. Not an agent move.
4. **Environment** (Media OS Vercel Preview has no `DATABASE_URL`) — human, project settings access.
5. **Missing universal capability** — the platform-owned project / task / approval projection. This
   is the highest-ranked *technical* item and it is **not eligible this pulse**: it must consume the
   platform's contract envelope and idempotency store, which exist only on #822, so building it now
   means either stacking a new lane on an unmerged draft or landing a second partially-applied
   platform contract. Pulse 11's own instruction is explicit — do not open a fourth concurrent
   implementation lane on the platform. Recorded as the next **foundation** move once the queue has a
   human disposition.
6. **Product workflow completeness** — eligible: independent repository, no stacked branch, no
   credential, no tenant decision. **Chosen.**

### 3. Bounded move

**Audit domain 4, then implement it.** Measured absence at `f53fe438`: `grep -rn "schedul" prisma/`
→ nothing; every `calendar` hit in `src/` is UI copy on Services; `PublishingStatus.SCHEDULED` is a
state no code path could reach. Domain 4 — editorial calendars and scheduling — was `ABSENT`, not
`PARTIAL`.

Implemented: `EditorialEntry` (+ `EditorialChannel`, `EditorialStatus`), institution- and
department-scoped; planning → scheduling → publishing/cancellation state machine; `/calendar`
surface; an audit row on every transition. Files and full measurements are in PR **#13**.

The load-bearing design decision: **scheduling is the integrity gate**. A slot requires a future
instant, an `APPROVED` media record, and an unheld `(institution, channel, instant)` slot;
publication re-checks approval, because approval can be withdrawn between scheduling and publishing.

### 4. Evidence

| Command | Outcome |
| --- | --- |
| `npm test` on `f53fe438` (baseline, before change) | **67 passed / 67** |
| `npm test` on `9c3ebb3` | **97 passed / 97** (14 files) — `+30` = 16 integration + 10 window unit + 4 timezone nodes |
| `npx vitest run tests/integration/editorial-calendar.test.ts` | **16 passed** (real PostgreSQL 17 container) |
| `npx vitest run tests/unit/editorial-window.test.ts tests/unit/timezone-midnight.test.ts` | **14 passed**, also re-run under **Node 20** (the CI runtime) |
| `npm run typecheck` / `npm run lint` | clean / clean (0 warnings) |
| `npm run build` | compiled; `/calendar` in the route table |
| `npx prisma validate` | schema valid; the migration was generated by diffing the composed schema against a scratch database holding only the committed migrations, so it is derived rather than hand-written |

Negative controls (each mutates source, runs one node, restores byte-identically, `git status`
clean): removing the schedule-time approval gate reddens its node; removing the publish-time
re-check reddens its node; removing the slot pre-check **does not** redden the node while the unique
index is intact (the constraint raises `P2002`, translated to the same `ConflictError`), and
`DROP`ping the index reddens it with a duplicate row. Both results are recorded: the pre-check
supplies the readable message, the index is the race-safe authority.

### 5. A pre-existing Media OS defect the slice exposed, and repaired

The first CI run (`a449231`) failed `validate`. It was not flaky and not caused by the calendar
logic: **`hour12: false` selects the `h24` hour cycle on Node 20**, so local midnight formats as hour
`"24"` of the same day, and `tzOffsetMs` returned **+25h** instead of **+1h** for a midnight instant.
Every date-only bound moved by one day. Node 24 (this sandbox) formats the same instant as `"00"`,
which is why the defect was invisible locally and why the first local run was green.

Repaired by requesting `hourCycle: "h23"` explicitly at all four call sites in `src/lib/format.ts`.
Blast radius beyond this slice: `volunteers.ts` stores a volunteer join date as `<date>T00:00`, so a
join date could land a day early on any runtime with that ICU build — a data-integrity defect, not a
display nit.

Proven on the artifact, same file and same Node 20, only the option differing: previous
`format.ts` → **5 failed** (offset, round-trip, volunteer date, two window nodes); this branch →
**14 passed**.

A second, smaller defect was caught before commit: the first window validator accepted `2026-13-99`
(shape-valid, not a date) and produced `NaN` arithmetic. The validator now round-trips through
`Date.UTC`, with a node pinning `2026-02-31` as unusable.

### 6. CI

church-media-os **#13** head `9c3ebb3645d775b3050996697fe4eddbe7765723`:

| Check | Result |
| --- | --- |
| `validate` | **success** (migrate → seed → verify-demo → re-seed → verify idempotency, so the new migration ran against real PostgreSQL and the demo seed still converges) |
| `Typecheck, lint, tests, build` | **success** |
| `Vercel Preview Comments` | **success** |
| `Vercel` deployment **status** (not a check-run) | **fail** — blocker 4, the Preview environment has no `DATABASE_URL`; reproduces on `main` built without the variable |

Head `a449231` is recorded as **failed** (`validate` red on the timezone defect) and was not
rewritten, so the repair can be read against what it fixed.

### 7. Gates

**CLOSED:** **G5** for church-media-os PR #13 at `9c3ebb3` (every check `success` on the exact
submitted head). **G4** for Media OS gained 30 nodes, 16 of them against real PostgreSQL. **G2** for
Media OS domain 4 moved `ABSENT → IMPLEMENTED + TESTED`.

**OPEN:** G1 (contracts unratified), G2 (domains 10 and 12 `ABSENT`; halves of 3, 8, 11, 13
`PARTIAL`; both adapters), G3 (no pen-test, no machine identity — although this pulse removed a real
data-integrity defect), G6, G7, G8, G9, G10. Nothing at programme level closed: the deliverable is not
merged, therefore not `DELIVERED`, and no human has accepted it.

### 8. Blockers, re-ranked

1. **Governance** — unchanged, human. Now the single gate on M5/M6/M7 *and* on any acceptance claim
   for the slices carried in #822.
2. **Arkadia merge queue** — #822 is green on its exact head and supersedes #813/#816/#817/#818/#819/
   #820/#821. Until it merges, every Arkadia One capability is a branch, and the highest-ranked
   technical move (universal entity projection) stays ineligible.
3. **Media OS schema convergence** — two open Media PRs (#12 review domain, #13 calendar) both extend
   `prisma/schema.prisma` and add migrations. Model sets are disjoint and migration timestamps
   differ, but whichever merges second needs a trivial rebase. Declared in #13's body rather than
   left for the reviewer to discover.
4. **Environment** (Vercel Preview `DATABASE_URL`) — unchanged, human.
5. **Environment** (Arkadia `main` red `browser` check: origin stall at `a64b7a9c`) — unchanged from
   pulse 11, root cause `UNKNOWN`, no Render log access here.

### 9. Next eligible bounded move

**Pulse 13 — Media OS domain 12 (operational finance and costing)**, measured first: domain 10
(publishing and distribution) needs external channel credentials and is therefore likely `BLOCKED`,
while domain 12 is internal and buildable. **If #822 merges in the meantime, take the foundation move
instead** — the platform-owned project / task / approval projection outranks any product workflow
under section F.

**Blocked, not merely later:** M5 and M6 remain `BLOCKED` on CONTRACT-02 §15 (ratification plus the
explicit tenant mapping, a controlled write).

**AUTHORITY REQUIRED:** merges of church-media-os #12 and #13, of Arkadia #822 (and closure of the
seven drafts it supersedes), and of this record's PR; ratification of CONTRACT-01/02; the
entitlement-source and non-human-identity decisions; Vercel Preview configuration; any deployment or
commissioning act.

**STATUS: COMPLETE** for the bounded move.

### 10. Composition rehearsal with the other open Media PR (measured, not asserted)

The first draft of PR #13's body said the two open Media branches would need "a trivial rebase".
That was an assumption, so it was measured in a scratch worktree at `9c3ebb3`:

| Step | Result |
| --- | --- |
| `git merge --no-commit --no-ff origin/feat/mediaos-review-approval-domain` (`d69c13b`, PR #12) | **zero conflicted files** — `prisma/schema.prisma`, `src/lib/validation/schemas.ts`, `src/lib/auth/policy.ts`, `src/lib/domain/guards.ts` and `src/components/shell/nav.ts` all auto-merged |
| `npx prisma validate` on the composed schema | **valid**; `MediaReview` and `EditorialEntry` coexist with their back-relations |
| `npx prisma migrate deploy` on a clean database | all four migrations apply in order, including `20261227001147_media_reviews` then `20261227120000_editorial_calendar` |
| `npx vitest run` on the composed tree | **108 passed / 108** (15 files) — #12's 11 nodes and this pulse's 97 both green |

Loss check (the merge-loss signature to look for): `git diff <#12 head> -- <files>` on the composed
tree shows exactly this branch's additive lines (+53 across four files) and `git diff <this head>`
shows #12's, so neither side discarded the other. #12 adds no nav entry and no `review.*` permission
names, which is why the nav merge produced a single `/calendar` item rather than a duplicate.

Consequence: the correction is recorded in #13's body — the two PRs **merge in either order without a
conflict**; only the composed suite needs to be green, and it is.
