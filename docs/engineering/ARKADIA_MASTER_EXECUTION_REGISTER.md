# Arkadia Master Execution Register — G1 → AOS-05

**Programme:** G1 GEO-01 → G2 KOR-02 → G3 MOB-03 → G4 EXE-04 → G5 AOS-05
**Branch:** `feat/arkadia-engineering-maturity-01`
**Baseline:** `07dda4bb` (main, 2026-12-26)
**Status vocabulary:** PASS · FAIL · BLOCKED · NOT TESTED · NOT APPLICABLE

---

## G1 — GEO-01: GitHub Engineering Observability

| Requirement | Existing | Required change | Files | Tests | Result | Status |
| --- | --- | --- | --- | --- | --- | --- |
| Read-only GitHub observation | `GitHubAppWorker`, `HttpGitHubReader` | Add observation service with evidence envelope | `lab/engineering_lab/github_observability.py` | `tests/test_geo01_github_observability.py` | 14 passed | **PASS** |
| Repository metadata | — | `repository_metadata()` | same | `test_repository_metadata_retrieval` | passed | **PASS** |
| PR listing / detail | `read_pull_request` | `list_pull_requests`, `pull_request` | same | `test_pull_request_listing_and_detail` | passed | **PASS** |
| Commits / reviews / checks | partial | `commit`, `pull_request_reviews`, `check_runs`, `check_suites` | same | `test_commit_review_and_check_retrieval` | passed | **PASS** |
| Workflow runs / failed jobs | — | `workflow_runs`, `failed_jobs` (never manufactures a failure) | same | `test_workflow_run_and_failed_job_retrieval`, `test_failed_jobs_never_manufactures_a_failure` | passed | **PASS** |
| 401/403/404/rate-limit handling | partial | classified `Observation.status` | same | `test_error_status_classification`, `test_rate_limit_classification` | passed | **PASS** |
| Missing permission named | — | `missing_permission` field | same | `test_missing_permission_is_named` | passed | **PASS** |
| Project isolation | allowlist | refuse unlisted repository before any call | same | `test_project_isolation_refuses_unlisted_repository` | passed | **PASS** |
| No write operations | — | `FORBIDDEN_METHODS`, GET-only transport | same | `test_no_write_operations_are_possible` | passed | **PASS** |
| Credential redaction | — | `_sanitize` | same | `test_evidence_redacts_credentials` | passed | **PASS** |
| Live read against a real authorized repository | — | — | — | — | no GitHub App installation token in sandbox | **BLOCKED** |

## G2 — KOR-02: Knowledge OS Reliability

| Requirement | Existing | Required change | Files | Tests | Result | Status |
| --- | --- | --- | --- | --- | --- | --- |
| Durable ingestion ledger | `knowledge/pipeline.py` | `knowledge_ingestion_jobs` table + ledger | `knowledge/reliability.py` | `tests/test_kor02_knowledge_reliability.py` | 10 passed | **PASS** |
| Idempotency / duplicate prevention | checksum only | idempotency key + content hash | same | `test_idempotent_reingest_does_not_duplicate` | passed | **PASS** |
| Retry + error classification | — | `classify_error`, `is_transient`, `MAX_ATTEMPTS` | same | `test_transient_failure_is_retryable_not_dead_letter`, `test_repeated_transient_failures_exhaust_attempts_to_dead_letter` | passed | **PASS** |
| Dead-letter routing | — | `DEAD_LETTER` state | same | `test_permanent_failure_routes_to_dead_letter` | passed | **PASS** |
| Manual replay without duplicate | — | `replay_dead_letter` | same | `test_replay_dead_letter_recovers_without_duplicate`, `test_replay_embedding_only_when_note_exists` | passed | **PASS** |
| Re-index state | — | `mark_reindex_pending` | same | `test_reindex_marks_pending_without_touching_note` | passed | **PASS** |
| Queue status | `get_embedding_status` | `queue_status` | same | `test_queue_status_is_read_only_summary` | passed | **PASS** |
| PostgreSQL / Redis / Qdrant live fault injection | — | — | — | — | no PostgreSQL, Redis or Qdrant in sandbox | **BLOCKED** |
| Worker restart recovery (live) | — | — | — | — | no worker runtime in sandbox | **BLOCKED** |

## G3 — MOB-03: Cross-device and Mobile Usability

| Requirement | Existing | Required change | Files | Tests | Result | Status |
| --- | --- | --- | --- | --- | --- | --- |
| No horizontal overflow at 360/390/430/768/1024/1280/1440 | capture harness | verified | — | `verification/capture.py` | 7 viewports, 0 overflow | **PASS** |
| Bottom tab bar / sheet nav | existing | verified | — | capture harness | tabbar visible <1024, hidden ≥1024 | **PASS** |
| 44px+ touch targets | partial | `mobile-touch.css` | `apps/arkadia-one/src/mobile-touch.css` | rendered measurement | 0 controls <44px at 360/390/430 | **PASS** |
| Console errors | — | — | — | capture harness | 0 | **PASS** |
| Files / Activity panels styled | missing CSS | `files-activity.css` | `apps/arkadia-one/src/files-activity.css` | `files-activity.test.ts` | 3 passed | **PASS** |
| Header / pill keyboard focus | missing | tab order, aria, focus ring | `ConversationCanvas.tsx`, `conversation-header.css` | `ConversationHeader.a11y.test.tsx` | 5 passed | **PASS** |
| Physical-device acceptance | — | — | — | — | emulation only | **NOT TESTED** |

## G4 — EXE-04: Governed Execution Sandbox

| Requirement | Existing | Required change | Files | Tests | Result | Status |
| --- | --- | --- | --- | --- | --- | --- |
| Execution manifest | — | `ExecutionManifest` + validation | `lab/execution/governed_sandbox.py` | `tests/test_exe04_governed_sandbox.py` | 12 passed | **PASS** |
| Server-side authorization | `governed.py` | `authorize()` with operation classes | same | `test_consequential_operation_requires_approval`, `test_read_only_inspection_needs_no_approval` | passed | **PASS** |
| Forbidden operations | — | `production_operation` refused | same | `test_production_operation_is_forbidden` | passed | **PASS** |
| Expiry | — | `expires_at` enforced | same | `test_expired_manifest_is_refused` | passed | **PASS** |
| Network policy | `allow_network` | allowlisted required for network ops | same | `test_network_operation_requires_allowlisted_policy` | passed | **PASS** |
| Command allowlist | `SandboxPolicy` | manifest allowlist enforced | same | `test_command_outside_allowlist_is_refused` | passed | **PASS** |
| Audit record | `SandboxEvent` | `ExecutionAudit` with redaction | same | `test_execution_records_audit_with_redacted_output` | passed | **PASS** |
| Fail closed without runner | — | `BLOCKED` status | same | `test_no_runner_fails_closed` | passed | **PASS** |
| Live container isolation (host FS, network, CPU/mem, timeout) | `run_isolated` | — | — | — | **no Docker/OCI runtime in sandbox** | **BLOCKED** |

## G5 — AOS-05: Autonomous Coordination and Engineering Orchestration

| Requirement | Existing | Required change | Files | Tests | Result | Status |
| --- | --- | --- | --- | --- | --- | --- |
| Lifecycle state machine | — | `STATES`, `TRANSITIONS` | `lab/execution/orchestration.py` | `tests/test_aos05_orchestration.py` | 14 passed | **PASS** |
| Every transition recorded | — | `history` | same | `test_every_transition_is_recorded` | passed | **PASS** |
| Illegal transition refused | — | `transition()` guard | same | `test_illegal_transition_is_refused` | passed | **PASS** |
| Authority model | — | `AUTHORITY`, `HUMAN_ONLY` | same | `test_authority_table_covers_consequential_actions` | passed | **PASS** |
| Human approval single-use | — | `Approval.consumed` | same | `test_merge_requires_human_approval_and_is_single_use` | passed | **PASS** |
| Approval bound to action | — | action match | same | `test_approval_for_one_action_cannot_authorize_another` | passed | **PASS** |
| Expired approval refused | — | `expires_at` | same | `test_expired_approval_is_refused` | passed | **PASS** |
| Durable persistence | — | `store` / `loader` | same | `test_durable_persistence_round_trip` | passed | **PASS** |
| Cancellation | — | `cancel()` | same | `test_cancel_is_terminal_and_cannot_be_reused` | passed | **PASS** |
| End-to-end lifecycle | — | full path to `COMPLETED` | same | `test_end_to_end_lifecycle_to_deliverable_preparation` | passed | **PASS** |
| Live end-to-end against a real repository + sandbox | — | — | — | — | depends on G1 live + G4 container | **BLOCKED** |

---

## Summary

| Stage | Status |
| --- | --- |
| G1 GEO-01 | **PASS** (unit/contract) · live read **BLOCKED** |
| G2 KOR-02 | **PASS** (unit/contract) · live infra **BLOCKED** |
| G3 MOB-03 | **PASS** (rendered emulation) · physical device **NOT TESTED** |
| G4 EXE-04 | **PASS** (governance) · container isolation **BLOCKED** |
| G5 AOS-05 | **PASS** (state machine) · live E2E **BLOCKED** |

No stage is claimed complete beyond what its evidence supports.


---

## PR #814 hardening / integration follow-up — 2026-12-26

This section supersedes any implication that the earlier contract results verify the later hardening edits. The tables above record the original implementation's historical contract results only.

| Gate | Current finding | Status |
| --- | --- | --- |
| AOS-05 restart/resume | JSON store/loader round-trip exists and approval consumed state is restored. New scope/expiry/cancellation tests were added, but the persistence adapter is caller-supplied; no durable production adapter or cross-process atomic consume exists. Approval grants now require an injected server-side identity verifier, but the application auth provider is not yet wired to it. | **NOT TESTED** for new edits; durable production semantics **BLOCKED** |
| G4 execution | GovernedExecutionService is policy/orchestration with an injected runner and in-memory audit. It does not enforce CPU, memory, disk, filesystem, network or PID limits itself. solspire.project_execution_boundary constructs a Docker invocation with memory/CPU/PID limits, read-only root, no network and capability drop, but it is a separate boundary and is not wired as the G4 runner. | Governance contracts historical; G4-to-OCI integration **BLOCKED** |
| G1 observation | Service uses GitHubAppWorker credential and allowlist. Tests use an injected recorded transport; actual installation authentication, large-page traversal and live inaccessible/rate-limit behavior are not demonstrated. Shared App permission includes write capability for a separate workflow. | Contract historical; live/least-privilege **BLOCKED** |
| G2 reliability | Ledger is SQLite/PostgreSQL-adapter aware; title/content replay and unique-key first-insert race handling added. Schema upgrade now uses dialect-aware metadata discovery. Retry timing, worker claims, end-to-end lifecycle atomicity and actual worker wiring are not established. | New edits **NOT TESTED**; live PostgreSQL/Redis/Qdrant **BLOCKED** |
| G3 application | Harness now imports the responsive and Files/Activity stylesheets. A base-vs-head frontend comparison workflow has been added; no rendered result from that workflow is available yet. | **NOT TESTED** |
| G5 integrated workflow | No app-level composition test has demonstrated REQUEST through DELIVERABLE with persistent transitions, real services and governed OCI execution. | **BLOCKED** |

### Fresh CI observation

At the last inspection of head 2d1589130b6dd83b54421282c65b84ba0c47a5ee, 9 of 12 PR workflows had succeeded, 2 were still running, and N-ATLAS external beta validation failed. Its Hausa external inference job returned no usable inference; the evidence-bundle job then failed because the Hausa evidence status was FAILED. This is an external N-ATLAS runtime failure, not a test of the G1–G5 hardening changes. The focused PR 814 Hardening Integration workflow was subsequently added and will produce the first direct CI evidence for the new edits.

No production merge, deployment, secret mutation or data mutation is authorized or performed.

---

# Pulse AO-FOUNDATION-01 — 2026-12-28 — closing the live-evidence gates

**Baseline:** `f3c4a438` (main) · **Branch:** `feat/arkadia-one-live-evidence-01`
**Status vocabulary:** PASS · FAIL · BLOCKED · NOT TESTED · NOT APPLICABLE

The 2026-12-26 tables above are preserved as history. They recorded four gates as `BLOCKED` because
the sandbox had no Docker, no PostgreSQL and no Redis. This pulse re-ran those gates where the
capability now exists. Rows below **supersede** the corresponding rows above; everything not listed
here retains its earlier status.

## Gates closed

| Req | Was | Now | Evidence |
| --- | --- | --- | --- |
| G2 — PostgreSQL live | BLOCKED (no PostgreSQL) | **PASS** | `tests/test_knowledge_postgres_namespace.py` + `tests/test_knowledge_connection_recovery.py` → **17 passed** against a disposable `postgres:17-alpine`; the 4 previous skips are closed |
| G2 — ingest → relational → full-text → dedupe → provenance | PASS (contract, SQLite) | **PASS** (real PostgreSQL) | `scripts/kor02_lifecycle_evidence.py` → **7/7**; evidence `evidence/kor02_lifecycle.json` |
| G4 — container isolation (network, host FS, root FS, memory, timeout, cross-workspace) | BLOCKED (no OCI runtime) | **PASS** | `scripts/exe04_isolation_evidence.py` → **9/9** against Docker 29.10.2, image digest-pinned; evidence `evidence/exe04_isolation.json` |
| G5 — end-to-end lifecycle through the production path | BLOCKED (depends on G1 live + G4) | **PASS** (offline, no network, no push) | `scripts/d9_offline_demonstration.py` → **14/14**; evidence `evidence/aos05_d9_offline.json` |
| G3 — rendered layout at the mandated viewports | PASS (7 viewports, different harness) | **PASS** (console harness, 5 viewports incl. 360×800 and 1280×800) | `render_check_layout.py --require-authenticated` → **10/10** route × viewport, 0 failures; evidence `evidence/g3_layout_metrics.json` |
| G1 — live read against an authorised repository | BLOCKED (no App token) | **PARTIAL — reachability PASS, App path still BLOCKED** | `scripts/geo01_live_readonly_check.py` → **18/18 required**, GET-only, 404 and 401 controls correct, a genuinely failed job found (not manufactured); principal recorded as `human_token` |

## Gaps this pulse found and did not paper over

| Req | Finding | Status |
| --- | --- | --- |
| G1-LIVE-APP | The installation-scoped path cannot be exercised: `ARKADIA_PR_REVIEW_APP_ID`, `_INSTALLATION_ID`, `_INSTALLATION_TOKEN`, `_REPOSITORIES`, `GITHUB_APP_ID`, `GITHUB_APP_PRIVATE_KEY` are all unset. `GitHubAppWorker.credential()` refuses `GITHUB_TOKEN` by design; that refusal was **not** weakened to manufacture a green. | **BLOCKED** |
| G3-PHYS | Browser evidence is Chromium headless with viewport emulation and a disposable dev-mode test identity. No physical Android/iOS device was used, and Firebase auth was not exercised. | **NOT TESTED** |
| G2-QUEUE | Redis/BullMQ and the vector store were never started, so retry/backoff/DLQ/replay remain contract-tested only. No fault injection was performed. | **BLOCKED** |
| KOR-02-MIG | No migrations directory and no Prisma schema exist. Schema is applied at startup with additive `CREATE TABLE IF NOT EXISTS`. Drift therefore cannot be reconciled against a versioned registry, because none exists — this is a standing architectural gap, not a task completed. | **BLOCKED** (registry does not exist) |
| OPS-DB | The configured `DATABASE_URL` is a managed Neon instance. One `api.main` start ran additive startup DDL against it before the override was applied; stopped immediately, no destructive statement issued, no pre-start snapshot available to prove invariance. All other runs used a local disposable container. | **FAIL (contained)** — recorded as an open operational risk |
| G3-MATRIX | The console render harness measured only 1440×900, 1024×768 and 390×844, while the mandate requires 360×800 and 1280×800. Both were added to `VIEWPORTS` and measured; no test pinned the old list (34 wiring tests still pass). | **PASS** (gap closed by change) |

## Requirement coverage added in this pulse

| Req | Change | Files | Tests / evidence | Status |
| --- | --- | --- | --- | --- |
| G1-LIVE | Read-only live probe of every endpoint the service parses, with 401/404 negative controls and a GET-only assertion | `scripts/geo01_live_readonly_check.py` | 18/18 required; `evidence/geo01_live.json` | **PASS** (human principal) |
| G4-LIVE | Nine-case isolation harness driving the production `run_isolated`/`build_container_argv` | `scripts/exe04_isolation_evidence.py` | 9/9; `evidence/exe04_isolation.json` | **PASS** |
| G2-LIVE | Lifecycle harness with strict assertions and a remote-host guard | `scripts/kor02_lifecycle_evidence.py` | 7/7; `evidence/kor02_lifecycle.json` | **PASS** |
| G3-MATRIX | Mandated viewports added to the rendered-layout harness | `web/arkadia_console/render_check_layout.py` | 10/10; `evidence/g3_layout_metrics.json` | **PASS** |

## Instrument defects caught during the pulse

Recorded because they are the failure mode this programme exists to prevent — a green that means
nothing:

1. The isolation harness printed `see-evidence` for cases that were about to pass, because the
   verdict was computed after logging. Fixed: verdict computed first, then printed.
2. The first knowledge-lifecycle harness reported **2/6 "passes"** that were vacuous — `None == None`
   on duplicate comparison and a fallback that accepted any search hit. It also used the wrong
   return keys (`note` instead of `note_id`) and `%s` placeholders where the durable layer requires
   `?`. Rewritten with strict assertions; it then reported **FAIL**, which was the truthful answer,
   and only after the harness was correct did it report 7/7.

## Summary after this pulse

| Stage | Status |
| --- | --- |
| G1 GEO-01 | **PASS** (contract + live reachability) · installation-scoped path **BLOCKED** |
| G2 KOR-02 | **PASS** (contract + real PostgreSQL lifecycle) · Redis/vector fault injection **BLOCKED** · migration registry **BLOCKED** |
| G3 MOB-03 | **PASS** (rendered emulation, 5 mandated viewports) · physical device **NOT TESTED** |
| G4 EXE-04 | **PASS** (governance + real container isolation) |
| G5 AOS-05 | **PASS** (state machine + offline end-to-end) · live GitHub publication **BLOCKED** |

No stage is complete: G1, G2, G3 and G5 each retain at least one open gate above, and G9/G10 remain
human.

## Pulse AO-PERFORMANCE-01 — measured route performance and the schema-lock defect (2026-12-29)

**Scope:** performance only. No conversation-experience, project-coordination or module-acceptance work
was started. Base `f3c4a438` (`main`), branch `perf/arkadia-one-schema-lock-and-session-hygiene`.

### Baseline, measured over real HTTP

Stack: `uvicorn api.main:app` against a **disposable local PostgreSQL container** (never the ambient
managed URL), `SOLSPIRE_DATA_DIR` pointing at a seeded feed of **2,000 transmissions / 50 owner
profiles**, rate limits raised for measurement only. Harness: `scripts/ao_perf_probe.py` (warm,
p50/p95 over 15 requests after 2 warm-ups) and `scripts/ao_perf_cold_start_probe.py` (first request
after process start, fresh server per route).

| Route | warm p50 before | warm p50 after | cold (first request) before | after |
| --- | --- | --- | --- | --- |
| `/api/knowledge/graph` | 29.1 ms | 27.8 ms | **90 s timeout** | 95 ms |
| `/api/canvas` | 38.5 ms | 36.4 ms | **90 s timeout** | 93 ms |
| `/api/lab/engineering/overview` | 240.2 ms (p95 572) | 27.2 ms (p95 29) | 37 ms | 62 ms |
| `/api/transmissions?limit=50` | 67.8 ms | 64.2 ms | 101 ms | 304 ms |
| `/api/me`, `/api/version`, `/api/approvals` | < 1 ms | < 1 ms | < 5 ms | < 5 ms |

Payload sizes are unchanged by this pulse (the correction changes when work happens, not what is
returned): `/api/transmissions?limit=50` 28.7 KB, `/api/knowledge/graph` 40.5 KB,
`/api/lab/engineering/overview` 5.9 KB.

### Root cause

`knowledge/db.py::_postgres_connection` **materialised the entire schema on every new connection** —
`CREATE TABLE`, `ALTER TABLE … ADD COLUMN`, `CREATE INDEX`. The alterations need ACCESS EXCLUSIVE
locks, so the API threadpool, the embedding queue and the enrichment pass queued behind one another:

```
$ psql -c "select state, wait_event, left(query,60) from pg_stat_activity where datname='perf'"
active | Lock | ALTER TABLE threads ADD COLUMN IF NOT EXISTS user_id TEXT
active | Lock | CREATE INDEX IF NOT EXISTS idx_threads_user ON threads(user_id)
active | Lock | CREATE INDEX IF NOT EXISTS idx_threads_user ON threads(user_id)   (× 8 more)
```

A second, coupled defect kept the queue alive: `execute()` committed only DML, so every read left the
session **`idle in transaction`** holding ACCESS SHARE locks — which is also why the repository's own
PostgreSQL integration test hung for 900 s instead of finishing in 0.3 s.

### Correction

1. Schema materialisation runs **once per process per database**, guarded by a module lock and, across
   processes, by `pg_advisory_lock`. `SET search_path` still runs on every connection and is committed
   immediately, because `SET` is transactional and a later rollback would otherwise revert it.
2. PostgreSQL connections use **`autocommit=True`**, so no session is ever left in a transaction.
   Commit-per-statement was measured first and rejected: it cost +19 ms p50 on `/api/knowledge/graph`
   (extra round-trip per statement) for the same lock release. ROLLBACK-based closing was also
   measured and rejected — it reverted `search_path` and returned 500s until the `SET` was committed.

### Tests

| Command | Result |
| --- | --- |
| `pytest tests/ -k "knowledge or durable or commune or canvas"` | **425 passed, 6 skipped** |
| `ARKADIA_TEST_POSTGRES_URL=… pytest tests/test_knowledge_postgres_namespace.py` | **12 passed** (was: hung 900 s) |

New regression coverage in `tests/test_knowledge_postgres_namespace.py`: DDL runs once per database;
a different database is materialised separately; the advisory lock brackets the DDL; a read leaves the
session `idle` (integration, real server) and `in_transaction is False` (SQLite).

**Negative controls, both verified by running them:** disabling the materialisation guard reddens
`test_schema_ddl_runs_once_per_database_and_not_on_every_connection`; restoring the pre-fix
commit-only-DML shape reddens `test_a_read_leaves_the_session_idle_and_still_resolves_its_schema` with
`assert 'idle in transaction' == 'idle'`.

### Remaining performance blockers (measured, not fixed)

1. **`/api/transmissions` is O(total posts), not O(page). — CLOSED in AO-PERFORMANCE-02 (below).**
   `list_transmissions` hydrated *every* post
   (one profile-store file read each) and then slices to `limit`: `limit=10` costs the same 62–70 ms as
   `limit=50` at 2,000 posts. It grows without bound as the feed accumulates. Fix is bounded
   (slice first, then hydrate; memoise profile reads per request) and is the recommended next pulse.
2. **`/api/codex/categories` returns 404** — a console call site points at a route that does not exist.
3. **No response compression.** No `GZipMiddleware` is mounted; the 40 KB graph and 28 KB feed are sent
   uncompressed. Not measured as a client-side win yet, so not changed.
4. **Cold start still pays ~90–300 ms** on DB-backed routes (connection + first query). Acceptable, but
   unmeasured against a real network.

---

## Pulse AO-PERFORMANCE-02 — page-bounded hydration on the public feed (2026-12-29)

**Bounded move:** close blocker 1 from the previous section — `GET /api/transmissions` hydrated every
post in the feed (one profile-store file read each) before slicing to the requested page.

**Defect, as measured.** `list_transmissions` ran `[_hydrate_post(p) for p in _load()]` and sliced
afterwards. `_hydrate_post` → `_profile_identity(owner)` → `load_user_profile_store(uid)`, i.e. one
`os.path.isfile` + `open` per post, repeated for posts sharing an owner. At 2 000 posts / 50 owners:

| page requested | profile reads before | profile reads after | feed posts parsed (both) |
|---|---|---|---|
| `limit=10` | **2 000** | **10** | 2 000 |
| `limit=50` | **2 000** | **50** (50 distinct owners on that page) | 2 000 |
| `limit=10&offset=1900` | **2 000** | **10** | 2 000 |

Evidence: `docs/engineering/evidence/perf_transmissions_work_{before,after}.json`
(`scripts/ao_perf_transmissions_work.py` counts real loader calls in-process; no mocks).

**Implementation.** Sort before hydrating, slice to the page, then hydrate only that page with a
per-request `uid → identity` cache (`_profile_identity(uid, cache)`, `_hydrate_post(post, cache)`).
`_author_block` (create/edit) keeps its uncached call, so a write still sees the current profile.

**Equivalence proof, not just speed.** Response bodies for nine page shapes — `limit` 0/1/10/50/100/500,
`offset` 0/1900/1950/1999/5000 — were dumped under the pre-fix and post-fix code and diffed:
**identical** (`diff` empty; clamping `limit=0 → 1`, `limit=500 → 100`, offset beyond end → empty page,
`total` unchanged at 2 000).

**HTTP, isolated (40 sequential requests, same seeded feed, 3 runs):**

| route | before | after |
|---|---|---|
| `/api/transmissions?limit=50` | p50 **72.8 ms**, p95 116.0 | p50 **9.8–10.0 ms**, p95 12.3–20.5 |
| `/api/transmissions?limit=10` | p50 71.3 ms | p50 8.6 ms |
| `/api/transmissions?limit=10&offset=1900` | p50 72.7 ms | p50 9.6 ms |

Run-to-run spread on the unchanged fixed build was p50 9.8/9.9/10.0 ms with occasional single-request
spikes to 50–64 ms; those spikes are sandbox CPU, not a systematic tail, and the work counters above
are the noise-free evidence. Payload bytes are unchanged (28 749 / 5 709), so no client-visible change
beyond latency.

**Tests.** New `tests/test_transmissions_pagination_hydration.py` (7 tests): a page reads only the
distinct owners on it; a repeated owner is read once; order/total/offsets preserved; clamping; only
public identity fields projected (a stored `bio`/`email` never reaches the response); a post whose owner
has no profile keeps its stored author and is still looked up once; the public feed stays readable
without authentication. **Negative control run:** reverting `api/transmissions.py` reddens exactly the
two hydration tests (200 reads for 4 owners; 40 reads for 1 owner) and leaves the five equivalence
tests green, which is the intended split. Wider suites: **621 passed, 1 skipped**
(`-k "transmission or novanet or prism"`).

**Other high-volume routes inspected for the same pattern.** `knowledge/vault.list_notes` and
`knowledge/timeline.query` paginate in SQL (`LIMIT ? OFFSET ?`) — no defect. `api/social.py` and
`api/nodes.py` sort an in-memory directory listing and slice (O(users) in memory, no per-row file read).
`api/echofeild.py` bounds each thread to `_MESSAGES_PER_THREAD` and the union to `_MESSAGES_TOTAL`, but
still reads whole thread files. `api/oracle_spine.py` slices a list it has just built. None repeats the
per-row I/O-outside-the-page defect; `transmissions` was the outlier.

**Remaining, measured, not fixed.** The feed file is still parsed whole on every request: 6.4 ms p50
(933 KB, 2 000 posts; `gc.disable()` changes it by <0.3 ms, so allocation churn is not the cost). A
parse cache is *not* a safe drop-in: `_load()`'s result is mutated by callers (`_hydrate_post` rewrites
`author`, create inserts at index 0, delete filters and re-saves), so a shared cached list would need a
deep copy per request — costing about what the parse costs. The real fix is a store change (page the
feed in SQL alongside the knowledge store, or keep an append-only index), which is a design decision,
not a bounded perf patch. Recommend that as the next perf pulse.

**Gates.** Closed: G2 (functionality), G4 (unit + equivalence + negative control), G5 (**16/16 checks
green on `d99fff56`**, PR #847 — including `test`, `console-contract`, `architecture-budget`,
`production-read-only-probe`). Open: G9 human acceptance, G10 commissioning. No merge, no deploy, no production data
touched; all measurement on a disposable seeded data directory with no `DATABASE_URL`.

---

## Programme state — reconstructed at pulse AO-PERFORMANCE-02 (2026-12-29)

Verified against GitHub, not against a previous checkpoint's claims.

| Repository | `main` | Merged since the previous pulse | Open |
|---|---|---|---|
| `Arkadia` | `9f34f934` | **#845** (Knowledge schema-lock perf, `9f34f934`), **#844** (farm adapter manifest, `4819e933`) | **#846** pulse-34 farm live proof — **CONFLICTING**, draft, not rebased; **#847** this pulse (draft, 16/16 green) |
| `church-media-os` | pushed 2026-12-28T18:31Z | none observed | **#19** composition (MERGEABLE, draft) plus #12–#18, all draft |
| `rhema-farm-os` | pushed 2026-12-29T02:13Z | none observed | **#13** read-only Arkadia adapter, **#12** acceptance suite, #11, #7 — all MERGEABLE, all draft |

Notes for the next pulse:

- Every open PR in all three repositories is a **draft**, and none carries a review. Merge authority is
  human; nothing in this programme is accepted or commissioned.
- #846 conflicts with `main` after #845/#844 merged. It needs a rebase before its CI can run at all —
  GitHub does not execute `pull_request` workflows while the merge ref cannot be built, so
  "no checks reported" on a conflicting PR is not evidence about the branch.
- Media OS #19 is a composition of #12–#18; its dependency chain is the next P4 move, not this pulse.
- No deployment state was inspected beyond the `production-read-only-probe` check, which passes on the
  submitted commit and does not mutate production.

---

## Pulse AO-EXEC-AUTH-01 — mutation surface inventory and execution-authority proof (2026-12-29)

**Bounded move:** the cryptographic execution-authority programme, phases 1–3 as specified: inventory
every mutation boundary, write the protocol specification, and prove one vertical slice with adversarial
tests. Discovery and specification first; no production behaviour changed.

**Prior art, stated accurately.** Three signing mechanisms already exist and none of them is a
per-operation execution authority:

1. `executive_office/broker.py` issues **Ed25519 JWT machine tokens** (`kid eo-broker-ed25519-1`);
   `executive_office/tokens.py::verify_machine_token` verifies them and then re-reads the live delegation
   record (ACTIVE, unexpired, unrevoked, same credential epoch, bound policy digest). This is the
   strongest existing control, and it is a **token**: it authorizes a *principal* for a window, not one
   operation on one resource once. `api/executive_routes.py::_is_machine_token` classifies tokens with
   `verify_signature: False` — safe, because the only consequence of a positive classification is a 403
   in `require_founder_human`, but it is a classifier, not an authority check.
2. `runtime_worker/protocol.py` — HMAC-SHA256 envelope with a durable SQLite nonce table: symmetric, so
   any verifier can mint, and it binds a transport request rather than a decision.
3. `weaver/execution_authorization.py` over `ew_authorizations` + `ew_authorization_revocations` — a
   human-authorization **row** with scope, expiry and durable revocation, checked at dispatch. Correct,
   but its provenance is whatever process wrote the row.

What did not exist is the thing this programme specifies: an asymmetric, per-operation, single-use,
tenant- and environment-bound authority that a third party can verify without the ability to forge. The
new protocol extends the spine above (it reuses the broker's Ed25519 key material as a natural signer and
the delegation re-read as its delegation checker); it does not replace it and it does not claim its
protection.

### Findings (evidence, not assertion)

Generated by `scripts/ao_mutation_surface_inventory.py` and `scripts/ao_mutation_auth_probe.py`; raw
records in `docs/engineering/evidence/mutation_surface_inventory.{json,md}` and `mutation_auth_probe.json`.

- **110** state-changing HTTP routes; **41** contain no auth guard token in the handler.
- **F-1 (Critical): three unauthenticated writes succeeded** against a disposable app with no
  credentials — `POST /api/provider-keys` (stored a provider key), `DELETE /api/provider-keys/openai`,
  `POST /api/tts/keys`. Control `POST /api/goals` returned **401**, so the probe distinguishes guarded
  from unguarded routes. These routes mutate the model-provider credentials the system itself uses.
- **F-2 (High):** `api/auth.py::get_current_user` does **not verify JWT signatures in dev mode**; if a
  deployment lacks Firebase credentials, any hand-made token authenticates as any user, including
  sovereign `access_level >= 3`.
- **F-3 (High):** no global auth middleware exists (`api/main.py` mounts CORS and rate limiting only).
- **F-4/F-5/F-6 (Medium/Info):** no per-operation binding or replay prevention on HTTP mutations;
  background tasks, scripts and the DB gateway mutate with ambient credentials and leave no
  authorization record; the worker HMAC envelope is sound for its single peer but expresses no
  public-key authority and binds no operation/resource/tenant/environment.

F-1 is **not fixed in this pulse** — changing live authorization behaviour needs the console's call
sites checked, and it is a separate bounded move. It is the recommended immediate hotfix.

### What was built

| Artefact | Purpose |
|---|---|
| `docs/engineering/security/ARKADIA_MUTATION_SURFACE_INVENTORY.md` | Phase 1: six boundary classes with mechanism, caller identity, enforcement location and bypasses |
| `docs/engineering/security/ARKADIA_EXECUTION_AUTHORITY_SPEC.md` | Phase 2: AO1-EXEC-AUTH-v1 envelope, canonicalisation, binding, expiry+nonce, atomic consumption, rotation/revocation, idempotency, audit, coverage |
| `docs/engineering/security/ARKADIA_EXECUTION_AUTHORITY_THREAT_MODEL.md` | Phase 3a: adversaries, trust boundaries, STRIDE, failure modes, 25-case adversarial plan |
| `execution_authority/` | Ed25519 envelope, key registry, SQLite consumption store, hash-chained audit, gate |
| `api/execution_authority.py` | HTTP binding, modes `off` (default) / `observe` / `enforce` |
| `api/key_routes.py` | One wired boundary: provider-key write / delete / quota-reset |
| `tests/test_execution_authority.py` | 32 tests: 25-case adversarial suite + 5 HTTP-level cases + delegation and crash-window cases |
| `scripts/ao_execution_authority_coverage.py` | Coverage as a number and a CI gate |

### Evidence

- Tests: **32 passed**. Negative controls run: disabling signature verification reddens exactly the
  three signature tests; replacing the `PRIMARY KEY` insert with `INSERT OR REPLACE` reddens exactly the
  two replay tests.
- Demo (`scripts/ao_execution_authority_demo.py`, evidence `execution_authority_demo.json`): 14 attacks
  refused with the expected code (`BAD_SIGNATURE` ×3, `BODY_MISMATCH`, `OPERATION_MISMATCH`,
  `RESOURCE_MISMATCH`, `TENANT_MISMATCH`, `ENVIRONMENT_MISMATCH`, `EXPIRED`, `LIFETIME_TOO_LONG`,
  `NOT_YET_VALID`, `REPLAY`, `ENVELOPE_REQUIRED`, `KEY_REVOKED`), 2 accepted, audit chain verified
  (16 records).
- Regression: `pytest -k "key or provider or openapi or security or execution_authority"` → **278 passed,
  2 skipped**; one pre-existing collection error in `tests/test_autonomy.py`
  (`load_autonomy_config` missing from `weaver.autonomy`), untouched by this branch.
- Coverage: **3 of 110 mutation routes** gated (**2.7%**). The gate is `off` by default, so live
  behaviour is unchanged until an operator sets a mode.

### Gates

Closed: G1 (architecture: extends the existing spine, no second authority framework), G2 (functionality
exists and runs), G3 for the one wired boundary (authorization verified by tests, fail-closed paths
proven), G4 (adversarial + regression), G8 for the specification and threat model.
G5 **closed on `2b7be634`**: all **17** checks pass (secret scan, `test`, `validate`,
`console-contract`, `architecture-budget`, `boot-syntax`, `http-error-contract`, `posture-currency`,
`provider-forensics`, `production-read-only-probe`, `security-metadata`, `stellar-contract`,
`native-arkadia-golden-workflow`, the two beta-language jobs, `bundle-beta-evidence`,
`root-doc-deployment-host`). Two CI failures were diagnosed and fixed rather than rerun: the CP10
allowlist rejected the new `execution_authority/` top-level surface (added with justification), and
gitleaks flagged a test parameter named `key` plus high-entropy placeholder literals (`generic-api-key`
false positive) — renamed to `signer` and replaced with zero-entropy placeholders. The secret scan now
passes.
**Merged as `769242cb`** on 2026-12-29T03:59:30Z (PR #849), on top of `2b7be634`. The merge is the
owner's acceptance of the *code landing*; it is **not** authorization to switch any operation to
`enforce`, to deploy, or to commission the control. Those remain open and require explicit instruction.
Open: G6 (no real product adapter involved), G9 for operational acceptance, G10 commissioning.
**Not claimed:** system-wide protection. 107 of 110 boundaries remain ungated, and the honest number is
in `execution_authority_coverage.json`.

**Next pulse:** fix F-1 (authenticate the provider-key and TTS-key routes) as a standalone hotfix with
its own acceptance test, then extend coverage to the knowledge write paths.

---

## Pulse AO-EXEC-AUTH-02 — F-1 remediated: every credential write now needs an identity (2026-12-29)

**Bounded move:** the "Next pulse" line of `AO-EXEC-AUTH-01` — fix F-1 as a standalone change with
its own acceptance test. Detail and full evidence: `docs/programme/pulses/PULSE-36.md`.

**F-1 re-measured, and it was larger than three routes.** `#849` recorded three unauthenticated
credential writes. Measured against the whole credential surface of `api/key_routes.py` there are
**12** mutating operations, in two shapes: nine with no guard at all, and three where the *optional*
auth dependency's `if not user_id:` branch wrote the **process-global** Gemini store. Seven of the
twelve returned 404 anonymously — the handler ran and only the identifier lookup failed, which is the
same defect once an identifier exists.

**Repair.** Authorization now follows store ownership, as FastAPI dependencies so
`api/openapi_security` classifies them from `route.dependant`:
process-global stores (`key_manager`, `key_pool`, `provider_key_store`, `tts_key_manager`) →
`require_sovereign`; the per-user store (`user_key_store`) → `require_auth`, with the anonymous
fallthrough removed rather than left unreachable. Fixture diff: 12 reclassifications, **no operation
added or removed** (389 → 389).

**Evidence.** `tests/test_credential_route_authorization.py` — 24 nodes, including a norm derived
from the live route table ("no mutating operation on a `keys` path may serve an anonymous caller")
and a negative control that feeds it both pre-repair shapes. Live negative control: restoring the old
guards on two routes reddens 6 of 24; file restored to `sha256 45be6ad9…`. Same probe before/after:
`unauthenticated_mutations_accepted` `3 → 0`, with the authenticated control still 401. Full suite:
12-node failing set identical to `main` `769242cb` (`comm -3` empty).

**Gates.** G3 closed for the credential-*write* surface. **Not claimed:** system-wide protection.
`execution_authority` still gates 3 of 110 routes (2.7%) — this pulse added an identity guard, not
envelope coverage, and the coverage number is unchanged. **Opened and recorded, not repaired:** F-1b
(anonymous credential *reads* still disclose masked prefixes) and F-2 (dev-mode JWT signatures are not
verified, which caps the new guards' production strength). No merge, deployment, production data,
credential rotation or acceptance.

**Next pulse:** F-1b is the smallest remaining credential-surface defect and is a two-dependency
change on four read operations; the alternative is extending `execution_authority` envelope coverage
to the knowledge write paths, which is larger and needs an operator decision on key distribution.
Prefer F-1b unless an entitlement decision on member-visible credential metadata is available.
