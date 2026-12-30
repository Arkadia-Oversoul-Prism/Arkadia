# Pulse 63 — CI measured at the exact heads

Read with `commits/<full 40-char sha>/check-runs` and `gh run view --log-failed`.
Never with an abbreviated SHA: the Actions API silently returns `total_count: 0`
for one, which reads as "no runs" rather than "bad query".

## Farm OS #22 — head `d0f4c8d5b03886bde56075b26b01b0173c1b44b5`

| Check | Conclusion |
| --- | --- |
| `validate` (run 52768047586) | **failure** |
| `validate-and-test` / `Rhema Farm OS CI` (run 52768047574) | **failure** |
| `Vercel Preview Comments` | success |

The failure is **not** attributable to this branch. `gh run view 52768047586
--log-failed` reports exactly **four** typecheck errors, all in
`scripts/arkadia-integration-proof.ts`:

    error TS2322  Type 'Promise<{ divisionId: string | null; }[]>' is not assignable to 'Promise<FarmDivision[]>'
    error TS2345  Argument of type 'FarmDivision[]' is not assignable to '{ divisionId: string | null; }[]'
    error TS2339  Property 'subject_ref' does not exist on type 'MappedIdentity'
    error TS2339  Property 'provider' does not exist on type 'MappedIdentity'

That is the same four errors, in the same file, that `main` `f8e10472` carries
locally (`sha256 89b18c0fc8826e3f…`), and they are owned by the restore PR #14.
So CI is a **second, independent instrument** agreeing with the local 4/4
identical-error-set reading.

A consequence worth stating: because `Typecheck` precedes the suites in
`validate.yml`, `test:atomic`, `test:e2e` and `test:backup` execute on **no**
branch until #14 lands. The atomicity evidence for this pulse is the local run
against a disposable PostgreSQL 17. **CI green is NOT CLAIMED.**

## Arkadia #879 — head `8bb8c2c79e7ae1570a14e35e0356c8eae2a33d19`

Docs-only change. `Full-history secret scan`, `root-doc-deployment-host`,
`beta-beta-01-english`, `beta-beta-02-hausa` and `provider-forensics` all
`success`. `native-arkadia-golden-workflow` and `bundle-beta-evidence` were still
in progress when this record was written; the register's standing classification
is that the N-ATLAS beta workflow is a property of the live external provider
rather than of the tree, so it is not treated as evidence about this change.
