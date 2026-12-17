# EL-11 — Governed Execution Provider (`arkadia.execution-provider/1`)

Workstream: Phase 3 of the governed-execution loop (`CONNECT → PRESERVE → EXECUTE → VERIFY`).
Branch: `feat/governed-execution-provider` (stacked on `feat/durable-engineering-governance`).
Delivery: draft PR, separate from the persistence PR.
Boundary: no route performs dispatch; no repository mutation; no approval path for a provider.

## 1. The problem this closes

Phase 1 mapped the interfaces and found that `openhands_compatible` in
`lab/engineering_lab/gateway.py` is a **label only** (`AGENT_PROVIDER`, line 43): no model
adapter registers for it and `describe()` reports `UNCONFIGURED` (line 258). Meanwhile the
real execution seam (`runtime_worker/`, `api/runtime_client.py`) is Arkadia's own worker, not
an external agent runtime.

So "Arkadia can dispatch work to OpenHands" had no code behind it. The absence was not a
missing button — it was a missing **contract**, a missing **adapter**, and a missing
**governance binding** between an authorized mission and a run.

## 2. What was built

| File | Role |
| --- | --- |
| `lab/engineering_lab/execution_provider.py` | Provider-neutral contract: request, handle, status (four axes), outcome, errors, capability vocabulary, `sanitize_outcome` |
| `lab/engineering_lab/openhands_provider.py` | HTTP adapter for `arkadia.execution-provider.openhands/1`; explicit, fail-closed configuration; no environment reads inside the adapter |
| `lab/engineering_lab/dispatch.py` | Governance binding: authority, session lifecycle, idempotency, reconciliation, evidence, artifacts, human-review gate |
| `api/execution_providers.py` | Composition root: the only place configuration is read; injection seam for future providers |
| `api/lab_routes.py` | One read-only observation, `GET /api/lab/engineering/execution/provider` |
| `tests/support/fake_execution_runtime.py` | Real HTTP fake runtime (loopback, stdlib) — no mock replaces the code under test |
| `tests/support/execution_fixtures.py` | Shared builders |

Schema (both dialects, additive): `el_runs.idempotency_key` plus a partial unique index
`(subject_ref, idempotency_key) WHERE idempotency_key IS NOT NULL`. An older database is
migrated in place; the index is created **after** the additive `ALTER`, because an index over
a column that does not yet exist fails — the first attempt created it inside the schema script
and failed on an existing database.

## 3. The governance binding (the part that matters)

`dispatch()` refuses, **before any run record exists and before any HTTP call**:

| Condition | Refusal |
| --- | --- |
| session not `AUTHORIZED`/`QUEUED` | `ExecutionRefused(reason="session_not_dispatchable")` |
| grant missing, revoked, expired or consumed | `BoundaryViolation` (`SESSION != AUTHORIZATION`) |
| operation not in the grant | `BoundaryViolation` |
| repository differs from the session's | `ExecutionRefused(reason="repository_scope")` |
| provider lacks the capability | `ExecutionRefused(reason="capability")` |
| provider unconfigured / not ready | `ProviderUnavailable` |

Measured: every refusal leaves `list_runs(...) == []` and `fake.requests == []`.

Four status axes are never collapsed: `configured`, `reachable`, `ready`, `verified`.
`verified` is **always** `False` in this adapter — it reports the literal detail
`"execution verification requires an observed live run"`. A healthy fake is not a verified
runtime, and a completed execution is not a verification.

A provider cannot approve: `sanitize_outcome` strips `approved`, `reviewed`, `reviewer`,
`decision`, `production_deployed` (and siblings), and the **names are carried forward** on the
outcome so the ledger records the attempt rather than hiding it. Review exists only through
`runtime.review_evidence`, which requires the session to be `READY_FOR_REVIEW`.

## 4. The loop, measured end to end

Against the fake runtime (deterministic, loopback, real HTTP):

```
session AUTHORIZED -> dispatch -> poll PENDING/RUNNING/COMPLETED -> finalize
run state READY_FOR_REVIEW | result IMPLEMENTED | evidence IMPLEMENTED
session READY_FOR_REVIEW -> review_evidence(APPROVED) -> EVIDENCE_REVIEWED event
replay of the same mission key -> idempotent=True, provider dispatches = 1
```

Artifacts are persisted as `el_artifacts` and linked through `run.artifact_refs`; evidence
provenance binds `repository_ref`, `project_ref`, `authorization_ref`, `execution_ref`,
`provider`, and `review_state="AWAITING_HUMAN_REVIEW"`.

Failure paths are distinguished rather than merged: a provider that never answers
(`ProviderUnavailable`), an execution that ends `FAILED`, a non-zero exit code under a
`COMPLETED` state, and a cancellation each produce a different recorded outcome.

Recovery: `reconcile()` reports interrupted dispatches (a run whose provider was never
reached) and finalizes runs whose result arrived after a restart. A retry of an interrupted
dispatch reuses the **same** run — nothing was ever handed out, so no second execution can
exist.

## 5. Verification (commands and measured results)

Environment: `PYTHONPATH=$PWD/archive/legacy_python`, `pip install -r requirements.txt`.

| Suite | Result |
| --- | --- |
| `tests/test_execution_provider_contract.py` | 22 passed |
| `tests/test_governed_execution_dispatch.py` | 18 passed, 1 skipped (PostgreSQL opt-in) |
| + `test_engineering_lab_api.py`, `test_lab_store_postgres_backend.py` | 62 passed, 2 skipped |
| `tests/architecture`, `test_boot_syntax_boundary.py`, `test_m02a_ci_gate_integrity.py`, `test_engineering_lab_substrate.py`, `test_engineering_lab_agent_loop.py` | 177 passed, 1 skipped |
| `test_runtime_worker_api_integration.py`, `test_engineering_lab_dispatch_truth.py`, `test_executive_dispatch_revocation_hardening.py` + new files | 79 passed, 1 skipped |

### Full suite, attributed by node identity

- `main`-side tree (`a6209617`, no changes): **13 failed, 5396 passed, 25 skipped, 2 xfailed, 1 error** (5437 nodes)
- branch tree: **14 failed, 5434 passed, 25 skipped, 2 xfailed, 1 error** (5476 nodes)
- node-set diff: **one** node only in the branch, **none** only in the baseline:
  `tests/test_openapi_security_production_contract.py::test_all_composed_operations_have_adjudicated_security_boundaries`

That node was **my** regression: the new read-only route moved the composed-operation
inventory from 355 to 356, and the contract pins the count. Repaired by naming the new
operation and asserting its adjudicated boundary — the file's own convention — and the node
then passes (`1 passed`). No other failing node differs from the baseline; the pre-existing
debt (CE-01 `weaver.autonomy` collection error, the mission-lifecycle adapter's environment
dependency, the webhook inventory, the AIS gate pin, the browser-report pin) is unchanged and
was **not** repaired here.

`+38 passed` is consistent with the 39 nodes collected by the two new files (one is an opt-in
PostgreSQL skip).

### A deadlock found by the tests, and guarded

`api/execution_providers.py` held `_LOCK` (a plain, non-reentrant `threading.Lock`) and called
the public `get_execution_provider()`, which re-acquires the same lock. The first call in a
fresh process therefore hung forever rather than failing. Repaired with a `_provider_locked()`
helper that assumes the caller holds the lock — the same shape already recorded for the Gemini
key pool. The regression control runs the first-use path in a daemon thread with a bounded
`join`, because a deadlock would otherwise hang the suite and report nothing.
Proven with a live negative control: restoring the pre-fix call reddens exactly that node
(`1 failed, 20 deselected in 10.18s`), and the file was restored byte-identically (`md5sum -c`).

## 6. Boundaries that were kept

- **No mutating route.** Dispatch is not exposed over HTTP. Adding a Lab mutation changes the
  pinned mutation surface (`test_lab_mutation_endpoints_are_exactly_the_lab_state_set`) and is
  a separate reviewable act; the adapter landing first is deliberate.
- **No new layer edge.** `lab/` imports neither `solspire` nor `api` at module level
  (asserted); the adapter imports no application module beyond the contract.
- **No authority origination.** `dispatch` requires a grant already recorded by the runtime;
  nothing in this change creates one.
- **No repository mutation, no merge, no deploy.** The contract has no such operation and
  `FORBIDDEN_OPERATIONS` is unchanged.
- **`api/main.py` untouched** (2600-line budget unaffected).

## 7. Not claimed

- **No live OpenHands runtime was contacted.** `OPENHANDS_EXECUTION_BASE_URL` and
  `OPENHANDS_EXECUTION_TOKEN` are unset in this environment, so the provider reports
  `configured=False` and `verified=False`. Every execution measurement above is against the
  loopback fake. A genuine dispatch requires an operator to configure a runtime endpoint.
- **PostgreSQL durability of the loop is unproven here.** The opt-in test
  (`ARKADIA_TEST_DATABASE_URL`) was **skipped**. The store-level durability property is
  covered by the existing PostgreSQL backend tests; the dispatch-level property is written
  and not yet executed.
- **No production acceptance.** This is a repository-source change on an unmerged stack.

## 8. Next authorized action

Configure `OPENHANDS_EXECUTION_BASE_URL`/`OPENHANDS_EXECUTION_TOKEN` against a disposable
runtime and re-run `tests/test_governed_execution_dispatch.py` with the real provider in place
of the fake; then decide, separately, whether dispatch becomes a Lab mutation endpoint.
