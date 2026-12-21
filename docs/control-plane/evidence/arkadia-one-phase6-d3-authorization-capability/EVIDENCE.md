# Arkadia One — Phase 6 D3: the authorization capability

**Scope:** one commit on `feat/arkadia-one-governed-campaign`.
**Predecessors:** D1 (`fa598941`) — a PassSpec references an authorization, never is one;
D2 (`03ff117b`) — the thing authorized is the thing executed.
**Plan:** `PLAN.md` in this directory (`22abf93f`).

## Completion condition

> An authorization created through the console surface is accepted by the boundary
> that enforces it.

That is `test_the_minted_authorization_is_accepted_by_the_execution_boundary`: a
specification is previewed, approved through the service the HTTP surface calls, and
the resulting `PassSpec` — carrying `authorization_ref` and `subject_ref` — passes
`validate_execution_authorization` against the real checkout. D1 and D2 both hold on
an authorization that a human created rather than a fixture.

---

## 1. What was missing

Not a route. Three things:

1. **Nothing minted an engineering authorization for a user.** The only non-test
   callers of the enterprise store's `authority_event`/`authorize` were
   `simulate_eden_supplier_path()` (a simulation) and `solspire/eden_ops.py`.
2. **Nothing recorded what a human was shown.** `ew_proposals` holds
   objective/rationale/actions; `ew_authorizations.scope` holds only `spec_hash`.
   An approval could be minted but never reviewed, and never re-read afterwards as
   "what was approved".
3. **No surface** presented a specification or accepted a decision.

## 2. The two decisions, as approved

**D3-1 — Govern only.** Deciding an authorization requires the `Govern` permission
(`Flamekeeper`, or `access_level >= 3`). The check is `has_govern_authority()` — a new
public alias for the *same* function `api/approval_routes.py` already enforces, not a
second policy. Ordinary project owners do not gain engineering-write authority. The
check runs server-side against the authenticated profile; a client that claims a role
gains nothing.

**D3-2 — additive table.** `ew_approval_requests` in the canonical authority store:
`CREATE TABLE IF NOT EXISTS`, no `ALTER`, no existing row touched. It holds the exact
`spec` and `scope` JSON presented for review, plus the proposal and correlation ids
that preserve causal binding.

## 3. The shape

```
POST /api/weaver/approvals              preview  -> persists PENDING, mints nothing
GET  /api/weaver/approvals              list     -> owner-scoped; Govern sees all
GET  /api/weaver/approvals/{id}         detail   -> owner-scoped
POST /api/weaver/approvals/{id}/approve decide   -> mints from the STORED row
POST /api/weaver/approvals/{id}/decline decide   -> records a refusal, mints nothing
```

The two-step split is the security property: **no spec is accepted at decision
time**, so there is nothing for a client to substitute. `approve` reloads the stored
row and mints from it.

`store.authorize()`'s existing invariants are satisfied rather than re-implemented:
both rows belong to `subject`, the authority action is `AUTHORIZE`, and the authority
event's `correlation_id` equals the proposal's.

### Server-derived, never client-supplied

| Value | Derived from |
|---|---|
| `subject` | `require_auth` → `user["uid"]` |
| `origin` | server: `"human"` because this server observed an authenticated principal decide |
| `actor` | the authenticated decider |
| `scope` | `build_engineering_scope(spec, ...)` |
| `spec_hash` | `spec_content_hash(spec)` |
| `base_sha` | `current_head(checkout)` |
| `checkout` | `WEAVER_CHECKOUT_ROOT/<owner>/<repo>` — **never a request field** |

The checkout being derived from a configured root is a deliberate narrowing: a
caller cannot point the server at an arbitrary directory, and the Arkadia repository
is not assumed to be anyone's target.

### Two-step claim

`approve` atomically moves `PENDING → DECIDING` before minting, and finalises to
`APPROVED` with the authorization id afterwards. Two concurrent approvals cannot both
mint, and a minting failure returns the request to `PENDING` rather than stranding it.

## 4. Files

| File | Change |
|---|---|
| `weaver/authorization_service.py` | **new** — the single mint path (no HTTP import) |
| `api/authorization_routes.py` | **new** — thin surface: `require_auth`, Govern, status mapping |
| `tests/test_authorization_capability.py` | **new** — 18 tests |
| `web/arkadia_console/src/components/weaver/ExecutionAuthorization.tsx` | **new** — review surface |
| `weaver/enterprise_orchestration.py` | `ew_approval_requests` table + 5 store methods |
| `api/approval_routes.py` | `has_govern_authority()` public alias (reuse, not copy) |
| `api/main.py` | **3 lines** (header comment + import + `include_router`); 2578 → 2582 |
| `web/arkadia_console/src/lib/endpoints.ts` | `weaverApprovals` |
| `web/arkadia_console/src/components/weaver/WeaverOrchestration.tsx` | mount the surface |

No change to `weaver/execution_authorization.py` — D2's enforcement is the consumer,
not part of this change.

## 5. Tests — 18, with paired negative controls

| Property | Test |
|---|---|
| preview mints no authority | `test_preview_records_a_pending_request_and_mints_no_authority` |
| the stored spec is the returned spec | `test_preview_stores_the_exact_spec_it_returns` |
| approval records a human-origin event | `test_approval_mints_a_human_origin_authority_event` |
| the authorization carries the stored scope | `test_approval_mints_an_authorization_with_the_stored_scope` |
| **completion condition** | `test_the_minted_authorization_is_accepted_by_the_execution_boundary` |
| body `subject` ignored | `test_a_body_supplied_subject_is_ignored` |
| body `scope`/`spec_hash` ignored (through HTTP) | `test_a_body_supplied_scope_and_spec_hash_are_ignored` |
| body `base_sha` ignored | `test_a_body_supplied_base_sha_is_ignored` |
| another subject's request is invisible | `test_another_subjects_request_is_not_visible` |
| double approval refused | `test_double_approval_is_refused` |
| expired request refused | `test_an_expired_request_is_refused` |
| decline mints nothing | `test_decline_mints_no_authority` |
| unauthenticated → 401 | `test_an_unauthenticated_request_is_refused` |
| non-Govern → 403 | `test_a_non_govern_principal_cannot_decide` |
| Govern → authorization | `test_a_govern_principal_can_decide_and_gets_an_authorization` |
| another principal's project refused | `test_a_project_owned_by_another_principal_is_refused` |
| undeclared repository refused | `test_an_undeclared_repository_is_refused` |
| **control on the control** | `test_the_body_override_assertion_detects_a_trusting_handler` |

### Two defects the tests found in the implementation

- **`expires_at = 0.0` was treated as "no expiry".** The check read
  `if expires_at and ...`, so a past instant stored as `0.0` was falsy and the request
  was approved. Now `expires_at is not None`. A test found this; the falsiness of a
  timestamp is not a semantic.
- **`sqlite3.Row` has no `.get()`.** The service assumed dict rows; PostgreSQL returns
  dicts, SQLite does not. Rows are normalised at the service boundary.

### Live mutation controls (measured, then restored byte-identically)

| Control | Mutation | Result |
|---|---|---|
| A | `_require_govern(user)` removed from the approve route | 1 failed — exactly `test_a_non_govern_principal_cannot_decide` |
| B | `_require_owned` → `return None` | 1 failed — exactly `test_a_project_owned_by_another_principal_is_refused` |
| C (in-test) | a handler that trusts a body `subject` | the shared assertion observes `"attacker"`, so the assertion can detect the defect it claims to |

## 6. Verification

| Check | Result |
|---|---|
| `tests/test_authorization_capability.py` | **18 passed** |
| `tests/architecture` | **11 passed** (including the `api/main.py` line-count budget) |
| CP10 mutation boundary judge | **PASS** |
| console typecheck (`tsc --noEmit`) | clean |
| console build (`vite build`) | built in 2.86 s, exit 0 |
| full suite | §6.1 |

### 6.1 Full suite

Command: `PYTHONPATH=$PWD/archive/legacy_python python -m pytest tests/ -q -rEf
--continue-on-collection-errors` (no `DATABASE_URL`).

**D3: 3 failed, 5621 passed, 24 skipped, 2 xfailed, 1 error (358 s).**

The failing/error set is **node-identical to D2's recorded baseline**:

| Node | Status |
|---|---|
| `tests/test_ais_w2_living_gate_grove_handoff.py::test_no_firebase_persistence_in_gate` | pre-existing |
| `tests/test_canonical_browser_report.py::test_the_workflow_does_not_decide_the_verdict_itself` | pre-existing |
| `tests/test_github_webhook_surface_inventory.py::test_live_webhook_surface_matches_the_recorded_inventory` | pre-existing (an unrecorded Lab `pr-review/webhook` operation, not a route of this change) |
| `ERROR tests/test_autonomy.py` | pre-existing CE-01 `weaver.autonomy` module-vs-package collision, reserved to the sovereign |

D2 measured **3 failed, 5603 passed** on the same command; the `+18 passed` is exactly
this change's new tests. Attribute by node identity, never by count.

Two failures appeared on the first run of this change and were **repaired, not
tolerated** — they were correct signals that a new surface had not been integrated:

1. `test_every_composed_operation_keeps_its_adjudicated_boundary` and
   `test_all_composed_operations_have_adjudicated_security_boundaries` — the composed
   inventory is pinned at 361 operations and five new ones arrived. Re-pinned to 366
   after diffing: all five classify `firebase_bearer`, **zero** existing operations
   changed classification, so the diff is purely additive.
2. `test_no_page_passes_a_literal_path_to_api_request` — the console built a sub-path
   with a page-local template literal. Replaced with `weaverApproval` /
   `weaverApprovalDecision` in `lib/endpoints.ts`, the house derivation pattern, so the
   path cannot drift from the registry.

## 7. What this does not claim

1. **Not attestation.** `origin="human"` is recorded because the server observed an
   authenticated principal decide. That is stronger than D1's writer-asserted field
   (the browser cannot set it) and still **not** proof a human was present. In
   dev-mode `require_auth` decodes unverified tokens (`api/auth.py:421-444`), so the
   claim is weaker there still. **G08–G11 remain open.**
2. **No execution.** Approving mints authority; it does not run anything, create a
   branch, push, or open a PR. The response carries `executed: false` and the surface
   states it. D5.
3. **No merge, deployment or acceptance.** Nothing was pushed.
4. **The UI's `Govern` hint is advisory.** It disables a button the server would
   refuse anyway; it enforces nothing.
5. **The checkout must already exist** at `WEAVER_CHECKOUT_ROOT/<owner>/<repo>`.
   Provisioning that is D5's business.

## 8. Residuals

- **Nothing calls the surface from Arkana's conversation yet.** The capability is
  reachable at `/api/weaver/approvals` and in the Weaver console, but a conversation
  turn does not yet produce a preview. That is the transport between the agent and
  the approval, and it is not built.
- **Execution is not wired to an approval.** `weaver/session.py::execute` still takes
  an `authorization_store` that no production caller passes (recorded at D2).
- **`ew_approval_requests` grows without pruning.** Expired rows are marked `EXPIRED`
  on an approval attempt, but nothing sweeps them. Bounded by human-driven volume; a
  sweep is a later concern.

## 9. Next

D5 — branch and PR publication, now that an authorization can be obtained by a human
decision rather than a fixture. D4 (forge-path disposition) and D6 (push-to-main
contract) remain separate.
