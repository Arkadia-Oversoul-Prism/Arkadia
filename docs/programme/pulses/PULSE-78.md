# Pulse 78 — Farm domain 5 was a third of a canine operation, and the shortfall was a record nothing could check

## 1. Pulse-start re-verification

Read from GitHub before any mutation, not carried over from pulse 77's record.

| Fact | Value |
| --- | --- |
| Arkadia `main` | `3716ef77bebfd3b60b75a3745cc0af6b1e96f634` (`git ls-remote origin main`) |
| Arkadia open PRs | **31** (`#863`–`#893`) |
| church-media-os open PRs | **10** (`#20`–`#29`) |
| rhema-farm-os open PRs | **11** (`#14`–`#24`) |
| Farm composition head (#24) | `ea7d10c` — green: typecheck 0, unit 242, acceptance 24, atomicity 149, e2e 16 |

`main` has still not moved since pulse 46, so it remains **32 pulses behind** the programme.
Pulse 77's queue figures (#863–#892, 9 media, 11 farm) are superseded by this reading: one
Arkadia head (#892) and one media head (#29's own self-reference) differ by counting the
pulse's own PR.

**A disposition checked because it looked anomalous.** Pulse 46's queue (`#851`–`#861`) is gone
from the open list while `main` has not advanced. Every one of `#852`–`#862` reports
`state=closed, merged=true`; `#862`'s merge produced `3716ef77`. So the disappearance is a
**merge**, and F-1/F-1b are closed on `main` at source level. Reading "not open and main not
moved" as "closed unmerged" would have been wrong, and would have re-opened a rank-1 security
slice that is in fact done.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security — F-1 / F-1b | **No — closed on `main`.** Verified above, not assumed. |
| 2 | Architectural dependencies — CONTRACT-01/02 ratification | No — owner authority. |
| 3 | **Broken pipelines** — both product `main`s red | **No.** Repairs exist (media `#20`, farm `#14`), are green, and are unmerged. BLOCKED on human merge. |
| 4 | Missing universal capabilities — six unbound entities (`Person`, `Asset`, `Resource`, `Production`, `Event`, `Deliverable`) | **No, on inspection.** Each would need a platform-side store that does not exist, which is a CONTRACT decision, not a slice. That is why 30 pulses have not taken it; taking it would be scope expansion dressed as progress. |
| 5 | Missing integration proofs | Occupied — pulse 46 and its successors. |
| 6 | **Incomplete product workflows — Farm OS domains 5, 9, 13 `PARTIAL`** | **Yes.** Product-owned: no contract amendment, no human authority, and the gap is named by the repository's own executable audit. |
| 7–8 | Acceptance suites, ops docs | Blocked by rank 3 or contended. |

Rank 6, domain 5, was selected. The decisive fact is not that the gap existed — the register has
carried it for seventy pulses — but that its own stated form made it obvious what was missing:

> No pedigree, certification or training records; only species, breeding and movement

## 3. The bounded move

A dog could be recorded, moved and bred. Nothing about it could be **asserted**, and nothing
about an assertion could be **checked**. For a canine operation that is the product.

`AnimalCertificate` records a pedigree, registration, health, vaccination or training claim
about one animal, with the document's provenance beside it. The load-bearing rule is the
distinction the directive itself insists on: **a claim is not a confirmation.**

| Change | Path (`rhema-farm-os`) |
| --- | --- |
| three enums + one model, additive | `prisma/schema.prisma`, `prisma/migrations/20270102120000_canine_certificates/` |
| pure rules (7 decisions) | `src/lib/canine-validation.ts` |
| service + read model | `src/lib/services/canine.ts` |
| three routes | `api/animals/[id]/certificates`, `…/certificates/[certificateId]/verify`, `…/canine-profile` |
| guard, 16 nodes | `tests/unit/canine-certificates.test.ts` (new) |
| guard, 21 nodes | `tests/atomicity/canine-certificates.test.ts` (new) |
| domain 5 `PARTIAL → PRESENT`, floor 12 → 13 | `tests/acceptance/domain-contract.ts`, `domain-coverage.test.ts` |
| the three actions enter the audit inventory | `tests/unit/audit-coverage.test.ts` |

## 4. What the implementation enforces

- A recorded certificate is `PENDING` and reports `current: false`. Recording is not confirming.
- Only a holder of `asset:verify` may decide it, and **the recorder cannot decide their own
  claim** — the same separation the procurement approval and the harvest decision already use.
- `VERIFIED` and `REJECTED` are terminal. Verifying a refusal would void the refusal, so a
  re-claim is a new row rather than a reversal.
- A `PEDIGREE` or `REGISTRATION` claim cannot be verified without **document** evidence **and**
  the registry's own reference. An issuer's name is not evidence that the issuer said it.
- Expiry is **derived from the clock**, never stored: a lapsed verification stops reading as
  current without anyone writing to the row.
- `GET /api/animals/{id}/canine-profile` reports every absent claim as `UNKNOWN`. No pedigree
  certificate means the pedigree is unknown — not `false`, not "not pedigreed" — and absent
  parentage means lineage is unknown, not "no sire". This is the directive's "unknown is not
  zero" rule implemented rather than quoted.

## 5. Tests, controls and CI

Measured on the final tree, base `ea7d10c` → head `3769966`:

| Command | Base | Head |
| --- | --- | --- |
| `npx tsc --noEmit` | 0 | **0** |
| `npm run test:unit` | 242 | **258** |
| `npm run test:acceptance` | 24 | **24** |
| `npm run test:atomic` | 149 | **170** |
| `npm run test:e2e` | 16 | **16** |
| `npm run build` | 0 | **0** (`Compiled successfully`) |

Migration drift: `prisma migrate diff --from-url … --to-schema-datamodel` emits the
**pre-existing** aquaculture `DROP CONSTRAINT` / `RENAME INDEX` shadow-database churn and **0**
`AnimalCertificate` statements, so the migration is complete as well as additive.

Three negative controls, each applied at the rule's **definition** and restored byte-identically
(`sha256sum -c` → OK): C1 `assertSeparateVerifier` → exactly 2 nodes; C2
`assertDocumentedClaim` → exactly 3 nodes; C3 `deriveState` → **1 node on first run, 2 after the
repair below**.

**C3 changed the deliverable rather than confirming it.** It reddened only its unit node,
because no database-level test pinned derived expiry — the atomicity test asserted that a
*pending* row stayed pending, which is a different property. A lapse test was added (verify
while current, move `expiresAt` into the past on the row itself, assert the decision is still
`VERIFIED` while the state reads `EXPIRED` and `current` is `false`), and C3 then reddened both.
A control that only ever confirms is a control that was not looking.

Two further defects were caught by an existing guard rather than by review. The audit-action
inventory is derived by scanning for **literal** audit actions, so a computed action would have
hidden both decision events from it — the service now emits two literal actions. And an early
draft of a *comment* containing that literal pattern was reported as a phantom audit action,
which is the same class pulse 57 hit; the comment was reworded, not the scanner.

## 6. Gates

| Gate | State |
| --- | --- |
| G1 architecture | advanced — additive schema, product-owned domain, no new dependency |
| G2 implementation | advanced — real routes, real service, real migration |
| G3 security | advanced — capability + division access, tenancy concealed as 404, separation of duties |
| G4 testing | advanced — 37 new nodes, 21 of them against a real database |
| G5 CI | **VERIFIED at Farm `3769966`** — `validate` 20/20 and `validate-and-test` 12/12, both success; new nodes present in the step log |
| G6 integration | unchanged — deployed leg still unmeasured |
| G7 operational acceptance | **open** — the actors are fixtures, not authorised operators |
| G8–G10 | open |

No gate was closed.

## 7. What this does not claim

- **Farm OS is not complete.** The table is **13 PRESENT / 2 PARTIAL / 0 ABSENT**. Domains 9
  (workforce, roster, competencies) and 13 (reporting and forecasting) remain `PARTIAL`.
- **The branch is not off `main`.** Farm `main` (`f8e10472`) is red and its repairs are
  unmerged, so a branch off `main` cannot produce a trustworthy verdict. It is stacked on `#24`
  (`ea7d10c`), itself on the `#23` composition. Merge order is **#23 → #24 → #25**.
- **No merge, no deployment, no production data mutation, no credential change, no acceptance.**
  The database was a disposable PostgreSQL 17 container, dropped with the container.

## 8. Queue state at the end of this pulse (measured)

| Repository | `main` | Open drafts | Note |
| --- | --- | --- | --- |
| Arkadia | `3716ef77` | **31** (`#863`–`#893`) + this branch | unchanged; `main` 32 pulses behind |
| church-media-os | `df3dd60d` | **10** (`#20`–`#29`) | `main` red; `#20` green |
| rhema-farm-os | `f8e10472` | **11** (`#14`–`#24`) + **#25** this pulse | `main` red; `#14` green |

The Farm queue is not linear: `#21` and `#22` are siblings off `main`, `#23` is the composition
and `#24` sits on it. A new Farm slice therefore has exactly one place to go — the top of that
stack — and taking it anywhere else would be a competing branch on the same repository.

## 9. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
**PULSE:** 78
**SANDBOX:** fresh session; three repositories re-read before any mutation
**DELIVERABLE:** Farm OS (Deliverable 3) — domain 5, canine operations
**REPOSITORY:** `Arkadia-Oversoul-Prism/rhema-farm-os` (code); this repository (record)
**BASE SHA:** `ea7d10c` (Farm `#24` head); Arkadia `main` `3716ef77` untouched
**FINAL SHA:** Farm `376996639cc087425f8b59810e99bd4da8119338` (PR #25)
**BOUNDED MOVE:** close Farm OS domain 5's recorded gap — pedigree, certification and training
records — with claim-versus-confirmation enforced, and advance the domain to `PRESENT` in the
executable contract.
**IMPLEMENTATION:** one additive model and migration, seven pure rules, one service with a
`UNKNOWN`-honest read model, three routes, two guard files (37 nodes), the contract and floor
advance, three audit actions registered.
**TESTS:** unit 242 → 258; acceptance 24; atomicity 149 → 170; e2e 16; typecheck 0; build 0;
migration drift 0 `AnimalCertificate` statements; three negative controls.
**CI:** **VERIFIED green at the exact Farm head** `3769966` — `validate` (`validate.yml`,
20/20 steps, includes `test:atomic` and `test:e2e`) and `validate-and-test` (`ci.yml`, 12/12
steps) both `success`; 3/3 check-runs green. Read from the **step log**, not the conclusion:
`ok 73 - the person who recorded a claim cannot verify it` and `ok 80 - a verification granted
while current stops reading as current once the certificate lapses` appear in the `validate` log.
Both runs were needed: `ci.yml` runs only typecheck + unit + acceptance, so the 21 database nodes
are executed by `validate.yml` alone and a green `validate-and-test` says nothing about them.
Artifact: `evidence/pulse-78/ci-read.txt`.
**PR:** `rhema-farm-os` **#25** (draft, stacked on #24); this branch (draft, stacked on #893)
**EVIDENCE:** `docs/programme/evidence/pulse-78/`
**GATES CLOSED:** none
**GATES OPEN:** G5 UNKNOWN at head; G6 deployed leg unmeasured; G7, G8, G9, G10 open;
CONTRACT-01/02 unratified; Farm domains 9 and 13 `PARTIAL`.
**BLOCKERS:** rank 3 (both product `main`s red, repairs unmerged — human merge); rank 2
(contract ratification); rank 4 (six universal entities need a CONTRACT decision, not a slice).
**NEXT PULSE:** Farm domain 13 (reporting and forecasting) — "daily reports and summaries only;
no forecast path at all" — stacked on this head, *or* domain 9 (workforce, roster, competencies)
if a shift roster is judged the larger operational hole. Both are product-owned and neither waits
on a human.
**AUTHORITY REQUIRED:** human merges (the 31-head Arkadia queue, media `#20`–`#29`, farm
`#14`–`#25` in stack order); ratification of CONTRACT-01/02; the entitlement-source and
machine-identity decisions; any deployment, data mutation or commissioning act.
**STATUS:** COMPLETE (the bounded move landed on a branch, tested, with controls). Not merged,
not deployed, not accepted.
