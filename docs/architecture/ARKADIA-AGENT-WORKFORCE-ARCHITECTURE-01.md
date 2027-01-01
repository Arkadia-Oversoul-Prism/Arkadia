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
