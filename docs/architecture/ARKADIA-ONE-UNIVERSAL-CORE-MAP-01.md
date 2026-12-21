# Arkadia One — Universal Core Capability Map 01

**Status:** Read-only repository assessment  
**Evidence baseline:** Arkadia `main@f67b5d29823292a461de3c895e7dd1702fd5aa53`  
**Compared product:** Church Media OS `main@a0cc17cc199f0acc29a5c5c49c2a554d1a3dc1ef`  
**Change class:** Documentation only; no application or infrastructure changes.

## 1. Executive finding

The user's architectural observation is directionally correct: Arkadia already contains a substantial set of operating primitives that overlap with the proposed universal core.

The evidence does, however, require one important precision:

> **The capabilities exist across Arkadia's canonical platform substrate, but they do not all exist as one complete, generic, product-ready entity model inside the Arkadia One frontend.**

The Arkadia One README explicitly describes `apps/arkadia-one` as a surface over canonical backend contracts. The UI composes identity, workspace/project context, conversations, files, knowledge, Engineering Lab, missions, artifacts, activity and evidence. The underlying concepts are implemented across SolSpire, Knowledge OS, Engineering Lab, Weaver, kernel and API modules.

The distinction is between:
- a capability or related record existing somewhere in the platform;
- a canonical, reusable domain contract existing with clear ownership;
- a product-facing API being stable and authorized for other products to consume.

Those are not interchangeable.

## 2. Evidence labels

| Label | Meaning |
|---|---|
| **EXISTS** | A persisted or executable implementation is directly identifiable in the inspected code. |
| **CONNECTED** | The capability has an identifiable API/UI path and linked records. |
| **PARTIAL** | A related primitive exists, but it does not satisfy the full generic concept. |
| **FRAGMENTED** | Related implementations exist in multiple subsystems with different owners or semantics. |
| **MISSING** | No sufficient first-class implementation was established in this assessment. |
| **NOT VERIFIED** | Evidence inspected is insufficient to make a reliable claim. |

## 3. Universal-core capability matrix

| Proposed concept | Actual Arkadia evidence | State | What is genuinely reusable | Gap before product-family use |
|---|---|---|---|---|
| **Workspace** | `solspire/workspace_manager.py`: canonical workspace keyed uniquely by verified Firebase subject; Arkadia One reads canonical workspace binding. | **EXISTS / LIMITED** | Subject-bound personal workspace and workspace reference. | One workspace per subject is not a multi-user organisation workspace. No evidenced general membership/invitation/role model at platform workspace level. |
| **Project** | `solspire/project_manager.py`, `project_store.py`; `GET/POST /solspire/projects`; Arkadia One project selection/creation. Projects are owner-scoped and have files, tasks, repositories, memory, conversations and events. | **EXISTS / CONNECTED** | Canonical project identity, owner-scoped persistence, project sub-resource model and API. | Ownership and sharing are narrower than a general organisation/project membership contract. Product-specific project semantics and lifecycle still need explicit mapping. |
| **Production / Work** | Engineering Lab sessions/runs; Weaver execution; kernel jobs; SolSpire workload record. `CanonicalWorkload` contains participant/deliverable/artifact/evidence/approval references but current factory is specifically `create_canonical_barnabas`. | **FRAGMENTED / PARTIAL** | Governed execution lifecycle, bounded runs, workload vocabulary and references. | No single generic production object or media-production schedule was established. Lab run, kernel job, workload and a product's production are different domain objects. |
| **Task** | `project_tasks` in `solspire/project_store.py`; project task API and UI; Lab run subtasks and kernel jobs. | **EXISTS / FRAGMENTED** | Project-scoped task persistence and task coordination; execution subtasks. | Project task's `assigned_to` is a string, not a canonical person/membership relation. Lab subtasks and kernel jobs are not interchangeable with business tasks. |
| **Person** | Firebase identity; `api/auth.py` profile construction; `/api/me`; Arkadia One AuthContext. Lab sessions bind `subject_ref`; workload has participant refs. | **PARTIAL** | Canonical authenticated subject and user profile. | No general platform people directory, team membership, invitation, skills, availability or organisation-scoped membership contract was established. |
| **Asset** | Project files in `project_files`; typed Solariun artifacts parsed from conversations; Lab artifacts and evidence; Knowledge OS records. | **PARTIAL / FRAGMENTED** | File persistence, project association, generated artifacts, evidence references and knowledge ingestion. | A file/artifact/evidence record is not a generic asset model. No unified asset metadata, version chain, rights/licensing, retention, renditions or media lifecycle contract was established. |
| **Resource** | Project repository links; governed integration registry; isolated execution worker health and runtime capabilities; product-specific equipment is in Church Media OS. | **PARTIAL** | Repository and integration references; runtime capability/health observation. | No generic bookable/allocatable resource model for equipment, facilities, people, locations or capacity was established in Arkadia One. Church equipment remains product-owned. |
| **Approval / Decision** | `api/approval_routes.py`; Lab evidence review; Weaver authorization and release-review modules; canonical workload carries approval/decision references. | **FRAGMENTED** | Human decision records, explicit authorization boundaries, evidence review and role-gated approval patterns. | Multiple mechanisms have distinct authority and persistence semantics. The API approval queue is in-memory. No single general-purpose product approval workflow contract exists. Do not collapse review, business approval and execution authorization. |
| **Event** | `project_events` and `log_event`; SolSpire WorkEvents; Lab AgentEvents; Weaver OperationalEvents; Knowledge timeline. | **FRAGMENTED** | Project activity and a more structured continuity/event spine. | These event types intentionally have different semantics. Project activity is not provenance; Lab telemetry is not WorkEvent; WorkEvent is not proof of provenance. No universal product event contract is established. |
| **Deliverable** | Typed artifacts; Lab artifact/evidence refs; `CanonicalWorkload.deliverable_refs`; workload schema. | **PARTIAL** | Artifact generation, evidence binding and reference fields for deliverables. | No standalone generic deliverable entity with owner, destination, due date, version, acceptance, delivery state and recipient contract was established. |

## 4. What Arkadia One actually exposes today

The current Arkadia One flagship inventory records these capabilities as implemented:

- Arkana conversation, history, search and project binding;
- streaming, stop, retry and source inspection;
- typed artifacts (code, diff, table, chart, diagram, timeline, decision, brief, document);
- project files (upload, list, search, preview, delete and ingestion status);
- Knowledge OS status, search and graph;
- Engineering Lab repository observation and sessions;
- governed integrations registry;
- missions with explicit authorization, bounded `READ` / `LIST` / `GIT_STATUS` execution, evidence and human review;
- activity and evidence;
- contextual project inspector.

The same inventory explicitly records limitations: no conversation attachments contract, no Arkadia One voice/read-aloud surface, no artifact version history and no message edit/delete/regenerate contract. Browser harness evidence is not equivalent to authenticated production acceptance.

This is a strong operating environment. It is not evidence that every proposed universal-core entity is already a general-purpose business object.

## 5. The most important existing boundary: personal workspace vs organisation workspace

The current `WorkspaceManager` schema has:
- `id`;
- `workspace_type`;
- `canonical_subject_ref` (unique);
- `display_name`;
- `lifecycle`;
- timestamps.

Its `get_or_create` method creates or retrieves a `canonical_solspire` workspace for one verified subject.

The project model has an `owner_uid`. The project sub-resource store associates files, repositories, tasks, memory, conversations and events with a project.

This is a valid personal workspace/project model. It is not yet evidence of:
- multiple people belonging to one platform workspace;
- an organisation owning a workspace independently of one user;
- invitations and membership lifecycle;
- workspace roles and delegated administration;
- project-level membership or role inheritance;
- organisation-level tenant isolation across products.

This is a foundational gap to resolve before Arkadia One can be treated as a universal multi-organisation workspace authority.

## 6. Existing product integration evidence: Church Media OS

Church Media OS is an independently deployed Next.js/Prisma/PostgreSQL application. Its README states that it is a standalone product with its own database and no runtime dependency on another application.

It uses the Arkadia Sovereign ID Firebase project for authentication, verifies the identity server-side, then resolves institution membership and role from its own PostgreSQL database.

Its domain schema includes:
- Institution, User, Role, Membership, Department;
- Service and ServiceNote;
- ProductionTask and TaskNote;
- Equipment, EquipmentCustody, MaintenanceRecord;
- VolunteerProfile, ServiceAssignment and TrainingRecord;
- MediaAsset and MediaVersion;
- ArchiveRecord, Incident and ActivityEvent.

This provides an important live architectural precedent:
- shared identity provider;
- independent product database;
- independent institution membership and authorization;
- specialised media operations and domain lifecycle.

It does **not** yet consume Arkadia One workspace/project/task APIs as a runtime integration. The shared Firebase project is identity reuse, not proof of a general platform integration contract.

## 7. Proposed ownership boundary

| Concern | Canonical owner (target) | Product responsibility |
|---|---|---|
| Human identity / subject | Arkadia identity integration | Verify token; map subject to product account context |
| Personal workspace and platform project refs | Arkadia platform, within current contract limits | Use references; do not infer product membership from them |
| Organisation workspace and membership | **Unresolved platform contract** | Product memberships remain authoritative until a replacement contract is approved |
| Domain projects / productions | Product domain engine where domain-specific | Link to platform project only through an explicit mapping |
| Generic coordination tasks | Arkadia only after canonical task contract is specified | Product-specific task types and rules remain domain-owned |
| People, teams, skills and availability | **Unresolved** | Product rosters remain product-owned |
| Media assets and other domain assets | Product domain engine | Own asset lifecycle, rights, storage and retention |
| Physical / bookable resources | Product domain engine unless a universal resource contract is proven | Own allocation, custody, maintenance and availability |
| Business approvals | Product domain engine | Own approval roles and workflow |
| Platform execution authorization | Arkadia governance | Product cannot self-grant platform execution authority |
| Product activity | Product domain engine | Own business audit/activity records |
| Arkadia WorkEvents / execution evidence | Arkadia platform | Product references them only through explicit contract |
| Deliverables | Product domain engine until a universal contract is approved | Own recipient, acceptance and delivery lifecycle |

## 8. Integration boundary to establish before implementation

### Product-owned
- domain database and migrations;
- domain workflows and state machines;
- domain roles, memberships and authorizations;
- product assets and resource lifecycle;
- product audit/activity and reporting;
- product UI and deployment.

### Arkadia-owned
- canonical identity subject and token verification contract;
- platform workspace/project context (current personal scope only);
- governed execution and authorization;
- platform evidence and continuity records;
- versioned APIs and product conformance policy.

### Contract rules
1. Product code does not query Arkadia tables directly.
2. Product code does not import Arkadia internal Python modules as a runtime integration.
3. Identity is shared; product authorization remains local unless explicitly redesigned.
4. A platform reference is not a permission grant.
5. Product domain records remain product-owned.
6. Cross-system writes require explicit API authority, idempotency and audit semantics.
7. Events, WorkEvents, telemetry and provenance are not interchangeable.
8. Review, business approval, execution authorization, verification and publication remain distinct.
9. Unknown, unavailable and forbidden states must not be rendered as successful empty results.
10. Contract versions and conformance tests are required before another product depends on a capability.

## 9. Required evidence before any code work

| Gate | Evidence required |
|---|---|
| G1 — ownership | Signed-off ownership matrix for every universal concept |
| G2 — workspace | Explicit personal/org workspace and membership model, including migration implications |
| G3 — API seam | Existing route inventory plus proposed versioned request/response contracts and error semantics |
| G4 — identity | Token subject, audience, issuer, expiry and product mapping tests |
| G5 — authorization | Cross-product and cross-tenant negative tests; no authority inferred from identity or project selection |
| G6 — persistence | Source-of-truth and data-retention matrix; no direct cross-database access |
| G7 — events/evidence | Semantic mapping that preserves activity, WorkEvent, telemetry and provenance distinctions |
| G8 — compatibility | Contract versioning, idempotency, retry, timeout and deprecation rules |
| G9 — product proof | Church Media OS integration boundary verified; later, Rhema Farm OS provides a cross-domain test |
| G10 — approval | Human approval of the exact first integration slice and its migration/rollback plan |

No application, schema, API, credential, infrastructure or deployment changes should begin until these gates have evidence and the integration boundary is explicitly approved.

## 10. Evidence references

Arkadia baseline: `f67b5d29823292a461de3c895e7dd1702fd5aa53`.

- `apps/arkadia-one/README.md`
- `apps/arkadia-one/docs/flagship-workspace.md`
- `apps/arkadia-one/docs/project-creation.md`
- `solspire/workspace_manager.py`
- `solspire/project_manager.py`
- `solspire/project_store.py`
- `solspire/workload_manager.py`
- `solspire/workevent_manager.py`
- `lab/engineering_lab/models.py`
- `lab/engineering_lab/contracts.py`
- `api/approval_routes.py`
- `docs/architecture/SOLSPIRE_EXPERIENCE_ARCHITECTURE_v1.md`

Church Media OS baseline: `a0cc17cc199f0acc29a5c5c49c2a554d1a3dc1ef).

- `README.md`
- `prisma/schema.prisma`
- `src/lib/auth/policy.ts`
- `src/lib/domain/`

**Assessment conclusion:** Arkadia already has a strong foundation of reusable operating primitives. The next architectural task is not to invent another universal core. It is to formalise ownership and stable contracts around the primitives that already exist, while keeping product-specific data and authority independent.
