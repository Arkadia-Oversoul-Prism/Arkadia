# Arkadia Ecosystem Architecture 01

**Status:** Approved strategic direction; implementation boundary documented, implementation not authorised  
**Decision date:** 2026-12-22  
**Evidence baseline:** `main@f67b5d29823292a461de3c895e7dd1702fd5aa53`  
**Change class:** Documentation only. No runtime, schema, API, deployment, or product code changes.

## 1. Decision

Arkadia will evolve as a **platform-and-product family**:

- **Arkadia** is the parent platform and ecosystem.
- **Arkadia One** is the primary universal operating environment and the flagship surface through which people work with the platform.
- **Domain engines** provide specialised business capabilities.
- **Products** are independently understandable and deployable experiences for distinct customer groups and industries.
- Products reuse platform capabilities through explicit, versioned integration contracts. They do not become one monolithic application and do not gain implicit access to one another's data.

The governing formulation is:

> **One operating foundation. Multiple specialised products. Shared capabilities. Independent domain authority. Governed integration.**

This adopts the product-family shape (separate products) while retaining a common platform and shared infrastructure. It is not a decision to duplicate the core for every product.

## 2. Terminology and responsibility

### 2.1 Arkadia — the platform and ecosystem

Arkadia owns the platform-level contracts and shared services: canonical identity integration, platform context, universal work coordination where a stable contract exists, governed execution, evidence and cross-product integration policy.

Arkadia is not the owner of every business record created by every product.

### 2.2 Arkadia One — the universal operating environment

Arkadia One is the primary user-facing operating environment and orchestration surface. It composes canonical platform capabilities such as identity, workspace/project context, conversations, knowledge, files, bounded execution, evidence and human review.

The current repository explicitly describes `apps/arkadia-one` as a **surface, not a second backend**. It consumes canonical modules and APIs rather than creating its own identity, project database, mission store or authorization system. Therefore, "Arkadia One is the core" is a product-level description; the actual authorities remain in their owning backend/platform modules.

### 2.3 Domain engines

A domain engine owns the specialised concepts and rules that cannot safely be reduced to generic work primitives.

Examples:
- Media operations: services or shoots, production schedules, media lifecycle, publishing, rights and client review.
- Agriculture: livestock, batches, feed, health events, farm assets, yields and farm economics.
- Publishing: editorial workflows, manuscripts, editions and distribution.

Domain engines may compose universal platform references (for example, a project or person reference) but retain their domain schema and invariants.

### 2.4 Products

Products provide the user experience, terminology, packaging, configuration and customer journey for a defined market.

Initial product family (illustrative roadmap, not a statement that every product is integrated today):

| Product | Domain |
|---|---|
| Church Media OS | Church media departments |
| Creator OS | Independent creators and creator teams |
| Agency OS | Creative agencies and production houses |
| Corporate Media OS | Corporate communications and media teams |
| Rhema Farm OS | Agricultural and farm operations |
| Personal Writer | Writing and publishing |

Products can be separately deployed and evolved. A product may consume shared Arkadia capabilities without sharing its domain database with another product.

## 3. Logical architecture

```text
ARKADIA — PLATFORM / ECOSYSTEM
│
├── SHARED PLATFORM SERVICES
│   ├── Identity integration and canonical subject
│   ├── Workspace and project context (within current contract limits)
│   ├── Universal work coordination (only where canonical contracts exist)
│   ├── Governed execution and authorization boundaries
│   ├── Evidence, continuity and audit interfaces
│   └── Versioned product integration contracts
│
├── DOMAIN ENGINES
│   ├── Media operations
│   ├── Agricultural operations
│   ├── Publishing / writing
│   └── Future domain engines
│
└── PRODUCT EXPERIENCES
    ├── Church Media OS
    ├── Creator OS
    ├── Agency OS
    ├── Corporate Media OS
    ├── Rhema Farm OS
    └── Personal Writer
```

The diagram describes logical responsibility, not a required microservice topology. A shared capability may remain a module in the canonical Arkadia runtime until measured scale or isolation requirements justify a separate service. Do not introduce distributed infrastructure merely to make the diagram literal.

## 4. Universal operating vocabulary

The proposed universal vocabulary is:

- Workspace
- Project
- Production / Work
- Task
- Person
- Asset
- Resource
- Approval / Decision
- Event
- Deliverable

These are **conceptual anchors**, not a claim that the current repository contains one complete, generic entity model for every term. The evidence map in [ARKADIA-ONE-UNIVERSAL-CORE-MAP-01.md](ARKADIA-ONE-UNIVERSAL-CORE-MAP-01.md) distinguishes implemented primitives from partial representations and missing contracts.

Do not force unlike concepts into one table or lifecycle:
- A project activity event is not a WorkEvent.
- A WorkEvent is not provenance proof.
- A review decision is not an execution authorization.
- An Engineering Lab run is not a media production.
- A file is not automatically a governed media asset.
- An artifact is not automatically a delivered customer deliverable.

## 5. Integration boundary

### 5.1 Product boundary

Each product owns:
- its domain data model and migrations;
- its domain-specific business rules and lifecycle;
- product-level roles, memberships and authorization decisions;
- product-specific storage policies and retention;
- product UI and customer experience;
- product operational reporting.

A product may reference Arkadia identities and platform objects by stable identifiers. It must not treat another product's database as an integration API.

### 5.2 Arkadia platform boundary

Arkadia owns:
- canonical identity subject resolution and platform identity contracts;
- platform-level workspace/project context where the relevant contract is established;
- shared execution and governance primitives within their declared authority ceilings;
- platform evidence and continuity contracts;
- versioned APIs and compatibility policy for products consuming those capabilities.

A capability is not considered shared merely because a module exists. It is shared only when ownership, API contract, persistence authority, authorization semantics, lifecycle, failure behavior and compatibility policy are explicit and testable.

### 5.3 Identity and authorization

The canonical human identity may be shared across products. **Authorization is not implicitly shared.**

- A verified Arkadia identity establishes who the person is.
- Each product independently establishes whether that person belongs to the relevant product workspace/organisation and what they may do there, unless and until a separately approved platform membership contract replaces that model.
- Product roles do not automatically become Arkadia platform authority.
- Arkadia execution authority does not automatically grant business permissions inside a product.
- A product must never trust a client-supplied user, tenant, workspace, role or owner reference as authority.

Church Media OS currently demonstrates this separation: it verifies identity using the Arkadia Sovereign ID Firebase project, then resolves institution membership and role from its own PostgreSQL database. Its README describes it as a standalone product with no runtime dependency on another application.

### 5.4 Data and persistence

- No product receives direct database access to Arkadia or another product.
- No product imports another product's internal modules as its integration contract.
- Cross-product reads and writes occur only through explicit, authenticated, versioned APIs or an approved event interface.
- Domain records remain in their owning product store unless a specific data-ownership decision says otherwise.
- Shared references are identifiers, not permission grants.
- Avoid dual-writes. Any future cross-system event delivery must define delivery guarantees, idempotency, replay, ordering, failure recovery and source-of-truth ownership before implementation.
- Do not introduce a new global graph, generic memory store, event bus or universal record table simply to make products appear unified.

### 5.5 Execution, approval and evidence

Preserve the current Arkadia governance distinctions:

`capability → eligibility → authorization → execution → verification → publication`

No product integration may collapse these steps. Product workflow approval, platform execution authorization, human review, merge and deployment remain distinct acts.

Activity records, WorkEvents, execution telemetry, evidence and provenance remain semantically distinct. A product may publish or reference them through a defined adapter; it may not relabel one as another.

### 5.6 API integration shape

The target integration is a thin product adapter over versioned platform contracts:

```text
PRODUCT UI
   │
PRODUCT DOMAIN API ───── PRODUCT DOMAIN DATABASE / STORAGE
   │
   └── Product adapter
          │ authenticated, versioned contract
          ▼
      ARKADIA PLATFORM API
          │
          ├── Identity / subject
          ├── Workspace / project context
          ├── Work coordination (when contract-ready)
          ├── Governance / execution
          └── Evidence / continuity
```

The product adapter:
- obtains and forwards authenticated identity context using the approved token flow;
- requests only the platform capabilities the product needs;
- maps platform identifiers to product-owned records explicitly;
- handles unavailable, forbidden, stale and incompatible responses distinctly;
- does not bypass product authorization or platform authorization;
- does not reach into platform database tables.

The precise API paths, schemas, scopes and service-level guarantees are **not yet approved**. They must be derived from the current canonical endpoints and owners, not invented in a product implementation.

## 6. Workspace and organisation model: explicit unresolved boundary

The current SolSpire workspace implementation creates one canonical workspace per verified Firebase subject. Its `canonical_subject_ref` is unique. The current project manager persists projects with an `owner_uid`, and project sub-resources are scoped to a project.

This proves a personal, subject-bound workspace/project foundation. It does **not** yet prove a general multi-user organisation workspace with membership, invitations, role inheritance, cross-project sharing or delegated administration.

Do not silently reinterpret the current personal workspace as an organisation workspace. A future multi-member workspace contract must specify:
- workspace owner and lifecycle;
- personal versus organisation workspace types;
- memberships and invitation state;
- role and permission scope;
- project membership and inheritance;
- tenant isolation;
- transfer, suspension, deletion and recovery;
- cross-product identity mapping;
- migration of existing personal workspaces and projects.

Church Media OS's institution/membership model is useful evidence and a possible domain-specific precedent, not automatically the universal Arkadia membership schema.

## 7. Product onboarding and conformance

A product is an Arkadia-integrated product only when it has:
1. a named product owner and domain boundary;
2. a documented set of platform capabilities it consumes;
3. a versioned integration contract and adapter;
4. verified identity propagation;
5. explicit product authorization and tenant isolation;
6. defined source-of-truth and persistence ownership;
7. failure, retry and idempotency behavior;
8. evidence that cross-tenant and cross-product access is refused;
9. contract and integration tests;
10. an operational and data-retention policy.

A shared Firebase project or common visual language alone does not satisfy this bar.

## 8. Migration strategy

1. **Inventory and evidence:** map existing platform primitives and product-specific implementations. This is the current phase.
2. **Boundary specification:** approve the ownership matrix, workspace/org model, API seams and non-collapses.
3. **Contract design:** specify only the first necessary product integration contracts and conformance tests.
4. **Pilot one integration:** use Church Media OS as the first product-boundary proof, beginning with the already shared identity and separately governed institution membership.
5. **Cross-domain proof:** use Rhema Farm OS to test whether the platform contracts remain useful outside media without forcing agricultural domain data into the media model.
6. **Product-family expansion:** onboard Creator OS, Agency OS and other products incrementally.

No broad rewrite, shared-database migration or product consolidation is implied.

## 9. Non-goals and guardrails

- Do not turn Arkadia One into a monolithic application containing every industry's business logic.
- Do not require every product to use every universal capability.
- Do not make all products share one database or one authorization model.
- Do not treat current conceptual overlap as proof of an integration contract.
- Do not rename or migrate existing tables merely to match the proposed vocabulary.
- Do not destabilize working product deployments to achieve architectural uniformity.
- Do not split services prematurely; preserve the smallest deployable topology that respects ownership boundaries.
- No code, schema, API, credential, infrastructure or deployment changes are authorized by this architecture document.

## 10. Acceptance state

| Decision | State |
|---|---|
| Arkadia as parent platform and product ecosystem | **APPROVED DIRECTION** |
| Arkadia One as primary universal operating environment / flagship surface | **APPROVED DIRECTION** |
| Separate specialised products sharing platform services | **APPROVED DIRECTION** |
| Product-owned domain data and business authorization | **BOUNDARY ESTABLISHED** |
| Shared identity with independent product authorization | **CURRENTLY EVIDENCED** |
| General multi-member organisation workspace | **NOT YET ESTABLISHED** |
| Generic first-class contracts for all ten universal concepts | **NOT YET ESTABLISHED** |
| Versioned product API contracts and adapter standard | **DESIGN REQUIRED** |
| Code or production implementation | **NOT AUTHORIZED** |

## 11. Evidence sources

Evidence baseline is repository `main@f67b5d29823292a461de3c895e7dd1702fd5aa53`.

- [Arkadia One README](../../apps/arkadia-one/README.md) — explicitly identifies Arkadia One as a surface over canonical contracts, not a second backend.
- [Flagship workspace and capability inventory](../../apps/arkadia-one/docs/flagship-workspace.md) — implemented UI capabilities and known limitations.
- [Canonical project creation](../../apps/arkadia-one/docs/project-creation.md) — owner-derived project creation and separation from mission authorization.
- [SolSpire workspace manager](../../solspire/workspace_manager.py) — one workspace per verified subject.
- [SolSpire project manager](../../solspire/project_manager.py) and [project sub-resource store](../../solspire/project_store.py) — project and child persistence.
- [SolSpire experience architecture](./SOLSPIRE_EXPERIENCE_ARCHITECTURE_v1.md) — object ontology and explicit distinctions between project events, WorkEvents, files, tasks and evidence.
- [Engineering Lab models](../../lab/engineering_lab/models.py) and [contracts](../../lab/engineering_lab/contracts.py) — bounded sessions, runs, capabilities and authority non-collapses.
- [WorkEvent manager](../../solspire/workevent_manager.py) — continuity record contract.
- [Approval routes](../../api/approval_routes.py) — approval is separate from execution; pending approvals are currently in-memory.
- [Church Media OS README](https://github.com/Arkadia-Oversoul-Prism/church-media-os/blob/main/README.md) and [Prisma schema](https://github.com/Arkadia-Oversoul-Prism/church-media-os/blob/main/prisma/schema.prisma) — standalone product, shared Firebase identity, product-owned institution membership and domain data.

**This document records the target architecture and current boundary evidence. It does not assert that the target platform contracts are already implemented.**
