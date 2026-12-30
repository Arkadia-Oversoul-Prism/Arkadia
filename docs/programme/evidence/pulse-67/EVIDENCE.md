# Pulse 67 evidence — product pipeline recovery

All measurements taken 2026-12-30 in one sandbox, node v24.22.3, PostgreSQL 17.12 (local),
against trees fetched from GitHub at the SHAs named. Commands are reproducible as written.

## 1. Farm OS — base defect and the single root repair

```
$ cd rhema-farm-os && git log --oneline -1 origin/main
f8e10472 Farm OS: restore main ...
$ npx tsc --noEmit
scripts/arkadia-integration-proof.ts(211,37): error TS2322: Type 'Promise<{ divisionId: string | null; }[]>' is not assignable to type 'Promise<FarmDivision[]>'.
scripts/arkadia-integration-proof.ts(211,45): error TS2345: Argument of type 'FarmDivision[]' is not assignable to parameter of type '{ divisionId: string | null; }[]'.
scripts/arkadia-integration-proof.ts(286,56): error TS2339: Property 'subject_ref' does not exist on type 'MappedIdentity'.
scripts/arkadia-integration-proof.ts(286,94): error TS2339: Property 'provider' does not exist on type 'MappedIdentity'.
```

| tree | errors |
| --- | --- |
| `main` `f8e10472` | 4 |
| `main` + `#14` `5aafa0ce` | **0** |
| `main` + `#21` `6540e6f1` | 4 (identical text) |
| `main` + `#22` `d0f4c8d5` | 4 (identical text) |

`#21` and `#22` CI failure text (`run 52757687547`, `run 52768047586`) is the same four errors.
Neither draft is defective on its own account.

## 2. Farm OS — composition

All nine drafts share `merge-base` = `f8e10472`. Merge order `#14 #15 #16 #17 #18 #19 #20 #21`
merges cleanly with **0 type errors after every step**:

```
cumulative through #14 -> 0 type errors
cumulative through #15 -> 0 type errors
cumulative through #16 -> 0 type errors
cumulative through #17 -> 0 type errors
cumulative through #18 -> 0 type errors
cumulative through #19 -> 0 type errors
cumulative through #20 -> 0 type errors
cumulative through #21 -> 0 type errors
```

`#22` conflicts on three files. Conflict is adjacent, not contradictory:

```
CONFLICT (content): Merge conflict in src/lib/access.ts
CONFLICT (content): Merge conflict in src/lib/services/assets.ts
CONFLICT (content): Merge conflict in src/lib/services/finance.ts
```

`src/lib/access.ts` — `#21` adds `withOrgWideRows` (read scoping); `#22` adds
`resolveRecordDivision` (write stamping). Both retained. `src/lib/services/finance.ts` — the
creation site takes `resolveRecordDivision`, which performs the same `assertDivisionAccess` and
additionally refuses an ownerless row for a non-org-wide actor.

Helper usage after resolution (grep of `src/`, excluding declarations):

```
withOrgWideRows       -> summary.ts, assets.ts
resolveRecordDivision -> sales.ts, assets.ts, feed.ts, finance.ts
divisionScope         -> animals.ts, reports.ts
visibleDivisionIds    -> animals.ts, facilities.ts
```

## 3. Farm OS — two composition-only defects

**(a) `#22` fixtures predate `#19`.** `Actor` gained a required `orgId` in `#19`; `#22`'s
`tests/atomicity/record-ownership.test.ts` and `tests/unit/record-ownership.test.ts` construct an
`Actor` without it:

```
tests/atomicity/record-ownership.test.ts(75,3): error TS2741: Property 'orgId' is missing ...
tests/atomicity/record-ownership.test.ts(76,3): error TS2741: Property 'orgId' is missing ...
tests/unit/record-ownership.test.ts(22,3): error TS2322: ...
```

Repaired by completing the fixtures. `hasOrgWideAccess` reads only `role`
(`src/lib/access.ts`), so no assertion changes meaning.

**(b) Five sibling suites bypass `#21`'s database guard.** `tests/unit/destructive-database-paths.test.ts`
scans `tests/`, `scripts/`, `prisma/` at test time and requires every destructive operation to route
through `src/lib/db/safety.mjs`. Offenders in the composed tree, before repair:

```
tests/atomicity/ai-capture.test.ts        (prisma migrate reset)   from #18
tests/atomicity/harvests.test.ts          (prisma migrate reset)   from #15
tests/atomicity/inventory.test.ts         (prisma migrate reset)   from #16
tests/atomicity/org-isolation.test.ts     (prisma migrate reset)   from #19
tests/atomicity/procurement.test.ts       (prisma migrate reset)   from #17
tests/atomicity/record-ownership.test.ts  (prisma migrate reset)   from #22
```

All six now call `resetTestDatabase(process.env.DATABASE_URL)`.

The guard's liveness assertion enumerated its users exactly, so six legitimate adoptions reddened
it. It now requires its eight named users to be present:

```
the guard is actually used by the write paths that exist
```

A dropped import still fails that assertion; an adoption no longer does.

## 4. Farm OS — results

| check | `main` `f8e10472` | composed `4a37927` |
| --- | --- | --- |
| `npx tsc --noEmit` | **4 errors** | **0 errors** |
| `npm run test:unit` | 144 passed / 0 failed | **242 passed / 0 failed** |
| `npm run test:atomic` | not reachable | **149 passed / 0 failed** |
| `npm run test:acceptance` | not reachable | **24 passed / 0 failed** |

`test:atomic` and `test:acceptance` ran against PostgreSQL 17.12 on `127.0.0.1:5432`, database
`rhema_farm_os_test`, with `DATABASE_URL`/`ATOMIC_DATABASE_URL`/`TEST_DATABASE_URL` all naming it.

### Negative control

Reverting one adoption (`tests/atomicity/harvests.test.ts` back to a direct
`execFileSync("npx", ["prisma", "migrate", "reset", ...])`) and re-running `test:unit`:

```
✖ every database-writing file in the repository is routed through the shared guard
✖ no caller builds the destructive reset argv itself; it belongs to the guard
```

Restoring the file byte-identically returns 242/242 pass. The detector bites on the real file, not
only on a fixture.

## 5. Media OS

All six drafts share `merge-base` = `df3dd60d` and are a **linear stack**: each successive merge is
a fast-forward, so `#25`'s head `1e78466a` already contains `#20`–`#24`.

| tree | `npx tsc --noEmit` |
| --- | --- |
| `main` `df3dd60d` | **38 errors** (incl. `'DistributionRecordState' has no exported member`) |
| stack tip `1e78466a` | **0 errors** |

Media needs a merge order, not a reconciliation.

## 6. Not measured

- `test:e2e`, `test:backup` for Farm OS — they need the Next build and a backup target.
- CI on the composition head `4a37927` had not completed at time of writing.
- Arkadia's own 20-head draft queue was not composed this pulse.
