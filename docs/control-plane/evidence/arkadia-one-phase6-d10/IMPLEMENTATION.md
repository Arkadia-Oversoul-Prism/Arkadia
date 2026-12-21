# D10 — separate execution state from project artifacts

**Invariant:** a project execution changes the project; Arkadia records and
governs that execution separately.

## 1. What was wrong

`finalize_session` wrote `data/weaver/checkpoints/<pass>.json` **inside
`repo_root`** — the project checkout — and then added it to the commit's path
list. A project commit therefore contained Arkadia's internal session
bookkeeping, and `verify_applied` had to carry a `SESSION_ARTIFACTS` exception so
that its own bookkeeping would not be reported as an unapproved change.

D9 discovered this only because it ran the real path; every unit test had stubbed
the kernel.

## 2. What changed

| File | Change |
| --- | --- |
| `weaver/session_kernel.py` | `checkpoint_root()` resolves the canonical control-plane store (`ARKADIA_CHECKPOINT_ROOT`, else `<arkadia>/data/weaver/checkpoints`); `checkpoint_scope_dir()` builds `owner=/project=/repository=/session=` segments; `write_checkpoint` writes there and records `scope` + `project_repo_root` |
| `weaver/session_kernel.py` | `finalize_session` threads `scope` and **no longer adds the checkpoint to `paths`** |
| `weaver/agent.py`, `weaver/transaction.py`, `weaver/execution.py` | `scope` threaded from the adapter to the kernel |
| `solspire/project_execution.py` | builds the scope from the project, repository and pass |
| `weaver/applier.py` | `SESSION_ARTIFACTS` **removed**; `allow` defaults to `()` |
| `conftest.py` | session-scoped sandbox for `ARKADIA_CHECKPOINT_ROOT` |

## 3. Requirements, each verified

| Requirement | Test |
| --- | --- |
| Stored in the canonical control-plane location | `test_the_checkpoint_is_written_outside_the_checkout` |
| Scoped by owner / project / repository / session | `test_checkpoints_are_scoped_by_owner_project_repository_session` |
| History and recovery metadata preserved | `test_the_checkpoint_records_its_scope_and_project_root` (scope, `project_repo_root`, `status`, `changed_files`, `hard_stop`) |
| No silent migration or deletion | `test_existing_checkpoints_are_not_migrated_or_deleted` |
| No cross-session collisions | `test_scoped_checkpoints_do_not_collide_across_sessions` |
| `SESSION_ARTIFACTS` removed | `test_the_session_artifact_exception_is_gone` |
| Diff-scope enforcement no longer excepted | `test_verification_now_treats_a_checkpoint_in_the_checkout_as_unexpected` |
| Project commits contain only authorized artifacts | `d9: commit_contains_only_authorized_artifacts`, `checkpoint_outside_the_checkout` |
| Checkout stays clean | `test_the_checkout_stays_clean_after_a_checkpoint` |

The last one is the strongest: if bookkeeping ever reappears in a checkout,
`verify_applied` now reports `unexpected: data/...` and the run does not finalize.

## 4. Scope segments are sanitised

`owner=../escape` becomes the literal directory `owner=..-escape`; the resolved
path stays under the root and no component is `..` or `.`
(`test_scope_segments_are_filesystem_safe`).

## 5. No migration

Existing checkpoint files are untouched. Nothing moves, nothing is deleted, and
no migration script was written — new writes simply go to the control plane.
Pre-D10 files remain readable where they are.

## 6. Measurements

* `tests/test_d10_checkpoint_control_plane.py` — **10 passed**.
* D9 demonstration — **14/14 assertions**, now including
  `commit_contains_only_authorized_artifacts` and
  `checkpoint_outside_the_checkout`; the checkout scope no longer needs
  `data/weaver/checkpoints/`.
* Full suite — **3 failed / 5723 passed / 1 error**, the established baseline,
  **zero new failures**. +10 is exactly the D10 tests.
* `data/weaver/checkpoints/` in this repository is **unchanged** by the suite
  (sandboxed), and `git status` shows no leaked artifact.
* `api/main.py` untouched at 2597 lines.

## 7. Re-pointed control

`tests/test_agent_run.py` asserted the old behaviour —
`any(p.startswith("data/weaver/checkpoints/") for p in result.changed_paths)`.
It now asserts the opposite, plus that the checkpoint exists outside the
checkout. The old assertion was correct for its time and is now a pin on the
defect D10 removed.

## 8. Authority status

| Action | Status |
| --- | --- |
| D10 checkpoint separation | COMPLETE |
| Git push | NOT AUTHORIZED |
| GitHub PR publication | NOT AUTHORIZED |
| Merge / deployment | HUMAN-ONLY |

## 9. Next: D11

Exercise real model generation: a provider credential configured through the
runtime's secret configuration, a bounded proposal → bind → authorize → apply →
verify run, with **no push and no publication**. That is the one remaining
distinction: D9 proved Arkadia can safely *apply* a prepared proposal; D11
should prove it can safely *originate* one.
