# Phase 6 — D4/D5 implementation

Status: **implemented, tested, not merged, not deployed.** Branch
`feat/arkadia-one-governed-campaign`. Base: `4c90ae56` (D4/D5 reconnaissance).

## What was decided

| Gate | Ruling |
| --- | --- |
| D4-1 forge | One file, project-scoped, Govern-approved specification, evidence recorded |
| D4-2 readiness flag | Rename to `readiness_acknowledged`; must never imply authorization |
| D4-A dead push helper | Retire `push_current()` |
| D5-1 live adapter | Cannot write on an environment variable alone; envelope required |
| D5-2 second path | Retire the unreachable competing execution path |

## D4-A — `push_current()` deleted

`weaver/git_ops.py::push_current()` published the current branch to origin with no
argument at all, so any caller could publish by accident. It had **zero** callers.
`commit_and_push(..., push: bool = False)` is the governed form: publication is an
explicit argument, and it defaults to *off*.

Guard: `tests/test_single_execution_path.py::test_there_is_no_unconditional_push_helper`
asserts the helper is gone, that exactly one `git push` call remains, and that it is
behind `push: bool = False`.

## D4-2 — `approved` → `readiness_acknowledged`

The second production boundary gated on a client-supplied boolean called `approved`,
with no authorization reference. Renamed through the whole solspire chain:

* `solspire/project_execution_boundary.py::require_reviewed_patch(readiness_acknowledged=...)`
* `solspire/project_execution.py::build_patch_approval(..., readiness_acknowledged=...)`
* `solspire/weaver_bridge.py::project_bind_patch_approval(..., readiness_acknowledged=...)`
* `solspire/console_router.py::WeaverApprovalRequest.readiness_acknowledged`
* `solspire/project_execution_service.py` call site

The refusal message changed from "requires explicit human approval" to "requires an
acknowledged readiness review" **because the old message claimed an authority the gate
does not hold**. `tests/solspire/test_project_execution_boundary.py` pins the new
message.

Deliberately unchanged: the mapping into weaver's `PatchApproval.approved`. That is the
K-series binding, which is sovereign-reserved. Renaming it would be a K3 semantics
change, not a naming change. The authority to write is resolved separately, against the
authorization the PassSpec references.

## D4-1 — governed forge publication

The forge writes into GitHub with the **deployment token**, so that token must not be a
way around project authorization. Publication now requires an authorization minted
through the ordinary D3 chain, and `api/forge_governance.py` refuses anything the
authorization does not name exactly:

* project (`record["project_ref"]`),
* repository (`record["repository"]`),
* operation (`push`, derived by `required_operations` — **not** an invented
  `forge_write` name, because an operation a caller can declare is one a caller can
  escalate),
* the exact file (`forge/<filename>` in the approved **spec**'s `allowed_paths`).

Design notes that were measured rather than assumed:

* **No forge-specific approval route.** The approval is created with the existing
  `POST /api/weaver/approvals`. A second way to obtain authority is a second authority
  system.
* **The record is the authority, not the authorization row.** The human approves the
  *persisted* artifact (D3's shape), so project/repository/paths are read from the
  stored spec and the minted authorization is cross-checked against it.
* **`request_approval` gained `requires_checkout=False` + `binding_ref`.** A checkout
  binds a git operation to a tree; a Contents-API write has no tree to bind, so it is
  bound by repository + exact path + named branch. Requiring a checkout there would
  refuse a legitimately authorizable operation.
* **The lookup is subject-scoped** (`get_request(..., subject=...)`), so a foreign
  subject cannot even read the row.
* Every publication records `FORGE_PUBLICATION` evidence with the authorization id.

`api/main.py` grew to 2597 lines (budget 2600) by keeping the resolver in the new module.

## D5-1 — the write envelope, and two gates that name themselves

`weaver/execution_adapter.py`:

* `ExecutionRequest` gains `authorization_ref` and `subject_ref` (additive, defaulted).
* `LocalRepositoryExecutionAdapter` gains `write_capability` (**gate 1**), and refuses
  any write whose envelope is incomplete (**gate 2**).
* `derive_envelope(request, authorization)` takes the allowlist from the
  authorization's scope and **discards** a caller-supplied one. Two independently set
  path sets are not a policy, and the wider one would always win.
* `default_adapter(live=True)` supplies gate 1 only; the authorization is still
  required.

Each refusal names its gate (`CAPABILITY_REQUIRED` / `AUTHORIZATION_REQUIRED`) so an
operator is not left guessing, and neither gate can substitute for the other.

Threaded to the two callers that build requests: `EngineeringWorker` and `MissionRunner`
now accept an `authorization` and derive the envelope from it.

## D5-2 — the second execution path is **not** what the reconnaissance said

The reconnaissance recorded that both entry paths "converge on `execute_patch`". That is
**wrong**, and the correction matters:

* `execute_patch` (`weaver/execution.py`) — reached by the canonical live entry,
  `project_execute_governed` → `execute_project_patch` → `execute_patch`.
* `run_transaction` (`weaver/transaction.py`) — reached by the K5 session path,
  `execute_approved_proposal` → `run_transaction`. It **never calls `execute_patch`**;
  it validates authorization and drives K3 itself.

So there are two execution *implementations*, not one mechanism with two adapters. The
invariant that actually holds, and that
`tests/test_single_execution_path.py` now pins, is:

1. every execution implementation validates authorization before it mutates, and
2. production reaches exactly one of them.

**The retirement was not executed in this pass.** `execute_approved_proposal` is the
seam `tests/test_identity_continuity.py` proves D2 through. Deleting it in the same
change that alters authority semantics would delete the verification of the property
being preserved. Retiring it needs its own pass that re-points D2's evidence at the
canonical path first. Recorded as the next action rather than done badly.

## Measurements

Environment: `PYTHONPATH=$PWD/archive/legacy_python`, `env -u DATABASE_URL`,
`-p no:cacheprovider`, `--continue-on-collection-errors`.

Broad selection (`-k "weaver or solspire or execution or forge or authorization or
adapter or openapi or project"`):

| Tree | Result |
| --- | --- |
| baseline `4c90ae56` (worktree) | 14 failed / 1220 passed / 1 error |
| branch | **4 failed / 1263 passed / 1 error** |

The baseline's extra 10 are `test_mission_lifecycle_adapter_contract.py`, which needs
`web/arkadia_console/node_modules/typescript` — untracked, so absent in a worktree. The
4 remaining failures (`test_tool_execution_perimeter.py` ×3,
`test_upstream_causal_continuity_01.py` ×1) **fail identically at baseline** under this
ordering and pass in isolation: pre-existing, order-dependent, not attributable. The 1
error is the sovereign-reserved CE-01 `weaver.autonomy` collision.

New tests: 33 (`test_execution_envelope.py` 13, `test_forge_governance.py` 14,
`test_single_execution_path.py` 6).

Architecture suite: **11 passed**. `api/main.py`: **2597** lines.

## Live negative controls (each mutation reddened its own guard; all restored byte-identically)

| Control | Mutation | Result |
| --- | --- | --- |
| 1 | authorization gate → `if False:` | 4 failed, 9 passed |
| 2 | capability gate → `if False:` | 2 failed, 11 passed |
| 3 | allowlist merged instead of replaced | 2 failed, 11 passed |
| 4 | forge path binding removed | 1 failed, 13 passed |
| 5 | `push_current()` restored | 1 failed, 5 passed |

## Not done, and why

* D6 (write envelope on the *conversation* entry point) — the envelope exists and is
  enforced at the adapter; wiring the conversation to resolve an authorization is the
  remaining half.
* D5-2 retirement — see above.
* `WEAVER_LIVE_EXECUTION` still exists as a process-wide capability switch. It now
  grants gate 1 only, which is the intended meaning: a deployment capability is not a
  permission.
