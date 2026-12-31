# Pulse 57 — the farm could buy nothing, and the audit that said so was three weeks old

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 57
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Farm OS (Deliverable 3) — domain 8, procurement and suppliers
**Directive section J report:** section 9

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Every claim was re-read from GitHub, with the full
40-character SHA wherever a revision was involved.

| Claim inherited from the register (§12, pulse 46) | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `accd44b8` | `git log`, `gh api .../commits/main` | **stale** — `main` is `3716ef77bebfd3b60b75a3745cc0af6b1e96f634` (pulse 46's own merge, #862) |
| Arkadia open drafts = **12** (#851–#861) | `gh pr list --state open` | **stale** — **10** drafts (#863–#872) |
| Arkadia `main` CI | `commits/3716ef77…/check-runs` (full SHA) | **confirmed** — 17 `success`, 1 `skipped`, 0 `failure` |
| Media OS `main` = `df3dd60d`, red | `gh api .../commits/main` | **confirmed**, and open drafts are **5** (#20–#24), not 1 |
| Farm OS `main` = `f8e10472`, red | same | **confirmed**, and open drafts are **3** (#14–#16), not 1 |
| Farm stack `main → #14 → #15 → #16` | `pulls/{14,15,16}.baseRefName` + heads | **confirmed** — `5aafa0c` → `3fccbad` → `84fa66c` |

Two corrections to the register, stated rather than silently applied. First, §12 is a pulse-46
snapshot: pulses 47–56 are **ten unmerged drafts**, so the canonical capability and domain tables
on `main` are nine pulses behind the work that exists. Second, and not previously recorded:

**Two queued heads are red, and neither is red for a reason in the tree.**
`commits/<head>/check-runs` on #865 (`b038fdf`) reports 3 failures and #867 (`0175257`) reports 2.
All five are the external N-ATLAS beta jobs (`bundle-beta-evidence`, `beta-beta-01-english`,
`beta-beta-02-hausa`). The failing step is `Run external N-ATLAS inference and build evidence`, and
the job log reads:

```
"status": "FAILED",
"event": "RUN_FAILED", "reason": "external runtime did not return usable inference", "errors": []
```

`errors` is empty: the provider produced no response at all. That is the live external boundary,
not a repository defect, and it is not repairable by a code change. Every remaining check on both
heads is `success`. The queue is therefore **tree-green and provider-red**, which is a different
classification from "broken" — and it must not be read as "ready to merge" either.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security / data integrity | **No — closed.** F-1 and F-1b are merged (`77f80082`, `58134ab9`). F-2 (dev-mode unsigned identity) is a Firebase/operator decision, not code. |
| 2 | Contract ratification (CONTRACT-01/02) | **No** — owner authority. |
| 3 | Broken product pipelines | **No.** Both repairs (#20, #14) are green at their heads and unmerged. BLOCKED on a human merge; a branch cut from a red `main` cannot produce a trustworthy verdict. |
| 4 | Missing universal capabilities | **No — occupied.** Rows 12/13 are #863's, row 8 is #864/#865, row 14's recovery half is #866; the machine-identity row is an owner decision. |
| 5 | Missing integration contracts | **No** — the entitlement source and machine identity are owner decisions (CONTRACT-02 §4.2, §13). |
| 6 | **Incomplete product workflows** | **Yes.** Four Farm domains measure `PARTIAL`; no open head touches the farm product source, and the audit that describes them is pulse 06's. |
| 7–8 | Acceptance tests, operations | Blocked behind rank 3 for a trustworthy verdict, or contended. |

Rank 6 was selected, and the slice was chosen from a **re-derived** table rather than from the
register's pulse-06 prose. The repository ships the audit as an executable contract
(`tests/acceptance/domain-contract.ts`, 15 claims, `measure()` resolved from
`prisma/schema.prisma` + the route tree + the test tree), so the table was read from the tree at
the stack head:

```
 8. Procurement and suppliers: declared PARTIAL, measured PARTIAL
    (absent: routes=procurement/purchase-orders)
```

`Supplier` resolved; `PurchaseOrder` did not exist; the `procurement/purchase-orders` route did not
exist. Domain 7's own record names what that costs:

> **No procurement link.** A `RECEIPT` names no purchase order, no invoice and no cost.

The farm could hold 400 litres of diesel and answer none of: ordered by whom, approved by whom,
against which order, at what price.

## 3. The bounded move

One product domain, one repository, plus the surfaces that make it operable.

| Change | Path (`rhema-farm-os`) |
| --- | --- |
| Three models + one enum, plus a nullable FK on `InventoryMovement` | `prisma/schema.prisma` |
| Additive migration (1 enum, 3 tables, 1 column, 6 indexes, 7 FKs) | `prisma/migrations/20261231120000_procurement_and_suppliers/` |
| Exactness, transitions, separation of duties, over-receipt rules | `src/lib/procurement-validation.ts` |
| Derived line and order progress | `src/lib/procurement-metrics.ts` |
| Engagement, order, decision, abort, receipt | `src/lib/services/procurement.ts` |
| Eight operations | `src/app/api/procurement/**/route.ts` |
| 16 unit + 20 atomicity nodes | `tests/unit/procurement-derivation.test.ts`, `tests/atomicity/procurement.test.ts` |
| Domain table: domain 8 → `PRESENT`, floor 10 → 11 | `tests/acceptance/domain-contract.ts`, `domain-coverage.test.ts` |
| Audit-action inventory | `tests/unit/audit-coverage.test.ts` |
| Domain record | `docs/programme/DOMAIN-08-PROCUREMENT-AND-SUPPLIERS.md` |

### The design decisions that are properties, not preferences

**The tenant boundary is the engagement, not the supplier.** `Supplier` carries no `orgId`, the
feed mill shares it, and it is referenced by `Ingredient` and `Transaction`. Adding a tenant column
would have meant choosing an owner for rows whose owner is unknown — a silent migration of another
domain's data, which §D forbids. `SupplierEngagement` is division-scoped, unique per
`(divisionId, supplierId)`, and is what a purchase order hangs from. `Supplier` is untouched.

**Received quantity is derived, never stored.** It is the sum of the inventory movements that name
each line. A stored figure must be maintained by every receipt path, and the first path that
forgets reports goods outstanding after they are on the shelf. It also lets a line's history survive
a re-denomination of the item, because the movement carries the unit that was ordered.

**Status is not overloaded with partiality.** A partly delivered order stays `APPROVED` and reports
`partiallyReceived` from the ledger. `COMPLETED` means every line fully arrived, so the status keeps
meaning "authorised to buy" rather than becoming a progress bar.

**An order is a commitment, not a cost.** No transaction is posted. `unitPrice` is what was agreed;
money that moved belongs to domain 10. `currency` is server-owned from the organisation, so no
exchange rate is ever assumed.

**A total of nothing is not a total of zero.** An order with no lines reports `orderedValue: null`.

**The requester cannot approve.** `assertSeparateDecider` refuses it, matching the harvest decision
and the post-production sign-off. A rejection must record a reason; an approval need not.

**A receipt is a ledger row.** Receiving writes `InventoryMovement(kind=RECEIPT,
provenance=PRIMARY, sourceRef=<order reference>, purchaseOrderLineId=<line>)` in the same
transaction as the audit event, then re-reads outstanding quantities inside a serialisable
transaction so two clerks cannot both be accepted. It still needs domain 7's human confirmation:
arrival is not verification.

**Over-receipt is refused, not clamped.** A delivery larger than the order is a discrepancy to
resolve; clamping erases it and disagrees with the delivery note.

**Abort is a status, refused once stock arrived.** No delete, and no abandoned order holding stock.

## 4. What the measurement found

The property held on first run and the slice needed no repair during measurement. Two defects were
found in the **harness**, not the domain, and both are recorded because they will bite the next
slice:

1. **The audit-action scanner matches any `action: "…"` literal in the service layer.** My
   transition objects originally carried `{ from, to, action: "submitted" }`, and
   `tests/unit/audit-coverage.test.ts` duly reported two new "audit actions" — `abandoned` and
   `approved or rejected`. The detector is right and the name was wrong: the field was renamed to
   `verb`. Weakening the scan (for example to only count literals inside `recordAudit(`/`withAudit(`
   calls) would have made it blind to a future service that writes an audit event through a
   variable.
2. **`prisma migrate diff --from-migrations` emits pre-existing shadow-database churn.** The
   generated script opened with `DROP CONSTRAINT` on four aquaculture foreign keys and four
   `RENAME INDEX` statements that have nothing to do with this change — the historical migration
   history does not reproduce the current datamodel's constraint names. Committing it would have
   silently recreated four FKs and renamed four indexes on every environment. The migration was
   therefore hand-written and restricted to the additive set, and its additivity was checked by
   grep. **Generate, then read, then cut down** — a mechanically generated migration is not
   automatically a scoped one.

## 5. Tests, controls and measurements

All measurements in [`evidence/pulse-57/measurements.txt`](../evidence/pulse-57/measurements.txt),
taken against a disposable `postgres:17` container (`sudo dockerd`, port 55432). The baseline
reproduced pulse 53's recorded figures exactly, which is what makes the delta attributable:

| Measurement | Base `84fa66c` | This branch |
| --- | --- | --- |
| `npx prisma validate` | valid | valid |
| `npm run typecheck` | exit 0 | exit 0 |
| `npm run test:unit` | **165 passed** | **181 passed** (+16) |
| `npm run test:acceptance` | **24 passed** | **24 passed**, domain 8 `PARTIAL → PRESENT` |
| `npm run test:atomic` | **83 passed** | **103 passed** (+20) |
| `npm run build` | — | exit 0, migration applied |

The `+16` and `+20` are attributed by file (`npx tsx --test tests/unit/procurement-derivation.test.ts`
→ 16, `tests/atomicity/procurement.test.ts` → 20), not inferred from the delta.

**Five live negative controls**, each planted at the definition so every call site inherits it,
each restored from a saved pristine copy and verified with `sha256sum -c`:

| Control | Mutation | Reddened |
| --- | --- | --- |
| A | separation of duties disabled | 1 unit + 1 atomicity — the self-approval nodes only |
| B | over-receipt clamped | 1 unit + 1 atomicity — the over-receipt nodes only |
| C | completion-on-full-receipt disabled | 1 unit + 1 atomicity — the completion nodes only |
| D | unknown total reported as zero | 1 unit — the empty-order node only |
| E | organisation tenancy check disabled | 2 atomicity — both concealment nodes |

Each control reddened a different, small set. A control that reddened everything or nothing would
have measured the wrong thing. Control D reddening no database node is expected and recorded: no
order in the suite has zero lines, so the rule is only reachable through the pure function.

## 6. Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 Architecture | domain 8 declared `PARTIAL` with a gap nobody could action | **closed for the domain** — engagement/order/line, rules, service, routes; `Supplier` untouched |
| G2 Implementation | no purchase order; stock only by hand-recorded movement | **implemented** — eight routes, `/api/procurement/*` in the build manifest |
| G3 Security | n/a (no domain) | **enforced** — `ops:write`/`ops:read`, division scope **plus** organisation scope, concealment as `404`, separation of duties, audited mutations |
| G4 Testing | no procurement test | **+36 nodes**, five negative controls, executed against real Postgres |
| G5 CI | — | **closed for this slice at its head** — farm #17 `45a03db` reads `validate` `success`, `validate-and-test` `success`, `Vercel Preview Comments` `success` (3/3). A green head is not merge authorization. |
| G6 Integration | read-only discovery per product | unchanged — this slice does not touch the adapter |
| G7 Operational acceptance | OPEN | **OPEN** — no authorised identity has exercised the workflow |
| G8 Documentation | domain record absent | **domain record added**; deployment/recovery runbooks unchanged |
| G9 / G10 | OPEN | OPEN — nothing is accepted or deployed |

**No programme gate was closed.** Domain 8 moves *evidence-absent* → `IMPLEMENTED + TESTED` on an
unmerged branch, which is not `ACCEPTED`, not `DELIVERED` and not `COMMISSIONED`.

## 7. What this does not claim

- **No supplier invoice and no payment.** Matching an invoice to an order and paying it is domain
  10's work.
- **No approval limits or thresholds.** Any operations role with write access to the division can
  approve, subject to the separation rule. A value-based authority matrix is a policy decision this
  slice does not invent.
- **No goods-received note document, partial-delivery scheduling, or returns.**
- **No UI surface.** API and suites only, matching domains 7 and 11.
- **No Arkadia One write.** Product-to-platform integration stays read-only until read-only
  acceptance is signed off; no adapter was extended here.
- **No merge, no deployment, no data mutation, no credential change, no acceptance.**

## 8. Queue state at the end of this pulse (measured)

| Repository | `main` | Open drafts | Note |
| --- | --- | --- | --- |
| Arkadia | `3716ef77` | **10** (#863–#872) | tree-green; #865/#867 provider-red only |
| church-media-os | `df3dd60d` | **5** (#20–#24) | `main` red; stack `#20 → #21 → #22 → #23 → #24` |
| rhema-farm-os | `f8e10472` | **4** (#14–#17) | `main` red; stack `#14 → #15 → #16 → #17` |

This branch touches `prisma/schema.prisma`, `src/lib/services/procurement.ts`,
`src/app/api/procurement/**`, the two domain-table tests and the audit inventory — **none of which
is touched by any other open head**. The register append is end-of-file and purely additive.

## 9. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
**PULSE:** 57
**SANDBOX:** fresh session; three repositories re-read before any mutation
**DELIVERABLE:** Farm OS (Deliverable 3) — domain 8, procurement and suppliers
**REPOSITORY:** `Arkadia-Oversoul-Prism/rhema-farm-os` (code), `Arkadia-Oversoul-Prism/Arkadia` (record)
**BASE SHA:** `84fa66c3dcbfd5db810280b72077d3bb13193811` (farm #16 head) / `3716ef77bebfd3b60b75a3745cc0af6b1e96f634` (Arkadia `main`)
**FINAL SHA:** farm `45a03dbeb27ccd1fc8149df6a0bddf86d7885d2c` (PR **#17**); Arkadia — the commit carrying this record
**BOUNDED MOVE:** implement domain 8 — a division-scoped supplier relationship, a purchase order with an approval workflow the requester cannot self-authorise, and a receipt that writes a primary inventory movement naming the order it arrived against
**IMPLEMENTATION:** 3 models + 1 enum + 1 nullable FK; additive migration; exactness/transition/separation rules; derived line and order progress; 8 operations; 36 test nodes; domain table re-measured
**TESTS:** unit **181/181** (165 at base, +16 by file); acceptance **24/24** (domain 8 → PRESENT); atomicity **103/103** (83 at base, +20 by file); `tsc` clean; build exit 0 with the migration applied to Postgres 17; five negative controls with sha256-verified restores
**CI:** farm #17 at `45a03db` — **3/3 `success`** (`validate`, `validate-and-test`, `Vercel Preview Comments`), read from `commits/45a03db…/check-runs` at the full SHA. This record PR at `db6424b7` — **7/7 `success`**. The base `main` is red for pre-existing reasons (#14 repairs it), so this is a green *head*, not a green branch base, and a green head is not merge authorization.
**PR:** farm **#17** (draft, base `feat/farmos-inventory-and-stock-01`, i.e. stacked on #16 → #15 → #14 → `main`); plus this record PR
**EVIDENCE:** `docs/programme/evidence/pulse-57/` (this repository) and `docs/programme/evidence/pulse-57/` in the farm repository
**GATES CLOSED:** none. Domain 8 moves `PARTIAL → IMPLEMENTED + TESTED` on an unmerged branch; G5 is green at that head (3/3) but green CI is not an acceptance gate
**GATES OPEN:** G6 deployed leg unmeasured; G7, G8, G9, G10 open; CONTRACT-01/02 unratified
**BLOCKERS:** Media and Farm `main` red pending human merges (`#20 → … → #24`, `#14 → #15 → #16 → #17`); CONTRACT-01/02 unratified; no machine identity; no authorised identity has exercised a product workflow; domain 10 has no transport; the Farm domain table now stands at **11 PRESENT / 4 PARTIAL / 0 ABSENT** and the remaining partials are domains 5, 9, 13 and 14
**NEXT PULSE:** domain 9 (workforce and operational responsibilities) is the largest remaining partial with no open head — the farm can grant division access and assign tasks but cannot record a shift, a roster or a competency. If a platform slice is preferred instead, the capability matrix on `main` is nine pulses stale and re-deriving it is a measurement no open head claims.
**AUTHORITY REQUIRED:** human merge of Media `#20 → #21 → #22 → #23 → #24` and Farm `#14 → #15 → #16 → #17`; ratification of CONTRACT-01/02; the machine-identity decision
**STATUS:** COMPLETE (the bounded move landed on a branch, tested, with controls). Not merged, not deployed, not accepted.
