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
