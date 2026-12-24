# MISSION 001 — Arkana Operational Recovery

Gates 1–5: **Inspect → Reproduce → Repair → Validate → Deliver**

Measured 2026-12-24. Repository `Arkadia-Oversoul-Prism/Arkadia`.
Production origin under test: `https://arkadia-qzu4.onrender.com` (API) and
`https://arkadia-one.vercel.app` (UI), per ADR-016.

| Item | Observation |
| --- | --- |
| Local `main` | `9b8b12a6` (`origin/main` identical) |
| Production `/api/version` | `source_revision = 9b8b12a64c0a682048359a2ad80d8f68def849d1`, `revision_conflict = false`, `revision_source = RENDER_GIT_COMMIT` |
| Served UI bundle | `assets/index-CkjZkdjt.js`, `assets/index-DfCML8lz.css` |
| Local build of this tree | `dist/assets/index-DfCML8lz.css` (103.65 kB) — byte-identical name to the served stylesheet, so the PR #808 CSS repair is deployed |

---

## 1. Defect D-K1 — a closed PostgreSQL session is never replaced

**Severity:** P0. Every Knowledge-backed read is disabled for the life of a worker
thread, which is the whole governed knowledge substrate.

### Evidence (production, deployed revision `9b8b12a6`)

| Probe | Result |
| --- | --- |
| `GET /api/knowledge/graph` | **500** `Internal Server Error` |
| `GET /api/knowledge/notes` | **500** `Internal Server Error` |
| `GET /api/knowledge/timeline` | **500** `Internal Server Error` |
| `GET /api/knowledge/graph/health` | **200** `{"overall":"error","error":"the connection is closed","checks":{}}` |

The health payload names the fault exactly: `psycopg` raises
`OperationalError: the connection is closed` for a session that is no longer usable.
The deployed revision is current `main`, so this is not deployment lag: the PR #808
namespace repair is live and the remaining failure is a second, independent defect.

### Root cause

`knowledge/db.py::get_connection()` caches one connection per thread in
`threading.local()` and treated `None` as the only "needs creating" sentinel. It
returned a cached handle **unvalidated**. A PostgreSQL session does not live forever —
the managed pooler closes idle sessions, and a server restart or failover closes all of
them. `psycopg` marks such a handle `closed`/`broken`; every later statement then raises
`OperationalError: the connection is closed`, permanently, for that thread.

`persistence/durable.py::PgConnection` did not expose liveness at all, so no caller could
have detected it.

### Reproduction (isolated PostgreSQL 17, application code path)

```
session killed server-side -> closed: True broken: True
attempt 1 -> OperationalError | the connection is closed
attempt 2 -> OperationalError | the connection is closed      # and forever after
```

Killed with `SELECT pg_terminate_backend(pg_backend_pid())`, which produces the same
`AdminShutdown` → `closed`/`broken` state a pooler idle-timeout produces.

### Repair

| File | Change |
| --- | --- |
| `persistence/durable.py` | `PgConnection.closed` / `.broken` properties — the adapter reports the session's own liveness instead of hiding it |
| `knowledge/db.py` | `_connection_is_dead()`, `_discard_connection()`; `get_connection()` re-validates the cached handle on every call and replaces a dead one; `execute()` retries **the statement** once when the session is lost mid-statement |
| `.github/workflows/knowledge-connection-lifecycle-guard.yml` | executes the new guard, adds `persistence/durable.py` and the guard to both path filters, and runs the job against a live `postgres:17` service so the integration cases execute rather than skip |

Deliberate boundary: the retry covers the **statement** only. A failure while `commit()`
propagates, because the server's outcome for that transaction is unknown and replaying a
write could duplicate it.

### Verification

| Check | Result |
| --- | --- |
| Isolated PostgreSQL 17: kill session, then re-query | returns data; reconnected session is on `knowledge_os` (search path re-established) |
| A Neon PostgreSQL database reachable from this sandbox, read-only: kill session, then `full_graph_export()` | returns a real payload instead of raising |
| `tests/test_knowledge_connection_recovery.py` with `ARKADIA_TEST_POSTGRES_URL` | **10 passed** |
| Same file without a database | **8 passed, 2 skipped** |
| Negative control (repair reverted) | **7 failed** of the same 10 — the guard detects the defect it names |
| Knowledge guard domain (6 files, as executed by the workflow) | **46 passed** locally; CI job log reads `46 passed` against its `postgres:17` service, i.e. the integration cases executed rather than skipped |

**Correction — which database was that?** The sandbox's `DATABASE_URL` is a Neon pooler
(`ep-…-pooler…neon.tech`, database `personal_writer`). It is **not proven** to be the database
the deployment serves: at 22:15 `knowledge_os.notes` held **0** rows there while the deployed
`/api/knowledge/graph/health` reported `total_nodes: 13` at 22:40. Production therefore reads a
different database (or branch). The read-only recovery test above is evidence about *a* Neon
database, not about production's; the production claim rests on the endpoint behaviour below.

### Production is intermittent, and that is the point

| Time (UTC) | `GET /api/knowledge/graph` | `GET /api/knowledge/graph/health` |
| --- | --- | --- |
| ~22:05–22:15 | **500** | `{"overall":"error","error":"the connection is closed"}` |
| ~22:40 | **200** | `{"overall":"warn", "total_nodes": 13, …}` |

Deployed revision `9b8b12a6` did not change between the two probes, so nothing in the code moved.
The worker process restarted and opened a fresh session. That is exactly the signature of this
defect: it disables the store **until the next restart**, and it returns the next time the pooler
closes an idle session. A restart is not a repair; reconnecting is.


---

## 2. Gate 1 — GitHub integration (isolated, live GitHub API)

Exercised through the canonical module `solspire/repository_access.py` and
`solspire/tools_github.py`; no bespoke client was substituted.

| Check | Result |
| --- | --- |
| No connection configured | `no_connection` (explicit reading, no crash, **no** environment-token fallback) |
| Invalid slug | `invalid_slug` |
| Real connection, `Arkadia-Oversoul-Prism/Arkadia` | `verified`, `default_branch = main`, `can_read = true`, `can_write_observed = true` |
| Repository read | `README.md` content returned; tree = **4019** entries |
| Second user with no connection | `no_connection` — the first user's token is not borrowed |

**BLOCKED:** the UI-level GitHub OAuth connection needs an authenticated session with a
stored per-user token. No such connection exists for the acceptance identity, so the
console's "connect GitHub" flow is **NOT TESTED** rather than claimed.

## 3. Gate 2 — Knowledge ingest → persist → retrieve (isolated PostgreSQL 17)

`GEMINI_API_KEY` deliberately unset, to show ingestion does not depend on embeddings.

| Step | Result |
| --- | --- |
| `knowledge.pipeline.ingest(...)` as `qa-gate2-a` | note created, `uuid 662585dc-…` |
| Persistence | row in `knowledge_os.notes`, `chunks = 1`, owner recorded |
| Provenance read | `title`, `uuid`, `user_id`, `note_type` all correct |
| Retrieval | fulltext `1` hit; unified search returns `semantic 1 / fulltext 1 / tag 1` |
| Duplicate ingest of identical content | `{"duplicate": True}`, row count stays `1` (idempotent) |
| Cross-user read as `qa-gate2-b` | `None` |
| Cross-user search as `qa-gate2-b` | `0` |
| Graph export owner / other | `1` node / `0` nodes |
| Schema in use | `knowledge_os` |

## 4. Gate 3 — Conversation persistence and continuity (isolated PostgreSQL 17)

| Check | Result |
| --- | --- |
| `create_thread(...)` for `qa-gate3-a` | thread row with id, uuid, owner |
| Turn ingested via `ingest_conversation(...)` | stored as `notes.note_type='conversation'` bound to `thread_id` and `user_id`, body carries `## Prompt` / `## Response` sections that `_turn_messages()` splits into role messages |
| `list_threads("qa-gate3-b")` | `[]` |
| `get_thread(uuid, user_id="qa-gate3-b")` | `None` |

**NOT TESTED (production):** the `/api/commune/threads*` routes require a Firebase
bearer token and the acceptance identity's ID token is not available in this session.
The routes read the same store, so they inherited D-K1 and were returning 500 in
production; that specific route-level effect is inferred from the shared store, not
observed.

## 5. Gate 4 — Governed coordination (isolated)

| # | Check | Result |
| --- | --- | --- |
| 1 | Mission starts at `INTENT` | yes |
| 2 | Legal path `INTENT → MISSION_CREATED → AUTHORIZED → PLANNED → EXECUTING` | accepted, 4 history entries |
| 3 | Skip `EXECUTING → VERIFYING` | refused (`illegal transition`) |
| 4 | `EXECUTING → SHIPPED` | refused |
| 5 | Agent advancing into `HUMAN_RELEASE_APPROVAL` | refused (`a human phase; an agent may not advance into it`) |
| 6 | `MERGING` without `approved_sha` | refused |
| 7 | `may("agent", merge_execution)` | `False` |
| 8 | `assert_may("agent", production_deployment)` | `AuthorityError` |
| 9 | `may("agent", agent_execution)` at `CONSTITUTIONAL` risk | `False` |
| 10 | Authorized write inside allowlist | written, `files_changed = ['docs/qa/note.md']` |
| 11 | Write with no authorization | `AUTHORIZATION_REQUIRED` |
| 12 | Write with no capability | `CAPABILITY_REQUIRED` |
| 13 | Write outside the authorization's scope | refused (`outside the move's allowlist`) |
| 14 | Write to an authority surface (`api/main.py`) | refused |
| 15 | `ForbiddenMergeAdapter().merge()` | `merge is human-only` |

`CAN ≠ MAY ≠ DID` holds at every step: capability (gate 12) and authorization (gate 11)
are independent refusals, and an authorized write still cannot reach a forbidden path
(gates 13–14).

**NOT TESTED:** mission execution against the live GitHub repository. Every write path is
human-gated by design, and this mission's authority does not extend to executing a
mission against production.

## 6. Gate 5 — Build and test

| Check | Result |
| --- | --- |
| `corepack pnpm install --frozen-lockfile` | exit 0 |
| `corepack pnpm build` | exit 0, `dist/assets/index-ccnbH8gL.js` + `index-DfCML8lz.css` |
| `corepack pnpm test -- --run` | **9 failed / 200 passed / 209 tests / 24 files** — the same 3 files (`ConversationHeader.a11y`, `ProjectWorkspace`, one more) that fail on `main`; no frontend file was changed by this work |
| Knowledge guard domain (6 files) | **46 passed** |
| `tests/test_durable_substrate.py` | 1 failure (`test_leading_comments_are_preserved_for_postgres_ddl`) — **identical with this change stashed**, so pre-existing on `main` `9b8b12a6` |

## 7. Blast radius not repaired here (recorded, not claimed)

* The same dead-session pattern does **not** exist in `solspire/project_db.py`: its
  `connect()` opens a fresh connection per call.
* `kernel/storage/sqlite_*.py` keep per-thread **SQLite** connections; SQLite has no
  server-side idle close, and the existing lifecycle guard covers the closed-handle case.
* Production acceptance of D-K1 requires a deployment. This branch does not deploy, and
  `SHIPPED` is refused by `MissionState.advance()` while `production_verified` is false —
  the substrate's own rule, applied to this mission as well.
