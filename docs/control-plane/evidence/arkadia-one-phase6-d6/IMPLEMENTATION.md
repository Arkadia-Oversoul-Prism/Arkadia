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
