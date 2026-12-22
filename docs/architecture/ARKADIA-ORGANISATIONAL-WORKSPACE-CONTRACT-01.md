# Arkadia Organisational Workspace Contract 01

**Status:** PROPOSED DESIGN CONTRACT — HUMAN REVIEW REQUIRED  
**Evidence baseline:** `main@fa2432ac6198828015524e9bdf050730a8bf9210`  
**Companion architecture:** [Arkadia Ecosystem Architecture 01](./ARKADIA-ECOSYSTEM-ARCHITECTURE-01.md)  
**Companion evidence map:** [Arkadia One Universal Core Map 01](./ARKADIA-ONE-UNIVERSAL-CORE-MAP-01.md)  
**Existing frozen contract:** [ARK-PRODUCT-INTEGRATION-005 v2.2](../ARK-PRODUCT-INTEGRATION-005.md) and [its freeze record](../control-plane/ARK-PRODUCT-INTEGRATION-005-FREEZE-RECORD.md)  
**Implementation authority:** NONE  
**Schema / migration authority:** NONE  
**Runtime / credential / deployment mutation:** NONE

> This document proposes the organisational workspace contract. It does not provision an organisation, create memberships, change the existing personal workspace, authorize a migration, or authorize implementation.

## 1. Purpose

Define the missing multi-user organisational boundary while preserving the existing canonical personal workspace and the product-owned authorization model.

The target must support:
- one human identity participating in multiple organisations;
- an individual retaining a personal workspace;
- an organisation owning a workspace independently of any one member's personal workspace;
- products being enabled within an organisation without sharing their domain databases;
- product-specific roles and permissions remaining independently authoritative;
- safe invitation, membership, suspension, transfer and offboarding;
- existing personal projects and product tenants remaining intact.

## 2. Repository evidence — current state

The following are **EXISTING** at the evidence baseline:

1. `solspire/workspace_manager.py` defines `workspaces` with `id`, `workspace_type`, `canonical_subject_ref` (NOT NULL, UNIQUE), `display_name`, `lifecycle` and timestamps.
2. `WorkspaceManager.get_or_create(subject_uid)` resolves or creates one `canonical_solspire` workspace for the verified Firebase UID.
3. `GET /solspire/workspace` in `solspire/console_router.py` invokes `get_or_create`. Therefore the current GET can create a workspace on first access; it is not a pure read.
4. `projects` has a nullable `owner_uid`; project creation derives it from `require_auth`. `GET /solspire/projects` filters by that owner, and `require_project_owner` conceals missing, unowned and cross-owner projects as 404.
5. Arkadia One consumes canonical workspace and project routes. Its project selection is context, not authority.
6. The frozen ARK-PRODUCT-INTEGRATION-005 §3.1 records the same one-subject workspace constraint and nullable project owner. §4.2 prescribes subject → workspace → owner-scoped project resolution.
7. Church Media OS is a separate product with its own institution, membership, role and domain records. It shares Firebase identity but its product membership remains locally authoritative.

**Conclusion:** current code proves a personal, subject-bound workspace and owner-bound projects. It does not prove an organisation workspace, membership service, invitation flow, shared project access or product-installation contract.

## 3. Canonical concepts

### 3.1 Subject

A `Subject` is the stable human identity established by the canonical authentication provider. At the current integration baseline, the Firebase UID is the subject reference.

- The subject identifies a human principal; it is not a role or permission.
- A client-supplied UID, email, role, owner or tenant value is never authoritative.
- Email is a mutable contact / invitation attribute, not a primary identity key.
- Provider issuer and audience must be validated at the authentication boundary.
- Arkadia must not create a parallel identity namespace for each product.

### 3.2 Personal workspace

A personal workspace is the existing subject-bound workspace:
- one canonical personal workspace per Firebase UID;
- private to that subject by default;
- projects remain owner-bound unless explicitly transferred or shared under a separately approved contract;
- its existence grants no execution, governance or product-domain authority.

The current `canonical_solspire` record is treated as the legacy personal-workspace representation for compatibility. It must not be silently reinterpreted as an organisation.

### 3.3 Organisation

An organisation is a durable collaboration and administrative boundary. It is not a human identity and does not authenticate.

An organisation may have one or more workspaces over time, but the initial product-family contract proposes one primary organisation workspace per organisation. Multi-workspace hierarchies are deferred until a real use case requires them.

### 3.4 Organisation workspace

An organisation workspace is a container with its own stable identifier and lifecycle, independent of any one person's UID.

It may host:
- members and workspace-level roles;
- product installations;
- references to platform projects;
- product-specific workspaces / tenant mappings;
- organisation settings and policy references.

It does not own all product domain data. It does not grant access to every product installed in it.

### 3.5 Membership

A membership links a subject to an organisation workspace. It is a separate record, not a field embedded in the workspace and not inferred from project ownership.

Proposed states:
`INVITED → ACTIVE → SUSPENDED → ACTIVE`, with terminal `REVOKED` / `LEFT` states.

A membership must include:
- membership ID;
- workspace ID;
- canonical subject reference once accepted;
- status;
- workspace role assignment;
- inviter / creator reference where applicable;
- created, accepted, updated and revoked timestamps;
- version for concurrency control.

Uniqueness: one non-revoked membership per `(workspace_id, subject_ref)`. Invitation email is not a substitute for accepted subject binding.

### 3.6 Product installation

A product installation represents that a product is enabled or configured for an organisation workspace.

It is not a product membership and does not grant every organisation member access to the product.

Proposed identity: `(workspace_id, product_id)`.

Proposed states: `PENDING_SETUP`, `ACTIVE`, `SUSPENDED`, `DISABLED`.

Platform-owned installation metadata may include product ID, contract version, status, activation time and non-sensitive configuration references. Product domain settings and customer records remain product-owned.

### 3.7 Product membership

Product membership is the product's own decision that a subject may use that product within the relevant organisation / tenant.

It remains owned by the product domain unless a future, separately approved platform contract explicitly changes that ownership.

An active organisation membership is a prerequisite for organisation-scoped product access, not a sufficient grant. A product must also evaluate its own membership, role, entitlement and domain policy.

## 4. Workspace and membership relationship

Proposed logical model (not a database schema mandate):

```text
SUBJECT (Firebase UID)
   ├── PERSONAL WORKSPACE (one canonical)
   │      └── personal projects
   │
   └── ORGANISATION MEMBERSHIPS (0..N)
          └── ORGANISATION WORKSPACE
                 ├── WORKSPACE MEMBERSHIPS
                 ├── PRODUCT INSTALLATIONS
                 │      ├── Church Media OS tenant mapping
                 │      ├── Creator OS workspace mapping
                 │      └── Agency OS tenant mapping
                 └── PLATFORM PROJECT REFERENCES

PRODUCT INSTALLATION
   └── PRODUCT-OWNED MEMBERSHIPS / ROLES / DOMAIN DATA
```

A subject may have a personal workspace and memberships in many organisation workspaces. No global "current organisation" may be treated as authority.

## 5. Initial workspace role semantics

The initial platform role set is deliberately small:

| Role | Workspace-level authority | Explicit non-authority |
|---|---|---|
| `OWNER` | Manage workspace lifecycle, appoint/remove workspace admins, manage invitations, initiate ownership transfer | Does not automatically become a product administrator, billing owner, or Arkadia platform sovereign |
| `ADMIN` | Manage ordinary workspace membership and workspace settings within delegated limits | Cannot transfer ownership or grant platform execution/governance authority |
| `MEMBER` | Participate in the workspace and discover enabled products | No membership or role in a product is implied |
| `GUEST` | Access only explicitly shared workspace resources permitted by policy | No general project, product, or organisation-wide access |

Role names are not the authorization system. Server-side policy must resolve the requested action, resource, workspace membership, product membership and relevant scope.

Requirements:
- at least one active OWNER must remain;
- ownership transfer requires explicit acceptance by the new owner and an auditable transfer event;
- a member cannot grant themselves a role;
- workspace roles cannot grant `Govern`, execution, merge, deployment or other Arkadia platform authority;
- product roles are evaluated by the product and do not flow back into platform authority;
- no wildcard or implicit cross-product role inheritance.

## 6. Project scope and access calculation

The target model introduces a workspace reference for organisation-owned platform projects. It must not change the meaning of existing personal projects.

Proposed access decision for an organisation product resource:

`authenticated subject`
AND `active organisation membership`
AND `active product installation / entitlement`
AND `active product membership`
AND `product role permits action`
AND `resource / project policy permits action`

Every predicate is required where applicable. Missing or unknown state is a refusal, not a success-shaped empty result.

Project-level restrictions may narrow workspace access. They may not silently widen access beyond the organisation and product boundaries. Products may keep their own project model where their domain requires it; a platform project reference is an optional integration reference, not a replacement for product-domain ownership.

## 7. Invitation and membership lifecycle

### 7.1 Invitation creation

An authorised OWNER / ADMIN may invite a person. The server:
- derives the inviter from the verified token;
- validates inviter membership and invitation authority;
- normalises the intended email address;
- creates a single-use invitation with expiry and intended role;
- stores only a hash of the opaque acceptance secret;
- records inviter, workspace, intended email, expiry and state;
- sends no authority-bearing data to the browser beyond the invitation workflow response.

Invitation email delivery is a separate integration. No email provider or delivery mechanism is selected here.

### 7.2 Invitation acceptance

Acceptance requires:
- a valid, unexpired, unused invitation;
- an authenticated Firebase subject;
- if the invitation is email-bound, an exact match against the provider-verified email and an appropriate verified-email claim;
- a single atomic transition from invited to accepted / active;
- unique membership enforcement and idempotent retry behavior.

A request body cannot nominate the accepting subject. The server derives it from the verified token.

### 7.3 Suspension, removal and leaving

- Suspension blocks ordinary product entry and workspace mutations; emergency recovery access is a separately controlled operator path.
- Revocation / leaving invalidates future membership checks.
- Existing product records are retained according to the product's retention policy; removing a member does not delete authored work or transfer ownership implicitly.
- A member's departure cannot leave an organisation without an active OWNER.
- Product membership and product-side sessions / tokens must be revoked or revalidated when platform membership is suspended or revoked.

### 7.4 Deletion and recovery

Organisation deletion is not a normal member action. It requires an explicit owner-confirmed process, product-by-product data disposition, retention checks, export / recovery handling and evidence. No cascading deletion across product databases is implied.

## 8. API behavior required by this contract

The proposed platform API is defined in [Arkadia Product Integration Contracts 02](./ARKADIA-PRODUCT-INTEGRATION-CONTRACTS-02.md). This document does not claim that these routes exist.

A key correction to the current API shape: the existing `GET /solspire/workspace` has create-on-read behavior. A future versioned workspace API must use:
- GET for read only;
- POST for creation / provisioning;
- explicit command endpoints for invitations, membership transitions and ownership transfer.

The legacy endpoint must remain compatible until a separately approved migration plan and client cutover exist.

## 9. Migration and compatibility constraints

No migration is authorized. When separately approved, the migration design must:

1. Preserve every existing personal workspace ID and subject binding.
2. Preserve existing project IDs, files, tasks, conversations, memory, repositories and event references.
3. Never auto-adopt legacy projects with NULL `owner_uid`.
4. Never move a personal project into an organisation because names, email domains or metadata appear related.
5. Add explicit `workspace_id` / membership relations only after a source-of-truth and backfill strategy is approved.
6. Treat old personal projects as personal unless the authenticated owner explicitly initiates an audited transfer.
7. Provide preflight counts, orphan detection, duplicate detection, deterministic backfill, rollback / forward-repair plan and post-migration isolation tests.
8. Keep product tenant membership authoritative in each product until an explicit product migration and contract conformance are accepted.
9. Avoid dual-write periods without an explicit consistency protocol and reconciliation evidence.
10. Preserve the current Arkadia One personal workspace experience during rollout.

## 10. Security and adversarial requirements

The design must pass, at minimum:
- subject spoofing (body UID differs from verified token);
- cross-workspace IDOR;
- cross-product access using a valid organisation membership but no product membership;
- product access after workspace membership suspension;
- invitation replay, expiry, email mismatch and concurrent acceptance;
- duplicate membership creation under race;
- self-promotion and unauthorized role grant;
- last-owner removal and owner-transfer race;
- personal project visibility from an organisation member;
- legacy NULL-owner project access;
- workspace/project selection mistaken for authority;
- product token reuse against a different product audience;
- deleted / suspended workspace stale-session access.

No test is claimed to exist or pass as a result of this document.

## 11. Decisions required before implementation

| Decision | Proposed default | State |
|---|---|---|
| Personal workspace remains one per subject | Preserve existing model | Recommended; founder confirmation required |
| Organisation workspace independent of a person | Separate workspace ID + membership records | Proposed |
| One primary workspace per organisation initially | Yes; defer hierarchy | Proposed |
| Workspace role set | OWNER / ADMIN / MEMBER / GUEST | Proposed |
| Product access | Require separate product installation and product membership | Recommended |
| Product domain data | Remains product-owned | Fixed ecosystem boundary |
| Product memberships | Remain product-owned for first integration | Recommended |
| Invite binding | Verified Firebase identity; email-bound when supplied | Proposed |
| Workspace API GET semantics | Read-only; create via POST | Required for new version |
| Existing personal projects | Preserve; explicit transfer only | Required |
| Legacy ownerless projects | Quarantine / no implicit adoption | Existing integration rule |

## 12. Acceptance gates

Before implementation can be proposed for approval:
1. Human approval of workspace semantics and role meanings.
2. A precise data ownership and cardinality model.
3. A route-by-route current API inventory and versioned contract.
4. Threat model and adversarial test matrix.
5. Existing personal workspace and project inventory with read-only counts.
6. Deterministic migration / rollback design.
7. Product adapter and tenant-mapping design.
8. Explicit first-slice scope and implementation authorization.

**Resolution:** the organisational workspace design is specified for review. No workspace or membership service is implemented or authorized by this document.
