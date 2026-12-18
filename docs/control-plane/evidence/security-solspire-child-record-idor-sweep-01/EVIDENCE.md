# SolSpire per-record IDOR sweep (step 1) — evidence

Bounded security sweep authorized after Audit 01. Scope: every project
child-record read, update, delete and archive; trace authorization from the
route dependency to the store-level SQL; repair confirmed mismatches with the
`#789` pattern; preserve ownership and API behaviour.

## 1. Revision

| Item | Value |
| --- | --- |
| Base / target | `main` `2ba249cbc746247ee0351c7402dc188a248a9473` |
| Branch | `security/solspire-child-record-idor-sweep-01` |
| Reference pattern | `#789` (`archive_conversation(project_id, conv_id)` — scoped SQL, explicit result, 404, mirror-on-success) |

## 2. Method

1. Enumerated every store operation in `solspire/project_store.py` and every
   route in `solspire/console_router.py`, `buyer_recon_router.py`,
   `console_authority_router.py`, `enterprise_router.py`, `eden_ops_02_routes.py`,
   `proposal_router.py`, `voice_router.py`, `workevent_router.py`,
   `api/lab_routes.py`, `api/executive_routes.py`.
2. For each child operation: read the route dependency, the handler, the store
   SQL, the mirror call, and the error response.
3. Classified the operation as **parent-scoped** (both identifiers in the SQL
   predicate or in an in-transaction scope), **safe by caller** (a caller-level
   check precedes the child-id operation), or **mismatch** (parent authorized,
   child mutated by id alone with no intervening check).

## 3. Findings

### 3.1 Confirmed defect (repaired)

| Operation | Route | Defect |
| --- | --- | --- |
| `eden_ops_02.update_task` | `PATCH /solspire/enterprise/workspaces/{enterprise_id}/tasks/{task_id}` | The lookup was scoped by `enterprise_id AND task_id`, but the `UPDATE` and the re-`SELECT` carried `task_id` alone. The authorized parent was not part of the write predicate. |

Exploitability today: **latent**. `enterprise_tasks.task_id` is the primary key
and is generated as a random `_id("task")`, so two enterprises cannot hold the
same task id. The defect is the missing predicate, not a reachable collision.

### 3.2 Latent mismatch (repaired)

| Operation | Route | Defect |
| --- | --- | --- |
| `project_store.get_conversation` | `GET` via bridge | Read by conversation id alone. |
| `project_store.append_message` | `POST /solspire/projects/{project_id}/conversations/{conv_id}/messages` | `SELECT` and `UPDATE` by conversation id alone; the route authorized the project and the bridge then re-checked the conversation's project in Python. The store itself would append to any conversation id. |

The caller-level check in `conversation_bridge.append_conversation_turn` made
this unreachable through HTTP, so it is classified as a latent mismatch rather
than a live vulnerability. It is repaired because the store is the only
enforcement point a future caller can rely on.

### 3.3 Safe patterns (verified, not changed)

| Surface | Why it is safe |
| --- | --- |
| `project_store` files (`get_file`, `copy_file`) | The route re-checks `file["project_id"] == project_id` (`console_router.project_get_file`, `project_copy_file`); `project_canvas` and `project_execution_service` re-check before use. Covered by `tests/test_m05_files.py`. |
| `project_store` tasks / memory / repositories / delete-file | `WHERE id=? AND project_id=?` in the write; handler maps a non-match to 404. |
| `project_store.apply_reviewed_file_patch` | `SELECT` and `UPDATE` both carry `project_id` **and** the expected name; atomic. |
| `project_store.archive_conversation` | `#789`: scoped, explicit bool, mirror-on-success. |
| Buyer recon entry update | `board_id` is part of the in-transaction scope; the project route derives the board from the authorized project. |
| Proposals / feedback / preparations | `proposal_id AND subject_ref` in every predicate. |
| Enterprise authorization / execution / evidence / verification | Every row read is compared to the authenticated subject; verification refuses foreign evidence refs. |
| Enterprise tasks, members, attachments | Enterprise-scoped reads; owner-only writes; attachments filtered by `enterprise_id AND owner_subject_ref`. |
| Voice events | Every pipeline entry resolves the event through `_event_or_raise(event_id, subject)` before any update. |
| Work events | `work_event_id AND subject_ref`. |
| Lab sessions / artifacts / runs / PR-review jobs | `session_id AND subject_ref`, `artifact_id AND subject_ref`. |
| Execution pause/resume/cancel | Routes resolve through `get(execution_id, owner_uid)` first. |
| Delegation suspend/revoke/reactivate | `FounderDelegationControl._assert_owner` precedes every registry transition. |

## 4. Repair

| File | Change |
| --- | --- |
| `solspire/project_store.py` | `get_conversation(conv_id, *, project_id)` and `append_message(conv_id, role, content, *, project_id)` — both identifiers in every predicate; `KeyError` when no row matches both; mirror only after a successful scoped update. |
| `solspire/conversation_bridge.py` | Passes `project_id` to both store calls; maps `KeyError` to the existing 404 contract. |
| `solspire/eden_ops_02.py` | `UPDATE` and re-`SELECT` scoped by `enterprise_id AND task_id`; `LookupError` when the scoped update matched no row. |

No schema change, no migration, no route change, no response-shape change.

## 5. Tests

New guard: `tests/test_solspire_child_record_scope.py` (10 tests).

| Required case | Test |
| --- | --- |
| Owner archives a conversation in their own project | `test_route_archives_the_owning_project_and_404s_for_a_foreign_one` (positive half) |
| Owner attempts to archive a conversation in another project | same test (404 half) |
| Nonexistent conversation | `test_nonexistent_conversation_is_refused` |
| Conversation unchanged after a cross-project attempt | `test_cross_project_append_is_refused_and_leaves_the_row_unchanged`, `test_route_archives_...`, `test_bridge_refuses_a_conversation_from_another_project` |
| No mirror operation after a failed scope check | mirror spies in the append, archive and nonexistent tests |
| (sweep) task update scoped to its enterprise | `test_task_update_is_scoped_to_the_enterprise`, `test_task_update_with_an_unknown_id_is_refused`, structural pin on the `UPDATE` predicate |

Each refusal is paired with a positive control on the same call with the
correct parent, so a guard that refuses everything cannot pass.

## 6. Risks and limitations

- The task id is a primary key, so the `update_task` repair cannot be
  demonstrated by constructing a cross-enterprise collision; the predicate is
  pinned structurally in addition to the behavioural lookup test.
- `project_store.get_file` / `copy_file` still accept a child id alone. They are
  safe at every current call site (route and service re-checks) but remain a
  latent hazard for a future caller; repairing them requires touching six
  production call sites and six test files and was left out of this bounded
  change.
- `voice_store.update_event`, `execution_runtime.pause/resume/cancel` and
  `DelegationRegistry._transition` are child-id-only at the store and guarded by
  their callers. Recorded, not changed.
- Environment hazard observed during verification: this sandbox exports
  `DATABASE_URL`, and `solspire.project_store._db()` prefers PostgreSQL whenever
  it is set, so a test run writes to that database instead of the sandboxed
  SQLite path. Test rows created by the first verification pass were removed
  (40 projects, 241 child rows); two rows created by an earlier session were
  left untouched. All reported test results below were produced with
  `DATABASE_URL` unset, which is the configuration the suite documents.

## 7. Verification commands

```
env -u DATABASE_URL PYTHONPATH=$PWD/archive/legacy_python \
  python -m pytest tests/test_solspire_child_record_scope.py \
    tests/test_solspire_conversation_archive_scope.py \
    tests/test_solspire_postgres_persistence_contract.py \
    tests/test_m01_persistence.py tests/test_phase2_conversation_bridge.py \
    tests/test_eden_ops_02.py tests/test_solspire_ownership.py \
    tests/test_solspire_mixed_ownership.py tests/test_m05_files.py -q -rEf
```

Measured results (branch head, `DATABASE_URL` unset):

| Command | Result |
| --- | --- |
| the nine files above | **122 passed, 1 skipped** in 3.66 s |
| `tests/test_solspire_child_record_scope.py` alone | **10 passed** |
| related contract suites (`test_solspire_route_composition`, `test_console_endpoint_registry_contract`, `test_solspire_project_execution_service`, `test_engineering_lab_candidate_proposals`) | **40 passed, 1 skipped** |
| `tests/architecture` | **11 passed** |
| full suite (`tests/ -q -rEf --continue-on-collection-errors`) | **13 failed, 5389 passed, 23 skipped, 2 xfailed, 1 error** |

Baseline comparison against `main` `2ba249cb` in a detached worktree, same
command, same environment:

| | branch | main |
| --- | --- | --- |
| failing/error node set | 14 nodes | 14 nodes, **identical** (`diff` empty, sha256 `96e4b1ba452131ad816e35eb61a12116441b6254138dacd3dbea8febf53bd97d`) |
| collected tests | 5426 | 5416 (**+10** = the new file) |
| passed / skipped | 5389 / 23 | 5378 / 24 |

The 14 pre-existing nodes are environment-only or known debt, not introduced
here: 10 are `tests/test_mission_lifecycle_adapter_contract.py` (needs
`web/arkadia_console/node_modules/typescript`), the rest are
`test_ais_w2_living_gate_grove_handoff`, `test_canonical_browser_report`,
`test_github_webhook_surface_inventory`, and the sovereign-reserved CE-01
`weaver.autonomy` collection error. The single skip→pass difference is not
attributable to this change; the collected node count differs by exactly the
new file's tests.

