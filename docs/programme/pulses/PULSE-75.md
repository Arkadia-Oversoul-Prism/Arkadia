# Pulse 75 — the Farm composition head was red for a reason nobody had read, and the recorded reason was wrong

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 75
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Farm OS (Deliverable 3) — §F rank 3, broken build pipeline
**Directive section J report:** section 9

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Every claim was re-read from GitHub.

| Claim inherited from pulse 74 | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `3716ef77` | `gh api .../commits/main`, `git log` | **confirmed** — `main` has not moved; 28 open drafts `#863`–`#890` |
| Media `main` = `df3dd60d`, open `#20`–`#28` | `gh pr list --state open` | **confirmed** — 9 open drafts |
| Farm `main` = `f8e10472`, open `#14`–`#23` | same | **confirmed** — 10 open drafts |
| Farm `#23` `validate` **failure**, `validate-and-test` **success** | `commits/1f299d5b.../check-runs` | **confirmed** — 3 check-runs, `validate: failure` |
| Pulse 74 §12.74.3: the `validate` job's PostgreSQL service "is created under a different database name than its `DATABASE_URL`" | read the job's own step list and full log | **wrong** — see §2 |

## 2. The recorded diagnosis was a misreading of interleaved container log

`gh api .../actions/jobs/163512469137` reports the step conclusions, and the red step is not a
database-name step at all:

```
7  Create isolated migration validation database          success
8  Apply and verify every checked-in Prisma migration      success
9-13 typecheck, build, test:unit, test:acceptance, test:atomic  success
14 Run npm run test:e2e                                    failure
15 Run npm run test:backup                                 skipped
```

The `FATAL: database "rhema" does not exist` lines pulse 74 quoted are emitted by the **service
container's own health probe** — `pg_isready -U rhema` resolves its default database name from the
role, and the service has no `rhema` database, only `rhema_farm_os_test` — and they are interleaved
into the job log with the application's output. `--health-cmd "pg_isready -U rhema"` is unchanged and
returns success, which is why step 2 and step 7 both pass.

The actual failure is an assertion:

```
not ok 2 - A. rabbit sale: register, reserve, order, pay, deliver, stock and ledger
  AssertionError: 403 !== 201    tests/e2e/workflows.test.mjs:82
not ok 3 - B. feed batch: ingredients, consumption, output, sale and restricted recipes
  AssertionError: 403 !== 201    tests/e2e/workflows.test.mjs:130
```

This is the second pulse in a row whose recorded diagnosis was wrong in the same way — pulse 73
called a real failure "not attributable" by comparing a tree to itself; pulse 74 called a step
failure a workflow configuration error by reading a container's log noise. **Both were resolved by
reading the failing step, not the log's most alarming line.**

## 3. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security / data integrity | **No** — F-1b and the remaining rows are owner decisions (machine identity, entitlement source, rate-limit policy) |
| 2 | Architectural dependencies | **No** — CONTRACT-01/02 ratification is owner authority |
| 3 | **Broken build pipelines** | **Yes** — the Farm composition head is red, and nothing owned the actual cause |
| 4–7 | Capabilities, contracts, workflows, acceptance | Claimed by open heads |
| 8 | Documentation | Blocked behind 3 |

Within rank 3, the eligible instance is the one a human would actually merge. Media `#20` and Farm
`#14` remain BLOCKED on a human merge; Farm `#23` is the nine-draft composition head, its
`validate-and-test` job is **green on the same head**, and its `validate` failure had never been
attributed to a step. Fixing it makes the merge candidate's verdict trustworthy.

## 4. The defect and the repair

`#22` added `resolveRecordDivision` (`src/lib/access.ts`): a division-less record is refused with
`403` for any actor that is not organisation-wide. The e2e suite predates that rule and creates
**three products and one ingredient-stock movement without a `divisionId`**, signed in as the Chief
of Operations — `OPERATIONS_MANAGER`, which is **not** in `hasOrgWideAccess` (ADMIN, EXECUTIVE).

The rule is not over-broad: both endpoints already accept an optional `divisionId`
(`productInput` and `stockInput`), and `#22`'s own unit and atomic suites assert the refusals. The
**caller** was stale.

| Creation site | Before | After |
| --- | --- | --- |
| `POST /api/products` "Live rabbit" | `403` | `divisionId: RAB` |
| `POST /api/products` "Grower mash" | `403` (never reached) | `divisionId: FEED` |
| `POST /api/products` "Table-size catfish" | `403` (never reached) | `divisionId: AQUA` |
| `POST /api/feed/ingredients/stock` | `403` | `divisionId: FEED` |

Naming the division is also the semantically correct call rather than a workaround:
`recordIngredientStock` scopes `ingredientBalance` by the movement's `divisionId`, so a division-less
movement is invisible to the feed mill's own balance.

Two assertions that had no message now carry `JSON.stringify(...)` of the response body, so the next
failure names itself instead of printing `403 !== 201`.

## 5. The rule is pinned, not routed around

A repair that adds a division to every call can make a suite green while the rule silently rots.
Node **O** (`O. record ownership: …`) therefore observes the rule over HTTP through the real
application, in both polarities:

* Chief of Operations, product with no division → **403**, and `GET /api/products` shows no row;
* Chief of Operations, ingredient stock with no division → **403**, and `GET /api/feed/stock-movements`
  shows no movement;
* Business Administrator (organisation-wide), the same two calls → **201** with `divisionId === null`.

## 6. Tests and controls

Local, node 24.22.3, disposable `postgres:16` (`postgres:17` for the backup step — see §7).

| Measurement | Base `1f299d5` | This head `ea7d10c` |
| --- | --- | --- |
| `npm run typecheck` | — | exit **0** |
| `npm run build` | — | exit **0** |
| `npm run test:unit` | — | **242** pass / 0 fail |
| `npm run test:acceptance` | — | **24** pass / 0 fail |
| `npm run test:atomic` | — | **149** pass / 0 fail |
| `npm run test:e2e` | **exit 1 — 2 failing** (`403 !== 201`) | **exit 0 — 16** pass / 0 fail |
| `npm run test:backup` | — | **14** pass / 0 fail |

The base failure was reproduced locally **before any edit**, at the same two node ids, the same
assertion and the same line numbers CI reported — so the defect is the tree's, not the runner's.

**Live negative control.** `resolveRecordDivision` was patched **at its definition** (`src/lib/access.ts`)
to drop the org-wide check, so every actor may create a division-less record. The app was rebuilt and
the suite re-run:

```
✔ A … ✔ N            every division-naming test still passes
✖ O. record ownership: a non-org-wide actor cannot create an ownerless record, an org-wide actor can
   201 !== 403
```

Exactly **one** node reddens. The file was restored byte-identically (`sha256sum -c` →
`src/lib/access.ts: OK`), the app rebuilt, and the suite returned to **16 passed**. Because the patch
was applied at the shared definition, every call site inherits it — the guard is proven against the
rule, not against one endpoint.

## 7. What was not measured, and why

`npm run test:backup` could not run against the `postgres:16` container: the sandbox's apt client is
major 17, and `pg_dump` refuses a client/server major mismatch (`pg_dump major 17 does not match
server major 16`). The step was therefore measured against a disposable `postgres:17` container
(14 pass). CI installs the client tools explicitly in the `validate` job, so this is a
sandbox-environment detail, recorded rather than smoothed over. The step is **skipped** in the CI run
this pulse repairs, because step 14 failed first — its CI verdict at the new head is `UNKNOWN` until
it executes.

## 8. Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 Architecture | unchanged | unchanged — no production code changed |
| G2 Implementation | unchanged | unchanged |
| G3 Security | the ownership rule was asserted only in-process | **observed over HTTP** in both polarities, plus "no row left behind" |
| G4 Testing | the product's own end-to-end suite was red on the merge candidate | **green**, and the rule has an e2e oracle |
| G5 CI | `validate` red on `#23` | **UNKNOWN at this head** until read; the base is red |
| G6 Integration | unchanged | unchanged |
| G7 Operational acceptance | OPEN | **OPEN** — no authorised identity, no representative data |
| G8 Documentation | — | pulse record and evidence |
| G9 / G10 | OPEN | OPEN |

**No programme gate was closed.** A green product pipeline is a precondition for trusting G4/G5 on
that product, not the gates themselves.

## 9. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**PULSE:** 75
**SANDBOX:** fresh session; three repositories re-read before any mutation
**DELIVERABLE:** Farm OS (Deliverable 3) — §F rank 3, broken build pipeline
**REPOSITORY:** `Arkadia-Oversoul-Prism/rhema-farm-os` (product) + `Arkadia-Oversoul-Prism/Arkadia` (record)
**BASE SHA:** farm `1f299d5b4c05a3bb0c522aad4c88a4129f494604`; Arkadia `3716ef77bebfd3b60b75a3745cc0af6b1e96f634`
**FINAL SHA:** farm `ea7d10c`; the register cannot contain its own hash
**BOUNDED MOVE:** attribute the Farm composition head's `validate` failure to a step and repair it —
the end-to-end suite creates records owned by no division, which the record-ownership rule refuses.
**IMPLEMENTATION:** four creation sites name their division; two assertions carry their response body;
a new e2e node pins the ownership rule in both polarities.
**TESTS:** typecheck 0; build 0; unit 242/0; acceptance 24/0; atomic 149/0; **e2e base 2 failed → head
16 passed**; backup 14/0 against `postgres:17`.
**CI:** `UNKNOWN` at `ea7d10c` until its checks are read; the base is red.
**PR:** `rhema-farm-os#24` (draft, base `compose/farm-queue-01`); this docs PR.
**EVIDENCE:** `docs/programme/evidence/pulse-75/` (base and head suite logs, the live negative control,
the restored run, typecheck, backup).
**GATES CLOSED:** none.
**GATES OPEN:** G3/G4 advanced; G5 UNKNOWN at head; G6, G7, G8, G9, G10 open; CONTRACT-01/02
unratified.
**BLOCKERS:** §F rank 1 and 2 are owner authority; rank 3's two largest instances remain BLOCKED on
human merge (Arkadia `#887`, media `#20`, farm `#14`); ranks 4–7 claimed by open heads.
**NEXT PULSE:** Farm `#21` and `#22` are red **on their own heads** while `#14`–`#20` are green, and
no pulse has read their failing steps. `#22` is expected to be this same e2e defect (it is the commit
that introduced the rule); `#21` is not explained by it. Read both jobs' step lists the way this pulse
read `#23`'s, then repair the smaller one — but do not assume the cause, since the last two pulses'
recorded causes were both wrong.
**AUTHORITY REQUIRED:** human merges (Arkadia `#863`–`#890`, media `#20`–`#28`, farm `#14`–`#24`);
ratification of CONTRACT-01/02; the entitlement-source and machine-identity decisions; any deployment
or commissioning act.
**STATUS:** COMPLETE (the bounded move landed on a branch, tested, with a live control). Not merged,
not deployed, not accepted.
