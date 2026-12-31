# Pulse 53 — the farm could count feed and milled product but not the gloves it holds

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 53
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Farm OS (Deliverable 3) — domain 7, inventory and stock
**Directive section J report:** section 8

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Every claim was re-read from GitHub, with the full 40-character
SHA wherever a revision was involved.

| Claim inherited from pulse 52 / the register | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `3716ef77` | `gh api .../commits/main` | **confirmed** `3716ef77bebfd3b60b75a3745cc0af6b1e96f634` |
| Arkadia open drafts = #863–#866 stacked, #867, #868 | `gh pr list --state open` | **confirmed** — 6 drafts: `#863 → #864 → #865 → #866` (a stack), `#867` and `#868` based on `main` |
| `main` CI | `commits/3716ef77…/check-runs` (full SHA) | **17 `success`, 1 `skipped`, 0 failed, 0 cancelled** |
| Media OS `main` = `df3dd60d`, red | `gh api .../commits/main`, `check-runs` | **confirmed** — `Typecheck, lint, tests, build` and `validate` both `failure` |
| Farm OS `main` = `f8e10472`, red | same | **confirmed** — `validate-and-test` and `validate` both `failure`; `backup` success |
| Media #20/#21, Farm #14/#15 unmerged | `gh pr list`, `baseRefName` | **confirmed** — #21 is based on #20's branch, #15 on #14's branch |
| F-1 / F-1b closed | `gh pr view 852 856` | **confirmed merged** `77f80082` (15:25:43Z) and `58134ab9` (15:28:00Z) |

No correction to the register's pulse-52 reading was needed this pulse: all seven claims held.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security / data integrity | **No — closed.** F-1 and F-1b are merged. F-2 (dev-mode unsigned identity) needs a Firebase service account and an operator decision, not code. |
| 2 | Contract ratification (CONTRACT-01/02) | **No** — owner authority. |
| 3 | Broken product pipelines | **No.** Both repairs (#20, #14) are green at their heads and unmerged. BLOCKED on human merge; a branch cut from a red `main` cannot produce a trustworthy verdict. |
| 4 | Missing universal capabilities | **No — occupied.** Rows 12/13 are #863's, row 8 is #864/#865, row 14's recovery half is #866, row 10 is the machine-identity owner decision. |
| 5 | Missing integration contracts | **No** — the entitlement source and machine identity are owner decisions. |
| 6 | **Incomplete product workflows** | **Yes.** Six Farm OS domains measured `PARTIAL`, and no open head touches the farm product source. |
| 7–8 | Acceptance tests, operations | Blocked behind rank 3 for a trustworthy verdict, or contended. |

Rank 6 was selected. Pulse 52 recommended domain 7 by name; this pulse re-derived the table rather
than repeating it, and measured the same gap at a revision two commits further on:

```
7. Inventory and stock
   declared=PARTIAL measured=PARTIAL found=5/7 ABSENT: models=InventoryItem routes=inventory
```

The decisive fact is *where* the gap bites. `StockMovement` keys off `Ingredient` or
`FinishedGood`, so stock existed only as a side effect of feed and milling; an asset row tracks
custody, not quantity. A farm could therefore record how much feed it holds and not how much
packaging, diesel, gloves or spare parts it holds — the ordinary consumables of running the site
had no register at all.

## 3. The bounded move

### The register append conflicts with both sibling pulses, and that is measured

Three open PRs now append a section to the same register: `#867` (§16, pulse 51), `#868` (§13,
pulse 52) and this one (§17). Each appends at end-of-file, so each pair collides on that single
hunk. Measured with `git merge --no-commit --no-ff` in a detached worktree:

| Pair | Unmerged files |
| --- | --- |
| `#867` × `#869` | **1** — `docs/programme/ARK-ECOSYSTEM-001-REGISTER.md`, no others |
| `#868` × `#869` | **1** — `docs/programme/ARK-ECOSYSTEM-001-REGISTER.md`, no others |

The resolution is a union: keep §11, §12, §13, §16 and §17 in that order. Nothing is superseded by
another pulse's section — they measure different things — so no merge resolution needs a judgement
call beyond "keep all of them". Recording it here so the merge does not have to rediscover it, and
so the next pulse does not read the conflict as a real disagreement.

The append was deliberately **not** renumbered to 13 or 16 and section 12 was left byte-identical:
renumbering another pulse's section would rewrite a measurement this pulse did not take, which is
exactly the defect this register already carries.

| Change | Path (`rhema-farm-os`) |
| --- | --- |
| Two enums, two tables | `prisma/schema.prisma` |
| Additive migration (no drops, no retypes) | `prisma/migrations/20261230180000_inventory_and_stock/` |
| Quantity, unit and provenance rules | `src/lib/inventory-validation.ts` |
| Derived balance, confirmed balance, reorder status | `src/lib/inventory-metrics.ts` |
| The domain: item, ledger, human decision | `src/lib/services/inventory.ts` |
| Six operations | `src/app/api/inventory/**/route.ts` |
| 13 unit + 12 atomicity nodes | `tests/unit/inventory-stock.test.ts`, `tests/atomicity/inventory.test.ts` |
| Domain table: domain 7 → `PRESENT`, floor 9 → 10 | `tests/acceptance/domain-contract.ts`, `domain-coverage.test.ts` |
| Audit-action inventory | `tests/unit/audit-coverage.test.ts` |
| Domain record | `docs/programme/DOMAIN-07-INVENTORY-AND-STOCK.md` |

The branch is based on **#15's head** (`3fccbad`), not `main`: `main` does not typecheck, so a
branch cut from it cannot produce a trustworthy verdict. Merge order is #14 → #15 → this branch.

## 4. The design decision, and why it is not cosmetic

**The item has no quantity column.** The balance is the sum of the item's movements, computed on
read. A stored balance has to be maintained by every write path, and the first path that forgets
reports stock the farm does not have; it also cannot answer "what did we hold in November?"
without a second history table. So a correction is a new `ADJUSTMENT` row, never an overwrite. A
guard asserts the live column set (`information_schema.columns`) so a later change cannot quietly
add one back.

The recorded invariants, each with a node:

| Invariant | Mechanism |
| --- | --- |
| the kind carries the sign | `RECEIPT`/`SURPLUS` add, `ISSUE`/`ADJUSTMENT` subtract; an unknown kind throws rather than summing as nothing |
| no movements is not a counted zero | `balanceBasis: "NO_MOVEMENTS"`, `neverMovedCount` in the list summary |
| no reorder policy is not a policy of zero | `belowReorder: null`, excluded from the filter, counted as `withoutPolicyCount` |
| a derived balance is not a confirmed balance | `balance` vs `verifiedBalance` (human-confirmed only) |
| stock is exact or refused | `0.0004` rejected, not rounded to `0.000` or `0.001` |
| a unit that differs cannot join a balance | unit is server-owned; a mismatch is refused, never converted |
| a reconstruction must name its source | `RECONSTRUCTED`/`IMPORTED`/`DERIVED` require `sourceRef` |
| a human decision is the only confirmation | `verification` starts `PENDING`; verify/dispute written as audit literals |
| append-only, audited in the same transaction | `withAudit` rolls the movement back if its audit event fails |

Tenancy: `assertDivisionAccess` short-circuits for an org-wide role, so every read is *also* scoped
to the actor's own organisation and an outsider gets `404` rather than `403` — the record's
existence is not disclosed. A movement is addressable only through the item that owns it.

## 5. Tests, controls and measurements

All measurements in [`evidence/pulse-53/measurements.txt`](../evidence/pulse-53/measurements.txt),
taken against a disposable `postgres:17` container started with `sudo dockerd` (the daemon is not
running by default in this sandbox).

| Measurement | Result |
| --- | --- |
| `npx prisma validate` | valid |
| `npm run typecheck` | exit 0 |
| `npm run test:unit` | **165 passed** (152 before this branch + 13) |
| `npm run test:acceptance` | **24 passed** |
| `npm run test:atomic` | **83 passed** (71 before + 12) |
| `npm run build` | success |
| domain tally | `9/6/0` → **`10/5/0`** |

### CI on the exact head

`rhema-farm-os` CI is not merely green at `84fa66c3dcbfd5db810280b72077d3bb13193811` — the steps
are individually green, which is what distinguishes execution from a job conclusion. Run
`52677280636`, job `validate`, **15 of 15** steps `success`, including:

| Step | Conclusion |
| --- | --- |
| `Apply and verify every checked-in Prisma migration` | success — the new migration applies to a real PostgreSQL 16 |
| `npm run typecheck` | success |
| `npm run build` | success |
| `npm run test:unit` | success — log reads `# tests 165 / # pass 165 / # fail 0` |
| `npm run test:acceptance` | success |
| `npm run test:atomic` | success — log reads `# tests 83 / # pass 83 / # fail 0` |
| `npm run test:e2e` | success — log reads `# tests 15 / # pass 15 / # fail 0` |
| `npm run test:backup` | success |

The counts were read from the step logs, not inferred from the job conclusion: a green job that
executed zero tests is a defect this programme has recorded before. Arkadia `#869` is green on all
**7** of its check-runs.

**Four live negative controls**, each planted at the definition so every call site inherits it,
each reverted byte-identically (`sha256sum -c` → `OK`):

| Control | Reddened |
| --- | --- |
| `signedQuantity` returns `+quantity` for decreasing kinds | 3 unit + 1 atomicity node — the sign and both balance assertions |
| `assertProvenanceIsTraceable` removed from `recordMovement` | 1 node — the reconstructed-movement assertion only |
| `reorderStatus(null, …)` returns `belowReorder: false` | 1 node — the "no policy is not zero" assertion |
| movement/item ownership check disabled | 1 node — the "addressable only through its item" assertion |

Each control reddened a different, small set. A control that reddened everything or nothing would
have measured the wrong thing.

## 6. Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 Architecture | domain 7 declared `PARTIAL` with a gap nobody could action | **closed for the domain** — register, rules, metrics, service and routes; no cross-product write |
| G2 Implementation | no item register; stock only as a feed/milling side effect | **implemented** — six routes, `/api/inventory` in the build manifest |
| G3 Security | n/a (no domain) | **enforced** — `ops:write`/`ops:read`, division scope plus organisation scope, concealment as `404`, audited mutations |
| G4 Testing | no inventory test | **+25 nodes** (13 unit + 12 atomicity), four negative controls; executed in CI, not only locally |
| G5 CI | — | **green on the exact head** `84fa66c`: 3/3 checks, `validate` 15/15 steps, migration applied to PostgreSQL 16, unit/acceptance/atomic/e2e/backup all `success` |
| G6 Integration | read-only discovery per product | unchanged — this slice does not touch the adapter |
| G7 Operational acceptance | OPEN | **OPEN** — no authorised identity has exercised the workflow |
| G8 Documentation | domain record absent | **domain record added**; deployment/recovery runbooks unchanged |
| G9 / G10 | OPEN | OPEN — nothing is accepted or deployed |

**No programme gate was closed.** Domain 7 moves *evidence-absent* → `IMPLEMENTED + TESTED`, which
is not `ACCEPTED`, not `DELIVERED` and not `COMMISSIONED`.

## 7. What this does not claim

- **No procurement link.** A `RECEIPT` names no purchase order, no invoice and no cost. Domains 8
  and 10 own those; joining them is a follow-on, not a hole this slice fills.
- **No unit conversion, lot/expiry tracking, bin or warehouse location, barcode.**
- **No UI surface.** API and suites only, matching domain 11's slice shape. An operations page is
  a separate slice, and the directive's G2 is satisfied by a working server path rather than by a
  screen.
- **No Arkadia One write.** Product-to-platform integration stays read-only until read-only
  acceptance is signed off; no adapter was extended here.
- **Not merged, not deployed, not accepted.** Merge order is #14 → #15 → this branch, and every one
  of those merges is a human act.

## 8. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
**PULSE:** 53
**SANDBOX:** fresh session; three repositories re-read before any mutation
**DELIVERABLE:** Farm OS (Deliverable 3) — domain 7, inventory and stock
**REPOSITORY:** `Arkadia-Oversoul-Prism/rhema-farm-os`
**BASE SHA:** `3fccbadc1a5e752adefdadc8a4282c02e2e1fb59` (PR #15 head; `main` `f8e10472` does not build)
**FINAL SHA:** `84fa66c3dcbfd5db810280b72077d3bb13193811` (the branch head; a commit cannot contain
its own hash)
**BOUNDED MOVE:** implement the widest remaining `PARTIAL` Farm OS domain (directive §D.3 item 7)
as a ledger rather than a stored balance, with server-enforced authorization and a human
confirmation step.
**IMPLEMENTATION:** `InventoryItem` + `InventoryMovement` + two enums; additive migration; exact
quantity, unit and provenance rules; derived balance and confirmed balance; reorder status with a
nullable policy; six routes; 25 test nodes; domain record.
**TESTS:** 165 unit passed; 24 acceptance passed; 83 atomicity passed; `tsc` exit 0; `prisma
validate` valid; `next build` success. Four live negative controls, each reverted byte-identically.
**CI:** **green on the exact head** `84fa66c3dcbfd5db810280b72077d3bb13193811` — 3/3 checks
(`validate`, `validate-and-test`, `Vercel Preview Comments`), and `validate` is 15/15 steps
`success` with the reads `unit 165 pass`, `atomic 83 pass`, `e2e 15 pass` taken from the step logs.
The Arkadia record PR `#869` is green on 7/7.
**PR:** `rhema-farm-os` **#16**, draft, base `feat/farmos-harvest-records-01` (merge after #14, #15).
**EVIDENCE:** `docs/programme/evidence/pulse-53/measurements.txt`; the product repository carries
`docs/programme/DOMAIN-07-INVENTORY-AND-STOCK.md`.
**GATES CLOSED:** none.
**GATES OPEN:** G5 UNKNOWN at head; G6 unchanged; G7, G8 (partially), G9, G10 open; CONTRACT-01/02
unratified.
**BLOCKERS:** human merges (#863→#866 stack, #867, #868; Media #20 then #21; Farm #14 then #15 then
#16); CONTRACT-01/02 ratification; the entitlement-source and machine-identity decisions; Firebase
token-signature verification; no commissioning authority.
**NEXT PULSE:** rank 6 stays eligible and the remaining Farm OS `PARTIAL` domains are all one model
plus one route plus one test away. Take **domain 9 — workforce and operational responsibilities**
(`Shift` + a `shifts` route): it is the only remaining gap where the absence is an *authority*
problem rather than a convenience, because a roster is how an operational responsibility becomes
someone's to discharge, and no open head touches it. If a product merge lands first, prefer the Farm
OS acceptance suite tied to the domain list, since the audit rule now holds for ten domains and that
claim should be verified by a suite rather than by this pulse's prose.
**AUTHORITY REQUIRED:** human merges; contract ratification; the entitlement-source and
machine-identity decisions; any deployment or commissioning act.
**STATUS:** COMPLETE for the bounded move (branch pushed, tested, with four controls). Not merged,
not deployed, not accepted.
