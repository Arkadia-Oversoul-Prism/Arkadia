# Pulse 62 — negative controls

Every control below was executed in this sandbox. Nothing remote was contacted: the platform-injected
`DATABASE_URL` resolves to an unrelated Neon host and was only ever passed to a pure-logic validator.

## Control 1 — the defect class is live, contained on loopback

A local database named `personal_writer` (mirroring the foreign database name the platform injects)
holding one row:

    PGPASSWORD=... psql postgresql://rhema@127.0.0.1:5432/personal_writer \
      -c 'CREATE TABLE sentinel(id int primary key); INSERT INTO sentinel VALUES (1);'
    -> sentinel rows BEFORE = 1

**Pre-change shape** — exactly what `tests/atomicity/*` did before this pulse (raw
`execFileSync("npx", ["prisma","migrate","reset","--force",...])` with an inherited environment):

    command executed (exit 0)
    sentinel table still present: false          <-- the database was destroyed

**Post-change shape** — `resetTestDatabase(url)` from the new guard:

    RESULT: REFUSED (UnsafeDatabaseError)
    reason: Refusing database "personal_writer": it is a known foreign database, not a Rhema Farm OS database.
    sentinel rows AFTER guarded attempt = 1      <-- intact

Both polarities are real: the same operation succeeded before the repair and was refused after it.

## Control 2 — the guard bites through the real test path, not only at unit level

    ATOMIC_DATABASE_URL=postgresql://rhema@127.0.0.1:5432/personal_writer npm run test:atomic
    -> tests 62, pass 0, fail 62
       every failure: UnsafeDatabaseError: Refusing database "personal_writer"
    sentinel survived the full test run: 1

The whole atomicity suite refused to start rather than resetting the database, and the sentinel row was
still present afterwards. The probe database was dropped after the control.

## Control 3 — the structural scan is not vacuous

A probe file `tests/atomicity/__probe_unguarded.test.ts` containing one raw
`execFileSync("npx", ["prisma","migrate","reset","--force"], { env: process.env })` was planted:

    ✖ every database-writing file in the repository is routed through the shared guard
      AssertionError: unguarded database writes found:
      tests/atomicity/__probe_unguarded.test.ts (prisma migrate reset)
    ✖ no caller builds the destructive reset argv itself; it belongs to the guard
    ℹ pass 3, fail 2

Probe removed, byte-identical tree restored:

    ℹ pass 5, fail 0

The scan names the offending path rather than only counting offenders, so a future unguarded suite is
reported by name.

## Control 4 — the guard does not block legitimate local use

    DATABASE_URL=...127.0.0.1:5432/rhema_farm_os_test npm run test:atomic -> 62 passed
    npm run test:unit -> 165 passed
    seed with local DATABASE_URL -> seeded, exit 0

A refusal that also refused the local path would be a broken guard; it is measured here that it does not.

## Deliberately not done

- The platform-injected remote database was never connected to. Its host and database name were read
  from the URL string only.
- No Farm OS or Media OS `main` was modified, no migration was applied anywhere, no PR was merged, no
  deployment was performed.
