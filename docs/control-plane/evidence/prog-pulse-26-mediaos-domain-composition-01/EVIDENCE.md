# Evidence — pulse 26: Media OS review + calendar domains composed on one head

Pulse record: [`docs/programme/pulses/PULSE-26.md`](../../../programme/pulses/PULSE-26.md)
Date: 2026-12-28. Sandbox: fresh session, nothing inherited.

Everything below is a measured result. Command transcripts are verbatim except for shortening of
repeated npm notice banners. No credential, token, host credential or production database is present
in this record.

---

## 1. Starting state re-derived from GitHub

```
$ git ls-remote https://github.com/Arkadia-Oversoul-Prism/Arkadia.git refs/heads/main
bbf6e67a480377734d691d0b437d393d975c590b   refs/heads/main

$ git ls-remote https://github.com/Arkadia-Oversoul-Prism/church-media-os.git \
      refs/heads/main refs/pull/12/head refs/pull/13/head
f53fe438f4294d2d4c30e54731b13b51b871413d   refs/heads/main
d69c13b3f89886813242fd976c9c26fc90bd976a   refs/pull/12/head
9c3ebb3645d775b3050996697fe4eddbe7765723   refs/pull/13/head

$ git ls-remote https://github.com/Arkadia-Oversoul-Prism/rhema-farm-os.git refs/heads/main
241ae03cbc255985d68080d44a46b13ed4f5f78a   refs/heads/main
```

Open pull requests at pulse start, from `gh pr list --state open`:

| Repository | Count | Numbers |
| --- | --- | --- |
| Arkadia | 9 | #828–#836 (all drafts) |
| church-media-os | 5 | #12, #13, #14, #15, #16 (all drafts) |
| rhema-farm-os | 4 | #7, #11, #12, #13 |

Pulse 25's head and this pulse's base are the same commit (`bbf6e67a`): nothing merged in between.

---

## 2. The recorded #12/#13 conflict does not reproduce

```
$ git diff --stat origin/main...pr12
 prisma/migrations/20261227001147_media_reviews/migration.sql |  38 ++++
 prisma/schema.prisma                                         |  36 +-
 src/app/(app)/media/[id]/page.tsx                            |  73 +-
 src/app/actions/media.ts                                     |  19 +
 src/lib/domain/media.ts                                      | 105 +-
 src/lib/validation/schemas.ts                                |   1 +
 tests/integration/media-review.test.ts                       | 257 +++++
 tests/unit/firebase-session.test.ts                          |  19 +-

$ git diff --stat origin/main...pr13
 prisma/migrations/20261227120000_editorial_calendar/migration.sql |  60 +++
 prisma/schema.prisma                                              |  54 +++
 src/app/(app)/calendar/page.tsx                                   | 459 +++++++
 src/app/actions/editorial.ts                                      |  74 +++
 src/components/shell/nav.ts                                       |   2 +
 src/lib/auth/policy.ts                                            |   8 +
 src/lib/domain/editorial-window.ts                                | 103 +++
 src/lib/domain/editorial.ts                                       | 379 ++++++
 src/lib/domain/guards.ts                                          |   9 +
 src/lib/format.ts                                                 |   8 +-
 src/lib/validation/schemas.ts                                     |  34 +++
 tests/integration/editorial-calendar.test.ts                      | 295 ++++++
 tests/unit/editorial-window.test.ts                               |  76 +++
 tests/unit/timezone-midnight.test.ts                              |  39 ++
```

Both touch `prisma/schema.prisma` and `src/lib/validation/schemas.ts`. The merge is nevertheless
clean:

```
$ git checkout -b compose/pr12-pr13 origin/main
$ git merge --no-edit pr12        # 8 files changed, 531 insertions(+), 17 deletions(-)
$ git merge --no-edit pr13        # 14 files changed, 1596 insertions(+), 4 deletions(-)
$ git ls-files -u | wc -l
0
```

Order independence — both orders produce one tree:

```
#12 then #13 : git rev-parse compose/pr12-pr13^{tree}   -> 9c5b9ab1440ef7953e3ea7372cebcded93a70683
#13 then #12 : git rev-parse tmp/reverse-order^{tree}   -> 9c5b9ab1440ef7953e3ea7372cebcded93a70683
$ git diff --stat tmp/reverse-order compose/pr12-pr13
(empty)
```

The `schemas.ts` edits are in different regions: #12 appends `rationale: optionalText(2000)` to
`mediaTransitionSchema`; #13 adds the `EditorialChannel` import and six editorial schemas.

Migration DDL, disjoint by table and enum:

```
media_reviews      : CREATE TYPE "ReviewDecision"; CREATE TABLE "MediaReview" (+3 indexes, 4 FKs)
editorial_calendar : CREATE TYPE "EditorialChannel"; CREATE TYPE "EditorialStatus";
                     CREATE TABLE "EditorialEntry" (+4 indexes, 6 FKs)
```

No `ALTER TABLE` names a table the other migration creates.

**Classification:** pulse 25's statement is superseded. It was a correct observation that both files
are touched, and an incorrect inference that they conflict. The composition risk was semantic.

---

## 3. Disposable PostgreSQL 17

```
$ sudo dockerd > /tmp/dockerd.log 2>&1 &
$ sudo docker run -d --name cmo-pg -e POSTGRES_USER=postgres -e POSTGRES_PASSWORD=postgres \
      -e POSTGRES_DB=church_media_os_test -p 5432:5432 postgres:17
$ sudo docker exec cmo-pg pg_isready -U postgres -d church_media_os_test
/var/run/postgresql:5432 - accepting connections
```

No hosted, staging or production database was contacted. Credentials are the container's throwaway
`postgres/postgres`; the CI workflow uses the same shape.

```
$ npm run db:migrate
[db-guard] Applying migrations to "church_media_os_test" on 127.0.0.1
4 migrations found in prisma/migrations
Applying migration `20261217112401_init`
Applying migration `20261217112447_service_notes`
Applying migration `20261227001147_media_reviews`
Applying migration `20261227120000_editorial_calendar`
All migrations have been successfully applied.

$ npx prisma migrate diff --from-url "$DATABASE_URL" \
      --to-schema-datamodel prisma/schema.prisma --exit-code
No difference detected.
EXIT=0
```

`No difference detected` proves the migration set reproduces `schema.prisma` exactly. Migration order
is fixed by directory timestamp, so it is independent of which pull request merges first.

---

## 4. Test, typecheck, lint, build

```
$ npm run typecheck     # tsc --noEmit                     -> exit 0
$ npm run lint           # eslint .                         -> exit 0

$ npx prisma validate
The schema at prisma/schema.prisma is valid 🚀
$ npx prisma generate
✔ Generated Prisma Client (v6.19.3)

$ npm test
 Test Files  16 passed (16)
      Tests  113 passed (113)

$ npm run build
 ✓ Compiled successfully
├ ƒ /calendar    1.56 kB    108 kB
BUILD_EXIT=0
```

Baseline, same database, `main` in a detachable worktree:

```
$ git worktree add --detach /tmp/cmo-main origin/main
$ npm test
 Test Files  11 passed (11)
      Tests  67 passed (67)
```

Attribution — per-file node counts on the composed tree, collected rather than inferred:

```
$ npx vitest list <file> | grep -c '>'
tests/integration/media-review.test.ts            11
tests/integration/editorial-calendar.test.ts      16
tests/unit/editorial-window.test.ts               10
tests/unit/timezone-midnight.test.ts               4
tests/integration/composed-review-calendar.test.ts 5
-----------------------------------------------------
                                                  46   == 113 - 67
```

`tests/unit/firebase-session.test.ts` is edited by #12 and keeps 4 nodes (de-flake, not an addition).

---

## 5. Negative controls for the new guard

The guard must fail when the composition loses a domain, and only then.

```
# control 1 — the editorial migration directory is removed from the real tree
$ mv prisma/migrations/20261227120000_editorial_calendar /tmp/edcal-removed
$ npx vitest run tests/integration/composed-review-calendar.test.ts
 ✓ publishes an asset only after a review decision records it, and links the entry to that asset
 ✓ writes a review and a calendar entry inside one transaction on one datasource
 × carries one migration per domain and applies them in timestamp order
 × creates disjoint tables, so neither migration depends on the other's DDL
 × leaves no table in the migrations that the schema does not declare
 Test Files  1 failed (1)
      Tests  3 failed | 2 passed (5)
$ mv /tmp/edcal-removed prisma/migrations/20261227120000_editorial_calendar
$ sha256sum -c /tmp/edcal.sha
prisma/migrations/20261227120000_editorial_calendar/migration.sql: OK

# control 2 — the EditorialEntry model is stripped from schema.prisma
$ python3 - <<'PY'   # remove "model EditorialEntry { ... }"
stripped 1585 chars
PY
$ npx vitest run tests/integration/composed-review-calendar.test.ts
 × leaves no table in the migrations that the schema does not declare
 Test Files  1 failed (1)
      Tests  1 failed | 4 passed (5)
$ git checkout -- prisma/schema.prisma && sha256sum -c /tmp/schema.sha
prisma/schema.prisma: OK

# restored
$ npx vitest run tests/integration/composed-review-calendar.test.ts
 Test Files  1 passed (1)
      Tests  5 passed (5)
```

Node selection is exact in both directions: control 1 reddens nodes 3–5 and not the two behavioural
nodes; control 2 reddens node 5 alone. Both restores are byte-identical.

---

## 6. CI on the pushed head — read from the run, not the conclusion

`#17` head `173dc44b00660397c7568c487bf0a85edb2572e1`, `mergeable = MERGEABLE`.

| Check | Result |
| --- | --- |
| `Typecheck, lint, tests, build` (`ci.yml`, run `52245933279`) | **success** (1m52s) |
| `validate` (`validate.yml`, run `52245933268`) | **success** (1m43s) |
| `Vercel Preview Comments` | pass (comment bot, not a build gate) |
| `Vercel` (Preview deployment) | failure — **environmental**, controls below |

```
$ gh run view 52245933279 --repo Arkadia-Oversoul-Prism/church-media-os --log | ...
Apply migrations to the isolated PostgreSQL service
  Applying migration `20261227120000_editorial_calendar`
  All migrations have been successfully applied.
Unit and integration tests
  ✓ tests/integration/editorial-calendar.test.ts (16 tests)
  ✓ tests/integration/composed-review-calendar.test.ts (5 tests)
  Test Files  16 passed (16)
      Tests  113 passed (113)
Production build
  ✓ Compiled successfully in 8.5s
  ├ ƒ /calendar   1.56 kB   108 kB
```

The runner reproduced the local result exactly (`113 passed`), so the PostgreSQL proof is a property
of the tree rather than of this sandbox. The migration step ran on GitHub's own `postgres:17` service,
as did the build that emitted the `/calendar` route.

### 6.1 The Vercel Preview failure, and why it is not this head's

```
$ gh api .../commits/<head>/status --jq '[.statuses[] | select(.context=="Vercel") | .state]'
#13 9c3ebb36 :: failure
#14 3f74ea7c :: failure
#15 d022f1b8 :: failure
#16 15d323d5 :: failure      <- changes only .github/workflows/
#17 173dc44b :: failure

$ gh api .../commits/f53fe438.../status --jq '.state, (.statuses[] | "\(.context) :: \(.state)")'
success
Vercel :: success          <- Production deployment of main
```

A failure that is present on a workflow-only pull request and absent from `main` cannot be a property
of the diff. `main` only ever deploys the Production environment, which has `DATABASE_URL`; Preview
does not, so `next build` refuses to collect page data. That is register blocker 5 and it is
**unrepaired here** — Preview configuration requires project-settings access the programme does not
hold. Recorded as environmental; not claimed as a pass.

---

## 7. Scope discipline

- No church-specific workflow, permission, migration, page or seed was removed or renamed.
- No dependency between Media OS and Arkadia One was introduced; the adapter (#14) is untouched and
  does not contain these domains.
- No pull request was merged, no deployment requested, no production data read, no credential
  rotated, no branch protection changed.
- No new Arkadia implementation draft: nine remain unmerged, and this pulse's Arkadia change is
  documentation only.
- Docker state was disposable: the container and daemon were removed when the measurement finished
  (see §8).

---

## 8. Cleanup

```
$ sudo docker rm -f cmo-pg
$ sudo docker ps -aq | wc -l      -> 0
$ sudo pkill -f dockerd            # daemon started only for this measurement
$ git worktree remove /tmp/cmo-main
```

A measurement that leaves a daemon or a container running is not a finished measurement.
