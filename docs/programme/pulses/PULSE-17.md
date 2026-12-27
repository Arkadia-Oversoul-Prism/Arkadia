# Pulse 17 — 2026-12-27 — Farm OS: the directive's domain list and provenance rules become executable

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 17
**Sandbox:** fresh automation session; no pre-cloned state inherited, all three canonical repositories
re-read from GitHub before any work
**Deliverable:** Farm OS (Deliverable 3)
**Directive section J report:** section 12 below

This record is append-only and does not edit any earlier pulse record. It also repoints the register,
which is the item pulse 16 recorded as *owed*: the blocker that prevented it (twelve open Arkadia pull
requests contending over the same file) no longer exists, measured in section 1.

---

## 1. Re-verification of pulse 16, before any work

| Pulse 16 claim | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `a64b7a9c` | `git rev-parse origin/main` | **advanced** to `bbf6e67a` |
| 12 open Arkadia pull requests, none merged since pulse 03b | `gh pr list --state open` | **0 open** — all twelve merged by a human on 2026-12-27 between 13:28 and 14:08 UTC (`#813` `13:28:54Z` … `#827` `14:08:10Z`) |
| `#822` is the composed candidate carrying pulses 04–11 | `gh pr list --state all` | **MERGED** as commit `cb644565`; the composed tree is now `main` |
| church-media-os `main` = `f53fe438` | `git ls-remote` | **confirmed** |
| rhema-farm-os `main` = `241ae03c` | `git ls-remote` | **confirmed** |
| Media OS #16 and this pulse's gate repair were unproven for stacked pull requests | `gh pr list` on both repositories | Media #16 **still open (draft)**; Arkadia's repair **merged** as `bbf6e67a` |

Nothing in pulse 16's record was contradicted. Its dominant blocker — *"the Arkadia One foundation
exists only on branches: 12 open Arkadia pull requests, zero merged since pulse 03b … the programme's
dominant cost, and it grows with every pulse that cannot merge"* — is **closed by a human merge
decision**, not by anything an agent did. The programme register can now be repointed, and a fifteenth
implementation lane in Arkadia is no longer the anti-pattern it was.

**The queue after the merge, measured this pulse (`gh pr list` + `git ls-remote`):**

| Repository | `main` | Open draft PRs |
| --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `bbf6e67a` | **0** |
| `Arkadia-Oversoul-Prism/church-media-os` | `f53fe438` | **5** (#12, #13, #14, #15, #16) |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `241ae03c` | **2** (#7, #11) |

The Media OS drafts are a stack: #12 and #13 are independent domains on `main`, #14 is the read-only
Arkadia adapter, #15 is the workspace panel stacked on #14, and #16 is the CI trigger repair. Merge
order is a human decision and is not implied by this record.

---

## 2. Move selection

Directive section F ranking, applied to the blockers as measured rather than as summarised.

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Non-human caller identity, entitlement source, rate-limit policy unratified | **No** — owner decision |
| 2 | CONTRACT-01/02 unratified; every acceptance claim for Deliverables 1–3 gated on it | **No** — owner decision |
| 3 | The Arkadia queue | **Closed** by the human merge (section 1). Its successor — five open Media OS drafts — is a human disposition, not agent work |
| 4 | Verification pipelines that do not run | Media #16 open; Farm's CI still runs no database or e2e suite (pulse 06, blocker 9) |
| 5 | Universal entity projections (project / task / approval) | Yes, but needs a design decision |
| 6 | **Product acceptance suites tied to the directive's domain lists** | **Yes — selected** |
| 7 | Adapter runbook, platform recovery procedure | Yes, but subordinate to an adapter existing |

Rank 6 was selected, exactly as pulse 16 prescribed, and Farm OS was the better of the two targets:
its `main` is green, PR #11 is `mergeable: clean`, and pulse 06 had already produced a measured domain
audit to build against.

**Why this outranks documentation.** Completion criteria 2 and 3 of the directive are *"Media OS passes
its independent product acceptance tests"* and *"Farm OS passes its independent product acceptance
tests"*. Neither product had a suite tied to the directive's domain list — the states lived in prose in
a register that `main` still does not carry past pulse 03b. A prose domain table cannot fail.

---

## 3. The defect, measured

Two distinct failures of the same kind: **a requirement that nothing can falsify.**

1. **Domain coverage was prose.** Pulse 06 measured 6/8/1 and the numbers were carried forward by hand.
   Re-derived from evidence this pulse, the same fifteen domains measure **7 PRESENT / 7 PARTIAL /
   1 ABSENT**. Pulse 06's summary line is arithmetically wrong against its own table, which lists seven
   `PRESENT` rows (domains 1, 3, 4, 6, 10, 12, 15). The table is the evidence; the summary was a
   miscount. Nothing about the repository was wrong — the *record* was.
2. **The directive's provenance rules had no executable form at all.** "Unknown is not zero" and "an
   AI-generated or reconstructed record must not silently become confirmed operational data" were
   satisfied by the import pipeline in fact, but asserted nowhere, so a future change could break
   either silently.

---

## 4. The implementation

`rhema-farm-os`, branch `feat/farmos-directive-acceptance-suite`, PR **#12** (draft).

| File | What it is |
| --- | --- |
| `tests/acceptance/domain-contract.ts` | the fifteen domains in directive order, each with the evidence it requires; `measure()` resolves the observed state from `prisma/schema.prisma`, `src/app/api/**/route.ts` and the test tree |
| `tests/acceptance/domain-coverage.test.ts` | holds each domain to its declared state as a **floor**, reports the measured tally, carries negative/positive/hermetic controls |
| `tests/acceptance/provenance.test.ts` | the seven provenance distinctions as behavioural assertions against the real pipeline and schema |
| `tests/acceptance/authority.test.ts` | the executive/operational model: Chief of Operations not division-pinned, recorder ≠ verifier, evidence mandatory |
| `package.json`, `.github/workflows/ci.yml`, `.github/workflows/validate.yml` | `test:acceptance` as a named step in both gates and in the aggregate `test` script |

**The load-bearing design decision is that a state is resolved, not asserted.** A domain declares the
evidence it needs; the missing declared item *is* the gap. That gives three properties a prose table
cannot have:

- a **regression** fails (evidence disappearing drops the measurement below the declared floor);
- an **improvement** passes (a gap closing raises it — PR #11's facilities register will read
  `PRESENT`, not "unexpected");
- a **stale gap** cannot hide behind a passing suite, because the measure is re-derived on every run.

The declared state is a floor rather than an equality on purpose: a suite that fails when work is
completed punishes progress and would have blocked PR #11 for no reason.

**Provenance, as executable properties:**

| Property | Assertion |
| --- | --- |
| Normalisation is lossless | every `RECON_COLUMNS` value survives as `source_<column>` on all 79 fixture records |
| Nothing promotes without confirmation | no row is `ELIGIBLE_AFTER_HUMAN_CONFIRMATION` with `human_confirmation_required = false`; only `NOT_AN_OPERATIONAL_FACT` / `REFERENCE_ONLY` are exempt, and neither is promotable |
| Conflicts stay visible | every `CONFLICT_REQUIRES_HUMAN_REVIEW` record carries at least one conflict and is never promotable |
| **Unknown is not zero** | a row with `quantity: "0"` and `quantity_status: "unknown"` keeps a quantity-missing marker; the same row with `quantity_status: "stated"` does not |
| Unmapped provenance cannot be stored | mutating a real fixture row's `source_class` to `AI_INFERENCE_FROM_PHOTO` makes `analyseReconstructionPackage` throw `/unknown source_class/` |
| A promoted reconstruction keeps its provenance | `HistoricalReconstructionRecord` requires non-null `sourceClass`, `humanConfirmationRequired`, `classification` |

**Authority, preserved rather than restricted.** `hasCapability` accepts no division (arity 2), so no
capability can be narrowed to one division; the Chief of Operations reaches the union of its
`DivisionAccess` rows, and `DivisionAccess` is unique on `(userId, divisionId)`, never on `userId`.
Division scope fails closed (`{ divisionId: { in: [] } }` for an actor with no grants). Recording and
confirming are different capabilities: the Chief of Operations holds `asset:write` but not
`asset:verify`, and `verifyAsset` rejects them with `403` **before any query**, which is why these are
assertable without a database; a decision without a note is a `400`; a new asset cannot be created
already verified.

---

## 5. Verification, with live negative controls

Measured in this sandbox (node 24.22.3, npm 12.2.2, PostgreSQL not available).

| Command | Result |
| --- | --- |
| `npm run typecheck` | clean |
| `npm run test:unit` (baseline, unchanged by this diff) | **50 passed / 0 failed** |
| `npm run test:acceptance` | **24 passed / 0 failed** |
| live control 1: delete `model AuditEvent` from the real `prisma/schema.prisma` | **4 failed**, including `domain 15 (Auditability and data provenance) is declared PRESENT but measures PARTIAL: evidence no longer resolves -> models=AuditEvent` |
| restore `prisma/schema.prisma` | `sha256sum -c` **OK**; suite **24 passed** |
| live control 2: relax `verifyAsset`'s guard from `asset:verify` to `asset:write` | **1 failed** (`the verification service enforces that separation and demands evidence, before touching data`) |
| restore `src/lib/services/assets.ts` | `sha256sum -c` **OK**; suite **24 passed** |

**Two of my own controls were wrong on first run and the subject was right.** I asserted that every
register row requires human confirmation — false by design for non-facts and reference evidence — and
I built the unknown-quantity control on a `batches` row of type `stripping`, which always requires
`initialQuantity` regardless of quantity status. Both were corrected in the controls, not in the
product. The first draft would have made a correct pipeline look broken.

**A control that depended on a real model name was made hermetic.** The "a gap is mandatory" control
originally used `AuditEvent` as its resolving evidence, so the live control that removes `AuditEvent`
made it fail for the wrong reason. It now uses a synthetic corpus, so each control tests one property.

Database and e2e suites (`test:atomic`, `test:e2e`, `test:backup`) were **not run** here — no
PostgreSQL in this sandbox — and are unchanged by this diff. `validate.yml` runs them in CI.

---

## 6. Finding recorded, not repaired: Farm CI still cannot see its own database suites

Pulse 06 recorded that `ci.yml` and `validate.yml` run `prisma validate`, `generate`, `typecheck` and
unit tests only, so the atomicity tests are local evidence. Reading both files again this pulse:
`validate.yml` **does** run `test:atomic`, `test:e2e` and `test:backup` against a PostgreSQL 16 service
container, while `ci.yml` does not. So the narrower statement is true — the **fast** job cannot see
them — and pulse 06's flat statement is imprecise.

The gap that matters for this pulse: before it, **the acceptance surface had no execution site at
all**, because no suite existed. It now runs in both workflows. That is a wiring change to a gate that
already selects every pull request (`pull_request:` is declared bare in both files), not a new gate.

---

## 7. Gates

| Gate | Movement |
| --- | --- |
| G1 Architecture | none |
| G2 Implementation | none — no product behaviour changed; the suite measures what exists |
| G3 Security | **advanced (pinned)**: separation of duties between recording and confirming, mandatory evidence, and fail-closed division scope are now regression-tested rather than merely implemented |
| G4 Testing | **advanced**: 24 new nodes in Farm OS, wired into both workflows, with live negative controls |
| G5 CI | **closed for the measured heads** — see section 12 |
| G6 Integration | none — `BLOCKED` on an adapter, which does not yet exist for Farm OS |
| G7 Operational acceptance | **open** — no authorised identity has exercised a workflow; this suite asserts properties, not a completed production run |
| G8 Documentation | none |
| G9 Human acceptance | **OPEN** |
| G10 Commissioning | **OPEN** |

**Nothing is `DELIVERED`.** No merge occurred. PR #12 is a draft.

---

## 8. Blockers, re-ranked

1. **GOVERNANCE (human).** CONTRACT-01/02 remain unratified. Unchanged, and it gates every acceptance claim.
2. **HUMAN DISPOSITION OF THE MEDIA OS STACK.** Five open drafts (#12–#16), one of them a stacked
   chain. Nothing technical blocks them; the order and the merge are human acts.
3. **MISSING INTEGRATION ADAPTER FOR FARM OS.** The platform catalogue reports
   `adapter_state: "NOT_IMPLEMENTED"` for `rhema-farm-os`; Media OS has one on #14. This is the
   prerequisite for cross-product work and for G6.
4. **MISSING ACCEPTANCE DEPTH.** The domain contract, provenance and authority properties are now
   tested. What is still missing is per-domain *workflow* acceptance with authorised identities on a
   real database — criterion G7, and completion criteria 2 and 3 in their stronger reading.
5. **ENVIRONMENT (human).** Media OS Vercel Preview still has no `DATABASE_URL`.
6. **MISSING UNIVERSAL CAPABILITY.** Platform-owned project / task / approval projection. Needs a design decision.
7. **DOCUMENTATION / OPERATIONS.** No adapter runbook, no platform recovery procedure.

---

## 9. Next eligible bounded move

**Pulse 18 — the Farm OS read-only integration adapter (M6).** Rank 3, fully eligible, and it is the
only remaining item that advances the cross-product section of the directive without a human decision.

The reason M5 was unblocked at pulse 13 applies identically here: the controlled *write* mapping is what
CONTRACT-02 reserves, and a read-only adapter does not require it. Media OS #14 is the sibling to
mirror, and its shape is already reviewed. What M6 must prove, per directive section D3 and E:
organisation and division mapping, identity and role mapping, project and production discovery, task and
assignment visibility, asset and resource discovery, event and deliverable visibility, provenance
preservation, authorization enforcement, and revocation behaviour.

What must **not** happen: a fourth Farm OS draft stacked on #11 while #11 is unmerged, if that would put
two PRs on the same files; and no pulse may re-open the domain-contract design — it is now executable and
its floor semantics are the contract.

---

## 10. Register reconciliation — the item pulse 16 owed

Pulse 16 recorded three specific debts, and stated they close "when a human lands the composition and one
follow-up edit repoints the register". That condition is now met, so this pulse performs the edit rather
than restating the debt:

- **§1 pointer** — newest record is `pulses/PULSE-17.md`.
- **§5 index** — rows added for pulses 12–17.
- **§9 queue** — replaced by a measured inventory (section 1 above), and marked as such.

The register's header, §0 and the duplicated §7/§8 blocks are **superseded, not rewritten**: they are
history, and a pulse that rewrites 740 lines of another pulse's record destroys provenance. A dated
"superseded by pulse 17" note points at the authoritative section instead.

---

## 11. Directive section J report

```
PROGRAMME: Arkadia Ecosystem Integration Programme
PULSE:     17
SANDBOX:   fresh session; three canonical repositories re-read from GitHub, no state inherited
DELIVERABLE: Farm OS (Deliverable 3)
REPOSITORY: Arkadia-Oversoul-Prism/rhema-farm-os (implementation);
            Arkadia-Oversoul-Prism/Arkadia (this record + register reconciliation)
BASE SHA:  rhema-farm-os 241ae03cbc255985d68080d44a46b13ed4f5f78a
           Arkadia      bbf6e67a480377734d691d0b437d393d975c590b
FINAL SHA: the commit carrying this file and the register edit on
           prog/pulse-17-farmos-acceptance-01; rhema-farm-os branch head on PR #12 (a document
           cannot contain its own hash)
BOUNDED MOVE: make the directive's fifteen Farm OS domains and its seven provenance rules
              executable, in a suite the repository's gates actually run
IMPLEMENTATION: rhema-farm-os tests/acceptance/{domain-contract.ts,domain-coverage.test.ts,
              provenance.test.ts,authority.test.ts}; package.json test:acceptance; named step in
              ci.yml and validate.yml; plus this record and the register §1/§5/§9 repair in Arkadia
TESTS:        typecheck clean; unit 50/50 unchanged; acceptance 24/24
              live control 1 (model AuditEvent removed) -> 4 failed with the exact finding;
                restored byte-identically (sha256) -> 24 passed
              live control 2 (verifyAsset guard relaxed to asset:write) -> 1 failed;
                restored byte-identically (sha256) -> 24 passed
              database/e2e/backup suites NOT RUN (no PostgreSQL in this sandbox); unchanged by this diff
CI:           rhema-farm-os head e0f6b16: 4/4 checks pass (`validate` 2m20s incl. the database,
              e2e and backup suites plus the new acceptance step; `validate-and-test` 30s;
              Vercel; Vercel Preview Comments). The step log, not the job conclusion, carries
              `# tests 24 / # pass 24 / # fail 0`.
              Arkadia head 59b537fb (this record before this line): 7/7 checks pass.
              A commit that edits this file produces a new head; its gate must be read on the PR
PR:           rhema-farm-os #12 (draft, new); Arkadia register/record PR (draft, new)
EVIDENCE:     this file; the suite and its controls; the two live-control transcripts; the
              domain table re-derived from evidence (7 / 7 / 1, correcting pulse 06's 6 / 8 / 1)
GATES CLOSED: none at programme level. G3/G4 advanced and pinned.
GATES OPEN:   G1, G2 (projections, entitlement source, machine identity, Farm adapter),
              G3 (rate limiting, pen test, machine identity), G5 (this head, pending),
              G6, G7, G8, G9, G10
BLOCKERS:     contract ratification; the five Media OS drafts need human disposition; no Farm OS
              adapter; no per-domain workflow acceptance with real identities; Vercel Preview
              environment; universal entity projections; adapter runbook
NEXT PULSE:   Farm OS read-only integration adapter (M6), mirroring Media OS #14
AUTHORITY REQUIRED: merge of #12 and of the register/record PR; disposition of Media #12–#16 and
              Farm #7/#11; CONTRACT-01/02 ratification and the §15 approvals; entitlement-source,
              unattended-credential and rate-limit decisions; Vercel Preview configuration;
              every deployment, production data access and commissioning act
STATUS:       COMPLETE for the bounded move. The programme is not complete and nothing is
              DELIVERED or ACCEPTED.
```

---

## 12. CI, measured on the exact heads (not read from the job conclusion)

| Repository | Head | Checks |
| --- | --- | --- |
| `rhema-farm-os` | `e0f6b16` (PR #12) | **4/4 pass** — `validate` 2m20s, `validate-and-test` 30s, `Vercel`, `Vercel Preview Comments` |
| `Arkadia` | `59b537fb` (PR #828, this record before this subsection) | **7/7 pass** — full-history secret scan, the four `N-ATLAS external beta validation` jobs, provider forensics, root-doc deployment host |

**The step log was read, not the job conclusion.** For PR #12's `validate-and-test` the acceptance step
prints `# tests 24 / # pass 24 / # fail 0`, and `validate` — the job with the PostgreSQL 16 service —
ran the database, e2e and backup suites plus the same acceptance step. This matters in this programme
specifically: a green job that executed nothing is a recorded failure class in Arkadia, and the only
way to distinguish the two is to read the step.

**A commit that edits this file produces a new head.** The check list above is evidence about
`59b537fb`; the gate for the head that carries this paragraph must be read on the pull request. G5 is
claimed for the heads named here and for no others.

