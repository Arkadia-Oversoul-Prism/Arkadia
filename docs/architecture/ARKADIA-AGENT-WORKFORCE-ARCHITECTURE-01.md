# ARKADIA AGENT WORKFORCE — ARCHITECTURE & IMPLEMENTATION SPECIFICATION

**Programme ID:** `AWI-01`  
**Status:** PROPOSED — engineering implementation requested; acceptance and commissioning remain OPEN  
**Owner:** Founder / Human Sovereign  
**Repository:** `Arkadia-Oversoul-Prism/Arkadia`  
**Implementation mode:** one controlled programme, one owned branch/PR, evidence-backed phase gates  
**Production authority:** NONE

## 1. Executive intent

Establish Arkadia's first governed AI workforce so that commercial operations no longer depend on ad-hoc founder activity. AI agents are role-bound workers; human staff are Agent Operators who supervise systems, handle exceptions, approve consequential actions and are accountable for outcomes.

The initial workforce target is **six agents total**: five commercial agents plus the existing OpenHands engineering agent. Weaver is the governance and orchestration control plane, not a seventh employee or an autonomous executive. Begin with one human Revenue Operations Agent Operator. Do not activate all agents merely because their records or runtime exist.

The first commercial proving ground is the complete prospect-to-payment evidence chain. Initial product/service focus should be paid Arkadia implementation pilots and Church Media OS where appropriate; do not assume any prospect, offer, pricing or customer commitment without a sourced record and human approval.

## 2. Constitutional and operational invariants

1. **Human sovereignty:** Founder retains reserved authority for strategy, scope, policy, pricing exceptions, contracts, spending, external commitments, production, deployment, acceptance and commissioning.
2. **CAN ≠ MAY ≠ DID:** capability, permission and verified execution are separate facts.
3. **No self-approval:** an agent cannot approve its own action, permission escalation, evidence or acceptance.
4. **Evidence-bound state:** planned, drafted, queued, attempted, succeeded, failed, approved, sent, delivered, accepted and commissioned are distinct states. Never infer a later state from an earlier one.
5. **Fail closed:** missing, stale, conflicting or unverifiable authority/data means stop and escalate.
6. **Least privilege:** each agent receives only the tools, records and actions needed for its role, scoped by workspace/project and environment.
7. **No production by construction:** implementation, green CI, merged code, registry entries or successful sandbox runs do not authorize production use.
8. **No external side effects without approval:** public publishing, sending outreach, sending proposals, booking commitments, changing prices, signing, spending, or modifying customer production data require the specified human authorization.
9. **Provenance:** record source, actor, time, target, action, approval, result and evidence for every material run.
10. **No parallel orchestration sprawl:** one workflow coordinator and one agent runtime; do not introduce overlapping frameworks without measured need.

## 3. Initial workforce and role contracts

| ID | Role | Objective and allowed work | Prohibited / approval-bound work |
|---|---|---|---|
| `AG-ENG-01` | Engineering Agent — existing OpenHands | Repository inspection, bounded implementation, tests, evidence, draft PRs, engineering reports under an explicit task contract | Merge, deployment, production activation, secrets, scope expansion, acceptance, or bypassing repository controls |
| `AG-INT-01` | Intelligence & Market Research | Research target organisations, market segments, public needs, competing offers, decision-maker roles and source-backed prospect qualification; produce evidence-linked briefs | Personal-data harvesting, sensitive profiling, fabricated contact details, unsolicited contact, unverified claims |
| `AG-MKT-01` | Marketing & Content | Draft positioning, campaign plans, content calendars, copy, creative briefs, case-study drafts and channel adaptations from approved source facts | Publishing, paid promotion, unapproved claims/testimonials, use of customer marks/assets without permission |
| `AG-GRO-01` | Growth & Distribution | Recommend channels, distribution schedules, partner/community opportunities, campaign experiments and performance analysis; prepare publish-ready packages | Publishing, paid spend, account access, mass messaging or campaign activation without approval |
| `AG-SAL-01` | Sales & Business Development | Maintain qualified pipeline, prepare personalised outreach drafts, follow-up suggestions, discovery briefs, meeting preparation and proposal drafts | Sending messages, making commitments, negotiating or changing prices, signing, accepting terms, promising delivery |
| `AG-CS-01` | Solutions & Customer Success | Convert approved customer needs into solution briefs, implementation plans, onboarding checklists, delivery evidence and feedback summaries | Accessing customer production systems or data without explicit project permission; changing scope, promising SLAs or accepting delivery |

Each role contract must include: purpose, accountable human/operator, inputs, output schema, tool manifest, data scope, allowed actions, denied actions, approval policy, schedule/event trigger, budget, timeout/retry policy, escalation path, success measures and acceptance evidence.

### Human operating model

- Initial human role: **Revenue Operations Agent Operator**.
- Operator supervises research, marketing, growth, sales and customer-success queues; checks evidence; resolves exceptions; prepares approval packets; and maintains CRM hygiene.
- Founder remains final authority for external commitments and reserved decisions.
- Future hiring is for Agent Operators by system/domain, not routine manual task duplication.
- Do not create fake employee identities or imply agents are legal persons, employees with independent authority, or accountable company officers.

## 4. Target architecture

### 4.1 Logical planes

**Governance/control plane — Arkadia + Weaver**
- Canonical agent registry, role contracts, authority policies, scoped capability manifests, approval routing, execution policy, audit/event references and status projection.
- Weaver validates whether a proposed action is permitted and routes it to the appropriate execution path.
- Weaver does not silently grant capabilities, approve its own decisions, or convert a workflow success into acceptance.

**Business workflow plane — n8n (proposed; verify before adoption)**
- Schedules, webhooks, event routing, CRM/email/calendar integrations, retries and human-approval handoffs.
- n8n is not the authority source. Every consequential action must consult Arkadia/Weaver policy and persist an auditable result.
- If n8n is not installed/configured or does not meet existing platform constraints, document the gap and propose the smallest compatible adapter; do not silently add a dependency.

**Agent runtime — Vercel AI SDK (proposed; verify existing implementation first)**
- TypeScript agent execution, tool calling, structured outputs, streaming and provider abstraction.
- Use LangGraph only for workflows that demonstrably require durable multi-step state, branching or resumability. Do not add it to every agent.
- Reuse the existing Arkadia intelligence/provider spine where appropriate; do not create a second general chat/intelligence stack.

**Canonical data and evidence — existing Arkadia persistence + Neon/Postgres where already established**
- Store agent definitions, versions, operator assignments, tasks, CRM entities, campaign records, approval requests, runs, tool invocations, evidence references, costs and outcomes.
- Inspect existing persistence, tenancy, identity and migrations before choosing a database or adding schema. Do not assume Neon is the canonical store merely because it exists in another product.
- No production customer data in development/test fixtures. Use synthetic fixtures.

**Engineering execution — OpenHands**
- Keep OpenHands in its existing engineering lane. It may inspect, implement, test, document and open/update draft PRs within the task contract.
- It must not merge, deploy, change production configuration, commission agents or grant production authority.

### 4.2 Explicit separation of responsibilities

| Concern | Owner |
|---|---|
| Authority, permissions, approval decisions, agent identity | Arkadia / Weaver |
| Schedule, event triggers, business process routing | n8n or verified existing workflow service |
| Model reasoning and tool execution | Agent runtime |
| Canonical records, state, audit references | Existing Arkadia persistence layer |
| Engineering repository work | OpenHands |
| Human approval and reserved decisions | Named Agent Operator / Founder |
| Production activation and commissioning | Founder-authorized process only |

Do not add Temporal at the start. Reconsider only if measured workflows need durable waits, timers, compensation or long-running execution guarantees that the selected workflow layer cannot provide.

## 5. Canonical domain model

Inspect existing contracts and reuse compatible entities before adding anything. The minimum conceptual records are:

- **AgentDefinition:** stable ID, name, department, role, version, purpose, status, owner, contract reference.
- **AgentInstance:** definition/version, environment, workspace/project scope, lifecycle state, activation authority reference.
- **Department:** stable ID, remit, operator, goals, escalation route.
- **AgentOperator:** human identity reference, assigned agents/departments, authority grants, availability/status.
- **CapabilityManifest:** named tool/action, read/write class, resource scope, environment, constraints, approval requirement, expiry/version.
- **WorkflowDefinition:** stable ID/version, trigger, steps, state transitions, timeout/retry/compensation and human checkpoints.
- **Task:** objective, requester, owner, input references, due/priority, state, expected output and acceptance criteria.
- **AgentRun:** run ID, agent/version, workflow/task, trigger, environment, start/end, status, model/provider, token/cost metrics, trace/evidence references.
- **ToolInvocation:** run, tool, arguments digest/redacted input, policy decision, approval reference, result/status and timestamps. Never persist secrets.
- **ApprovalRequest:** requester, action summary, target, risk, exact payload/digest, approver, decision, expiry and audit trail.
- **EvidenceArtifact:** source, URI/path, content hash where applicable, captured time, provenance, confidence and related run/task.
- **CommercialAccount / Prospect / Contact / Opportunity:** tenant/workspace-scoped CRM records with source provenance, qualification status, owner, next action and consent/communication constraints.
- **Campaign / ContentAsset / DistributionPlan:** approved claims/source facts, channel, draft/review/publish states, owner, performance evidence.
- **Proposal / Delivery / Outcome:** versioned offer, approvals, sent/delivered evidence, customer acceptance and payment evidence references.

Use explicit enums and schema validation. Unknown is not zero; missing values must remain missing rather than being fabricated. Include tenant/workspace/project ownership and access checks in every query and mutation.

## 6. Execution lifecycle and audit contract

Minimum run lifecycle:

`PROPOSED → POLICY_CHECKED → QUEUED → RUNNING → SUCCEEDED | FAILED | BLOCKED | CANCELLED`

Human approval is a separate linked state, not a shortcut to success:

`NOT_REQUIRED | PENDING | APPROVED | REJECTED | EXPIRED | REVOKED`

External action state must be separately recorded:

`NOT_PREPARED | DRAFTED | APPROVED_TO_SEND | SENT | DELIVERY_CONFIRMED | FAILED`

Required behaviour:
- Every run has an immutable run ID and agent-definition version.
- Policy check occurs before tool execution and again before any consequential side effect.
- Idempotency key and duplicate-send protection for external actions.
- Redact secrets and sensitive payloads from logs; store content references/digests where possible.
- Bounded retries with backoff; no retry of irreversible side effects without reconciliation.
- Cancellation and timeout are observable states.
- Record model/provider, token usage, estimated/actual cost when available, latency, tool outcomes and failure category.
- Human approval is bound to the exact action/payload/version; material payload changes invalidate approval.
- All agent and operator actions are attributable and auditable.
- If audit persistence fails, block consequential execution.

## 7. Permission matrix

| Action | Default policy |
|---|---|
| Public-source research and internal synthesis | Autonomous within policy and data scope |
| Draft copy, briefs, proposals, plans and outreach | Autonomous draft only |
| Read approved CRM/project records | Autonomous, scoped |
| Update non-consequential CRM fields | Conditional autonomy with audit and reversibility |
| Create campaign or schedule draft | Autonomous draft only |
| Publish content or activate campaign | Named human approval required |
| Send outreach, follow-ups, email or DM | Named human approval required initially; approval bound to exact content and recipient |
| Book meetings / create calendar commitments | Approval required unless an explicitly bounded calendar policy is later accepted |
| Change price, negotiate, sign, accept terms, promise delivery | Founder only |
| Spend money, purchase ads, issue refunds | Founder only |
| Access customer production systems/data | Explicit project-specific grant and customer/Founder approval |
| Deploy, merge, change secrets/configuration, commission agent | Existing governed engineering and Founder-authorized process only |
| Self-grant permissions or self-approve | Always denied |

## 8. Commercial operating system

### 8.1 Funnel

`DISCOVER → QUALIFY → ATTRACT → DISTRIBUTE → ENGAGE → DISCOVERY → PROPOSE → APPROVE → SEND → CLOSE → DELIVER → LEARN`

Every transition requires defined evidence. A prospect is not qualified merely because a model says so; a meeting is not booked until the calendar confirms it; a proposal is not sent until the send action is confirmed; revenue is not recorded until payment evidence is reconciled.

### 8.2 Agent handoffs

1. Intelligence creates a source-backed prospect and qualification brief.
2. Marketing drafts a relevant message/content asset using approved positioning and factual claims.
3. Growth recommends a channel and distribution plan; operator approves any activation.
4. Sales prepares outreach and discovery materials; operator/Founder approves exact external message.
5. Responses and meetings are recorded from connected sources or manually confirmed by the operator.
6. Sales prepares a proposal from an approved offer catalogue; Founder approves pricing and terms.
7. Solutions prepares delivery scope, milestones, onboarding and acceptance checklist.
8. Customer Success captures feedback, outcomes, renewals/referrals and evidence.

### 8.3 Initial measurable operating targets (planning targets only)

- 10 source-backed prospects researched per operating day.
- 5 personalised outreach drafts prepared per operating day.
- 5 due follow-up drafts prepared per operating day.
- 3 approved-content candidates per week.
- 2 qualified discovery meetings per week as a target, not a guaranteed outcome.
- Weekly pipeline, campaign, cost and conversion review.
- Track actuals and reasons for misses; never manufacture activity or results to meet targets.

## 9. Implementation programme and acceptance gates

Implementation is one programme with four separately adjudicated gates. A gate can remain BLOCKED/FAIL without preventing truthful reporting on the others. Do not mark the programme accepted because code exists.

### Gate G1 — Workforce Registry & Governance

**Objective:** canonical agent/department/operator definitions and enforceable capability/approval contracts.

Required:
- Inspect existing architecture and ADRs first; map existing identity, workspace, project, policy, persistence, workflow and audit components.
- Define six role records (five commercial + OpenHands), departments, operator assignment model, versions and lifecycle states.
- Define capability manifests and deny-by-default tool policy.
- Validate tenant/workspace/project scope and prevent cross-scope access.
- Provide registry read/write APIs or existing-surface integration, with schema validation and migration strategy.
- Record approval requirements and reserved human-only actions.
- Add registry integrity, invalid-state, duplicate-ID, version and authorization tests.

Acceptance evidence:
- Six role definitions validate against executable schemas.
- Negative tests prove unlisted tools, cross-tenant/project reads, self-approval and privilege escalation are denied.
- Role version changes are traceable.
- No agent can become ACTIVE or PRODUCTION from registry creation alone.
- Documentation identifies the accountable human/operator and escalation route for each role.

### Gate G2 — Agent Execution & Run Ledger

**Objective:** safely execute a bounded agent task through the selected runtime and persist verifiable evidence.

Required:
- Verify existing runtime and provider spine before adding Vercel AI SDK or another framework.
- Implement one generic governed execution path, not five separate bespoke runtimes.
- Enforce policy before execution and before side effects.
- Persist run, tool invocation, approval, evidence and cost records.
- Add cancellation, timeout, retry/idempotency, redaction and failure handling.
- Provide a sandbox-only demonstration agent/task with synthetic data.
- Integrate n8n only after its role and boundary are verified; no hard dependency before architecture review.

Acceptance evidence:
- One synthetic task runs end-to-end in a non-production environment.
- Tests prove denied tool calls never execute; missing policy/audit store fails closed.
- Approval binds to exact payload and is invalidated by payload change.
- Duplicate execution does not duplicate side effects.
- Run ledger can reconstruct actor, policy decision, tool, outcome, evidence and cost.
- Cost and failure metrics are visible or exportable.
- No production credentials or customer data used.

### Gate G3 — Marketing Workflows

**Objective:** demonstrate a governed research-to-content workflow without autonomous publication.

Required:
- Source-backed market/segment research and provenance.
- Approved positioning/claims library with versioning.
- Campaign/content calendar and content-asset lifecycle.
- Drafting, review, approval and distribution-plan workflow.
- Channel adapters in dry-run/read-only mode unless specifically authorized.
- Performance reporting only from observed analytics; label unavailable metrics.

Acceptance evidence:
- Synthetic or approved internal campaign completes from brief to content draft and approval queue.
- Claims without a valid source are flagged or blocked.
- Publishing endpoint/tool is denied without a valid human approval.
- Approval is content-version-specific; edits invalidate approval.
- No content is publicly published and no paid spend occurs during this gate.
- Operator can inspect draft, source evidence, target channel, risk and approval status.

### Gate G4 — Sales Pipeline & Customer Handoff

**Objective:** prove a source-backed prospect-to-proposal workflow with all external actions held for human approval.

Required:
- CRM prospect/account/contact/opportunity model with provenance and scope.
- Qualification criteria and explicit UNKNOWN/UNQUALIFIED states.
- Outreach and follow-up drafting with duplicate detection.
- Response and meeting state capture from a verified integration or operator confirmation.
- Proposal draft generation from approved offer/pricing catalogue.
- Handoff to Solutions/Customer Success with scope, owner and acceptance checklist.
- Payment/revenue state only from reconciled payment evidence.

Acceptance evidence:
- Synthetic prospect moves through discover → qualify → outreach draft → human approval → send simulation → response recorded → meeting booked simulation → proposal draft → approval queue → delivery handoff.
- No real message, calendar booking, proposal, contract or payment is sent/created during test.
- Unknown/unverified contact, response, meeting or payment state is never promoted.
- Exact sent/meeting/proposal/payment evidence required for corresponding states.
- Operator can inspect the full audit trail and correct erroneous records without erasing history.

### Programme exit (not automatic)

All four gates require separate evidence reports and separate human acceptance decisions. After G1–G4, prepare a commissioning proposal with explicit environment, agent IDs, scopes, tool grants, schedules, budgets, operator coverage, rollback/disable procedure and residual risks. Production activation requires a new, explicit Founder authorization. **This specification grants no such authorization.**

## 10. Delivery sequence

1. **Discovery and architecture fit:** inventory current code, persistence, auth, policy, workflow and audit; identify reuse and gaps. Do not start by installing dependencies.
2. **G1 registry/governance:** implement and test registry contracts and operator/permission boundaries.
3. **G2 execution substrate:** implement one generic sandbox execution path and ledger.
4. **G3 marketing workflow:** deliver draft-only research/content/approval flow.
5. **G4 sales pipeline:** deliver synthetic prospect-to-proposal workflow and customer handoff.
6. **Review and commissioning proposal:** report evidence, gaps, cost, security and operational readiness; stop for Founder decision.

Prefer one coherent draft PR for the programme if the repository's lane policy allows it; otherwise one parent issue with sequential, explicitly linked phase PRs. Do not open parallel implementation PRs. Each pulse makes one bounded change and stops at review.

## 11. OpenHands implementation directive

OpenHands is requested to implement AWI-01 as a controlled engineering programme:

- Begin with fresh-sandbox verification of current `main`, open PRs, CI, relevant architecture, ADRs, `AGENTS.md`, bootstrap scope, lane ownership and existing agent/runtime/policy/workflow/audit code.
- **Do not assume this specification is compatible with the current tree without inspection.** Produce a source-to-spec gap map and identify existing implementations to reuse.
- Resolve any baseline import/build/test blocker that prevents trustworthy validation only if it is the smallest prerequisite and is within the owned engineering lane. Otherwise stop and report the exact blocker; do not bury it under new work.
- Implement in the order G1 → G2 → G3 → G4. One bounded task per hourly pulse. Preserve separate gate reports.
- Do not add n8n, Vercel AI SDK, LangGraph, Temporal, new databases or providers until the discovery report demonstrates a concrete gap and records the decision.
- Do not implement external send/publish/payment/deploy actions as live capabilities. Test with mocks/simulations and synthetic data.
- Add focused tests, negative controls and CI wiring for each new invariant. Report pre-existing failures by node identity; do not attribute them to the branch without comparison.
- Maintain a durable AWI-01 execution register with exact base/head SHAs, gate state, changed paths, tests, evidence, dependencies, blockers and next legal action.
- Open/update a **draft** PR only; include exact test output and evidence links. Never merge, enable auto-merge, deploy, activate production agents, issue credentials or declare acceptance.
- If the hosted hourly automation's linkage to this directive cannot be verified, report `LINKAGE UNVERIFIED / HUMAN SETUP REQUIRED`; do not claim the next pulse will automatically consume this file.

## 12. Required deliverables

1. Architecture fit and source-to-spec gap report.
2. Executable agent/department/operator registry contracts and tests.
3. Capability and approval policy with negative-control evidence.
4. Generic sandbox execution path and run ledger.
5. Marketing workflow and G3 evidence report.
6. Sales pipeline and G4 evidence report.
7. Operator-facing review/approval experience or an explicit documented gap if the existing UI cannot safely support it.
8. AWI-01 execution register and four separate gate reports.
9. Draft PR with exact checks and no production authority.

## 13. Current status vocabulary

- `NOT_STARTED`: no implementation evidence.
- `DISCOVERY`: current-tree inspection underway.
- `IMPLEMENTING`: bounded code change in progress.
- `BLOCKED`: a named prerequisite or authority is missing.
- `TESTED`: specified tests pass on exact head.
- `READY_FOR_HUMAN_REVIEW`: evidence packet complete; no acceptance implied.
- `ACCEPTED`: only after explicit human acceptance for the named gate.
- `COMMISSIONED`: only after separate Founder authorization and verified production evidence.

**Initial state:** G1 = NOT_STARTED; G2 = NOT_STARTED; G3 = NOT_STARTED; G4 = NOT_STARTED. Production = NOT AUTHORIZED.


## 14. AWI-01 revision — reuse-first integration with existing Arkadia surfaces

**This section is an authoritative amendment to Sections 9–12. Where earlier wording implies a new Workforce dashboard, new global navigation destination, separate identity system, or parallel registry, this amendment takes precedence.**

### 14.1 Product and UI decision

AWI-01 MUST be implemented as an integration and completion programme within the existing Arkadia One application shell. Do not create a second workforce application, standalone dashboard, duplicate command centre, parallel identity/tenant model, or new global navigation destination.

The intended experience is one Arkadia application with role- and workspace-scoped capabilities. Different users receive different responsibilities and permissions within the same product; they do not receive disconnected products.

The following existing routes/surfaces are the preferred integration locations, subject to fresh source verification:

| Existing surface | AWI-01 responsibility | Required approach |
|---|---|---|
| SolSpire / Enterprise (/enterprise) | Business workspace, commercial overview, campaign and opportunity work | Extend existing canvas, project context, opportunity radar and proposal ledger. Do not assume the enterprise projection is wired merely because the route renders. |
| Weaver (/weaver) | Orchestration visibility, approval queue, execution and evidence | Extend existing read models with governed actions only where the current policy and backend support them. Preserve read-only status where action authority is absent. |
| Engineering Lab (/engineering-lab) | Engineering agent registry, missions, sessions, artifacts and repository execution | Reuse and generalise compatible registry/execution contracts for the workforce. Do not fork a competing registry. |
| Operator (/operator) | Authority, policy boundaries, evidence and audit oversight | Extend existing governance controls and audit views; never weaken reserved Founder authority. |
| Projects (/projects) | Workspace/project-scoped tasks, resources, files and activity | Reuse canonical project/task context and enforce project membership and resource scope. |
| Arkana | Conversational task intake, instructions, summaries and human/agent handoffs | Use the existing conversational surface as an entry point, not a second agent runtime or source of authority. |
| Settings | Identity, integrations, security and provider configuration | Reuse existing settings and connection management. Do not create duplicate credential stores. |

The route list above is a hypothesis to verify against current source and deployed behaviour, not proof that every described capability is complete. OpenHands must inspect the exact current main tree and production route/component wiring before implementation. Record route, component, API/contract, persistence, authorization and test evidence for every mapping.

### 14.2 Reuse-first discovery and architecture reconciliation (mandatory first phase)

Before implementation code, OpenHands MUST produce a source-to-spec and production-surface reconciliation report containing:

1. Current main SHA, owned branch/base, open PR and CI state, repository instructions, lane ownership and relevant ADRs.
2. Route/component inventory for the surfaces in 14.1, with exact source paths and observed runtime behaviour where safely verifiable.
3. For each AWI-01 requirement: IMPLEMENTED, PARTIAL, READ_ONLY, UI_ONLY, BACKEND_ONLY, ABSENT, or BLOCKED, with evidence and confidence.
4. Existing identity, tenancy, workspace/project, role, agent registry, mission/session, task, approval, policy, execution, audit, CRM/opportunity/proposal, campaign/content and integration contracts.
5. Reuse/extension decision for every domain object and capability. New entities, routes, components, services, tables or dependencies require a documented gap and justification.
6. Authorization matrix for Founder, Revenue Operations Operator, Marketing Operator, Sales Operator, Engineering Operator, Governance/Compliance Operator and Customer/Client. Distinguish UI visibility from server-side authorization; prove both.
7. A route-by-route and role-by-role test plan, including negative access tests, and a dependency decision record.
8. A migration and compatibility plan that preserves existing users, projects, data, links and workflows.

No code implementation begins until the reconciliation report identifies a safe, bounded first implementation slice. If a critical baseline blocker prevents reliable inspection or tests, report it with exact evidence and stop rather than layering new work over it.

### 14.3 No-new-surface rule

- Prefer extending existing pages, panels, tabs, contextual views, command palette actions and shared components.
- Add a new route or global navigation item only if the discovery report proves the requirement cannot be safely and clearly met within existing surfaces. Such an exception requires a written rationale, affected-user analysis, accessibility review and explicit Founder approval before implementation.
- Do not create a decorative dashboard or display ungrounded metrics. Unknown, unavailable, stale and not-yet-connected data must be visibly distinguished from zero and from verified values.
- Do not expose action controls unless a corresponding backend operation exists and enforces the same authorization and policy. Disabled/read-only states must explain the missing authority or prerequisite.
- Avoid duplicating registry, task, approval, run, evidence, CRM or identity state across surfaces. Use canonical APIs/read models and explicit projections.
- Do not treat route existence, a rendered shell, mocked data, successful build or a green check as end-to-end capability evidence.

### 14.4 Role-aware user experience

The same application shell must support distinct, least-privilege workspaces:

| Role | Primary existing surfaces | Expected work |
|---|---|---|
| Founder / Executive | SolSpire, Operator, Weaver | Priorities, business oversight, reserved approvals, governance and commissioning decisions |
| Revenue Operations Operator | SolSpire, Arkana, Weaver | Supervise commercial queues, maintain pipeline hygiene, prepare approval packets and coordinate handoffs |
| Marketing Operator | SolSpire, Arkana, Weaver | Draft and review content, inspect sources, prepare distribution plans and monitor verified outcomes |
| Sales Operator | SolSpire, Arkana, Weaver | Qualify prospects, prepare outreach/discovery/proposals and track evidenced pipeline transitions |
| Engineering Operator | Engineering Lab, Projects, Weaver | Supervise engineering missions, inspect sessions/artifacts/PR evidence and report blockers |
| Governance / Compliance Operator | Operator, Weaver | Inspect policy, access, approval decisions, run history and audit evidence |
| Customer / Client | Their explicitly authorised project/workspace surfaces | View only assigned project information, approved deliverables and authorised communications |

This is a target access model, not a claim that all roles or customer-facing capabilities already exist. Customer access must remain out of scope until tenancy, invitation, data isolation and customer-visible disclosure are verified.

Backend authorization is authoritative. Hiding a navigation item or control is not a security boundary. Test direct API access, object-level scope, role changes, stale sessions and cross-workspace/project access.

### 14.5 Five separate acceptance gates

The original four gates remain, with the following clarified scope and one additional gate:

- **G1 — Workforce Registry & Governance:** reuse/extend the existing registry, identity, workspace and Operator/Weaver policy contracts. No duplicate registry or identity system. Include role assignments, capability manifests, versioning and deny-by-default enforcement.
- **G2 — Agent Execution & Run Ledger:** integrate existing Engineering Lab mission/session and runtime mechanisms with Weaver policy, approvals and evidence. One governed execution path; do not create a second runtime.
- **G3 — Marketing Workflows:** implement draft/review/approval/distribution planning through existing SolSpire and Arkana surfaces, with Weaver governance and source-backed claims. No live publishing or paid spend.
- **G4 — Sales Pipeline & Customer Handoff:** extend existing SolSpire opportunity radar and proposal ledger, plus canonical project/task handoff. No live outreach, booking, proposal sending, contracts or payment actions.
- **G5 — Role-Based Operator Experience & Existing-Surface Integration:** demonstrate that each in-scope human role can complete its permitted tasks in the existing application shell, that prohibited actions are unavailable and server-denied, and that data and audit state remain coherent across surfaces. Verify navigation, empty/error/unknown states, responsive behaviour, accessibility basics, direct-route access and role transitions. No new global navigation destination by default.

G5 is not a substitute for G1–G4. A polished interface cannot compensate for missing backend enforcement or workflow evidence. Conversely, backend capability does not pass G5 until the actual role-specific user journeys are tested in the existing UI.

### 14.6 Revised delivery order and programme exit

1. **R0 — Architecture reconciliation:** source-to-spec, route/component/data/auth map, reuse matrix, baseline CI and production-surface verification. Deliver report only; no product code.
2. **G1 — Registry and governance.**
3. **G2 — Governed execution and ledger.**
4. **G3 — Marketing workflows.**
5. **G4 — Sales pipeline and customer handoff.**
6. **G5 — Existing-surface integration and role-based acceptance**, with focused UI work allowed alongside the relevant backend gate only when dependencies and evidence are explicit.
7. **Commissioning proposal:** residual risks, role assignments, capabilities, environment, budgets, operator coverage, monitoring, disable/rollback and exact production actions.

Every gate has a separate evidence report and separate human acceptance decision. R0 completion does not accept any gate. G1–G5 completion does not commission production. Production remains NOT AUTHORIZED until a separate explicit Founder decision.

### 14.7 Revised deliverables

Add or amend deliverables as follows:

1. Architecture reconciliation report and production-surface verification matrix.
2. Requirement-to-existing-route/component/API/data/policy mapping.
3. Reuse-versus-new-build decision register.
4. Role/permission matrix with positive and negative server-side authorization evidence.
5. G1–G4 implementation and separate evidence reports.
6. G5 role-based user journey evidence across existing Arkadia surfaces.
7. Updated AWI-01 execution register, exact SHAs, test results, blockers and next legal action.
8. Draft PR only, no merge/deploy/commissioning authority.

**Initial status after this amendment:** R0 = NOT_STARTED; G1–G5 = NOT_STARTED; production = NOT AUTHORIZED.
