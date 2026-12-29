# Arkadia Master Baseline — G1 → AOS-05

**Recorded:** 2026-12-26T13:40Z (execution environment clock)
**Repository:** `Arkadia-Oversoul-Prism/Arkadia`
**Default branch:** `main`
**Baseline commit:** `07dda4bb85b1f39574244418a93ba43a8c045bce`
**Baseline commit subject:** `docs(programme): establish the canonical Arkadia ecosystem programme register (#810)`
**Working branch:** `feat/arkadia-engineering-maturity-01`

## 1. Environment

| Item | Observed |
| --- | --- |
| UTC clock | 2026-12-26T13:40Z |
| Python | 3.11.15 |
| Node | v20.20.2 |
| pnpm | 10.26.1 (via corepack) |
| PostgreSQL | not provisioned in this sandbox |
| Redis / BullMQ | not provisioned in this sandbox |
| Qdrant / vector store | not provisioned in this sandbox |
| Docker / OCI runtime | **absent** (`which docker podman` → empty) |
| Chromium (Playwright) | present (`chromium-1181`) |

## 2. GitHub authentication

- Mechanism: GitHub MCP integration (installation/PAT-backed), not a local
  `gh` CLI or SSH key. No token value was read, printed or transmitted.
- Repository permissions observed: `admin`, `maintain`, `push`, `pull`, `triage`.
- Local `git push` has no credentials; commits are pushed through the GitHub
  API (see the delivery report for the exact mechanism used).

## 3. Existing implementations identified (extend, do not duplicate)

| Area | Existing implementation | Reused by |
| --- | --- | --- |
| GitHub App identity | `lab/engineering_lab/github_app.py` (`GitHubAppWorker`, `HttpGitHubReader`) | GEO-01 |
| Knowledge ingestion | `knowledge/pipeline.py` (`ingest`, `embed_note_chunks`) | KOR-02 |
| Knowledge DB | `knowledge/db.py` (SQLite/PostgreSQL, `knowledge_os` schema) | KOR-02 |
| Embedding queue | `knowledge/embedding_queue.py` | KOR-02 |
| Sandbox boundary | `lab/engineering_lab/sandbox.py` (`Sandbox`, `SandboxPolicy`) | EXE-04 |
| Container boundary | `solspire/project_execution_boundary.py` (`run_isolated`, `build_container_argv`) | EXE-04 |
| Governed execution | `lab/execution/governed.py` | EXE-04 |
| Arkadia One UI | `apps/arkadia-one/` (React + Vite) | MOB-03 |

## 4. Baseline test state (before any change)

| Suite | Result |
| --- | --- |
| `tests/test_chief_pr_review_capability.py` + `test_phase5_governed_execution.py` + `test_knowledge_os_boundary.py` | 87 passed |
| `apps/arkadia-one` vitest | **9 failed / 200 passed** — `files-activity.test.ts` (missing `files-activity.css`) and `ConversationHeader.a11y.test.tsx` (missing tab order / focus rules) |
| `apps/arkadia-one` `tsc --noEmit` | clean |
| `apps/arkadia-one` `vite build` | green |

The 9 failures were a pre-existing inconsistency on `main`: the tests were
merged without the stylesheet and TSX they assert against. They were repaired
in this programme (commit `85c15d3d`).

## 5. Production deployment revision

Not observable from this sandbox: no deployment metadata endpoint or
credential was available. Recorded as **NOT TESTED**, not assumed.

## 6. Migration registry

No Prisma migration directory exists in this repository. Knowledge OS schema
is materialised from `knowledge/schema.sql` plus additive `_ALTERATIONS` in
`knowledge/db.py`. KOR-02 adds one additive table
(`knowledge_ingestion_jobs`) via `CREATE TABLE IF NOT EXISTS` — no destructive
change, no registry drift introduced.

---

# Re-baseline — Pulse AO-FOUNDATION-01, 2026-12-28

**Recorded:** 2026-12-28T23:57Z (runtime clock; the session header said 2026-12-26T07:54Z and was
stale by ~2.5 days) · **Baseline commit:** `f3c4a438` · **Subject:** `Pulse 31 — exercise the
read-only integration against a running platform (9/9, with negative controls) (#841)`

The 2026-12-26 baseline above is preserved unchanged as history. This section supersedes it as the
current measured state. `main` moved 12 commits in the intervening period (#830–#841), so none of
the earlier SHAs, test counts or capability assumptions are carried forward.

## What changed in the environment (and why it matters)

The earlier pulse recorded **no Docker, no PostgreSQL, no Redis, no Qdrant**, which is why four
gates were `BLOCKED`. This sandbox differs:

| Capability | 2026-12-26 | 2026-12-28 (measured) |
| --- | --- | --- |
| Docker / OCI runtime | absent | **Docker 29.10.2**, daemon started in-sandbox |
| Container image | — | `python@sha256:3ed2b2d6f92e4b4fce1ae0ea0e6759f05799626387ec288962e947565ab7d3dc` (digest-pinned) |
| PostgreSQL | absent | local disposable `postgres:17-alpine` on `127.0.0.1:55432` |
| Playwright Chromium | present (chromium-1181) | Chromium 161.0.8219.4 headless shell |
| Node / npm | 20.20.2 / pnpm | 24.22.3 / npm 12.2.2 |
| Python | 3.11.15 | 3.13.15 |
| Redis / Qdrant | absent | still absent |

**Configured `DATABASE_URL` is a managed Neon instance** (`eu-central-1`, database
`personal_writer`), not a sandbox database. It is not used for any write in this pulse after the
boundary note below; all database evidence uses the disposable local container.

## Boundary incident — recorded, not concealed

Starting `api.main` once with the ambient `DATABASE_URL` ran the startup schema step
(`CREATE TABLE IF NOT EXISTS`, `persistence/durable.py:16`) against that managed instance. The
process was stopped within seconds. No `DROP`/`DELETE`/`TRUNCATE` was issued by any command in this
pulse, and the instance held 69 tables afterwards. **No pre-start snapshot exists**, so the claim is
"additive-only mechanism, no destructive statement executed", not "provably unchanged". A probe
database created earlier in the pulse was dropped and the server confirmed back to its original four
databases. All later runs overrode `DATABASE_URL` to the local container.

## Measured state at `f3c4a438`

| Measurement | Command | Result |
| --- | --- | --- |
| Stage contract suites | `pytest tests/test_geo01_github_observability.py tests/test_exe04_governed_sandbox.py tests/test_aos05_orchestration.py tests/test_isolation.py -q` | **62 passed** |
| Knowledge suites | `pytest tests/test_knowledge_*.py -q` | **229 passed, 4 skipped** |
| Knowledge on real PostgreSQL | `ARKADIA_TEST_POSTGRES_URL=… pytest tests/test_knowledge_postgres_namespace.py tests/test_knowledge_connection_recovery.py -q` | **17 passed** (all 4 skips closed) |
| Container isolation | `python3 scripts/exe04_isolation_evidence.py` | **9/9 PASS** |
| Knowledge lifecycle | `python3 scripts/kor02_lifecycle_evidence.py` | **7/7 PASS** |
| GitHub live read-only | `python3 scripts/geo01_live_readonly_check.py` | **18/18 required PASS**, GET-only, 404/401 controls correct |
| End-to-end offline | `python3 scripts/d9_offline_demonstration.py` | **PASS 14/14** |
| Rendered layout | `python3 render_check_layout.py --require-authenticated` | **PASS 10/10** route × viewport |
| Gate/console regression | `pytest tests/test_ci_gate_trigger_coverage.py tests/test_console_mobile_nav_active_reveal.py` | 218 passed |
| Console CI wiring | `pytest tests/test_prism_console_ci_wiring.py` | 34 passed |

Evidence bundles live in `docs/engineering/evidence/`: `geo01_live.json`,
`exe04_isolation.json`, `kor02_lifecycle.json`, `aos05_d9_offline.json`, `g3_layout_metrics.json`.

## Still not established

* Deployed revision and its latency profile — no Render/Railway/Vercel credential in this sandbox.
* The installation-scoped GitHub App path — no App credentials; `GitHubAppWorker.credential()`
  correctly refuses to borrow a human token, and that refusal was not weakened.
* Redis/BullMQ and vector-store fault injection — neither service was started.
* Physical-device behaviour — Chromium viewport emulation only.
* Firebase authentication — render evidence uses the documented dev-mode test identity seam.

## AO-PERFORMANCE-01 — performance baseline at `f3c4a438` (2026-12-29)

Measured over real HTTP against a disposable local PostgreSQL container with a seeded 2,000-post feed.
Evidence: `docs/engineering/evidence/perf_before.json`, `perf_after.json`, `perf_cold_start.json`.
Harnesses: `scripts/ao_perf_probe.py`, `scripts/ao_perf_cold_start_probe.py`.

The baseline's defining fact is a **cold-start cliff**, not steady-state latency: on a freshly started
server, `/api/knowledge/graph` and `/api/canvas` did not answer within 90 s, while `/api/me`,
`/api/version` and `/api/approvals` answered in under 2 ms. The cause was schema materialisation running
on every new database connection (ACCESS EXCLUSIVE `ALTER TABLE`/`CREATE INDEX`), with read sessions
parked `idle in transaction` holding the locks that queued the rest. After the correction the same cold
routes answer in 93–95 ms and the warm `/api/lab/engineering/overview` drops from 240 ms to 27 ms p50.

This baseline supersedes any earlier performance claim in this document; the earlier sections describe
functional state, not latency, and none of them was measured against a running server.
