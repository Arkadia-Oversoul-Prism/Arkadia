# Pulse 59 — the farm could ask a model what a note says, and nothing would stop the guess becoming a fact

**PROGRAMME:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)

**PULSE:** 59 (sequential; verified pulse 58 at `0dccca18` and pulse 57 at `b186bbfb` before acting)

**SANDBOX:** fresh session, 2026-12-30. Disposable PostgreSQL 16 container on `127.0.0.1:55432`;
the ambient `DATABASE_URL` (an unrelated Neon host) was unset for **every** command.

**DELIVERABLE:** Farm OS (deliverable 3)

**REPOSITORY:** `Arkadia-Oversoul-Prism/rhema-farm-os`

**BASE SHA:** `45a03dbeb27ccd1fc8149df6a0bddf86d7885d2c` — the head of the farm stack
`#14 → #15 → #16 → #17`, verified live and fully green (`validate` success, `validate-and-test`
success). Farm `main` is `f8e10472` and is **red**.

**FINAL SHA:** `36f71caafc7d98fb1430ced6a1961eb16d56de16` (branch
`feat/farmos-ai-capture-knowledge-01`)

## BOUNDED MOVE

Close directive §D.3 item 14 — *AI-assisted knowledge capture with human verification* — which the
domain contract measured `PARTIAL`, in its own words because *"no model or provider integration in
`src/`, so AI-assist is absent"*.

The dependency was satisfied: the provenance model item 14 must respect (`unknown is not zero`,
and *an AI-generated record must not silently become confirmed operational data*) already exists in
this codebase as `HarvestProvenance` / `HarvestQuantityStatus` / `InventoryMovementKind`, and the
human-verified half of the domain exists as the historical import. What was missing was the AI half
and, more importantly, the boundary between a proposal and a record.

Selected under §F as the highest-priority eligible blocker: it is a *missing universal capability*
(rank 4) that both product verticals need, and it is the last `PARTIAL` domain in Farm OS's contract.

## IMPLEMENTATION

Three records, and the distinction between them is the design:

| Record | What it is | Who may read it |
| --- | --- | --- |
| `AICaptureRun` | one attempt: the text, who asked, which provider answered, what came back | the capture surface |
| `AICaptureSuggestion` | one proposal: a guess, the excerpt it rests on, the values it could not read | the review surface |
| `KnowledgeCapture` | an operational record, created **only** by a named human confirming a proposal | every surface |

- `src/lib/ai-capture/proposal.ts` (Prisma-free) is the only door a model's output can come through.
  It refuses a proposal that writes `0` for a field it declares unknown; refuses a `null` that is not
  declared unknown; and refuses a proposal whose quoted evidence does not appear in the text sent. A
  provider citing a sentence nobody wrote is not partially trusted — the whole response is refused
  and no suggestion is stored. No provider, a transport failure and an unusable payload are three
  recorded outcomes on the run, not three ways of looking like a quiet day.
- `src/lib/ai-capture/review.ts` is the human half as pure arithmetic. `ACCEPT` is refused when the
  proposal recorded an unknown, because confirming it unchanged writes its fields and drops the
  absence. The reviewer supplies the value or acknowledges the unknown, and an acknowledged unknown
  is stored `null` and named in `unknownFields` — never `0`. A reviewer may also *withdraw* a value
  the model read. A rejection must record why and creates nothing.
- `src/lib/services/ai-capture.ts` + five routes: `POST/GET /api/ai-capture/runs`,
  `GET /api/ai-capture/runs/[id]`, `POST /api/ai-capture/suggestions/[id]/review`,
  `POST/GET /api/knowledge-captures`, `GET /api/knowledge-captures/[id]`. The path without a model
  records `PRIMARY_HUMAN_RECORDED`, which keeps the AI path optional rather than load-bearing.
- One additive migration (`20261231180000_ai_capture_and_knowledge`), six enums and three tables.
- `docs/programme/DOMAIN-14-AI-ASSISTED-CAPTURE.md`; `docs/programme/evidence/pulse-59/`.

**Two findings recorded and not opportunistically repaired.** `src/lib/access.ts::assertDivisionAccess`
is org-blind for `ADMIN`/`EXECUTIVE`, so a service that trusts it lets another organisation's
administrator act on a division whose id they learned; this service resolves the actor's organisation
itself, as `harvests`, `inventory` and `procurement` already do. Changing `access.ts` itself alters
every service and is a separate bounded change. And `prisma migrate diff` on this repository reports
a **48-line residual drift** (`Aquaculture*` constraint and index naming) that is byte-identical on
the base tree — so "this is an empty migration" is not available here and is not claimed.

## TESTS

| Command | Result |
| --- | --- |
| `npx tsc --noEmit` | exit `0` |
| `npm run test:unit` | **181 → 211 passed**, `fail 0` (+30) |
| `npm run test:acceptance` | **24 passed**, domain 14 now measures `PRESENT` from evidence |
| `node --import tsx --test --test-concurrency=1 tests/atomicity/*.test.ts` | **103 → 125 passed**, `fail 0` (+22) |
| `npx prisma migrate deploy` on an empty database | all 11 migrations applied; `migrate status` → *"Database schema is up to date!"* |
| `npx prisma migrate diff` after all migrations | 48 lines, **0** mentioning this slice's models, byte-identical to the base tree |
| `npm run build` | `EXIT=0`, five new routes emitted |

The atomicity suite runs against a real `node:http` receiver on loopback and asserts on **what
crossed the wire**. That is stricter than a sender-side stub: a stub would not have caught the
request body carrying the server-owned contract, or the absence of an `authorization` header when no
credential was named.

**Five live negative controls**, each planted at the definition so every call site inherits it, then
restored with a verified `sha256` (`docs/programme/evidence/pulse-59/run-controls.sh`):

| Planted defect | Nodes reddened |
| --- | --- |
| a declared-unknown field may carry a value | 1 |
| evidence need not be traceable | 2 |
| a proposal with an unread value may be accepted unchanged | 1 |
| an acknowledged unknown is stored as `0` | 2 |
| the organisation boundary is removed | 3 |

## CI

Measured at head `36f71caafc7d98fb1430ced6a1961eb16d56de16`, read from GitHub:

| Check | Conclusion |
| --- | --- |
| `validate` | **success** (run `52729686577`) |
| `validate-and-test` | **success** |
| `Vercel Preview Comments` | success |
| commit status `Vercel` | **success** |

The job log shows the new nodes executed: acceptance **24 passed**, atomic **125 passed**, e2e **15
passed**, backup **14 passed**, `fail 0` in each. A green job is a claim about one tree; the step
counts are what make it a claim about *these* nodes.

## PR

`Arkadia-Oversoul-Prism/rhema-farm-os#18` — **draft**, stacked on `#17`
(`feat/farmos-procurement-and-suppliers-01`). Not merged, not deployed, not accepted.

## GATES CLOSED / OPEN

- **G1 Architecture** — CLOSED for this slice: the proposal boundary is Prisma-free and
  provider-neutral; the three records are separate tables, not statuses on one.
- **G2 Implementation** — CLOSED: real routes, real service, real migration.
- **G3 Security** — CLOSED for what is testable here: `ops:write` + division `WRITE` + organisation
  resolution, subject binding within one division, secret-by-reference only, and a credential-ref
  allowlist. Tenant isolation is proven between two organisations in this sandbox.
- **G4 Testing** — CLOSED: unit, atomicity, acceptance and build all measured.
- **G5 CI** — CLOSED **for the exact head**: all four checks green and the new nodes visible in the log.
- **G6 Integration** — **OPEN**. The transport is proven against a receiver this sandbox controls;
  **no external provider was contacted**. A real model needs its own endpoint and credential, which
  is an operator configuration act, and until then a deployment honestly reports
  `PROVIDER_NOT_CONFIGURED`.
- **G7 Operational acceptance, G8 Documentation (complete), G9 Human acceptance, G10 Commissioning** —
  **OPEN**. The domain doc exists; no authorised identity has exercised a capture workflow and no
  human has accepted this slice.

## BLOCKERS

1. **Human-only merge** of the farm stack (`#14 → #15 → #16 → #17 → #18`). Farm `main` stays red
   until it lands.
2. **A real capture provider** — endpoint, credential and a human decision about which model may see
   operational notes. Not available to an agent, and not a repository change.
3. **CONTRACT-01 / CONTRACT-02** remain unratified in Arkadia, so no deliverable can be `ACCEPTED`.
4. **`access.ts` org-blindness** for `ADMIN`/`EXECUTIVE` — pre-existing, affects every service,
   sovereign-scoped to repair.

## NEXT PULSE

Farm OS still has `PARTIAL`/gapped domains beyond item 14 — the highest-priority remaining one is
domain 9 (*review, revision and approvals* is Media's; for the farm the gap is domain 13,
*reporting and forecasting*) — but the next eligible move should be **Arkadia One**
(deliverable 1), which has had no implementation pulse in this sequence and is the dependency for
both products' adapters. Re-measure both product `main`s first: this pulse's `main`s are red and the
queue depths are live numbers, not constants.

## AUTHORITY REQUIRED

Human review and human-only merge of farm `#18` (and of the stack beneath it). No agent may merge,
deploy, commission, or accept. No external provider may be configured on the operator's behalf.

## STATUS

**PARTIAL** — the bounded move is implemented, tested and green on its exact head, and domain 14 now
measures `PRESENT` from evidence. The programme gate G6 remains open because the only provider this
slice could contact was one the sandbox itself ran, and G7/G9/G10 remain with the human.
