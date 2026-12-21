# D8 — one enforcement boundary

## 1. The traced chain

Every production mutation reaches `weaver/applier.py`. Traced by AST over
`api/`, `solspire/`, `lab/`, `weaver/` (`tests/test_d8_enforcement_boundary.py`):

```
production route
  → execute_project_patch            (solspire/project_execution.py)
    → execute_patch                  (weaver/execution.py)      K15: identity, readiness
      → run_transaction              (weaver/transaction.py)    validates authorization
        → run_authorized             (weaver/agent.py)          applies
          → bind_patch               (weaver/applier.py)
          → validate_before_apply    (weaver/applier.py)        4 pre-write checks
          → apply_bound              (weaver/applier.py)        the only write
          → verify_applied           (weaver/applier.py)        authoritative post-check
          → finalize_session         (weaver/session_kernel.py)
```

Measured: `run_authorized` is called from exactly two modules —
`weaver/transaction.py` (the governed chain) and `weaver/agent.py` (its own
`run` wrapper). No `api/`, `solspire/` or `lab/` module calls it, so no route can
bypass `run_transaction`.

## 2. Verification is authoritative over every approved file

`verify_applied` reports three distinct failure shapes, and is called inside
`run_authorized` **before** `finalize_session`, so it covers every entry point:

| Shape | Meaning | Detected by |
| --- | --- | --- |
| `missing: <path>` | an approved file is not on disk | content read |
| `altered: <path>` | bytes are not the approved bytes | content comparison |
| `unexpected: <path>` | the tree changed in a way nobody approved | `git status` vs approved set |

The third is what a per-file content check alone cannot see, and it is the reason
`verify_applied` is stronger than the D6 comparison it replaces. Pre-existing
dirt is passed in as `preexisting` and is not blamed on the application.

A failure returns `status="VERIFY_FAILED"` and does not finalize.

## 3. Partial application is a distinct, recoverable state

`ApplyError` now carries `written` and `partial`. When a multi-file write fails
halfway, `run_authorized` returns:

* `status="PARTIAL_APPLICATION"` (not `BLOCKED`, not `PASS`),
* a message naming the files already written,
* an explicit statement that the checkout **was not rolled back**,
* and **no** `finalize_session` call.

Proven by `test_a_partial_application_is_reported_and_not_finalized`, which
asserts the finalizer was never invoked, and by
`test_a_partial_application_is_a_distinct_state`, which asserts the first file
really did change — the state is neither untouched nor reverted.

## 4. What was removed, and what was kept

**Removed** — only the redundant D6 content comparison:

* `solspire/conversation_execution.py::_executed_files_match_authorized`
* its `EXECUTED_DIFF_MISMATCH` refusal block
* the two D6 controls that tested it (`test_executed_content_that_differs_…`,
  `test_a_missing_executed_file_counts_as_drift`), whose property now belongs to
  `verify_applied` and is tested there for missing, altered **and** unexpected.

**Kept** — every publication check, which is independent of D7:

* repository/branch: `PROTECTED_BRANCH_HEAD`
* credential: `PUBLICATION_CREDENTIAL_MISSING`
* honest URL: `PUBLICATION_NO_URL`
* authorization: `AUTHORIZATION_REQUIRED`
* capability: `CAPABILITY_REQUIRED`
* scope: `_assert_patch_within_authorized_scope`
* no merge surface in the publication module

**Preserved** — all D2 identity-continuity, D3 ownership/declaration, D6
authorization and D7 application controls: 133 passed across the affected set.

## 5. Measurements

* `tests/test_d8_enforcement_boundary.py` — **12 passed**.
* Affected regression set (D2/D3/D6/D7 + weaver K2/K3/agent-run/mvp2-03/phase5 +
  architecture) — **133 passed**.
* Full suite — **3 failed / 5704 passed / 1 error**, identical to the established
  baseline, **zero new failures**. The +10 passed is exactly the 12 new D8 tests
  minus the 2 retired D6 controls.
* `api/main.py` untouched at 2597 lines.

## 6. Authority status

| Action | Status |
| --- | --- |
| D7 implementation | **COMPLETE** — committed `58a49677`, 14 acceptance tests |
| D8 cleanup and verification | **COMPLETE** — this record, 12 tests, baseline held |
| Git push | **NOT AUTHORIZED** |
| GitHub PR publication | **NOT AUTHORIZED** — also needs credential + `ARKADIA_GITHUB_PUBLICATION_ENABLED` |
| Merge / deployment | **HUMAN-ONLY** |

## 7. What remains for the milestone

The next milestone is the live demonstration: one ordinary engineering request
travelling the complete governed path without a bypass, then the resulting PR
shown once publication is separately authorized. That needs, in order:

1. a model provider credential (for `propose_patch`),
2. `ARKADIA_GITHUB_PUBLICATION_ENABLED=1`,
3. a GitHub credential scoped to the target repository,
4. push authorization,
5. publication authorization.

None are granted, so nothing in this record claims a live PR.
