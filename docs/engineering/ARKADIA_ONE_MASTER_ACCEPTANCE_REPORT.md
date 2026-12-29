# Arkadia One Master Acceptance Report — G1 → AOS-05

**Date:** 2026-12-26
**Branch:** `feat/arkadia-engineering-maturity-01`
**Baseline:** `main` @ `07dda4bb85b1f39574244418a93ba43a8c045bce`
**Release authority:** human-controlled. No merge, no production deployment.

---

## 1. Repository baseline

| Item | Value |
| --- | --- |
| Remote | `https://github.com/Arkadia-Oversoul-Prism/Arkadia` |
| Default branch | `main` |
| Baseline commit | `07dda4bb85b1f39574244418a93ba43a8c045bce` |
| Production deployment revision | **NOT TESTED** — no deployment metadata available in sandbox |

## 2. Stage outcomes

| Stage | Outcome | Evidence |
| --- | --- | --- |
| G1 GEO-01 | **PASS** (contract) / live **BLOCKED** | 14 tests, `tests/test_geo01_github_observability.py` |
| G2 KOR-02 | **PASS** (contract) / live infra **BLOCKED** | 10 tests, `tests/test_kor02_knowledge_reliability.py` |
| G3 MOB-03 | **PASS** (rendered emulation) / physical **NOT TESTED** | 7 viewports, 0 overflow, 0 console errors, 0 controls <44px |
| G4 EXE-04 | **PASS** (governance) / container isolation **BLOCKED** | 12 tests, `tests/test_exe04_governed_sandbox.py` |
| G5 AOS-05 | **PASS** (state machine) / live E2E **BLOCKED** | 14 tests, `tests/test_aos05_orchestration.py` |

## 3. Automated test results

| Suite | Result |
| --- | --- |
| `tests/test_geo01_github_observability.py` | 14 passed |
| `tests/test_kor02_knowledge_reliability.py` | 10 passed |
| `tests/test_exe04_governed_sandbox.py` | 12 passed |
| `tests/test_aos05_orchestration.py` | 14 passed |
| `tests/test_chief_pr_review_capability.py` + `test_phase5_governed_execution.py` + `test_knowledge_os_boundary.py` | 87 passed (regression) |
| `apps/arkadia-one` vitest | 207 passed / 5 failed (pre-existing `ProjectWorkspace.test.tsx`, fails on clean `main` too) |
| `apps/arkadia-one` `tsc --noEmit` | clean |
| `apps/arkadia-one` `vite build` | green |

## 4. Mobile rendering evidence

`apps/arkadia-one/verification/capture.py` against the real harness at
360×800, 390×844, 430×932, 768×1024, 1024×768, 1280×800, 1440×900:
0 horizontal overflow, 0 console errors, bottom tab bar visible below 1024,
rail + inspector visible at ≥1024, 0 interactive controls under 44px on touch
viewports. This is **emulation**, not physical-device acceptance.

## 5. Knowledge OS recovery evidence

Idempotent re-ingest, transient retry, permanent dead-letter, manual replay
without duplicate, embedding-only replay, re-index state — all exercised
against an isolated SQLite database. Live PostgreSQL/Redis/Qdrant fault
injection is **BLOCKED** (not provisioned).

## 6. GitHub observability evidence

All read capabilities exercised through an injected recorded transport:
metadata, PR list/detail, commits, reviews, review comments, check runs, check
suites, workflow runs, failed jobs, deployments, releases; 401/403/404/rate
limit classification; missing-permission naming; project isolation; no write
verbs; credential redaction. Live read against a real repository is
**BLOCKED** (no GitHub App installation token in sandbox).

## 7. Sandbox security evidence

Manifest validation, operation-class authorization, forbidden production
operation, expiry, network policy, command allowlist, audit with redaction,
fail-closed without runner. **Container isolation (host FS, network, CPU/mem,
timeout) is BLOCKED** — no Docker/OCI runtime in this sandbox. No claim of
strong isolation is made from a mocked executor.

## 8. End-to-end orchestration evidence

Full lifecycle from `REQUEST_RECEIVED` to `COMPLETED` with plan, approval,
evidence, and a fresh human approval still required for merge. Live E2E
against a real repository and sandbox is **BLOCKED** (depends on G1 live and
G4 container).

## 9. Outstanding defects

- `apps/arkadia-one/src/components/project/ProjectWorkspace.test.tsx` — 5
  tests fail on clean `main` (`useProjectContext must be used within
  ProjectProvider`). Pre-existing, not introduced here, not fixed here.

## 10. Outstanding permission blockers

| Blocker | Needed to resolve |
| --- | --- |
| No GitHub App installation token | provision `ARKADIA_PR_REVIEW_INSTALLATION_TOKEN` + app binding |
| No Docker/OCI runtime | provision a container runtime for live isolation tests |
| No PostgreSQL / Redis / Qdrant | provision isolated test instances for live KOR-02 fault injection |
| No deployment metadata | provide deployment revision endpoint/credential |

## 11. Rollback

All changes are additive on a feature branch. Rollback is `git revert` of the
branch commits; no migration is destructive and no production data was
touched.

## 12. Production release recommendation

**Do not deploy.** The programme is implemented and contract-tested, but the
live-infrastructure acceptance gates (G1 live read, G2 live fault injection,
G4 container isolation, G5 live E2E) are BLOCKED. Human review and the
provisioning of those dependencies are required before any release decision.


---

## 13. PR #814 hardening follow-up — evidence boundary (2026-12-26)

The earlier suite counts and rendered emulation results in this report are historical evidence for the original implementation. They do not verify the subsequent hardening commits.

### Current status

| Gate | Current status | Evidence boundary |
| --- | --- | --- |
| AOS-05 | **NOT TESTED** (new changes) / **BLOCKED** (production-grade persistence) | Approval restoration and scope checks were added with regression tests. The store/loader are injected callbacks, not a provisioned durable adapter. Process-local locking does not prevent cross-process races. Approval grants now fail closed without an injected server-side identity verifier; wiring the actual application authentication provider into that verifier remains BLOCKED. |
| G4 | **BLOCKED** (OCI integration) | GovernedExecutionService is an injected-runner policy layer with in-memory audit. Resource limits are manifest fields, not enforced there. A separate SolSpire Docker boundary exists, but no adapter connects it to G4. |
| G1 | **BLOCKED** (live auth and least privilege) | Unit tests use a recorded transport. No live installation token was used. The shared GitHub App permission grant includes pull-request write for separate review publishing. |
| G2 | **NOT TESTED** (new changes) / **BLOCKED** (live infrastructure) | SQLite ledger tests are not PostgreSQL acceptance. Dialect-aware metadata migration was added; retry scheduling/worker claims and vector recovery through a running worker remain unproven. |
| G3 | **NOT TESTED** (new harness correction) | CSS imports were corrected. No fresh rendered capture or physical-device run has been performed for the updated harness. |
| G5 | **BLOCKED** | No end-to-end test has yet connected the actual application, GitHub observation, Knowledge OS, OCI execution, durable evidence and review. |

### Current CI observation

At head 2d1589130b6dd83b54421282c65b84ba0c47a5ee, 9/12 PR workflows completed successfully, 2 were in progress, and the N-ATLAS external beta workflow failed because the external Hausa inference runtime returned no usable response; its evidence bundler consequently rejected the failed evidence. That failure is unrelated to the G1–G5 changes.

A focused workflow, .github/workflows/pr814-hardening-integration.yml, has now been added to run the four Python contract suites and compare the complete frontend test failure identities against the actual PR base revision, including TypeScript and production build checks. Its result is pending. No test result is claimed from its definition alone.

**Release decision: HOLD.** Keep PR #814 draft. Do not merge or deploy. No production data, secrets or deployment state has been changed.

---

# Pulse AO-FOUNDATION-01 — acceptance report, 2026-12-28

**Branch:** `feat/arkadia-one-live-evidence-01` · **Base:** `main` @ `f3c4a438` · **Merge authority:**
human. Nothing merged, deployed, or commissioned by this pulse.

## 1. Repository baseline

| Item | Value |
| --- | --- |
| Remote / default branch | `https://github.com/Arkadia-Oversoul-Prism/Arkadia` · `main` |
| Baseline commit | `f3c4a438200af4e8d86689666119e16d7fa615df` (2026-12-28 23:14:40 +0100) |
| Working tree at start | clean |
| Clock | runtime 2026-12-28T23:57Z; the session header (2026-12-26T07:54Z) was stale and is not used |

## 2. Production revision observed

**NOT TESTED.** No Render/Railway/Vercel credential exists in this sandbox, so the deployed revision
was not read. The repository's own `Deployed revision is the pushed revision` check is a repository
assertion, not independent proof. The founder-reported Render free-plan cold start is consistent with
the repository but was not measured here.

## 3. Stage outcomes

| Stage | Outcome | Evidence |
| --- | --- | --- |
| G1 GEO-01 | **PASS** contract + **live read reachability PASS** (human principal) · installation-scoped path **BLOCKED** | 62 stage tests; `evidence/geo01_live.json` 18/18 |
| G2 KOR-02 | **PASS** contract + **real PostgreSQL lifecycle PASS** · Redis/vector fault injection **BLOCKED** · migration registry **BLOCKED** | 229 + 17 tests; `evidence/kor02_lifecycle.json` 7/7 |
| G3 MOB-03 | **PASS** rendered emulation at the 5 mandated viewports · physical device **NOT TESTED** | `evidence/g3_layout_metrics.json` 10/10 |
| G4 EXE-04 | **PASS** governance + **real container isolation PASS** | 62 stage tests; `evidence/exe04_isolation.json` 9/9 |
| G5 AOS-05 | **PASS** state machine + **offline end-to-end PASS** · live GitHub publication **BLOCKED** | `evidence/aos05_d9_offline.json` 14/14 |

## 4. Pull requests

One PR for this pulse: `feat/arkadia-one-live-evidence-01` → `main`. Contents: three evidence
harnesses, the viewport extension, five evidence bundles, and the three document updates. No
application behaviour changed except the render harness's viewport list.

## 5. Commit SHAs

The branch head SHA is recorded in the PR and in the pulse report; the base is `f3c4a438`.

## 6. Migration status and reconciliation

No migrations directory and no Prisma schema exist in this repository. Schema is materialised at
startup with additive `CREATE TABLE IF NOT EXISTS` (`persistence/durable.py:16`,
`knowledge/db.py:36`). There is therefore **no registry to reconcile against**, which is a standing
architectural gap rather than a completed task. No destructive migration was written or run. Schema
was exercised only against a disposable local PostgreSQL container.

## 7. Automated test results

| Suite | Result |
| --- | --- |
| GEO-01 / EXE-04 / AOS-05 / isolation | 62 passed |
| Knowledge (SQLite in-process) | 229 passed, 4 skipped |
| Knowledge (real PostgreSQL) | 17 passed — all 4 skips closed |
| Gate trigger coverage + console mobile nav | 218 passed |
| Console CI wiring (reads the modified harness) | 34 passed |

## 8. Sandbox security test results

Nine cases against Docker 29.10.2 with image
`python@sha256:3ed2b2d6f92e4b4fce1ae0ea0e6759f05799626387ec288962e947565ab7d3dc`, all PASS:

| Case | Observed |
| --- | --- |
| Real test command | `python -m unittest` → rc 0, "Ran 2 tests" |
| Failing test | rc 1 (failure is not masked) |
| Network egress | `NETWORK_BLOCKED` (`--network=none`) |
| Host filesystem | `HOST_PATH_UNREADABLE` (only the workspace is mounted) |
| Root filesystem | `ROOTFS_READ_ONLY` |
| Memory limit | rc 137 (killed at `--memory 512m`) |
| Timeout | `BoundaryError`, no residual container |
| Cross-workspace | `OTHER_WORKSPACE_UNREADABLE` |
| Workspace visibility | marker file readable inside the container only |

Caveat stated plainly: the harness drives `run_isolated`/`build_container_argv` — the functions
`Sandbox.run(containerized=True)` delegates to — not a live `Sandbox` object wired into the API.

## 9. Mobile rendering evidence

Chromium 161 headless, real DOM measurement, disposable dev-mode test identity, routes `/workspace`
and `/arkana` at 1440×900, 1280×800, 1024×768, 390×844 and 360×800: **10/10 pass, zero horizontal
overflow, workspace mounted, auth threshold absent**. This is **emulation**, not physical-device
acceptance, and Firebase authentication was not exercised.

## 10. Knowledge OS recovery evidence

Real PostgreSQL: ingest → capture persisted → relational read by id → full-text hit → identical
re-ingest produces exactly one row for the checksum → provenance retains canonical origin → distinct
content gets a distinct record (7/7). Connection-loss recovery is covered by
`tests/test_knowledge_connection_recovery.py` (passing against the same real server). Queue
retry/backoff/dead-letter/replay remain contract-tested only: Redis was never started.

## 11. GitHub observability evidence

18/18 required live checks with GET-only traffic: repository metadata and contents, PR list/detail,
PR commits, files, reviews, review comments, commit detail, statuses, check runs, check suites,
workflow runs, run jobs, failed-job diagnostics (a genuine failed job was found — none was
manufactured), deployments, releases; 404 for an unknown repository and 401 for an invalid token.
Authentication context recorded as `human_token`; the installation-scoped path is **BLOCKED** for
want of App credentials.

## 12. End-to-end orchestration evidence

`scripts/d9_offline_demonstration.py` — 14/14 through the production path
(`build_request` → `authorization_service.approve` → `execute_approved` → `run_transaction` →
`run_authorized` → `apply_bound`): undeclared repository refused, nothing mutated before
authorisation, exactly the approved bytes applied, only the approved path changed, commit contains
only authorised artefacts, verification clean, publication refused with the capability off, and the
Arkadia tree untouched. No network, no push, no deployment.

## 13. Outstanding defects

| Defect | Severity | Note |
| --- | --- | --- |
| Managed `DATABASE_URL` received additive startup DDL once before override | **High (contained)** | Stopped immediately; additive only; no destructive statement; no pre-start snapshot, so invariance is unproven |
| No versioned migration registry; schema applied at startup | High | Drift cannot be detected; startup DDL on a shared instance is exactly how the above happened |
| Installation-scoped GitHub App path unverified live | Medium | No App credentials; the human-token fallback is correctly refused |
| Redis/vector-store reliability unverified | Medium | Not started in this pulse |
| Render cold-start latency unmeasured | Medium | No deployment credential; hypothesis only |

## 14. Outstanding permission blockers

GitHub App installation credentials; Render (or other host) read access for deployment revision;
Redis and a vector store for queue/retrieval reliability; a physical device or device farm for
G3 physical acceptance; human ratification for G9 and commissioning authority for G10.

## 15. Rollback

The branch is additive: three new scripts, five evidence JSON files, one viewport-list change, three
document appends. Revert the merge commit, or `git revert <sha>`. Nothing touches the schema, no
secret, no deployment. The viewport change only widens measurement; reverting it reduces coverage but
breaks no code path.

## 16. Release recommendation

**Technically improved, not ready for production commissioning.** G4 now has real isolation
evidence and G2 has real PostgreSQL evidence — the two gates previously blocked on environment. G1,
G2, G3 and G5 each retain at least one open gate, and the managed-database incident plus the absent
migration registry are operational risks that should be closed before any deployment. Recommend
merge of this evidence branch after review, and no deployment until the migration registry and the
startup-DDL behaviour are addressed.

---

## A note on what this pulse is worth

Four of the gates this programme had marked `BLOCKED` were blocked by the *sandbox*, not by the
code. This sandbox had Docker and PostgreSQL, so those gates were re-run for real and three of them
now pass with evidence rather than assertion. That is the entire value of the pulse: converting
"could not test" into "tested", and leaving the remaining blockers named precisely instead of
softening them into readiness language.
