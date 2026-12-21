# D7 — Deterministic Authorized Application

**Invariant:** the bytes approved in the persisted authorization record are the
bytes applied to the checkout.

## 1. Why this replaced hash verification

A post-write hash check is detection. It can discover that the wrong diff was
written; it cannot prevent the write. The D6 transport had a post-execution
content check, and it was correctly described as a defence rather than a fix —
it stopped unreviewed work from *leaving* the machine while K3 had already
written it locally.

D7 moves the checks in front of the first byte.

## 2. What changed

| File | Change |
| --- | --- |
| `weaver/applier.py` | **new** — `bind_patch`, `validate_before_apply`, `apply_bound`, `ApplyError` |
| `weaver/agent.py` | `run_authorized` applies a bound patch and **refuses to generate one**; the model moved to a new `propose_patch` that writes nothing |
| `weaver/transaction.py` | accepts `patch` and passes it to `run_authorized` |
| `weaver/execution.py` | `execute_patch` passes its patch into `run_transaction` |

The mutation path is now:

```
propose_patch (model, no writes) → bind_patch (freeze) → authorization
   → validate_before_apply (4 checks) → apply_bound (exact bytes) → verify → finalize
```

## 3. The four pre-write checks

`validate_before_apply` runs before anything is written, in this order:

1. **digest** — the bound artifact is internally consistent (`APPLY_DIGEST_MISMATCH`),
2. **base sha** — the checkout is still at the approved base (`APPLY_BASE_SHA_MISMATCH`),
3. **scope** — every path is inside `allowed_paths` (`APPLY_SCOPE_VIOLATION`),
4. **before content** — each file is still exactly what the patch expects
   (`APPLY_BEFORE_MISMATCH`).

Then `apply_bound` writes the approved bytes and re-reads them
(`APPLY_AFTER_MISMATCH` if the filesystem disagrees). A partial write reports
`APPLY_WRITE_FAILED` naming the files already written.

## 4. `run_authorized` no longer has a model-driven mutation route

This was the load-bearing requirement. `run_authorized` previously called
`invoke_provider`, parsed `--- FILE:` blocks and wrote them with `write_file`.
That is now gone:

* `run_authorized(task, spec, patch=...)` — applies. Without a patch it returns
  `BLOCKED / APPLY_UNBOUND` and **never calls a provider** (asserted by a test
  whose provider stub raises if reached).
* `propose_patch(task, spec)` — the model, producing a patch-shaped proposal and
  writing nothing.

So the operator CLI and every production entry point are subject to the same
invariant: generation cannot write, and application cannot generate.

## 5. Acceptance evidence

| Criterion | Test | Result |
| --- | --- | --- |
| byte-identical approved content | `test_a_successful_application_produces_byte_identical_approved_content` | PASS |
| changed content after approval refused | `test_content_changed_after_approval_is_refused_before_writing` | PASS — and the intruding content survives, proving no write |
| changed base SHA refused | `test_a_changed_base_sha_is_refused` | PASS |
| out-of-scope paths refused | `test_out_of_scope_paths_are_refused` | PASS |
| model output cannot write directly | `test_the_agent_module_cannot_write_to_the_checkout`, `test_the_applier_is_the_only_writer_in_the_governed_path` | PASS |
| failure before application leaves checkout unchanged | `test_failure_before_application_leaves_the_checkout_unchanged` | PASS |
| failure during application handled and reported | `test_failure_during_application_is_reported_with_what_was_written` | PASS |
| unbindable patch is not approvable | `test_an_unbindable_patch_is_refused` (4 shapes) | PASS |
| tampered artifact refused | `test_a_tampered_bound_artifact_is_refused` | PASS |
| D2 identity continuity intact | `tests/test_identity_continuity.py` | PASS |
| D6 authorization intact | `tests/test_conversation_governed_execution.py` (19) | PASS |

**Live negative control:** reintroducing `write_file` into `run_authorized`
reddens exactly `test_the_applier_is_the_only_writer_in_the_governed_path`
(1 failed / 13 passed); restoring returns 14 passed.

## 6. Errors found and corrected during the work

Recorded because each one would have shipped a false guarantee:

* **Wrong enum member** — `propose_patch` compared against `ProviderOutcome.OK`;
  the enum has `SUCCESS`. A provider failure would have been read as success.
* **Duplicated base-sha lookup** — `propose_patch` re-implemented `git rev-parse`
  instead of reusing the applier's `_head_sha`, creating two definitions of
  "the base". Now one.
* **Type rejection of our own pipeline** — `bind_patch` refused the
  `ProposedPatch` object that `execute_patch` actually passes, so K3 could never
  apply anything. It now normalizes `to_dict()` / dataclasses.
* **Over-broad test edit** — replacing one D6 control also deleted seven
  publication controls (19 → 12 tests). Caught by counting `def test_` and
  restoring from HEAD before re-editing surgically.

## 7. Measurements

* `tests/test_d7_deterministic_application.py` — **14 passed**.
* Full suite — **3 failed / 5694 passed / 1 error**: identical to the
  pre-existing baseline, **zero new failures**.
* `api/main.py` untouched at 2597 lines.

## 8. Not claimed

No push, no publication, no PR, no deployment, no merge. GitHub publication
remains unauthorized; merge remains human-only.
