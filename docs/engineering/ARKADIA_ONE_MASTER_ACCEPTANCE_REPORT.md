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
