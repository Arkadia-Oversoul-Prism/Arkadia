> **Status:** implemented — see `IMPLEMENTATION.md` for what was changed,
> measured, and deliberately not done.

# Phase 6 — D4/D5 reconnaissance: containment and the write envelope

**Status:** reconnaissance and plan. No implementation in this change.
**Base:** `feat/arkadia-one-governed-campaign` @ D3 (`c40ee96c`).
**Supersedes:** nothing. Corrects the milestone tracker below.

---

## 1. Tracker correction — the six decisions are not the workload

| Item | Status | Evidence |
|---|---|---|
| D1 — authorization separate from PassSpec | **implemented** | `fa598941` |
| D2 — identity continuity | **implemented** | `03ff117b` |
| D3 — persisted preview + Govern approval | **implemented** | `c40ee96c` |
| D4 — contain ungoverned mutation paths | **reconnaissance** | `D4-CONTAINMENT.md` |
| D5 — authorization-backed write envelope | **reconnaissance** | `D5-WRITE-ENVELOPE.md` |
| D6 — branch and PR publication | **not started** | — |
| **Production authorization-store wiring** | **already satisfied — and this was mis-stated** | §2 |
| **Conversation-to-authorization transport** | **not wired** | §3 |

Two of these were tracked as future work and are not the same kind of item. One is smaller
than believed; one is larger.

## 2. Correction: the "execution-store gap" is not a fail-open hole

The carried-forward premise was that `weaver/session.py::execute` receiving no production
`authorization_store` leaves a gap that must be closed deliberately. Measured, it is the
opposite, and the difference matters:

`weaver/execution_authorization.py:295`:

```python
if store is None:
    from .enterprise_orchestration import EnterpriseOrchestrationStore
    store = EnterpriseOrchestrationStore()
```

A `None` store does **not** skip validation. It constructs the canonical store and resolves
the authorization there. Proven end-to-end rather than read: minting a real authorization
into the canonical store and calling `validate_execution_authorization(spec, store=None)`
resolved it —

```
RESOLVED with store=None -> authorization auth-d8ba3a34c09d4449b3601dee6cef1350 == minted: True
```

**Consequences, stated precisely:**

1. **There is no parallel authorization state**, and the mechanism that prevents one is the
   default itself. An in-memory substitute would have to be *passed in*; the default path is
   the canonical store. The requirement "consume the same authorization record D3 created, no
   in-memory substitute" is therefore already structurally satisfied.
2. **The production governed path already consumes D3's record with zero wiring.**
   `solspire/console_router.py:1549` → `project_execute_governed` →
   `solspire/project_execution.py::execute_project_patch` → `weaver/execution.py::execute_patch`
   → `validate_execution_authorization`, and no caller in that chain passes a store. A D3
   authorization is directly usable by it.
3. **The real residuals are different, and both are D5's:**
   - `weaver/session.py::execute` and `execute_approved_proposal` have **zero** callers
     outside `weaver/` and tests (`grep -rn "session.execute\|execute_approved_proposal"
     api/ solspire/ lab/` → no matches). The governed path exists and is unreachable.
   - The **adapter** path (`EngineeringWorker` → `LocalRepositoryExecutionAdapter`) takes no
     authorization input at all — see D4 path 3.

So the correction is: nothing needs "wiring" to make the boundary read the canonical store.
What is missing is **a caller** and **an envelope**. D5 addresses both.

## 3. Conversation transport is larger than one integration step

`POST /api/commune/resonance` (`api/main.py:1152`) is **anonymous-capable** — it declares no
`require_auth` dependency, and `_get_current_user` is called optionally for key selection
only. It accepts `project_id` from the body (`:1161`) and passes it to the oracle spine
(`:1225`, `:1354`, `:1366`) for **memory and context scoping only**.

There is **no tool dispatch** in `api/oracle_spine.py` (`grep -n "tool_call\|tools=\|function_call\|tool_use"`
→ 0 matches). A conversation turn cannot currently propose, request, or execute work.

Therefore conversation transport is not a thin client of D3 — it needs three things that do
not exist: an attributable subject on the route, an intent→specification step, and a message
carrying a reviewable proposal. §4 fixes the contracts so it is not designed at the end.

## 4. Contracts D4/D5 establish for the conversation

These are the seams the transport will consume. Defining them now is what prevents the
conversational interface becoming a separate integration project.

| Contract | Shape | Why now |
|---|---|---|
| `propose_engineering_change(subject, project_ref, session_ref, intent) -> preview` | Returns the persisted preview + request id; **never executes** | The conversation's only route into authority. One function, no second path. |
| Repository resolution | From `project_repositories` declarations for `project_ref`, surfaced to the human for explicit selection | "No implicit repository" — the Arkadia repo must never be assumed |
| Project binding | `project_ref` must be owned by `subject` | D3 already enforces it at preview (`_require_owned`) |
| Decision | `POST /api/weaver/approvals/{id}/approve` under `Govern` | Already exists; the conversation must not add a second approval route |
| Execution | `validate_execution_authorization` → adapter envelope | D5 |
| Publication | D6 | — |

The conversation surface must **not** gain its own approval endpoint, its own store, or an
implicit "the assistant already decided" step.

## 5. The finish-line test

The measure of progress, stated once so every slice can be scored against it:

> In an ordinary project conversation, the user asks Arkana to implement a bounded change.
> Arkana identifies the **explicitly attached** repository, presents the exact proposed work,
> waits for `Govern` approval, executes under **that** authorization, runs tests, and returns
> a real GitHub PR link.

With three invariants that are tested as **negative controls**, not asserted in prose:

| Invariant | Negative control |
|---|---|
| No hidden approvals | A conversation turn cannot execute without a stored approval row in `APPROVED` state, even when the model says the user approved |
| No implicit repository | With no `project_repositories` row, preview is refused (`APPROVAL_REPOSITORY_NOT_DECLARED`) — the Arkadia repo is never a fallback |
| No autonomous merge | Nothing in the path can merge; `ForbiddenMergeAdapter` and GOV-04 remain the boundary |

Mapped to gates: D4 makes the *bypasses* impossible; D5 makes the *authorized write* the only
write; D6 makes *publication* production-real; transport makes it *conversational*.

## 6. Recommended sequence

```
D4 (contain)  →  D5 (envelope + caller)  →  conversation transport  →  D6 (branch + PR)
```

D4 first because an envelope is worthless while a bypass exists. Transport after D5 because it
needs a working `propose_engineering_change` to call, not a stub. D6 last because it is the
only slice that must reach GitHub, and it is the one that benefits most from everything beneath
it being real.

## 7. Documents

- `D4-CONTAINMENT.md` — the four ungoverned paths, verified at this revision, with dispositions.
- `D5-WRITE-ENVELOPE.md` — the envelope, the caller, and the decision gates.
