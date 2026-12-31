# Pulse 62 — regression attribution by node identity

Both trees were measured in this sandbox, same dependency set, same PostgreSQL 17 instance.

| Tree | Commit | Unit | Acceptance |
| --- | --- | --- | --- |
| farm `main` | `f8e10472` | 144 pass / 0 fail | 23 pass / 1 fail |
| farm branch | `6540e6f1` | 165 pass / 0 fail | 23 pass / 1 fail |

- Unit `+21` is attributed by counting the new files' nodes (16 behaviour + 5 structural = 21), not by
  subtracting totals.
- The single acceptance failure is the same node on both trees:
  `a PRESENT domain resolves every declared item; an ABSENT domain resolves none`.
- Typecheck: 4 errors on both trees, sorted-set `sha256`
  `f6c0fde8dfba7aa311dd23d8843b7560e5c34ebe25884fb0a87581c6c6498d7d` on each, `comm -3` empty. All four
  live in `scripts/arkadia-integration-proof.ts`, untouched by this change.
- Atomicity: 62 pass on the branch against a local database. No `main`-side atomicity run is reported
  because `main` carries the same unguarded reset; the branch is the tree that changes that behaviour.

No node failed on the branch that passed on `main`.

## Correction recorded rather than smoothed over

An intermediate typecheck reading of **512** errors was taken before `npx prisma generate`, so it
counted missing Prisma client types rather than real defects. It is superseded by the 4/4 identical
measurement above. It is recorded here because a reader who saw the commit message's earlier draft
would otherwise be comparing two different instruments.
