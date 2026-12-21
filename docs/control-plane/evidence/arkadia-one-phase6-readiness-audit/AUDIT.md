# Arkadia One — Phase 6 readiness audit (read-only)

**Branch:** `feat/arkadia-one-governed-campaign`
**Base for this audit:** `4e6b2546` (the deterministic auth-boundary oracle)
**Mission type:** inspection only. No source, branch, PR, database, or infrastructure was
modified by this audit. Nothing below is implemented; every line is a measurement.

---

## 0. Method

Each readiness question was answered by following the **actual execution path** in source and
then confirming the surface is mounted in the live composed app (`app.openapi()`), not by
reading filenames. Where a capability is refused, the refusal itself was read, because in this
codebase the refusal *is* the design.

Inspected: `solspire/execution_runtime.py`, `solspire/proposal_manager.py`,
`solspire/proposal_router.py`, `solspire/voice_pipeline.py`, `solspire/voice_router.py`,
`solspire/tools_github.py`, `solspire/repository_access.py`, `solspire/console_router.py`,
`api/lab_routes.py`, `api/oracle_spine.py`, `api/main.py`, `lab/engineering_lab/runtime.py`,
`lab/engineering_lab/contracts.py`, `lab/engineering_lab/github_app.py`,
`lab/engineering_lab/sandbox.py`, `weaver/execution_adapter.py`.

---

## 1. Verdicts

| # | Readiness question | Verdict |
|---|---|---|
| 1 | Resolve the active project and its explicitly linked repository | **IMPLEMENTED** |
| 2 | Read repository state through the verified connection | **IMPLEMENTED** (read-only) |
| 3 | Form an execution proposal from a conversation | **PARTIALLY IMPLEMENTED** |
| 4 | Obtain human authorization for that specific execution | **IMPLEMENTED** |
| 5 | Execute within the existing Engineering Lab boundaries | **IMPLEMENTED — and read-only by construction** |
| 6 | Produce evidence, and when authorized a reviewable PR | **Evidence IMPLEMENTED; PR creation ABSENT** |
| 7 | Stop before merge | **IMPLEMENTED** |

The chain `conversation → proposal → decision → authorization → execution → evidence →
stop-before-merge` **exists end to end**. What does not exist is the part that would make it
useful for engineering work: the **tool vocabulary at the end of the chain**, and an
**identifier that lets the chain name a project**.

---

## 2. Question by question

### Q1 — Active project and its explicitly linked repository: IMPLEMENTED

- `solspire/repository_access.py::resolve_project_repositories` (line 237) resolves repositories
  from the project's **explicit** linkage. The implicit "everything defaults to the Arkadia repo"
  behaviour was removed in Phase 4a (`7c5fa6ac`).
- Authorization is separate from declaration: `478b4ca3` (Phase 4c) authorizes *and* reads;
  `5f1c05fa` (Phase 4b) keeps the two distinct.
- The console surfaces the linkage in `ProjectRepositoriesPanel.tsx` (`12868df6`).
- The credential seam is injected at the composition root rather than imported by the layer below
  it (`b4d58bc2`), and **fails closed when unwired**.

### Q2 — Read repository state through the verified connection: IMPLEMENTED (read-only)

- `solspire/repository_access.py::observe_branch_access` (line 174) reads branch head state.
- `GET /api/lab/engineering/repository` (`api/lab_routes.py:142`) observes branch, revision,
  working-tree changes and the real diff through a **bounded read-only git boundary**, against
  `workspace_root()` — never a client-supplied path. With `session_id` supplied it requires a
  human authorization naming `git_status`, using the same dispatch-point gate as bounded
  execution (`require_operation`), so GIT_STATUS cannot be reached by client convention.

### Q3 — Form an execution proposal from a conversation: PARTIALLY IMPLEMENTED

Two conversation entry points exist, and neither produces an *engineering* proposal.

**Voice.** `solspire/voice_pipeline.py` implements the whole chain
(`ingest → understand → propose → decide → authorize → execute → verify`) over canonical
primitives, and is mounted at `/solspire/voice/events` (+ `/authorize`, `/audio`). But
`_executor_for` (line 146) maps exactly three intents:

| Intent | Tool | Writable |
|---|---|---|
| `CREATE PROJECT` | `project_create` | yes |
| `MODIFY PROJECT` (name/status/description) | `project_update` | yes |
| `EXECUTE fs_list` | `fs_list` | no |

Everything else returns `None` — the code says so: *"transfer and friends have no canonical
executor."*

**Text.** `POST /solspire/proposals` creates a proposal, but the Oracle chat path cannot reach
it. `api/oracle_spine.py` is 202 lines and contains **no tool dispatch**: `resolve_thread_id`,
`retrieve_arkana_context`, `build_sources`, `build_memory_block`, `archive_oracle_turn`. The
chat surface assembles context and generates text. It has no execution capability to bypass.

So today a proposal must be created **explicitly** by a surface; a sentence like *"connect the
Personal Writer repo, fix the session refresh bug, run the tests, open a PR"* has no mapper.

### Q4 — Human authorization for that specific execution: IMPLEMENTED

- Proposal path: `ProposalManager.record_decision` (human approval) and
  `POST /solspire/authority/proposals/{id}/authorize` (govern authority / Flamekeeper, level ≥ 3).
- Lab path: `lab/engineering_lab/runtime.py::record_authorization` (line 423) fixes
  `originated_by: "human"` and the store **rejects** any other origin (line 449). Sessions are
  created `PROPOSED` and become `AUTHORIZED` only on a human-originated authorization
  (lines 387–402). `EXECUTABLE_SESSION_STATES = {"AUTHORIZED", "QUEUED"}` (line 95).
- Project sessions add a second, tighter condition:
  `api/lab_routes.py::_require_session_scoped_project_authorization` (line 864) requires the
  authorization's `scope_ref` to equal **this exact `session_id`**, else 403. An authorization
  that merely exists elsewhere is not usable.

### Q5 — Execute within the existing Engineering Lab boundaries: IMPLEMENTED, read-only

This is the finding that most changes the Phase 6 plan. Execution exists, and it **cannot write**.

Project canvas v0.1 (`api/lab_routes.py:344`):

```python
if body.requires_write or body.sandbox_root:
    raise HTTPException(status_code=409,
        detail="Project canvas v0.1 is read-only; its sandbox root is server-managed")
```

`_project_canvas_policy` (line 896) builds a `SandboxPolicy` with
`write_allowed=False`, `allow_network=False`, `enforce_git_read_only=True`,
`forbidden_paths=(".git",)`, `command_allowlist=("git","echo","pwd","true","false")`,
`containerized=True`, and `allowed_paths` limited to the seeded snapshot. It resolves a
**project-owned** snapshot and refuses client-supplied roots.

The canonical executor refuses engineering mutation in two independent places
(`solspire/execution_runtime.py`):

```python
_ENGINEERING_MUTATION_TOOLS = frozenset({"fs_write", "github_commit", "git_commit", "git_push"})
```

- validation time: `PermissionError` (lines 112–115)
- dispatch time: `{"status": "BLOCKED", "error": "... use the governed Weaver K15 → K3 path."}`

and `solspire/tools_github.py::commit_file` (line 85) returns
`{"code": "MUTATION_DISABLED", ...}` — deliberately callable so legacy handlers fail closed
with a structured refusal instead of mutating.

### Q6 — Evidence, and a reviewable PR: evidence IMPLEMENTED, PR creation ABSENT

- **Evidence exists**: `POST /engineering/sessions/{id}/evidence/{evidence_id}/review`, enterprise
  execution-attempt/evidence records, and the voice chain's per-stage evidence that survives
  negative paths.
- **PR creation does not exist.** There is no `create_pull_request` / `POST .../pulls` anywhere in
  `solspire/`, `weaver/`, `lab/`, or `api/`. `lab/engineering_lab/github_app.py` declares
  `PERMISSION_MATRIX` (line 61) with four capabilities — `read_repository`, `read_pull_request`,
  `read_checks`, `publish_review` — and `pull_requests: write` is requested **only** for
  `publish_review`, i.e. to publish a *review* on an existing PR. Opening a PR is not a capability
  the system has.
- `prepare_execution` (`solspire/proposal_router.py:160`) states its own limit:
  *"Create locked preparation package. Never invokes K15/K3."* It returns `k15_ref`/`k3_ref`
  and the note *"PREPARED means ready for a future human authorization step, not authorized to
  mutate."*

**`PassSpec → K15 → K3` is named everywhere and implemented nowhere.** It appears in
`lab/engineering_lab/contracts.py` (non-collapse list), `sandbox.py:387`, `runtime.py:749`,
`tools.py:7`, `agent_loop.py:14`, and as the refusal text in `execution_runtime.py`. A search for
an implementation (`def k15`, `class K15`, `k15_gate`, `class K3`, `k3_gate`) across the
repository returns **nothing**. The mutation boundary is a constitutional prohibition with a
documented escalation that has no code.

### Q7 — Stop before merge: IMPLEMENTED

- `weaver/execution_adapter.py:253` — `ForbiddenMergeAdapter.merge/deploy` raise
  `RuntimeError("merge is human-only")` / `("production deploy is human-only")`.
- `default_adapter(live=False)` returns `NullExecutionAdapter`; **live execution is opt-in and
  never the default** (line 263).
- `lab/engineering_lab/contracts.py` — `HUMAN_ONLY = {MERGE, PRODUCTION_DEPLOY, AUTHORIZE,
  SCOPE_EXPANSION, IDENTITY_BOUNDARY}` and `FORBIDDEN_OPERATIONS` includes `merge`,
  `force_push`, `push_to_main`, `production_deploy`, `modify_k15_k3`, `bypass_authorization`.

---

## 3. The central structural finding: the identifiers do not meet

Phase 4 made **repositories** project-scoped. The execution chain is **workspace**-scoped:

| Entity | Scope field | Location |
|---|---|---|
| Project repository link | `project_id` | `solspire/repository_access.py` |
| Lab session | `project_ref` | `api/lab_routes.py` (create body line 234) |
| **Proposal** | `workspace_ref`, `workload_ref` — **no `project_ref`** | `solspire/proposal_manager.py:51` |
| **ExecutionPreparation** | `workspace_ref` — **no `project_ref`** | `solspire/proposal_manager.py:711` |

So a proposal cannot name the project whose repositories were authorized, and a preparation
cannot carry that project into execution. The Lab *can* be project-scoped, but the proposal chain
that authorizes work is not. This is the same class of gap previously recorded as "Lab and
Weaver share no identifier", now localised precisely.

**Consequence for Phase 6:** wiring tools into the executor would not be enough. The chain must
first be able to *carry* a project, or a project-authorized execution is not expressible.

---

## 4. Bypass analysis — can conversation reach a write?

Verified, not assumed:

1. **The chat surface has no tool dispatch.** `api/oracle_spine.py` (202 lines) has no execution
   function. Conversation cannot invoke anything.
2. **The canonical executor refuses engineering mutation** at validation *and* dispatch.
3. **The Lab sandbox is read-only**, network-disabled, containerised, with a five-command
   allowlist and `.git` forbidden.
4. **`tools_github.commit_file` returns `MUTATION_DISABLED`** by design.
5. **Merge and deploy raise unconditionally.**

Four independent refusals stand between a conversation and a repository mutation.

**One exception must be recorded.** `api/main.py::_push_image_to_github` (line 745) writes a file
to `forge/<filename>` on `GITHUB_BRANCH` via the GitHub Contents API using the deployment token,
reachable from the sovereign-key-gated `POST /api/forge`. It is constrained (sovereign key, fixed
`forge/` prefix, fixed branch) but it is a **real repository write that does not cross the
governed boundary** the rest of the system enforces, and it produces no evidence record. It
predates the Lab's mutation boundary. This is a boundary observation for the sovereign, not a
defect this audit may repair.

---

## 5. What Phase 6 would have to build, in dependency order

Ordered by what blocks what — each item depends on the ones above it.

| # | Change | Why it is the next step | Current state |
|---|---|---|---|
| 1 | **A project identifier on the proposal chain** (`project_ref` on `Proposal` and `ExecutionPreparation`, carried into the Lab session) | Nothing downstream can be project-scoped until a proposal can name its project | absent (§3) |
| 2 | **An engineering tool vocabulary in the executor** (`read_repo_into_sandbox`, `run_tests`, `apply_patch`, `open_pr`) | `_executor_for` maps 3 intents; the executor's tool set has no engineering operation | absent |
| 3 | **A write-capable but bounded sandbox policy** (a *second*, explicitly authorized policy — not a relaxation of the read-only one) | Execution is read-only by construction; engineering work needs writes | read-only |
| 4 | **A decision on K15/K3**: implement the named boundary, or record that Phase 6 executes under a different, explicitly named authority | The refusal text points every blocked caller at a path that does not exist | named, unimplemented |
| 5 | **PR creation capability** (branch → commit → push → PR, with the URL returned) | No `create_pull_request` exists; `pull_requests: write` is scoped to review publication | absent |
| 6 | **An intent→engineering-proposal mapper** for conversation | Chat has no dispatch; voice maps 3 project/fs intents | partial |

Items 1–3 are prerequisites; item 4 is a **decision** the sovereign must make before item 5,
because "open a PR" is exactly the consequential write the current boundary forbids.

---

## 6. Risks and unresolved decisions

**Real blockers (not enhancements):**

- **B1.** Proposal/preparation are workspace-scoped while repositories are project-scoped (§3).
- **B2.** No tool exists to perform engineering work; the executor's vocabulary is
  `fs_read/fs_list/github_repos/github_tree/github_read/project_create/project_update/llm`.
- **B3.** Execution is read-only by construction; a write path needs a new, explicitly authorized
  policy rather than an edit to the existing one.
- **B4.** K15/K3 is named in six places and implemented in none; every refusal message directs
  callers to it.
- **B5.** No PR creation capability anywhere.

**Decisions the sovereign must make (not an agent's to take):**

- **D1.** Does Phase 6 implement K15/K3, or does it introduce a *named, distinct* authority for
  conversation-originated engineering work? The existing non-collapse vocabulary
  (`PREPARATION != PASSSPEC != K15 != K3`) means silently treating "prepared" as "authorized to
  mutate" would violate a stated invariant.
- **D2.** Which repository writes may a conversation-originated run perform? Branch-only push is
  categorically different from push-to-main; the current vocabulary forbids the latter outright.
- **D3.** Should `_push_image_to_github` (the forge write path) be brought under the governed
  boundary, or recorded as a sovereign-only exception? It is a second mutation path.

**Optional enhancements (do not block Phase 6):**

- Streaming execution status into the conversation surface.
- A PR-status card in the console.
- Multi-repository runs within one project (Phase 4 links one GitHub identity per project).

---

## 7. Limitations of this audit

- **Read-only and static.** No execution path was exercised end to end; conclusions about
  behaviour come from reading the handlers and from confirming the routes are mounted in
  `app.openapi()`. A run that requires a container runtime, a GitHub App installation, or a human
  authorization was not performed.
- **The container runtime was not started.** `_project_canvas_policy` requires
  `assert_container_runtime_ready`; that precondition was read, not satisfied.
- **The GitHub App was not exercised.** `PERMISSION_MATRIX` and `GRANTED_PERMISSIONS` were read;
  no installation token was minted.
- **`archive/legacy_python` was not searched for a K15/K3 implementation.** The claim is scoped
  to the live tree (`api/`, `solspire/`, `weaver/`, `lab/`). If a historical implementation
  exists there, it is not on the canonical path.
- **No claim is made about production.** This audit says nothing about what the deployed revision
  serves; it is a repository-source assessment only.
