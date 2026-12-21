> **Correction (implementation pass).** This document's D5-2 plan assumed the two entry
> paths "converge on `execute_patch`". **They do not.** `weaver/transaction.py::run_transaction`
> never calls `execute_patch`; it validates authorization and drives K3 itself, so there are
> two execution *implementations*, not one mechanism with two adapters. The D5-1 envelope
> plan is unaffected and was implemented. The D5-2 retirement was **not** executed: it is
> the seam `tests/test_identity_continuity.py` proves D2 through, so retiring it needs its
> own pass that re-points that evidence first. See `IMPLEMENTATION.md` and
> `tests/test_single_execution_path.py`.

# D5 — the authorization-backed write envelope

**Status:** D5-1 implemented; D5-2 corrected and deferred (see the correction above).
**Base:** `c40ee96c`.

D5 makes **the authorized write the only write**. It has two parts, and the second was
tracked as a separate item ("production authorization-store wiring") until this pass
measured that it is smaller than believed.

---

## 1. What already holds (measured, not assumed)

`weaver/execution.py::execute_patch` validates before any preflight work:

```python
authorization = validate_execution_authorization(
    pass_spec, store=authorization_store, revocations=..., execution_context=...,
    repo_root=repo_root,
)
```

and `weaver/execution_authorization.py:295` constructs the canonical store when none is passed.
Proven: an authorization minted into the canonical store resolved through `store=None`.

So the governed seam is sound, and **the production project-execution route already uses it**
(`solspire/console_router.py:1549` → `project_execute_governed` → `execute_project_patch` →
`execute_patch`). What does not hold:

| Gap | Evidence |
|---|---|
| The governed path has **no production caller** for the Weaver session | `weaver/session.py::execute` and `execute_approved_proposal`: zero callers outside `weaver/` + tests |
| The **adapter** takes no authorization at all | `ExecutionRequest` (`weaver/execution_adapter.py:47`) has `move_id`, `plan`, `dry_run`, `repo_root`, `changes`, `allowed_paths` — no authorization field |
| The adapter's allowlist is **caller-supplied** | `ExecutionRequest.allowed_paths` is set by whoever builds the request, not derived from the authorization's scope |
| Live selection is an **env var** | `ARKADIA_ENGINEERING_LIVE_ADAPTER` (`weaver/engineering_worker.py:34`) |

The third row is the subtle one and the reason D5 is not cosmetic: even with an
authorization in hand, nothing connects the authorization's `allowed_paths` to the adapter's
allowlist. Two independently-set path sets are not a policy.

## 2. The envelope

### 2.1 Additive fields

```python
@dataclass
class ExecutionRequest:
    move_id: str
    plan: dict[str, Any]
    dry_run: bool
    repo_root: str
    changes: dict[str, str] = field(default_factory=dict)
    allowed_paths: list[str] = field(default_factory=list)
    #: D5 — the authorization this write executes under. Absent => refuse.
    authorization_ref: str | None = None
    subject_ref: str | None = None
```

Defaults of `None` keep every existing constructor valid; the **adapter** turns absence into a
refusal, so no call site is silently grandfathered into a bypass.

### 2.2 The adapter refuses without an envelope

`LocalRepositoryExecutionAdapter.execute` gains one early check, before `dry_run`:

```python
if not request.authorization_ref or not request.subject_ref:
    return ExecutionResult(
        ok=False, refused=True,
        message=("AUTHORIZATION_REQUIRED: this adapter executes only under an "
                 "authorization; none was supplied"),
        files_changed=[], provider=self.name,
    )
```

### 2.3 The allowlist is derived, never supplied

The caller must set `allowed_paths` **from the validated authorization's scope**, and the
worker must not accept a caller-supplied list:

```python
authorization = validate_execution_authorization(spec, store=None, repo_root=repo_root)
request.allowed_paths = list(authorization.scope["allowed_paths"])  # not caller input
```

Enforced by a test that passes a request whose `allowed_paths` are wider than the
authorization's and asserts the write is refused.

### 2.4 Env var stays a capability, never a permission

`ARKADIA_ENGINEERING_LIVE_ADAPTER` keeps selecting the adapter — it answers *"may this process
write at all?"*, a deployment question. The authorization answers *"may this change be
written?"*, a governance question. Both are required; neither substitutes for the other, and
the refusal message must name **which** is missing so an operator is not left guessing.

**Decision D5-1:** keep the env var as a second, independent gate (recommended — defence in
depth, and it preserves the "opt-in, never omission" property the worker was built with), or
remove it once authorization is mandatory.

### 2.5 Revive a governed caller

`weaver/session.py::execute` is the natural caller: it already constructs an
`ExecutionContext(project_ref, repository, session_ref)` and threads `authorization_store`.
D5 wires a production caller to it — recommended: the project execution route path, which
already loads the project and has the subject — rather than inventing a new one.

**Decision D5-2:** revive `session.execute`, or delete it in favour of the
`project_execute_governed` path that is already live. Two governed paths is the failure mode
D3 §1.3 warns about; **one** should survive.

## 3. Files

| File | Change |
|---|---|
| `weaver/execution_adapter.py` | +2 fields on `ExecutionRequest`; one refusal in `LocalRepositoryExecutionAdapter.execute` |
| `weaver/engineering_worker.py` | build the envelope: validate, then derive `allowed_paths` from the scope |
| `weaver/delivery_cycle.py` | same, since it also calls `default_adapter` |
| `tests/test_execution_envelope.py` | **new** — the envelope tests below |

Not modified: `weaver/execution_authorization.py` (the boundary is the authority; D5 consumes
it), `api/main.py`.

## 4. Tests

| Property | Test |
|---|---|
| Adapter refuses without an envelope | `test_adapter_refuses_a_write_with_no_authorization` |
| A forged ref is refused by the boundary | `test_adapter_refuses_an_authorization_that_does_not_resolve` |
| The allowlist comes from the scope | `test_a_wider_caller_allowlist_cannot_exceed_the_authorization` |
| The envelope is additive | `test_existing_requests_without_envelope_still_construct` |
| Env var alone cannot write | `test_env_var_without_authorization_refuses` |
| Authorization alone cannot write | `test_authorization_without_env_var_refuses` (both required) |
| **Negative control** | delete the refusal → `test_adapter_refuses_a_write_with_no_authorization` reddens, and only it |

## 5. What D5 does not do

- Does not commit, push, or open a PR (D6).
- Does not add a route.
- Does not create a second authorization store, cache, or in-memory approval.
- Does not change K15/K3 semantics.

## 6. Acceptance criteria

1. `LocalRepositoryExecutionAdapter` cannot write without a resolvable authorization — proven
   by a live control that removes the refusal and reddens exactly one test.
2. The adapter's effective allowlist equals the authorization's `allowed_paths` for every
   write, proven by a test that supplies a wider list.
3. `ARKADIA_ENGINEERING_LIVE_ADAPTER=1` alone produces a refusal.
4. A D3-minted authorization, and only such an authorization, is accepted.
