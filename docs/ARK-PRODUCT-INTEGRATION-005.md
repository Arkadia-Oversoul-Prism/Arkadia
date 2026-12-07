# ARK-PRODUCT-INTEGRATION-005 — Product Integration Architecture Contract

**Document ID:** ARK-PRODUCT-INTEGRATION-005
**Status:** DESIGN CONTRACT — NOT IMPLEMENTATION AUTHORIZATION
**Revision:** 1.2 (design only)
**Authoring mode:** Read-only baseline inspection, then single-document authoring
**Baseline commit:** `5d60092ab235e49fe59600d9c121b6f2a62c2eba`
**Repository:** `Arkadia-Oversoul-Prism/Arkadia`
**Branch:** `main`
**Date of inspection:** 2026-12-05
**Implementation authority:** NONE
**Merge / deployment authority:** NONE

> This document is a proposal for human architecture review. It does not
> authorize implementation, schema change, migration, deployment, merge, or
> acceptance. It records what the repository does today, what is incomplete,
> what is proposed, what requires an engineering decision, and what requires a
> founder decision.

---

## 1. Contract identity and provenance

### 1.1 Purpose and scope

This contract reconciles five architecture areas that are currently described
in separate, partly overlapping surfaces:

1. Approval durability and cross-process cutover.
2. Evidence envelope versus artifact-byte digest semantics.
3. Session, task and mission acceptance ownership and persistence.
4. Lifecycle transition authority and authorized actors.
5. Database ownership, migration responsibility and transaction boundaries.

It also resolves findings **F-01 through F-10** raised by the externally
supplied INTEGRATION-005 Independent Acceptance Review.

Scope is limited to **description, reconciliation, and proposed design**. No
schema, migration, test, workflow, credential, permission, or source change is
authorized or performed.

### 1.2 Classification legend

Every material claim in this document carries one of four labels:

| Label | Meaning |
|---|---|
| **[EXISTING]** | Verified in the repository at the baseline commit, with file/line or schema-probe evidence. |
| **[EXISTING — INCOMPLETE]** | The mechanism exists but does not enforce the property the contract would need. |
| **[PROPOSED]** | Does not exist today. Requires a separate authorization to build. |
| **[UNPROVABLE]** | Cannot be established from the current repository or available test evidence. Must not be read as PASS. |

Absence of a label on narrative prose means the prose is explanatory, not a
claim about repository state.

### 1.3 Source documents and provenance

| Source | Provenance | Use in this contract |
|---|---|---|
| INTEGRATION-005 Independent Acceptance Review (F-01…F-10) | **Externally supplied** in conversation; **not** repository-verified | Required specification input; treated as a checklist, not as proof of repository state |
| `docs/ARKADIA_CANONICAL_RUNTIME_CONTRACT.md` | Repository-verified (11,173 B, 250 lines) | Frozen runtime invariants (one spine, many interfaces) |
| `docs/architecture/ARKADIA-ONE-MISSION-CONTRACT-01.md` | Repository-verified (13,457 B, 266 lines) | Mission/worker contract, design-only status |
| `docs/architecture/arkana/ARKANA_PRODUCT_CONSTITUTION_01.md` | Repository-verified (5,103 B, 53 lines) | Product identity and "one substrate" principle |
| `docs/architecture/PRISM_EXECUTION_WORKEVENT_GOVERNANCE.md` | Repository-verified (141 lines) | Execution → WorkEvent causal bridge; acceptance requirements |
| `docs/architecture/OVERSOUL_PRISM_ACCEPTANCE_WORKEVENT_BOUNDARY.md` | Repository-verified (90 lines) | Ownership and non-collapse invariants |
| `docs/architecture/SOLSPIRE_ISOLATED_EXECUTION_BOUNDARY_V1.md` | Repository-verified (65 lines) | SolSpire execution isolation |
| `docs/architecture/ENGINEERING_LAB_VERTICAL_SLICE_01.md` | Repository-verified (32 lines) | Lab authority boundary |
| `docs/architecture/ARK-WEAVER-01_IMPLEMENTATION.md` | Repository-verified (18 lines) | Enterprise orchestration spine pointer |
| `docs/adr/ADR-010…ADR-016` | Repository-verified | Layer direction, security hardening, single canonical deployment |
| `ARK-PRODUCT-INTEGRATION-001` … `004` | **ABSENT** — not in tree, not in any commit, not in any of 802 refs | No earlier integration contract is available |

**Absence evidence for the INTEGRATION series** (measured at the baseline):

```
git grep -l "ARK-PRODUCT-INTEGRATION"                    -> 0 files
git log --all --oneline -- '*ARK-PRODUCT-INTEGRATION*'   -> 0 commits
git log --all --oneline -S'ARK-PRODUCT-INTEGRATION'      -> 0 commits
git ls-tree -r --name-only <each remote ref> | grep -i   -> 0 paths
```

Because no earlier integration contract exists, the externally supplied review
is used as design input and is labelled as such throughout. It is **not**
treated as a repository-verified fact.

### 1.4 Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-05 | Initial authored contract at baseline `5d60092a`; resolves F-01…F-10 |
| 1.1 | 2026-12-05 | Controlled correction pass: resolves F-11…F-19 (database inventory, execution protocol, lifecycle authority, migration bootstrap, evidence mapping, acceptance separation, decision register, G2 semantics) |
| 1.2 | 2026-12-05 | Second controlled correction pass: resolves B-01…B-05 and D-01…D-04 (lease/fencing recovery, SQLite migration syntax, FK declarations, authority chain, DB-K migration policy, binding-class matrix, canonicalization, uniqueness cardinality, mission binding, erasure inventory, behavioural gate, stale references) |
| 1.3 | 2026-12-05 | Third controlled correction pass: resolves B-06…B-08 and D-05…D-07 (intent/attempt transaction boundaries, idempotency classes, probe semantics, ARK-CJ/1 canonical profile with test vectors, D-ENG-06 option matrix, authority route inventory, erasure discovery, mission acceptance binding) |
| 1.4 | 2026-12-05 | Fourth controlled correction pass: resolves B-09…B-11 and D-08…D-10 (exact integer-microsecond timestamps, attempt outcome vs intent lifecycle, deployment-observation provenance, route-inventory coverage evidence, registry snapshots, identity-assurance status) |
| 1.5 | 2026-12-05 | Fifth controlled correction pass: refines B-09…B-11 and D-08…D-09 (exact rational timestamp conversion with signed domain and boundary vectors, retry-only-after-no-effect rule, observation trust contract, immutable coverage artifact, versioned registry membership) |
| 1.6 | 2026-12-05 | Sixth controlled correction pass: completes B-10, B-11, D-08, D-09 (forced-retry concurrency controls, grant authenticity and observer attestation, deployment-target registry integrity, trigger-enforced append-only, composite run/version key, deterministic snapshot ordering) |
| 1.7 | 2026-12-05 | Seventh controlled correction pass: evidence-backed forced-retry risk bases, immutable revocation and supersession events, complete invalidation-column freeze, byte-exact snapshot serialization with vector, and verified foreign-key enforcement |
| 1.8 | 2026-12-05 | Eighth controlled correction pass: supersession composite FKs, uniform §5.8 authority validation for every event, insert-only-VALID artifact lifecycle, and normalized-identity collision rejection |
| 1.9 | 2026-12-05 | Ninth controlled correction pass: self-supersession prohibition, temporal and acyclic supersession enforcement, and explicit sorting/serialization of NFC-normalized identifiers |
| 2.0 | 2026-12-05 | Tenth controlled correction pass: replacement-target activity check in the temporal trigger, and supersession timestamp bound to the referenced authority event |
| 2.1 | 2026-12-05 | Eleventh controlled correction pass: retroactive-invalidation guard in the temporal trigger, and a single mandatory exact-timestamp write path |
| 2.2 | 2026-12-05 | Twelfth controlled correction pass: separates writer-level, database-level and conformance-level timestamp guarantees, and records direct-write bypass as residual limitation R-01 |

---

## 2. Architecture principles and system boundaries

### 2.1 Non-negotiable invariants

1. Human authority remains sovereign.
2. Access does not imply authorization.
3. Approval does not execute an action.
4. Evidence does not constitute verification.
5. Verification does not constitute acceptance.
6. Human acceptance does not imply permission to merge or deploy.
7. No sole-operator exception.
8. No bypass of independent review or required current checks.
9. No agent may grant itself authority.
10. No proposed architecture may be described as existing repository behavior.
11. No unverified claim may be labelled PASS.

### 2.2 Owner responsibilities

| Surface | Responsibility | Measured physical ownership |
|---|---|---|
| **Arkana** | Conversational intelligence interface; product surface over the shared substrate. Must not become a second identity, memory, or execution authority. | No dedicated persistence in this contract's scope; consumes `api/*` routes and the shared substrate. |
| **SolSpire / Solariun** | Workspace, project, project task, WorkEvent, and the enterprise operational spine. | `solspire_projects.db` — `projects`, `project_*`, `workspaces`, `work_events` **[EXISTING]** |
| **Engineering Lab** | Bounded agent execution substrate. Produces runs, sessions, artifacts, lab evidence. Cannot originate authority. | `el_*` tables in the same SQLite file **[EXISTING]** |
| **Weaver** | Enterprise orchestration: proposals, authorizations, execution attempts, enterprise evidence, verifications, acceptances, reviews, completions, production acceptances. Also mission checkpoint state. | `ew_*` tables in `solspire_projects.db`; mission state as a JSON checkpoint file **[EXISTING]** |
| **Knowledge OS** | Private knowledge vault: projects, threads, notes, chunks, embeddings, graph, timeline, attachments. | `knowledge/schema.sql` (separate schema) **[EXISTING]** |
| **Shared identity / authorization** | Verified Firebase UID, workspace subject binding, `Govern` authority, delegation and revocation. | `api/auth.py` (optional auth dependency), `solspire/workspace_manager.py`, `weaver/authorization_revocation.py` **[EXISTING]** |

### 2.3 One workflow grammar

```
Human objective
  → project / context
  → task contract
  → authorization
  → execution
  → evidence
  → verification
  → human acceptance
  → traceable history
```

This grammar is **normative for vocabulary**, not a claim that every edge is
physically enforced today. Where an edge is not enforced, this document says so.

### 2.4 Ownership of shared task contracts — alternatives compared

The directive forbids assigning universal ownership to Engineering Lab merely
because it already has task-like structures. The measured candidates:

| Candidate | What it already owns | Strength | Weakness |
|---|---|---|---|
| **A. SolSpire `project_tasks`** | Project-scoped tasks with `project_id`, `status`, `assigned_to`, `priority` (`solspire/project_store.py:89-99`) | Already project-scoped; shares the same DB as Weaver; simple, non-authority record | No FK to `projects`; `status` has no CHECK constraint; no acceptance binding |
| **B. Engineering Lab `el_runs`** | Bounded execution runs with `session_id`, `state`, `result_state` (`lab/engineering_lab/store.py:85-97`) | Strong execution provenance | It is an *execution* record, not a task contract; ownership would conflate execution with planning |
| **C. Weaver `ew_proposals`** | Proposal lifecycle with `status`, `required_authority`, `tool_selections` (`weaver/enterprise_orchestration.py:106-112`) | Authority-aware | Proposal, not task; carries no project scope |
| **D. Mission state (Weaver)** | Phase graph and checkpoint (`weaver/mission_state.py`) | Human-gated release path | File-based, single-mission, no task granularity |

**Recommendation (engineering, not yet decided):** keep **SolSpire
`project_tasks`** as the canonical *task contract* record, and treat Lab runs,
Weaver proposals, and mission checkpoints as **execution/authority records that
reference** a task rather than replace it. A universal task authority is
rejected: it would duplicate four existing scopes and create a fifth source of
truth. This is recorded as engineering decision **D-ENG-01** (§16) and is not
approved by this document.

---


### 2.5 Database ownership matrix (measured)

Two database files are in scope. **Physical presence is lazy**: a table exists
only after the module that owns its DDL has run at least once against that
file. A fresh file therefore contains a subset, and a single-module probe
under-counts. Appendix A records the full probe with every module materialized.

Abbreviations:

- **DB-S** = `solspire_projects.db` — env `SOLSPIRE_PROJECTS_DB`, default
  `$SOLSPIRE_DATA_DIR/solspire_projects.db`.
- **DB-K** = `knowledge/arkadia.db` — env `ARKADIA_DB_PATH`.
- **CX-EO** = `weaver/enterprise_orchestration.py::_db()` — new connection per
  call; WAL; `foreign_keys=ON`; committed by the context manager; never closed.
- **CX-AR** = `weaver/authorization_revocation.py::_db()` — new connection;
  WAL; caller closes.
- **CX-PS** = `solspire/project_store.py::_db()` — context manager; commit /
  rollback / close.
- **CX-WM** = `solspire/workspace_manager.py::_db()` — new connection; WAL.
- **CX-WE** = `solspire/workevent_manager.py::_db()` — new connection; WAL.
- **CX-EL** = `lab/engineering_lab/store.py::_db()` — context manager;
  commit / close.
- **CX-K** = `knowledge/db.py::get_connection()` — thread-local connection;
  `busy_timeout=30000`; WAL; `foreign_keys=ON`.

#### DB-S — `solspire_projects.db` (35 tables measured)

| Table | Schema owner (DDL) | Materializer | Present | Connection | Cross-references |
|---|---|---|---|---|---|
| `ew_acceptances` | `weaver/enterprise_orchestration.py` | `_db()` | yes | CX-EO | logical `verification_id`, `accepted_result_ref`; **no FK** |
| `ew_authority_events` | `weaver/enterprise_orchestration.py` | `_db()` | yes | CX-EO | none |
| `ew_authorization_revocations` | `weaver/authorization_revocation.py` | `_db()` | yes | CX-AR | logical `authorization_id` |
| `ew_authorizations` | `weaver/enterprise_orchestration.py` | `_db()` | yes | CX-EO | **FK** `authority_event_id`→`ew_authority_events`, `proposal_id`→`ew_proposals` |
| `ew_canonical_records` | `weaver/enterprise_orchestration.py` | `_db()` | yes | CX-EO | none |
| `ew_completions` | `weaver/enterprise_orchestration.py` | `_db()` | yes | CX-EO | logical `work_event_id`, `review_id` |
| `ew_evidence` | `weaver/enterprise_orchestration.py` | `_db()` | yes | CX-EO | **FK** `execution_attempt_id`→`ew_execution_attempts` |
| `ew_execution_attempts` | `weaver/enterprise_orchestration.py` | `_db()` | yes | CX-EO | **FK** `authorization_id`→`ew_authorizations` |
| `ew_interpretations` | `weaver/enterprise_orchestration.py` | `_db()` | yes | CX-EO | **FK** `canonical_record_id`→`ew_canonical_records` |
| `ew_knowledge_mutations` | `weaver/enterprise_orchestration.py` | `_db()` | yes | CX-EO | logical `caused_by_id` |
| `ew_operational_events` | `weaver/enterprise_orchestration.py` | `_db()` | yes | CX-EO | logical `caused_by_id` |
| `ew_production_acceptances` | `weaver/enterprise_orchestration.py` | `_db()` | yes | CX-EO | logical `completion_id` |
| `ew_proposals` | `weaver/enterprise_orchestration.py` | `_db()` | yes | CX-EO | none |
| `ew_reviews` | `weaver/enterprise_orchestration.py` | `_db()` | yes | CX-EO | logical `work_event_id` → `work_events` (same file) |
| `ew_verifications` | `weaver/enterprise_orchestration.py` | `_db()` | yes | CX-EO | logical `evidence_refs` (JSON list) |
| `el_agents` | `lab/engineering_lab/store.py` | `_migrate()` via `_db()` | yes | CX-EL | none |
| `el_artifacts` | `lab/engineering_lab/store.py` | `_migrate()` | yes | CX-EL | logical `session_id`, `run_id` |
| `el_authorizations` | `lab/engineering_lab/store.py` | `_migrate()` | yes | CX-EL | logical `scope_ref` |
| `el_automation_runs` | `lab/engineering_lab/store.py` | `_migrate()` | yes | CX-EL | logical `automation_id`, `session_id` |
| `el_automations` | `lab/engineering_lab/store.py` | `_migrate()` | yes | CX-EL | none |
| `el_events` | `lab/engineering_lab/store.py` | `_migrate()` | yes | CX-EL | logical `session_id`, `run_id` |
| `el_evidence` | `lab/engineering_lab/store.py` | `_migrate()` | yes | CX-EL | logical `run_ref` |
| `el_pr_review_deliveries` | `lab/engineering_lab/store.py` | `_migrate()` | yes | CX-EL | logical `job_id` |
| `el_pr_review_jobs` | `lab/engineering_lab/store.py` | `_migrate()` | yes | CX-EL | none |
| `el_runs` | `lab/engineering_lab/store.py` | `_migrate()` | yes | CX-EL | logical `session_id`, `agent_id` |
| `el_sessions` | `lab/engineering_lab/store.py` | `_migrate()` | yes | CX-EL | logical `workspace_ref`, `project_ref`, `authorization_ref`, `agent_id` |
| `project_conversations` | `solspire/project_store.py` | `_migrate()` via `_db()` | yes | CX-PS | logical `project_id` |
| `project_events` | `solspire/project_store.py` | `_migrate()` | yes | CX-PS | logical `project_id` |
| `project_files` | `solspire/project_store.py` | `_migrate()` | yes | CX-PS | logical `project_id` |
| `project_memory` | `solspire/project_store.py` | `_migrate()` | yes | CX-PS | logical `project_id` |
| `project_repositories` | `solspire/project_store.py` | `_migrate()` | yes | CX-PS | logical `project_id` |
| `project_tasks` | `solspire/project_store.py` | `_migrate()` | yes | CX-PS | logical `project_id`; **no FK** |
| `projects` | `solspire/project_manager.py` | `ensure_projects_table()` (called by `project_store._migrate`) | yes | CX-PS | none; `owner_uid` nullable = legacy |
| `work_events` | `solspire/workevent_manager.py` | `_db()` | yes | CX-WE | logical `execution_attempt_ref`, `decision_ref`, `supersedes_ref` |
| `workspaces` | `solspire/workspace_manager.py` | `_db()` | yes | CX-WM | none; `canonical_subject_ref` UNIQUE |

#### DB-K — `knowledge/arkadia.db` (15 tables measured)

Schema owner for all 15 is `knowledge/schema.sql`, applied by
`knowledge/db.py::_apply_schema()` on first `get_connection()` (CX-K).

| Table | FKs (within DB-K) | Present |
|---|---|---|
| `attachments` | 1 | yes |
| `capture_records` | 2 | yes |
| `capture_sources` | 0 | yes |
| `chunks` | 1 | yes |
| `embeddings` | 1 | yes |
| `graph_edges` | 2 | yes |
| `note_tags` | 2 | yes |
| `notes` | 2 | yes |
| `personas` | 0 | yes |
| `projects` | 0 | yes |
| `providers` | 0 | yes |
| `references` | 1 | yes |
| `tags` | 0 | yes |
| `threads` | 1 | yes |
| `timeline` | 2 | yes |

#### Cross-database rules

- SQLite cannot enforce a foreign key across two files. **Every DB-S ↔ DB-K
  relationship is logical**, joined by subject (`subject` / `subject_ref` /
  `user_id`) or by an application-level identifier.
- `projects` exists in **both** files and they are **different tables**: DB-S
  has a TEXT `id` plus `owner_uid` (8 columns); DB-K has an INTEGER `id`, a
  `uuid`, and `user_id` (9 columns). They must never be treated as one table.
- `ew_authorization_revocations` is a fifteenth `ew_*` table, created by
  `weaver/authorization_revocation.py`, not by `weaver/enterprise_orchestration.py`.
  The v1.0 statement "14 `ew_*` tables" counted only one owner.

## 3. Canonical entities and relationships

### 3.1 Entity table

Legend for "Enforcement": **FK** = physical foreign key, **LOGICAL** = an
identifier stored as text with no FK, **NONE** = no relationship stored.

| # | Entity | Logical owner | Physical owner | Primary identity | Subject / tenant scope | Physical storage | Enforcement |
|---|---|---|---|---|---|---|---|
| 1 | Subject / identity | Shared identity | `api/auth.py` (Firebase) | Firebase `uid` | is the scope | none in SQLite | NONE |
| 2 | Workspace | SolSpire | `solspire/workspace_manager.py:42-51` | `workspaces.id` (TEXT PK) | `canonical_subject_ref` TEXT NOT NULL **UNIQUE** | `workspaces` | NONE (unique subject ref only) |
| 3 | Project (SolSpire) | SolSpire | `solspire/project_manager.py:52-60` | `projects.id` (TEXT PK) | `owner_uid` TEXT, nullable = legacy/unowned | `projects` | NONE |
| 4 | Project (Knowledge OS) | Knowledge OS | `knowledge/schema.sql:11-22` | `projects.id` INTEGER PK + `uuid` UNIQUE | `user_id` TEXT, nullable = public/legacy | `projects` (Knowledge schema) | NONE |
| 5 | Mission / delivery | Weaver | `weaver/mission_state.py` | `mission_id` (TEXT) | not stored in SQLite | JSON checkpoint file | NONE |
| 6 | Task | SolSpire (recommended) | `solspire/project_store.py:89-99` | `project_tasks.id` (TEXT PK) | via `project_id` | `project_tasks` | LOGICAL (`project_id`, no FK) |
| 7 | Worker invocation | Engineering Lab | `lab/engineering_lab/store.py:85-97` | `el_runs.run_id` | `subject_ref` TEXT NOT NULL | `el_runs` | LOGICAL (`session_id`, no FK) |
| 8 | Session / checkpoint | Engineering Lab | `lab/engineering_lab/store.py:69-83` | `el_sessions.session_id` | `subject_ref`, `workspace_ref` | `el_sessions` | LOGICAL (no FK) |
| 9 | Authorization (enterprise) | Weaver | `weaver/enterprise_orchestration.py:113-119` | `ew_authorizations.id` | `subject` TEXT NOT NULL | `ew_authorizations` | **FK** → `ew_authority_events(id)`, `ew_proposals(id)` |
| 10 | Authorization (Lab) | Engineering Lab | `lab/engineering_lab/store.py:160-165` | `el_authorizations.authorization_id` | `subject_ref` | `el_authorizations` | NONE |
| 11 | Action approval | Shared (`api/approval_routes.py`) | in-memory dict | `approval_id` | `subject_ref` | **process memory only** | NONE (not persisted) |
| 12 | Evidence (enterprise) | Weaver | `weaver/enterprise_orchestration.py:127-132` | `ew_evidence.id` | `subject` | `ew_evidence` | **FK** → `ew_execution_attempts(id)` |
| 13 | Evidence (Lab) | Engineering Lab | `lab/engineering_lab/store.py:125-136` | `el_evidence.evidence_id` | `subject_ref`, `workspace_ref` | `el_evidence` | LOGICAL (`run_ref`, no FK) |
| 14 | Verification | Weaver | `weaver/enterprise_orchestration.py:133-138` | `ew_verifications.id` | `subject` | `ew_verifications` | NONE (`evidence_refs` JSON list) |
| 15 | Acceptance (result) | Weaver | `weaver/enterprise_orchestration.py:139-144` | `ew_acceptances.id` | `subject` | `ew_acceptances` | **NONE — zero FKs** |
| 16 | Production acceptance | Weaver | `weaver/enterprise_orchestration.py:156-161` | `ew_production_acceptances.id` | `subject` | `ew_production_acceptances` | NONE |
| 17 | Completion | Weaver | `weaver/enterprise_orchestration.py:150-155` | `ew_completions.id` | `subject` | `ew_completions` | NONE |
| 18 | Work Event | SolSpire | `solspire/workevent_manager.py:68-90` | `work_events.work_event_id` | `subject_ref`, `workspace_ref` | `work_events` | LOGICAL (`execution_attempt_ref`, `decision_ref`, `supersedes_ref`) |
| 19 | Artifact | Engineering Lab | `lab/engineering_lab/store.py:112-120` | `el_artifacts.artifact_id` | `subject_ref` | `el_artifacts` | LOGICAL (`session_id`, `run_id`) |
| 20 | Revision | Shared | `api/version_routes.py:124` | `source_revision` (commit SHA) | deployment-level | `/api/version` response | NONE |

### 3.2 Relationships that must not be silently merged

The following pairs are **distinct** and must not be collapsed into one
"acceptance" or one "evidence" concept:

| Pair | Distinction | Evidence |
|---|---|---|
| `ew_acceptances` vs `ew_production_acceptances` | Result acceptance vs production acceptance; different columns and different preconditions | `:139-144` vs `:156-161` |
| `ew_acceptances` vs `ew_completions` | Acceptance of a verified result vs completion of a reviewed WorkEvent | `:139-144` vs `:150-155`; `completion()` requires an `ACCEPTED` review (`:707-712`) |
| `ew_evidence` vs `el_evidence` | Enterprise evidence (FK-bound to an execution attempt) vs Lab run evidence (logical run reference, TEXT timestamps) | `:127-132` vs `lab/engineering_lab/store.py:125-136` |
| `ew_authorizations` vs `el_authorizations` | Enterprise authorization with expiry/delegation vs Lab authorization with scope_ref only | `:113-119` vs `:160-165` |
| Mission `SHIPPED` vs `ew_acceptances` | Delivery-phase completion vs result acceptance | `weaver/mission_state.py:40` vs `:139` |
| Session state `ACCEPTED` vs `ew_acceptances` | Lab session checkpoint state vs enterprise acceptance record | `el_sessions.state` vs `ew_acceptances` |

---

## 4. Identity and ownership resolution

### 4.1 Identity ladder **[EXISTING]**

| Layer | Value | Source |
|---|---|---|
| Firebase UID | `uid` | `api/auth.py` (optional dependency; returns `None` for anonymous callers) |
| Canonical workspace subject | `workspaces.canonical_subject_ref` | `solspire/workspace_manager.py:45` (NOT NULL UNIQUE) |
| Workspace ID | `workspaces.id` | `:44` |
| SolSpire project identity | `projects.id` (TEXT) + `owner_uid` | `solspire/project_manager.py:52-64` |
| Knowledge OS project identity | `projects.id` (INTEGER) + `uuid` + `user_id` | `knowledge/schema.sql:11-22` |
| Legacy / unowned project | `projects.owner_uid IS NULL` | `solspire/project_manager.py:62-66` |

### 4.2 Resolution order (normative)

1. Resolve the verified Firebase `uid` from the authentication boundary. If
   absent, the request is **anonymous** and must be handled by an explicitly
   anonymous-safe route only.
2. Resolve the workspace by `canonical_subject_ref = uid`; create on first use
   only for authenticated subjects.
3. Resolve the project by `projects.id` **and** `owner_uid = uid`.
4. A project row with `owner_uid IS NULL` is **legacy/unowned**. It is not
   adopted implicitly, not listed to authenticated callers, and not usable for
   project-scoped operations.
5. Cross-store mapping (SolSpire project ↔ Knowledge OS project) requires an
   explicit, human-confirmed mapping record. No automatic equivalence by name,
   timestamp, or UUID coincidence.

### 4.3 Fail-closed requirements **[PROPOSED]**

- No fallback identity (no "default user", no `anonymous` subject for
  authenticated surfaces).
- No implicit project adoption.
- No automatic cross-store identity equivalence.
- An unresolved subject aborts the operation; it never degrades to a shared or
  global scope.

> **Measured caveat:** `api/auth.py::get_current_user` is an *optional*
> dependency that returns `None` rather than raising. Routes that fall back to
> process-global state when `user_id` is falsy are therefore reachable by
> anonymous callers at the handler level. This contract does not authorize
> changing those routes; it records that the fail-closed rule is **not**
> uniformly implemented today **[EXISTING — INCOMPLETE]**.

---

## 5. Authorization and decision model

### 5.1 Two concepts that must stay distinct

**Action approval** **[EXISTING]**

- Authorizes one bounded action against one tool.
- Bound to a subject (`subject_ref`) and a tool name.
- Bound to the exact stored payload via `proposal_digest`.
- Consumable once (`consumed_at`), only by the requesting subject.
- Does **not** execute; execution is a separate act that re-checks the approval.

**Result acceptance** **[EXISTING]**

- Records an acceptance outcome for a **verified result**.
- Is not an action token and is not consumed as execution authorization.
- Binds to a verification and a result reference.
- `ew_acceptances` carries **no task identifier and no mission identifier**
  (§9.1). It is therefore **result acceptance only**. Task acceptance and
  mission/delivery acceptance are distinct concepts with distinct (or absent)
  durable records — see §5.6.

**Authority evidence caveat.** `ew_acceptances.accepting_authority` is a
free-text non-empty string. It is **not** validated against a human identity,
a role, or an authority event. A populated authority string is **not proof**
that a human with the necessary authority accepted the result (§9.5).

Evidence for the separation: `api/approval_routes.py:1-25` (module contract),
`api/main.py:2250-2268` (`_approval_is_valid`), `:2269` (definition), `:2284` (digest binding)
(`_approved_payload_for_execution`), and `weaver/enterprise_orchestration.py:649-678`
(`acceptance()`).

### 5.2 Existing decision vocabulary — `DecisionKind` **[EXISTING]**

`lab/decision/schema.py:9-12`:

```python
class DecisionKind(str, Enum):
    APPROVE = "APPROVE"
    REJECT  = "REJECT"
    DEFER   = "DEFER"
```

Properties measured:

- It is an **in-memory dataclass** (`Decision`, frozen) with `to_dict()`
  emitting `execution_authorized=False`, `auto_build=False`, `auto_merge=False`.
- `lab/decision/queue.py::record_decision` returns a `Decision`; it persists
  nothing.
- `lab/binding/binder.py::bind_approved_decision` binds only `APPROVE`, and
  still only in `dry_run` / `prepare_pr` mode with no merge or deploy.
- There is **no `decisions` table** in any schema.
- There is **no `decision_kind` SQL column** anywhere.

### 5.3 The `decisions` table and `action_approval` — PROPOSED only

The review brief's claim that `decisions.decision_kind` permits only
`action_approval` is **not true of the baseline**:

| Claim | Measured | Status |
|---|---|---|
| A `decisions` table exists | `CREATE TABLE.*decisions` → 0 matches; `FROM/INTO decisions` → 0 | **ABSENT** |
| A `decision_kind` column exists | only Python attributes in `lab/binding/binder.py` | **ABSENT** |
| `action_approval` is a permitted value | `grep -rn action_approval` → 0; history pickaxe → 0 commits | **ABSENT** |
| Live decision vocabulary | `APPROVE / REJECT / DEFER` | **EXISTING (in-memory)** |

**If** a persistent decision record is required, it is a **PROPOSED** design:

```sql
-- PROPOSED — NOT PRESENT IN THE BASELINE. Do not implement under this contract.
CREATE TABLE decisions (
    id               TEXT PRIMARY KEY,
    subject          TEXT NOT NULL,
    decision_kind    TEXT NOT NULL,      -- see D-ENG-02 for the permitted domain
    action_scope     TEXT NOT NULL,      -- canonical JSON, bounded
    requested_by     TEXT NOT NULL,
    decided_by       TEXT NOT NULL,
    decided_at       REAL NOT NULL,      -- epoch seconds, matching ew_* units
    expires_at       REAL,               -- epoch seconds, nullable = no expiry
    consumed_at      REAL,
    consumed_by      TEXT,
    proposal_digest  TEXT NOT NULL,      -- sha256 over canonical proposal
    payload          TEXT NOT NULL,      -- canonical JSON of the approved action
    status           TEXT NOT NULL,      -- PENDING|APPROVED|REJECTED|CONSUMED|EXPIRED|REVOKED
    correlation_id   TEXT NOT NULL
);
```

**Reconciliation requirement (F-02).** A `CHECK (decision_kind IN
('action_approval'))` would make `APPROVE / REJECT / DEFER` unrepresentable in
the same column. The two vocabularies are therefore **not interchangeable**:

| Vocabulary | Meaning | Where it belongs |
|---|---|---|
| `APPROVE / REJECT / DEFER` | A human decision about an **opportunity** | In-memory `DecisionKind`, or a future `opportunity_decisions` record |
| `action_approval` | A decision authorizing **one bounded action** | A persistent approval record, if one is introduced |

This contract **recommends** (engineering decision **D-ENG-02**) that any
persistent decision table use a superset vocabulary with an explicit mapping,
rather than restricting the column to a single value, and that
`action_approval` be modelled as a *decision kind* distinct from the
opportunity decision vocabulary. This recommendation is **not approved** by
this document.

### 5.4 Existing approval authority controls **[EXISTING]**

| Control | Measured behavior | Evidence |
|---|---|---|
| Authentication | Every approval route requires `require_auth` | `api/approval_routes.py:173`, `:211`, `:248` |
| Authorization | Deciding requires `Govern` authority (`Flamekeeper`, or sovereign tier) | `:129`, `_require_govern_authority` |
| Self-approval | Prohibited: requester may not decide own request → HTTP 403 | `:211-247` |
| Self-rejection | Permitted (withdrawing one's own request) | `:248-270` |
| Subject scoping | Approval spendable only by requesting subject | `api/main.py:2250-2268` |
| Payload binding | Executed bytes are the approved bytes (`proposal_digest`) | `api/main.py:2269`, `:2284` |
| Single use | `consumed_at` blocks replay | `api/main.py:2261` |
| Separation of decision and execution | `approve` records a decision; execution is a distinct route | `api/approval_routes.py:18-21` |

### 5.5 Gaps in the existing approval model **[EXISTING — INCOMPLETE]**

| Gap | Measured | Consequence |
|---|---|---|
| No expiry field | `queue_approval` writes no TTL; no `expires_at` on the record (`:141-171`) | A pending approval never expires |
| Process-local only | `PENDING_APPROVALS: dict = {}` + `threading.Lock` (`:37-38`) | Not visible across processes or restarts |
| No durable audit | Decisions exist only in memory | A restart loses the decision record |
| No sole-operator detection | Self-approval is blocked, but there is no check that a *distinct* authority exists | A deployment with one human principal cannot approve at all — it fails closed by accident, not by design |

**No sole-operator exception.** Where independent approval is unavailable, the
correct state is an explicit **UNAVAILABLE** result, not a self-approval. This
is a required engineering decision (**D-ENG-03**).

---


### 5.6 Acceptance scopes — session, task, mission, result

Four scopes exist conceptually. Only one has a dedicated acceptance record.

| Scope | Owning subsystem | Durable record | Human actor identity | Authority evidence | Subject binding | Evidence / verification prerequisite | Relationship to other scopes |
|---|---|---|---|---|---|---|---|
| **Session / checkpoint** | Engineering Lab | `el_sessions.state` (TEXT, unenforced vocabulary) | **not recorded** (only `subject_ref`) | none | `subject_ref` | none enforced | none; a checkpoint, not an acceptance |
| **Task** | SolSpire | `project_tasks.status` only (default `open`, no CHECK) | **not recorded** | none | via `project_id` | none | none; no task-acceptance record exists |
| **Mission / delivery** | Weaver | mission checkpoint JSON (`weaver/mission_state.py`) with `history[].actor` as a **string** (`agent`/`human`), not a verified identity | recorded as a string only | phase gate (`HUMAN_PHASES`) — incomplete (§8.1) | `mission_id` | none enforced | `SHIPPED` is a phase, not an acceptance row |
| **Production (completion-scoped)** | Weaver | `ew_production_acceptances` | `accepting_authority` string | **required**: matching `ew_authority_events` row with `action ∈ {ACCEPT_PRODUCTION, APPROVE_PRODUCTION}` for subject+actor+context (`:740-750`) | `subject` | `ew_completions.status = COMPLETED` | completion-scoped, not mission-scoped |
| **Result** | Weaver | `ew_acceptances` | `accepting_authority` string | **not verified** (free string) | `subject` | `ew_verifications.verdict = VERIFIED`, causal `correlation_id` | no task/mission link |

**Explicit statement:** `ew_acceptances` currently provides **result
acceptance only**. No physical evidence in the baseline establishes durable
task-level or mission-level acceptance. Human acceptance must never be inferred
from a populated `accepting_authority` string.

### 5.7 Fixed governance constraints (normative — not decisions)

The following are already fixed by the governance invariants (§2.1). They are
**not** open questions and must not appear in the decision register.

| ID | Constraint |
|---|---|
| **NC-GOV-1** | **No sole-operator exception.** Where an independent approver is unavailable, the approval state is `UNAVAILABLE`. Self-approval is never the fallback. |
| **NC-GOV-2** | **Self-approval is prohibited.** A requester may not decide its own approval request. |
| **NC-GOV-3** | **Envelope integrity and artifact-byte integrity are distinct properties.** Where artifact bytes are available, both are required; neither substitutes for the other. |
| **NC-GOV-4** | Evidence ≠ verification ≠ acceptance ≠ authorization to execute. No step implies the next. |
| **NC-GOV-5** | An agent may not enter any human-only phase. |
| **NC-GOV-6** | An acceptance outcome is not a decision history; a decision history is not an acceptance. |

### 5.8 Authority chain — authenticated principal to acceptance (B-04)

An authority-event row is **stronger** evidence than a free string, but it is
**not proof of verified human authority**. Measured: `authority_event()`
(`weaver/enterprise_orchestration.py:448-461`) accepts `actor`, `origin`, and
`authentication_context` as **caller-supplied parameters** and inserts them
verbatim. `authorize()` (`:463-488`) checks subject match, action vocabulary,
and causal binding — but **not** that `actor` is an authenticated human.

Required chain:

```
Authenticated principal → verified human identity → authority grant
→ scoped authority event → acceptance record
```

| Link | Required property | Current status |
|---|---|---|
| Authenticated principal | `uid` from a verified token | **EXISTING** at the API boundary; `api/auth.py::get_current_user` is optional and returns `None` for anonymous callers |
| Verified human identity | distinguishes a human account from an agent or service credential | **UNPROVABLE** — no human/agent marker measured |
| Authority grant | scoped, recorded, revocable independently of the event it authorizes | **PARTIAL** — `ew_authority_events` records an action, not a grant record |
| Scoped authority event | a caller cannot fabricate `actor` / `authentication_context` | **NOT ENFORCED** — caller-supplied |
| Acceptance record | references the event and the exact subject and scope | **PARTIAL** — production acceptance requires an event; result acceptance does not |

**Consequence:** describe `ew_production_acceptances` as having **stronger
authority evidence**, never as verified human authority. IMPL-02 must not be
read as "copy the production-acceptance mechanism and the identity problem is
solved". The same limit applies to `mission_acceptances.principal_uid`
(§8.8.3): identity-linked is not verified human.

## 6. Approval durability and cross-process cutover

### 6.1 Current substrate **[EXISTING]**

```
api/approval_routes.py:37  PENDING_APPROVALS: dict = {}
api/approval_routes.py:38  APPROVAL_LOCK = threading.Lock()
```

- Storage: **process memory**.
- Visibility: single process only.
- Durability: none; a restart discards every pending and decided approval.
- Concurrency: guarded by an in-process lock; no cross-process lock.
- Expiry: none.
- Idempotency: `consumed_at` prevents double-spend *within one process*.

### 6.2 What SQLite can and cannot guarantee **[MEASURED CONSTRAINT]**

SQLite can make an approval consumption and a durable execution-intent row
**atomic with each other**, because both are writes to the same file in one
transaction. SQLite **cannot** make an external tool side effect atomic with a
database commit: the side effect happens outside the database.

Three different guarantees must therefore be stated separately:

| Guarantee | Achievable? | Mechanism |
|---|---|---|
| **At-most-once authorization consumption** | Yes | One conditional `UPDATE … WHERE consumed_at IS NULL AND status='APPROVED'`; row-count must be 1 |
| **At-least-once execution attempts** | Yes | Durable intent/outbox row plus a lease and retry loop |
| **Effectively-once external outcome** | **Only if the tool supports an idempotency key** | The key must be passed to the tool and honoured by it; otherwise not guaranteed |

**Do not promise exactly-once execution.** v1.0 of this document did; that
promise was unsupported and is withdrawn.

#### Ordering analysis

| Ordering | Crash point | Result | Verdict |
|---|---|---|---|
| Consume, then execute | after commit, before side effect | approval consumed, action never ran | **Safe but not live**: no duplicate, but recovery is required |
| Consume, then execute | after side effect, before result write | side effect done, result unknown | **UNKNOWN**: reconcile, never blind-retry |
| Execute, then consume | after side effect, before commit | approval unconsumed; retry can duplicate | **Unsafe** |
| Consume + intent in one transaction, then execute | any point | intent row exists for every consumed approval | **Required design** |

### 6.3 Proposed execution protocol **[PROPOSED]**

#### 6.3.1 Two state machines (B-10)

Attempt outcome and intent lifecycle are **separate**. A failed attempt does
not imply a failed intent.

**Attempt outcome** (`execution_attempts.outcome`):

| Outcome | Meaning |
|---|---|
| `SUCCEEDED` | the tool reported success and the effect is applied |
| `FAILED_NOT_APPLIED` | the tool reported failure and **no** effect was applied |
| `FAILED_APPLIED` | the tool reported failure but an effect **was** applied |
| `UNKNOWN` | the outcome cannot be established |

**Intent lifecycle** (`execution_intents.state`):

| State | Meaning | Terminal? |
|---|---|---|
| `PENDING` | no live attempt; ready for T2 | no |
| `ATTEMPT_STARTED` | an attempt exists and may be running | no |
| `RECONCILIATION_REQUIRED` | outcome needs a probe or a human decision | no |
| `SUCCEEDED` | effect applied and confirmed | yes |
| `FAILED` | terminal with **no** effect applied | yes |
| `CLOSED_WITH_EFFECT` | terminal with an external effect (success, or failure after effect) | yes |

**Transitions**

| From | Event | To |
|---|---|---|
| `PENDING` | T2 commits | `ATTEMPT_STARTED` |
| `ATTEMPT_STARTED` | attempt `SUCCEEDED` | `SUCCEEDED` |
| `ATTEMPT_STARTED` | attempt `FAILED_NOT_APPLIED`, retries remain | `PENDING` (new attempt on next T2) |
| `ATTEMPT_STARTED` | attempt `FAILED_NOT_APPLIED`, retries exhausted | `FAILED` |
| `ATTEMPT_STARTED` | attempt `FAILED_APPLIED` | `CLOSED_WITH_EFFECT` |
| `ATTEMPT_STARTED` | attempt `UNKNOWN`, or lease expiry | `RECONCILIATION_REQUIRED` |
| `RECONCILIATION_REQUIRED` | probe resolves `SUCCEEDED` | `SUCCEEDED` |
| `RECONCILIATION_REQUIRED` | probe resolves `FAILED_NOT_APPLIED` | `PENDING` or `FAILED` |
| `RECONCILIATION_REQUIRED` | probe resolves `FAILED_APPLIED` | `CLOSED_WITH_EFFECT` |
| `RECONCILIATION_REQUIRED` | evidence establishes `FAILED_NOT_APPLIED` **and** a human authorizes | `PENDING` |
| `RECONCILIATION_REQUIRED` | human closes | `FAILED` or `CLOSED_WITH_EFFECT` |
| `RECONCILIATION_REQUIRED` | risk-accepted forced retry (separate operation) | `PENDING` with `forced_retry=true` |

**Retry rules**

- Only `FAILED_NOT_APPLIED` permits a new attempt under the same intent.
- Every retry is a **new attempt row** with its own id and `retry_of` pointing
  at the original attempt.
- The `idempotency_key` stays **stable** across retries of the same intent.
- `FAILED_APPLIED` is **never** retried; it closes as `CLOSED_WITH_EFFECT` so
  downstream systems cannot read "failure" as "nothing happened".
- `SUCCEEDED` is never retried.
- A human decision after `RECONCILIATION_REQUIRED` may authorize a retry under
  the **same** intent **only after evidence establishes `FAILED_NOT_APPLIED`**.
  Human authorization is **not** evidence of no-effect.
- An unresolved outcome (`UNKNOWN`, `INCONCLUSIVE`, `UNAVAILABLE`) remains in
  `RECONCILIATION_REQUIRED` until it is resolved or explicitly closed.
- If the business requires a retry despite an unresolved outcome, that is a
  **separate, explicitly risk-accepted operation**: it is recorded with the
  accepting authority, the rationale, and `forced_retry=true` on the new
  attempt. It is never an ordinary retry and must not be reported as one.
- A human decision never creates a second intent for the same approval; a new
  approval requires a new decision.

#### 6.3.2 Records

| # | Record | Purpose | Uniqueness |
|---|---|---|---|
| 1 | `decisions` (§5.3) | The approval decision | one row per approval |
| 2 | `execution_intents` (outbox) | Durable statement that a consumed approval *will* be executed | one row per approval; `UNIQUE(decision_id)` |
| 3 | `execution_attempts` | Each try, with lease and fencing token | many per intent |
| 4 | external side effect | The tool call | governed by `idempotency_key` |
| 5 | `execution_results` | Terminal outcome per attempt | one per attempt |

#### 6.3.3 Protocol and transaction boundaries (B-06)

Exactly three transactions. Each is one unit of work; no dispatch may occur
before its authorizing transaction commits.

| Txn | Writes | Precondition | On rollback |
|---|---|---|---|
| **T1** | consume `decisions`; insert `execution_intents(state='PENDING')` | decision `APPROVED`, unconsumed, unexpired | nothing happens |
| **T2** | increment `fencing_token`; create `execution_attempts(state='STARTED')`; set intent `ATTEMPT_STARTED` | intent `PENDING`; fence matches | intent stays `PENDING`, **no attempt exists** |
| **T3** | set attempt **outcome**; set intent state per §6.3.1 | attempt fence equals the current fence | attempt stays `STARTED`, intent `ATTEMPT_STARTED` → reconcile |

Order:

1. **T1** — consume the approval and create the intent atomically.
2. **T2** — create the attempt row **in the same transaction** that takes the
   lease and records `ATTEMPT_STARTED`. **The commit of T2 is the dispatch
   authorization.** A worker must not dispatch before T2 commits.
3. **Dispatch** the external call, passing `idempotency_key` where the tool
   supports it (§6.3.4).
4. **T3** — record the result conditional on the fencing token. A stale token
   updates zero rows and the result is discarded as a discarded observation.
5. **Lease expiry** moves the intent to `UNKNOWN` (§6.3.4).
6. **Reconcile** to `SUCCEEDED`, `FAILED`, or `RECONCILIATION_REQUIRED`.
7. **Never re-consume.** A consumed approval is never made consumable again.
8. **Never blind-retry an `UNKNOWN`.**

`LEASED` exists only **inside** T2. It is never observable after a commit:
either T2 commits (state `ATTEMPT_STARTED`, attempt exists) or it rolls back
(state `PENDING`, no attempt).

#### 6.3.3.1 Crash windows

| Crash point | Durable state | Safe inference |
|---|---|---|
| before T1 commit | no intent | **not executed** |
| after T1, before T2 commit | intent `PENDING`, **no attempt** | **not executed** — dispatch cannot precede the T2 commit |
| after T2 commit, before dispatch | intent `ATTEMPT_STARTED`, attempt `STARTED` | **cannot infer non-execution** — dispatch may have occurred between commit and crash → reconcile |
| after dispatch, before T3 | `ATTEMPT_STARTED` | reconcile |
| after T3 | terminal | none |

The single-transaction rule for T2 exists precisely to remove the window in
which a worker holds a lease but no attempt record exists.

#### 6.3.4 External guarantees, probe results and reconciliation (B-06)

Passing an `idempotency_key` is **not** a guarantee. The tool must guarantee
one effect per key, including when the first request is still executing or its
response was lost.

| Class | Definition | Automatic retry |
|---|---|---|
| `TOOL_ENFORCED` | The tool guarantees one effect per key, including in-flight duplicates and lost responses | **Allowed** |
| `CALLER_REQUESTED` | The caller sends a key; the tool makes no guarantee | **Not allowed** |
| `STATUS_LOOKUP` | An authoritative status query exists | Probe first |
| `NONE` | Neither idempotency nor status lookup | `RECONCILIATION_REQUIRED` |
| `UNKNOWN` | Capability not established | `RECONCILIATION_REQUIRED` |

**Only `TOOL_ENFORCED` supports retry on the strength of idempotency alone.**

Authoritative probe results:

| Probe result | Attempt outcome | Intent transition |
|---|---|---|
| `SUCCEEDED` | `SUCCEEDED` | `SUCCEEDED` |
| `FAILED_NOT_APPLIED` | `FAILED_NOT_APPLIED` | `PENDING` (retry) or `FAILED` |
| `FAILED_APPLIED` | `FAILED_APPLIED` | `CLOSED_WITH_EFFECT`; no retry |
| `INCONCLUSIVE` | `UNKNOWN` | `RECONCILIATION_REQUIRED` — **never** reassignment |
| `UNAVAILABLE` | `UNKNOWN` | `RECONCILIATION_REQUIRED` |

Lease-expiry rules:

| Situation | Permitted action |
|---|---|
| Intent `PENDING`, no attempt | Reassign is safe |
| Intent `ATTEMPT_STARTED`, tool `TOOL_ENFORCED` | Reassign with a **higher fencing token**; stale writes are rejected |
| Intent `ATTEMPT_STARTED`, tool `STATUS_LOOKUP` | Probe; `INCONCLUSIVE` → `RECONCILIATION_REQUIRED` |
| Intent `ATTEMPT_STARTED`, tool `CALLER_REQUESTED` / `NONE` / `UNKNOWN` | **No reassignment.** `RECONCILIATION_REQUIRED`; human decision |
| Stale worker returns after reassignment | Its write fails the fence and is recorded as a discarded observation, never as the outcome |

Required properties:

- **Fencing token** is mandatory; a result write is conditional on the token
  that produced it.
- **Lease expiry alone never authorizes reassignment** once an attempt exists.
- **An inconclusive probe is not permission to reassign.**
- **No tool capability** means `RECONCILIATION_REQUIRED`, never an automatic
  retry.

#### 6.3.5 Forced retry — concurrency and risk controls (B-10)

A forced retry is the only path that may run while the previous attempt is
still potentially active. It is never an ordinary retry.

Before dispatch, the authorization record must contain:

| Field | Requirement |
|---|---|
| `prior_attempt_id` | the attempt whose outcome is unresolved |
| `prior_attempt_may_be_active` | `true` unless quiescence is proven |
| `quiescence_evidence` | cancellation confirmation or authoritative status probe, when claimed |
| `tool_capability` | `TOOL_ENFORCED` / `STATUS_LOOKUP` / `CALLER_REQUESTED` / `NONE` / `UNKNOWN` |
| `risk_basis` | `QUIESCENCE_PROVEN` \| `TOOL_ENFORCED` \| `CONCURRENT_DUPLICATE_RISK_ACCEPTED` |
| `quiescence_evidence_ref` / `_digest` | required when `risk_basis=QUIESCENCE_PROVEN` |
| `capability_evidence_ref` / `_digest` | required when `risk_basis=TOOL_ENFORCED` |
| `risk_acceptance_event_id` | required when `risk_basis=CONCURRENT_DUPLICATE_RISK_ACCEPTED` |
| `authorized_by` | verified authority (§5.8) |
| `authority_event_id` | scoped authority event |
| `rationale` | free text |
| `correlation_id` | ties to the intent |

**Each risk basis is conditional on evidence. An enum value is not proof of
the condition it names.**

| `risk_basis` | Required evidence | Validator |
|---|---|---|
| `QUIESCENCE_PROVEN` | `quiescence_evidence_ref` + digest from an independent cancellation confirmation or authoritative status source | ref resolves, digest verifies, evidence timestamp is after the prior attempt started |
| `TOOL_ENFORCED` | `capability_evidence_ref` + digest: a tool contract, conformance test, or provider attestation | evidence names the same tool and the same idempotency-key semantics; a bare enum value is rejected |
| `CONCURRENT_DUPLICATE_RISK_ACCEPTED` | `risk_acceptance_event_id`: an authority event by a verified human, bound to this intent and this prior attempt | event exists, is unrevoked, subject and scope match; a generic approval does not satisfy it |

- A basis whose evidence is missing, unverifiable, or stale is rejected and the
  forced retry is refused.
- The risk-acceptance event is bound to one intent and one prior attempt and
  cannot be reused for another.
- The evidence digests are verified at dispatch time, not merely recorded.

Rules:

- If `prior_attempt_may_be_active=true` and `risk_basis` is not
  `QUIESCENCE_PROVEN` or `TOOL_ENFORCED`, the authorization must explicitly
  accept concurrent duplicate-effect risk.
- The new attempt carries `forced_retry=true` and
  `forced_retry_authorization_id`.
- The prior attempt's outcome is **not** rewritten. It remains `UNKNOWN` or
  `FAILED_APPLIED` as recorded.
- Reporting and reconciliation must surface the attempt as forced. It may
  never be aggregated into ordinary retry counts, and it may not be relabelled
  as an ordinary retry.
- A forced retry does not establish `FAILED_NOT_APPLIED`; the intent returns to
  `PENDING` only under this explicit risk acceptance.

### 6.4 Crash and recovery matrix **[PROPOSED]**

| Crash point | Durable state | Recovery action | Duplicate risk |
|---|---|---|---|
| before T1 commit | no intent | safe to consume | none |
| inside T1 | rolled back | safe to consume | none |
| after T1, before T2 commit | intent `PENDING`, no attempt | lease and execute | none |
| after T2 commit, before dispatch | intent `ATTEMPT_STARTED`, attempt `STARTED` | treat as uncertain; probe or reconcile | **cannot be excluded** — dispatch may have occurred |
| after dispatch, before T3 | `ATTEMPT_STARTED` | probe or `RECONCILIATION_REQUIRED` | **present unless `TOOL_ENFORCED`** |
| attempt `FAILED_NOT_APPLIED`, retries remain | intent `PENDING` | new attempt, same idempotency key | none (no effect) |
| attempt `FAILED_APPLIED` | intent `CLOSED_WITH_EFFECT` | no retry; downstream sees the effect | none |
| stale worker returns after reassignment | higher fence held by another worker | stale write rejected by fence | none (write discarded) |
| after T3 | terminal | none | none |
| during reconciliation | `RECONCILIATION_REQUIRED` | probe or human decision | governed by the resolution |

### 6.5 Cutover properties **[PROPOSED]**

| Property | Requirement |
|---|---|
| Owning database | The canonical shared SQLite file (DB-S) or a separately declared owner; must be named before implementation |
| Atomic consume | Conditional update with row-count check |
| Expiry | `expires_at` compared inside the consume statement |
| Idempotency | Repeat consume returns the recorded `consumed_at`; never executes twice |
| Concurrency | SQLite WAL + write transaction; no in-memory lock as the only guard |
| Cross-process visibility | Any process reading the same file sees the same state |
| Fencing | Every lease carries a monotonically increasing token; result writes are conditional on it |
| Cutover | **No dual-write.** Single source of truth; drain or explicitly migrate in-flight approvals |
| Rollback | Falling back to memory must not resurrect consumed approvals |
| Failure handling | A failed DB write is never reported as a memory success |

A cutover that cannot guarantee every property above is **BLOCKED**.

### 6.6 Explicitly forbidden assumptions

- Do not assume an in-memory-to-database dual write is safe.
- Do not treat a memory write as a durable decision if the DB write failed.
- Do not allow two processes to consume the same approval.
- Do not serve a stale process-local cache after cutover.
- Do not claim exactly-once execution without a tool-level idempotency guarantee.
- Do not treat a lease expiry as proof that an external operation did not run.
- Do not reassign an `ATTEMPT_STARTED` intent against a non-idempotent tool
  without an authoritative status probe or a human reconciliation decision.

## 7. Evidence and digest semantics

### 7.1 Three concepts that must not be conflated

| Concept | Question answered | Measured support |
|---|---|---|
| **Evidence envelope identity / integrity** | "Is this the same evidence record, unmodified?" | `ew_evidence` has no digest column **[EXISTING — INCOMPLETE]** |
| **Artifact-byte integrity** | "Are these the exact bytes that were produced?" | No artifact digest column in `ew_evidence`; `el_artifacts` stores `payload` with no digest **[EXISTING — INCOMPLETE]** |
| **Provenance / revision binding** | "Which revision and producer produced this?" | `ew_canonical_records.payload_hash` covers the *payload*, not the artifact; `/api/version` exposes `source_revision` **[EXISTING]** |

### 7.2 What the baseline actually hashes **[EXISTING]**

`weaver/enterprise_orchestration.py:384-388`:

```python
payload_hash = hashlib.sha256(_json(raw_payload).encode()).hexdigest()
```

- Bytes hashed: the canonical JSON of `raw_payload`
  (`_json` = `json.dumps(..., ensure_ascii=False, sort_keys=True, separators=(",", ":"))`).
- Encoding: UTF-8.
- Algorithm: SHA-256, hex.
- It covers the **canonical record payload**, not any artifact on disk and not
  the evidence envelope.

**Therefore: hashing envelope metadata does not prove artifact-byte
integrity.** No part of the baseline does.

### 7.3 Physical decision: additive extension of `ew_evidence` **[PROPOSED]**

Two options were considered:

| Option | Description | Assessment |
|---|---|---|
| **A. Additive extension of `ew_evidence`** (chosen) | Add the missing envelope columns to the existing 8-column table | One canonical evidence identity; legacy rows keep their identity; no dual record |
| B. New `evidence_envelopes` table | Separate table keyed to `ew_evidence.id` | Allows multiple envelopes per evidence, but creates two records for one evidence and an ambiguous "canonical" record |

**Chosen: A.** Rationale: evidence identity must remain single. A second table
would make "the canonical evidence record" ambiguous and would require every
reader to join. The cost is a wider table, mitigated by nullable columns whose
requiredness is enforced at the writer for new rows.

Existing columns (measured): `id`, `subject`, `execution_attempt_id`,
`source_ref`, `evidence_type`, `content_or_ref`, `captured_at`,
`correlation_id` — plus FK `execution_attempt_id → ew_execution_attempts(id)`.

### 7.4 Complete logical → physical mapping

| Logical field | Physical column | Status | Notes |
|---|---|---|---|
| `evidence_id` | `id` | EXISTING | PK |
| `subject_ref` | `subject` | EXISTING | NOT NULL |
| `producer` | `producer` | **NEW** | module + version |
| `claim` | `claim` | **NEW** | free text |
| `artifact_ref` | `source_ref` | EXISTING (semantic widening declared) | existing rows keep reference-only meaning |
| `artifact_kind` | `artifact_kind` | **NEW** | `file|blob|url|inline` |
| `revision_ref` | `revision_ref` | **NEW** | commit SHA or content revision |
| `revision_source` | `revision_source` | **NEW** | `render_git_commit|git|none` |
| `envelope_digest` | `envelope_digest` | **NEW** | sha256 over canonical envelope |
| `artifact_digest` | `artifact_digest` | **NEW** | sha256 over artifact **bytes** |
| `artifact_digest_alg` | `artifact_digest_alg` | **NEW** | `sha256` |
| `capture_ts` | `capture_ts_us` | **NEW** | integer microseconds; the **only** authoritative digest input |
| legacy display time | `captured_at` | EXISTING | REAL epoch seconds; **display only, never a digest input** |
| `binding_class` | `binding_class` | **NEW** | `BYTES|ENVELOPE|REFERENCE_ONLY|LEGACY_REFERENCE_ONLY` |
| `correlation_ref` | `correlation_id` | EXISTING | NOT NULL |
| `task_ref` | `task_ref` | **NEW** | logical reference |
| `mission_ref` | `mission_ref` | **NEW** | logical reference |
| `supersedes_ref` | `supersedes_ref` | **NEW** | logical self-reference |
| `payload` | `content_or_ref` | EXISTING | canonical JSON |
| `evidence_type` | `evidence_type` | EXISTING | NOT NULL |
| `execution_attempt_id` | `execution_attempt_id` | EXISTING | FK to `ew_execution_attempts` |

New columns required: **13** (`producer`, `claim`, `artifact_kind`,
`revision_ref`, `revision_source`, `envelope_digest`, `artifact_digest`,
`artifact_digest_alg`, `binding_class`, `task_ref`, `mission_ref`,
`supersedes_ref`, `capture_ts_us`).

> v1.0's proposed migration added only `artifact_digest`, `binding_class` and
> `revision_ref`, which did **not** implement the envelope in §7.3. This is
> corrected in §11.4.

### 7.5 Canonicalization and digest rules (normative) — D-01

#### 7.5.1 Binding-class validity matrix

| Binding class | `envelope_digest` | `artifact_digest` | Artifact bytes | Guarantee asserted |
|---|---|---|---|---|
| `BYTES` | **Required** | **Required** | Must be present | The envelope is complete and hashed, **and** the exact artifact bytes are bound |
| `ENVELOPE` | **Required** | Absent (NULL) | Not required | The envelope is complete and hashed; the artifact is referenced but **not** byte-bound |
| `REFERENCE_ONLY` | Optional (may be NULL) | Absent (NULL) | Absent | Only a pointer exists; **no completeness claim** is made |
| `LEGACY_REFERENCE_ONLY` | Absent (NULL) | Absent (NULL) | Not established | Pre-migration row; nothing may be inferred |

`ENVELOPE` and `REFERENCE_ONLY` are **different provenance guarantees**, not
synonyms: `ENVELOPE` asserts a complete, hashed envelope; `REFERENCE_ONLY`
asserts only that a reference exists. A reader must not upgrade one to the
other.

Writer invariants:

- `binding_class` is mandatory on every new row.
- `BYTES` requires both digests and the bytes at capture time.
- `ENVELOPE` requires `envelope_digest` and forbids `artifact_digest`.
- `REFERENCE_ONLY` may omit `envelope_digest`; it must never carry
  `artifact_digest`.
- `LEGACY_REFERENCE_ONLY` is written only by the backfill.

#### 7.5.2 Canonical JSON profile — ARK-CJ/1 (B-07)

ARK-CJ/1 is a **custom** profile. It is deliberately **not** RFC 8785 (JCS):
JCS orders keys by UTF-16 code unit and permits exponent number forms; ARK-CJ/1
orders by Unicode code point and permits **integers only**. A conforming
implementation must not substitute a JCS library and assume equivalence.

**Input validation (before serialization)**

| Rule | Requirement |
|---|---|
| Duplicate keys | Reject the document if any object contains the same key twice |
| NFC collisions | Normalize every key to NFC, then reject if two distinct input keys collide |
| Unpaired surrogates | Reject |
| Top level | Must be an object |
| Non-finite numbers | Reject `NaN`, `Infinity`, `-Infinity` |

**Serialization**

| Rule | Requirement |
|---|---|
| Encoding | UTF-8, **no BOM**, no trailing newline |
| Whitespace | None; separators `,` and `:` |
| Key order | Unicode **code point** order (UTF-32), after NFC |
| Strings | NFC-normalized; escape only `"`, `\`, and U+0000–U+001F as lowercase `\u00xx`; every other character is literal UTF-8 |
| Numbers | **Integers only**: `0` or `-?[1-9][0-9]*` |
| Negative zero | **Rejected** |
| Exponent / decimal / leading zero / `+` | **Rejected** (`1.0`, `1e0`, `1E0`, `01`, `+1` are not canonical) |
| Booleans / null | `true`, `false`, `null` |
| Arrays | Order preserved; never sorted |

**Number policy.** JSON numbers carry integers only. Any non-integer quantity
(a rate, a money amount, a measurement) must be carried as a **decimal string**
with a declared scale, for example `"0.10"`. This removes floating-point
formatting from the digest path entirely.

**Timestamp policy (B-09).**

1. **Authoritative value.** `capture_ts_us` is an integer count of microseconds
   since the Unix epoch. It is the only timestamp that enters the digest.
   `captured_at` (REAL) is display/compatibility only.
2. **Domain.** `-2**53 < capture_ts_us < 2**53`. Negative values (pre-1970) are
   **permitted**; the domain is the safe-integer range, not `us >= 0`. A
   product restriction to post-epoch timestamps, if required, is a separate
   policy and must be stated as such.
3. **New writes** supply `capture_ts_us` directly.
4. **Migration conversion is exact or refused.** Reject `NaN`, `+Infinity`, and
   `-Infinity` before conversion. For a finite binary64 `ts`:

   ```
   f = Fraction.from_float(ts) * 1_000_000   # exact rational, no rounding
   require f.denominator == 1                # ts is exactly an integer µs
   us = f.numerator
   require -2**53 < us < 2**53
   otherwise reject
   ```

   `Fraction.from_float` is exact for every finite double, and the
   multiplication is exact rational arithmetic. Equality of two floating-point
   expressions is **not** used, because both sides may be rounded.
5. **Consequence, stated plainly.** A binary64 can equal `us/1e6` exactly only
   when the value is a dyadic rational, i.e. a multiple of 1/64 s
   (15.625 ms). Arbitrary microsecond values are therefore **not** exactly
   representable in REAL. This is expected: REAL is not the authoritative
   source.
6. **Rounded migration is a different operation.** If an operator must migrate
   a legacy REAL that is not exactly representable, the conversion is recorded
   as `ts_conversion='rounded_from_real'`, the original REAL is retained for
   audit, and the row's `binding_class` is capped at `REFERENCE_ONLY`. It never
   claims byte or envelope integrity and never carries a digest.
7. **Legacy rows** with `binding_class='LEGACY_REFERENCE_ONLY'` carry no digest;
   no conversion is performed for them.

**Boundary vectors (exact rational evaluation)**

| `ts` (binary64) | `Fraction.from_float(ts)*1e6` | Exact? | `us` | Outcome |
|---|---|---|---|---|
| `1.5625` | `1562500/1` | yes | `1562500` | accept |
| `1767225600.0` | `1767225600000000/1` | yes | `1767225600000000` | accept |
| `0.015625` | `15625/1` | yes | `15625` | accept |
| `0.000001` | denominator `73786976294838206464` | no | — | reject |
| `0.001` | denominator `18014398509481984` | no | — | reject |
| `1.0000001` | denominator `70368744177664` | no | — | reject |
| `-1.5625` | `-1562500/1` | yes | `-1562500` | accept (negatives permitted) |
| `9007199254740991.0` | `9007199254740991000000/1` | yes | out of range | reject (range) |
| `2**53` | `9007199254740992000000/1` | yes | out of range | reject (range) |

The rejection of `0.000001` and `0.001` is the point: they are ordinary
timestamps that a tolerance test would silently accept.

**Digests.** `payload_digest = sha256(canonical payload bytes)`;
`envelope_digest = sha256(canonical envelope bytes excluding envelope_digest)`.
Both are lowercase hex.

#### 7.5.3 Envelope coverage

Exactly these keys, all present:

`evidence_id`, `subject_ref`, `producer`, `claim`, `artifact_ref`,
`artifact_kind`, `revision_ref`, `revision_source`, `capture_ts`,
`binding_class`, `correlation_ref`, `task_ref`, `mission_ref`,
`supersedes_ref`, `payload_digest`.

#### 7.5.4 Verification

Recompute and compare. A mismatch is `FAIL`, never a warning. A record whose
class and digests disagree with §7.5.1 is `FAIL` regardless of digest match.

**Forbidden inferences:** a present `artifact_ref` does not imply a digest; a
present `envelope_digest` does not imply artifact-byte integrity; a matching
envelope does not establish provenance; `REFERENCE_ONLY` does not imply
`ENVELOPE`.

#### 7.5.5 Conformance test vectors (B-07)

A conforming implementation must reproduce these exactly. Vectors use the
envelope shape of §7.5.3 with `binding_class="REFERENCE_ONLY"` and
`capture_ts = 1767225600000000` (2026-01-01T00:00:00Z).

**V1 — key ordering**

```
input payload      {"z":1,"a":"x"}
canonical payload  {"a":"x","z":1}
payload_digest     8d6a75ac86d8b51bb56acfbb96108ed81474aa3504c317f77c0c576bde387cd3
canonical envelope {"artifact_kind":null,"artifact_ref":null,"binding_class":"REFERENCE_ONLY","capture_ts":1767225600000000,"claim":null,"correlation_ref":"corr-1","evidence_id":"ev-1","mission_ref":null,"payload_digest":"8d6a75ac86d8b51bb56acfbb96108ed81474aa3504c317f77c0c576bde387cd3","producer":"test/1.0","revision_ref":null,"revision_source":"none","subject_ref":"uid-1","supersedes_ref":null,"task_ref":null}
envelope_digest    4c892960675c05a43f383951b1defc04de7674a3a775bb2abe740091cdb8b6b2
```

**V2 — Unicode NFC**

```
input payload      {"note":"café"}          (NFC; NFD "cafe\u0301" must yield the same bytes)
canonical payload  {"note":"café"}
payload_digest     a84c174531ab46d58aaeb9c85aed22981d418f25bead412cd282e97f427a0ba1
canonical envelope {"artifact_kind":null,"artifact_ref":null,"binding_class":"REFERENCE_ONLY","capture_ts":1767225600000000,"claim":"café","correlation_ref":"corr-1","evidence_id":"ev-1","mission_ref":null,"payload_digest":"a84c174531ab46d58aaeb9c85aed22981d418f25bead412cd282e97f427a0ba1","producer":"test/1.0","revision_ref":null,"revision_source":"none","subject_ref":"uid-1","supersedes_ref":null,"task_ref":null}
envelope_digest    7882f26d209ebf109d7fdcda1638126e10b67765c18f9e27e6926c4c3bbcf265
```

**V3 — decimal carried as a string**

```
input payload      {"rate":"0.10","n":10}
canonical payload  {"n":10,"rate":"0.10"}
payload_digest     90af9bf8914a780f9c71eea1760dddbd157b0b79b27bbb7114bd2e1a9dc60986
canonical envelope {"artifact_kind":null,"artifact_ref":null,"binding_class":"REFERENCE_ONLY","capture_ts":1767225600000000,"claim":null,"correlation_ref":"corr-1","evidence_id":"ev-1","mission_ref":null,"payload_digest":"90af9bf8914a780f9c71eea1760dddbd157b0b79b27bbb7114bd2e1a9dc60986","producer":"test/1.0","revision_ref":null,"revision_source":"none","subject_ref":"uid-1","supersedes_ref":null,"task_ref":null}
envelope_digest    50a792196b419c7774b5d2b368aa023a45187b20b15680d1f6a064355f2c3370
```

**Negative vectors — each must be rejected**

| Input | Reason |
|---|---|
| `{"a":1,"a":2}` | duplicate key |
| `{"é":1,"e\u0301":2}` | NFC key collision |
| `{"n":-0}` | negative zero |
| `{"n":1.0}` / `{"n":1e0}` / `{"n":01}` / `{"n":+1}` | non-integer lexical form |
| `{"n":NaN}` / `{"n":Infinity}` | non-finite |
| `{"s":"\ud800"}` | unpaired surrogate |
| `capture_ts` REAL where `Fraction.from_float(ts)*1e6` is not an integer | not exactly representable at microsecond precision |

### 7.6 Backfill strategy **[PROPOSED]**

| Step | Action | Determinism |
|---|---|---|
| 1 | Add the 13 columns as nullable | schema-only |
| 2 | Set `binding_class='LEGACY_REFERENCE_ONLY'` for every pre-migration row | constant rule |
| 3 | Set `revision_source='none'` for every pre-migration row | constant rule |
| 4 | Leave `envelope_digest`, `artifact_digest`, `artifact_digest_alg`, `producer`, `claim`, `artifact_kind`, `revision_ref`, `task_ref`, `mission_ref`, `supersedes_ref`, `capture_ts_us` NULL | **no fabricated values** |
| 5 | Enforce the §7.5.1 matrix at the writer: `binding_class` NOT NULL; `envelope_digest` required for `BYTES`/`ENVELOPE`; `artifact_digest` required only for `BYTES` and forbidden otherwise | writer validation |
| 6 | Re-run backfill twice; output must be byte-identical | idempotency test |

No digest is computed retroactively, because a digest computed after capture
attests only to the backfill, not to the original capture.

## 8. Lifecycle and authority state machines

### 8.1 Mission / delivery **[EXISTING]**

Phases (`weaver/mission_state.py:26-44`):

```
INTENT → MISSION_CREATED → AUTHORIZED → PLANNED → EXECUTING → INTEGRATING
→ VERIFYING → REVIEWING → RELEASE_READY → HUMAN_RELEASE_APPROVAL → MERGING
→ DEPLOYING → PRODUCTION_VERIFICATION → SHIPPED
```

`ABANDONED` is reachable from most states; `VERIFYING`/`REVIEWING` loop back to
`EXECUTING`.

#### Complete required transition matrix

"Enforced today?" reports the measured behaviour of `advance()`
(`weaver/mission_state.py:98-120`) and its callers. `weaver/mission_runner.py` calls
`advance()` with the **default actor `agent`** for every step it drives
(`weaver/mission_runner.py:206-216`), so a phase that is not in `HUMAN_PHASES`
is agent-reachable in practice.

| Transition | Required actor | Required authority evidence | Required durable record | Human approval required | Enforced today? |
|---|---|---|---|---|---|
| → `MISSION_CREATED` | agent | none | mission checkpoint | No | **YES** (legal edge) |
| → `AUTHORIZED` | **human** | bounded authorization: scope, expiry, subject | authorization record | **Yes** | **NO** — not in `HUMAN_PHASES`; runner advances as agent |
| → `PLANNED` / `EXECUTING` / `INTEGRATING` / `VERIFYING` / `REVIEWING` / `RELEASE_READY` | agent | none beyond the checkpoint | mission checkpoint | No | **YES** (legal edges) |
| → `HUMAN_RELEASE_APPROVAL` | **human** | release approval request | mission checkpoint | **Yes** | **YES** (`HUMAN_PHASES`) |
| → `MERGING` | **human** | `approved_sha` bound to the exact candidate SHA | release approval record + authority event | **Yes** | **YES** (`HUMAN_PHASES` + `approved_sha` guard) |
| → `DEPLOYING` | **human** | deployment authorization bound to the exact SHA | deployment authorization record | **Yes** | **NO** — `DEPLOYING` is not in `HUMAN_PHASES` |
| → `PRODUCTION_VERIFICATION` | agent or human (observation) | observed deployed revision | verification observation | No (define as observation) | **YES** (legal edge) |
| → `PRODUCTION_ACCEPTANCE` | **human** | `ew_production_acceptances` row + matching authority event | `ew_production_acceptances` | **Yes** | **NO** — phase is not in `DELIVERY_PHASES` and is not a transition target |
| → `SHIPPED` | **human** | mission acceptance record (§8.8) + matching authority event for the verified principal | mission acceptance row bound to mission + exact revision + production acceptance | **Yes** | **NO** — not in `HUMAN_PHASES`; guarded only by the mutable `production_verified` boolean |
| → `ABANDONED` | agent or human | reason recorded | mission checkpoint | No | **YES** (legal edge) |

#### Two authorizations that must not be conflated

| Concept | Question answered | Required record |
|---|---|---|
| **Authorization to deploy** | "May this exact SHA be deployed to production?" | A bounded deployment authorization bound to the SHA, with an actor and expiry |
| **Authorization to mark shipped** | "Is this delivery accepted as shipped?" | A mission/production acceptance record referencing the verified deployment |

A successful deployment is **not** acceptance. A deployment trigger is **not**
a deployment. Neither implies shipment.

#### Finding — authority boundaries are not closed

Measured facts:

1. `HUMAN_PHASES = {"HUMAN_RELEASE_APPROVAL", "MERGING", "PRODUCTION_ACCEPTANCE"}` (`:66-68`).
2. `advance()` blocks an agent only when the **target** is in `HUMAN_PHASES` (`:108-112`).
3. `DEPLOYING` and `SHIPPED` are **not** in `HUMAN_PHASES`.
4. `mission_runner` drives `advance()` with the default actor `agent` (`:206-216`).
5. `production_verified` is a plain dataclass field with **no production writer
   or validator**; only tests set it (`weaver/mission_state.py:89`;
   `tests/test_ada001_delivery_authority.py:272`).
6. `PRODUCTION_ACCEPTANCE` is in `HUMAN_PHASES` but is **not** in
   `DELIVERY_PHASES` and is not a transition target.
7. `mission_state.history[].actor` is a caller-supplied string (`agent` /
   `human`), not a verified identity.

**Consequence:** an agent can advance into `AUTHORIZED`, `DEPLOYING`, and (with
`production_verified` true) `SHIPPED`. The release controller's stated intent
that "`MERGE` and `DEPLOY` remain human-only" (`weaver/release_controller.py:24-26`)
is **not enforced** by the state machine. This is a **confirmed existing
implementation defect**, not a documentation inconsistency.

**Required correction (PROPOSED, requires code change — not authorized here):**

1. Add `DEPLOYING` and `SHIPPED` to `HUMAN_PHASES`; add `AUTHORIZED` subject to
   founder decision D-FND-01.
2. Add `PRODUCTION_ACCEPTANCE` to `DELIVERY_PHASES` and to the transition graph,
   e.g. `PRODUCTION_VERIFICATION → PRODUCTION_ACCEPTANCE → SHIPPED`, or remove
   it from `HUMAN_PHASES` if it is not a phase.
3. Replace the mutable `production_verified` boolean with a derived value: true
   only when an `ew_production_acceptances` row (or a mission-level acceptance
   record) exists for this mission and SHA.
4. Record the accepting principal's verified identity, not a caller-supplied
   actor string.

Recorded as **D-FND-01** (scope of human-only phases) and **D-ENG-04**
(mechanism binding).

### 8.2 Authorization **[EXISTING]**

| Transition | Actor | Precondition | Evidence |
|---|---|---|---|
| `PROPOSED → AWAITING_AUTHORITY` | agent | proposal exists | `:26-29` vocabulary |
| `AWAITING_AUTHORITY → AUTHORIZED` | human | authority event recorded | `:113-119` FK to `ew_authority_events` |
| `AUTHORIZED → EXECUTION_READY` | agent | unexpired, unrevoked, delegation epoch valid | `weaver/authorization_revocation.py:325-352` |
| `→ REJECTED` | human | explicit decision | `ew_proposals.status` |

### 8.3 Action approval **[EXISTING]**

```
(absent) → PENDING → APPROVED → CONSUMED
                 ↘ REJECTED
```

| Transition | Actor | Precondition | Evidence |
|---|---|---|---|
| → `PENDING` | authenticated requester | payload canonicalizable | `api/approval_routes.py:141-171` |
| `PENDING → APPROVED` | `Govern` authority, **not** requester | subject match check | `:211-247` |
| `PENDING → REJECTED` | `Govern` authority | — | `:248-270` |
| `APPROVED → CONSUMED` | executing subject | digest match, tool match, not consumed | `api/main.py:2250-2268` (validity), `:2388` (consumption write) |
| `PENDING → EXPIRED` | — | **not implemented** (no TTL) | gap |

### 8.4 Verification **[EXISTING]**

| Transition | Actor | Precondition | Evidence |
|---|---|---|---|
| → `VERIFIED` | verifier | evidence references exist and match subject | `:633-651` |
| → `INSUFFICIENT` / `CONTRADICTED` | verifier | — | `VERIFICATION_VERDICTS` `:24` |

### 8.5 Acceptance (result) **[EXISTING]**

`ew_acceptances` preconditions, all enforced in `acceptance()`
(`:649-678`):

1. Verification exists and matches `subject`.
2. Verification `verdict == VERIFIED`.
3. `accepting_authority` non-empty.
4. `context_ref` non-empty.
5. `authorization_scope` non-empty.
6. `accepted_result_ref` is a matching proposal for the same subject.
7. Proposal and verification share `correlation_id` (causal binding).
8. On success, `status` is hardcoded `"ACCEPTED"`.

### 8.6 Review → Completion → Production acceptance **[EXISTING]**

| Transition | Precondition | Evidence |
|---|---|---|
| WorkEvent → Review | matching WorkEvent required | `:680-702` |
| Review → Completion | review verdict `ACCEPTED`, explicit condition, supporting evidence for same subject, causally linked to WorkEvent execution | `:703-739` |
| Completion → Production acceptance | completion exists; human authority event `ACCEPT_PRODUCTION` / `APPROVE_PRODUCTION` for subject+actor+context | `:751-772` |

### 8.7 Non-conflation rules

- Session state `ACCEPTED` (Lab checkpoint) ≠ `ew_acceptances`.
- `ew_acceptances` ≠ `ew_production_acceptances`.
- `ew_completions` ≠ `ew_production_acceptances`.
- Agent-controlled transitions must never impersonate human acceptance.
- `SHIPPED` must not be reachable by an agent (§8.1).

---

### 8.8 Mission acceptance — durable binding (D-03, D-07, D-10) **[PROPOSED]**

A production acceptance bound only to a completion record does **not**
establish that a particular mission and repository revision were accepted.
Whichever D-FND-04 option is chosen, the durable record must bind:

| Field | Binds | Enforcement |
|---|---|---|
| `mission_id` | the mission | **logical** — mission state is a JSON checkpoint, so no physical FK is possible |
| `accepted_completion_id` | the completion being accepted | **FK** → `ew_completions(id)` |
| `production_acceptance_id` | the production acceptance | **FK** → `ew_production_acceptances(id)` |
| `repository_revision` | the exact commit SHA accepted | must equal the observation's `observed_revision` |
| `deployment_observation_id` | the independent deployment observation | **FK** → `deployment_observations(id)` |
| `principal_uid` | the authenticated principal identifier | must equal the authenticated `uid` |
| `principal_verification_ref` | the verification method for that principal | logical reference |
| `identity_assurance` | `IDENTITY_LINKED` or `VERIFIED_HUMAN` | `VERIFIED_HUMAN` only after IMPL-02 is implemented and verified |
| `accepting_principal` | display label | **not proof of identity** |
| `authority_event_id` | the scoped authority event | **FK** → `ew_authority_events(id)`; proves existence, **not** authenticity |
| `accepted_scope` | what is accepted | string |
| `decided_at` | decision timestamp | integer microseconds (`capture_ts_us` semantics) |
| `correlation_id` | causal join | must equal completion and production acceptance |

```sql
CREATE TABLE deployment_observations (
    id                     TEXT PRIMARY KEY,
    subject                TEXT NOT NULL,
    environment            TEXT NOT NULL,
    deployment_reference   TEXT NOT NULL,
    observer_uid           TEXT NOT NULL,
    observer_verification_ref TEXT NOT NULL,
    observer_authority_ref TEXT NOT NULL,
    probe_target           TEXT NOT NULL,
    probe_method           TEXT NOT NULL,
    probe_at_us            INTEGER NOT NULL,
    http_status            INTEGER,
    response_artifact_ref  TEXT,
    response_digest        TEXT NOT NULL,
    observed_revision      TEXT NOT NULL,
    revision_source        TEXT NOT NULL,
    correlation_id         TEXT NOT NULL,
    auth_attestation_ref   TEXT NOT NULL,
    auth_attestation_digest TEXT NOT NULL,
    observation_digest     TEXT NOT NULL,
    trust_status           TEXT NOT NULL   -- VERIFIED|UNTRUSTED
);

CREATE TABLE mission_acceptances (
    id                       TEXT PRIMARY KEY,
    subject                  TEXT NOT NULL,
    mission_id               TEXT NOT NULL,          -- logical: no missions table
    accepted_completion_id   TEXT NOT NULL,
    production_acceptance_id TEXT NOT NULL,
    repository_revision      TEXT NOT NULL,
    deployment_observation_id TEXT NOT NULL,
    principal_uid            TEXT NOT NULL,
    principal_verification_ref TEXT NOT NULL,
    identity_assurance       TEXT NOT NULL,          -- IDENTITY_LINKED|VERIFIED_HUMAN
    accepting_principal      TEXT NOT NULL,          -- display label only
    authority_event_id       TEXT NOT NULL,
    accepted_scope           TEXT NOT NULL,
    decided_at_us            INTEGER NOT NULL,
    correlation_id           TEXT NOT NULL,
    FOREIGN KEY (accepted_completion_id)    REFERENCES ew_completions(id)             ON DELETE RESTRICT,
    FOREIGN KEY (production_acceptance_id)  REFERENCES ew_production_acceptances(id)  ON DELETE RESTRICT,
    FOREIGN KEY (deployment_observation_id) REFERENCES deployment_observations(id)    ON DELETE RESTRICT,
    FOREIGN KEY (authority_event_id)        REFERENCES ew_authority_events(id)        ON DELETE RESTRICT
);
```

#### 8.8.1 Relational consistency (application-enforced)

SQLite cannot express these as cross-table constraints, so the writer must
enforce and record them:

1. `subject` equals the completion subject, the production-acceptance subject,
   and the authority-event subject.
2. `correlation_id` equals the completion, production-acceptance, and
   authority-event correlation ids.
3. `production_acceptance.completion_id` equals `accepted_completion_id`.
4. `principal_uid` equals the authenticated `uid`; `accepting_principal` is
   display only.
5. `repository_revision` equals `deployment_observations.observed_revision`.
6. `deployment_observations.environment` and `deployment_reference` identify
   the same deployment the acceptance claims.

#### 8.8.2 Deployment observation provenance (B-11)

A response digest proves only that **some** bytes were hashed. It does not
establish who probed, whether they were authorized, whether the probe reached
the intended deployment, or whether the observation was fabricated by the
accepting caller. The observation record must therefore bind:

| Requirement | Field |
|---|---|
| Authenticated verifier identity | `observer_uid` + `observer_verification_ref` |
| Authority to observe this deployment | `observer_authority_ref` (scoped) |
| Deployment identity and environment | `deployment_reference`, `environment` |
| Probe target and method | `probe_target`, `probe_method`, `http_status` |
| Raw response or retained artifact | `response_artifact_ref`, `response_digest` |
| Observed revision and its source | `observed_revision`, `revision_source` |
| Timestamp and causal identity | `probe_at_us`, `correlation_id` |
| Integrity of the observation record | `observation_digest` (ARK-CJ/1) |

Rules:

1. **Independence.** `observer_uid` must differ from the accepting
   `principal_uid`, or be a dedicated verifier service identity. An acceptance
   may not supply its own observation.
2. **Authority.** The observer must hold a scoped authority to verify
   deployments. Observing is **not** authority to accept.
3. **Target binding.** `probe_target` must resolve to `deployment_reference` in
   `environment`; a probe of a different host is invalid.
4. **Integrity.** `observation_digest` is computed with ARK-CJ/1 over the
   observation record and protected with the observer's key (HMAC or
   signature), verified under the trust contract in §8.8.4. A record whose
   digest does not verify, or whose key/grant is revoked or expired, is
   rejected and marked `UNTRUSTED`.
5. **Verification at acceptance.** The acceptance writer re-verifies observer
   identity, authority, target binding, digest integrity, and
   `observed_revision == repository_revision`. Any failure rejects the
   acceptance.
6. **Separation of duties.** A verified observer is **not** an authorized human
   acceptor. The two authorities are distinct and must be recorded separately.

#### 8.8.3 Identity assurance (D-10)

`principal_uid` and `principal_verification_ref` make the record
**identity-linked**; they do **not** prove the principal is human. §5.8 records
that no human/agent distinction is measured. Until IMPL-02 is implemented and
independently verified:

- `identity_assurance` must be written as `IDENTITY_LINKED`;
- `VERIFIED_HUMAN` is rejected by the writer;
- the record is described as **identity-linked acceptance**, never verified
  human acceptance;
- `authority_event_id` is an existence reference, not proof that the event was
  authorized or authentic.

#### 8.8.4 Observation trust contract (B-11)

The provenance fields in §8.8.2 are **claims**. Trust in those claims requires a
root, a lifecycle, and a verification procedure. Without this, "independently
produced" is a requirement with no enforcement.

| Element | Requirement |
|---|---|
| Observer identity issuance | The observer is an authenticated principal from the auth boundary, or a registered verifier in `verifier_registry` with its own credential |
| Observer authentication at acceptance | The acceptance writer verifies the observer's credential or session — never a caller-supplied string |
| Authority grant | `authority_grants` row with `scope='VERIFY_DEPLOYMENT'`, `granted_by`, `expires_at_us`, `revoked_at_us` |
| Grant lifecycle | Issued by a human authority, scoped, expiring, revocable. A revoked or expired grant fails validation |
| Key registration | `verifier_keys` row: verifier, algorithm, key reference, validity window, revocation |
| Key lifecycle | Rotation and revocation. A signature/HMAC is valid only with a key valid at `probe_at_us` and not revoked |
| Key anchoring | HMAC keys live in the secret manager, never in the database. Public keys are registered out-of-band |
| Artifact retention | The response artifact is stored immutably; retrieval is verified against `response_digest`; replacement is detected |
| Target ownership | `deployment_targets` maps `deployment_reference` + `environment` to allowed host(s); `probe_target` must match |
| Failure behaviour | Any failed check rejects the acceptance, records the reason, and marks the observation `UNTRUSTED`. No partial acceptance |

Proposed tables (PROPOSED, not present):

```sql
CREATE TABLE verifier_registry (
    id            TEXT PRIMARY KEY,
    principal_uid TEXT NOT NULL,
    kind          TEXT NOT NULL,   -- HUMAN|SERVICE
    status        TEXT NOT NULL,   -- ACTIVE|REVOKED
    created_at_us INTEGER NOT NULL
);

CREATE TABLE verifier_keys (
    id            TEXT PRIMARY KEY,
    verifier_id   TEXT NOT NULL,
    algorithm     TEXT NOT NULL,   -- ed25519|hmac-sha256
    key_ref       TEXT NOT NULL,   -- secret-manager ref or public-key id
    not_before_us INTEGER NOT NULL,
    not_after_us  INTEGER,
    revoked_at_us INTEGER,
    FOREIGN KEY (verifier_id) REFERENCES verifier_registry(id) ON DELETE RESTRICT
);

CREATE TABLE authority_grants (
    id                        TEXT PRIMARY KEY,
    subject                   TEXT NOT NULL,
    scope                     TEXT NOT NULL,   -- VERIFY_DEPLOYMENT
    granted_by                TEXT NOT NULL,
    issuer_authority_event_id TEXT NOT NULL,
    grant_digest              TEXT NOT NULL,
    granted_at_us             INTEGER NOT NULL,
    expires_at_us             INTEGER,
    FOREIGN KEY (issuer_authority_event_id) REFERENCES ew_authority_events(id) ON DELETE RESTRICT
);

CREATE TABLE authority_grant_revocations (
    id                 TEXT PRIMARY KEY,
    grant_id           TEXT NOT NULL,
    revoked_by         TEXT NOT NULL,
    authority_event_id TEXT NOT NULL,
    revoked_at_us      INTEGER NOT NULL,
    reason             TEXT NOT NULL,
    UNIQUE (grant_id),
    FOREIGN KEY (grant_id)           REFERENCES authority_grants(id) ON DELETE RESTRICT,
    FOREIGN KEY (authority_event_id) REFERENCES ew_authority_events(id) ON DELETE RESTRICT
);

CREATE TABLE deployment_targets (
    id                   TEXT PRIMARY KEY,
    deployment_reference TEXT NOT NULL,
    environment          TEXT NOT NULL,
    allowed_host         TEXT NOT NULL,
    registered_by        TEXT NOT NULL,
    authority_event_id   TEXT NOT NULL,
    valid_from_us        INTEGER NOT NULL,
    target_digest        TEXT NOT NULL,
    UNIQUE (id, deployment_reference, environment),
    FOREIGN KEY (authority_event_id) REFERENCES ew_authority_events(id) ON DELETE RESTRICT
);

CREATE TABLE deployment_target_supersessions (
    id                      TEXT PRIMARY KEY,
    target_id               TEXT NOT NULL,
    superseded_by           TEXT NOT NULL,
    deployment_reference    TEXT NOT NULL,
    environment             TEXT NOT NULL,
    superseded_by_principal TEXT NOT NULL,
    authority_event_id      TEXT NOT NULL,
    superseded_at_us        INTEGER NOT NULL,
    ts_conversion           TEXT NOT NULL CHECK (ts_conversion = 'exact'),
    reason                  TEXT NOT NULL,
    CHECK (target_id <> superseded_by),
    UNIQUE (target_id),
    FOREIGN KEY (target_id, deployment_reference, environment)
        REFERENCES deployment_targets(id, deployment_reference, environment) ON DELETE RESTRICT,
    FOREIGN KEY (superseded_by, deployment_reference, environment)
        REFERENCES deployment_targets(id, deployment_reference, environment) ON DELETE RESTRICT,
    FOREIGN KEY (authority_event_id) REFERENCES ew_authority_events(id) ON DELETE RESTRICT
);

CREATE TRIGGER deployment_target_supersessions_temporal
BEFORE INSERT ON deployment_target_supersessions
WHEN NOT EXISTS (
        SELECT 1 FROM deployment_targets t
        WHERE t.id = NEW.target_id AND t.valid_from_us <= NEW.superseded_at_us
    )
    OR NOT EXISTS (
        SELECT 1 FROM deployment_targets r
        WHERE r.id = NEW.superseded_by AND r.valid_from_us <= NEW.superseded_at_us
    )
    OR EXISTS (
        SELECT 1 FROM deployment_target_supersessions existing
        WHERE existing.target_id = NEW.superseded_by
          AND existing.superseded_at_us <= NEW.superseded_at_us
    )
    OR EXISTS (
        SELECT 1 FROM deployment_target_supersessions existing
        WHERE existing.superseded_by = NEW.target_id
          AND existing.superseded_at_us >= NEW.superseded_at_us
    )
BEGIN
    SELECT RAISE(ABORT, 'supersession must be temporally consistent with existing links');
END;

CREATE TRIGGER deployment_target_supersessions_exact_ts
BEFORE INSERT ON deployment_target_supersessions
WHEN NEW.ts_conversion <> 'exact'
BEGIN
    SELECT RAISE(ABORT, 'supersession timestamp must be an exact microsecond conversion');
END;

CREATE TRIGGER deployment_target_supersessions_acyclic
BEFORE INSERT ON deployment_target_supersessions
WHEN NEW.superseded_by = NEW.target_id
  OR EXISTS (
      WITH RECURSIVE chain(id) AS (
          SELECT NEW.superseded_by
          UNION
          SELECT s.superseded_by
          FROM deployment_target_supersessions s
          JOIN chain c ON s.target_id = c.id
      )
      SELECT 1 FROM chain WHERE id = NEW.target_id
  )
BEGIN
    SELECT RAISE(ABORT, 'supersession would create a cycle');
END;

CREATE TRIGGER authority_grants_no_update BEFORE UPDATE ON authority_grants
BEGIN SELECT RAISE(ABORT, 'authority_grants is append-only'); END;
CREATE TRIGGER authority_grants_no_delete BEFORE DELETE ON authority_grants
BEGIN SELECT RAISE(ABORT, 'authority_grants is append-only'); END;
CREATE TRIGGER grant_revocations_no_update BEFORE UPDATE ON authority_grant_revocations
BEGIN SELECT RAISE(ABORT, 'authority_grant_revocations is append-only'); END;
CREATE TRIGGER grant_revocations_no_delete BEFORE DELETE ON authority_grant_revocations
BEGIN SELECT RAISE(ABORT, 'authority_grant_revocations is append-only'); END;
CREATE TRIGGER deployment_targets_no_update BEFORE UPDATE ON deployment_targets
BEGIN SELECT RAISE(ABORT, 'deployment_targets is append-only'); END;
CREATE TRIGGER deployment_targets_no_delete BEFORE DELETE ON deployment_targets
BEGIN SELECT RAISE(ABORT, 'deployment_targets is append-only'); END;
CREATE TRIGGER target_supersessions_no_update BEFORE UPDATE ON deployment_target_supersessions
BEGIN SELECT RAISE(ABORT, 'deployment_target_supersessions is append-only'); END;
CREATE TRIGGER target_supersessions_no_delete BEFORE DELETE ON deployment_target_supersessions
BEGIN SELECT RAISE(ABORT, 'deployment_target_supersessions is append-only'); END;

CREATE TRIGGER deployment_targets_unique_active
BEFORE INSERT ON deployment_targets
WHEN EXISTS (
    SELECT 1 FROM deployment_targets t
    WHERE t.deployment_reference = NEW.deployment_reference
      AND t.environment = NEW.environment
      AND t.allowed_host = NEW.allowed_host
      AND NOT EXISTS (
          SELECT 1 FROM deployment_target_supersessions s WHERE s.target_id = t.id
      )
)
BEGIN SELECT RAISE(ABORT, 'active deployment target already exists'); END;
```

**A. Grant authenticity.** A grant row is not proof of an authentic grant.
`authority_grants` records `issuer_authority_event_id` (FK) and `grant_digest`
(ARK-CJ/1 over the grant fields). A grant is valid only if the issuer event
exists with action `GRANT_VERIFY_DEPLOYMENT`, the issuer event itself satisfies
§5.8 (verified principal and scope), the digest verifies, the grant is
unexpired, and **no** `authority_grant_revocations` row exists for it.
Revocation is a separate immutable event, never an update to the grant row.
The grant table is strictly append-only.

**B. Historical observer authentication.** "Currently active" does not prove
the observer was authenticated when the observation was created. Each
observation carries `auth_attestation_ref` and `auth_attestation_digest`: a
signed, short-lived credential issued at probe time binding `observer_uid`,
`probe_target`, `probe_at_us`, and `deployment_reference`. At acceptance the
attestation is verified against a key valid **at `probe_at_us`** and against the
trust state as of that time, not the current state. A missing, expired,
mismatched, or later-revoked-at-probe-time attestation is `UNTRUSTED`.

**C. Deployment-target registry integrity.** A mapping is trusted only if its
own authority is recorded. `deployment_targets` is strictly append-only with
`registered_by`, `authority_event_id`, `valid_from_us`, and `target_digest`.
A mapping is valid at `probe_at_us` only if it was registered before the probe
and **no** `deployment_target_supersessions` row with
`superseded_at_us <= probe_at_us` exists for it. Changing a mapping appends a
supersession event and a new target row under a new authority event; no row is
ever updated. Historical mappings and their authority are preserved, and the
active-target uniqueness trigger prevents two live mappings for the same tuple.

**Authority validation for every event (B-11).** A foreign key proves that an
event row exists, not that it was authorized for the operation.

| Event | Required action | Principal must equal | Scope must match |
|---|---|---|---|
| Grant issuance | `GRANT_VERIFY_DEPLOYMENT` | `granted_by` | `authority_grants.scope` |
| Grant revocation | `REVOKE_VERIFY_DEPLOYMENT` | `revoked_by` | the grant's `scope` and `subject` |
| Target registration | `REGISTER_DEPLOYMENT_TARGET` | `registered_by` | `deployment_reference` + `environment` |
| Target supersession | `SUPERSEDE_DEPLOYMENT_TARGET` | `superseded_by_principal` | the old→new mapping for the same `deployment_reference` + `environment` |

Every event must satisfy §5.8 (verified principal and scope). A missing,
mismatched, or unverified event rejects the operation.

The supersession FKs are composite on
`(id, deployment_reference, environment)`, so the old and the replacement
target must belong to the same deployment reference and environment. A
structurally valid FK cannot point at an unrelated target.

**Supersession integrity.** The table declares
`CHECK (target_id <> superseded_by)`. Triggers enforce:

1. **Registration ordering** — both targets were registered at or before
   `superseded_at_us`.
2. **Replacement activity** — the replacement target has no supersession event
   with `superseded_at_us <= NEW.superseded_at_us`. A supersession may not
   point at a target that was already inactive when the link took effect.
3. **Acyclicity** — a forward walk of existing supersessions must not reach the
   superseded target.
4. **Historical consistency** — inserting an event must not invalidate an
   existing link. If an existing supersession uses `NEW.target_id` as its
   replacement and its timestamp is `>= NEW.superseded_at_us`, the insert is
   rejected. A valid history stays valid regardless of insertion order.

A supersession cannot retroactively invalidate a mapping before the event that
superseded it. If the deployed SQLite version cannot evaluate a recursive CTE
inside a trigger, the same invariant must be enforced by a transaction-scoped
check under a write lock, with a conformance test.

**Timestamp provenance (B-11).** `superseded_at_us` is not a free caller
value. It must equal the microsecond value derived from
`ew_authority_events.timestamp` (REAL epoch seconds) for `authority_event_id`
under the §7.5.2 conversion, and `ts_conversion` must be `'exact'`.

Three guarantees are stated separately, because they are not equivalent:

| Level | Guarantee | What it does **not** prove |
|---|---|---|
| **Writer** | `record_target_supersession(intent, event_id, ...)` loads the event, computes `us = Fraction.from_float(event.timestamp) * 1_000_000`, rejects a non-integral result, rejects a caller value that differs, and inserts with `ts_conversion='exact'` | Nothing outside the writer |
| **Database** | `CHECK (ts_conversion='exact')` and the `exact_ts` trigger reject any other marker | It does **not** verify that `superseded_at_us` was derived from the event. An arbitrary integer plus `'exact'` is accepted |
| **Conformance test** | Asserts every supported application write path uses the writer | It is architectural evidence, not a runtime boundary |

**Residual limitation R-01 — direct-write bypass.** SQLite has no per-table
privileges, so a direct `INSERT` that supplies an arbitrary integer and
`ts_conversion='exact'` cannot be distinguished by the database. Direct writes
are therefore **not** technically prevented in the current deployment. The
mitigation is operational: the database file is reachable only by the
application process and its operators, and any direct write is a recorded
exception. R-01 closes only if a server database with role separation is
adopted, or an equivalent technical restriction is verified.

Conformance evidence must include:

1. A static check that every supported application write path uses
   `record_target_supersession`.
2. A direct-write attempt is denied **where the architecture claims to prevent
   it**; where it is not claimed (current SQLite), the attempt is recorded as
   R-01 rather than reported as blocked.

The bound is only as strong as the event's own provenance: `authority_event()`
does not verify caller-supplied `actor`/`origin`/`authentication_context`
(§5.8), so this rule does not by itself establish authorization. IMPL-02
remains open.

**Acceptance-time validation sequence.**

1. Resolve `observer_uid` in `verifier_registry`; require `status='ACTIVE'`.
2. Resolve `observer_authority_ref` in `authority_grants`; require
   `scope='VERIFY_DEPLOYMENT'`, `expires_at_us > probe_at_us` (or NULL), and no
   `authority_grant_revocations` row for that grant.
3. Resolve a `verifier_keys` row valid at `probe_at_us`; verify
   `observation_digest`; reject on failure.
4. Resolve `probe_target` in `deployment_targets` for the claimed
   `deployment_reference` and `environment`; reject a host mismatch.
5. Retrieve the retained response artifact; verify `response_digest`; reject a
   mismatch or a missing artifact.
6. Require `observed_revision == repository_revision`.
7. Require `observer_uid != principal_uid`, unless the observer is a registered
   SERVICE verifier with a distinct credential.

Any failure sets `trust_status='UNTRUSTED'`. `SHIPPED` requires
`trust_status='VERIFIED'`.

**Trust root.** The key registry must be anchored outside the application
database (secret manager or public-key registry). If no such anchor exists,
observations cannot be `VERIFIED`, and `SHIPPED` is blocked. This is an
unresolved evidence item (U-08).

## 9. Physical acceptance schema reconciliation

### 9.1 Disambiguation

| Table | Purpose | Columns (measured) | FKs |
|---|---|---|---|
| `ew_acceptances` | Acceptance of a verified result | 10 (see §9.2) | **NONE** |
| `ew_production_acceptances` | Production acceptance of a completion | 8: `id, subject, completion_id, accepting_authority, context_ref, accepted_at, status, correlation_id` | **NONE** |
| `ew_completions` | Completion of a reviewed WorkEvent | 9: `id, subject, work_event_id, review_id, condition, supporting_evidence_refs, completed_at, status, correlation_id` | **NONE** |

### 9.2 `ew_acceptances` — exact physical schema **[EXISTING]**

Measured by `PRAGMA table_info(ew_acceptances)` in a disposable database:

| # | Column | Type | NOT NULL | Default | PK |
|---|---|---|---|---|---|
| 1 | `id` | TEXT | 0 | — | 1 |
| 2 | `subject` | TEXT | 1 | — | 0 |
| 3 | `verification_id` | TEXT | 1 | — | 0 |
| 4 | `accepted_result_ref` | TEXT | 1 | — | 0 |
| 5 | `accepting_authority` | TEXT | 1 | — | 0 |
| 6 | `authorization_scope` | TEXT | 1 | — | 0 |
| 7 | `context_ref` | TEXT | 1 | — | 0 |
| 8 | `accepted_at` | REAL | 1 | — | 0 |
| 9 | `status` | TEXT | 1 | — | 0 |
| 10 | `correlation_id` | TEXT | 1 | — | 0 |

Indexes: `idx_ew_acceptances_subject` on `(subject, accepted_at)`; plus the
implicit PK autoindex. **No foreign keys.**

### 9.3 Logical → physical mapping

| Logical field | Physical column | Status | Notes |
|---|---|---|---|
| acceptance identity | `id` | EXISTING | `accept-<uuid4hex>` from `_id("accept")` |
| tenant / subject | `subject` | EXISTING | Firebase-derived subject string |
| verified result | `verification_id` | EXISTING | logical reference; **no FK** |
| accepted object | `accepted_result_ref` | EXISTING | proposal id; **no FK** |
| accepting authority | `accepting_authority` | EXISTING | non-empty enforced |
| bounded scope | `authorization_scope` | EXISTING | JSON text |
| operational context | `context_ref` | EXISTING | non-empty enforced; must not be omitted |
| acceptance time | `accepted_at` | EXISTING | **REAL epoch seconds**; convert to ISO at API boundary |
| decision | *(none)* | **ABSENT** | no decision history is stored; `status` is an acceptance outcome, not a decision (§9.4) |
| causal join | `correlation_id` | EXISTING | matches proposal + verification |

### 9.4 Acceptance outcome is not a decision history (F-03, F-17)

- `status` is an **acceptance outcome**. Its measured write domain is exactly
  `{"ACCEPTED"}` (`:672-677`).
- It is **not** a decision record. It cannot represent `APPROVE` / `REJECT` /
  `DEFER`, and it cannot represent an `action_approval` decision.
- The logical `decision` concept has **no physical representation** in
  `ew_acceptances`.
- v1.0 declared a semantic collapse `decision → status`. That was an overreach
  and is **withdrawn**: `status = ACCEPTED` records that an acceptance
  happened, not what the accepting human considered or chose.
- No decision history is stored: no alternatives, no rationale, no deciding
  principal identity, no timestamp of deliberation.

**If decision history is required (PROPOSED — not present, not authorized):**

```sql
-- PROPOSED
CREATE TABLE acceptance_decisions (
    id                 TEXT PRIMARY KEY,
    acceptance_id      TEXT NOT NULL,
    decision_kind      TEXT NOT NULL,
    decided_by         TEXT NOT NULL,
    decided_at         REAL NOT NULL,
    rationale          TEXT NOT NULL,
    authority_event_id TEXT,
    correlation_id     TEXT NOT NULL,
    FOREIGN KEY (acceptance_id)      REFERENCES ew_acceptances(id)      ON DELETE RESTRICT,
    FOREIGN KEY (authority_event_id) REFERENCES ew_authority_events(id) ON DELETE RESTRICT
);
```

`status` must **not** be widened to carry decision vocabulary. Acceptance
outcome and decision history are different records.

**Enforcement note (B-03).** The two `FOREIGN KEY` clauses above are
physical, not logical. SQLite enforces them only when
`PRAGMA foreign_keys=ON` is set on the connection; CX-EO does set it
(`weaver/enterprise_orchestration.py:73-74`). The migration must verify
them with `PRAGMA foreign_key_list(acceptance_decisions)`. If a future
decision chooses logical references instead, the columns must be
labelled logical and the replacement validation must be specified — a
logical reference must never be described as an implemented FK.

### 9.5 NOT NULL producer coverage and authority evidence

Every NOT NULL column without a default has an identified producer in
`acceptance()` (`:649-678`): `id`, `subject`, `verification_id`,
`accepted_result_ref`, `accepting_authority`, `authorization_scope`,
`context_ref`, `accepted_at`, `status`, `correlation_id`. No column is
orphaned. **[EXISTING]**

#### Authority evidence (F-16)

| Table | Authority field | Verified against | Strength |
|---|---|---|---|
| `ew_acceptances` | `accepting_authority` TEXT NOT NULL | **nothing** — only non-empty is enforced (`:661-662`) | **weak**: a string is not proof of a human or of authority |
| `ew_production_acceptances` | `accepting_authority` TEXT NOT NULL | matching `ew_authority_events` row with `action ∈ {ACCEPT_PRODUCTION, APPROVE_PRODUCTION}` for subject + actor + context (`:740-750`) | **stronger, not verified**: an event must exist, but its `actor` is caller-supplied (§5.8) |
| mission checkpoint | `history[].actor` string | **nothing** | **weak**: caller-supplied |

`ew_acceptances` therefore records that an acceptance was asserted, not that a
verified human with the required authority accepted. This is a **confirmed
existing implementation weakness**; repairing it requires a code change
(authority-event lookup plus the §5.8 chain), which is not authorized here.

`ew_production_acceptances` is stronger because it requires an authority-event
row. It is still **not** proof of a verified human principal, because the
event's `actor` and `authentication_context` are caller-supplied.

### 9.6 Status domains per table (F-05)

| Table | Column | Measured domain | Enforcement |
|---|---|---|---|
| `ew_acceptances` | `status` | `{"ACCEPTED"}` | single hardcoded writer |
| `ew_production_acceptances` | `status` | `{"ACCEPTED"}` | hardcoded (`:768-772`) |
| `ew_completions` | `status` | `{"COMPLETED"}` | hardcoded (`:734-739`) |
| `ew_reviews` | `verdict` | `{"ACCEPTED","REJECTED","CLARIFIED"}` | validated (`:684`) |
| `ew_verifications` | `verdict` | `{"VERIFIED","INSUFFICIENT","CONTRADICTED"}` | validated (`:24`) |
| `ew_proposals` | `status` | base ∪ declared (12 values) | validated (`:26-29`) |
| `ew_execution_attempts` | `result_status` | `{"PREPARED","ATTEMPTED","SUCCEEDED","FAILED","BLOCKED"}` | validated (`:30`) |
| `project_tasks` | `status` | default `'open'`; **no CHECK** | unenforced **[EXISTING — INCOMPLETE]** |
| `el_sessions` / `el_runs` | `state` | free TEXT (documented "canonical AEAS vocabulary") | unenforced **[EXISTING — INCOMPLETE]** |
| `work_events` | `status` | free TEXT | unenforced **[EXISTING — INCOMPLETE]** |

**Backfill rule:** legacy-value handling must be enumerated **per table**. The
`ew_acceptances` legacy domain is a single value; a multi-value backfill
claim for that table is unsupported. `project_tasks`, `el_*`, and `work_events`
have unenforced domains and therefore cannot have a provable legacy set.

---

## 10. Transaction boundaries and consistency

### 10.1 Connection lifecycle **[EXISTING]**

`weaver/enterprise_orchestration.py:66-74`:

```python
def _db() -> sqlite3.Connection:
    ...
    conn = sqlite3.connect(_DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
```

- A **new connection is opened on every call**.
- WAL and `foreign_keys=ON` are set per connection.
- Writes use `with _db() as c:` — the connection context manager commits on
  clean exit and rolls back on exception. It **does not close** the connection.
- There is no connection pool and no explicit `close()`.

Contrast: `solspire/project_store.py:34-50` uses a context manager that
commits, rolls back, and **closes** in `finally`.

### 10.2 Acceptance is not atomic (F-07) **[EXISTING — INCOMPLETE]**

`acceptance()` performs:

1. `self._row("ew_verifications", ...)` → **connection A** (read).
2. `self._row("ew_proposals", ...)` → **connection B** (read).
3. `with _db() as c:` → **connection C** (insert + commit).

Measured consequence: the preconditions are read on separate connections from
the write, and no transaction spans them. A concurrent mutation between the
reads and the insert is not excluded. The operation is therefore **not atomic**
and has a **time-of-check / time-of-use** window.

### 10.3 Race conditions

| Race | Detected? | Current behavior |
|---|---|---|
| Verification changes verdict between read and insert | No | Acceptance may record against a stale `VERIFIED` |
| Proposal deleted/changed between read and insert | No | Acceptance may reference a stale proposal |
| Two acceptances for one verification | No uniqueness constraint | Duplicate acceptance possible |
| Two processes consume one approval | In-memory lock only | Not prevented cross-process (§6) |
| `database is locked` under concurrency | SQLite error | No retry measured |

### 10.4 Proposed single-connection unit of work **[PROPOSED]**

```text
BEGIN IMMEDIATE
  SELECT verification ... WHERE id=? AND subject=?      -- one connection
  SELECT proposal    ... WHERE id=? AND subject=?
  INSERT INTO ew_acceptances ...
  -- optional: UNIQUE(verification_id) for single acceptance
COMMIT
```

Required properties: one connection; `BEGIN IMMEDIATE` to take the write lock
before reading; row-count assertions; a declared uniqueness rule for
`verification_id` if duplicate acceptance is to be prevented; explicit
busy-timeout and retry policy.

**This is not current behavior.** Describing the proposed atomicity as
implemented would be a false claim.

---

## 11. Migration and compatibility strategy

### 11.1 There is no ordered migration runner (F-04) **[EXISTING]**

Measured:

- `PRAGMA user_version` is never read or written for these stores.
- No `schema_migrations` table exists.
- No ordered migration files exist for `ew_*` or `el_*`.
- Schema materialization is **idempotent**:
  - `CREATE TABLE IF NOT EXISTS` for 14 `ew_*` tables
    (`weaver/enterprise_orchestration.py:75-166`).
  - Three `PRAGMA table_info`-guarded `ALTER TABLE ... ADD COLUMN` calls for
    `acceptance_id`, `delegation_id`, `delegation_epoch` (`:167-181`).
  - `solspire/project_store.py::_migrate` creates `project_*` tables idempotently.
  - `solspire/project_manager.py` adds `owner_uid` via a swallowed
    `ALTER TABLE` (`:62-70`).
- `knowledge/edge_migration.py` is a **data** migration tool (dry-run by
  default, interactive confirmation), not a schema version ledger.

**Therefore: `M7a`, `M7b`, `M7d` do not exist.** Any ordered migration chain is
**fictitious** and must not be described as present. Migration ordering is
**UNPROVABLE** in the current substrate.

### 11.2 Proposed migration substrate **[PROPOSED]**

| Requirement | Specification |
|---|---|
| Migration identity | `NNNN_<slug>` |
| Ordering | Total order by numeric prefix; applied in ascending order |
| Ledger | `schema_migrations(version TEXT PRIMARY KEY, applied_at REAL NOT NULL, checksum TEXT NOT NULL)` |
| Transaction | Each migration applies inside one transaction, or is explicitly declared non-transactional |
| Idempotency | Re-running an applied migration is a no-op |
| Rollback | Forward-repair preferred; if down-migrations are offered they must be declared |
| Compatibility window | Old and new code must both tolerate the schema during rollout |
| Process coordination | Single writer per database file; advisory lock or explicit operator step |
| Failure recovery | Partial application detected via ledger checksum mismatch → FAIL, not silent continue |
| Tests | Each migration tested for idempotency and end-state equivalence |

### 11.3 If no ledger is adopted

Then G2 must report migration ordering as **UNPROVABLE** and validate only
**idempotent end-state equivalence** (materialize twice, compare schema). It
must never report PASS for ordering.

### 11.4 Migration bootstrap and proposed migrations (none authorized)

#### 11.4.1 Bootstrap model (F-14)

v1.0 proposed the ledger as `0004`, after three migrations it was supposed to
record. That is a bootstrap contradiction and is corrected here.

**Chosen model: the ledger is the bootstrap migration `0000`.**

1. An explicit bootstrap operation creates `schema_migrations` **and** inserts
   the `0000` row in **one transaction**.
2. If the transaction commits, the ledger exists and is self-describing.
3. If it rolls back, neither the table nor the row exists, and the operation is
   safely re-runnable.
4. Every later migration is recorded in the ledger.

| Bootstrap state | Detection | Action |
|---|---|---|
| `schema_migrations` absent | `sqlite_master` query returns nothing | Run bootstrap (idempotent) |
| table present, `0000` row absent | table exists, `SELECT … WHERE version='0000'` empty | **FAIL** — partial bootstrap; operator intervention |
| table present, `0000` row present | row found | Proceed to pending migrations |
| table present, `0000` checksum mismatch | stored checksum ≠ computed | **FAIL** — ledger tampered or corrupted |

#### 11.4.2 Migration checksum definition (F-14)

`checksum = sha256( file_bytes_after_newline_normalization )`, where newline
normalization converts CRLF to LF and strips a UTF-8 BOM. It is **not** a hash
of executed SQL, because executed SQL may be transformed by the runner or
branch by dialect. The checksum therefore identifies **the migration artifact**,
not the statement stream.

#### 11.4.3 Proposed migrations

| ID | Owning DB | Owning module | Existing schema | Target change | Legacy handling | Rollback |
|---|---|---|---|---|---|---|
| `0000_schema_migrations_ledger` | DB-S | `migrations/` (proposed) | none | create `schema_migrations(version TEXT PK, applied_at REAL NOT NULL, checksum TEXT NOT NULL)`; insert `0000` | n/a | drop table (only before `0001`) |
| `0001_decisions_table` | DB-S | `api/approval_routes.py` (proposed owner) | none | create `decisions` (§5.3) | none (new table) | drop table |
| `0002_evidence_envelope_extension` | DB-S | `weaver/enterprise_orchestration.py` | `ew_evidence` 8 columns | add **13** columns (§7.4): `producer`, `claim`, `artifact_kind`, `revision_ref`, `revision_source`, `envelope_digest`, `artifact_digest`, `artifact_digest_alg`, `binding_class`, `task_ref`, `mission_ref`, `supersedes_ref`, `capture_ts_us` | `binding_class='LEGACY_REFERENCE_ONLY'`, `revision_source='none'`, all digests NULL; no retroactive hashing | forward-only; column drop requires SQLite ≥ 3.35 |
| `0003_acceptance_uniqueness` — **conditional on D-ENG-06** | DB-S | `weaver/enterprise_orchestration.py` | `ew_acceptances` | `CREATE UNIQUE INDEX idx_ew_acceptances_verification ON ew_acceptances(verification_id)` (SQLite does **not** support `ALTER TABLE … ADD UNIQUE`) | pre-flight duplicate check; abort if any; human reconciliation; then create index; verify with `PRAGMA index_list` / `index_info` | `DROP INDEX idx_ew_acceptances_verification` |
| `0004_acceptance_decisions` | DB-S | `weaver/enterprise_orchestration.py` | none | create `acceptance_decisions` (§9.4) | none (new table) | drop table |

#### 11.4.3.1 Migration 0003 — blocked pending D-ENG-06 (B-08)

`0003` is **not adopted**. It is specified only for whichever option D-ENG-06
selects.

**NULL semantics.** Measured `ew_acceptances.verification_id` is `TEXT NOT
NULL`, so a global unique index covers every row. SQLite unique indexes permit
multiple `NULL` values; if a future migration relaxes nullability, the contract
must either keep `NOT NULL` or add a partial index
`WHERE verification_id IS NOT NULL` **and** declare a NULL-verification
acceptance invalid. There is no third option.

| D-ENG-06 | Schema change | Index | Preflight | Lookup | Rollback |
|---|---|---|---|---|---|
| **(a) one ever** | none | `CREATE UNIQUE INDEX idx_ew_acceptances_verification ON ew_acceptances(verification_id)` | duplicates on `verification_id` | 0 or 1 row | `DROP INDEX` |
| **(b) one active** | add `superseded_at REAL NULL`, `superseded_by TEXT NULL` | `… ON ew_acceptances(verification_id) WHERE superseded_at IS NULL` | duplicates **among active rows only** | `verification_id=? AND superseded_at IS NULL` | `DROP INDEX`; column drop forward-only (SQLite ≥ 3.35) |
| **(c) historical** | add `superseded_at` for ordering only | none | report duplicate counts; do **not** abort | latest by `(accepted_at, id)` | n/a |
| **(d) per scope** | none | `CREATE UNIQUE INDEX … ON ew_acceptances(verification_id, authorization_scope)` | duplicates on the composite key | by `(verification_id, authorization_scope)` | `DROP INDEX` |

**Option (b) detail.**

- Legacy interpretation: every existing row is **active** (`superseded_at`
  `NULL`).
- If active duplicates exist, a human must choose which acceptance remains
  active per verification; the others receive `superseded_at` and
  `superseded_by`. The choice is recorded.
- Preflight predicate must **equal** the index predicate:
  `SELECT verification_id, COUNT(*) FROM ew_acceptances WHERE superseded_at IS
  NULL GROUP BY verification_id HAVING COUNT(*) > 1`.
- Lookup: `WHERE verification_id=? AND superseded_at IS NULL`.
- Rollback: drop the index; dropping the columns requires SQLite ≥ 3.35 and is
  forward-only.

**Common requirements for any option.**

1. The preflight predicate must match the index predicate exactly. A predicate
   mismatch can reject valid historical duplicates or miss active duplicates.
2. Abort on any preflight row. Never create the index over duplicates.
3. Create the index, then verify with `PRAGMA index_list(ew_acceptances)` and
   `PRAGMA index_info(<index name>)`.
4. Record the selected option and the reconciliation decision in the change
   record.
5. No migration is executed under this contract.

#### 11.4.4 Requirements for every proposed migration

- Owning database and module are named above.
- Applied inside one transaction where SQLite permits; declared otherwise.
- Re-running an applied migration is a no-op.
- `0003` must not be applied while duplicate `verification_id` values exist.
- No migration is written or executed under this contract.

#### 11.4.5 DB-K migration policy (B-05)

| Question | Answer |
|---|---|
| Is the ledger DB-S-only for this directive? | **Yes.** `schema_migrations` is owned by DB-S and provides **no** ordering for DB-K |
| Does DB-K remain on its current mechanism? | **Yes.** `knowledge/schema.sql` applied idempotently by `knowledge/db.py::_apply_schema()` on first `get_connection()` |
| Does DB-K need its own ledger before future schema migrations? | **Yes.** Any ordered DB-K schema change requires its own ledger (or an explicitly declared alternative) before it is applied |
| How are cross-database changes coordinated? | One change record, per-DB sub-migrations, **no cross-file transaction**, per-DB ordering only, and an explicit compatibility window in which both old and new code tolerate both schemas |
| Is a DB-K schema change proposed here? | **No** |

One DB-S ledger must never be read as providing migration ordering for DB-K.

## 12. Erasure, retention and data governance

### 12.1 Erasure levels **[EXISTING — INCOMPLETE]**

| Level | Mechanism measured | Completeness |
|---|---|---|
| Logical deletion / tombstone | `projects.status` (`active|archived|suspended`), `projects.lifecycle` (`workspaces`) | No generic tombstone across stores |
| Physical deletion (notes) | `knowledge/vault.py:245-276` deletes graph edges, timeline events, chunks, then the note | Partial cascade in one store |
| Vault / document deletion | `delete_note` only | No vault-level delete measured |
| Chunk deletion | `DELETE FROM chunks WHERE note_id=?` | Present |
| Embedding deletion | **no explicit delete measured** | **GAP** |
| Attachment deletion | `attachments` table exists (`knowledge/schema.sql:146`); no delete path measured | **GAP** |
| Exported-copy deletion | none measured | **GAP** |
| Backups and retention | none measured for these stores | **UNPROVABLE** |
| Partial failure and retries | `delete_note` is multi-statement without an explicit transaction wrapper in the measured excerpt | **GAP** |

### 12.2 Forbidden claims

- A database tombstone does **not** erase content held in separate stores
  (filesystem artifacts, exported copies, caches).
- Crypto-shredding is **not** available: there is no per-record key management
  and no verified key-destruction semantics measured.
- "Deleted" must not be reported until every store that holds a copy reports
  completion.

### 12.3 Proposed erasure state machine **[PROPOSED]**

```
REQUESTED → TOMBSTONED → PURGED_STORE_n … → PURGED_ALL → VERIFIED_ERASED
                     ↘ PARTIAL (retryable) ↘ FAILED (human decision)
```

Completion requires evidence per store. Partial failure is a retryable state,
never a success.

#### 12.3.1 Copy inventory (durable) — D-04

The state machine names the outcome; it does not by itself establish that every
copy was found. A durable inventory is required:

| Store class | Examples | Inventory key | Purge mechanism | Completion evidence |
|---|---|---|---|---|
| Database records | DB-S, DB-K rows | table + primary key | `DELETE` | row count 0 on re-query |
| Filesystem artifacts | `el_artifacts` payloads, uploads | path | `unlink` | `stat` absent |
| Attachments | `attachments` row + file | attachment id | row delete + file unlink | both absent |
| Embeddings / derived | `embeddings`, `chunks` | row id | `DELETE` | count 0 |
| Exported copies | operator exports | export id | operator attestation | attestation record |
| Backups / snapshots | provider snapshots | snapshot id | retention expiry | provider attestation |
| Caches / replicas | cache keys, read replicas | key / replica id | invalidate / purge | probe confirms miss |

Proposed tables (PROPOSED, not present):

```sql
CREATE TABLE erasure_requests (
    id            TEXT PRIMARY KEY,
    subject       TEXT NOT NULL,
    requested_at  REAL NOT NULL,
    requested_by  TEXT NOT NULL,
    correlation_id TEXT NOT NULL
);
CREATE TABLE erasure_targets (
    id             TEXT PRIMARY KEY,
    request_id     TEXT NOT NULL,
    store_class    TEXT NOT NULL,
    inventory_key  TEXT NOT NULL,
    state          TEXT NOT NULL,  -- PENDING|PURGED|FAILED|UNREACHABLE
    evidence_ref   TEXT,
    completed_at   REAL,
    FOREIGN KEY (request_id) REFERENCES erasure_requests(id) ON DELETE RESTRICT
);
```

`PURGED_FROM_ENUMERATED_TARGETS` requires every **enumerated** target terminal
`PURGED`. That is the strongest claim the target table alone supports.
`VERIFIED_ERASED` additionally requires discovery completeness (§12.3.3).
A target that cannot be enumerated is `UNREACHABLE`, and neither status may
be claimed.

#### 12.3.2 Erasure evidence retention

Erasure evidence must prove completion **without retaining the erased
content**: retain the target id, store class, inventory key hash, timestamp,
and outcome — never the content, and never a reversible derivative of it.

---

#### 12.3.3 Discovery completeness — D-06

A purge model proves only that the targets it was given were purged. It does
not prove the inventory was complete. Discovery is a separate, required step.

| Requirement | Specification |
|---|---|
| Authoritative registry | `store_registry` lists every data-bearing store and derived-data pipeline, with owner, query method, and expected-empty semantics |
| Inventory run | `inventory_runs` records run id, start/end, operator, and result |
| Per-store outcome | `inventory_stores` records `QUERIED` / `EMPTY` / `UNREACHABLE` / `UNQUERIED` per registered store |
| Completeness | `VERIFIED_ERASED` requires: every registered store `QUERIED`, every enumerated target `PURGED`, and no `UNREACHABLE` / `UNQUERIED` row |
| Empty vs unreachable | An empty store is `EMPTY`; an unreachable or unqueried store is **not** empty |
| Backups | Backup retention and expiry evidence is recorded **separately** from active-store deletion; a live-store purge never implies backup expiry |

Proposed tables (PROPOSED, not present):

```sql
CREATE TABLE store_registry (
    id            TEXT PRIMARY KEY,
    store_class   TEXT NOT NULL,
    owner         TEXT NOT NULL,
    query_method  TEXT NOT NULL,
    empty_means   TEXT NOT NULL
);
CREATE TABLE registry_versions (
    id              TEXT PRIMARY KEY,
    version         INTEGER NOT NULL UNIQUE,
    snapshot_digest TEXT NOT NULL,
    created_at_us   INTEGER NOT NULL
);
CREATE TABLE registry_membership (
    version_id     TEXT NOT NULL,
    store_id       TEXT NOT NULL,
    classification TEXT NOT NULL,
    PRIMARY KEY (version_id, store_id),
    FOREIGN KEY (version_id) REFERENCES registry_versions(id) ON DELETE RESTRICT,
    FOREIGN KEY (store_id)   REFERENCES store_registry(id)   ON DELETE RESTRICT
);
CREATE TABLE inventory_runs (
    id                  TEXT PRIMARY KEY,
    request_id          TEXT NOT NULL,
    registry_version_id TEXT NOT NULL,
    started_at_us       INTEGER NOT NULL,
    finished_at_us      INTEGER,
    operator            TEXT NOT NULL,
    result              TEXT NOT NULL,   -- COMPLETE|INCOMPLETE
    UNIQUE (id, registry_version_id),
    FOREIGN KEY (request_id)          REFERENCES erasure_requests(id)  ON DELETE RESTRICT,
    FOREIGN KEY (registry_version_id) REFERENCES registry_versions(id) ON DELETE RESTRICT
);
CREATE TABLE inventory_stores (
    id                  TEXT PRIMARY KEY,
    run_id              TEXT NOT NULL,
    registry_version_id TEXT NOT NULL,
    store_id            TEXT NOT NULL,
    outcome             TEXT NOT NULL,   -- QUERIED|EMPTY|UNREACHABLE|UNQUERIED
    UNIQUE (run_id, store_id),
    FOREIGN KEY (run_id, registry_version_id)
        REFERENCES inventory_runs(id, registry_version_id) ON DELETE RESTRICT,
    FOREIGN KEY (registry_version_id, store_id)
        REFERENCES registry_membership(version_id, store_id) ON DELETE RESTRICT
);
```

**Registry snapshot (D-09).** Registry versions and their membership are
**append-only**, enforced by triggers:

```sql
CREATE TRIGGER registry_versions_no_update
BEFORE UPDATE ON registry_versions
BEGIN SELECT RAISE(ABORT, 'registry_versions is append-only'); END;

CREATE TRIGGER registry_versions_no_delete
BEFORE DELETE ON registry_versions
BEGIN SELECT RAISE(ABORT, 'registry_versions is append-only'); END;

CREATE TRIGGER registry_membership_no_update
BEFORE UPDATE ON registry_membership
BEGIN SELECT RAISE(ABORT, 'registry_membership is append-only'); END;

CREATE TRIGGER registry_membership_no_delete
BEFORE DELETE ON registry_membership
BEGIN SELECT RAISE(ABORT, 'registry_membership is append-only'); END;
```
 `registry_membership` records which stores existed in a
version and how each was classified, so the snapshot is reconstructable, not
merely represented by a digest. **Byte-exact snapshot serialization (D-09).** `snapshot_digest` is computed over
an exact byte string:

1. Select the membership rows of the version.
2. Normalize `store_id` and `classification` to NFC.
3. Reject any row with a NULL or non-string value; the digest is not computed.
4. Reject the snapshot if two rows produce the same **normalized** `store_id`.
   NFC collisions are rejected, never merged, so two visually equivalent
   identifiers cannot collapse into one canonical membership record.
5. Serialize each row using its **normalized** values with ARK-CJ/1 (§7.5.2):
   UTF-8, no BOM, no whitespace, keys in code-point order (`classification`
   before `store_id`), only the required escapes.
6. Sort rows by their **NFC-normalized** `store_id` values in Unicode code-point
   order. The normalized values are the values serialized and hashed.
7. Concatenate each canonical row followed by a single LF (`0x0A`), including
   after the last row.
8. `snapshot_digest = sha256(that byte string)`, lowercase hex.

Conformance vector:

| Input rows | Canonical bytes | Digest |
|---|---|---|
| `[{"store_id":"s-2","classification":"CACHE"},{"store_id":"s-1","classification":"DB"}]` | `{"classification":"DB","store_id":"s-1"}\n{"classification":"CACHE","store_id":"s-2"}\n` (85 bytes) | `9498415cc4f26d19eb76c2538ebd096f9bf92987ffbfbac1c3fc7250d42f3596` |

**Foreign-key enforcement (D-09).** Every connection must execute
`PRAGMA foreign_keys=ON` before any read or write and verify that
`PRAGMA foreign_keys` returns `1`. SQLite defaults to OFF, so a declared
foreign key is unenforced otherwise. A connection that cannot enable it must
fail closed.

A new version is created on every registration, deregistration, or
reclassification of a data-bearing store. `inventory_stores.registry_version_id`
must equal `inventory_runs.registry_version_id` (application-enforced), and its
composite foreign key binds each outcome to membership in that exact version.

Each inventory run is bound to exactly one immutable `registry_versions` row. If any data-bearing store is registered,
deregistered, or reclassified after that version, completeness is
**invalidated** until a new run against the current registry version. A
`COMPLETE` run against an older snapshot is not evidence about the current
system. `UNIQUE (run_id, store_id)` prevents duplicate outcomes for the same
store within one run.

**Inventory-key hashing.** A plain hash of a predictable identifier can be
brute-forced. Inventory keys retained as evidence must be
**HMAC-SHA-256** with a key held outside the erased dataset. If that key cannot
be governed, store a random opaque token instead. Retaining the HMAC key
creates its own retention obligation and must be recorded.

## 13. Mechanical consistency gate — G2

### 13.1 Contract

G2 reports exactly one of **`PASS`**, **`FAIL`**, or **`UNPROVABLE`**.
Missing evidence is **never** converted to `PASS`.

**G2 is structural only.** It verifies declared schema, indexes, foreign
keys, mappings, migration ordering and backfill determinism. It does **not**
verify runtime behaviour. Behavioural verification is a separate gate (§20).

### 13.2 Validation specification

| Area | Requirement |
|---|---|
| **Schema** | Materialize lazy schemas first (`with ew._db(): pass`). Use a fresh disposable DB (`tmp_path`), never `data/`. Assert **exact column sets**, not subsets. Report additions and removals separately. Assert exact table existence. |
| **Indexes** | Validate index ownership by comparing `PRAGMA index_list(<table>)` with `PRAGMA index_info(<index>)`. Distinguish `ew_acceptances` from `ew_production_acceptances`. |
| **Foreign keys** | Assert `PRAGMA foreign_keys` returns `1`, then validate with `PRAGMA foreign_key_list`. Encode per-table expectations. **`ew_acceptances` expectation is `[]`** — the measured baseline. Do not impose a new FK expectation and call the baseline a failure. |
| **Logical/physical mapping** | Every logical field resolves to an existing column or is explicitly labelled PROPOSED. Every NOT NULL column without a default has a producer. Types and units match (REAL epoch vs TEXT ISO). Field collapsing is declared. |
| **Migrations** | If a ledger exists, validate applied order. Otherwise report ordering **UNPROVABLE** and validate end-state equivalence only. Test idempotency (materialize twice). |
| **Backfill** | Enumerate legacy values **per table**. Do not assume a shared status domain. Test determinism (run twice, compare). Test idempotency. Reject or quarantine unmapped values. Never coerce silently. |

### 13.3 Result semantics and mandatory negative controls (F-19)

#### Gate result semantics

| Gate result | Meaning | Diagnostic requirement |
|---|---|---|
| `PASS` | Every assertion satisfied; evidence complete | none |
| `FAIL` | At least one assertion violated | a specific diagnostic code is mandatory |
| `UNPROVABLE` | The property cannot be established from available evidence and no stronger claim is justified | a reason code is mandatory |

A gate result is never inferred from the absence of a failure. `UNPROVABLE` is
never rendered as `PASS`.

#### Control result semantics

Every control is run **twice**:

| Run | Tree state | Expected gate result | Purpose |
|---|---|---|---|
| Defect run | the defect is present | `FAIL` (or `UNPROVABLE` where stated) | proves the gate detects the defect |
| Corrected run | the defect is repaired | `PASS` | proves the gate is not trivially red |

A control that passes on both runs measures nothing.

| ID | Defect shape | Expected gate result (defect run) | Diagnostic code | Control class | Expected (corrected run) |
|---|---|---|---|---|---|
| **NC-1** | Logical `decision` mapped to `ew_acceptances` | `FAIL` | `LOGICAL_FIELD_UNMAPPED:decision` | broken baseline | `PASS` |
| **NC-2** | Acceptance index pointed at `ew_production_acceptances` | `FAIL` | `INDEX_TABLE_MISMATCH:idx_ew_acceptances_subject` | broken baseline | `PASS` |
| **NC-3** | Producer omits `context_ref` | `FAIL` | `NOT_NULL_PRODUCER_MISSING:context_ref` | broken baseline | `PASS` |
| **NC-4** | Dependent migration applied before its prerequisite | `FAIL` if a ledger exists; `UNPROVABLE` with `MIGRATION_LEDGER_ABSENT` otherwise | `MIGRATION_ORDER_VIOLATION` / `MIGRATION_LEDGER_ABSENT` | broken baseline / unprovable baseline | `PASS` |
| **NC-5** | Unenumerated legacy value `status='PENDING'` | **`FAIL`** — the gate must reject the value | `UNMAPPED_LEGACY_VALUE:status=PENDING` | broken baseline | `PASS` |
| **NC-6** | Schema not materialized | **`FAIL`** — initialization is a required precondition | `SCHEMA_ABSENT` | broken baseline | `PASS` |

#### Clarifications

- **NC-5 is a rejection test.** The gate must **FAIL** on an unmapped legacy
  value. "FAIL or explicit quarantine" is not a single behaviour: quarantine is
  an **operator remediation** applied after a `FAIL`, never a substitute for
  it. The gate result is `FAIL`; the quarantine decision is separate.
- **NC-6 is `FAIL`, not a generic column error.** An uninitialized database
  yields `FAIL` with diagnostic `SCHEMA_ABSENT`. It must not emit
  `LOGICAL_FIELD_UNMAPPED` or a misleading "all columns missing" report.
- A diagnostic code is part of the result, not free-text logging.

### 13.4 Reuse

G2 must reuse the existing introspection convention:
`tests/test_sqlite_schema.py` (`PRAGMA table_info`, `PRAGMA index_list`,
`sqlite_master`, `PRAGMA journal_mode`, CHECK-constraint negative controls) and
the acceptance fixture pattern in
`tests/test_prism_execution_workevent_governance.py:19-60`.

### 13.5 Not implemented

G2 is **specified only**. Implementing it is outside this directive.

A green G2 means the declared structural contract is satisfied. It is **not**
evidence that the product is safe to operate, that authority is enforced at
runtime, or that crash recovery works. Those are the subject of §20.

---

## 14. API contracts and compatibility

No new endpoint is claimed to exist. The measured relevant surfaces:

| Surface | Method | Auth | Behavior | Status |
|---|---|---|---|---|
| `POST /api/approvals/request` | POST | `require_auth` | Queue approval; returns `approval_id` | EXISTING |
| `POST /api/approvals/{id}/approve` | POST | `require_auth` + `Govern` | Record decision; self-approval → 403 | EXISTING |
| `POST /api/approvals/{id}/reject` | POST | `require_auth` + `Govern` | Record rejection | EXISTING |
| `POST /api/tools/{tool_name}/run` | POST | `require_auth` | Re-checks approval; executes stored payload | EXISTING |
| `GET /api/version` | GET | none | `source_revision`, `revision_source`, `revision_conflict` | EXISTING |

Proposed changes, if any, must specify caller, owner, auth, authorization,
subject scope, request/response fields, state effects, idempotency, error cases,
compatibility guarantees, audit record, and human approval requirement. **None
is authorized here.**

Compatibility rule: preserve existing approval API semantics unless a separate
compatibility decision (**D-ENG-05**) is recorded.

---

## 15. Failure and recovery matrix

| # | Failure | Detection | Fail-closed behavior | Recovery | Human decision |
|---|---|---|---|---|---|
| 1 | Approval store unavailable | Read/write error | Refuse execution | Retry; no memory-only success | If persistent → NC-GOV-1 (fail closed) + operator escalation; no self-approval fallback |
| 2 | Cross-process approval race | Consume row-count ≠ 1 | Refuse second consumer | Re-read state | No |
| 3 | Expired approval | `expires_at <= now` | Refuse | New approval required | No |
| 4 | Replayed approval | `consumed_at` set | Refuse | — | No |
| 5 | Digest mismatch | Recomputed ≠ recorded | Refuse execution | Re-request approval | No |
| 6 | Missing artifact bytes | `artifact_digest` NULL | `REFERENCE_ONLY`; no byte claim | Re-capture | If integrity matters |
| 7 | Missing revision provenance | `revision_ref` NULL | `binding_class` downgraded | Record provenance | If acceptance depends on it |
| 8 | Verification unavailable | No matching verification | Refuse acceptance | Produce verification | No |
| 9 | Acceptance precondition race | Row-count / re-read mismatch | Refuse | Retry under single connection | No |
| 10 | Duplicate acceptance | Uniqueness violation (if added) | Refuse | Reconcile | Yes if pre-existing duplicates |
| 11 | Database busy/locked | `SQLITE_BUSY` | Refuse | Bounded retry | No |
| 12 | Partial migration | Ledger checksum mismatch | Refuse startup | Forward repair | Yes |
| 13 | Partial backfill | Determinism test fails | Quarantine | Resume from checkpoint | Yes |
| 14 | Partial erasure | Per-store completion missing | Report `PARTIAL` | Retry per store | Yes if unrecoverable |
| 15 | Uncertain attempt (lease expired) | Attempt exists, outcome unknown | Do **not** reassign; move the intent to `RECONCILIATION_REQUIRED` unless `TOOL_ENFORCED` | Authoritative probe (§6.3.4); `INCONCLUSIVE` is not permission to reassign | Yes unless the tool is `TOOL_ENFORCED` |
| 18 | Tool reports failure after an effect | Attempt `FAILED_APPLIED` | Intent closes as `CLOSED_WITH_EFFECT`; no retry; effect stays visible | Human review of the applied effect | Yes |
| 16 | Lost process | Session state not terminal | Mark interrupted | Resume from checkpoint | No |
| 17 | Conflicting authority records | Two authorizations disagree | Refuse dispatch | Reconcile | Yes |

---

## 16. Decision register

### 16.1 Fixed rules — not decisions

The following are **normative constraints**, already fixed by the governance
invariants (§2.1) and §5.7. They are listed here only to record that they are
**not** open questions:

| Rule | Statement |
|---|---|
| No sole-operator exception | Where an independent approver is unavailable, the approval state is `UNAVAILABLE`; self-approval is never the fallback |
| Self-approval prohibited | A requester may not decide its own approval |
| Both integrity properties | Envelope integrity and artifact-byte integrity are distinct and both required where bytes are available |
| No agent in human phases | An agent may not enter a human-only phase |
| Acceptance ≠ decision history | An acceptance outcome does not record a decision, and a decision does not constitute acceptance |

### 16.2 Founder decisions (genuine sovereign choices)

| ID | Question | Options | Consequence | Blocking |
|---|---|---|---|---|
| **D-FND-01** | Which phases are human-only, and what durable record authorizes each? Specifically: `AUTHORIZED`, `DEPLOYING`, `PRODUCTION_ACCEPTANCE`, `SHIPPED`. | (a) all four human-only, each bound to a durable record; (b) a narrower set | Decides the deployment and shipment authority boundary | **YES** |
| **D-FND-02** | Adopt durable approval persistence (DB-S) replacing the in-memory ledger? | (a) adopt with the §6.3 protocol; (b) remain in-memory | Cross-process durability, restart safety | **YES** |
| **D-FND-03** | Retention and erasure policy for private knowledge and evidence | (a) per-store purge with completion evidence; (b) tombstone only | Determines what "erased" may mean | **YES** |
| **D-FND-04** | Is mission acceptance a distinct durable record from production acceptance? | (a) distinct mission acceptance record; (b) production acceptance suffices | Determines whether `SHIPPED` needs its own record | **YES** |

*No founder approval is recorded here.*

### 16.3 Engineering decisions

| ID | Question | Options | Recommendation | Blocking |
|---|---|---|---|---|
| **D-ENG-01** | Canonical task contract owner | SolSpire `project_tasks` / Lab `el_runs` / Weaver proposals / mission | SolSpire `project_tasks` | No |
| **D-ENG-02** | `decision_kind` domain for a persistent `decisions` table | (a) `action_approval` only; (b) superset + explicit mapping to `DecisionKind` | (b) | No |
| **D-ENG-04** | Mechanism binding `production_verified` to a durable acceptance | derived from `ew_production_acceptances` / separate mission acceptance | derived from a record | No |
| **D-ENG-05** | Approval API compatibility | preserve existing semantics / versioned change | preserve | No |
| **D-ENG-06** | Acceptance cardinality | (a) one acceptance ever per verification; (b) one **active** acceptance with supersession (`superseded_at`); (c) multiple historical acceptances; (d) multiple per scope/authority. Schema, index, preflight and rollback for each option are specified in §11.4.3.1 | (b) if supersession is expected, otherwise (a) | **Blocks migration 0003** |
| **D-ENG-08** | Execution protocol implementation | outbox + lease + idempotency key (§6.3) | as specified | No |
| **D-ENG-09** | Evidence storage shape | additive extension of `ew_evidence` / new table | additive (§7.3) | No |
| **D-ENG-10** | Migration bootstrap tooling | explicit bootstrap command / in-process auto-bootstrap | explicit command | No |

**Retired identifiers.** `D-ENG-03` (sole-operator / self-approval choice) and
`D-ENG-07` (envelope-only versus both integrity properties) were retired in
v1.1. They are **not** open decisions and must not be cited as such: they are
fixed constraints **NC-GOV-1/NC-GOV-2** and **NC-GOV-3** (§5.7). Any older
reference to them is stale and must be read as the corresponding NC-GOV rule.

### 16.4 Unresolved evidence

| ID | Question | Why unresolved | What would resolve it |
|---|---|---|---|
| **U-01** | Does any earlier INTEGRATION contract exist? | Absent from tree, history, all refs | A revision + path outside this repository |
| **U-02** | Are there production writers of `production_verified`? | Only tests set it | Runtime trace or a deployed writer |
| **U-03** | Retention / backup policy | No configuration measured | Operator disclosure |
| **U-04** | Cross-process approval behavior in production | No multi-process topology evidence | Deployment topology + trace |
| **U-05** | Legacy `status` values in live databases | Only the code's writer domain is measurable | Read-only sampling under authorization |
| **U-06** | Does any external tool honour an idempotency key? | No tool contract measured | Per-tool capability declaration |
| **U-07** | Which tools are `TOOL_ENFORCED`, `STATUS_LOOKUP`, or neither? | No tool capability inventory measured | Per-tool capability inventory (§6.3.4) |
| **U-08** | Is there an independent verifier identity, scoped observe authority, and an external trust root for verifier keys? | No verifier identity, observe grant, or key anchor measured | Named verifier principal, `authority_grants` row, and an out-of-database key anchor (§8.8.4) |

## 17. Traceability matrix — findings F-01 … F-19

| Finding | Contract section | Baseline evidence | Correction | Validation | Status |
|---|---|---|---|---|---|
| **F-01** Baseline/provenance binding | §1.3, §1.4, App. A | HEAD = remote main = `5d60092a`; series absent | Bound to exact SHA; absence recorded | `git rev-parse`, `git ls-remote`, history search | **RESOLVED** |
| **F-02** `decisions` / `action_approval` existing or proposed | §5.3 | No table, column, or value; `DecisionKind` in-memory | Labelled **PROPOSED**; reconciled | `grep`, history pickaxe | **RESOLVED** |
| **F-03** Logical `decision` representation | §9.4 | No `decision` column; `status` domain `{"ACCEPTED"}` | `decision → status` collapse **withdrawn**; decision history ABSENT | `PRAGMA table_info` | **RESOLVED** |
| **F-04** Real migration substrate | §11.1 | No ledger, no `user_version`; idempotent `_db()` | Ordering **UNPROVABLE**; substrate PROPOSED | code inspection | **RESOLVED** |
| **F-05** Status domains per table | §9.6 | Per-table writers measured | Domain table; unenforced domains flagged | code inspection | **RESOLVED** |
| **F-06** Per-table FK expectations | §2.5, §9.1, §13.2 | `ew_acceptances` FKs = NONE | Matrix + expectation table | `PRAGMA foreign_key_list` | **RESOLVED** |
| **F-07** Non-atomic acceptance | §10.2–10.4 | Reads on connections A/B, insert on C | Documented; unit of work PROPOSED | code inspection | **RESOLVED** |
| **F-08** Acceptance index binding | §9.2, §13.2 | `idx_ew_acceptances_subject(subject, accepted_at)` | Bound explicitly | `PRAGMA index_info` | **RESOLVED** |
| **F-09** `NC-21` | §13.3 | 0 occurrences | Retired; six controls defined | `grep` | **RESOLVED** |
| **F-10** Complete G2 | §13 | Existing introspection tests | Baseline, ordering, FKs, controls, `UNPROVABLE` | specification review | **RESOLVED (specification only)** |
| **F-11** Database ownership/inventory inconsistency | §2.5, App. A | Full probe: **35** tables in DB-S, **15** in DB-K; v1.0 App. A reported 21 because only two modules were materialized | Ownership matrix with DB, DDL owner, materializer, presence, connection owner, cross-refs | full-module disposable probe | **RESOLVED (documentation defect)** |
| **F-12** Exactly-once approval promise | §6.2–6.4 | No durable store; SQLite cannot make an external side effect atomic with a commit | Promise withdrawn; consume+intent protocol; at-most-once / at-least-once / effectively-once separated | ordering analysis | **RESOLVED (documentation defect)** |
| **F-13** Incomplete human-only boundaries | §8.1 | `HUMAN_PHASES` excludes `DEPLOYING`/`SHIPPED`; `mission_runner` uses actor `agent`; `PRODUCTION_ACCEPTANCE` is a dead phase; `production_verified` has no writer | Complete transition matrix; deploy vs ship authorization separated; defect recorded | code inspection | **RESOLVED as documentation — implementation defect OPEN** |
| **F-14** Migration bootstrap ordering | §11.4.1–11.4.2 | No ledger exists | Ledger is bootstrap `0000`; partial-bootstrap detection; checksum definition | design review | **RESOLVED (documentation defect)** |
| **F-15** Evidence migration incomplete | §7.3–7.6, §11.4.3 | `ew_evidence` = 8 columns | Additive extension with **13** new columns, full mapping, deterministic backfill | `PRAGMA table_info` | **RESOLVED (documentation defect)** |
| **F-16** Result acceptance described as task/mission acceptance | §5.1, §5.6, §9.5 | `ew_acceptances` has no task/mission id; `accepting_authority` is an unverified free string | Four acceptance scopes; result-only statement; authority evidence table | `PRAGMA table_info`, code inspection | **RESOLVED as documentation — implementation weakness OPEN** |
| **F-17** `decision → status` unjustified | §9.4 | `status` write domain `{"ACCEPTED"}` | Collapse withdrawn; decision history declared ABSENT; separate table PROPOSED | code inspection | **RESOLVED (documentation defect)** |
| **F-18** Decision register contains fixed rules | §5.7, §16.1–16.4 | Governance invariants | Fixed rules moved to normative constraints; register reduced to genuine choices | review | **RESOLVED (documentation defect)** |
| **F-19** G2 control result semantics | §13.3 | Gate contract `PASS`/`FAIL`/`UNPROVABLE` | Result + control semantics; diagnostic codes; NC-5 must `FAIL`; NC-6 `FAIL` + `SCHEMA_ABSENT` | specification review | **RESOLVED (documentation defect)** |

No finding is dropped. Findings that expose an implementation defect are marked
**OPEN** and are not closed by this document.

Review findings **B-01…B-11** and **D-01…D-10** are traced in §21.

## 18. Acceptance standard self-check

| Criterion | Met? | Evidence |
|---|---|---|
| Bound to a verified baseline | Yes | §1, App. A |
| Existing vs proposed unambiguously separated | Yes | Four-label legend |
| All findings F-01…F-19 addressed or marked open | Yes | §17 |
| No physical schema invented | Yes | §2.5, §9, §11.4.3 measured/proposed labels |
| No migration framework assumed | Yes | §11.1 |
| Transaction boundaries accurate | Yes | §10.2 |
| Evidence envelope vs artifact digest distinct | Yes | §7.5 |
| Acceptance scopes and owners distinct | Yes | §5.6, §9.5 |
| G2 has six controls, diagnostics and UNPROVABLE | Yes | §13.3 |
| Founder decisions not fabricated | Yes | §16.2 open |
| No implementation or deployment action | Yes | §19, App. B |
| Database inventory reconciled against a real probe | Yes | §2.5, App. A (35 + 15) |
| Approval execution protocol defined, exactly-once withdrawn | Yes | §6.2–6.4 |
| Lifecycle matrix complete for merge/deploy/verify/accept/ship | Yes | §8.1 |
| Migration bootstrap coherent and recoverable | Yes | §11.4.1–11.4.2 |
| Evidence migration implements the evidence contract | Yes | §7.4, §11.4.3 |
| Result vs task vs mission vs session acceptance separated | Yes | §5.6 |
| Fixed governance rules removed from the decision register | Yes | §5.7, §16.1 |
| Every defect classified (documentation / implementation / evidence gap) | Yes | §19 |
| Intent/attempt transaction boundaries explicit | Yes | §6.3.3–6.3.4 |
| Canonical profile has conformance vectors | Yes | §7.5.5 |
| D-ENG-06 option matrix executable per option | Yes | §11.4.3.1 |
| B-GATE authority route inventory required | Yes | §20.3.1 |
| Erasure distinguishes enumerated purge from verified erasure | Yes | §12.3.1, §12.3.3 |
| Mission acceptance binds revision and observation | Yes | §8.8.1–8.8.2 |
| Timestamp is an integer, not a rounded REAL | Yes | §7.5.2 |
| Attempt outcome separated from intent lifecycle | Yes | §6.3.1 |
| Observation provenance binds verifier and authority | Yes | §8.8.2 |
| Route inventory records coverage evidence | Yes | §20.3.1 |
| Erasure inventory bound to a registry snapshot | Yes | §12.3.3 |
| Identity assurance stated, not overstated | Yes | §8.8.3 |
| Timestamp conversion uses exact rational arithmetic | Yes | §7.5.2 |
| Retry requires established no-effect | Yes | §6.3.1 |
| Observation trust root and key lifecycle specified | Yes | §8.8.4 |
| Coverage artifact is immutable and revision-bound | Yes | §20.3.1 |
| Registry membership is versioned and append-only | Yes | §12.3.3 |
| Forced retry records concurrency risk basis | Yes | §6.3.5 |
| Grants carry issuer authority and digest | Yes | §8.8.4 |
| Observer authentication attested at probe time | Yes | §8.8.4 |
| Append-only enforced by triggers | Yes | §12.3.3, §20.3.1 |
| Run/version equality enforced by a composite key | Yes | §12.3.3 |
| Every risk basis has required evidence | Yes | §6.3.5 |
| Revocation and supersession are immutable events | Yes | §8.8.4 |
| Invalidation cannot rewrite immutable columns | Yes | §20.3.1 |
| Snapshot digest has exact bytes and a vector | Yes | §12.3.3 |
| Foreign keys are pragma-verified | Yes | §12.3.3, §13.2 |
| Supersession binds old and new to the same target identity | Yes | §8.8.4 |
| Every authority event is validated for its operation | Yes | §8.8.4 |
| Artifacts cannot be inserted INVALIDATED | Yes | §20.3.1 |
| Normalized store identifiers cannot collide | Yes | §12.3.3 |
| A target cannot supersede itself | Yes | §8.8.4 |
| Supersession is temporally valid and acyclic | Yes | §8.8.4 |
| Ordering uses normalized identifiers | Yes | §12.3.3 |
| Replacement target is active at the supersession timestamp | Yes | §8.8.4 |
| Supersession timestamp is event-bound | Yes | §8.8.4 |
| Insertion order cannot invalidate existing links | Yes | §8.8.4 |
| Only an exact timestamp conversion can be written | Yes | §8.8.4 |
| Timestamp guarantee levels stated separately | Yes | §8.8.4 |
| Direct-write bypass recorded as a residual limitation | Yes | §8.8.4, §21.3 |

**This table is an authoring checklist, not independent acceptance evidence.**
It records what the author verified while writing; it is not a validation
result, not a substitute for the review, and not an acceptance decision.

## 20. Behavioural validation gate — B-GATE (separate from G2)

### 20.1 Why a separate gate

G2 (§13) is mechanical and structural. It can pass while the system is unsafe:
a correct schema does not prove that two processes cannot spend one approval, or
that an agent cannot enter `DEPLOYING`. B-GATE is the behavioural gate. It is
deliberately **not** merged into G2, so that neither gate becomes an omnibus
whose failure is uninterpretable.

| Gate | Question | Evidence class |
|---|---|---|
| **G2** | Is the declared structure present and consistent? | schema introspection |
| **B-GATE** | Does the system behave safely under execution, concurrency, crash and authority pressure? | process-level execution traces |

### 20.2 Result semantics

B-GATE reports exactly one of `PASS`, `FAIL`, or `UNPROVABLE`. A scenario that
was not executed is **not** a result; it is `UNPROVABLE`. `UNPROVABLE` is never
rendered as `PASS`.

### 20.3 Required scenarios

| # | Area | Required behavioural evidence | Failure injection |
|---|---|---|---|
| **BG-01** | Approval consumption | Two independent **processes** race for one approval; exactly one consumes it; the other receives a refusal | two real processes, shared DB file |
| **BG-02** | Crash recovery | Termination before dispatch, during dispatch, and after external completion but before result persistence each leave a defined durable state and a defined recovery path | `SIGKILL` at each boundary |
| **BG-03** | Lease recovery | An expired worker cannot cause unsafe duplicate execution; a stale worker's write is rejected by the fencing token | pause/kill a worker mid-attempt; start a second |
| **BG-04** | Human authority | An agent cannot enter any protected phase through **any** route (state machine, direct write, alternate API) | drive every transition as `agent` |
| **BG-05** | Identity | A caller-supplied `actor` string cannot establish human authority for an acceptance | fabricate `actor` / `authentication_context` |
| **BG-06** | Acceptance atomicity | Concurrent proposal or verification mutation cannot produce an acceptance of a stale result | interleave mutation with acceptance |
| **BG-07** | Evidence integrity | Envelope tampering and artifact-byte tampering are each detected **independently** | mutate each in turn |
| **BG-08** | Erasure | Partial failure cannot be reported as complete deletion | make one store fail while others succeed |
| **BG-09** | Authority replay / revocation | A replayed old authority event, a revoked grant, or an expired grant cannot authorize acceptance or a protected phase | replay an old event; revoke, then retry; expire, then retry |
| **BG-10** | Route inventory completeness | Every enumerated authority route is exercised; an unenumerated route makes BG-04 `UNPROVABLE`, never `PASS` | add a route and confirm the gate reddens |

#### 20.3.1 Authority route inventory (required artifact) — D-05

BG-04 ("an agent cannot enter any protected phase through any route") is a
requirement, not a test plan. A **route inventory** is a required B-GATE
artifact, and an unenumerated route makes BG-04 `UNPROVABLE`, not `PASS`.

| Category | Must enumerate |
|---|---|
| State-machine transitions | every edge in `LEGAL_PHASE_TRANSITIONS` |
| Direct database writes | every module that writes a protected table |
| API routes | every route that can change protected state |
| Background workers | schedulers, runners, queues |
| Administrative / recovery | operator scripts, repair paths, migration tools |
| Internal service calls | service-to-service paths that can mutate state |
| Agent-facing surfaces | tools, orchestration interfaces, MCP/agent endpoints |

Attack cases that must be exercised against each enumerated route:

| Case | Expected |
|---|---|
| Actor substitution | refused |
| Agent credential used for a human phase | refused |
| Replay of an old authority event | refused |
| Revoked grant | refused |
| Expired grant | refused |
| Direct write bypassing the state machine | refused or detected |

**Coverage evidence (D-08).** A list of routes does not prove that all routes
were discovered. The inventory artifact must record:

| Field | Requirement |
|---|---|
| Repository revision | exact commit SHA scanned |
| Scan scope | directories, languages, generated code |
| Discovery method | per category: AST scan, route-table dump, grep, manual |
| Sources inspected | files and symbols |
| Enumerated routes | route and handler |
| Exclusions | each with justification |
| Independent review | reviewer identity and date |
| Validity | invalidated when the revision changes on the affected surface |

BG-04 remains `UNPROVABLE` if coverage of the relevant protected operations
cannot be established.

**Immutable artifact (D-08).** The coverage record is retained as an immutable,
revision-bound evidence object:

```sql
CREATE TABLE route_inventory_artifacts (
    id                          TEXT PRIMARY KEY,
    repository_revision         TEXT NOT NULL,
    scan_scope                  TEXT NOT NULL,
    artifact_ref                TEXT NOT NULL,
    artifact_digest             TEXT NOT NULL,
    reviewer_uid                TEXT NOT NULL,
    reviewer_attestation_ref    TEXT NOT NULL,
    reviewer_attestation_digest TEXT NOT NULL,
    reviewed_at_us              INTEGER NOT NULL,
    status                      TEXT NOT NULL,   -- VALID|INVALIDATED
    invalidated_at_us           INTEGER,
    invalidation_reason         TEXT
);

CREATE TRIGGER route_inventory_artifacts_no_delete
BEFORE DELETE ON route_inventory_artifacts
BEGIN
    SELECT RAISE(ABORT, 'route_inventory_artifacts is append-only');
END;

CREATE TRIGGER route_inventory_artifacts_insert_valid
BEFORE INSERT ON route_inventory_artifacts
WHEN NEW.status <> 'VALID'
  OR NEW.invalidated_at_us IS NOT NULL
  OR NEW.invalidation_reason IS NOT NULL
BEGIN
    SELECT RAISE(ABORT, 'artifacts must be inserted as VALID');
END;

CREATE TRIGGER route_inventory_artifacts_no_update
BEFORE UPDATE ON route_inventory_artifacts
WHEN NOT (
    OLD.status = 'VALID'
    AND NEW.status = 'INVALIDATED'
    AND NEW.id                          IS OLD.id
    AND NEW.repository_revision         IS OLD.repository_revision
    AND NEW.scan_scope                  IS OLD.scan_scope
    AND NEW.artifact_ref                IS OLD.artifact_ref
    AND NEW.artifact_digest             IS OLD.artifact_digest
    AND NEW.reviewer_uid                IS OLD.reviewer_uid
    AND NEW.reviewer_attestation_ref    IS OLD.reviewer_attestation_ref
    AND NEW.reviewer_attestation_digest IS OLD.reviewer_attestation_digest
    AND NEW.reviewed_at_us              IS OLD.reviewed_at_us
    AND OLD.invalidated_at_us IS NULL
    AND OLD.invalidation_reason IS NULL
    AND NEW.invalidated_at_us IS NOT NULL
    AND NEW.invalidation_reason IS NOT NULL
)
BEGIN
    SELECT RAISE(ABORT, 'only VALID -> INVALIDATED with immutable fields preserved');
END;
```

- Append-only is **enforced by triggers**, not only by convention: `DELETE`
  aborts; an `INSERT` is accepted only as `VALID` with both invalidation
  fields NULL; and `UPDATE` aborts unless it is the one-way
  `VALID → INVALIDATED` transition. `INVALIDATED` is therefore reachable
  only through the protected transition. **Only `status`, `invalidated_at_us`,
  and `invalidation_reason` may change**; every other column is compared
  and must be identical, so an invalidation cannot also rewrite
  `artifact_ref`, `scan_scope`, the reviewer attestation, or the review time.
- `reviewer_uid` alone is not evidence. It must be backed by
  `reviewer_attestation_ref` / `reviewer_attestation_digest` — a signed
  review record verified on read. A missing or invalid attestation means the
  artifact is treated as absent.
- BG-04 uses the latest `VALID` artifact whose `repository_revision` equals the
  tree under test. No matching artifact means `UNPROVABLE`.
- Any revision change on the affected surface invalidates the artifact.
- `artifact_digest` is verified on retrieval; a mismatch is treated as absent.

### 20.4 Evidence requirements

- Real processes and a real SQLite file; no in-process mocks for concurrency.
- Tool stubs must record invocations so duplicate side effects are observable.
- Each scenario records: command, environment, injected fault, observed state,
  and pass/fail.
- A scenario must fail on the pre-repair shape and pass on the corrected shape,
  or it is not a control.

### 20.5 Not implemented

B-GATE is **specified only**. It is not implemented, not executed, and not
authorized by this document.

## 21. v1.2 change ledger and round-2 traceability

### 21.1 Review-round-2 findings

| Finding | Class | Correction | Section | Status |
|---|---|---|---|---|
| **B-01** Lease recovery contradicts crash protocol | Documentation defect (unsafe protocol) | Explicit state machine; fencing token; lease expiry ≠ proof of non-execution; `RECONCILIATION_REQUIRED`; §15 row 15 aligned | §6.3, §6.4, §6.6, §15 | **RESOLVED (documentation)** |
| **B-02** `ALTER TABLE … ADD UNIQUE` is invalid SQLite | Documentation defect | Replaced with `CREATE UNIQUE INDEX`; duplicate pre-flight; conditional on D-ENG-06; rollback defined | §11.4.3, §11.4.3.1 | **RESOLVED (documentation)** |
| **B-03** Proposed table claimed FKs it did not declare | Documentation defect | Real `FOREIGN KEY` clauses added, with enforcement and verification notes; logical-vs-physical rule stated | §9.4 | **RESOLVED (documentation)** |
| **B-04** Authority-event existence overstated as human authority | Documentation defect + confirmed implementation weakness | Full authority chain §5.8; production acceptance described as *stronger, not verified*; IMPL-02 reworded | §5.8, §9.5, §19.1 | **RESOLVED as documentation — implementation weakness OPEN** |
| **B-05** Multi-database migration ownership ambiguous | Documentation defect | DB-K policy stated: ledger is DB-S-only; DB-K keeps idempotent materialization; own ledger required before ordered change; cross-DB coordination defined | §11.4.5 | **RESOLVED (documentation)** |
| **D-01** Binding classes and canonicalization incomplete | Documentation defect | Validity matrix; `ENVELOPE` vs `REFERENCE_ONLY` distinguished; deterministic canonical JSON, NFC, numeric/timestamp/reference rules | §7.5 | **RESOLVED (documentation)** |
| **D-02** Uniqueness cardinality unresolved | Design gap | D-ENG-06 expanded to four options; `0003` conditional; partial-index variant described | §16.3, §11.4.3.1 | **OPEN — founder/engineering decision** |
| **D-03** Mission acceptance binding incomplete | Design gap | Proposed `mission_acceptances` binding mission, revision, production acceptance and authority event | §8.8 | **PROPOSED — requires D-FND-04** |
| **D-04** Erasure lacks copy inventory | Design gap | Durable target inventory, per-store purge and evidence, evidence-without-content rule | §12.3.1–12.3.2 | **PROPOSED** |
| **B-06** Attempt lifecycle and external idempotency underspecified | Documentation defect | Three explicit transactions (T1/T2/T3); attempt created in the same transaction that authorizes dispatch; idempotency classes; probe-result semantics; `INCONCLUSIVE` never reassigns | §6.3.3–6.3.4, §6.4, §15 | **RESOLVED (documentation)** |
| **B-07** Canonical JSON incomplete | Documentation defect | ARK-CJ/1 profile: duplicate-key and NFC-collision rejection, integers-only numbers, negative-zero/exponent rejection, exact timestamp conversion, three conformance vectors with digests, negative vectors | §7.5.2, §7.5.5 | **RESOLVED (documentation)** |
| **B-08** Acceptance cardinality not executable | Documentation defect | D-ENG-06 option matrix with schema, index, preflight, lookup and rollback per option; NULL semantics; preflight must equal index predicate; `0003` remains blocked | §11.4.3.1, §16.3 | **RESOLVED (documentation) — `0003` still blocked** |
| **D-05** B-GATE authority surface not enumerated | Design gap | Required route-inventory artifact across seven categories; six attack cases; unenumerated route makes BG-04 `UNPROVABLE`; BG-09 replay/revocation and BG-10 inventory completeness added | §20.3, §20.3.1 | **RESOLVED (specification)** |
| **D-06** Erasure discovery incomplete | Design gap | `store_registry` / `inventory_runs` / `inventory_stores`; `EMPTY` vs `UNREACHABLE` vs `UNQUERIED`; `PURGED_FROM_ENUMERATED_TARGETS` vs `VERIFIED_ERASED`; HMAC inventory keys | §12.3.1, §12.3.3 | **PROPOSED** |
| **D-07** Mission acceptance binding weak | Design gap | FKs for completion, production acceptance and observation; `mission_id` declared logical (no missions table); principal uid + verification ref; independent `deployment_observations`; relational consistency rules | §8.8, §8.8.1, §8.8.2 | **PROPOSED** |
| **B-09** Timestamp tolerance rule ineffective | Documentation defect (mathematical) | Rounding always lands within 0.5, so the test never rejects. Replaced with an authoritative integer `capture_ts_us` column and a bit-exact conversion test (`float(us)/1e6 == ts`); `captured_at` demoted to display-only; 13 columns | §7.4, §7.5.2, §7.5.5, §7.6, §11.4.3 | **RESOLVED (documentation)** |
| **B-10** Retry conflicts with terminal states | Documentation defect | Separate attempt outcome (`SUCCEEDED`/`FAILED_NOT_APPLIED`/`FAILED_APPLIED`/`UNKNOWN`) from intent lifecycle; `FAILED` means no effect; `CLOSED_WITH_EFFECT` keeps an applied effect visible; retry only after `FAILED_NOT_APPLIED`, new attempt row, stable idempotency key | §6.3.1, §6.3.3–6.3.4, §6.4, §15 | **RESOLVED (documentation)** |
| **B-11** Observation not independently authenticated | Documentation defect | Observation provenance contract: observer identity, scoped observe authority, target binding, retained response, integrity digest, independence from the acceptor, verification at acceptance, separation from human acceptance authority | §8.8, §8.8.2 | **RESOLVED (documentation)** |
| **D-08** Route inventory completeness | Design gap | Required coverage-evidence artifact: revision, scope, discovery method, sources, exclusions, reviewer, invalidation rule; BG-04 `UNPROVABLE` without coverage | §20.3.1 | **RESOLVED (specification)** |
| **D-09** Registry snapshot consistency | Design gap | Immutable `registry_versions`; run bound to one version; registry change invalidates completeness; `UNIQUE(run_id, store_id)` | §12.3.3 | **PROPOSED** |
| **D-10** Identity overstatement | Documentation defect | `identity_assurance` field; `IDENTITY_LINKED` until IMPL-02; `VERIFIED_HUMAN` rejected; authority-event FK is existence, not authenticity | §5.8, §8.8, §8.8.3 | **RESOLVED (documentation)** |

### 21.2 Document hygiene corrections

| Location | Defect | Correction |
|---|---|---|
| §8.3 | `APPROVED → CONSUMED` cited `api/main.py:2250-2310` | Now cites `:2250-2268` (validity) and `:2388` (consumption write) |
| §15 row 1 | Persistent approval-store failure pointed to retired `D-ENG-03` | Now points to `NC-GOV-1` plus operator escalation |
| §16.3 | Retired identifiers not marked | `D-ENG-03` / `D-ENG-07` explicitly marked retired → `NC-GOV-1/2/3` |
| §18 | Self-check read as acceptance evidence | Explicitly labelled an authoring checklist |
| §13.1 / §13.5 | G2 implied to cover behaviour | Explicitly structural only; §20 separate |
| §21 placement | Numbered section followed Appendix A | Moved before Appendix A |
| §11.4.3.1 placement | Sub-subsection followed §11.4.4 | Moved before §11.4.4 |

### 21.3 What remains open

| Item | Status |
|---|---|
| IMPL-01 mission authority | **OPEN** — code change required, not authorized |
| IMPL-02 acceptance authority chain (human identity) | **OPEN** — code change required; `identity_assurance` stays `IDENTITY_LINKED` until verified |
| IMPL-03 approval durability | **OPEN** — PROPOSED, not authorized |
| IMPL-04 acceptance atomicity | **OPEN** — PROPOSED, not authorized |
| IMPL-05 evidence envelope (13 columns) | **OPEN** — PROPOSED, not authorized |
| D-FND-01…04 | **OPEN** — founder decisions |
| D-ENG-01/02/04/05/06/08/09/10 | **OPEN** — engineering decisions; **D-ENG-06 still blocks `0003`** |
| U-01…U-08 | **UNRESOLVED EVIDENCE**; U-08 blocks `trust_status='VERIFIED'` and therefore `SHIPPED` |
| ARK-CJ/1 canonical profile | **SPECIFIED** with conformance vectors; **not implemented** |
| Execution retry semantics | **SPECIFIED**; **not implemented** |
| Deployment-observation provenance | **SPECIFIED**; **not implemented** |
| Erasure registry snapshot | **PROPOSED** |
| Mission acceptance | **PROPOSED**, identity-linked only |
| B-GATE | **SPECIFIED ONLY** — not implemented |
| G2 | **SPECIFIED ONLY** — not implemented |
| **R-01** direct-write bypass of the supersession timestamp writer | **RESIDUAL LIMITATION** — SQLite has no per-table privileges; operational mitigation only |

### 21.4 v1.5–v2.2 refinements

| Finding | Refinement | Section |
|---|---|---|
| **B-09** | Exact rational conversion (`Fraction.from_float`), explicit signed domain, boundary vectors; rounded migration separated and capped at `REFERENCE_ONLY` | §7.5.2 |
| **B-10** | Retry only after `FAILED_NOT_APPLIED` is established; human authorization is not evidence of no-effect; forced retry is a separate risk-accepted operation | §6.3.1 |
| **B-11** | Trust contract: verifier registry, authority grants, key lifecycle, artifact integrity, target ownership, acceptance-time validation, `trust_status` | §8.8.4 |
| **D-08** | Immutable revision-bound `route_inventory_artifacts`; BG-04 `UNPROVABLE` without a valid matching artifact | §20.3.1 |
| **D-09** | Append-only `registry_membership`; composite FK binds outcomes to the run's version; reconstructable snapshot | §12.3.3 |
| **B-10 (v1.6)** | Forced retry requires `prior_attempt_may_be_active`, a `risk_basis` (`QUIESCENCE_PROVEN`/`TOOL_ENFORCED`/`CONCURRENT_DUPLICATE_RISK_ACCEPTED`), and a bound authorization; never reported as ordinary retry | §6.3.5 |
| **B-11 (v1.6)** | Grant authenticity via `issuer_authority_event_id` + `grant_digest`; historical observer attestation; append-only deployment-target registry with validity windows | §8.8.4 |
| **D-08 (v1.6)** | Append-only enforced by triggers; reviewer attestation required, not just `reviewer_uid` | §20.3.1 |
| **D-09 (v1.6)** | `UNIQUE (id, registry_version_id)` and composite FK on `inventory_stores`; append-only triggers; deterministic code-point ordering for `snapshot_digest` | §12.3.3 |
| **B-10 (v1.7)** | Each `risk_basis` is conditional on evidence (`quiescence_evidence`, `capability_evidence`, or a bound human `risk_acceptance_event_id`); an enum value is not proof | §6.3.5 |
| **B-11 (v1.7)** | Revocation and target supersession are separate immutable events; grant/target tables are strictly append-only; issuer event must satisfy §5.8; attestation verified against probe-time trust state | §8.8.4 |
| **D-08 (v1.7)** | Invalidation freezes every immutable column; only `status`, `invalidated_at_us`, `invalidation_reason` may change | §20.3.1 |
| **D-09 (v1.7)** | Byte-exact snapshot serialization with a conformance vector; `PRAGMA foreign_keys=ON` verified per connection | §12.3.3, §13.2 |
| **B-11 (v1.8)** | `superseded_by` FK plus composite `(id, deployment_reference, environment)` FKs so the replacement must share the superseded target's reference and environment | §8.8.4 |
| **B-11 (v1.8)** | Uniform authority validation table: action, principal equality and scope for grant, revocation, registration and supersession | §8.8.4 |
| **D-08 (v1.8)** | Insert trigger accepts only `VALID` with both invalidation fields NULL | §20.3.1 |
| **D-09 (v1.8)** | Duplicate normalized `store_id` rejects the snapshot before serialization | §12.3.3 |
| **B-11 (v1.9)** | `CHECK (target_id <> superseded_by)`; temporal trigger requires both targets registered before the event; acyclic trigger walks the chain | §8.8.4 |
| **D-09 (v1.9)** | Sorting and serialization both use the NFC-normalized `store_id` values | §12.3.3 |
| **B-11 (v2.0)** | Temporal trigger rejects a replacement target that was already superseded at or before the new event; `superseded_at_us` must equal the referenced authority event's timestamp | §8.8.4 |
| **B-11 (v2.1)** | Temporal trigger also rejects an insert that would retroactively invalidate an existing link; `ts_conversion='exact'` is enforced, and a single mandatory writer derives the timestamp with `Fraction.from_float` | §8.8.4 |
| **B-11 (v2.2)** | Guarantee levels separated: the writer proves exact derivation, the database only enforces the marker, and direct-write bypass is recorded as residual limitation R-01 rather than claimed eliminated | §8.8.4 |

### 21.5 What did not change

No source, schema, migration, test, workflow, permission, credential, database,
or deployment was modified. The only repository change is this document.

## Appendix A — Measured baseline probe (read-only)

Environment: disposable directory under `/tmp`; the production database and
user data were not touched. Every owning module was materialized before the
inventory was read:

- `weaver.enterprise_orchestration::_db()`
- `weaver.authorization_revocation::_db()`
- `solspire.project_store::_db()` (which calls `project_manager.ensure_projects_table`)
- `solspire.workspace_manager::_db()`
- `solspire.workevent_manager::_db()`
- `lab.engineering_lab.store::_db()` — loaded by direct module load because
  `lab/__init__.py` imports `pydantic`, which is not installed in this sandbox.
  No repository file was changed to achieve this.
- `knowledge.db::get_connection()`

### A.1 Repository identity

```
remote          https://github.com/Arkadia-Oversoul-Prism/Arkadia.git
branch          main
HEAD            5d60092ab235e49fe59600d9c121b6f2a62c2eba
remote main     5d60092ab235e49fe59600d9c121b6f2a62c2eba   (identical)
shallow         false
commits         2786
tracked files   2789
untracked files 0
stash           0
local refs      1
remote refs     802
network         available
```

Baseline discrepancy check (A6): **none**.

### A.2 DB-S — `solspire_projects.db` (35 tables)

```
el_agents, el_artifacts, el_authorizations, el_automation_runs, el_automations,
el_events, el_evidence, el_pr_review_deliveries, el_pr_review_jobs, el_runs,
el_sessions,
ew_acceptances, ew_authority_events, ew_authorization_revocations,
ew_authorizations, ew_canonical_records, ew_completions, ew_evidence,
ew_execution_attempts, ew_interpretations, ew_knowledge_mutations,
ew_operational_events, ew_production_acceptances, ew_proposals, ew_reviews,
ew_verifications,
project_conversations, project_events, project_files, project_memory,
project_repositories, project_tasks, projects,
work_events, workspaces
```

Composition: 15 `ew_*`, 11 `el_*`, 6 `project_*`, plus `projects`, `workspaces`,
`work_events` = 35.

### A.3 DB-K — `knowledge/arkadia.db` (15 tables)

```
attachments, capture_records, capture_sources, chunks, embeddings, graph_edges,
note_tags, notes, personas, projects, providers, references, tags, threads,
timeline
```

### A.4 Why v1.0 reported 21 tables

v1.0 materialized only `enterprise_orchestration` and `project_store`, so the
probe observed 15 `ew_*` minus the revocation table plus 7 `project_*`/`projects`
= 21. `workspaces`, `work_events`, and all 11 `el_*` tables were absent from
**that probe**, not from the database. The §2.2 ownership claim was correct;
the appendix was an under-count. Corrected by materializing every module.

### A.5 Key schema facts re-verified

```
journal_mode (DB-S): wal
ew_acceptances: 10 cols, 0 FKs, idx_ew_acceptances_subject(subject, accepted_at)
ew_production_acceptances: 8 cols, 0 FKs
ew_completions: 9 cols, 0 FKs
ew_evidence: 8 cols, 1 FK -> ew_execution_attempts(id)
ew_authorizations: 12 cols, 2 FKs
ew_authority_events: 12 cols, 0 FKs
ew_authorization_revocations: 8 cols, 0 FKs
project_tasks: 9 cols, 0 FKs
workspaces: 7 cols, 0 FKs
work_events: 25 cols, 0 FKs
el_sessions: 11 cols, 0 FKs
el_runs: 9 cols, 0 FKs
```

---

## 19. Defect classification and correction ledger

Every review finding is classified as one of: **documentation defect**,
**confirmed existing implementation defect**, or **unresolved evidence gap**.
No implementation defect is repaired by documentation alone.

| Defect | Classification | Evidence | Corrected in | Code change required |
|---|---|---|---|---|
| **F-11** Inventory inconsistency | **Documentation defect** | Probe: 35 tables (DB-S) + 15 (DB-K); v1.0 appendix under-counted because only two modules were materialized | §2.5, App. A | No |
| **F-12** Exactly-once approval promise | **Documentation defect** (design overclaim) | No durable store exists; SQLite cannot make an external side effect atomic with a commit | §6.2–6.4 | No — but the protocol itself is PROPOSED and unauthorized |
| **F-13** Incomplete human-only boundaries | **Confirmed existing implementation defect** | `HUMAN_PHASES` (`mission_state.py:66-68`) excludes `DEPLOYING`/`SHIPPED`; `advance()` gates only on target membership (`:108`); `mission_runner` drives `advance()` as `agent` (`:206-216`); `production_verified` has no writer (`:89`); `PRODUCTION_ACCEPTANCE` is a dead phase | §8.1 | **YES — OPEN, not authorized** |
| **F-14** Migration bootstrap contradiction | **Documentation defect** | No ledger exists; v1.0 ordered the ledger after its dependants | §11.4.1–11.4.2 | No |
| **F-15** Incomplete evidence migration | **Documentation defect** | `ew_evidence` = 8 columns; v1.0 added 3 of the 12 required | §7.3–7.6, §11.4.3 | No |
| **F-16** Result acceptance described as task/mission acceptance | **Documentation defect** + **confirmed existing implementation weakness** | `ew_acceptances` has no task/mission id; `accepting_authority` is a free string with no identity or authority-event check (`:661-662`) | §5.1, §5.6, §9.5 | **YES for authority verification — OPEN, not authorized** |
| **F-17** `decision → status` mapping | **Documentation defect** | `status` write domain `{"ACCEPTED"}`; no decision history stored | §9.4 | No |
| **F-18** Fixed rules in the decision register | **Documentation defect** | Governance invariants §2.1 | §5.7, §16.1–16.4 | No |
| **F-19** G2 control result semantics | **Documentation defect** | Gate contract `PASS`/`FAIL`/`UNPROVABLE` | §13.3 | No |

### 19.1 Open implementation items (not repaired by this document)

| Item | Required change | Blocking authority |
|---|---|---|
| **IMPL-01** Mission authority | Add `DEPLOYING`/`SHIPPED` to `HUMAN_PHASES`; resolve `AUTHORIZED` and `PRODUCTION_ACCEPTANCE`; derive `production_verified` from a durable acceptance record | D-FND-01, then engineering |
| **IMPL-02** Acceptance authority evidence | Establish the §5.8 chain for both acceptance tables: verified human identity, scoped grant, non-fabricable authority event. Copying the `ew_production_acceptances` mechanism alone does **not** solve identity | Founder + engineering |
| **IMPL-03** Approval durability | Replace the in-memory ledger with the §6.3 protocol | D-FND-02 |
| **IMPL-04** Acceptance atomicity | Single-connection unit of work (§10.4) | Engineering |
| **IMPL-05** Evidence envelope | 12-column extension + writer validation (§7) | D-ENG-09 |

These are recorded as **open**, not as done. This document does not authorize
any of them.

## Appendix B — Scope declaration

This document was produced under:

- Read-only inspection (Phase A).
- One permitted repository mutation: this document (v1.2 correction pass).
- Source inspected only to confirm citations (`api/main.py:2388`,
  `weaver/enterprise_orchestration.py:448-488`); no source was modified.
- No source, schema, database, migration, test, workflow, permission,
  credential, or deployment change.
- No commit, push, PR, merge, or deployment.

**Implementation is not authorized by this document.**
