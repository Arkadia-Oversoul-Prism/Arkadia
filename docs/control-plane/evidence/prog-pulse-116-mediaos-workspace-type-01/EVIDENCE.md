# Pulse 116 evidence — the Media OS adapter invented a workspace type the platform never sent

**Change under evidence:** `church-media-os` PR **#32**, head
`f587aaca548026c7406fecab242ad621a60306db`, base `main` `93acb10fec9466e01aef5335882129c1b4e31717`.
**Recorded by:** Arkadia programme pulse 116 (`docs/programme/pulses/PULSE-116.md`).

Every file here is captured output from this sandbox, not a transcription. Node 24.22.3, npm 12.2.2,
`npm ci` from the repository's own lockfile.

| File | Command | What it proves |
| --- | --- | --- |
| `negative-control-source-reverted.txt` | source files reverted to `main`, guard kept, then `npx vitest run tests/unit/arkadia-platform-client.test.ts` | The guard **bites**: `1 failed / 29 passed`, `AssertionError: expected true to be false` at the `integrated` assertion. A guard that passes on the defect is not a guard. |
| `after-repair.txt` | the same command on the repaired tree | `30 passed (30)`. |
| `unit-suite.txt` | `npx vitest run tests/unit` | 9 files, **101 passed** — the repair regresses nothing in the unit suite, including the panel suite that already rejected this input. |
| `typecheck.txt` | `npx tsc --noEmit` | **exit 0**. |
| `eslint.txt` | `npx eslint <3 changed files>` | **exit 0**. |
| `integration-no-database.txt` | `npx vitest run tests/integration` on the branch | 84 failed / 8 passed / 4 skipped. |
| `integration-base-control.txt` | the same command with the whole tree reverted to `main` (`git checkout main -- .`) | **identical** 84 failed / 8 passed / 4 skipped — so those failures belong to the sandbox (no PostgreSQL), not to this change. |

## Order of operations, as executed

1. Wrote the guard first, ran it on the unmodified source, and observed the failure
   (`1 failed | 29 passed`).
2. Applied the repair (client strict type read + type carried through discovery).
3. Re-ran: `30 passed`.
4. Reverted **only the two source files** to `main` with the guard kept, re-ran, and captured
   `negative-control-source-reverted.txt`. Restored with `git checkout HEAD -- <files>` and confirmed
   a clean tree.
5. Ran the unit suite, typecheck and lint.
6. Ran the integration suite on the branch and on the base tree, and recorded the identical tallies
   as an environment limitation.

## When this evidence does NOT support

- It is not an acceptance. No gate is closed by it (G5 for the new head is read after the push;
  G6's deployed leg, G7, G8, G9 and G10 remain open).
- It does not show the platform emits a third workspace type. It shows the adapter no longer
  **invents** one, and reports `UNKNOWN` instead.
- It says nothing about the integration suite's behaviour in an environment that has a database: that
  suite was never able to run here.
