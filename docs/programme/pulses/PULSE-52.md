# Pulse 52 — the only harvest Farm OS could hold was a reconstruction, and the audit that named the gap had gone stale

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 52
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Farm OS (Deliverable 3) — domain 11, production and harvest records
**Directive section J report:** section 8

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Every claim was re-read from GitHub.

| Claim inherited from pulse 51 / the register | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `3716ef77` | `git ls-remote --heads` | **confirmed** |
| Arkadia open drafts = #863–#866 stacked | `gh pr list --state open` | **stale** — **5** drafts; #867 (pulse 51's record) is a fifth, based on `main`, not on the stack |
| Media OS `main` = `df3dd60d`, red | `git ls-remote` | **confirmed**, unchanged |
| Farm OS `main` = `f8e10472`, red | `git ls-remote` | **confirmed**, unchanged |
| Farm #14 repair green | `commits/5aafa0ce.../check-runs` **and** `/status` | **confirmed** — `validate` and `validate-and-test` `success`, and the only commit status is `Vercel: success` |
| Media #20 / #21 unmerged | `gh pr list` | **confirmed** |

Two corrections, stated rather than silently applied: the Arkadia queue is **five** drafts, not four,
and #863–#866 are a **stack** (each PR's base is the previous head), so they cannot be merged in any
order. #867 is disjoint from the stack and touches only `docs/programme/`.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security / data integrity | **No — closed.** F-1/F-1b credential routes are repaired on `main` (pulse 51 re-read `api/key_routes.py`). |
| 2 | Contract ratification (CONTRACT-01/02) | **No** — owner authority. |
| 3 | Broken product pipelines | **No.** Both repairs (#20, #14) are green and unmerged. BLOCKED on human merge; nothing new to implement. |
| 4 | Missing universal capabilities | **No — occupied or blocked.** ABSENT rows 12/13 are #863's; PARTIAL row 8 is #864/#865; PARTIAL row 10 is the machine-identity owner decision; row 14's recovery half is #866. |
| 5 | Missing integration contracts | **No** — entitlement source and machine identity are owner decisions. |
| 6 | **Incomplete product workflows** | **Yes.** Seven Farm OS domains are `PARTIAL`; no open head touches the farm product source. |
| 7–8 | Acceptance tests, operations | Blocked behind rank 3 for a trustworthy verdict, or contended. |

Rank 6 was selected. The decisive fact is not that a domain was missing but *which* one mattered:
domain 11 is the only gap where the absence is a data-integrity problem rather than a missing
convenience. The single occurrence of "harvest" in the tree was the historical-import mapping of
`RECON_09_harvests_and_sales.csv`, so **every harvest the system could represent was a
reconstruction** and a harvest observed today had nowhere to go.

The register's own Farm entry was also stale, and this pulse measured it rather than repeating it:
the table said `7 PRESENT / 7 PARTIAL / 1 ABSENT` at `241ae03c`; the tree at `f8e10472` measures
**8 / 7 / 0**, because PR #11 merged the facilities register. See
[`evidence/pulse-52/measurements.txt`](../evidence/pulse-52/measurements.txt) for the per-domain table.

## 3. The bounded move

| Change | Path (`rhema-farm-os`) |
| --- | --- |
| Model + two enums | `prisma/schema.prisma` |
| Additive migration (no drops, no retypes) | `prisma/migrations/20261230120000_harvest_records/` |
| Quantity and provenance rules | `src/lib/harvest-validation.ts` |
| Totals that never mix unit or provenance | `src/lib/harvest-metrics.ts` |
| The domain: create, list, detail, human decision | `src/lib/services/harvests.ts` |
| Surfaces | `src/app/api/harvests/**/route.ts` |
| Tests | `tests/unit/harvest-records.test.ts`, `tests/atomicity/harvests.test.ts` |
| Domain contract, re-derived | `tests/acceptance/domain-contract.ts`, `domain-coverage.test.ts` |
| Audit inventory | `tests/unit/audit-coverage.test.ts` |
| Domain record | `docs/programme/DOMAIN-11-PRODUCTION-AND-HARVEST.md` |

The branch is based on **#14's head** (`5aafa0ce`), not on `main`: `main` `f8e10472` does not
typecheck, so a branch cut from it cannot produce a trustworthy verdict. Merge order is #14, then
this branch — and the order is load-bearing, because both edit
`tests/acceptance/domain-coverage.test.ts`.

## 4. What the invariants are, and why these ones

* **Unknown is not zero.** `quantity` is nullable and `quantityStatus` defaults to `UNKNOWN`.
  Coercing an unweighed harvest to `0` leaves the total unchanged while claiming a measurement
  nobody took. A value with no unit and a unit with no value are both refused.
* **A reconstruction never becomes production.** Three separate figures: `recordedByUnit`
  (everything), `primaryByUnit` (primary), `confirmedByUnit` (primary **and** human-confirmed). Only
  the last may be read as production.
* **A claim about the past must name its source.** `RECONSTRUCTED`/`IMPORTED`/`DERIVED` are refused
  without a `sourceRef`; an un-referenced reconstruction cannot be checked later without inventing
  its origin.
* **Nothing is born confirmed.** `verification` is server-owned — `strict()` rejects a request that
  carries it. Confirmation is a separate, audited, human act, and confirming twice is a `409`.
* **Tenancy is not division access.** `assertDivisionAccess` short-circuits for an administrator, so
  an administrator of a *different* organisation would pass it. Every read is additionally scoped to
  the actor's own organisation, and a foreign row is `404` — concealed, not refused.

## 5. Tests, controls and measurements

All measurements in [`evidence/pulse-52/measurements.txt`](../evidence/pulse-52/measurements.txt),
against a disposable `postgres:16` container.

| Measurement | Result |
| --- | --- |
| `prisma migrate deploy` on a fresh database | all migrations applied |
| `tsc --noEmit` | exit 0 |
| Harvest unit + atomicity | **8 passed** + **9 passed** |
| Whole unit suite | **152 passed**, 0 failed |
| Whole atomicity suite | **71 passed**, 0 failed |
| Acceptance suite | **9 passed**, 0 failed |
| End-to-end workflows | **15 passed**, 0 failed |
| `npm run build` | success; all three harvest routes in the manifest |

**Two live negative controls**, each planted at the definition so every call site inherits it, each
reverted byte-identically (`sha256sum --check` → `OK`):

| Control | Result |
| --- | --- |
| the unknown branch also added 0 and incremented `measuredRecords` | **1 failed / 7 passed** — exactly the unknown-not-zero node |
| the organisation predicate removed from `assertOwnOrganisation` | **1 failed / 8 passed** — exactly the cross-organisation node |

## 5a. Three defects this pulse found in its own work

Recorded because each was found by a measurement, not by review:

1. **The first cut leaked across organisations.** It used `assertDivisionAccess` alone, which
   returns immediately for `ADMIN`. The cross-organisation test failed with *"Missing expected
   rejection"*. Repaired by scoping every read to the actor's own `orgId`, concealing a foreign row
   with `404`. Same-organisation-wrong-division stays `403`, which is this repository's convention.
2. **The acceptance suite pinned a live domain's state.** `FARM_DOMAINS[2].state === "ABSENT"` meant
   that correctly closing the facilities gap would redden the positive control whose purpose is to
   prove closing a gap is safe. The control is now synthetic. This is the same test-side literal-pin
   class PR #14 repairs for its sibling node.
3. **A ternary audit action hid itself from the inventory.** `tests/unit/audit-coverage.test.ts`
   extracts `action: "<literal>"`, so `harvest.verify` / `harvest.dispute` computed by a ternary were
   invisible to the inventory that exists to catch an unaudited mutation. Both are now literals.

## 6. Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 Architecture | domain 11 had no model, no server path, no test | **present** — one division-scoped domain, no cross-product write |
| G2 Implementation | no harvest object at all | **implemented** — three routes build and appear in the manifest |
| G3 Security | n/a | **enforced** — least privilege, division scope, organisation concealment, audited mutations, server-owned verification |
| G4 Testing | no harvest test | **+17 nodes**, plus two live negative controls |
| G5 CI | — | **green on the exact commit** — at `3fccbadc` all three check-runs are `success` (`validate`, `validate-and-test`, `Vercel Preview Comments`) and the only commit status is `Vercel: success` |
| G6 Integration | read-only discovery per product | unchanged — this slice does not touch the adapter |
| G7 Operational acceptance | OPEN | **OPEN** — no authorised identity has exercised the workflow |
| G8 Documentation | domain record absent | **domain record added**; deployment/recovery runbooks unchanged |
| G9 / G10 | OPEN | OPEN — nothing is accepted or deployed |

**No programme gate was closed.** Domain 11 moves `ABSENT → IMPLEMENTED + TESTED`, which is not
`ACCEPTED`, not `DELIVERED` and not `COMMISSIONED`.

## 7. What this does not claim

- **No yield, forecast or cost derivation.** Domain 13 still has no `Forecast` model.
- **No attachment to equipment custody or sales orders**; a harvest is not yet consumable by
  domains 10 or 12.
- **No Arkadia One write.** Product-to-platform integration stays read-only until read-only
  acceptance is signed off; no adapter was extended here.
- **The other six PARTIAL domains are untouched** — canine pedigree records, the general inventory
  ledger, procurement, shifts, harvest forecasting and AI capture all remain recorded gaps.
- **Not merged, not deployed, not accepted.** The product branch is a draft based on an unmerged
  repair.

## 8. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
**PULSE:** 52
**SANDBOX:** fresh session; three repositories re-read before any mutation
**DELIVERABLE:** Farm OS (Deliverable 3) — domain 11, production and harvest records
**REPOSITORY:** `Arkadia-Oversoul-Prism/rhema-farm-os`
**BASE SHA:** `5aafa0ce9ae91f2fcf36458b6c7a48a1d73789b7` (farm #14 head; `main` `f8e10472` does not build)
**FINAL SHA:** `3fccbadc1a5e752adefdadc8a4282c02e2e1fb59`
**BOUNDED MOVE:** give Farm OS a primary-source harvest record with provenance, a human decision
gate and tenant concealment (directive §D.3 item 11), and re-derive the domain contract rows the
tree had moved past.
**IMPLEMENTATION:** `HarvestRecord` + two enums + additive migration; minor-unit-free exact quantity
with an explicit `UNKNOWN`; provenance classes with a mandatory `sourceRef` for non-primary records;
server-owned verification with an audited human decision; three routes; 17 test nodes; domain record.
**TESTS:** 8 + 9 harvest nodes; 152 unit; 71 atomicity; 9 acceptance; 15 e2e; `tsc` clean; build
success. Two negative controls reddened exactly one node each.
**CI:** at `3fccbadc` — `validate`, `validate-and-test` and `Vercel Preview Comments` all
`success`; the only commit status is `Vercel: success`. Green on the exact submitted commit.
**PR:** `rhema-farm-os` **#15**, draft, base `fix/farmos-proof-script-typecheck-01` (merge after #14).
**EVIDENCE:** [`evidence/pulse-52/measurements.txt`](../evidence/pulse-52/measurements.txt); the
product repository carries `docs/programme/DOMAIN-11-PRODUCTION-AND-HARVEST.md`.
**GATES CLOSED:** none.
**GATES OPEN:** G6 unchanged (deployed leg unmeasured); G7 no authorised identity; G8 partially —
no deployment or recovery runbook covers harvest records; G9 and G10 open; CONTRACT-01/02
unratified. G5 is green for the farm product slice only.
**BLOCKERS:** human merges (#863→#866 stack, #867; Media #20 then #21; Farm #14 then #15);
CONTRACT-01/02 ratification; the entitlement-source and machine-identity decisions; Firebase
token-signature verification; no commissioning authority.
**NEXT PULSE:** rank 6 remains eligible and the remaining Farm OS domains are all one model plus one
route plus one test away. Take **domain 7 — inventory and stock** (`InventoryItem` + an `inventory`
route): it is the widest operational hole left (stock exists only for feed ingredients and assets),
and no open head touches it. If a merge lands first, prefer the Farm OS acceptance suite tied to the
domain list, because the audit rule now holds for nine domains and that claim should be verified by
a suite rather than by this pulse's prose.
**AUTHORITY REQUIRED:** human merges; contract ratification; entitlement-source and machine-identity
decisions; any deployment or commissioning act.
**STATUS:** COMPLETE for the bounded move (branch pushed, tested, with controls). Not merged, not
deployed, not accepted.
