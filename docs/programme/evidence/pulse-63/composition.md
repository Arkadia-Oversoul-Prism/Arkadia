# Pulse 63 — composition with the open farm queue

Measured in the clone at farm `main` `f8e10472`. File overlap with this branch
(`src/lib/access.ts`, `src/lib/services/{assets,feed,finance,sales}.ts`):

| Head | Files changed | Overlap with this branch |
| --- | --- | --- |
| #19 `fix/farmos-org-scoped-division-access-01` (`583b880e`) | 84 | `access.ts`, `assets.ts`, `feed.ts`, `finance.ts` |
| #20 `fix/farmos-customer-organisation-scope-01` (`6ab32a7c`) | 86 | all five |
| #21 `gate/safety-01-farm-database-write-guard` (`6540e6f1`) | 11 | none |
| #14 `fix/farmos-proof-script-typecheck-01` (`5aafa0c`) | 4 | none |

`git merge pr20` on a throwaway branch -> **3 conflicted files**:
`src/lib/access.ts` (both sides append an exported function at the same anchor),
`src/lib/services/assets.ts` (import line), `src/lib/services/finance.ts`
(import line and the `createTransaction` guard).

All three resolve by **union**: keep both functions, union the imports, and keep
`resolveRecordDivision` for creation. Verified by resolving the throwaway branch
and compiling it.

## The measurement that matters more than the conflict

`tsc --noEmit` on **#20 alone** reports **197 errors** — `procurement.ts` 72,
`inventory.ts` 43, `harvests.ts` 19, `ai-capture.ts` 18, plus their test files.
#20 is stacked on the other unmerged domain branches and does not stand alone.

This branch alone reports **4**, the same four that `main` `f8e10472` carries in
`scripts/arkadia-integration-proof.ts` (owned by #14).

So the conflict is not the obstacle to merging the farm queue; #20 not compiling
on its own is.
