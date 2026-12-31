# Pulse 61 — the customer register had no tenancy at all, and the backfill rule is an attribution, not a guess

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 61
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Farm OS (Deliverable 3) — domain 1, farm organisation / tenant isolation
**Directive section J report:** section 8

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Each claim was re-read from GitHub at pulse start.

| Claim inherited from pulse 60 | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `3716ef77` | `git ls-remote refs/heads/main`, `gh api .../commits/main` | **confirmed** `3716ef77bebf` |
| Arkadia open drafts = 13 (#863–#875) | `gh pr list --state open` | **14** — #876 is pulse 60's own record PR, so the count moved by exactly one |
| Media OS `main` = `df3dd60d`, repair #20 unmerged | `git ls-remote`, `gh pr list` | **confirmed** — `df3dd60db075`, 6 open drafts (#20–#25) |
| Farm OS `main` = `f8e10472`, 6 open drafts (#14–#19) | same | **confirmed** — `f8e10472aac9`, 6 open drafts, chain `main → #14 → #15 → #16 → #17 → #18 → #19` (each PR's base is the previous head) |
| Pulse 60's ranked finding 1 (tenancy is not a property of most entities) | read at source in the farm tree: `prisma/schema.prisma`, `src/lib/services/sales.ts`, `src/lib/services/finance.ts` | **confirmed and wider than recorded** — see §3 |

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | **Security / data integrity** — a customer row is not tenant-scoped; the register spans organisations | **Yes.** Pulse 60 recorded it and deferred it explicitly as "a schema column **and** a backfill of existing rows — a data decision, so a separate bounded change". |
| 2 | Architectural dependencies | No — CONTRACT-01/02 ratification is owner authority. |
| 3 | **Broken pipelines** — Media `df3dd60d` and Farm `f8e10472` are red on `main` | **No.** Repairs #20 (Media) and #14 (Farm) are green on unmerged heads. A new slice cannot repair them; BLOCKED on human merge. |
| 4 | Missing universal capabilities | No — Arkadia rows are claimed by the 14 open heads; a competing branch is forbidden by §D. |
| 5–8 | Integration, workflows, acceptance, docs | Farm/Media acceptance is downstream of rank 3. |

Rank 1 was selected. Its dependency is satisfied: the slice needs `Actor.orgId`, which exists only on
`#19`'s head `583b880e`, so the branch is **stacked on #19** (PR #20 in the farm repository, base
`fix/farmos-org-scoped-division-access-01`).

## 3. The bounded move

**[rhema-farm-os #20](https://github.com/Arkadia-Oversoul-Prism/rhema-farm-os/pull/20)** — draft, head
`6ab32a7c`, base #19's branch.

### What was measured before writing anything

`Customer` was the one entity in the schema with **no tenancy path at all**: it carried neither `orgId`
nor `divisionId`. Every other model either carries `orgId` directly (`Organisation`, `Division`,
`User`) or reaches one through a `divisionId`. Three consequences, all read at source:

| Call site | Pre-repair shape | Consequence |
| --- | --- | --- |
| `sales.listCustomers` | `where: search ? {OR:[…]} : {}` | every organisation's names, phones, emails, addresses and notes, to any actor with `sales:read` |
| `sales.createOrder` | `customer.findUnique({ where: { id } })` | an order in one organisation can name another organisation's customer; the order list then discloses that customer's name and phone through the relation |
| `finance.createTransaction` | same | the same, on the finance path |
| `sales.createCustomer` | no owner stamped | there was no column to stamp |

### The change

- `Customer.orgId String?` + `org Organisation?` relation + `@@index([orgId])`; `Organisation.customers`.
- One **additive** migration (`20270101120000_customer_organisation`): add column, backfill, index, FK.
  Nothing is dropped, retyped or overwritten.
- `createCustomer` takes the tenant from the actor, never from the payload (`customerInput` has no
  `orgId` key, so a supplied one is stripped by the parser rather than believed).
- `listCustomers` — search included — filters by `actor.orgId`; `createOrder` and
  `createTransaction` resolve a customer **inside** the actor's organisation and conceal another
  tenant's as absent (`404`), matching the convention #19 established for divisions.

### The backfill rule is an attribution, not a guess

A customer is attributed only when every piece of evidence agrees on **exactly one** organisation:

```sql
GROUP BY "customerId"
HAVING COUNT(DISTINCT "orgId") = 1
```

| Legacy shape | Result | Why |
| --- | --- | --- |
| orders in one organisation | attributed | the evidence agrees |
| one transaction with a non-null division | attributed | the evidence agrees |
| orders in **two** organisations | stays `NULL` | no single answer; for a human to adjudicate, not for the larger side to win |
| no order, no transaction | stays `NULL` | unknown is not zero, and it is not whichever organisation happens to be first |

An unattributed row is returned by **no** read path, because `orgId: actor.orgId` cannot match `NULL`.
That is a deliberate, stated consequence: a legacy customer with no evidence becomes invisible until a
human attributes it. It is not silent data loss — the row is preserved and its `NULL` says exactly what
is known about it.

## 4. Tests, and the negative control

Measured with a disposable `postgres:16` container in this sandbox. `DATABASE_URL` was set explicitly on
every command because this sandbox injects a remote one (see §6, finding 3).

| Gate | Command | Result |
| --- | --- | --- |
| Types | `npx tsc --noEmit` | **0 errors** |
| Build | `npm run build` | **success** |
| Unit | `npm run test:unit` | **211 pass** |
| Acceptance | `npm run test:acceptance` | **24 pass** |
| Atomicity | `npm run test:atomic` | **142 pass** (136 on the stack + **6 new**) |
| E2E | `npm run test:e2e` | **15 pass** |
| Org isolation alone | `node --import tsx --test tests/atomicity/org-isolation.test.ts` | **17 pass** (11 pre-existing + 6) |

**Negative control.** Reverting **only** `src/lib/services/sales.ts` and `src/lib/services/finance.ts`
to their pre-repair shape, with migration and tests untouched: **12 pass / 5 fail**. The five that
redden are exactly the nodes whose property lives in the service layer. The sixth new node is a
fixture-level control ("both organisations' customers really exist, so the filter is what excludes
them") and is *expected* to pass on both trees — reported as a split rather than smoothed to "all six
redden". Files restored byte-identically, then **17/17**.

Two honest notes:

1. The backfill node executes the **shipped** `UPDATE "Customer" …` statement, extracted from the
   migration file at test time, against rows inserted with `orgId NULL`. Its first draft failed on a
   wrong last assertion (it demanded that *no* backfilled row appear, which contradicts attribution) and
   was corrected — the failure is recorded rather than quietly overwritten.
2. `tests/atomicity/audit.test.ts` inserted a customer directly through Prisma with no organisation, so
   after the repair its order creation was refused (`404`). That is the boundary working; the fixture
   now stamps the organisation. Mechanical, one line, and it is why the atomicity suite went
   142/142 rather than 141/142 on the first full run.

## 5. Gates

**No gate was closed.** This is Farm OS domain 1 tenancy at the **source** level.

| Gate | State |
| --- | --- |
| G1 architecture | contract-level only: `Customer` now has the same tenancy shape as `Division`/`User` |
| G2 implementation | **IMPLEMENTED** in the product service layer, with a migration |
| G3 security | the read/attach paths are closed in source; Firebase/token verification is still BLOCKED |
| G4 testing | **TESTED** — measured above |
| G5 CI | **PASS on the exact head** `6ab32a7c` — `validate`, `validate-and-test`, `Vercel` all `success` (§7) |
| G6 integration | untouched this pulse; deployed leg unmeasured |
| G7 operational acceptance | open — no authorised identity has exercised this boundary against representative data |
| G8 documentation | not updated by this pulse |
| G9/G10 | open; nothing is `ACCEPTED`, `DELIVERED` or `COMMISSIONED` |

## 6. Found here, ranked, and deliberately not repaired

1. **Eight models still reach a tenant only through a nullable `divisionId`** — `Order`, `Product`,
   `Transaction`, `Asset`, `Media`, `FinishedGood`, `StockMovement`, `AuditEvent` — plus `Supplier`,
   which has no organisation column at all. A division-less row still cannot be attributed. Closing
   that is the same shape of work as this pulse, once per model, and is the natural successor.
2. `finance.createTransaction` still resolves `orderId` and `supplierId` by id alone. `orderId` is
   reachable only through a division-scoped order, so it is a smaller hole than `customerId` was;
   `supplierId` is not scoped anywhere.
3. **Sandbox hazard, class 1 for any pulse that runs product tests.** This environment injects a
   `DATABASE_URL` pointing at an unrelated remote Neon database, and `tests/atomicity/*` and
   `tests/e2e/harness.mjs` both run `prisma migrate reset --force` against whatever `DATABASE_URL` they
   inherit. `tests/e2e/harness.mjs` refuses a non-local host; the atomicity suites do **not**. Church
   Media OS carries a `safety.ts` refusal for exactly this; Farm OS has none. Every command in this
   pulse overrode `DATABASE_URL` explicitly, so nothing remote was touched — but a future pulse that
   runs `npm run test:atomic` without an override would reset that remote database. This is a
   destructive-action hazard, not a style point, and it is the recommended next move.

## 7. CI on the exact head

[rhema-farm-os #20](https://github.com/Arkadia-Oversoul-Prism/rhema-farm-os/pull/20), head
`6ab32a7c6b422b9417fe68ad73703517d6c20223`, read from
`commits/<sha>/check-runs` (full 40-char SHA, not `gh pr checks`, which reported a stale `pending`):

| Check | Conclusion |
| --- | --- |
| `validate` | **success** (2m55s) |
| `validate-and-test` | **success** (31s) |
| `Vercel Preview Comments` | **success** |
| `Vercel` (commit status) | **success** — combined commit status `success` |

So G5 for the slice is **PASS on the exact head**. That is a fact about one tree; it is not
acceptance, and it does not make the farm `main` line green (it is still `f8e10472`, red, until #14 is
merged). The farm repository's `Vercel` statuses are the ones already recorded as a pre-existing property
of `main` — on this head they happen to pass, which is reported as measured rather than generalised.

## 8. Directive section J report

| Field | Value |
| --- | --- |
| PROGRAMME | Arkadia Ecosystem Integration Programme |
| PULSE | 61 |
| SANDBOX | fresh session, disposable `postgres:16`, dependencies installed from `package-lock.json` |
| DELIVERABLE | Farm OS (Deliverable 3) |
| REPOSITORY | `Arkadia-Oversoul-Prism/rhema-farm-os` (slice), `Arkadia-Oversoul-Prism/Arkadia` (this record) |
| BASE SHA | farm `583b880e` (#19's head, the stack base for this slice); Arkadia `3716ef77` |
| FINAL SHA | farm `6ab32a7c`; this record PR's own head |
| BOUNDED MOVE | make `Customer` a tenant-scoped entity with an unambiguous-only backfill, and enforce it on the register and on every path that names a customer id |
| IMPLEMENTATION | 1 migration, schema, `sales.ts`, `finance.ts`, 2 test files |
| TESTS | tsc 0; unit 211; acceptance 24; atomicity 142; e2e 15; build success; negative control 12/5 then 17/17 |
| CI | `6ab32a7c`: `validate` success, `validate-and-test` success, `Vercel` success (§7) |
| PR | farm **#20** (draft, stacked on #19) + this Arkadia record PR |
| EVIDENCE | this document + register §25 + the pull request body (commands, counts, control) |
| GATES CLOSED | none |
| GATES OPEN | G3 (partially), G5, G6, G7, G8, G9, G10 |
| BLOCKERS | farm `main` red until #14 lands; slice cannot merge before #19; CONTRACT-01/02 unratified; Firebase token verification BLOCKED; the `DATABASE_URL` reset hazard (§6.3) |
| NEXT PULSE | the `DATABASE_URL` reset hazard: make the atomicity suites refuse a non-local database host, the way `tests/e2e/harness.mjs` already does |
| AUTHORITY REQUIRED | human merge of the farm stack (#14 first) and of the Arkadia record queue; any decision to attribute or delete the `NULL`-organisation customers this backfill could not place |
| STATUS | **PARTIAL** — implemented, tested and pushed; unmerged, not accepted, not commissioned |

Farm `main` is still red, so nothing in Farm OS is `DELIVERED`. #20 is stacked on #19 and cannot merge
before it. No merge, deployment, data mutation or acceptance is claimed or requested by this pulse.
