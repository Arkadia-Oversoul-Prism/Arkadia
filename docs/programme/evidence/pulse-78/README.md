# Pulse 78 evidence — Farm OS domain 5 (canine operations)

Repository of record for the code: `Arkadia-Oversoul-Prism/rhema-farm-os`, PR **#25**,
head `376996639cc087425f8b59810e99bd4da8119338`.

| Artifact | What it is |
| --- | --- |
| `final-suites.txt` | the final tree's measurements: typecheck exit, unit, acceptance, atomicity, e2e, build exit |
| `control-c1.txt` | negative control C1 — `assertSeparateVerifier` disabled at its definition |
| `control-c2.txt` | negative control C2 — `assertDocumentedClaim` disabled at its definition |
| `control-c3.txt` | negative control C3 (final run) — `deriveState` replaced by the stored status |
| `sha-before.txt` | the `sha256` of the validation module that every restore was verified against |
| `migration-drift.txt` | `prisma migrate diff --from-url … --to-schema-datamodel`; **0** `AnimalCertificate` statements |

## Environment

Disposable PostgreSQL 17 (`sudo docker run … postgres:17`), the repository's own migrations
applied with `prisma migrate deploy`, `DATABASE_URL` pointed at the disposable database so the
platform-injected unrelated `DATABASE_URL` was never used. The database was dropped with the
container; no real database was contacted.

## Base measured before any edit (at `ea7d10c`)

`tsc --noEmit` exit 0 · unit **242** · acceptance **24** · atomicity **149** · e2e **16**

## The controls, and what C3 changed

C1 reddened exactly 2 nodes, C2 exactly 3. C3 reddened **1** on its first run: no
database-level test pinned derived expiry, so the rule could have been replaced with the
stored status and the database suite would have stayed green. A lapse test was added
(verify while current, move `expiresAt` into the past on the row, assert the decision is
still `VERIFIED` while the state reads `EXPIRED` and `current` is `false`) and C3 re-run;
it then reddened both intended nodes. `control-c3.txt` is that second run.
