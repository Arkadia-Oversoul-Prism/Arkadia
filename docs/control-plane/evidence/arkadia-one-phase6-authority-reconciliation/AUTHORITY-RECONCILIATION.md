# Phase 6 — Authority contract reconciliation and implementation gate

**Branch:** `feat/arkadia-one-governed-campaign`
**Base:** `f57002cf` (Phase 6 readiness audit)
**Status:** reconciliation and planning only. **No code was modified.** Nothing below is
implemented, and implementation must not begin until the decisions in §6 are ratified.

---

## 0. Correction of the Phase 6 readiness audit

The readiness audit (`f57002cf`) stated that `PassSpec → K15 → K3` is *"named in six places and
implemented in none."* **That claim was wrong and is withdrawn.**

The audit searched for `def k15`, `class K15`, `k15_gate` and their K3 equivalents. The stages
are implemented as **modules labelled in their docstrings**, not as symbols named after their
stage numbers:

| Stage | Module | Docstring label |
|---|---|---|
| K0 / K0.1 | `weaver/autonomy/guard.py`, `weaver/pass_spec.py`, `weaver/session_kernel.py`, `weaver/agent.py`, `weaver/recursive.py` | `WEAVER-K0`, `WEAVER-K0.1` |
| K1 | `weaver/recon.py`, `weaver/context/__init__.py` | `WEAVER-K1` |
| K2 | `weaver/provider.py` | `WEAVER-K2` |
| K3 | `weaver/plan.py`, `weaver/transaction.py` | `WEAVER-K3` |
| K5 | `weaver/proposal.py` | `WEAVER-K5` |
| K6 | `weaver/session.py` | `WEAVER-K6` |
| K7 | `weaver/workbench.py` | `WEAVER-K7` |
| K8 | `weaver/continuation.py` | `WEAVER-K8` |
| K9 | `weaver/analysis.py` | `WEAVER-K9` |
| K10 | `weaver/evidence.py` | `WEAVER-K10` |
| K11 | `weaver/engineering_plan.py` | `WEAVER-K11` |
| K12 | `weaver/verification.py` | `WEAVER-K12` |
| K13 | `weaver/implementation.py` | `WEAVER-K13` |
| K14 | `weaver/patch.py` | `WEAVER-K14` |
| **K15** | **`weaver/execution.py`** | `WEAVER-K15` |

`weaver/` contains 56 modules and **14 stage tests** (`tests/test_weaver_k0.py` … `test_weaver_k15.py`).
The correct statement is: **implemented, tested, and not reachable from the HTTP console.**

The `api/main.py` reachability claim stands: `grep -rn include_router api/ solspire/ | grep -i weaver`
returns nothing, and no module in `weaver/` defines an `APIRouter`.

---

# DELIVERABLE 1 — Contract and transition map

## 1.1 Complete inventory

**Definitions (the contract itself)**

| Artifact | Location | Content |
|---|---|---|
| Non-collapse vocabulary | `lab/engineering_lab/contracts.py:20,43-45` | `PREPARATION != PASSSPEC != K15 != K3`; ordered pairs `(PREPARATION,PASSSPEC)`, `(PASSSPEC,K15)`, `(K15,K3)` |
| Canonical chain | `architecture/ATLAS.md:70-72` | `Objective → Weaver Recon → Analysis → Proposal → PassSpec → K15 → K3 → Verify → Git publication` |
| Mutation boundary | `architecture/ATLAS.md:74` | "The canonical engineering mutation boundary remains K15 → K3." |
| Collision register | `architecture/control-plane/CP102-G07_COLLISION_REGISTER.md:3` | **G07: PassSpec → human authorization = 🔴 collision, resolution `UNRESOLVED`** |
| Collision summary | `architecture/ATLAS.md:218` | "the current semantics still collapse PassSpec into human authorization and no human-origin authority-event provenance primitive has been established" |
| Capability ladder | `weaver/authorization_ladder.py:38-90` | ADA-001: nine ranked capabilities; agent may hold 3,4,5; human-only 1,6,7,8,9 |
| Stage doctrine | `weaver/execution.py:3-4` | "PATCH ≠ AUTHORIZATION. K3 remains the sole mutation path. No second write/commit/push engine." |
| PassSpec doctrine | `weaver/pass_spec.py:3` | "Model output is never treated as authorization." |
| Evidence doctrine | `weaver/evidence.py:3` | "EVIDENCE ≠ AUTHORIZATION." |

**Refusal messages (the enforcement surface)**

| Refusal | Location | Text |
|---|---|---|
| Executor validation | `solspire/execution_runtime.py:112-115` | `PermissionError` |
| Executor dispatch | `solspire/execution_runtime.py:244-252` | "Engineering mutation is disabled in SolSpire ExecutionRuntime; use the governed Weaver K15 → K3 path." |
| GitHub commit | `solspire/tools_github.py:85-104` | `{"code": "MUTATION_DISABLED"}` |
| Lab sandbox | `lab/engineering_lab/sandbox.py:387` | "mutation must cross the governed boundary (PassSpec -> K15 -> K3)" |
| Lab runtime | `lab/engineering_lab/runtime.py:749` | "repository mutation is GATE L2 and must cross PassSpec -> K15 -> K3" |
| Lab tools | `lab/engineering_lab/tools.py:7`, `agent_loop.py:14` | same boundary |
| Project canvas | `api/lab_routes.py:344-347` | 409 "Project canvas v0.1 is read-only" |
| Merge / deploy | `weaver/execution_adapter.py:253-260` | `RuntimeError("merge is human-only")` |

**Tests pinning the invariants**

`test_weaver_k0…k15.py` (14 files), `test_convergence_mutation_boundary.py`,
`test_weaver_merge_authority_contract.py`, `test_gov04_bounded_merge_delegation.py`,
`test_console_authority_chain.py`, `test_voice_authority_boundary.py`,
`test_ada001_delivery_authority.py`, `test_solspire_r2_github_mutation.py`,
`test_authority_api_enterprise_boundary.py`, `test_authority_boundary.py`.

`tests/test_weaver_k15.py` blocks on: no PassSpec, no approval, approval/patch mismatch, head
drift, out-of-scope path — and asserts **no second mutation API** (line 152).

## 1.2 Stage contracts

### PREPARATION (console chain, not a Weaver stage)

| Property | Value |
|---|---|
| Producer | `solspire/proposal_manager.py::prepare_execution` (line 550) |
| Route | `POST /solspire/proposals/{id}/prepare-execution` (`solspire/proposal_router.py:160`) |
| Prerequisites | authenticated user; canonical workspace exists; proposal belongs to `subject_ref` |
| Output | `ExecutionPreparation{workspace_ref, status, execution_authorized, auto_merge, auto_deploy, auto_execute, pass_spec_ref, k15_ref, k3_ref}` |
| Decision owner | none — preparation is **not** a decision |
| Declared limit | "Never invokes K15/K3"; "PREPARED means ready for a future human authorization step, not authorized to mutate." |
| Observed values | `execution_authorized`, `auto_*` are **always** False/None; `pass_spec_ref`/`k15_ref`/`k3_ref` are **never populated** (nothing writes them) |

### PASSSPEC (K0.1 — the human authorization object)

| Property | Value |
|---|---|
| Producer | **any caller that constructs the dataclass** — `weaver/pass_spec.py:17` |
| Inputs | `pass_id`, `objective`, `base_sha`, `allowed_paths`, `forbidden_paths`, `required_tests`, `required_builds`, `non_goals`, `commit_required`, `push_allowed`, `publication_required`, `human_approval_required`, `checkpoint_required`, `provider`, `pass_type` |
| Validation | `validate_structure()` (line 34): non-empty `pass_id`/`objective`; `base_sha` ≥ 7 chars; `allowed_paths` non-empty; rejects a `pass_id` containing `self_authorize` |
| Decision owner | **unbound.** No signature, no origin record, no authenticated principal, no store. `validate_structure` cannot distinguish a human-authored spec from a model-authored one. |
| Transitions | → K15 (`execute_patch`) |

### K15 (governed patch execution — orchestration)

| Property | Value |
|---|---|
| Entry | `weaver/execution.py::execute_patch` (line 173) |
| Prerequisites | a `PassSpec`; a `PatchApproval` (`execution.py:22`) bound to `patch_id`, `patch_hash`, `plan_id`, `plan_hash`, `base_head_sha`, `base_origin_sha`, `pass_spec_hash`; `approved=True` |
| Blocks on | no spec, no approval, approval/patch mismatch, head drift, out-of-scope path (`tests/test_weaver_k15.py:70-108`) |
| Output | `ExecutionResult{execution_id, patch_id/hash, plan_id/hash, pass_spec_hash, base_head_sha, base_origin_sha, preflight, mutation, verification, publication, final_status, authorization}` |
| final_status | `PASS` \| `NO_CHANGE` \| `BLOCKED` \| `FAILED` \| `PENDING_PUBLICATION` |
| Delegates | `run_transaction` (K3) — K15 itself performs **no** mutation |
| Decision owner | the holder of the `PatchApproval` |

### K3 (governed Plan → Implement → Verify transaction)

| Property | Value |
|---|---|
| Entry | `weaver/transaction.py::run_transaction` |
| Prerequisites | `PassSpec`; plan derived from or approved against the spec (`require_plan_approval`, `auto_approve_if_spec_is_authorization`) |
| Stages | plan → implement → verify → checkpoint → commit → optional push → remote verify |
| Write decision | `weaver/session_kernel.py:303` `do_push = bool(spec.push_allowed and spec.publication_required)` — **both default `True`** (`pass_spec.py:27-28`) |
| Push mechanism | `weaver/git_ops.py:122` `git push` with **no refspec and no branch guard** |
| Publication oracle | `session_kernel.py:330` `if remote != result_sha` where `remote = current_origin_main()` = `git rev-parse origin/main` |
| Output | `SessionResult{status, stage, changed_paths, tests_run, test_results, checkpoint_path, publication_status, result_sha, remote_sha}` |

### PatchApproval

A dataclass (`execution.py:22-35`) with `approved: bool = True`. It binds approval to exact
hashes — structurally strong — but like PassSpec it carries **no origin record**: nothing
records *who* approved, or when, or under what authority.

## 1.3 Non-collapse map — what each boundary actually asserts

| Boundary | Asserted meaning | Evidence |
|---|---|---|
| `PREPARATION != PASSSPEC` | a locked preparation package is not a machine-readable authorization envelope | `proposal_router.py:162` "Never invokes K15/K3" |
| `PASSSPEC != K15` | an authorization envelope does not itself execute; K15 requires a `PatchApproval` bound to exact hashes | `execution.py:22`, `tests/test_weaver_k15.py:78` |
| `K15 != K3` | orchestration is not mutation; K15 delegates and observes, K3 writes | `execution.py:3` "K3 remains the sole mutation path" |
| `PATCH ≠ AUTHORIZATION` | a proposed patch is not permission to apply it | `execution.py:3` |

**K-numbers are module identifiers, not execution positions.** K15 *calls* K3
(`execution.py` imports `run_transaction`), so numeric order (K3 < K15) is development
sequence, not runtime sequence. The canonical chain in `ATLAS.md:70` lists `K15 → K3`, which is
the runtime order. Any implementation that treats the K-number as a stage index will invert the
chain.

## 1.4 Existing human authorization and govern-authority mechanisms

Four distinct mechanisms exist. They are **not** interchangeable and none of them binds a
PassSpec.

| # | Mechanism | Location | Binds to | Enforced by |
|---|---|---|---|---|
| 1 | Console proposal decision | `proposal_manager.record_decision` | proposal + subject | store |
| 2 | Govern-authority approval | `POST /solspire/authority/proposals/{id}/authorize` (`console_authority_router.py:152` `bind_authorization`) | proposal; govern authority (Flamekeeper / level ≥ 3) | route |
| 3 | Lab session authorization | `lab/engineering_lab/runtime.py:423` `record_authorization` | bounded scope; `originated_by` fixed to `"human"`, **store rejects anything else** (line 449) | store |
| 4 | Weaver session approval | `weaver/workbench.py:106` `approve()` → `session_approve` | workbench session state → `APPROVED` | session state machine |

**The PassSpec is none of these.** It is constructed in-process by whoever calls
`Workbench.execute(spec)` (`workbench.py:127`). The CLI cannot approve at all —
`workbench.py:203-208` prints *"CLI approve requires in-process session; use Python API
Workbench.approve()"* and exits 2. **There is no operator-facing surface that authors a
PassSpec**, and nothing records that a human wrote one.

This is precisely the registered collision CP102-G07, and the repository says so itself:
*"no human-origin authority-event provenance primitive has been established"* (`ATLAS.md:218`),
resolution `UNRESOLVED`, and *"No repair, mechanism selection, authorization redesign, or K15/K3
mutation has been performed by this arc"* (`CP102-G07_COLLISION_REGISTER.md:38`).

## 1.5 Ambiguities and contradictions — reported, not resolved

**A1 — `PASSPASS` does not exist.** The brief names `PASSPASS`. `grep -rni passpass` over the
live tree returns **zero** matches. The repository term is `PASSSPEC`. Treated as a typo; the
`PASSSPEC` contract is used throughout.

**A2 — PassSpec is simultaneously "not authorization" and "the human authorization".**
`pass_spec.py:3` says "Model output is never treated as authorization"; `transaction.py:36-38`
says "Human authorization is the PassSpec"; `ATLAS.md:218` registers the collapse as a live
collision. **The same artifact is the authorizer and the thing that must not be treated as an
authorizer.** Any bridge that routes conversation → PassSpec must pick a side.

**A3 — `push_allowed` defaults to `True`, and there is no branch guard.**
`pass_spec.py:27` (`# K0.1: terminal turns publish by default`) combined with
`git_ops.py:122` (`git push`, no refspec) means a default-constructed PassSpec on a `main`
checkout pushes to `main`. Meanwhile `lab/engineering_lab/contracts.py` lists `"push_to_main"`
in `FORBIDDEN_OPERATIONS`. **Two live contracts disagree about whether pushing to main is
forbidden.** This is not a documentation nit — it is the difference between a PR workflow and a
direct-to-main workflow.

**A4 — The publication oracle assumes the working branch *is* main.** K3 pushes the current
branch, then compares `HEAD` to `origin/main` (`session_kernel.py:330`). On a feature branch
this can never match, so a *successful* branch push is reported `PENDING_PUBLICATION` /
`"unverified"`. K15 then propagates `PENDING_PUBLICATION` as the terminal status
(`execution.py:373-376`). **The chain has no representation of a PR branch**, so the PR workflow
the brief requires cannot currently report success through K3/K15.

**A5 — "Git publication" is the end of the canonical chain; a PR is not in it.**
`ATLAS.md:70` ends at `Git publication`. Opening a pull request is a stage that does not exist
in the canonical chain, in `NON_COLLAPSES`, or in ADA-001's nine capabilities. Adding it is a
**contract extension**, not an implementation detail.

**A6 — ADA-001 has no capability between INDEPENDENT_REVIEW (5) and RELEASE_AUTHORIZATION (6).**
Branch publication and PR creation are not named. An agent may hold 3 (execution), 4
(verification), 5 (review); 6 (release) is human-only. **Whether opening a PR is an agent
execution act or a human release act is not stated anywhere.** The brief requires the agent to
create PRs and forbids autonomous merge; that places PR creation below capability 6, but the
ladder does not say so.

**A7 — `push_current()` claims authorization it does not enforce.** `git_ops.py:140-141`
docstrings "Requires explicit authorization" and then runs `git push` unconditionally. It is
imported by `session_kernel.py:12` and **never called**. A docstring is not an enforcement
point; this function is a latent unguarded push primitive.

**A8 — Two execution seams, one of which is env-var gated rather than authority-gated.**
`weaver/engineering_worker.py:34` selects `default_adapter(live=True)` when
`ARKADIA_ENGINEERING_LIVE_ADAPTER` is truthy. The live adapter writes files
(`execution_adapter.py:242`). It fails closed today only because the worker supplies no
`changes` and no `allowed_paths`, and `path_allowed` returns `False` for an empty allowlist
(`execution_adapter.py:119-121`). **The boundary is a default, not a gate** — any caller that
sets `changes` bypasses the PassSpec entirely.

**A9 — `Proposal`/`ExecutionPreparation` carry no `project_ref`.** Repositories are
project-scoped; the authorizing chain is workspace-scoped. See Deliverable 2.

---

# DELIVERABLE 2 — Identifier continuity map

| # | Identifier | Names | Written by | Read by | Carries project? |
|---|---|---|---|---|---|
| 1 | `project_id` | a SolSpire project | `solspire/project_manager.py` | `repository_access.py:237` `resolve_project_repositories`, `lab_routes.py:886,902` | **is** the project |
| 2 | `project_ref` | the project bound to a Lab session | `api/lab_routes.py:234` (session create body) | `lab_routes.py:880,898,344`, `_require_session_scoped_project_authorization` | yes |
| 3 | `workspace_ref` | the subject's canonical workspace | `get_workspace_manager().get_for_subject(uid)` | `proposal_router.py:166`, `proposal_manager.py:51,711` | **no** |
| 4 | repository declaration | `owner/repo` + branch linked to a project | Phase 4 (`solspire/repository_access.py`) | `observe_branch_access:174` | yes (via `project_id`) |
| 5 | Lab session | bounded execution envelope | `runtime.create_session` | `lab_routes.py` | yes (`project_ref`) |
| 6 | proposal | objective + scope + status | `proposal_manager.create_proposal` | `proposal_router.py` | **no** |
| 7 | execution preparation | locked package | `proposal_manager.prepare_execution` | `proposal_router.py:171` | **no** |
| 8 | authorization decision | approval record | `record_decision` / `bind_authorization` / `record_authorization` | routes + stores | **no** |
| 9 | evidence record | verification/execution evidence | `weaver/evidence.py`, enterprise store, Lab | reports | **no** |
| 10 | `repo_root` | a filesystem path | every K-series call (`pass_spec.py:59` etc., default `"."`) | `git_ops`, `transaction`, `execution` | **no** |
| 11 | `pass_spec_hash` / `patch_hash` / `plan_hash` | content identity of the envelope | `execution.py:60-99` | `PatchApproval`, `ExecutionResult` | **no** |

**Three identifier systems, none connected:**

- **Project system:** `project_id` ↔ `project_ref` ↔ repository declaration. Knows the project and
  its authorized repositories. Reaches the Lab session and read-only execution.
- **Workspace system:** `workspace_ref` ↔ proposal ↔ preparation ↔ authorization decision. Knows
  the subject and the decision. **Cannot name a project.**
- **Path system:** `repo_root` ↔ PassSpec ↔ PatchApproval ↔ K3/K15. Knows a checkout on disk.
  **Cannot name a project, a repository, or a subject.**

**The break points.** To carry a project from conversation to a PR, three links must be added:

1. `proposal.project_ref` — proposal → project (today: absent, `proposal_manager.py:51`).
2. `ExecutionPreparation.project_ref` + `repository_ref` — preparation → the exact repository
   (today: absent, `proposal_manager.py:711`).
3. `PassSpec.project_ref` + `repository_ref` (or a single `authorization_ref` that resolves to
   both) — envelope → project (today: absent, `pass_spec.py:17`).

Link 3 is the one that matters for the brief's "the authorization chain can identify the exact
project and repository throughout execution", and it is the one that touches a sovereign-reserved
surface (K15/K3 / G07).

---

# DELIVERABLE 3 — Mutation-path security assessment

Every repository mutation path in the live tree. "Governed" means the operation crosses
`PassSpec → K15 → K3`.

| # | Path | Location | Governed? | Separately authorized? | Evidence? | Project-scoped? |
|---|---|---|---|---|---|---|
| 1 | Forge image push | `api/main.py:744-757` (`_push_image_to_github`), called at `:1410` inside `POST /api/forge` | **NO** | sovereign key (`X-Sovereign-Key`, `hmac.compare_digest`) | **NO** | **NO** |
| 2 | K3 commit + push | `weaver/git_ops.py:23-122` via `session_kernel.py:304` | **YES** | PassSpec (`push_allowed`, `publication_required`) — **unbound to a human origin** | checkpoint + `SessionResult` | **NO** |
| 3 | `push_current()` | `weaver/git_ops.py:140-147` | **NO** | none enforced (docstring only) | no | **NO** |
| 4 | Working-tree file writes | `weaver/execution_adapter.py:242` | partially — inside the adapter, but reachable via `default_adapter(live=True)` | env var `ARKADIA_ENGINEERING_LIVE_ADAPTER`, not a PassSpec | `ExecutionResult` | **NO** |
| 5 | Lab sandbox writes | `lab/engineering_lab/sandbox.py` | **refused** (`write_allowed=False`) | n/a | n/a | yes (`project_ref`) |
| 6 | Project canvas writes | `api/lab_routes.py:344` | **refused** (409) | n/a | n/a | yes |
| 7 | SolSpire executor mutation | `solspire/execution_runtime.py:92,112,244` | **refused** (PermissionError / BLOCKED) | n/a | n/a | n/a |
| 8 | SolSpire GitHub commit | `solspire/tools_github.py:85` | **refused** (`MUTATION_DISABLED`) | n/a | n/a | n/a |
| 9 | Merge / deploy | `weaver/execution_adapter.py:253` | **refused** (`RuntimeError`) | n/a | n/a | n/a |

**Assessment of path 1 (`_push_image_to_github`) — the only ungoverned write.**

- It PUTs `forge/<filename>` to `GITHUB_REPO` on `GITHUB_BRANCH` via the GitHub Contents API
  using the **deployment token**, so it writes with the *service* identity, not a user's.
- It is gated by a sovereign key held in the environment and compared with `hmac.compare_digest`
  — a real check, but it is a **service-level capability**, not a human-origin authorization
  record, and it is not scoped to a project or a repository selection.
- It produces **no evidence record** and crosses **none** of the PassSpec/K15/K3 checks.
- Its blast radius is bounded by construction: fixed repo, fixed branch, fixed `forge/` prefix.
- **Verdict:** a genuine second mutation path. Under the brief's constraint ("Do not … leave an
  ungoverned mutation path available to the new runtime") it must be **recorded and contained**
  before the new runtime ships. Containment options are in §6 (D4); none is implemented here.

**Assessment of path 3 (`push_current`).** Dead code today (imported, never called) but it is a
public, unguarded `git push`. If a Phase 6 runtime imports `git_ops` for convenience, this is the
most likely accidental bypass. It should be deleted or made to require a PassSpec — a decision
for the owner, not for this gate.

**Assessment of path 4 (live adapter).** Fails closed by *default* (empty `allowed_paths` →
`path_allowed` False), not by *gate*. An `ARKADIA_ENGINEERING_LIVE_ADAPTER=1` process plus a
caller-supplied `changes` dict writes to the working tree with no PassSpec in the path. The
working tree write is not a commit, so it cannot reach `main` by itself — but it is a mutation
of the checkout the K-series later commits.

**Conclusion for Stage 3:** the *governed* mutation path (2) is well built and well tested. The
*ungoverned* surface consists of exactly three items — (1) forge push, (3) `push_current`,
(4) live adapter — and all three must be addressed by name in the Phase 6 plan rather than
inherited silently.

---

# DELIVERABLE 4 — Minimal implementation sequence

The sequence is constrained by CP102-G07: a bridge that makes PassSpec *more* independently
authoritative deepens the registered collision (F02/F03 in the register say an additive layer or
a rename does not resolve it). The sequence therefore **carries a human-origin record into the
PassSpec** rather than letting the PassSpec stand in for one.

Each slice is independently reviewable, and each states what it deliberately does not do.

### Slice 0 — Contain the ungoverned paths (no new capability)

- Remove or gate `weaver/git_ops.py::push_current` (A7).
- Require a PassSpec (or delete) for `default_adapter(live=True)`'s write path (A8).
- Record the forge push path (path 1) in the collision register as a known ungoverned write,
  with the sovereign's chosen disposition.
- **Does not** touch K15/K3 semantics, the console chain, or any route.

### Slice 1 — Identifier continuity (Deliverable 2 links 1–2)

- Add `project_ref` to `Proposal` and `ExecutionPreparation` (`proposal_manager.py:51,711`),
  populated from the creating session/project and validated on read.
- Add `repository_ref` (the Phase 4 linkage identity) to `ExecutionPreparation`.
- Migration: additive columns; existing rows keep `NULL` and are treated as
  "project-unbound" (not as "any project").
- **Does not** change K15/K3, does not add a route, does not alter authorization.

### Slice 2 — Human-origin authority event (the G07 reconciliation)

- Bind PassSpec construction to an existing human-origin record: `PassSpec.authorization_ref`
  pointing at a Lab `record_authorization` record (`originated_by: "human"`, store-rejected
  otherwise) or a console `bind_authorization` record.
- `PassSpec.validate_structure()` additionally requires a resolvable `authorization_ref` when
  `human_approval_required` is true, and K15 refuses a spec whose `authorization_ref` does not
  resolve to a human-origin record.
- **This is the decision point** — it changes K15/K3 acceptance criteria and is
  sovereign-reserved (see D1/D2). It is listed here because everything downstream depends on it.

### Slice 3 — Narrowly scoped write envelope

- A PassSpec may carry `push_allowed` only when its `authorization_ref` names an authorization
  whose scope includes branch publication; default remains **no push**.
- Add a branch guard: refuse to push when the current branch is the protected default branch
  (`main`), unless the authorization names that branch explicitly (resolves A3).
- **Does not** widen `allowed_paths`, does not add tools, does not touch merge.

### Slice 4 — Branch + PR publication

- Teach the publication oracle that a **branch push is a valid terminal state** (resolves A4):
  compare `HEAD` to the pushed *branch* ref, not to `origin/main`.
- Add a PR creation capability at the boundary the sovereign selects (D3): either an agent
  capability under an authorized mission, or a human release act bound to the exact SHA.
- Return `pr_url` and status into the existing `ExecutionResult.publication` field — **no new
  result type**, so evidence shape is preserved.
- **Does not** add merge. `ForbiddenMergeAdapter` stays.

### Slice 5 — Conversation → proposal (transport only)

- A surface that turns an engineering request into a **proposal** (not into a PassSpec), using
  the existing `POST /solspire/proposals` contract, carrying `project_ref` from Slice 1.
- The proposal still requires a human decision (mechanism 1) and a human-origin authorization
  (mechanism 2/3) before any PassSpec exists.
- **Does not** let the model author a PassSpec, does not infer authorization from conversation.

**Ordering rationale.** Slices 0–2 are prerequisites: without identifier continuity the
authorization cannot name a project, and without a human-origin record the PassSpec is exactly
the collision CP102-G07 registers. Slice 3 is what makes Slice 4 safe. Slice 5 is last because a
conversation entry point that can reach an unresolved authority model would multiply the
collision across every surface.

---

# DELIVERABLE 5 — Tests required per authority boundary

| Boundary | Test | Asserts |
|---|---|---|
| PassSpec construction | extend `tests/test_weaver_k0.py` | a spec without a resolvable `authorization_ref` is refused when `human_approval_required` |
| PassSpec ≠ authorization | new `test_weaver_authorization_binding.py` | a spec whose `authorization_ref` resolves to a non-human origin is refused (negative control: the Lab store's own rejection) |
| K15 ≠ K3 | extend `tests/test_weaver_k15.py` | K15 performs no mutation itself; removing K3 leaves the tree unchanged |
| Head drift | existing `test_weaver_k15.py:95` | unchanged |
| Out of scope | existing `test_weaver_k15.py:108` | unchanged; extend to `project_ref`/`repository_ref` mismatch |
| Push scope | new | `push_allowed=True` + branch `main` without explicit branch authorization → refused |
| Publication oracle | new | a branch push reports `PUBLISHED_BRANCH` (or equivalent) rather than `PENDING_PUBLICATION`; a `main` push without authorization is refused |
| PR creation | new | PR is created only under a resolved authorization; the returned `pr_url` appears in `ExecutionResult.publication` |
| Merge | existing `test_weaver_merge_authority_contract.py`, `test_gov04_bounded_merge_delegation.py` | unchanged; `ForbiddenMergeAdapter` still raises |
| No second mutation path | existing `test_convergence_mutation_boundary.py` | unchanged; extend with a case for the forge push path |
| Identifier continuity | new `test_project_identifier_continuity.py` | a proposal cannot be prepared against a project it does not belong to; a PassSpec cannot name a repository outside its project's linkage |
| Ungoverned paths | new | `push_current` is absent or PassSpec-gated; `default_adapter(live=True)` with `changes` and no PassSpec refuses |

Every negative control must be shown to **fail on the pre-repair shape** and pass after, with
the file restored byte-identically — the convention already used in this repository.

---

# DELIVERABLE 6 — Unresolved decisions (sovereign-only)

**D1 — Does the PassSpec carry a human-origin reference, or is it declared to *be* the human
authorization?** The repository registers these as a collision (CP102-G07, `UNRESOLVED`), and
`CP102-G07_COLLISION_REGISTER.md:38` records that no redesign has been performed. The brief's
constraint "No authorization inferred from conversation, preparation, repository connection or
token permissions" and "Preserves human-origin authorization" point toward the reference
design (Slice 2). **This is the gate for the entire plan.**

**D2 — Is Slice 2 a K15/K3 modification?** If so it is explicitly reserved (`AGENTS.md`:
"Reserved human decisions: … K15/K3"). Slice 2 can be built as an *additional* acceptance check
that does not alter existing K3 semantics — but whether that counts as "K15/K3 modification" is
a classification decision, not an engineering one.

**D3 — Which capability owns PR creation?** ADA-001 has no capability between INDEPENDENT_REVIEW
(5) and RELEASE_AUTHORIZATION (6) (A6). Either PR creation is added as an agent capability
(below 6), or it is a human release act bound to an exact SHA. The brief requires agent-created
PRs *and* forbids autonomous merge, which is consistent with the first — but the ladder must say
so explicitly, because the ladder is "the single source of truth other modules import".

**D4 — What is the disposition of the forge push path?** Bring it under the governed boundary,
scope it to a project, or record it as a permanent sovereign-only exception. The brief says not
to leave an ungoverned mutation path available to the new runtime; it does not say which of the
three dispositions is chosen.

**D5 — Is "Git publication" allowed to become "branch publication + PR"?** `ATLAS.md:70` ends the
canonical chain at Git publication (A5). Adding a PR stage extends the canonical chain and should
be recorded as a contract change with its own evidence, not slipped in as an implementation
detail.

**D6 — Does `push_allowed=True` survive as a default?** A3 shows two live contracts disagree
(`pass_spec.py:27` vs `contracts.py` `FORBIDDEN_OPERATIONS` including `push_to_main`). One of
them must change; this gate does not choose which.

---

## Limitations of this gate

- Static reconciliation. No K3/K15 transaction was executed; conclusions about runtime behaviour
  come from reading the handlers and the 20 stage tests, not from a live governed run.
- `archive/legacy_python` was **not** searched. All claims are scoped to the live tree.
- The GitHub App (`lab/engineering_lab/github_app.py`) was read, not exercised; no installation
  token was minted, so no PR capability was tested end to end.
- No claim is made about the deployed revision. This is a repository-source assessment.
- The `PASSPASS` term in the brief does not exist in the repository (A1); if it names something
  outside this tree, this gate did not see it.
