# D4 — contain and adjudicate the ungoverned mutation paths

**Status:** reconnaissance + plan. No implementation.
**Base:** `c40ee96c` (`feat/arkadia-one-governed-campaign`).

The Phase 6 authority reconciliation identified three ungoverned mutation paths. Re-verified
at this revision (line numbers had drifted), and a **fourth** was found that the original
inventory did not classify. All four are recorded here by name.

---

## 1. Verified inventory

| # | Path | Location (verified) | Reachable in production? | Gate today | Can reach a remote? |
|---|---|---|---|---|---|
| 1 | Forge image push | `api/main.py:748` `_push_image_to_github`, called `:1414` in `POST /api/forge` | **yes**, via route | sovereign key, `hmac.compare_digest` | **yes** — GitHub Contents API |
| 2 | `push_current()` | `weaver/git_ops.py:140` | **no** — dead | none (docstring only) | would, if called |
| 3 | Live adapter working-tree writes | `weaver/execution_adapter.py:263` `default_adapter` → `weaver/engineering_worker.py:77` | **yes**, via hourly CI | env var `ARKADIA_ENGINEERING_LIVE_ADAPTER` | **no** — `contents: read` |
| 4 | Reviewed-patch gate | `solspire/project_execution_boundary.py:144` `require_reviewed_patch(approved: bool, ...)` | **yes**, via console route | **caller-supplied boolean** | no — readiness only |

### Path 1 — forge push

Writes `forge/<filename>` to `GITHUB_REPO` on `GITHUB_BRANCH` using the **deployment token**
(`GH_HEADERS()` → `github_corpus.headers()`, `api/main.py:499`). It is gated by a sovereign key
in the environment, which is a real check — but it is a **service capability**, not a
human-origin authorization, and it is scoped to neither a project nor a repository selection.
It produces no evidence record and crosses none of K15/K3.

Blast radius is bounded by construction: fixed repository, fixed branch, fixed `forge/` prefix.
The write carries the *service* identity, so it is not attributable to a person.

### Path 2 — `push_current`

An unguarded `git push`. Its docstring says "Requires explicit authorization"; nothing checks
one. It is **imported** at `weaver/session_kernel.py:12` and **never called** (`grep -rn
"push_current"` → the import, the definition, and two tests that assert it is *absent* from
tool surfaces). Dead today; a trap the moment a runtime imports `git_ops` for convenience.

### Path 3 — live adapter

`EngineeringWorker.__init__` (`weaver/engineering_worker.py:77`) selects
`default_adapter(live=live)` where `live` is only `os.environ.get(LIVE_ADAPTER_ENV)` (`:34`).

This is reachable: `.github/workflows/arkadia-engineering-scheduler.yml` runs hourly
(`cron: "0 7-17 * * *"`, 11×/day), imports `EngineeringWorker` (`:104-108`) and
`run_delivery_cycle` (`:148`), and supplies the flag from a **repository variable**
(`ARKADIA_ENGINEERING_LIVE_ADAPTER`, `:92`, `:142`) — a repository-admin setting.

An environment variable is a **capability**, not an **authorization**: it is process-wide,
project-blind, person-blind, and never expires. It also cannot be revoked per task.

The saving grace is measured, not assumed: the job declares `permissions: contents: read`
(`:42-43`) and contains no `git push`. Live writes land in an **ephemeral runner workspace**
and cannot publish. So the exposure today is "the CI container", not the repository.

### Path 4 — the caller-supplied `approved` boolean *(newly classified)*

`solspire/project_execution_boundary.py:144`:

```python
def require_reviewed_patch(*, approved: bool, expected_base_digest, observed_base_digest,
                           changed_paths, allowed_paths) -> tuple[str, ...]:
    if not approved:
        raise BoundaryError("canonical persistence requires explicit human approval")
```

`approved` defaults to `True` at `solspire/weaver_bridge.py:128`, and the console route passes
it straight from the request body: `project_bind_patch_approval(pdata, body.patch,
body.pass_spec, approved=body.approved)` (`solspire/console_router.py:1537`).

**This is not a bypass, and saying so precisely matters.** That call only computes a
`readiness` reading (`weaver_bridge.py:134-137`); it executes nothing. Actual execution
(`console_router.py:1549` → `project_execute_governed` → `execute_project_patch` →
`execute_patch`) still passes through `validate_execution_authorization`, which refuses a spec
without a resolvable, human-origin `authorization_ref` — a value a client cannot forge because
it is resolved subject-scoped from the canonical store.

It is nevertheless a **defect of contract**: it manufactures an object called an "approval"
whose `approved` field the client sets, in a system whose whole point is that approval is a
durable record. It is the same two-concepts confusion D3 §1.3 identified, in a third place.

---

## 2. Adjudication

Ranked by what they can actually do, not by how alarming their names are.

| Path | Verdict | Rationale |
|---|---|---|
| 1 forge push | **contain** (highest real risk) | The only ungoverned path that reaches a remote, and it writes with the service identity |
| 2 `push_current` | **delete** | Dead code whose only function is to be a future accident |
| 3 live adapter | **envelope** | Ungoverned writes, but cannot publish today; fixed by D5 |
| 4 `approved: bool` | **rename** | Not a bypass; a naming defect that implies authority it does not carry |

## 3. Plan

### D4-A — delete `push_current` (2 lines removed)

Remove the function and its import (`weaver/session_kernel.py:12`). `commit_and_push` remains
the single push primitive and is the one K3 governs.

Tests: `tests/test_weaver_k2.py:36` and `tests/test_weaver_k3.py:97` already assert
`push_current` is absent from tool surfaces; extend to assert the symbol is gone from
`weaver.git_ops`, so its reintroduction is a failing test rather than a silent capability.

### D4-B — rename the boolean (contract clarity, no behaviour change)

`require_reviewed_patch(approved=...)` → the parameter and the object it produces must stop
being called "approval". Recommended: `readiness_acknowledged: bool`, producing a
`ReadinessReading`, with the docstring stating that it is **not** an authorization and that
execution requires an `authorization_ref` resolved at the boundary.

Alternative (rejected, recorded): bind it to a real authorization. Rejected because it would
make one gate redundant with the boundary and give two places to keep consistent — the failure
mode D3 §1.3 already documents.

This changes an API (`project_bind_patch_approval`, `build_patch_approval`) used by
`solspire/console_router.py:1537` and its tests. **Decision D4-2 required.**

### D4-C — contain the forge push (decision required)

Options, with the trade-off stated:

| Option | Effect | Cost |
|---|---|---|
| **C1 — delete** | Removes an ungoverned write entirely | Loses the art-forge publishing feature |
| **C2 — route through the capability** | `POST /api/forge` previews a one-file spec, a `Govern` principal approves, execution pushes | Real authorization + evidence; forge becomes slower and needs a human per image |
| **C3 — record and keep** | Keep as a documented service-level capability under the sovereign key; register it as accepted debt | Zero work; the ungoverned path stays |

**Recommendation: C2**, because it is the smallest use of D3 that already exists and it gives
the feature an evidence trail it currently lacks. C3 is defensible only if the forge is
declared a *service* action outside the product's authority model — which is a sovereign
decision, not an engineering one.

**Decision D4-1 required.**

### D4-D — the envelope for path 3 is D5

Not duplicated here. `D5-WRITE-ENVELOPE.md` adds the authorization input and derives the
adapter's allowlist from the authorization's scope.

---

## 4. What D4 does not do

- Does not touch `forge/` deployment configuration, the sovereign key, or any route behaviour.
- Does not change K15/K3.
- Does not modify the canonical store.
- Does not decide the forge disposition — it is a sovereign decision (D4-1).

## 5. Acceptance criteria

| Criterion | Test |
|---|---|
| `push_current` cannot be reached | `git_ops` has no attribute `push_current`; no module imports it |
| No object named "approval" is client-settable | `require_reviewed_patch` no longer accepts an `approved` boolean; grep finds no `approved=body.` |
| Forge is either governed or recorded | Depends on D4-1: a test asserting `POST /api/forge` refuses without an APPROVED request, **or** a register entry naming it as accepted debt |
| No new ungoverned write appears | A scan test asserts every repository-writing call site is one of the recorded set |
