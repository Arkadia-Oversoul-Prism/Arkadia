# D3 — the authorization capability: reconnaissance and implementation plan

**Status:** PLANNING ONLY. No implementation in this commit.
**Base:** `03ff117b` (D2) on `feat/arkadia-one-governed-campaign`.
**Directive:** the console cannot create an authorization. That is the next
integration boundary. D4–D6 stay separate.

**The boundary that governs this phase, stated once:** the browser must never
submit `origin="human"` (or a scope, an actor, or a subject) as evidence of a
human decision. The server derives the actor from authenticated identity and
records the decision itself.

---

## 1. Reconnaissance

### 1.1 What already exists

| Component | Fact | Evidence |
|---|---|---|
| Authority chain | `ew_authority_events` → `ew_authorizations` → `ew_execution_attempts` → `ew_evidence` → `ew_verifications`, all subject-scoped | `weaver/enterprise_orchestration.py:101-130` |
| Mint primitives | `store.proposal()`, `store.authority_event()`, `store.authorize()` | `enterprise_orchestration.py:432,444,459` |
| Causal binding | `authorize()` refuses unless the authority event's `correlation_id` equals the proposal's | `enterprise_orchestration.py:459-475` |
| Subject binding | `authorize()` refuses unless proposal *and* authority event belong to `subject` | same |
| Action vocabulary | authority event action must be `AUTHORIZE` or `APPROVE_PROPOSAL` | same |
| Enforcement | K15/K3 resolve the referenced authorization; D2 adds identity + checkout binding | `weaver/execution_authorization.py` |
| Auth | `require_auth` → 401; profile carries `uid`, `role`, `access_level` | `api/auth.py:446` |
| Governance vocabulary | `GOVERN_ROLE = "Flamekeeper"`, `SOVEREIGN_ACCESS_LEVEL = 3`, `_has_govern_authority()` | `api/approval_routes.py:108-130` |
| Existing approval gate | `/api/approvals` (+`request`, `{id}/approve`, `{id}/reject`), `require_auth`, Govern-gated, **self-approval prohibited**, decision ≠ execution, in-memory | `api/approval_routes.py` |
| Console surface | read-only approval ledger; "the surface shows where an approval sits; it never advances it" | `web/arkadia_console/src/components/weaver/ApprovalLedger.tsx` |

### 1.2 What is missing

1. **Nothing mints an engineering authorization for a user.** The only non-test
   callers of the *enterprise store's* `authority_event`/`authorize` are
   `simulate_eden_supplier_path()` (a simulation, `enterprise_orchestration.py:1041`)
   and `solspire/eden_ops.py` (the EDEN-OPS-02 flow). (`solspire/voice_router.py:242`
   calls `voice_pipeline.authorize()`, a different object with a different
   contract.) There is no general "create an authorization" surface.
2. **No durable record of what the human was shown.** `ew_proposals` stores
   `objective`, `rationale`, `recommended_actions`, `tool_selections` — none of
   which can hold a `PassSpec` without semantic abuse. The authorization's
   `scope` stores only `spec_hash`. So an approval cannot currently be
   *reviewed* before it is *decided*, nor re-read afterwards as "what was
   approved".
3. **No HTTP surface** for engineering authorization at all.
4. **No UI** to present a spec and decide on it.

### 1.3 The two approval concepts, and why D3 must not make a third

`api/approval_routes.py` is a **tool-call** gate: an agent requests, a human
decides, the queue is in-memory, and self-approval is prohibited because the
requester is the agent's subject.

Engineering authorization is a different act: the **human** is the requester
(they asked Arkana for the work) and the **human** is the decider. Copying the
no-self-approval rule would forbid the normal case ("fix this in my project").
Copying the in-memory queue would put an authority record in process memory,
which contradicts everything D1/D2 established.

So D3 adds a third *surface* but not a third *authority system*: it writes to
the same `ew_*` chain that K15/K3 already enforce, and it reuses
`require_auth` + the `Govern` vocabulary rather than inventing a permission
model.

### 1.4 The binding available to build on

`store.authorize()` already refuses a proposal/authority-event pair that is not
causally bound and not subject-matched. D3's mint path therefore does not need
to re-implement those invariants — it must satisfy them.

---

## 2. Design

### 2.1 Two-step, durable, server-authoritative

```
POST /api/weaver/approvals            (preview — NO authority)
  -> server builds PassSpec + scope from request inputs
  -> persists ew_proposals row (PROPOSED) + ew_approval_requests row (PENDING)
  -> returns request_id, the exact spec, the exact scope, digest, expires_at

POST /api/weaver/approvals/{id}/approve   (explicit human act)
  -> server reloads the STORED request (never a client-submitted spec)
  -> verifies PENDING, not expired, decider entitled
  -> mints HumanAuthorityEvent(origin="human", actor=<authenticated uid>,
                               correlation_id=<proposal correlation>)
  -> mints Authorization(scope=<the STORED scope>)
  -> marks request APPROVED, records authorization_id
  -> returns authorization_id (+ the stored spec for display)

POST /api/weaver/approvals/{id}/decline   (explicit human act, no authority)
GET  /api/weaver/approvals                (owner-scoped list; Govern sees all)
GET  /api/weaver/approvals/{id}           (owner-scoped detail: what was shown)
```

Why persist rather than re-submit: the client never sends a spec at approve
time, so there is nothing to tamper with, and the record of "what the human was
shown" survives the request. A digest-only design would also work (bind
`spec_content_hash` + the three D2 identities), but it makes the audit trail a
recomputation rather than a record.

### 2.2 What the server derives, and what the client may send

| Value | Source | Client may set? |
|---|---|---|
| `subject` | `require_auth` → `user["uid"]` | **no** |
| `origin` | server, `"human"` | **no** |
| `actor` | `user["uid"]` | **no** |
| `scope` | `build_engineering_scope(spec, ...)` server-side | **no** |
| `spec_hash` | `spec_content_hash(spec)` server-side | **no** |
| `correlation_id` | server | **no** |
| `base_sha` | `current_head(repo_root)` server-side (not client-supplied) | **no** |
| objective, paths, tests, non-goals | request body | yes (they describe the work) |
| `project_ref`, `repository`, `session_ref`, `checkout_ref` | request body | yes, but validated: `project_ref` must exist and be owned by the subject; `repository` must match a `project_repositories` declaration |

`base_sha` from the server is important: a client-supplied `base_sha` would let
the approval be bound to a commit that is not the one being executed.

### 2.3 Refusal codes (additive)

`APPROVAL_REQUEST_INVALID`, `APPROVAL_PROJECT_UNKNOWN`,
`APPROVAL_PROJECT_NOT_OWNED`, `APPROVAL_REPOSITORY_NOT_DECLARED`,
`APPROVAL_NOT_FOUND`, `APPROVAL_ALREADY_DECIDED`, `APPROVAL_EXPIRED`,
`APPROVAL_SELF_DECISION_PROHIBITED` (only if the chosen policy requires a
distinct decider), `AUTHORIZATION_DECISION_NOT_PERMITTED`.

### 2.4 Expiry

A pending approval expires (default 24 h, stored `expires_at`). Approving an
expired request refuses `APPROVAL_EXPIRED`. An authorization minted from a
request inherits its own `expires_at` (the `authorize()` parameter), so a stale
approval cannot be spent later.

---

## 3. Files

### New

| File | Purpose |
|---|---|
| `weaver/authorization_service.py` | The single server-side mint path. No HTTP, no FastAPI import. `request_approval()`, `approve()`, `decline()`, `list_requests()`, `get_request()`. Owner-scoped reads. |
| `api/authorization_routes.py` | Thin HTTP surface: `require_auth` + Govern check, JSON in/out, refusal → HTTP status mapping. |
| `tests/test_authorization_capability.py` | The tests in §6. |
| `web/arkadia_console/src/components/weaver/ExecutionAuthorization.tsx` | Review surface: shows the exact spec + scope, then decides. |

### Modified

| File | Change | Budget risk |
|---|---|---|
| `weaver/enterprise_orchestration.py` | Add `ew_approval_requests` table to `_ensure_schema`; add store methods (`approval_request`, `approval_requests`, `decide_approval_request`). | none (not budgeted) |
| `api/main.py` | **2 lines**: `from api.authorization_routes import router as _authorization_router` + `app.include_router(_authorization_router)`. **No logic.** | **2578/2600 — 22 lines of headroom. This is the only permitted change.** |
| `api/approval_routes.py` | Add a public `has_govern_authority(user)` alias so the new module imports the policy instead of copying it. | none |
| `web/arkadia_console/src/lib/endpoints.ts` | Add the five endpoints. | none |
| `docs/.../CP102-G07_COLLISION_REGISTER.md` | Append-only D3 disposition. | none |

### Explicitly not modified

`api/main.py` beyond the two lines above; `weaver/git_ops.py`;
`weaver/session_kernel.py`; `weaver/contracts.py`; `weaver/authorization_ladder.py`;
`weaver/execution_authorization.py` (D2's enforcement is already the consumer).

---

## 4. Data model

```sql
CREATE TABLE IF NOT EXISTS ew_approval_requests (
    id TEXT PRIMARY KEY,
    subject TEXT NOT NULL,              -- the requester (authenticated uid)
    proposal_id TEXT NOT NULL,          -- ew_proposals.id, causally bound
    correlation_id TEXT NOT NULL,       -- shared with the proposal + authority event
    project_ref TEXT NOT NULL,
    repository TEXT NOT NULL,
    session_ref TEXT NOT NULL,
    checkout_ref TEXT,                  -- canonical path when the repo has no origin
    spec TEXT NOT NULL,                 -- the exact PassSpec JSON the human was shown
    scope TEXT NOT NULL,                -- build_engineering_scope() output
    digest TEXT NOT NULL,               -- sha256 over spec + identities, for display integrity
    state TEXT NOT NULL,                -- PENDING | APPROVED | DECLINED | EXPIRED
    created_at REAL NOT NULL,
    expires_at REAL,
    decided_at REAL,
    decided_by TEXT,
    authorization_id TEXT,              -- set on APPROVED
    FOREIGN KEY(proposal_id) REFERENCES ew_proposals(id)
);
```

Additive `CREATE TABLE IF NOT EXISTS` in the existing schema script — no `ALTER`,
no migration of existing rows, no rewrite of `ew_proposals`.

---

## 5. UI

`ExecutionAuthorization.tsx` follows the existing ledger's philosophy — it
shows, it does not auto-advance:

1. Lists the caller's pending requests (`GET /api/weaver/approvals`).
2. On select, renders the **exact** stored spec: objective, project, repository,
   session, checkout, allowed paths, forbidden paths, required tests, operations
   derived from the spec, base SHA, expiry.
3. Two explicit buttons: **Authorize** / **Decline**. No optimistic state; the
   surface re-reads after the decision.
4. Displays the returned `authorization_id`, and states plainly that authorizing
   is not executing.
5. If the caller lacks `Govern`, the decision buttons are disabled with the
   reason, rather than failing at the server.

---

## 6. Tests (`tests/test_authorization_capability.py`)

Each positive control paired with a negative control; each guard proven to bite.

| # | Test | Property |
|---|---|---|
| 1 | preview creates a PENDING request and mints **no** authority | `ew_authority_events` and `ew_authorizations` counts unchanged |
| 2 | preview stores the exact spec it returned | stored JSON == returned JSON |
| 3 | approve mints a human-origin authority event | `origin == "human"`, `actor == uid` |
| 4 | approve mints an authorization whose scope equals the stored scope | scope equality |
| 5 | the minted authorization passes `validate_execution_authorization` with the stored spec | end-to-end D1+D2 acceptance |
| 6 | **negative:** a client-supplied `origin`/`actor`/`subject` in the body is ignored | request body cannot override the authenticated actor |
| 7 | **negative:** a client-supplied `scope` or `spec_hash` is ignored | scope is recomputed |
| 8 | **negative:** approve of another subject's request is refused (or invisible) | owner scoping |
| 9 | **negative:** double approve refused `APPROVAL_ALREADY_DECIDED` | idempotence |
| 10 | **negative:** expired request refused `APPROVAL_EXPIRED` | expiry |
| 11 | **negative:** unauthenticated request → 401 | `require_auth` |
| 12 | **negative:** authenticated but non-Govern decision → 403 | policy |
| 13 | **negative:** decline mints no authority | counts unchanged |
| 14 | **negative:** `project_ref` not owned by the subject refused | cross-project |
| 15 | **negative:** `repository` not declared for the project refused | declaration check |
| 16 | **negative:** `base_sha` cannot be client-supplied | server resolves HEAD |
| 17 | mutation control: stubbing the actor derivation to a constant reddens #6 | the guard is live |

### Acceptance criteria

- `python -m pytest tests/test_authorization_capability.py -q` → all pass.
- A full local round trip: preview → approve → `PassSpec.from_dict(stored_spec)`
  with `authorization_ref`/`subject_ref` set → `validate_execution_authorization`
  returns the authorization. This is the D3 acceptance: **an authorization
  created through the console is accepted by the boundary that enforces it.**
- Full suite: zero new failing nodes vs `03ff117b` (baseline set: 3F + 1E).
- `tests/architecture` 11 passed; CP10 judge PASS; `api/main.py` ≤ 2580 lines.

---

## 7. Decision gates — sovereign judgment required before implementation

These are authority-model decisions. They are named, not decided.

### Gate D3-1 — who may decide an engineering authorization?

| Option | Consequence |
|---|---|
| **(a) `Govern` only** (Flamekeeper / `access_level >= 3`) — *recommended, narrowest* | Consistent with `api/approval_routes.py`; cannot widen authority; blocks ordinary project owners from authorizing their own work. |
| (b) the authenticated project owner | Natural for project-scoped work; widens who can trigger consequential writes. |
| (c) Govern **or** project owner | Most usable; the widest of the three. |

Recommendation: **(a)**, because it is the only option that cannot widen the
authority surface, and it reuses a policy the repository already declares. The
choice is one function in `weaver/authorization_service.py`, so switching later
is a bounded change, not a redesign.

### Gate D3-2 — is an additive table in the canonical authority store acceptable?

`ew_approval_requests` is a new table in the same DB as `ew_*`. It is additive
(`CREATE TABLE IF NOT EXISTS`), touches no existing row, and is required for
"review before deciding" plus a durable record of what was shown.

Alternative if refused: digest-only approval (no table), accepting that the
audit trail is a recomputation and that the pending request does not survive a
restart.

---

## 8. Non-goals — what D3 must not claim

1. **No execution.** D3 ends at "an authorization exists and the boundary
   accepts it". Branch creation, push and PR publication are D5; the push-to-main
   contract is D6.
2. **No attestation.** `origin="human"` is recorded by the server because the
   server observed an authenticated principal decide. That is a stronger claim
   than D1's writer-asserted field (the server, not the browser, sets it), but it
   is still **not** cryptographic attestation of a human, and it is weaker still
   in dev-mode where `require_auth` decodes unverified tokens
   (`api/auth.py:421-444`). G08–G11 remain open.
3. **No merge, no deployment, no acceptance.**
4. **No change to K15/K3.** They already enforce; D3 only supplies records they
   accept.

---

## 9. Sequence

```
D3 (this plan)  authorization capability
   |            requires: D1 enforcement (done), D2 identity (done)
   v
D5              branch + PR publication  (execution wiring, PR creation)
   |
   v
D6              push-to-main contract
D4              forge-path disposition (independent)
```

D3 unblocks D5 by making `authorization_ref` obtainable through a real human
decision rather than a test fixture.

## 10. Next action

Await sovereign decision on Gate D3-1 and Gate D3-2, then implement §3–§6 as one
commit.
