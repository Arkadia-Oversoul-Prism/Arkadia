# Arkadia Product Integration Contracts 02

**Status:** PROPOSED VERSIONED CONTRACT — HUMAN REVIEW REQUIRED  
**Evidence baseline:** `main@fa2432ac6198828015524e9bdf050730a8bf9210`  
**Companion:** [Arkadia Organisational Workspace Contract 01](./ARKADIA-ORGANISATIONAL-WORKSPACE-CONTRACT-01.md)  
**Frozen predecessor:** [ARK-PRODUCT-INTEGRATION-005 v2.2](../ARK-PRODUCT-INTEGRATION-005.md)  
**Implementation authority:** NONE  
**API / schema / credential / deployment mutation:** NONE

> This document defines a proposed product-to-platform contract. All `/api/platform/v1` routes below are proposed names and schemas, not existing endpoints. This document does not authorize their implementation.

## 1. Purpose and relationship to existing contracts

The Arkadia product family needs a stable way for separately deployed products to consume shared platform capabilities without sharing databases or inheriting each other's authority.

This document extends, but does not edit or supersede:
- `docs/ARK-PRODUCT-INTEGRATION-005.md` (frozen design contract v2.2);
- `docs/control-plane/ARK-PRODUCT-INTEGRATION-005-FREEZE-RECORD.md`;
- `docs/architecture/ARKADIA-ECOSYSTEM-ARCHITECTURE-01.md`.

Where this contract addresses identity, ownership, approval, evidence, execution or database authority, the frozen INTEGRATION-005 invariants continue to govern. This document adds the product-facing workspace and integration seam.

## 2. Integration principles

1. **One identity substrate, independent authorization.** A verified Firebase UID identifies the human. Every product still evaluates its own membership, role, entitlement and domain policy.
2. **No shared database.** Products do not read or write Arkadia or another product's database directly.
3. **No internal-module imports.** A product consumes a published API contract, not Arkadia's internal Python modules.
4. **No authority by reference.** Workspace, project, product-installation and subject IDs are identifiers, not grants.
5. **No ambient cross-product access.** Membership in one product or workspace does not authorize another product.
6. **Domain ownership stays local.** Media assets, farm records, client work, product tasks and business approvals remain in their owning domain unless an explicit future contract changes ownership.
7. **Synchronous API first.** No event bus is assumed. Asynchronous integration is deferred until an actual use case requires it and delivery guarantees are designed.
8. **Unknown is not success.** Missing, stale, unavailable, incompatible and forbidden states remain distinguishable.
9. **Version every contract.** Breaking changes require a new major version and an explicit migration window.
10. **Governed actions remain separate.** Product approval, platform execution authorization, verification, human acceptance, merge and deployment are distinct acts.

## 3. Logical components and owners

| Component | Owner | Contract responsibility |
|---|---|---|
| Identity provider | Firebase / Arkadia identity integration | Authenticate human subject; issue verifiable ID token |
| Arkadia platform API | Arkadia | Resolve platform subject, workspace memberships, product registry and platform references |
| Arkadia One | Arkadia | Primary operating environment; composes platform capabilities |
| Product adapter | Each product | Token forwarding, platform API client, mapping and error translation |
| Product API | Product | Product membership, roles, entitlements, domain authorization and business rules |
| Product database / storage | Product | Product-owned domain records and lifecycle |
| Product UI | Product | Domain experience; no client-side authority decisions |

## 4. Authentication contract

### 4.1 Human-delegated request

Proposed user-delegated API call:

```http
Authorization: Bearer <Firebase ID token>
Accept: application/json
X-Arkadia-Contract-Version: 1
X-Request-Id: <unique-request-id>
```

The platform verifies the token server-side using the configured Firebase Admin SDK and validates issuer, audience, expiry and signature according to the provider's verification contract. The authenticated subject is derived from the verified `uid`.

The caller must not supply authoritative values for:
- `subject_ref`, `uid`, `owner_uid`;
- workspace membership or role;
- product membership or role;
- tenant / organisation scope;
- authority, approval, provenance or execution claims.

If the caller includes these as selectors, the server must resolve them against authenticated server-side state and reject conflicts. They are never trusted as proof.

The existing Arkadia `api/auth.py` verifies Firebase ID tokens through Firebase Admin when configured. The exact production issuer / audience configuration and product-specific Firebase client configuration must be recorded and tested per deployment before conformance is claimed.

### 4.2 Product-to-platform calls

For the first integration slice, prefer a user-delegated call that forwards the user's short-lived Firebase ID token to the platform API. This preserves the user's identity and allows the platform to make a user-scoped decision.

Background jobs that have no human user context require a separate workload-identity contract with explicit product identity, scopes, key rotation, revocation and audit. **No service-account token format or machine credential is selected here.** A product must not place service credentials in browser code or impersonate a human.

### 4.3 Token and session handling

- Tokens are short-lived provider credentials; do not persist them in product records or logs.
- Product adapters must not log Authorization headers or token claims beyond approved non-sensitive diagnostics.
- Every request revalidates token expiry and issuer/audience.
- Membership and product authorization are checked server-side on every protected request or through a bounded, revocable cache with explicit invalidation guarantees.
- A stale browser selection or cached role never authorizes an operation.

## 5. Proposed API surface — v1

All routes in this section are **PROPOSED** and are not currently implemented. The route names are a design target; exact placement in the canonical API router is an engineering decision.

### 5.1 Identity introspection

#### `GET /api/platform/v1/me`

Returns the verified subject and non-authoritative profile claims.

Example:

```json
{
  "subject": {
    "subject_ref": "firebase:<verified-uid>",
    "provider": "firebase",
    "email": "person@example.com",
    "email_verified": true
  },
  "contract_version": "1"
}
```

The subject reference in the example is illustrative. The implementation must choose and freeze one canonical serialization; existing code currently uses the raw Firebase UID.

#### `GET /api/platform/v1/me/workspaces`

Returns only workspaces for which the verified subject has an active membership, plus the existing personal workspace reference if one exists.

Proposed response:

```json
{
  "items": [
    {
      "workspace_id": "opaque-id",
      "workspace_type": "PERSONAL",
      "display_name": "Personal workspace",
      "membership": {"status": "ACTIVE", "role": "OWNER"},
      "version": 1
    },
    {
      "workspace_id": "opaque-id",
      "workspace_type": "ORGANISATION",
      "display_name": "Example Organisation",
      "membership": {"status": "ACTIVE", "role": "MEMBER"},
      "version": 3
    }
  ],
  "next_cursor": null
}
```

The server must not return suspended or revoked memberships as usable entries. A separate administrative audit view may expose their status to authorized administrators.

### 5.2 Organisation workspace lifecycle

#### `POST /api/platform/v1/organisation-workspaces`

Creates an organisation workspace. The server derives the creator subject from the verified token and creates the initial OWNER membership in the same atomic unit.

Proposed request:

```json
{
  "display_name": "Example Organisation",
  "idempotency_key": "client-generated-unique-value"
}
```

Proposed response: `201 Created` with `workspace_id`, `workspace_type=ORGANISATION`, lifecycle and creator membership summary.

No client-supplied owner UID, role or subject is accepted.

#### `GET /api/platform/v1/organisation-workspaces/{workspace_id}`

Read-only workspace metadata. Returns 404 for a workspace the caller is not entitled to discover, unless a deliberately public organisation directory is separately approved.

#### `PATCH /api/platform/v1/organisation-workspaces/{workspace_id}`

Updates allowlisted descriptive settings only. Requires OWNER / ADMIN policy and an `If-Match` workspace version to prevent lost updates. It cannot change owner, lifecycle, membership or product authority.

#### `POST /api/platform/v1/organisation-workspaces/{workspace_id}/suspend`

Explicit administrative lifecycle command. Requires OWNER authority and reason. Suspended workspaces fail closed for normal product access. Recovery is a separate audited command.

### 5.3 Membership and invitation

#### `GET /api/platform/v1/organisation-workspaces/{workspace_id}/members`

Returns a paginated membership projection visible to authorized workspace administrators. Ordinary members receive only the minimum directory fields approved by privacy policy.

#### `POST /api/platform/v1/organisation-workspaces/{workspace_id}/invitations`

Creates an invitation. Proposed request:

```json
{
  "email": "invitee@example.com",
  "role": "MEMBER",
  "expires_in_seconds": 604800,
  "idempotency_key": "client-generated-unique-value"
}
```

The inviter is derived from authentication. The server normalises the email, validates role grant authority, stores only a hash of the single-use token, enforces expiry and records an audit event. Token delivery is performed by a separately configured notification service; the API must not expose a reusable raw token in logs or ordinary list responses.

#### `POST /api/platform/v1/invitations/{invitation_id}/accept`

Accepts an invitation for the authenticated subject. If email-bound, the provider-verified email must match the invitation. The transition is atomic and idempotent. The request body cannot set `subject_ref` or override the invited role.

#### `POST /api/platform/v1/organisation-workspaces/{workspace_id}/members/{membership_id}/suspend`

Suspends a membership. Requires OWNER / ADMIN policy; an ADMIN cannot suspend an OWNER. The last active OWNER cannot be suspended.

#### `POST /api/platform/v1/organisation-workspaces/{workspace_id}/members/{membership_id}/revoke`

Revokes membership. Product authorization must no longer treat the subject as an active organisation member. Product-specific data retention and ownership transfer remain product-owned and are not cascaded by this endpoint.

#### `POST /api/platform/v1/organisation-workspaces/{workspace_id}/ownership-transfer`

Requires current OWNER authority and explicit acceptance by the target active member. Transfer must be atomic, audited and concurrency-protected. No client-side role update is sufficient.

### 5.4 Product registry and installation

#### `GET /api/platform/v1/products`

Returns the platform's published product catalogue and supported integration contract versions. Catalogue visibility is not entitlement.

#### `GET /api/platform/v1/organisation-workspaces/{workspace_id}/product-installations`

Returns installations the caller may discover, including product ID, installation state and contract version. Does not expose product-domain records.

#### `POST /api/platform/v1/organisation-workspaces/{workspace_id}/product-installations`

Enables a product only when the workspace administrator is authorized and the product is registered / entitled. Creates platform installation metadata; product-specific tenant provisioning is a separate, explicitly coordinated product operation with its own idempotency and recovery protocol.

### 5.5 Product tenant mapping

A product may store a mapping between its own tenant / institution ID and an Arkadia workspace ID. The mapping is product-owned and must be created through an authenticated, explicit onboarding flow.

No automatic mapping by organisation name, email domain, slug, address, Firebase UID or matching timestamps is permitted.

For Church Media OS, the Calvary institution and the Kingdom Life demo institution remain separate product tenants. A future Arkadia workspace mapping must be explicit and must not merge their records or change existing membership authority.

### 5.6 Audit trail read surface — implemented, amendment pending ratification

Append-only audit records already carried actor, event, target and request id. Two read
operations were added so an operator can obtain the trail through the API instead of from the
store:

#### `GET /api/platform/v1/organisation-workspaces/{workspace_id}/audit`

Query: `limit` (1–200, default 50), `before_seq` (sequence cursor, not an offset),
`event_type` (exact match). Response: `workspace_id`, `contract_version`, `events[]`
(`seq`, `event_id`, `event_type`, `actor_subject_ref`, `target_ref`, `request_id`, `details`,
`created_at`, `prev_hash`, `entry_hash`), `next_before_seq` (null when exhausted) and
`unchained_events` (rows written before the chain existed).

#### `GET /api/platform/v1/organisation-workspaces/{workspace_id}/audit/verification`

Response: `status` (`INTACT` / `BROKEN` / `EMPTY`), `verified_entries`, `first_break`
(`seq`, `reason` ∈ `SEQUENCE_GAP`, `EVENT_MISSING`, `EVENT_FOREIGN_WORKSPACE`,
`LINK_MISMATCH`, `ENTRY_MISMATCH`) and `unchained_events`.

Rules this surface keeps:

1. **Administrative read.** Only an ACTIVE `OWNER` or `ADMIN` of an ACTIVE workspace may read
   the trail; a plain member receives `403`, and a non-member or suspended workspace is
   concealed with `404`, exactly as every other read path conceals it.
2. **Tamper evidence is written, not implied.** Every audit write appends a chain entry
   (`sha256` over the event fields plus its predecessor's digest) through the single
   `record_audit_event` path, so a writer cannot opt out. An edit, deletion, reordering or
   removed link is reported at the first affected sequence.
3. **Unknown is not zero.** Rows written before the chain existed are counted as
   `unchained_events`; they are never reported as a break, and their count is never presented
   as "no audit history".
4. **Tenant isolation.** A trail is scoped to one workspace id; a chain entry whose event row
   belongs to another workspace is a `BROKEN` verdict rather than a cross-tenant read.

Implementation authority for this amendment is **NONE / HUMAN REVIEW REQUIRED**, consistent
with §15: it records what was implemented and is not ratification of CONTRACT-02.

### 5.7 Audit chain verification rule — published, amendment pending ratification

§5.6 rule 2 says the chain digest is "`sha256` over the event fields plus its predecessor's
digest". That is enough for the store to check itself and not enough for a **product**: the
digest material was unspecified, so an adapter reading `GET .../audit` could only repeat the
platform's `INTACT` verdict about a store it cannot inspect. §12 asks an integrated product to
evidence provenance across the boundary, which requires a rule the product can apply.

The rule is published as `solspire/platform_audit_chain.py` (stdlib only: no database, no
FastAPI, no platform import) and is normative for any client that verifies a trail:

1. **Material.** `json.dumps(material, sort_keys=True, separators=(",", ":"))` over exactly
   `prev_hash`, `workspace_id`, `seq`, `event_id`, `actor`, `event`, `target`, `details`,
   `request_id`, `created_at`; digest is `sha256` hex of the UTF-8 bytes. The key set, the
   separators and the algorithm are pinned as `CHAIN_MATERIAL_KEYS`, `CHAIN_MATERIAL_VERSION = 1`
   and `CHAIN_ALGORITHM = "sha256"`. Any change to them is a new material version.
2. **Details are hashed as text.** A client must reproduce the writer's encoding, which is
   `json.dumps(details or {}, sort_keys=True)`; an already-encoded string is not re-serialised.
   `created_at` is hashed at full float precision.
3. **Direction.** The chain links each entry to its predecessor, while the trail is served
   newest first. Pages are therefore verified oldest first, each page anchored with the
   `head.entry_hash` of the page below it.
4. **A verdict is scoped.** `INTACT` is returned only for a page anchored to the chain's
   beginning or to a caller-supplied digest. A page that reaches neither is `PARTIAL`, and an
   entry whose stored `details` cannot be decoded is `PARTIAL` with reason `DETAILS_UNPARSABLE`
   rather than a fabricated break.
5. **The limit is part of the contract.** The chain is tamper *evident* against an edit,
   deletion, reordering or removed link within the range a client verifies. It is not tamper
   *proof* against an attacker who can rewrite the whole chain and whom the client has no
   independent reason to trust: only a `head` digest the client recorded earlier exposes that.
   A client that claims more than this is overstating what it checked.
6. **Conformance.** `tests/fixtures/audit_chain_vectors.json` carries pinned input/expected-digest
   vectors so a client in any language — including the TypeScript adapters — can prove it
   implements the same rule. The vectors are one chain, not independent rows.

Implementation authority for this amendment is **NONE / HUMAN REVIEW REQUIRED**, consistent
with §15: it records what was implemented and is not ratification of CONTRACT-02.

## 6. Common response and error contract

Successful responses use JSON and include a stable resource identifier and contract version. Error responses use a stable machine code and safe message:

```json
{
  "error": {
    "code": "WORKSPACE_MEMBERSHIP_REQUIRED",
    "message": "You do not have access to this workspace.",
    "request_id": "request-id"
  }
}
```

Proposed status semantics:

| HTTP | Meaning | Required behavior |
|---|---|---|
| 400 | Malformed request | No state change |
| 401 | Missing, invalid or expired identity token | No fallback identity |
| 403 | Authenticated but action not permitted | No state change |
| 404 | Resource absent or deliberately concealed | Do not leak cross-tenant existence |
| 409 | State conflict, duplicate transition or stale version | Return stable conflict code; caller re-reads |
| 422 | Valid JSON but invalid domain values | No state change |
| 429 | Rate limited | Retry only under documented policy |
| 503 | Platform capability unavailable | Explicit unavailable state; never synthesize empty success |

The implementation must distinguish `NOT_FOUND`, `FORBIDDEN`, `SUSPENDED`, `UNAVAILABLE` and `INCOMPATIBLE_VERSION` internally even when an external 404 intentionally conceals existence.

## 7. Versioning, idempotency and consistency

- Major version in the route: `/v1`.
- Minor compatible additions may add optional fields or new endpoints; clients must ignore unknown response fields.
- Breaking field meaning, authorization semantics, state transitions or error meaning requires `/v2`.
- Every mutating request accepts an idempotency key. The server binds it to authenticated subject, operation and canonical request digest; replay with a different digest returns 409.
- Resource updates use monotonically increasing versions and `If-Match` / equivalent compare-and-swap semantics.
- Invitation acceptance, membership transitions and owner transfer must be transactional.
- A successful response is returned only after the authoritative state is committed.
- If a response is lost after commit, a retry with the same idempotency key returns the original result.
- No dual writes across Arkadia and product databases are allowed without an explicit saga / outbox contract, idempotent consumers and reconciliation evidence.

## 8. Product adapter contract

Every integrated product implements a thin adapter with these responsibilities:

1. Obtain the authenticated user's canonical Firebase ID token through the approved identity client.
2. Forward the token to the Arkadia platform API over TLS; never send browser-supplied identity as authority.
3. Resolve the caller's organisation workspace membership and product installation.
4. Independently resolve product membership, product role, entitlement and domain permissions.
5. Map platform workspace IDs to product-owned tenant IDs through an explicit stored mapping.
6. Apply product-specific authorization to every domain read and mutation.
7. Translate platform failures without turning unavailable / forbidden into empty success.
8. Record product-side audit events for consequential product actions.
9. Handle revocation and suspension promptly; cache only with bounded TTL and invalidation guarantees.
10. Expose its consumed contract version and integration health for operator inspection.

A product is not Arkadia-integrated merely because it uses the same Firebase project, branding, UI components or deployment provider.

## 9. Cross-product authorization rule

For a request to product P and resource R, the product must establish all applicable predicates:

`valid human token`
AND `active workspace membership`
AND `active product installation / entitlement`
AND `active membership in P`
AND `P's role permits the action`
AND `P's resource policy permits R`

For a standalone / personal product workspace, an explicit product-specific personal-workspace rule may replace the organisation membership predicate. That exception must be documented by that product and cannot become an implicit cross-product grant.

A Church Media OS VIEWER role, for example, remains a Church Media OS role. It does not become an Arkadia One role or a role in Rhema Farm OS.

## 10. Event integration — deferred

No shared event bus is evidenced or required for the first integration.

If asynchronous product events are introduced later, the contract must define:
- event ID and schema version;
- producer identity and owning product;
- aggregate / workspace reference;
- event time and causal reference;
- delivery guarantee and ordering scope;
- deduplication and idempotent consumer behavior;
- retry, dead-letter and replay procedures;
- signature / authenticity and key rotation;
- retention and privacy rules.

A product event, Arkadia WorkEvent, Engineering Lab telemetry, evidence record and provenance record are distinct types. No type coercion is permitted.

## 11. First integration sequence

### Slice 0 — identity-only baseline (already present, limited)

Church Media OS uses the shared Firebase identity provider and resolves its own institution membership in its own PostgreSQL database. This is identity reuse, not a workspace API integration.

### Slice 1 — read-only workspace discovery (proposed first proof)

After the organisational workspace API exists and is verified:
- a Church Media OS product adapter authenticates the user with the existing token;
- it reads the user's eligible Arkadia workspace memberships;
- an authorised administrator explicitly links the Calvary institution to the intended Arkadia workspace;
- product authorization continues to resolve from Church Media OS's own membership table;
- no product domain data is migrated or shared;
- cross-tenant negative tests prove that Kingdom Life demo and Calvary records remain isolated.

This slice is read-only with respect to product domain records. The explicit tenant mapping is a controlled write and therefore requires a separate approval and audit.

### Slice 2 — installation discovery

Read product installation state and contract compatibility. No domain data access is granted by discovery.

### Slice 3 — selected shared capability

Only after Slice 1 is accepted, select one narrow capability (for example, workspace/project reference or user profile projection) with exact owner, scope, API schema and failure contract.

### Slice 4 — cross-domain proof

Use Rhema Farm OS to verify that the contract works for a non-media product without forcing farm entities into media or universal tables.

## 12. Conformance requirements

A product may claim `ARKADIA_INTEGRATED` only when evidence demonstrates:

| Gate | Evidence |
|---|---|
| Identity | Valid signature, issuer, audience, expiry; subject derived server-side |
| Workspace | Active membership required; cross-workspace IDOR denied |
| Product | Product installation and product membership independently enforced |
| Tenant mapping | Explicit, unique, auditable mapping; no heuristic linking |
| Data ownership | No direct cross-database reads or writes |
| Authorization | Negative tests for role, tenant, product and resource boundaries |
| Revocation | Suspension / revocation takes effect within documented bounds |
| Idempotency | Replay and concurrent mutation tests |
| Compatibility | Version negotiation and unsupported-version behavior |
| Failure | 401/403/404/409/422/429/503 semantics verified |
| Audit | Actor, action, resource, decision, timestamp and request correlation |
| Operations | Health, timeout, retry, recovery and data-retention policy |

## 13. Unresolved engineering choices

These must be resolved with repository evidence and explicit decisions before implementation:
1. Canonical storage owner for organisation workspaces and memberships (extend SolSpire platform store or another existing canonical store; do not create a second competing authority).
2. Exact canonical subject serialization: raw Firebase UID versus namespaced subject reference. Existing code uses raw UID; no format change is authorized.
3. Product installation registry owner and entitlement source.
4. Whether product membership stays entirely product-owned for the first release (recommended).
5. Platform API deployment origin and service-to-service identity for background jobs.
6. Invitation delivery provider and verified-email policy.
7. Membership cache TTL and revocation propagation guarantee.
8. Organisation workspace slug / naming uniqueness and privacy rules.
9. Whether workspace projects are platform-owned references or product-owned projects linked by mapping.
10. Data retention, export, erasure and account-deletion behavior.

## 14. Explicit non-goals

- No new database or service is selected by this document.
- No direct shared database or shared product membership table.
- No migration of Calvary, Kingdom Life demo or Rhema Farm records.
- No change to Firebase project, service account, token audience or credentials.
- No automatic organisation creation from an email domain.
- No implicit product installation or product role grant.
- No event bus, global data lake or universal asset table.
- No product code, API route, schema, test, infrastructure or deployment implementation.

## 15. Approval gates

Before any implementation PR is opened:
1. Review and approve the organisational workspace semantics.
2. Resolve the ten engineering choices in §13.
3. Approve the proposed v1 route surface and error semantics.
4. Select one bounded first integration slice.
5. Produce a migration and rollback plan for existing personal workspaces.
6. Produce product-specific tenant mapping and revocation tests.
7. Issue explicit authorization for the exact implementation scope.

**Resolution:** proposed workspace and product integration contracts are documented. All routes and organisational membership mechanisms remain unimplemented and unauthorized.
