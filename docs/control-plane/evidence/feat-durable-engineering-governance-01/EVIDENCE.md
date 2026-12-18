# Durable engineering governance — Lab store on PostgreSQL

Bounded objective: make the Engineering Lab's governed records survive a
redeploy. No merge, no deploy, and no production schema change in this change.

## Defect (measured 2026-12-17)

The project corpus moved to PostgreSQL; the Lab corpus did not.

| Layer | Backend before this change | Survives a redeploy? |
|---|---|---|
| `projects`, `project_conversations`, `project_files`, `project_memory`, `project_tasks`, `project_repositories`, `project_events` | PostgreSQL via `solspire/project_db.py` | yes |
| `el_agents`, `el_sessions`, `el_runs`, `el_events`, `el_artifacts`, `el_evidence`, `el_authorizations`, `el_automations`, `el_automation_runs`, `el_pr_review_jobs`, `el_pr_review_deliveries` | SQLite `data/solspire_projects.db` | **no** |

Evidence:

- `GET https://arkadia-qzu4.onrender.com/api/version` returns `source_revision`
  = `RENDER_GIT_COMMIT` = `main` (`2ba249cb…`) with `revision_conflict: false`.
- Read-only inventory of the production database (`solspire`, `arkadia_app`,
  PostgreSQL 17.12): 7 tables, 1 project, 1 conversation, 1 file, 5 events. No
  `el_*` table exists there.
- `grep -rn "DATABASE_URL\|psycopg\|postgres" lab/` returned 0 matches before
  this change.
- `Dockerfile` declares no `VOLUME` and no data mount; `entrypoint.sh` does not
  relocate `data/`. The SQLite file therefore lives on the container filesystem.

Consequence: a human authorization and its evidence are written to a filesystem
that is discarded on the next deploy. Governance that does not survive a deploy
is not durable governance.

## Change

- `lab/engineering_lab/pg.py` (new): a psycopg backend exposing the same
  DB-API surface the store already uses. `?` placeholders are rewritten to
  `%s`; the schema is materialized additively (`CREATE TABLE IF NOT EXISTS`).
  It lives in `lab/` rather than importing `solspire/project_db.py` because
  both directories are layer 2, so a cross-directory import would add a new
  same-layer dependency.
- `lab/engineering_lab/store.py`: `DATABASE_URL` selects PostgreSQL; SQLite
  remains the local-development fallback. The four `INSERT OR REPLACE`
  statements became `_upsert_sql(...)`, which emits the dialect's own upsert
  (`ON CONFLICT (pk) DO UPDATE` or `INSERT OR REPLACE`) instead of rewriting
  one dialect into the other.
- `scripts/lab_store_migration.py` (new): `--inventory`, `--dry-run`,
  `--apply`, `--verify`. The SQLite source is opened `mode=ro`, rows are
  inserted `ON CONFLICT DO NOTHING`, and nothing is deleted from either store.
- `conftest.py`: removes `DATABASE_URL` for the test session (see below).

## Verification

| Check | Result |
|---|---|
| Lab DDL executed against the live Neon engine inside a rolled-back transaction | 20 statements, 11 tables; `sequence`/`pr_number`/`attempts` = `integer`, `first_seen_epoch` = `double precision`; 0 tables remain after rollback |
| End-to-end durability against the live engine in a throwaway schema | session, human authorization and evidence written; evidence upserted in place (1 row, not 2); all three read back over **new** connections; schema dropped, `public` untouched |
| `tests/test_lab_store_postgres_backend.py` | 18 passed, 1 skipped (hermetic); **19 passed** with `ARKADIA_TEST_DATABASE_URL` set |
| Store-dependent suites (Lab substrate, API, evidence review, execution boundary, gate2c, gate2e, chief PR review, postgres persistence contract) | **231 passed, 1 skipped** |
| `tests/architecture` | 11 passed |
| CP10 mutation boundary on all changed paths | PASS |
| Live negative control: `el_evidence` renamed in `pg.py` | 5 nodes redden; restored byte-identically, then 17 passed |

## A contamination incident, recorded

Running the suite in a shell that carried **another application's**
`DATABASE_URL` (`personal_writer`) caused the store to materialize the whole
`el_*` schema and write one session row into that database. The tables were
dropped immediately and the database re-verified (18 tables remaining, all its
own). This is the class PR #791 documented, now reachable through the Lab path.

Repair: `conftest.py` removes `DATABASE_URL` for the session, and
`test_the_suite_cannot_reach_a_real_database` fails if that fixture is removed.
Real-engine tests opt in through `ARKADIA_TEST_DATABASE_URL` and isolate
themselves in a throwaway schema.

## Not claimed

- The existing production `el_*` records are **not** recovered by this change.
  They live inside the running container, and a deploy replaces that
  filesystem. Recovering them requires exporting
  `data/solspire_projects.db` from the running service first (Render Shell or
  an equivalent one-off), then running
  `scripts/lab_store_migration.py --inventory --sqlite <export>`.
- Persistence across a real redeploy is **not** verified here. That requires a
  deploy, which this change does not perform.
- `api/main.py` is untouched.

## Next action

Review, then deploy. After the deploy, verify with one mission: authorize,
execute, capture evidence, approve, redeploy, then read the same evidence back.
Until that runs, durability is a repository-source claim.
