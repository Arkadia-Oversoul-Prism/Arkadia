# Pulse 51 — the last absent Media OS domain had no model at all, and the audit that named it had gone stale

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 51
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Media OS (Deliverable 2) — domain 12, operational finance and costing
**Directive section J report:** section 8

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Every claim was re-read from GitHub, with the full 40-character
SHA wherever a revision was involved.

| Claim inherited from pulse 50 / the register | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `3716ef77` | `gh api .../commits/main` | **confirmed** `3716ef77bebfd3b60b75a3745cc0af6b1e96f634` |
| Arkadia open drafts = #863–#866, stacked | `gh pr list --state open` | **confirmed** — 4 drafts, `#863 → #864 → #865 → #866`, bases are the previous branch |
| Media OS `main` = `df3dd60d`, red | `gh api .../commits/main` | **confirmed** |
| Farm OS `main` = `f8e10472`, red | same | **confirmed** |
| Media #20 repair green | `commits/c7b34c56.../check-runs` | **confirmed** — `Typecheck, lint, tests, build` and `validate` both `success` |
| Farm #14 repair green | `commits/5aafa0ce.../check-runs` | **confirmed** — `validate-and-test` and `validate` both `success` |
| F-1 / F-1b credential routes repaired | read `api/key_routes.py` on `main` | **confirmed closed** — every key route now takes `Depends(_require_auth)` or `Depends(_require_sovereign)`; #852 is merged |

Two corrections, stated rather than silently applied: the four open Arkadia drafts are a **stack**, so
they cannot be merged in any order; and **no open head touches the Media OS finance domain**, which is
what makes a product-side move eligible at all.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security / data integrity | **No — closed.** The credential-mutating and credential-reading routes are repaired on `main` (#852 merged). |
| 2 | Contract ratification (CONTRACT-01/02) | **No** — owner authority. |
| 3 | Broken product pipelines | **No.** Mediated by two green, unmerged repairs (#20, #14). BLOCKED on human merge. |
| 4 | Missing universal capabilities | **No — occupied.** Rows 12/13 (#863), 8 (#864, #865) and 14's recovery half (#866) are all claimed by the open stack. Cutting a parallel branch on `tests/test_arkadia_one_foundation_acceptance.py` and the workspace router would create a competing branch on the same files, which §D forbids. |
| 5 | Missing integration contracts | **No** — the entitlement source and machine identity are owner decisions (CONTRACT-02 §4.2, §13). |
| 6 | **Incomplete product workflows** | **Yes.** Media OS domain 12 had no model, no server path and no test, and no open PR touches it. |
| 7–8 | Acceptance tests, operations | Blocked behind rank 3 for a trustworthy verdict, or contended. |

Rank 6 was selected. The decisive fact is that the register's own domain audit (pulse 05, at
`f53fe438`) was **stale**: it named three `ABSENT` domains (4, 10, 12), but the editorial calendar
(#17) and distribution (#19/#20) arrived afterwards. Re-auditing the tree at #20's head left exactly
one `ABSENT` domain — finance — which is also directive §D.2 item 12.

## 3. The bounded move

| Change | Path (`church-media-os`) |
| --- | --- |
| Data model + migration | `prisma/schema.prisma`, `prisma/migrations/20261230120000_operational_finance/` |
| Money handling in integer minor units | `src/lib/domain/money.ts` |
| The domain: budgets, lines, cost entries, voids, variance | `src/lib/domain/finance.ts` |
| Permissions | `src/lib/auth/policy.ts` (`finance.read`, `finance.manage`) |
| Validation | `src/lib/validation/schemas.ts` |
| Server actions + surface | `src/app/actions/finance.ts`, `src/app/(app)/finance/page.tsx`, `src/components/shell/nav.ts` |
| Tests | `tests/unit/finance-money.test.ts`, `tests/integration/finance.test.ts` |
| Domain record | `docs/programme/DOMAIN-12-OPERATIONAL-FINANCE.md` |

The branch is based on **#20's head** (`c7b34c56`), not on `main`: `main` does not typecheck, so a
branch cut from it cannot produce a trustworthy verdict. Merge order is #20, then this branch.

## 4. What the invariants are, and why these ones

The domain is small; the guarantees are not decorative.

* **A forecast is never spend.** `ESTIMATE` is excluded from every actual total and reported as its own
  figure. Merging the two into one number is the specific failure the split exists to prevent.
* **One currency, never summed across.** A foreign-currency row is flagged and excluded — not
  converted, not added. A blended total would be wrong and would look right.
* **A void is a correction, not a deletion.** The row, its amount and its reason stay readable; only
  the totals change.
* **No plan is not a plan of zero.** A budget with no lines reports `varianceMinor: null` and the
  surface prints “no plan”.
* **Money is exact.** `10.005` is refused, not rounded; `0` is refused, because an absent record is
  not a zero record.
* **Least privilege on money.** OWNER/ADMIN/DEPARTMENT_LEAD only; leads see their own department;
  another institution's rows are `404`.

## 5. Tests, controls and measurements

All measurements in [`evidence/pulse-51/measurements.txt`](../evidence/pulse-51/measurements.txt),
taken against a disposable `postgres:17` container with the ambient `DATABASE_URL` /
`TEST_DATABASE_URL` removed so the repository's own database guard applies.

| Measurement | Result |
| --- | --- |
| `prisma migrate diff` → `migrate deploy` | 137-line migration, applied |
| `npx tsc --noEmit` | exit 0 |
| `npx eslint .` | exit 0 |
| Finance tests | **24 passed** (5 unit + 19 integration) |
| Full repository suite | **220 passed** (196 before this branch + 24) |
| `npx next build` | success; `(app)/finance` in the route manifest |

**Two live negative controls**, each planted at the definition so every call site inherits it, each
reverted byte-identically (`sha256sum -c` → `OK`):

| Control | Result |
| --- | --- |
| `ESTIMATE` added to `ACTUAL_PROVENANCE` | **1 failed / 18 passed** — exactly the estimate-separation node |
| currency filter removed (`inCurrency = entries`) | **2 failed / 17 passed** — the currency node (plus the estimate node still planted) |

A control that reddened nothing, or reddened everything, would have measured the wrong thing.

## 5a. Correction: I read check-runs and not commit statuses, and the provider check is red

Two readings this pulse were incomplete, and both are corrected here rather than left standing.

1. **The product head is not "3/3 green".** `586bfa44` carries three successful **check-runs** *and* a
   failing **commit status**: `Vercel: failure (Deployment has failed …)`. The same status is `failure`
   on `main` `df3dd60d` and on the base branch `fix/mediaos-restore-merge-loss-01`, so it is
   pre-existing deployment configuration and not attributable to this branch — but the first reading
   of this pulse looked only at `/check-runs` and called the head green. Check-runs and commit statuses
   are different populations; a verdict needs both. (The same trap is recorded in the Arkadia
   operating notes for `gh pr checks`, which shows only the latest of each.)
2. **This record's own PR is not 7/7.** Head `669e2263` was 7/7 `completed/success`. After the
   correction commit, head `35e1b4f3` is **6/7**: `native-arkadia-golden-workflow` fails on
   `tests/test_natlas_developer_lab.py::test_native_natlas_route_live_external_gradio` with
   `ModelUnavailable: N-ATLaS Gradio runtime error: provider emitted error event with null/empty data`
   (HTTP 503, `raw_data='null'`). That node exists to prove the *external* provider answers; the same
   check passed on `main` `3716ef77` and on this branch's previous head, and the second commit here
   changes two markdown files only. Two re-runs were requested (attempt 3 in progress at the time of
   writing). Classification: **provider-side, not attributable** — and **not** a pass. A docs-only
   diff cannot make a ZeroGPU admission succeed, and saying "green" because the diff is innocent would
   be exactly the substitution the contract forbids.

## 6. Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 Architecture | domain absent from the required list's implementation | **present** — model, server path, surface and test; one currency per institution, no cross-product write |
| G2 Implementation | no finance object at all | **implemented** — `/finance` builds and is in the route manifest |
| G3 Security | n/a (no domain) | **enforced** — least-privilege permission, department scope, tenant concealment, audited mutations |
| G4 Testing | no finance test | **+24 nodes**, including two negative controls |
| G5 CI | — | **PARTIAL, measured** — product #21 head `586bfa44`: 3/3 check-runs `completed/success`, but its only **commit status** is `Vercel: failure`, which is identical on `main` `df3dd60d` and on the base branch (pre-existing, not attributable); this record's PR head `35e1b4f3`: **6/7** check-runs success, the failure being the live external `native-arkadia-golden-workflow` (see §5a) |
| G6 Integration | read-only discovery per product | unchanged — this slice does not touch the adapter |
| G7 Operational acceptance | OPEN | **OPEN** — no authorised identity has exercised the workflow |
| G8 Documentation | domain record absent | **domain record added**; deployment/recovery runbooks unchanged |
| G9 / G10 | OPEN | OPEN — nothing is accepted or deployed |

**No programme gate was closed.** Domain 12 moves `ABSENT → IMPLEMENTED + TESTED`, which is not
`ACCEPTED`, not `DELIVERED` and not `COMMISSIONED`.

## 7. What this does not claim

- **No payment moves.** No bank, gateway, ledger or reconciliation integration exists.
- **No conversion, no tax, no accruals.** This is not a statutory financial record.
- **No procurement flow**, and cost entries do not attach to equipment custody records — both are
  recorded follow-ons, not completeness.
- **No Arkadia One write.** Product-to-platform integration stays read-only until read-only
  acceptance is signed off; no adapter was extended here.
- **Not merged, not deployed, not accepted.** The product branch is a draft PR based on an unmerged
  repair.

## 8. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
**PULSE:** 51
**SANDBOX:** fresh session; three repositories re-read before any mutation
**DELIVERABLE:** Media OS (Deliverable 2) — domain 12, operational finance and costing
**REPOSITORY:** `Arkadia-Oversoul-Prism/church-media-os`
**BASE SHA:** `c7b34c563844b74d629ccdbc2418ab901cfaf838` (PR #20 head; `main` `df3dd60d` does not build)
**FINAL SHA:** the product branch head, recorded on the PR — a commit cannot contain its own hash
**BOUNDED MOVE:** implement the one remaining `ABSENT` Media OS domain (directive §D.2 item 12) with
its data model, server-side enforcement, surface, tests and domain record.
**IMPLEMENTATION:** `Budget`/`BudgetLine`/`CostEntry` + migration; minor-unit money; provenance split;
currency separation; audited voids; two permissions; `/finance` surface; 24 test nodes.
**TESTS:** 24 passed (finance), 220 passed (full suite), tsc/eslint clean, `next build` success.
**CI:** product #21 head `586bfa44` — 3/3 check-runs `completed/success` **and** one `Vercel: failure`
commit status that `main` and the base branch carry identically; this record's PR head `35e1b4f3` —
**6/7** check-runs success with the seventh red on a live external provider. Not claimed green.
**PR:** `church-media-os` **#21**, draft, base `fix/mediaos-restore-merge-loss-01` (merge after #20).
**EVIDENCE:** `docs/programme/evidence/pulse-51/measurements.txt`; the product repository carries
`docs/programme/DOMAIN-12-OPERATIONAL-FINANCE.md`.
**GATES CLOSED:** none.
**GATES OPEN:** G5 is **not** green in full (one provider-side red, one pre-existing Vercel status);
G6 unchanged; G7, G8 (partially), G9, G10 open; CONTRACT-01/02 unratified.
**BLOCKERS:** human merges (#863→#866 stack; Media #20 then #21; Farm #14); CONTRACT-01/02
ratification; the entitlement-source and machine-identity decisions; Firebase token-signature
verification; no commissioning authority.
**NEXT PULSE:** with the Arkadia capability rows occupied by the stack and the product pipelines
blocked on merges, the next eligible move is **the Media OS acceptance suite tied to the domain
list** — but only after #21 lands, because the audit rule (*model + server path + test*) now holds
for all thirteen domains and that claim should be verified by a suite rather than by this pulse's
prose. If #20/#21 have not merged, take instead **Farm OS domain re-audit**: its register entry is
still the pulse-17 measurement (`7 PRESENT / 7 PARTIAL / 1 ABSENT`) and the tree has moved since.
**AUTHORITY REQUIRED:** human merges; contract ratification; entitlement-source and machine-identity
decisions; any deployment or commissioning act.
**STATUS:** COMPLETE for the bounded move (branch pushed, tested, with controls). Not merged, not
deployed, not accepted.
