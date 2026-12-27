# Pulse 18 — 2026-12-27 — Farm OS gains a read-only Arkadia One adapter (M6)

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 18
**Sandbox:** fresh automation session; the three canonical repositories re-read from GitHub before any
work; no pre-cloned state inherited
**Deliverable:** Farm OS (Deliverable 3) and cross-product integration (directive §E)
**Directive section J report:** section 11 below

This record is append-only. It adds a new `pulses/PULSE-18.md`, a `§5.6` ledger entry, a `§10` index
row and one dated supersession note, rather than rewriting any earlier pulse's text.

---

## 1. Re-verification of pulse 17, before any work

| Pulse 17 claim | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `bbf6e67a` | `git ls-remote` + commits API | **confirmed** `bbf6e67a480377734d691d0b437d393d975c590b` |
| church-media-os `main` = `f53fe438` | commits API | **confirmed** `f53fe438f4294d2d4c30e54731b13b51b871413d` |
| rhema-farm-os `main` = `241ae03c` | commits API | **confirmed** `241ae03cbc255985d68080d44a46b13ed4f5f78a` |
| Arkadia had **0** open pull requests | `gh pr list --state open` | **1** — `#828`, opened by pulse 17 itself after its own count. Same convention delta pulse 16 recorded |
| Farm OS `#12` head `e0f6b16`, 4/4 checks pass | `pulls/12` + `commits/e0f6b16/check-runs` | **confirmed**: head `e0f6b169…`, `validate` 2m20s, `validate-and-test` 30s, `Vercel`, `Vercel Preview Comments`, all pass |
| Arkadia `#828` head `59b537fb`, 7/7 checks pass | `pulls/828` | **head advanced** to `b9e2a83c…` (pulse 17's own CI-note commit) and is **7/7 pass** there too: secret scan, four n-atlas jobs, provider forensics, root-doc deployment host |
| Media OS `#12`–`#16` still open drafts | `gh pr list` | **confirmed, 5** |

Nothing in pulse 17's record was contradicted. Its queue table is superseded by the measurement above
in the same way pulse 17 superseded pulse 16's.

**Queue measured at this pulse's start:**

| Repository | `main` | Open draft PRs |
| --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `bbf6e67a` | 1 (`#828`, the pulse-17 record + register reconciliation) |
| `Arkadia-Oversoul-Prism/church-media-os` | `f53fe438` | 5 (`#12`–`#16`, a stack) |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `241ae03c` | 3 (`#7` outside this programme, `#11` facilities register, `#12` acceptance suite) |

---

## 2. Move selection

Directive §F ranking, applied to the blockers as measured rather than as summarised.

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Non-human caller identity, entitlement source, rate-limit policy unratified | **No** — owner decision |
| 2 | CONTRACT-01/02 unratified; every acceptance claim for Deliverables 1–3 gated on it | **No** — owner decision |
| 3 | Five Media OS drafts need human disposition | **No** — human act, no technical work |
| 4 | **No integration adapter for Farm OS** (`adapter_state: "NOT_IMPLEMENTED"`) | **Yes — selected** |
| 5 | Verification pipelines that do not run | Media `#16` open; Farm's fast job cannot see its DB suites |
| 6 | Missing acceptance depth (per-domain workflow acceptance, G7) | Yes, but needs authorised identities and a live product |
| 7 | Universal entity projections (project / task / approval) on the platform side | Needs a design decision |
| 8 | Adapter runbook / platform recovery procedure | Now partly closed — this pulse writes the Farm runbook |

Rank 4 was selected, exactly as pulse 17 prescribed. It is the only remaining item that advances
directive §E (cross-product integration) without a human decision, and it is the prerequisite for G6.

---

## 3. The defect, measured

The platform declares, in code:

```python
PlatformProduct("rhema-farm-os", "Rhema Farm OS", (CONTRACT_VERSION,))   # adapter_state = NOT_IMPLEMENTED
```

and its own docstring states the rule: *"Registering a product is not integrating it: `adapter_state`
stays `NOT_IMPLEMENTED` until a real product adapter passes the conformance gates."*

Measured: `rhema-farm-os` had **no adapter surface at all** —

```
git ls-tree -r --name-only origin/main | grep -c "integration"     # 0 routes, 0 modules
grep -rn "arkadia" src/ --include=*.ts                              # 0 matches
```

So every §E proof obligation (product registration, organisation association, authenticated service
communication, server-side authorization, tenant isolation, read-only discovery, provenance, failure
isolation, revocation, backward compatibility) was unproven *and unprovable* for this product. A prose
contract cannot fail; an absent surface cannot demonstrate anything.

Farm OS is also materially different from Media OS in three ways that make a copy of the Media OS
adapter wrong:

1. **It has no Firebase identity.** Its accounts are administrator-created, password-based rows, so
   there is no token claim to forward — the binding rule had to be designed, not copied.
2. **It is a single-organisation system with division-level grants.** Media OS is
   institution-per-user; Farm OS has one `Organisation` and many `Division`s, and a Chief of
   Operations reaches a *union* of divisions. The tenant question is therefore "which workspace, and
   which divisions", not "which institution".
3. **It carries provenance as operational data.** `quantityStatus`, `verification`, `sourceClass`,
   `humanConfirmationRequired` are load-bearing: the directive's Farm section forbids an
   AI-generated or reconstructed record from silently becoming confirmed. Media OS has no
   equivalent obligation, so its adapter carried no provenance policy to mirror.

---

## 4. The implementation

`rhema-farm-os`, branch `feat/farmos-arkadia-readonly-integration-adapter`, PR **#13** (draft).

| File | What it is |
| --- | --- |
| `src/lib/integration/arkadia/contract.ts` | frozen contract values, the universal entity vocabulary, the seven provenance classes, the non-granting role map |
| `src/lib/integration/arkadia/failures.ts` | 13 platform failure codes + 8 product-side codes, each with an HTTP status; no code maps to an empty success |
| `src/lib/integration/arkadia/client.ts` | read-only platform client: bounded body, timeout, `redirect: "error"`, contract-version check, `404`-as-an-answer for installation discovery |
| `src/lib/integration/arkadia/port.ts` | the read port the reader satisfies: **no mutating method** |
| `src/lib/integration/arkadia/mapping.ts` | identity binding, role mapping, division scope, workspace binding, provenance projection, entity projections — all pure functions |
| `src/lib/integration/arkadia/discovery.ts` | orchestration; the only place that decides the order of platform/product authority |
| `src/lib/integration/arkadia/repository.ts` | the Prisma reader: `findMany`/`findFirst`/`findUnique` only |
| `src/lib/integration/arkadia/handler.ts` | HTTP surface, `no-store`, machine-coded errors, configuration-only health |
| `src/lib/integration/arkadia/dependencies.ts` | production wiring; the only place configuration is read |
| `src/app/api/integration/arkadia/{health,discovery}/route.ts` | `GET` only; neither route exports a write verb |
| `docs/integration/ARKADIA-INTEGRATION-01.md` | the adapter contract, mapping tables, runbook, and an explicit "not claimed" list |

**The load-bearing design decisions**, each of which a reviewer should be able to falsify:

- **Identity binds on a verified claim, and only then.** `email_verified` must be `true` *before* any
  product lookup, so an unverified address is never matched against a real account. The binding is
  declared as a bootstrap (`binding: "VERIFIED_EMAIL"`) with an explicit identity-link table recorded
  as the follow-on, not hidden.
- **Ambiguity is refused, not resolved.** Farm OS is single-organisation, so two installed
  organisation workspaces yield `409 WORKSPACE_BINDING_AMBIGUOUS`. Picking the first would cross a
  tenant boundary on a guess. A membership list beyond the bounded 25-workspace fan-out is refused
  for the same reason.
- **An empty grant list reads nothing.** `divisionScopeFor` returns `[]`, never `null`. The reader
  applies the scope inside the query, so scoping is not a post-filter a later caller can forget.
- **Revocation happens before data.** A `REVOKED` installation is indistinguishable from
  never-installed *and the reader is never reached*.
- **Provenance is classified from evidence, never invented**, and the projection is allowed to return
  `UNKNOWN` — including for a declared class the vocabulary cannot interpret.
- **Unknown is not zero.** An unmeasured holding, or a planned batch with no output, is
  `quantity: null` + `quantityStatus: "UNKNOWN"`. `0` would assert a measurement nobody took.
- **Approval is visible but not enactable.** Approvals are always `promotable: false`; there is no
  route, port method or client method that could act on one.

---

## 5. Verification, measured in this sandbox

Node 24, npm 12, PostgreSQL 16 in a disposable `postgres:16` container (`sudo docker run`, port
mapped to 55432; the real migrations applied with `prisma migrate deploy`).

| Command | Result |
| --- | --- |
| `npm run typecheck` | clean |
| `npm run test:unit` | **125 passed / 0 failed** in 1.6 s — 50 pre-existing, **74 new** |
| `npm run test:atomic` (real PostgreSQL) | **54 passed / 0 failed** — 44 pre-existing, **10 new** |
| `npx prisma migrate deploy` against the disposable database | all six migrations applied |

The unit suite exercises the client twice: against a **real HTTP server** (it must actually speak
HTTP) and against a fake fetcher for shapes a server would need a proxy to produce — oversized body,
invalid JSON, incompatible contract version, timeout, unreachable. The PostgreSQL suite runs the
**real** `prismaFarmReadPort` through `discover()`: real divisions, real grants, a real holding whose
quantity is unknown, a real pending asset and an unverified snapshot.

**Live negative controls**, each restored byte-identically (`sha256sum -c` → OK):

| Control | Defect planted | Observed |
| --- | --- | --- |
| A | `prisma.auditEvent.create(…)` inside `readApprovals` | read-only guard reddens: **1 failed / 7 passed** |
| B | an empty `DivisionAccess` list widened to org-wide scope | two authorization controls redden: **2 failed / 50 passed** |
| C | the pre-repair provenance rule (unrecognised class falls through) | PostgreSQL control reddens: **1 failed / 9 passed** |

**A control that caught a real defect in this pulse's own first draft.** Control C exists because the
PostgreSQL suite failed on the first run: an explicit provenance declaration the vocabulary cannot
interpret (`AI_INFERENCE_FROM_PHOTO`) was being promoted to `PRIMARY_SOURCE` by a downstream
`quantityStatus: CONFIRMED`. The unit tests could not see it — the fake port supplied the field
combination I had imagined, not the one the schema produces. The rule now stops at `UNKNOWN`, and the
regression is pinned by a PostgreSQL node *and* a unit node. This is the concrete reason the adapter
was exercised against a real database rather than typechecked only.

---

## 6. Findings recorded, not repaired

1. **The email binding is a bootstrap.** It depends on a mutable mailbox. The hardening (an explicit
   `IntegrationIdentityLink(subject_ref, userId)` created by an administrator) needs a Prisma
   migration, so it is a separate bounded change. Recorded in the adapter doc §2, not hidden.
2. **The platform's `adapter_state` for `rhema-farm-os` is still `NOT_IMPLEMENTED`, and this pulse
   deliberately did not change it.** Flipping it is a *platform* claim that the adapter has passed
   conformance; the only evidence that could support it is a run against a live Arkadia deployment
   with an authorised identity, which this sandbox has no credential for. Claiming it from a unit
   suite would be exactly the substitution the directive forbids.
3. **`GET /api/platform/v1/me/workspaces` is the only workspace authority.** There is no
   organisation-workspace *read* that reports the caller's role source, so Farm OS reports the
   platform role (`caller_role`) and the Farm role side by side and derives no capability from the
   former. If the platform later adds an entitlement source, the adapter must not begin trusting it
   for Farm capabilities; the separation is asserted in a unit control.
4. **The Farm fast CI job (`ci.yml`) cannot see the database suites** — unchanged from pulse 17's §6.
   This pulse's PostgreSQL nodes run in `validate.yml` (`npm run test:atomic`), which has the
   `postgres:16` service; `ci.yml` runs the unit nodes. Neither workflow nor `package.json` was
   edited: the new files sit in directories those gates already execute.
5. **Media OS `#16` is still open**, so Media OS pull requests based on a feature branch still gain
   no gate evidence. Unchanged, and still a human disposition.

---

## 7. Gates

| Gate | Movement |
| --- | --- |
| G1 Architecture | **advanced** — the Farm side of the universal mapping now exists as executable functions, with the universal vocabulary frozen on both sides |
| G2 Implementation | **advanced** — a real adapter, wired to real routes and a real Prisma reader, exercised against a real database |
| G3 Security | **advanced (pinned)** — unverified-identity refusal before product lookup, fail-closed division scope, tenant concealment, ambiguity refusal, revocation-before-data, and a read-only surface are each regression-tested |
| G4 Testing | **advanced** — 84 new nodes (74 unit + 10 PostgreSQL) plus three live negative controls |
| G5 CI | **pending on the pushed heads** — see §10; claimed only for the head it is read on |
| G6 Integration | **half closed** — the product side of the adapter exists and is proven against its own real data source; the live half (a real exchange with a deployed Arkadia One under an authorised identity) is **NOT CLAIMED** and needs deployment access |
| G7 Operational acceptance | **open** — no authorised identity has exercised a workflow |
| G8 Documentation | **advanced** — `docs/integration/ARKADIA-INTEGRATION-01.md` carries the contract, mapping tables, runbook and the not-claimed list |
| G9 Human acceptance | **OPEN** |
| G10 Commissioning | **OPEN** |

**Nothing is `DELIVERED`.** No merge occurred. Both pull requests are drafts.

---

## 8. Blockers, re-ranked

1. **GOVERNANCE (human).** CONTRACT-01/02 remain unratified. Unchanged; it gates every acceptance claim.
2. **HUMAN DISPOSITION OF THE PRODUCT STACKS.** Media OS `#12`–`#16` (five drafts, one stacked chain)
   and Farm OS `#11`, `#12`, `#13`. Merge order is a human decision.
3. **G6 LIVE HALF (human/environment).** Proving Farm OS ↔ Arkadia One against a *deployed* platform
   needs an authorised identity and deployment access. Code cannot close it.
4. **G7 PER-DOMAIN WORKFLOW ACCEPTANCE.** Needs authorised test identities on a real database.
5. **MISSING UNIVERSAL CAPABILITY.** Platform-owned project / task / approval projection. Design decision.
6. **MACHINE IDENTITY + ENTITLEMENT SOURCE.** CONTRACT-02 §4.2 deliberately selects no machine
   credential; any unattended caller waits on the platform owner.
7. **ENVIRONMENT (human).** Media OS Vercel Preview has no `DATABASE_URL`.

---

## 9. Next eligible bounded move

**Pulse 19 — the Arkadia-side conformance harness for a product adapter (a read-only contract test
that a *product* can run against a *deployed* platform, driven by one documented command), plus the
explicit identity-link design record.**

Rationale: blocker 3 is the only remaining item that is *code-shaped* and still unblocked. It cannot
prove the live exchange by itself — that needs a credential — but it can remove every ambiguity about
*how* the exchange is judged, so the human-run step becomes a single command with a recorded verdict
rather than an improvised manual sequence. Media OS `#14` and Farm OS `#13` then share one oracle.

What must **not** happen: a second Farm OS adapter PR while `#13` is open (it would put two PRs on the
same files); any change to a product's `adapter_state` without a live conformance run; and no pulse
may re-open the provenance rules — they are now executable and controlled.

---

## 10. CI, measured on the exact heads — including one failure this pulse caused and repaired

| Repository | Head | Checks | Step-log evidence |
| --- | --- | --- | --- |
| `rhema-farm-os` | `6474919d` (PR `#13`, first push) | `validate-and-test` pass; **`validate` FAIL**; Vercel pass | `Unit tests` 125/125; `test:atomic` **44 pass / 11 fail** |
| `rhema-farm-os` | `512dda42` (PR `#13`, repaired) | `validate` pass 2m0s; `validate-and-test` pass 38s; Vercel pass | `Unit tests` **125/125**, `test:atomic` **54/54** |
| `Arkadia` | `3040acc5` (this record, PR `#829`) | 7/7 pass: secret scan, four n-atlas jobs, provider forensics, root-doc deployment host | — |

**The first push failed, and the failure was real.** `validate` reported 10 failing nodes plus a
file-level hook failure, all with `The table public.Organisation does not exist in the current
database`. Cause: the atomicity suite sorts its files, this one runs first, and `audit.test.ts` is
what materialises the schema (its `before()` runs `prisma migrate reset --force`). The new file had
therefore inherited another file's side effect, and the local run hid it because the migrations had
been applied by hand first.

Repair: `ensureSchema()` applies the checked-in migrations when `public."Organisation"` is absent, so
the file is order-independent and still uses the migrations the workflow's own migration job uses.
Reproduced and verified in the exact CI condition — a **freshly created empty database** — before
(`10 failed`) and after (`10 passed`), plus the whole `test:atomic` suite on a second empty database
(`54/54`, in file order `arkadia → audit reset → historical`).

Two lessons worth keeping in the programme record:

1. **A local green database suite proves nothing about CI file ordering.** The suite's schema was
   created by a *sibling* file; a new file that sorts before it must create its own.
2. **This is the second defect of the pulse found by executing rather than reasoning** — the first was
   the provenance promotion in §5. Both were invisible to the fake-port unit tests and both are now
   pinned by a regression node.

**A commit that edits this file produces a new head.** G5 is claimed for the heads named here and for
no others. A green job is not read as evidence that tests ran: pulse 16 and this programme's Arkadia
records both document jobs that executed nothing, so the `Unit tests` and `Atomic tests` step logs are
quoted above rather than the job conclusions.

---

## 11. Directive section J report

```
PROGRAMME: Arkadia Ecosystem Integration Programme
PULSE:     18
SANDBOX:   fresh session; three canonical repositories re-read from GitHub, no state inherited
DELIVERABLE: Farm OS (Deliverable 3) and cross-product integration
REPOSITORY: Arkadia-Oversoul-Prism/rhema-farm-os (implementation);
            Arkadia-Oversoul-Prism/Arkadia (this record + register pointers)
BASE SHA:  rhema-farm-os 241ae03cbc255985d68080d44a46b13ed4f5f78a
           Arkadia      bbf6e67a480377734d691d0b437d393d975c590b (record stacked on #828, b9e2a83c)
FINAL SHA: rhema-farm-os 6474919d8b2fb950c58c1fb4d44097a6b343ef58 (PR #13);
           Arkadia: the commit carrying this file (a document cannot contain its own hash)
BOUNDED MOVE: give Farm OS a read-only Arkadia One adapter that proves organisation,
              division, identity and role mapping, production/task/asset/event/
              deliverable/approval discovery, provenance preservation, authorization
              enforcement and revocation behaviour - without a write path
IMPLEMENTATION: rhema-farm-os src/lib/integration/arkadia/{contract,failures,client,port,
              mapping,discovery,repository,handler,dependencies}.ts, the two
              /api/integration/arkadia routes, .env.example, docs/integration/
              ARKADIA-INTEGRATION-01.md; plus this record and the register pointers
TESTS:        typecheck clean
              unit 125/125 (74 new); atomic against real PostgreSQL 16 54/54 (10 new)
              control A (planted prisma write) -> 1 failed / 7 passed; restored -> 8 passed
              control B (empty grant list widened) -> 2 failed / 50 passed; restored -> 52 passed
              control C (pre-repair provenance rule) -> 1 failed / 9 passed; restored -> 10 passed
              control C was created because the PostgreSQL suite caught a real defect
              in this pulse's own first draft
CI:           to be read on the exact heads on the pull requests; G5 claimed for those heads only
PR:           rhema-farm-os #13 (draft, new); Arkadia record+register PR (draft, new, stacked on #828)
EVIDENCE:     this file; the adapter doc; the four test files; the three control transcripts;
              the measured queue table in §1
GATES CLOSED: none at programme level. G3/G4 advanced and pinned; G8 advanced; G6 half-closed
GATES OPEN:   G1 (platform-side projections), G2 (governed writes), G3 (machine identity,
              rate limiting, pen test), G5 (this head, pending), G6 (live half), G7,
              G9, G10
BLOCKERS:     contract ratification; disposition of eight open product drafts; live G6 needs
              deployment access and an authorised identity; G7; platform-side projections;
              machine identity and entitlement source; Media OS Vercel Preview environment
NEXT PULSE:   an Arkadia-side read-only conformance harness a product can run against a
              deployed platform, plus the explicit identity-link design record
AUTHORITY REQUIRED: merge of farm #13 and of the Arkadia record PR; disposition of Media #12-#16
              and Farm #7/#11/#12; CONTRACT-01/02 ratification and the §15 approvals;
              entitlement-source, machine-credential and rate-limit decisions; any change to a
              product's adapter_state; every deployment, production data access and
              commissioning act
STATUS:       COMPLETE for the bounded move. The programme is not complete and nothing is
              DELIVERED or ACCEPTED.
```
