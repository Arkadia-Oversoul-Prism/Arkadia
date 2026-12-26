# PR #814 Hardening Delta — 2026-12-26

**Branch:** `feat/arkadia-engineering-maturity-01`  
**Scope:** follow-up hardening applied after source-level review of PR #814.  
**Release authority:** unchanged — no merge, deployment, production data mutation, or secret changes.

## Changes committed

| Area | Change | Verification status |
| --- | --- | --- |
| AOS-05 | Approval records now persist workflow/project scope, optional exact target and manifest hash, and consumed state. Reload reconstructs approval objects. Authorization checks reject scope mismatch, parse expiry as timezone-aware absolute timestamps for human and non-human approvals, and refuse authorization from cancelled/blocked/failed workflows. A process-local lock serializes approval consumption. | **NOT TESTED in this execution environment** |
| AOS-05 tests | Added regression coverage for exact target/manifest binding, non-human approval expiry, consumed-state reload, and cancelled-workflow refusal. | **NOT TESTED** |
| G1 | Evidence sanitizer now redacts complete GitHub token-shaped values, bearer values, and common credential assignments rather than replacing only the token prefix. | **NOT TESTED** |
| G1 tests | Added full-value credential redaction regression coverage. | **NOT TESTED** |
| G2 | Ingestion ledger stores the original title and content. Existing ledgers are upgraded additively with SQLite/PostgreSQL-aware column discovery; dead-letter replay now reuses the original payload and source metadata instead of substituting the idempotency key and content hash. A unique-key insert race returns the winning canonical job rather than creating a second ingestion. | **NOT TESTED** |
| G2 tests | Added a regression test asserting exact replay payload and metadata. | **NOT TESTED** |
| G3 | The rendered verification harness now imports `mobile-touch.css` and `files-activity.css`, so responsive and Files/Activity styles are included in harness captures. | **NOT TESTED** |

## Remaining blockers — not represented as complete

- **AOS-05:** the process lock is process-local. A production multi-worker store still needs atomic compare-and-set/transaction semantics. Approval grants now fail closed unless an injected server-side identity verifier confirms the principal for the project and action. The actual application authentication provider is not yet wired to that verifier. The approval model still needs the consuming action to supply target and manifest hash for those fields to be bound.
- **G1:** the shared GitHub App worker currently requests `pull_requests:write` for the separate review-publishing capability. The GEO read-only HTTP methods do not narrow the installation token's granted permissions. A genuinely read-only installation/app binding remains required for least-privilege observation.
- **G1:** pagination beyond the first page and live installation-token reads remain unverified.
- **G2:** retry scheduling/backoff are not implemented. The database unique idempotency key arbitrates concurrent first inserts, but the complete ingest/embedding lifecycle is not yet protected by a durable lease or worker-claim protocol. The reliability ledger has not been demonstrated wired into the actual ingestion endpoint/worker lifecycle. PostgreSQL/Redis/Qdrant fault injection remains untested.
- **G3:** the harness CSS import correction has not been rendered or measured; physical-device acceptance remains NOT TESTED.
- **G4:** no concrete OCI runtime/isolation proof is available. CPU, memory, timeout, filesystem, and network isolation remain BLOCKED.
- **G5:** no integrated application-level request-to-deliverable E2E has been run across GitHub observation, Knowledge OS, sandbox execution, tests, evidence, and review.

## Execution constraints

Repository writes were made through the connected GitHub integration. This environment cannot clone the repository or run its Python, TypeScript, browser, database, or OCI test suites locally. Green checks from earlier commits are not evidence for these new changes. CI results after these commits must be inspected separately and do not replace live integration acceptance.

**Release recommendation:** keep PR #814 draft and do not merge or deploy until the remaining blockers are resolved and the changed suites have fresh, attributable evidence.


## Focused CI added

`.github/workflows/pr814-hardening-integration.yml` runs the AOS-05, G4, G1 and G2 contract suites and performs a full frontend test comparison between the actual PR base SHA and PR head, followed by TypeScript and Vite builds. Initial workflow iterations exposed and corrected the pnpm setup order. Final run results are tracked on the PR; queued or in-progress runs are not treated as evidence.
