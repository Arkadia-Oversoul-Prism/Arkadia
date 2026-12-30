# Pulse 67 — both product `main`s are broken, and the Farm queue is one dependency chain rooted at a single repair

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 67
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Media OS (Deliverable 2) and Farm OS (Deliverable 3) — pipeline recovery
**Directive section J report:** section 9

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Each claim was re-read from GitHub at the start of this pulse.

| Claim inherited from pulse 46 / the register | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` | `git log`, `gh api .../commits/main` | `3716ef77` — **advanced** from `accd44b8` (#862, pulse 46) |
| Arkadia open drafts = **12** (§12) | `gh pr list --state open` | **stale** — **20** open drafts (#863–#882, pulses 47–66) |
| Arkadia `main` CI | `commits/3716ef77/check-runs` (full SHA) | 18 `success`, 2 `skipped`, 0 failure |
| Media OS `main` = `df3dd60d` | `gh api .../commits/main` | **unchanged**, `validate` + `Typecheck, lint, tests, build` **failure** |
| Farm OS `main` = `f8e10472` | same | **unchanged**, `validate` + `validate-and-test` **failure** |
| Media #20 / Farm #14 repair `main` | `check-runs` at their exact heads | green on both; both still **unmerged drafts** |
| Media open drafts = 1 / Farm = 1 (§12) | `gh pr list --state open` | **stale** — Media **6** (#20–#25), Farm **9** (#14–#22) |

Three corrections to the register, stated rather than silently applied: the Arkadia draft queue is
**20** deep, not 12; the product queues are **6** and **9** deep, not 1 each; and both product
`main`s have been **red for the whole interval**, so no product-side acceptance evidence has been
producible since pulse 46 regardless of what any draft head reports.

## 2. Move selection (directive §F)

Ranked by §F: security/data-integrity, architecture, **broken build pipelines**, missing
capabilities, missing contracts, incomplete workflows, missing acceptance tests, docs.

Item 1 (contract ratification) and item 2 (entitlement source, credential model) are
`HUMAN_AUTHORITY_REQUIRED` and were not touched. The highest-ranked *eligible* item is
**broken build pipelines** for both products: both default branches are red, which means G2
(implementation) and G4 (testing) cannot be evaluated on either deliverable, and every open
draft's CI result is a statement about a tree that cannot typecheck.

Both queues were measured rather than assumed. The bounded move is the composition analysis and
the one reconciliation it required, not a merge.

## 3. What was measured

### 3.1 The Farm queue is one dependency chain, not nine independent repairs

`main` `f8e10472` fails `npx tsc --noEmit` with **4 errors**, all in
`scripts/arkadia-integration-proof.ts`:

```
scripts/arkadia-integration-proof.ts(211,37): error TS2322
  Type 'Promise<{ divisionId: string | null; }[]>' is not assignable to 'Promise<FarmDivision[]>'
scripts/arkadia-integration-proof.ts(211,45): error TS2345
scripts/arkadia-integration-proof.ts(286,56): error TS2339: 'subject_ref' does not exist on 'MappedIdentity'
scripts/arkadia-integration-proof.ts(286,94): error TS2339: 'provider' does not exist on 'MappedIdentity'
```

All nine drafts branch from that broken base (`merge-base` = `f8e10472` for every one). `#14`
repairs exactly those four errors. Measured directly:

| tree | `tsc --noEmit` |
| --- | --- |
| `main` `f8e10472` | **4 errors** |
| `main` + `#14` (`5aafa0ce`) | **0 errors** |
| `main` + `#21` (`6540e6f1`) | **4 errors** — byte-identical to `main` |
| `main` + `#22` (`d0f4c8d5`) | **4 errors** — byte-identical to `main` |

**`#21` and `#22` are not defective on their own account.** Their CI failure text is `main`'s
failure text. The register previously described the product repairs as "green on their own heads
and unmerged"; that was true of `#14` and `#20` but not of `#21`/`#22`, which are red *because*
they inherit the base defect.

### 3.2 Composition of all nine, in order

`#14` → `#21` merges cleanly, and **every intermediate state typechecks** (0 errors at each of the
eight cumulative steps). Only `#22` conflicts, on three files.

The conflict is **adjacent, not contradictory**. `#21` and `#22` add different helpers that land in
the same region of `src/lib/access.ts`:

| helper | from | purpose |
| --- | --- | --- |
| `withOrgWideRows(ids)` | `#21` | **read** scoping — a division-less row stays visible |
| `resolveRecordDivision(actor, id, level)` | `#22` | **write** stamping — creation fails closed without a division |

Both are kept. At creation sites `#22`'s helper supersedes `#21`'s inline guard because it performs
the same `assertDivisionAccess` and additionally refuses an ownerless row for a non-org-wide actor —
a strict superset, so taking it is loss restoration, not design. Verified in use at real call sites,
not merely present as exports:

```
withOrgWideRows       -> summary.ts, assets.ts                         (read paths)
resolveRecordDivision -> sales.ts, assets.ts, feed.ts, finance.ts     (creation sites)
divisionScope         -> animals.ts, reports.ts                       (read filters)
visibleDivisionIds    -> animals.ts, facilities.ts                    (scoping)
```

### 3.3 Two defects that exist only in the composition

Neither is visible on any single branch. Both were found by composing.

**(a) `#22`'s fixtures predate `#19`.** `#19` made `orgId` required on `Actor`; `#22`'s two test
files construct an `Actor` without it — three type errors. Repaired by completing the fixtures.
`hasOrgWideAccess` reads only `role`, so no assertion changes meaning.

**(b) Five sibling suites bypass the database guard that `#21` introduces.** `#21` adds
`tests/unit/destructive-database-paths.test.ts`, which derives its domain from the tree **at test
time** and requires every destructive database operation to go through `src/lib/db/safety.mjs`.
Five drafts (`#15`–`#19`) each added an atomicity suite that runs
`prisma migrate reset --force` directly:

```
tests/atomicity/ai-capture.test.ts        (#18)
tests/atomicity/harvests.test.ts          (#15)
tests/atomicity/inventory.test.ts         (#16)
tests/atomicity/org-isolation.test.ts     (#19)
tests/atomicity/procurement.test.ts       (#17)
tests/atomicity/record-ownership.test.ts  (#22)
```

Each was green because the guard did not exist when it was branched, and `#21` was red for the
unrelated typecheck reason, so its guard never ran against them. **This is the composition-hazard
class already recorded for the console-contract and economic-seam gates: a content-derived domain
cannot be validated by the branch that adds a member to it, only by the composition.** All six now
call `resetTestDatabase(process.env.DATABASE_URL)`.

The guard's third assertion pinned an **exact** enumeration of files that import it, so six
legitimate adoptions reddened it — the recurring test-side literal-pin defect. It now requires its
eight named users to be present and does not forbid further callers. A dropped import still fails;
an adoption no longer does.

**(c) `#21`'s own guard has a default-parameter defect, and its own test had never executed.**
`safety.mjs` is **absent on `main`** — it is introduced by `#21` — so its suite
`tests/unit/database-safety.test.ts` had never run anywhere: `#21`'s CI died at typecheck before
reaching the unit step. On the composition head it runs, and one node fails **only in CI**:

```
not ok 77 - a missing URL is refused rather than defaulted
  error: 'Missing expected exception (UnsafeDatabaseError).'
```

The test asserts `assertSafeDatabaseUrl(undefined, {})` is refused, which is the guard's most
important property. It does not hold, because the signature is

```js
export function assertSafeDatabaseUrl(raw = process.env.DATABASE_URL, env = process.env)
```

A default parameter reads the **ambient** environment whenever `raw` is `undefined`, so a caller
that supplies `env` is silently judged against the ambient one instead. With `DATABASE_URL`
unset the node passes; with it set — which is exactly what the CI workflow does — it fails.
Reproduced locally by exporting the variable: 241/242. Repaired by resolving the default from
`env`:

```js
export function assertSafeDatabaseUrl(raw, env = process.env) {
  const target = inspectDatabaseUrl(raw === undefined ? env.DATABASE_URL : raw, env);
```

242/242 with `DATABASE_URL` set **and** unset afterwards. This is a defect in a safety guard,
not in a test: the parameter existed to let a caller judge a chosen environment, and it did not.

**A measurement caveat this pulse has to state about itself.** The first green unit run recorded
above was taken **without** `DATABASE_URL` exported, and this suite's outcome depends on that
variable. A local green run of a suite whose inputs include an ambient environment variable is not
a reproduction of CI. The composition head's CI caught what the local run did not.

### 3.4 The Media queue is a linear stack, not competing heads

Every Media draft shares `merge-base` = `df3dd60d`, but they are **stacked**: `#20` → `#21` → `#22`
→ `#23` → `#24` → `#25` is a fast-forward chain, so `#25`'s head `1e78466a` already contains all six.
No reconciliation is required; the order is the stack order and `#20` (the `main` repair) is first.

| tree | `tsc --noEmit` |
| --- | --- |
| Media `main` `df3dd60d` | **38 errors** (incl. `'DistributionRecordState' has no exported member`) |
| Media stack tip `1e78466a` | **0 errors** |

The 38 errors are the seven files `#19`'s merge resolution discarded; `#20` restores them. Media
needs a merge order, not a repair.

## 4. Evidence

Measured in this sandbox on the composed Farm tree `4a37927` (branch
`compose/farm-queue-01`, PR Arkadia-Oversoul-Prism/rhema-farm-os#23) with PostgreSQL 17.12 local:

| check | Farm `main` `f8e10472` | composed `4a37927` |
| --- | --- | --- |
| `npx tsc --noEmit` | **4 errors** | **0 errors** |
| `npm run test:unit` | 144 passed | **242 passed, 0 failed** |
| `npm run test:atomic` (real PG 17) | not reachable — base does not typecheck | **149 passed, 0 failed** |
| `npm run test:acceptance` (real PG 17) | not reachable | **24 passed, 0 failed** |

Negative control on the guard repair: reverting one suite's adoption
(`tests/atomicity/harvests.test.ts`) reddens exactly the two guard nodes
(`every database-writing file in the repository is routed through the shared guard`,
`no caller builds the destructive reset argv itself; it belongs to the guard`); restoring it
returns 242/242. The detector bites, and it bites on the real file rather than a fixture.

Not run here: `test:e2e`, `test:backup` (they need the Next build and a backup target). CI on the
composition head remains the authority for those.

## 5. What this pulse did not do

- No merge. All 35 open drafts across the three repositories remain drafts, and every one of them
  is a human merge decision (GOV-03/GOV-04: drafts require their owner to make them ready).
- No deployment, no production data access, no acceptance. `G6`'s deployed leg, `G7`, `G8`, `G9`
  and `G10` are open for both products.
- No change to Farm OS's authority model, division rules, or provenance distinctions, and no change
  to Media OS's church-specific workflows.
- The Arkadia 20-head queue was **not** composed this pulse. Pulse 45 composed ten heads; the queue
  has since doubled. That is a separate bounded move and was not attempted.

## 6. Next eligible bounded move

Compose the Arkadia 20-head draft queue (#863–#882) the way the Farm queue was composed here, and
measure whether `main`'s green state survives it. The precedent is pulse 45 (#861, ten heads,
25/25 green). The risk this pulse demonstrates is that twenty content-derived guards have landed in
twenty branches, so the composition is where their interactions become visible.

## 7. Human approval requirements

Unchanged and additive:

- **Farm OS:** merge `#14` first. That single merge turns Farm `main` green; every other Farm draft
  is blocked behind it. Then the order in §3.2, or the composition head #23 instead of nine merges.
- **Media OS:** merge the stack in order `#20` → `#25`. `#20` alone turns Media `main` green.
- Contract ratification (CONTRACT-01/02) still gates every `ACCEPTED` claim for Deliverables 1–3.
- Every deployment, production data access, and commissioning act.

## 9. Directive section J report

```
PROGRAMME: Arkadia Ecosystem Integration Programme
PULSE:     67
SANDBOX:   fresh session; all three repositories re-read from GitHub
DELIVERABLE: Media OS (D2) + Farm OS (D3) — pipeline recovery
REPOSITORY: Arkadia-Oversoul-Prism/rhema-farm-os (change), church-media-os (measured only)
BASE SHA:  rhema-farm-os f8e10472aac93a4034943d80fb5c46d3fa7bae21
FINAL SHA: 4a37927d4f7670f901bcad01ca9797763c86f570 (branch compose/farm-queue-01)
BOUNDED MOVE: compose the nine Farm drafts into one head, reconcile the one conflict,
              and prove the composed tree green
IMPLEMENTATION: src/lib/access.ts keeps both withOrgWideRows and resolveRecordDivision;
              creation sites use resolveRecordDivision; six atomicity suites route through
              src/lib/db/safety.mjs; the guard's liveness assertion requires rather than
              enumerates; #22's Actor fixtures completed with orgId
TESTS:   tsc 0 errors (was 4); unit 242/242; atomic 149/149 (real PG 17);
         acceptance 24/24 (real PG 17). Negative control: reverting one adoption reddens
         exactly the two guard nodes.
CI:      farm main f8e10472 = validate failure, validate-and-test failure.
         Composition head 4a37927 CI pending at time of writing — read it before relying on this.
PR:      rhema-farm-os#23 (draft, created this pulse)
EVIDENCE: this file; PR #23 body; docs/programme/evidence/pulse-67/
GATES CLOSED: none
GATES OPEN:  G5 for both products (product mains red, repairs unmerged); G6 deployed leg;
             G7; G8; G9; G10. CONTRACT-01/02 unratified.
BLOCKERS:  human merge of Farm #14 (or #23) and Media #20 (or the stack). Both product mains
           are red and stay red until that happens.
NEXT PULSE: compose the Arkadia 20-head queue (#863–#882) and measure main's green state
            survives it.
AUTHORITY REQUIRED: the two product merges above; contract ratification; any deployment.
STATUS:   COMPLETE
```
