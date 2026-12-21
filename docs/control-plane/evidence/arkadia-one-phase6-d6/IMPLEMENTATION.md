# D6 — conversation → governed execution

**Status: transport complete, execution chain NOT CLAIMED.** The blocking finding
is in §5 and it is the reason this phase does not report a pull request as
produced.

## 1. What was built

| File | Purpose |
| --- | --- |
| `solspire/conversation_execution.py` | `build_request` (persist the preview, mint nothing) and `execute_approved` (run a human-approved request) |
| `solspire/github_publication.py` | `create_pull_request` — the only module that opens a PR; refuses rather than degrades |
| `solspire/console_router.py` | `POST /solspire/projects/{id}/engineering-requests` (+ `EngineeringRequestCreate`) |
| `tests/test_conversation_governed_execution.py` | 15 tests: the chain and one negative control per link |

No route executes. The preview route is the whole conversation-side surface, and
execution stays behind the reserved decision described in §5.

## 2. The chain, and where each link is enforced

```
instruction ──► subject ──► owned project ──► declared repository ──► preview
                                                                    │
                                        (D3 approve route, human) ──┘
                                                                    ▼
                              PassSpec + authorization_ref ──► K15 ──► K3
                                                                    │
                                            evidence ──► branch ──► PR
```

| Link | Enforced in | Reused, not rebuilt |
| --- | --- | --- |
| project ownership | `weaver/authorization_service._require_owned` | yes (D3) |
| declared repository | `weaver/authorization_service._require_declared_repository` | yes (D3) |
| checkout binding | `weaver/authorization_service._resolve_checkout` | yes (D3) |
| human decision | `weaver/authorization_service.approve` | yes (D3) |
| spec ↔ authorization | K15 `validate_execution_authorization` | yes |
| mutation | K3 `run_transaction` | yes |
| publication | `solspire/github_publication.create_pull_request` | **new** |

`build_request` adds no authority of its own: it delegates to D3, so the
ownership/declaration/checkout rules exist in exactly one place.

## 3. Two separations enforced in code

**Conversation consent is not authorization.** `build_request` returns a
`PENDING` record with no `authorization_id`. `execute_approved` refuses anything
that is not `APPROVED` with a minted authorization
(`AUTHORIZATION_REQUIRED`), and the refusal names the human route that must be
used.

**The producer supplies a patch, never a spec.** `ProducedWork` has no
`pass_spec`, `allowed_paths` or `authorization_ref` field. The spec is rebuilt
from the *stored* request plus the authorization reference, so a producer cannot
widen the scope it runs in. A producer that rewrites a path outside the
authorized scope is refused at K15 and claims no URL
(`test_a_producer_cannot_widen_the_authorized_scope`).

**A produced patch is not self-reviewing.** `execute_approved` requires
`reviewed_by`; without it the readiness acknowledgement would be fabricated by
the system on the human's behalf (`PATCH_REVIEW_REQUIRED`).

## 4. Negative controls

| Control | Mutation | Result |
| --- | --- | --- |
| undeclared repository | request `Arkadia-Oversoul-Prism/Arkadia` on a project that declares `owner/name` | `APPROVAL_REPOSITORY_NOT_DECLARED` |
| foreign principal | request as `sub-2` | `APPROVAL_PROJECT_NOT_OWNED` |
| empty scope | `allowed_paths=[]` | `SCOPE_REQUIRED` |
| unapproved execution | `PENDING` request | `AUTHORIZATION_REQUIRED`; checkout byte-identical |
| unreviewed patch | `reviewed_by=""` | `PATCH_REVIEW_REQUIRED` |
| foreign executor | `sub-2` executes `sub-1`'s request | refused |
| scope widening | producer rewrites the path | no URL, publication `NOT_ATTEMPTED` |
| protected head | `head="main"` | `PROTECTED_BRANCH_HEAD` |
| missing authorization ref | `authorization_ref=""` | `AUTHORIZATION_REQUIRED` |
| no credential | no `GITHUB_TOKEN`/`GH_TOKEN` | `PUBLICATION_CREDENTIAL_MISSING` |
| provider rejection | HTTP 422 | `PUBLICATION_REJECTED`, no URL |
| 2xx without a URL | `201 {"number": 1}` | `PUBLICATION_NO_URL` |

The last four exist because a publication surface that returns a link it did not
receive is worse than one that fails: the UI would show a pull request that does
not exist.

## 5. Blocking finding — the reviewed patch is not what executes

`weaver/transaction.py::run_transaction`:

1. validates the authorization (K15),
2. runs `preflight`,
3. builds a **scope-only** plan (`build_plan_from_spec`) and validates it,
4. calls `run_authorized(task_text, spec, repo_root=...)` — a **model-driven
   agent** that produces the edit,
5. finalizes the session.

The `patch` argument reaches K15 readiness and binding
(`patch_content_hash`, `build_patch_approval`) and is **never applied**. There is
no applier call in `run_transaction` (`test_the_reviewed_patch_is_not_what_executes`
pins this).

So the governed chain is:

* `AUTHORIZED(preview)` — a concrete diff a human reviewed, and
* `EXECUTED(diff)` — whatever the model wrote from the objective text,

with nothing comparing the two. The human authorizes one artifact and a different
one lands. This is the `AUTHORIZED ≠ EXECUTED` distinction the phase is required
to preserve, and it is currently not preserved.

Measured consequence: with no provider configured, an approved request blocks
before writing anything and claims no URL
(`test_execution_without_a_configured_provider_claims_nothing`). That is correct
behaviour, and it also means the finish-line test — an ordinary instruction
producing a real pull request — **cannot pass on this branch**.

### Why this was not repaired here

Both candidate repairs change **approval enforcement**:

* a deterministic applier that writes the authorized patch, or
* a post-execution check that the produced diff's hash equals the authorized
  `patch_content_hash` (refusing otherwise).

Under the operating contract, authority-model and approval-enforcement changes
are reserved decisions. The transport is built up to that boundary and stops.

### Decision required

Choose one, then D6 can complete:

1. **Bind execution to the reviewed patch.** Apply the authorized patch
   deterministically; the agent may propose but not write.
2. **Verify after the fact.** Let the agent write, then refuse to finalize unless
   the produced diff matches the authorized hash.

Option 1 preserves the stronger property (the reviewed artifact is the executed
artifact); option 2 is a smaller change to K3 but permits a failed run to have
already written to the checkout before refusal.

## 6. Not claimed

* No pull request was produced by this branch.
* No production deployment, no merge, no acceptance.
* `POST /engineering-requests` persists a preview; it does not execute.

---

# Addendum — the two layers, the two gates, and the finish-line status

## 7. Reconciling `execute_patch` and `run_transaction`

Both of my earlier framings were wrong, in opposite directions, and the correct
statement sits between them.

Measured (source, not prose):

* `weaver/execution.py:18` — `from .transaction import TransactionResult, run_transaction`
* `weaver/execution.py:341` — `tx: TransactionResult = run_transaction(`
* `weaver/transaction.py` — contains no reference to `execute_patch`

So the dependency is **one-directional**: `execute_patch` composes
`run_transaction`. They are **two distinct layers with distinct contracts** —
K15 owns identity, readiness and the authorization adapter; K3 owns the plan,
the mutation and finalization — and they are **not two parallel
implementations** of the same work.

The precise formulation, which the guard now asserts:

> One mutation site (`run_transaction`), two authorization adapters
> (`execute_patch` for K15, `execute_approved_proposal` for K5), composed
> rather than duplicated.

Saying "one mechanism" without that qualification collapses a real layer
boundary, and the interface must not do so: readiness acknowledgement, human
authorization and execution approval stay three separate things.

## 8. Two independent gates — capability and authorization

`weaver/execution_adapter.py` already states the rule: *"Two independent gates.
Neither substitutes for the other, and each refusal names the gate that failed."*
D6 originally enforced only the authorization gate. It now enforces both:

| Gate | Question | Env / source | Refusal |
| --- | --- | --- | --- |
| capability | may this *deployment* publish at all? | `ARKADIA_GITHUB_PUBLICATION_ENABLED` | `CAPABILITY_REQUIRED` |
| authorization | may *this work* proceed? | the D3 approval record | `AUTHORIZATION_REQUIRED` |

**The capability gate runs before any work.** A deployment that cannot deliver a
pull request must not mutate a checkout it cannot publish — the first version
checked it after execution, which would have written to the checkout and then
refused to deliver. The refusal asserts the checkout is byte-identical.

## 9. Deriving scope and verifying execution against it

* `_assert_patch_within_authorized_scope` — every produced path must lie inside
  the authorized `allowed_paths`; the refusal names the offending path rather
  than deferring to K15's later, less specific message.
* `_executed_files_match_authorized` — after execution, each authorized file's
  on-disk content must equal the authorized `after` content. A mismatch or a
  missing file is `EXECUTED_DIFF_MISMATCH` and **publication is refused**.

This is the transport's answer to §5: it does not change K3 semantics, but it
prevents work that diverged from the authorization from leaving the machine. It
does not prevent K3 from having written locally — that remains the reserved
decision in §5.

## 10. Finish-line status

**NOT CLAIMED.** The end-to-end test (ordinary instruction → proposal →
authorized implementation → test evidence → real PR link) cannot pass here, for
three independent reasons, each with a named owner:

| Requirement | State | Why |
| --- | --- | --- |
| model provider credential | MISSING | K3 produces the edit with a model; without one the run blocks before writing (`no Gemini API key available`) |
| `ARKADIA_GITHUB_PUBLICATION_ENABLED` | NOT SET | capability gate refuses publication by design |
| GitHub credential for PR creation | NOT SET | `PUBLICATION_CREDENTIAL_MISSING` |
| authorization to push | NOT GRANTED | the operating instruction forbids pushing without separate approval |

The transport is complete up to each of those boundaries and refuses at each one
with a distinct code. What remains is configuration and authorization, not code —
plus the §5 decision, which determines whether the artifact a human authorizes is
the artifact that lands.

## 11. Measurements

* `tests/test_conversation_governed_execution.py` — **19 passed** (16 negative
  controls, 3 positive/structural).
* `api/main.py` — untouched.
