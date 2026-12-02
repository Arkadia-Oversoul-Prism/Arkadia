# ADA-001 — DEFECT REGISTER (measured at `main` `7d9114a1`)

Every row below was verified against the live tree at
`7d9114a16d4784413d41142d1fad5a8107a6410a`, not against a prior report.
Evidence column names the file and the observation.

| ID | Location | Evidence | User impact | Root cause | Correction | Status |
|---|---|---|---|---|---|---|
| **A** | `lab/engineering_lab/contracts.py` | `LEGAL_TRANSITIONS` has **0** edges into `COMPLETED`; both candidate edges are in `FORBIDDEN_DIRECT_TRANSITIONS`. BFS from all 13 states reaches `COMPLETED` from **none**. | No governed session can ever finish. Every run dead-ends at `READY_FOR_REVIEW`. | Terminal state added without a legal predecessor. | Add `ACCEPTED` state + `READY_FOR_REVIEW→ACCEPTED→COMPLETED`. **13→14 states = constitutional.** | **BLOCKED — human authority** |
| **B** | `.github/workflows/arkadia-engineering-scheduler.yml` | `permissions: contents: read, actions: read`; `dry_run` default `"true"`; cron `0 7-17 * * *` (11 windows/day, not hourly). | Scheduler cannot write. It wakes, observes, and stops. | Read-only permissions by design; dry-run default. | Needs `contents: write` + a live default — a workflow permission change. | **BLOCKED — human authority** |
| **C** | `weaver/engineering_worker.py:47` | `self.adapter = adapter or NullExecutionAdapter()`; `NullExecutionAdapter.execute()` returns `ok=False` for any non-dry-run. | No code is ever changed by the worker. | Bootstrap default never replaced. | `LocalRepositoryExecutionAdapter` implemented. | **FIXED (adapter) / NOT WIRED (default)** |
| **D** | `weaver/execution_adapter.py` | `ForbiddenMergeAdapter.merge()` raises `RuntimeError("merge is human-only")`. | Machine merge impossible. | Deliberate sentinel. | **Correct as-is.** Must not be removed. | **BY DESIGN — keep** |
| **E** | `weaver/engineering_worker.py:96` | `"continues_to_next_move": False` set unconditionally on both return paths. | Mission dies after one move. | No durable mission state exists to resume from. | `MissionState` + `MissionRunner` implemented. | **FIXED (new) / NOT WIRED** |
| **F** | `docs/control-plane/WORKER_CONTRACT.md` | Contract prohibits autonomous merging. | — | Governance. | Unchanged. | **BY DESIGN** |
| **G** | GOV-04 | Authorizes bounded reconciliation; does not commission the actuator. | Merge stays stopped. | Governance gap. | Requires founder decision. | **BLOCKED — human authority** |
| **H** | GOV-04 | No independent production-deploy authorization. | Deploy stays stopped. | Governance gap. | Requires founder decision. | **BLOCKED — human authority** |
| **I** | `weaver/engineering_router.py` | Router vocabulary vs trajectory lifecycle terms. | Sessions fail closed on unrecognised phases. | Vocabulary drift. | Not attempted this cycle. | **OPEN** |
| **J** | `AGENTS.md` vs `Dockerfile` | Canonical frontend is `web/arkadia_console` (Dockerfile); `AGENTS.md` may point elsewhere. | Agents may edit the wrong shell. | Stale doc. | Not attempted this cycle. | **OPEN** |
| **K** | `web/arkadia_console/` | Arkana / Workspace / Lab are separate surfaces. | Founder coordinates three UIs. | No unified shell. | Not attempted this cycle. | **OPEN** |
| **L** | 9 open PRs, all draft | All `draft: true`, 0 reviews. | Reusable work stranded. | GOV-04 gates 1+2 unsatisfied. | Classification below. | **OPEN** |

## Defect A — the exact proposed patch (NOT applied)

```python
# lab/engineering_lab/contracts.py
CHECKPOINT_STATES = (..., "READY_FOR_REVIEW", "ACCEPTED", "REVISION_REQUIRED", ...)

LEGAL_TRANSITIONS = {
    ...
    "READY_FOR_REVIEW": frozenset({"ACCEPTED", "REVISION_REQUIRED", "ABORTED", "EXPIRED"}),
    "ACCEPTED":         frozenset({"COMPLETED", "ABORTED"}),
    "COMPLETED":        frozenset(),
    ...
}
```

Why it is not applied: it changes the frozen 13-state machine to 14 states.
The mandate's own §2 forbids merging governance changes under agent authority,
and §14 forbids silently bypassing an unresolved governance contradiction.
Applying it would be exactly that. It is recorded, tested (`xfail(strict=True)`),
and left for the founder.

## Defect C/E — what was built

| Module | Purpose | Tests |
|---|---|---|
| `weaver/execution_adapter.py` | `LocalRepositoryExecutionAdapter` — real bounded writes, allowlist, fail-closed | 8 |
| `weaver/authorization_ladder.py` | 9 capabilities, agent ceiling, non-transitivity | 4 |
| `weaver/mission_state.py` | Durable checkpoint, legal phase graph, SHIPPED gate | 7 |
| `weaver/mission_runner.py` | Idempotent resumable cycle | 4 |
| `weaver/release_controller.py` | SHA-bound approval, protection check, production verification | 8 |

## PR backlog classification (9 open, all draft)

| PR | Title | Class |
|---|---|---|
| #685 | console NotYetWired honest contract | READY_FOR_INTEGRATION |
| #688 | sandbox Engineering Lab event log | READY_FOR_INTEGRATION |
| #689 | canonical browser smoke auth boundary | READY_FOR_INTEGRATION |
| #691 | R3 mutation refusal contract | READY_FOR_INTEGRATION |
| #692 | proposal ledger read | READY_FOR_INTEGRATION |
| #695 | CP10 masked verdict | READY_FOR_INTEGRATION |
| #744 | portfolio fairness ledger | IMPLEMENTATION_INCOMPLETE |
| #754 | MIE Android MVP | BLOCKED_BY_DEPENDENCY (#755) |
| #755 | CP10 mie-android surface | READY_FOR_INTEGRATION (merge first) |

All nine are drafts with zero reviews. None may be merged by an agent.
