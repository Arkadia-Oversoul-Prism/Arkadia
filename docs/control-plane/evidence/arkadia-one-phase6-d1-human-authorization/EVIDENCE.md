# D1 — Human-Origin Authorization Reference (CP102-G07 disposition)

**Decision:** D1 approved by the human sovereign, 2026-12-20.
**Starting commit:** `6ab7acc60b40be339e93bfdbecae5fa09dfc30d5` (Phase 6 reconciliation gate).
**Branch:** `feat/arkadia-one-governed-campaign`.
**Invariant:** `PREPARATION ≠ PASSSPEC ≠ PASSPASS ≠ K15 ≠ K3`

A PassSpec describes intended execution. It now *references* an independently recorded
human-originated authorization and cannot create, impersonate, broaden or replace one.
Every governed execution resolves and validates that reference before mutating anything.

---

## 1. What was actually wrong

Not "authorization was missing" — the canonical chain already existed in
`weaver/enterprise_orchestration.py` (`HumanAuthorityEvent → Authorization →
ExecutionAttempt → EvidenceRecord → VerificationRecord`, with
`ExecutionAttempt.authorization_id` a real foreign key). The defect was that **K15 and K3
never consulted it**:

| Site | Before |
|---|---|
| `weaver/transaction.py:70` | `# PassSpec itself is the human authorization for this envelope` → `approve_plan(plan)` |
| `weaver/execution.py:308` | `# human already approved via PatchApproval bound to this patch` |
| `weaver/pass_spec.py` | no authorization field at all |

So the *only* thing standing between a caller and a repository mutation was a PassSpec —
a data structure any caller can construct. That is CP102-G07.

## 2. Data flow

```
human
  │  decision (out of band; the substrate cannot originate authority)
  ▼
HumanAuthorityEvent(origin="human", action=AUTHORIZE)      ew_authority_events
  │
  ▼  store.authorize()  ← refuses: no proposal/event, subject mismatch,
Authorization(scope={project_ref, repository,          non-AUTHORIZE action,
              session_ref, operations, spec_hash},     unbound correlation_id
              authority_event_id, expires_at, …)       ew_authorizations
  │
  │  (the id is handed to whoever builds the spec)
  ▼
PassSpec(authorization_ref=AUTH-…, subject_ref=…)          describes intent only
  │
  ├─► K15 execute_patch()  ── validate ─┐
  │                                     ├─► resolve authorization (subject-scoped)
  └─► K3  run_transaction() ── validate ─┤   resolve authority event → origin human
                                        │   assert_dispatchable (expiry/revocation/delegation)
                                        │   scope completeness
                                        │   operations ⊇ required_operations(spec)
                                        │   spec_hash == spec_content_hash(spec)
                                        │   declared project/repo/session match
                                        │   checkout origin match (when resolvable)
                                        ▼
                                   K3 mutation
```

Both boundaries validate. K15 is the orchestration gate; K3 is the mutation gate, so
calling `run_transaction` directly is not a bypass.

## 3. Binding fields and validation rules

Authorization `scope` (the existing JSON column — no new database columns were added):

| Key | Meaning | Enforced by |
|---|---|---|
| `project_ref` | project identity | completeness + call-site match |
| `repository` | `owner/name` | completeness + call-site match + checkout origin |
| `session_ref` | session identity | completeness + call-site match |
| `operations` | `patch` / `commit` / `push` | containment against **derived** requirements |
| `spec_hash` | immutable content binding | equality with `spec_content_hash(spec)` |

Operations are *derived from the spec*, never declared by the caller
(`required_operations`): `patch` always; `commit` when `commit_required`; `push` when
`push_allowed and publication_required`. That is what makes operation escalation
detectable rather than self-declared.

Refusal codes (all raise `ExecutionAuthorizationError`, a `PassSpecError`):

| Code | Condition |
|---|---|
| `AUTHORIZATION_REQUIRED` | no `authorization_ref` |
| `AUTHORIZATION_SUBJECT_REQUIRED` | no `subject_ref` |
| `AUTHORIZATION_NOT_FOUND` | unresolvable id, wrong subject, or store failure |
| `AUTHORIZATION_NOT_HUMAN_ORIGIN` | authority event missing or `origin != "human"` |
| `AUTHORIZATION_NOT_DISPATCHABLE` | expired, revoked, delegation revoked/superseded |
| `AUTHORIZATION_SCOPE_INCOMPLETE` | any required scope key absent |
| `AUTHORIZATION_OPERATION_ESCALATION` | spec needs an operation not granted |
| `AUTHORIZATION_SPEC_MISMATCH` | spec content changed after authorization |
| `AUTHORIZATION_CONTEXT_MISMATCH` | declared project/repository/session differs |
| `AUTHORIZATION_REPOSITORY_MISMATCH` | checkout origin resolves to another repository |

Reused rather than reimplemented: `EnterpriseOrchestrationStore.authorization` (subject
scoping), `assert_dispatchable` (expiry, durable revocation, delegation re-read),
`spec_content_hash` (the existing `pass_spec_hash` content, now in one place).

## 4. Files changed

| File | Change |
|---|---|
| `weaver/execution_authorization.py` | **new** — the boundary validator |
| `weaver/pass_spec.py` | `authorization_ref`, `subject_ref`; `spec_content_hash` |
| `weaver/execution.py` | K15 gate before preflight; `pass_spec_hash` delegates; collapse comments corrected |
| `weaver/transaction.py` | K3 gate before preflight; `auto_approve_derived_plan` rename |
| `weaver/enterprise_orchestration.py` | read-only `authority_event_record()` (+17 lines, no semantic change to existing methods) |
| `weaver/proposal.py` | K5 threads the authorization through to K3 |
| `solspire/project_execution.py` | project adapter threads authorization; supplies context, never permission |
| `weaver/continuation.py` | corrected a note that said a new PassSpec is what is required |
| `conftest.py` | `human_authorization` fixture (isolated store + `grant(spec)`) |
| `tests/test_execution_authorization.py` | **new** — 25 boundary tests |
| `tests/test_weaver_k3.py`, `test_weaver_k15.py`, `test_weaver_mvp2_03.py`, `test_phase5_governed_execution.py` | positive controls: real authorization supplied so the pre-existing assertions still hold |

## 5. Legacy compatibility

A PassSpec without `authorization_ref` remains constructible, serialisable and inspectable
(`validate_structure` does not require it). It is refused at execution with
`AUTHORIZATION_REQUIRED`. No historical authorization record was fabricated, and no
existing `ew_*` row was rewritten.

## 6. Verification (measured)

Focused suites:

```
tests/test_execution_authorization.py                      25 passed
tests/test_weaver_k3.py tests/test_weaver_k15.py           14 passed
tests/test_weaver_mvp2_03.py                                4 passed
tests/test_phase5_governed_execution.py                     6 passed
tests/ -k "weaver or continuation or proposal"            494 passed, 1 skipped
tests/architecture                                         11 passed
```

Mutation controls (the controls are load-bearing, not decorative). Each mutation was
applied to the real module, the named test was required to fail, and the file was restored
byte-identically:

| Mutation | Result |
|---|---|
| `HUMAN_ORIGINS` widened to include `"model"` | `test_model_originated_authority_event_is_refused` → 1 failed |
| operation containment disabled (`escalated = []`) | `test_operation_escalation_is_refused` → 1 failed |
| spec-hash comparison disabled | `test_spec_changed_after_authorization_is_refused` → 1 failed |

`test_removing_the_enforcement_changes_the_outcome` additionally stubs the validator and
asserts a legacy spec stops being refused at the authorization stage.

Full suite, same environment, node identity compared (not counts):

| Tree | Result |
|---|---|
| branch | `3 failed, 5583 passed, 24 skipped, 2 xfailed, 1 error` (347s) |
| `6ab7acc6` worktree | `13 failed, 5546 passed, 25 skipped, 2 xfailed, 1 error` (351s) |

Node-set diff: **only-in-branch = ∅** (no regressions). The 10 baseline-only nodes are all
`tests/test_mission_lifecycle_adapter_contract.py`, which reads
`web/arkadia_console/node_modules/typescript`; the pristine worktree has no untracked
`node_modules`. Symlinking it made that file **10 passed**, so the true baseline node set is
the same 4 nodes as the branch (3 `FAILED` + the CE-01 `tests/test_autonomy.py` `ERROR`).

`+37 passed` decomposes as 25 (new module) + 1 (new project-seam control) + 10 (worktree
dependency artifact) + 1 (a test skipped in the worktree and executed here — not attributed
by node identity, and not claimed as a fix).

## 7. Mutation boundary

`python scripts/cp10_mutation_boundary_policy.py --judge` over every changed and new path →
**PASS** (`M02A legitimate-surface + constitutional denylist`).

## 8. Residual risks (recorded, not repaired)

1. **Human origin is asserted, not attested.** `origin="human"` is written by
   `authority_event()`. The chain constrains *who can mint* an authorization and *what it
   covers*, but nothing cryptographically proves a human clicked. Register gaps G08–G11
   (event-level provenance, deliberate-origin evidence, witness attestation) remain open.
2. **Repository↔checkout continuity is partial.** The origin check fires only when the
   checkout has a resolvable `owner/name` origin; a local path checkout is not compared.
   Binding a checkout to a project is D2 (identifier continuity) territory.
3. **No conversation→authorization transport.** Nothing in the console can yet *create* an
   authorization for an engineering spec; callers must already hold one. That is the next
   slice, and it must produce a `HumanAuthorityEvent`, never a PassSpec.
4. **`push_allowed` still defaults to `True`** in `PassSpec` (`pass_spec.py:27`) while
   `weaver/contracts.py:61` lists `push_to_main` as forbidden. That contradiction is D6 and
   was not touched.
5. **`transaction.py:79`** mutates `spec.required_tests` from the plan after the gate. The
   gate runs before it, so the authorized hash is the one validated, but the executed spec
   can differ from the authorized spec in `required_tests`. Pre-existing; not repaired here.

## 9. Out of scope, confirmed untouched

D2 identifier continuity, D3 ADA-001 PR capability, D4 forge-path disposition, D5
branch+PR publication, D6 push-to-main contract. Measured: `api/main.py`,
`weaver/git_ops.py`, `weaver/session_kernel.py`, `weaver/contracts.py`,
`weaver/authorization_ladder.py` → **0 lines changed**. The three ungoverned mutation paths
(`_push_image_to_github`, `push_current`, `default_adapter(live=True)`) keep their existing
disposition.
