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
