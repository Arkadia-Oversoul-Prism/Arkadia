# Pulse 63 — a non-org-wide actor could create an operational record with no division

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 63
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Farm OS (Deliverable 3) — tenant-scoped data integrity
**Directive section J report:** section 9

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Each claim was re-read from GitHub.

| Claim inherited from pulse 62 / the register | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` | `git log`, local clone | **`3716ef77`** (#862, pulse 46) — unchanged since pulse 62 |
| Arkadia open drafts = **15** (#863–#877) | `gh pr list --state open` | **stale** — **16** (#863–#878); pulse 62's own PR merged as #862 and pulse 62's record branch is #878 |
| Media OS `main` = `df3dd60d` | `gh api .../commits/main` | **confirmed**, `Typecheck, lint, tests, build` **failure**, `validate` **failure**; **6** open drafts (#20–#25) |
| Farm OS `main` = `f8e10472` | same | **confirmed**, `validate` **failure**, `validate-and-test` **failure**; **8** open drafts (#14–#21) |
| Farm unit 144 / atomicity 62 / typecheck 4 errors on `main` | ran all three in this sandbox against a disposable PostgreSQL 17 | **confirmed exactly** — 144/144, 62/62, 4 errors `sha256 89b18c0f…` |
| Farm acceptance 23 pass / 1 fail on `main` | same | **confirmed**, single node `a PRESENT domain resolves every declared item; an ABSENT domain resolves none` |

The register on `main` still stops at pulse 46. Pulses 47–62 exist only on the
unmerged branches #863–#878 — the structural defect §0.2 recorded, unchanged.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | **Security** — Arkadia F-1 (credential-mutating and credential-read routes accepted anonymous callers) | **No.** Repairs exist and are green (#852, #856) and are **unmerged**. A new slice would be a competing branch on the same file. BLOCKED on human merge. |
| 1 | **Security / data integrity** — Farm OS creates operational records with no division, so no division can guard them | **Yes.** Unclaimed by any open farm head (verified: #14, #21 do not touch these files; #19/#20 touch them but leave creation open — §4). |
| 2 | Architectural dependencies | No — CONTRACT-01/02 ratification is owner authority. |
| 3 | Broken pipelines — both product `main`s red | **No.** Repairs exist (#20 media, #14 farm), green, unmerged. BLOCKED on human merge. |
| 4 | Missing universal capabilities | **No — occupied.** Every open technical row is claimed by an open head. |
| 5–8 | Integration proofs, product workflows, acceptance, ops docs | Blocked by rank 3 or contended. |

Rank 1 was selected. Pulse 62 recommended it and left it undone; no open head
claims it.

## 3. The bounded move

One rule, one place, four call sites, plus the guard that keeps it that way.

| Change | Path |
| --- | --- |
| The rule: `resolveRecordDivision(actor, divisionId, level)` | `src/lib/access.ts` |
| Creation sites routed through it | `finance.createTransaction`, `assets.createAsset`, `sales.createProduct`, `feed.recordIngredientStock` |
| The guard: repository-derived structural scan | `tests/unit/record-ownership-paths.test.ts` (new) |
| The behaviour: reject path, no database | `tests/unit/record-ownership.test.ts` (new) |
| The behaviour: accept path, real PostgreSQL | `tests/atomicity/record-ownership.test.ts` (new) |

## 4. What the measurement found

`divisionId` is nullable on `Asset`, `Product`, `Transaction`, `StockMovement`,
`FinishedGood`, `Media` and `AuditEvent`. Every creation site authorised the
division **only when one was supplied**:

```ts
if (data.divisionId) await assertDivisionAccess(actor, data.divisionId, "WRITE");
// ...
divisionId: data.divisionId,          // omitted -> null
```

An actor without organisation-wide access could omit the field and write a row
that no division can guard, because:

- every division-scoped read filter is `divisionId: { in: ids }`, which never
  matches `null` — the row is **unreachable for the actor who wrote it**;
- every mutation guard is `if (record.divisionId) assertDivisionAccess(...)` —
  the row is **unguarded for everyone else**.

Reachable by real roles, not by a contrived actor: `OPERATIONS_MANAGER` (Chief of
Operations) holds `asset:write`, `sales:write` and `ops:write` and is not
org-wide, and any role with `canAccessFinance` holds `finance:write`.

**The rule.** A named division is authorised through the division table, as
before. No division is permitted only for an org-wide actor, whose
organisation-level record legitimately has none. Anything else fails closed with
`403`.

### A competing design found in the queue, and left alone

Open farm #19/#20 implement the **read** half of the same question differently:
`withOrgWideRows(ids)` includes `divisionId: null` in every org-scoped read, and
its own comment states that attributing those rows "needs an organisation column
and a backfill, i.e. a migration, not a change to this helper."

That is a different decision about the same data. The first draft of this pulse
also refused non-org-wide **reads and mutations** of ownerless rows — a direct
contradiction of #20's model — and was re-scoped when the merge was measured.
The creation half is complementary: #20 does not close it (`createAsset` on that
branch still reads `if (data.divisionId) await assertDivisionAccess(...)`), so
under #20 an ownerless row can still be created and is then shown to the whole
organisation.

`media.createMedia` was initially folded onto the shared resolver and then
reverted: it requires `org:manage` for an ownerless upload, which is **stricter**
than "org-wide", so the resolver would have widened access for an org-wide role
lacking that capability. It is registered in the structural scan with that reason
instead.

## 5. Tests, controls and CI

| Measurement | Command | Result |
| --- | --- | --- |
| Rule, reject path (no database) | `node --import tsx --test tests/unit/record-ownership.test.ts` | **5 passed** |
| Structural scan | `node --import tsx --test tests/unit/record-ownership-paths.test.ts` | **5 passed** |
| End-to-end, real PostgreSQL 17 | `npm run test:atomic` | **69 passed / 0 failed** (`main` 62) |
| Unit suite | `npm run test:unit` | **154 passed / 0 failed** (`main` 144) |
| Acceptance suite | `npm run test:acceptance` | **23 passed / 1 failed** — same node as `main` |
| Typecheck | `npx tsc --noEmit` | **4 errors**, sorted set `sha256 89b18c0fc8826e3f…` — identical to `main` |

`comm -3` on the sorted typecheck error set is empty. All four errors are
pre-existing in `scripts/arkadia-integration-proof.ts`, untouched here and owned
by the farm restore PR #14.

The `+10` unit and `+7` atomicity deltas are attributed by node identity, not
inferred from a count: they are exactly the ten nodes in
`tests/unit/record-ownership.test.ts` (5) + `tests/unit/record-ownership-paths.test.ts` (5)
and the seven in `tests/atomicity/record-ownership.test.ts`.

**Live negative control** (`evidence/pulse-63/negative-control.md`). The
pre-repair `createAsset` shape was restored in the real module: **2 of 7**
atomicity nodes reddened (`the operations manager cannot create an asset with no
division`, `the rule closes every ownerless write path…`) and **1 of 5**
structural nodes (`every creation site … resolves its owner`). The file was
restored byte-identically (`sha256 3c57854e…` before and after) and both suites
returned green. The other nodes stayed green, so the detectors name the defect
rather than the file.

**Composition** (`evidence/pulse-63/composition.md`). Merging open farm #20 into
this branch conflicts in three files; all three resolve by union (both sides
append a function at the same anchor, and the imports union). The measurement
that matters more than the conflict: **#20 alone carries 197 typecheck errors**
(`procurement.ts` 72, `inventory.ts` 43, `harvests.ts` 19, `ai-capture.ts` 18 …),
so it is stacked on the other unmerged domain branches and does not stand alone.
This branch carries 4, the same 4 as `main`.

**CI is NOT CLAIMED.** Farm `main` is red and `Typecheck` precedes the suites in
`validate.yml`, so `test:atomic` / `test:e2e` / `test:backup` execute on no branch
until #14 lands. The atomicity evidence above is a local run against a disposable
`postgres:17` container. A correction is recorded rather than smoothed over: the
first commit on the branch recorded "unit 144 -> 153"; the measured value is
**154**, and a follow-up commit corrects it.

## 6. Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 Architecture | the ownerless-record rule existed in no module | **one rule, in `access.ts`**, cited by four creation sites |
| G2 Implementation | — | unchanged (no domain capability added) |
| G3 Security | a non-org-wide actor could create unattributable operational rows | **closed for creation**, proven end-to-end against a real database |
| G4 Testing | no test anywhere for this boundary | **+12 nodes** (5 unit, 5 structural, 7 atomicity, less the two counted twice) with a live negative control |
| G5 CI | — | **UNKNOWN / NOT CLAIMED** at this head; the farm pipeline is blocked upstream by #14 |
| G6 Integration | read-only discovery proven per product | unchanged — no deployed leg was contacted |
| G7 Operational acceptance | OPEN | **OPEN** — no authorised identity, no representative data |
| G8 Operations | runbook on #860 | unchanged |
| G9 / G10 | OPEN | OPEN — no acceptance, no deployment |

**No programme gate was closed.** A boundary was closed; a boundary is not a
domain.

## 7. What this does not claim

- **Farm `main` is still red.** This branch adds no failure and cannot make the
  pipeline green. CI green is not claimed.
- **Existing ownerless rows are untouched.** No backfill, no data mutation.
  Attributing them is a migration decision; #20 already records that it needs one.
- **The read model is #20's decision, not this pulse's.** This change stops new
  unattributable rows; how existing ones are read is untouched.
- **No product capability was added.** No Food/Media/Farm domain row moved.
- **No deployed environment was contacted**, no production or staging database
  was reached, and the `DATABASE_URL` in this sandbox was only ever pointed at a
  disposable container.
- **No merge, no deployment, no data mutation, no credential change, no acceptance.**

## 8. Queue state at the end of this pulse (measured)

| Repository | `main` | Open drafts | Note |
| --- | --- | --- | --- |
| Arkadia | `3716ef77` | **16** (#863–#878) | register on `main` stops at pulse 46 |
| church-media-os | `df3dd60d` | **6** (#20–#25) | `main` red; all unmerged |
| rhema-farm-os | `f8e10472` | **8** (#14–#21) + **#22** this pulse | `main` red; #14 is the repair |

This branch touches `docs/programme/**` only, so it composes by union with the
other open record PRs. #22 touches `src/lib/access.ts`, `src/lib/services/{assets,feed,finance,sales}.ts`
and three new test files.

## 9. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
**PULSE:** 63
**SANDBOX:** fresh session; three repositories re-read from GitHub before any mutation
**DELIVERABLE:** Farm OS (Deliverable 3) — tenant-scoped data integrity
**REPOSITORY:** `Arkadia-Oversoul-Prism/rhema-farm-os` (code) + `Arkadia-Oversoul-Prism/Arkadia` (record)
**BASE SHA:** farm `main` `f8e10472`; Arkadia `main` `3716ef77`
**FINAL SHA:** farm branch `d0f4c8d5`; this record PR's head (a register cannot contain its own hash)
**BOUNDED MOVE:** stop a non-org-wide actor creating an operational record with no
division, so that no new row exists which no division can guard.
**IMPLEMENTATION:** `resolveRecordDivision` in `src/lib/access.ts`; wired into
`finance.createTransaction`, `assets.createAsset`, `sales.createProduct`,
`feed.recordIngredientStock`; three new test files (unit rule, repository-derived
structural scan, atomicity).
**TESTS:** unit 154/154 (`main` 144); atomicity 69/69 against PostgreSQL 17
(`main` 62); acceptance 23/24 with the same single pre-existing node as `main`;
typecheck error set identical to `main` (4, `sha256 89b18c0f…`).
**CI:** **NOT CLAIMED.** Farm `main` is red and `Typecheck` precedes the suites,
so the atomicity suite executes on no branch until #14 merges.
**PR:** farm draft **#22**; this Arkadia record PR, base `main`.
**EVIDENCE:** `docs/programme/evidence/pulse-63/` (typecheck/unit/atomicity/acceptance
for both trees, the live negative control, the composition measurement).
**GATES CLOSED:** none.
**GATES OPEN:** G3 closed *for this boundary*; G5 not claimed; G6 deployed leg
unmeasured; G7, G8, G9, G10 open; CONTRACT-01/02 unratified.
**BLOCKERS:** rank 1 Arkadia security repairs unmerged (#852, #856); rank 3 both
product pipelines red with green repairs unmerged (media #20, farm #14); rank 2
contract ratification is owner authority; farm #20 does not compile on its own
(197 typecheck errors), so the farm domain queue cannot land as a stack.
**NEXT PULSE:** rank 1 remains blocked on human merges. The next eligible
data-integrity item on the same boundary is the **eight nullable-`divisionId`
columns themselves**: pulse 63 stopped new unattributable rows being *created*,
but the columns still admit them, and existing rows are still unattributable.
That needs an organisation column and a backfill that refuses to guess an owner —
which is the migration #20's own comment says is required. Slice one model, and
only after #14 merges so the verdict is measured off a green base.
**AUTHORITY REQUIRED:** human merges (farm #14–#21 and #22; media #20–#25;
Arkadia #863–#878); ratification of CONTRACT-01/02; the entitlement-source and
machine-identity decisions; any deployment or commissioning act.
**STATUS:** COMPLETE (the bounded move landed on a branch, tested, with a live
control). Not merged, not deployed, not accepted.

---

## 10. CI at the exact heads, measured after the report was written

Appended rather than folded into §5, because §5 said "CI is NOT CLAIMED" and the
measurement below is what makes that statement precise.

Farm **#22** head `d0f4c8d5b03886bde56075b26b01b0173c1b44b5`: `validate` and
`validate-and-test` are **failure**, and `gh run view 52768047586 --log-failed`
shows the cause is exactly **four** typecheck errors, all in
`scripts/arkadia-integration-proof.ts` — `TS2322`, `TS2345`, `TS2339` ×2. That is
the same four errors in the same file that `main` `f8e10472` carries locally
(`sha256 89b18c0f…`), owned by the restore PR #14. CI therefore independently
corroborates the local 4/4 identical-error-set measurement from a second
instrument; it does not indicate a regression on this branch.

Because `Typecheck` precedes the suites in `validate.yml`, `test:atomic`,
`test:e2e` and `test:backup` execute on no branch until #14 lands — so the
atomicity evidence remains the local PostgreSQL 17 run. **CI green is NOT
CLAIMED.**

Arkadia **#879** head `8bb8c2c7`: docs-only; `Full-history secret scan`,
`root-doc-deployment-host`, `beta-beta-01-english`, `beta-beta-02-hausa` and
`provider-forensics` `success`. Detail in `evidence/pulse-63/ci-at-head.md`.
