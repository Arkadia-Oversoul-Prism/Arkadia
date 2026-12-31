# Pulse 80 — Farm OS domain 9 was the last measured gap, and the roster could have invented a number

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Date:** 2026-12-31
**Deliverable:** Farm OS (Deliverable 3), directive domain 9 — *workforce and operational responsibilities*
**Repository under change:** `Arkadia-Oversoul-Prism/rhema-farm-os`
**Record repository:** `Arkadia-Oversoul-Prism/Arkadia` (this branch)

---

## 1. State reconstructed before any mutation

Nothing inherited was carried over. All three repositories were re-read from GitHub at pulse start.

| Repository | `main` | Open drafts | Note |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `3716ef77` | **33** (`#863`–`#895`) | `main` is the **pulse-46** merge (#862). Pulses 47–79 exist only on unmerged branches. |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **10** (`#20`–`#29`) | `main` red; `#20` is its green repair, unmerged |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **13** (`#14`–`#26`) | `main` red; the queue is a stack, not a line |

Two inherited claims were re-measured rather than trusted:

| Claim | How re-measured | Result |
| --- | --- | --- |
| The security repairs F-1/F-1b are still unmerged blockers | `pulls/{852,856}` | **stale** — both are `merged: true`. `main`'s `#851`–`#862` all merged. Rank 1 of §F is therefore **closed**, not blocked. |
| `main` is green | `commits/3716ef77…/check-runs` (full 40-char SHA) | **confirmed** — 22 check-runs, 20 `success`, 2 `skipped`, 0 `failure` |
| Pulse 79's recommendation (Farm domain 9) is still open | the executable contract at the queue top | **confirmed** — see §2 |

**Correction to the register, stated rather than silently applied.** §12 records `accd44b8` and twelve
open drafts; `main` has since advanced to `3716ef77` by merging #862, and the draft queue has grown to
**33**. §12's warning that "pulses 47–78 exist only on unmerged branches" now covers 47–79.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security and data integrity | **No — closed.** F-1 and F-1b merged (#852, #856). Nothing new is open at this rank. |
| 2 | Architectural dependencies | No — CONTRACT-01/02 ratification is owner authority |
| 3 | Broken build pipelines (both product `main`s red) | **No.** Repairs exist (#20 media, #14 farm), are green, and are unmerged. BLOCKED on human merge; opening a competing branch on the same files is forbidden by §D. |
| 4 | Missing universal capabilities (Arkadia One) | No — every remaining row is claimed by an open head |
| 5 | Missing integration contracts | No — advanced by pulse 46 and not the highest |
| 6 | **Incomplete product workflows** | **Yes.** Farm domain 9 was the *only* remaining `PARTIAL` domain and **no open PR claimed it** |
| 7–8 | Acceptance tests, operational docs | Blocked by rank 3 or contended |

Rank 6 was selected, and the decisive constraint was the §D ownership rule rather than the ranking
alone: at 33 open Arkadia heads and 13 farm heads, the programme's scarcest resource is an *unclaimed*
slice of work. Farm domain 9 was measured, gap-documented, and untouched by every open head.

## 3. The bounded move

Close Farm domain 9's recorded gap. The gap was re-derived from the executable contract at the queue
top `68eebc5`, not taken from the register:

```
id: 9, state: "PARTIAL",
requires: { models: ["User","DivisionAccess","Task","Shift"], routes: ["tasks","users","shifts"],
            tests: ["tests/unit/permissions.test.ts"] },
gap: ["No shifts, roster, competencies or training records; access grants and tasks only"]
```

`grep -n "^model" prisma/schema.prisma` listed no `Shift`, and `find src/app/api -name route.ts`
listed no `shifts` route. The gap was accurate, so the recommendation was still open.

| Change | Path |
| --- | --- |
| The honesty rules, pure and DB-free | `src/lib/workforce-rules.ts` (new) |
| The service | `src/lib/services/workforce.ts` (new) |
| Eleven routes | `src/app/api/shifts{,/[id],/[id]/publish,/[id]/cancel,/[id]/assignments,/[id]/assignments/respond}`, `roster`, `competencies{,/[id]/assess}`, `training-records`, `responsibilities` (new) |
| Seven models, six enums | `prisma/schema.prisma` |
| Additive migration | `prisma/migrations/20270104120000_workforce_and_responsibilities` |
| The contract now measures the domain | `tests/acceptance/domain-contract.ts` |
| Two inventories that must name the new sites | `tests/unit/audit-coverage.test.ts`, `tests/unit/record-ownership-paths.test.ts` |
| Documentation | `docs/programme/DOMAIN-09-WORKFORCE.md` |

Product PR: **`Arkadia-Oversoul-Prism/rhema-farm-os#27`**, draft, stacked on #26 per this repository's
existing stack order.

## 4. What the measurement found — and the one thing worth stating plainly

**The domain was genuinely absent, and the interesting risk was not absence: it was that a roster can
report a confident number that nothing supports.** Four properties decide whether a workforce record
is truthful, and all four are now enforced in code rather than described in prose:

| Property | Enforced how |
| --- | --- |
| An invitation is not cover | only `CONFIRMED` and `COMPLETED` count; `INVITED`, `DECLINED`, `NO_SHOW` are absences, so no roster can be summed from intentions |
| **Unknown is not zero** | a shift with no recorded `requiredHeadcount` reports coverage `UNKNOWN` with `required: null` and `shortfall: null`. `FILLED` would invent a requirement; `UNFILLED` would invent a shortfall. An explicit `0` is a real statement and reports `FILLED` |
| A claim is not competence | a `CLAIMED` holding never satisfies a requirement; only a live `ASSESSED` one does, and expiry is decided at read time so an assessment that lapsed yesterday cannot be read as current today |
| Training is not assessment | a `COMPLETED` training record supports an assessment and never writes one; the record and the judgement stay separate rows |

Two design decisions were taken deliberately and are recorded because they are judgement, not
mechanics:

- **Grading a competence is a report, not a refusal.** `assignShift` returns the verdict
  (`INCOMPLETE` with the missing mandatory competencies named) and never branches on it. Refusing the
  assignment would make a deliberate trainee roster impossible *and* hide the fact that competence was
  never verified — the opposite of what the directive asks.
- **Answering your own shift invitation is not gated on `ops:write`.** The person being rostered is
  usually not an operations manager. Gating it would leave every roster permanently unconfirmed, which
  is a worse failure than the one the capability check would prevent. Only the assignee may answer,
  and only for their own row.

## 5. The authority constraint, measured

The directive is specific: the Chief of Operations' responsibilities must not be artificially
restricted to one division. The domain could break that in exactly one way — by letting a recorded
responsibility enter the authorization decision — so the move removes that possibility structurally:

- `OperationalResponsibility.scope` has an `ORGANISATION` member carrying `divisionId = null`, so a
  cross-division remit is expressible.
- The schema has **no** uniqueness on `userId`, so one person may hold several responsibilities in
  several divisions. Accountability is not exclusive.
- `src/lib/access.ts`, `src/lib/permissions.ts` and `src/lib/session.ts` never mention a
  responsibility, and `tests/acceptance/workforce-authority.test.ts` asserts that, so no future edit
  can quietly route authority through the new table.
- Named actions are graded rather than given to the role: a responsibility can be recorded only with
  `user:manage`, and a division-scoped competency needs `MANAGE` on its division, so a division
  manager cannot define what "competent" means farm-wide.

## 6. Tests, controls and CI

Environment: a disposable `postgres:17` container; `main`'s schema was migrated into it before any
work. The base revision reproduced pulse 79's recorded numbers exactly (271 / 24 / 182), which is what
makes the deltas below attributable.

| Suite | Base `68eebc5` | This head `0959ffc` |
| --- | --- | --- |
| unit | 271 | **279** |
| acceptance | 24 | **29** |
| atomicity | 182 | **192** |
| e2e | 16 | **17** |

`npm run typecheck` clean. `npm run build` exits 0 and emits all eleven routes, read from the build
output rather than inferred.

**The e2e node is the operational one, not another unit test.** Test `P` drives the real HTTP surface
with a seeded identity: create a competency, create a shift requiring it, assign a person and read back
`INCOMPLETE`, assess, re-read as `VERIFIED` **while the assignment is still `INVITED`**, then create a
second shift with no headcount and read `UNKNOWN` with `required: null`.

**Live negative control** (`evidence/pulse-80/negative-control.txt`). Two defects were planted **at the
definition** in `workforce-rules.ts`, so every call site inherited them:

1. `INVITED` added to the cover states;
2. a null `requiredHeadcount` read as `FILLED`.

Result: exactly **two** unit nodes reddened (`an invitation is not cover…`,
`a shift with no recorded headcount reports unknown cover, not full cover`) and exactly **three**
atomicity nodes (`…reports unknown cover rather than full cover`, `an invitation is not cover until the
assignee confirms…`, `the roster states its own unknown…`). The file was restored byte-identically
(`sha256 d9d49abe48482f1bafaa8254c4dc867ae5c6f7f16a14870d73e3f9b0d3f9621e`) and both suites returned
green. A control that reddened everything, or nothing, would have proved the wrong thing.

**The migration is additive only.** `prisma migrate diff` also churns six pre-existing aquaculture
foreign keys; those were deliberately excluded from the migration file rather than shipped as noise,
and a diff after applying it reports no new drift.

### 6.1 A docs-only commit carried a red live-provider gate, and the rerun was the discriminator

The CI correction commit (`cc90e0ff` → `2310b963`, two markdown files) went red on
`beta-beta-01-english`, which turned `bundle-beta-evidence` red as a consequence — the bundle check
asserts both evidence files are `PASS`, and it observed
`{'beta-01-english.json': 'FAILED', 'beta-02-hausa.json': 'PASS'}`. `beta-01-english` had passed on
`cc90e0ff` twenty minutes earlier, and the commit changed no code.

`gh run rerun 52963713018 --failed` then returned the **same** commit, in the **same** workflow run, to
7/7 `success`. That is the discriminator: the failing leg is the external N-ATLAS space inference
(`provider: external-space`, `status: FAILED` in the emitted artifact), not the tree. Two consequences
worth keeping:

- **A red gate whose failing job is an external inference is not evidence about the commit.** Read the
  failing *artifact status* before attributing it; here the artifact itself records `FAILED` from the
  provider, and the downstream bundle check is a correct consequence of it, not an independent signal.
- **A rerun of the same SHA is a legitimate and decisive experiment** when the alternative explanation is
  a flaky external dependency. It does not launder a real failure: had the second run failed identically,
  the intermittency hypothesis would have been refuted.

## 7. Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 Architecture | domain 9 declared `PARTIAL` with an accurate gap | **evidence resolves** — the contract measures `PRESENT` |
| G2 Implementation | no shift, competency, training or responsibility model or route | **+7 models, +11 routes**, all in the production build |
| G3 Security | the authority model was undocumented for this domain | **pinned** — capability + division grant per act, foreign tenant rows concealed, responsibility provably not an authority source |
| G4 Testing | no workforce test anywhere | **+24 nodes** (8 unit, 5 acceptance, 10 atomicity) **+1 e2e workflow** |
| G5 CI | — | product PR #27: **4/4 checks pass** (`validate`, `validate-and-test`, Vercel, Vercel Preview Comments), `mergeStateStatus: CLEAN`, `isDraft: true`. This record's own PR: **7/7 checks pass**, `CLEAN`, draft |
| G6 Integration | read-only discovery proven per product | unchanged here |
| G7 Operational acceptance | OPEN | **OPEN** — the e2e path is a synthetic seeded identity, not an authorised operator with representative data |
| G8 Operations | — | `DOMAIN-09-WORKFORCE.md` records the authorisation matrix and the honesty rules |
| G9 / G10 | OPEN | OPEN — no acceptance, no deployment |

**No programme gate was closed.** A `PRESENT` domain means the declared evidence resolves. It does not
mean the capability is accepted, and the programme cannot reach `ACCEPTED` while CONTRACT-01 and
CONTRACT-02 are unratified.

## 8. What this does not claim

- **No merge, no deployment, no production data mutation, no credential change, no acceptance.** The
  database was a disposable container and was removed with it.
- Farm OS's `main` is still red. This branch cannot repair it, and does not try: #14 is that repair and
  it is unmerged.
- No workforce UI exists. These are domain and API surfaces; a roster screen is separate work.
- The migration has been applied to a disposable test database only. Applying it to a real database is
  a separate, authorised act.
- **G5 is green on the exact submitted head `0959ffc`, and that is still not a merge.** An earlier draft of
  this record said `validate` was "pending at the time of writing"; it completed `pass` in 2m57s and the
  claim was corrected rather than left standing. A green head is evidence about one tree, not
  authorisation, and this PR is a draft by policy.

## 9. Queue state at the end of this pulse (measured)

| Repository | `main` | Open drafts | Note |
| --- | --- | --- | --- |
| Arkadia | `3716ef77` | **33** (`#863`–`#895`) + this branch | `main` is the pulse-46 merge |
| church-media-os | `df3dd60d` | **10** (`#20`–`#29`) | `main` red; #20 green |
| rhema-farm-os | `f8e10472` | **14** (`#14`–`#27`) | `main` red; #27 this pulse, stacked on #26 |

**The durable-memory defect §0.2 named is now the programme's largest structural problem, and it has
grown to 34 pulses.** `main` carries pulse records to **46**; the programme is at **80**. Every record
from 47 onward — including this one — is reachable only by knowing which of 33 Arkadia branches to
read. Directive §B asks for the register to live in the canonical repository; a register updated on a
branch that never merges is volatile memory with extra steps. This pulse records the finding and does
not repair it by writing a competing register copy, because a 34th copy would be the same defect.

## 10. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**PULSE:** 80
**SANDBOX:** fresh session; all three repositories re-read from GitHub before any mutation
**DELIVERABLE:** Farm OS (Deliverable 3) — directive domain 9
**REPOSITORY:** `Arkadia-Oversoul-Prism/rhema-farm-os` (product), `Arkadia-Oversoul-Prism/Arkadia` (record)
**BASE SHA:** `68eebc51` (farm queue top, PR #26 head); Arkadia record base `3716ef77`
**FINAL SHA:** this branch's head (recorded in the PR; a record cannot contain its own hash)
**BOUNDED MOVE:** close Farm domain 9's measured gap — shifts, roster, competencies, training records and
operational responsibilities — with the honesty properties enforced rather than documented.
**IMPLEMENTATION:** 7 models + 6 enums + additive migration; 11 routes; a pure rules module and a
service; the executable contract updated to `PRESENT`; two inventory tests extended; domain doc.
**TESTS:** unit 271→279; acceptance 24→29; atomicity 182→192; e2e 16→17; typecheck clean; build exits 0
and emits all 11 routes.
**CI:** product PR #27 — **4/4 checks pass** on `0959ffc`, `CLEAN`, draft; this PR — **7/7 checks
pass** on `cc90e0ff`, `CLEAN`, draft. Green CI is not merge authority.
**PR:** `rhema-farm-os#27` (draft, stacked on #26); this record's PR in Arkadia (draft).
**EVIDENCE:** `docs/programme/evidence/pulse-80/`; product PR #27; `docs/programme/DOMAIN-09-WORKFORCE.md`
in the product repository.
**GATES CLOSED:** none.
**GATES OPEN:** G5 green at the submitted head but the PR is a draft and unmerged, so the *programme*
gate is not closed (a green head is not a merged pipeline); G7, G8, G9, G10 open; CONTRACT-01/02
unratified. G1/G2/G3/G4 advanced for domain 9.
**BLOCKERS:** §F rank 3 — both product `main`s are red and their repairs (#20 media, #14 farm) are
unmerged; rank 2 — contract ratification is owner authority; rank 4 — every remaining Arkadia
capability row is claimed by one of 33 open heads.
**NEXT PULSE:** rank 3 is still BLOCKED on human merge, so take the next genuinely unclaimed product
slice. Farm now measures **15 PRESENT / 0 PARTIAL / 0 ABSENT**, so no farm domain remains: the candidate
is a Media OS domain that no open head claims — re-derive Media's measured table first, because its
10 open drafts claim domains 3, 8, 10, 11, 12 and 13 and the audit column in its contract is still the
pulse-05 prose.
**AUTHORITY REQUIRED:** human merges (Arkadia `#863`–`#895`, media `#20`–`#29`, farm `#14`–`#27` in
stack order); ratification of CONTRACT-01/02; the entitlement-source and machine-identity decisions;
any deployment, data mutation or commissioning act.
**STATUS:** COMPLETE (the bounded move landed on a branch, tested, with a live control). Not merged, not
deployed, not accepted.
