# Pulse 54 — the product could redact a person but had no policy, no export and no erasure

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 54
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Media OS (Deliverable 2) — domain 13, auditability and data protection
**Directive section J report:** section 8

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Every claim was re-read from GitHub, with the full 40-character
SHA wherever a revision was involved.

| Claim inherited from pulse 53 / the register | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `3716ef77` | `gh api .../commits/main` | **confirmed** `3716ef77bebfd3b60b75a3745cc0af6b1e96f634` |
| Arkadia open drafts = #863–#866 stacked, #867, #868 | `gh pr list --state open` | **stale** — **7** drafts. Pulse 53's own record PR **#869** is the seventh |
| The stack `#863 → #864 → #865 → #866` | `pulls/{n}.baseRefName` | **confirmed** — each base is the previous head |
| `main` CI | `commits/3716ef77…/check-runs` | **confirmed** 17 `success`, 1 `skipped`, 0 failed, 0 cancelled |
| Media OS `main` = `df3dd60d`, red | `gh api .../commits/main` + `check-runs` | **confirmed** — `Typecheck, lint, tests, build` and `validate` both `failure` |
| Farm OS `main` = `f8e10472`, red | same | **confirmed** — `validate-and-test` and `validate` both `failure`; `backup` success |
| Media `#20` / `#21` green, unmerged | `commits/{c7b34c56,586bfa44}/check-runs` | **confirmed** — both heads carry 3/3 `success` |
| Farm `#14` / `#15` / `#16` stacked, unmerged | `pulls/{14,15,16}.baseRefName` | **confirmed** — `#14 → #15 → #16`, chain from `main` |

One correction, stated rather than silently applied: the Arkadia queue is **seven** drafts, not six.
Pulse 53 could not count its own record PR because that PR did not exist when it measured.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security / data integrity | **No — closed.** F-1 and F-1b are merged on `main`; F-2 (dev-mode unsigned identity) is an operator/Firebase decision, not code. |
| 2 | Contract ratification (CONTRACT-01/02) | **No** — owner authority. |
| 3 | Broken product pipelines | **No.** Both repairs are green at their heads and unmerged: Media `#20` `c7b34c56`, Farm `#14`. BLOCKED on a human merge, and a branch cut from a red `main` cannot produce a trustworthy verdict. |
| 4 | Missing universal capabilities | **No — occupied.** Matrix rows 12/13 are `#863`, row 8 is `#864`/`#865`, row 14's recovery half is `#866`; row 10 is the machine-identity owner decision. A parallel branch would compete on the same files (`tests/test_arkadia_one_foundation_acceptance.py`, the workspace router), which §D forbids. |
| 5 | Missing integration contracts | **No** — the entitlement source and machine identity are owner decisions (CONTRACT-02 §4.2, §13). |
| 6 | **Incomplete product workflows** | **Yes.** Media OS domain 13 measured `PARTIAL` — audit present, protection absent — and no open head touches it. |
| 7–8 | Acceptance tests, operations | Blocked behind rank 3 for a trustworthy verdict, or contended. |

Rank 6 was selected. The decisive measurement is not the register's prose but the product tree:
Media OS `main` (`df3dd60d`) and `#21`'s head (`586bfa4`) both return **zero** matches for
`retention|erasure|anonymi` under `src/`. The audit that named this gap (pulse 05, at `f53fe438`)
is still accurate at `586bfa4`, so no re-audit correction was needed — the first time in four pulses
that a product-domain audit survived intact.

**Why Media OS and not Farm OS.** Farm OS still carries five `PARTIAL` domains (5, 8, 9, 13, 14), so
rank 6 is not exhausted. Media OS was chosen because (a) its domain 13 gap is the only one in either
product that is *data-protection* rather than workflow-completeness, (b) Media's stack is three deep
(`#20 → #21 → new`) against Farm's four (`#14 → #15 → #16 → new`), and (c) pulses 52 and 53 were both
Farm-side, so a Media-side move keeps the two products converged rather than serialising one.

## 3. The bounded move

| Change | Path (`church-media-os`) |
| --- | --- |
| Three enums, three tables | `prisma/schema.prisma` |
| Additive migration (no drops, no retypes, no renames) | `prisma/migrations/20261230051201_data_protection/` |
| Retention reading, redaction planning, request lifecycle, export, erasure | `src/lib/domain/data-protection.ts` |
| Permissions | `src/lib/auth/policy.ts` (`data.protection.read`, `data.protection.manage`) |
| Validation | `src/lib/validation/schemas.ts` (4 schemas) |
| Server actions + surface | `src/app/actions/data-protection.ts`, `src/app/(app)/data-protection/page.tsx`, `src/components/shell/nav.ts` |
| 16 unit + 21 integration nodes | `tests/unit/data-protection-retention.test.ts`, `tests/integration/data-protection.test.ts` |
| Domain record | `docs/programme/DOMAIN-13-AUDITABILITY-AND-DATA-PROTECTION.md` |

The branch is based on **`#21`'s head** (`586bfa4`), not `main`: `main` does not typecheck, so a
branch cut from it cannot produce a trustworthy verdict. Merge order is `#20` → `#21` → this.

## 4. The design decision, and why it is not cosmetic

Media OS is deliberately append-only: nothing is hard-deleted and every mutation writes an
`ActivityEvent` in the same transaction. A right to erasure pulls the other way, because the row that
proves what happened names the person who did it.

**Erasure is redaction to a non-identifying tombstone, never row deletion.** The `User` row survives
(its id is referenced by the audit trail, uploads, custody events and cost entries),
`ActivityEvent` rows survive with `actorName` replaced, the `Membership` is `SUSPENDED` so authority
is removed with identity, and the redaction ledger records **presence, never value**
(`PRESENT` / `ALREADY_ABSENT`).

The recorded invariants, each with a node:

| Invariant | Mechanism |
| --- | --- |
| an undeclared class is not "forever" and not "overdue" | `readRetention(undefined, age)` → `basis: UNDECLARED`, `dueForReview: null` |
| an unresolvable age is not age zero | `dueForReview: null`, `reason: AGE_UNKNOWN`, counted separately |
| "nothing overdue" ≠ "nothing assessed" | `dueForReviewCount` and `assessedCount` are separate figures |
| zero days is a deletion policy, so it is refused | `retentionPolicySchema` requires ≥ 1 day |
| retention deletes nothing | the reading is a human review queue; no destructive path exists in the domain |
| erasure preserves the accountability record | row survives; activity count after erasure is *greater* than before |
| the erasure must not re-publish what it erased | its own audit event carries counts only, and a test asserts absence of the erased email, name and phone |
| the ledger names the exact rows | one entry per redacted field per row, including one per `ActivityEvent` |
| erasure removes authority, not only identity | every `ACTIVE` membership → `SUSPENDED`; volunteer profile deactivated |
| the last owner cannot be erased | `409` — it would leave the institution without an accountable person |
| a completed request is terminal | a second execution is a `409` |
| erasure is a human decision | approval required first; a refusal needs a recorded reason ≥ 10 characters; a member cannot erase themselves |
| a subject may ask for their own export | `EXPORT` self-service without `data.protection.manage`; asking about someone else is `403` |
| tenant isolation | a foreign institution's request is `404`, not `403`; foreign lists are empty |

## 5. Tests, controls and measurements

Environment: isolated `postgres:17` container, `TEST_DATABASE_URL` at
`church_media_os_test`, the sandbox-injected `DATABASE_URL`/`TEST_DATABASE_URL` unset so the
repository's own database guard applies.

```
npx prisma validate    -> The schema at prisma/schema.prisma is valid
npm run db:migrate     -> All migrations have been successfully applied
npx tsc --noEmit       -> clean
npm run lint           -> clean
npm test               -> Test Files 24 passed (24) | Tests 257 passed (257)
npm run build          -> EXIT=0 ; "ƒ /data-protection  1.62 kB  108 kB"
```

Baseline attribution, measured in the same environment on the same tree by excluding this change's
two test files: `22 passed (22)` files, `220 passed (220)` tests. Delta **+2 files / +37 tests**,
exactly the 16 unit + 21 integration nodes added. The passed count was measured, not inferred from a
total.

Migration is additively verified, not assumed:
`grep -inE "DROP |ALTER COLUMN|DELETE FROM|TRUNCATE|RENAME " <migration>.sql` → no match.

Three negative controls, each mutating the production module and then restored byte-identically:

| Control | Mutation | Observed |
| --- | --- | --- |
| A | `owners <= 1` → `owners <= 0` | `1 failed \| 20 passed (21)` — exactly the sole-owner node |
| B | erasure audit metadata gains `subjectEmail: user.email` | `1 failed \| 20 passed (21)` — exactly the "records the act" node |
| C | undeclared class scored `dueForReview: false` | `3 failed \| 13 passed (16)` — undeclared verdict, due-vs-assessed, age-unknown |

Control B is the load-bearing one. Without it, "the audit event does not re-introduce the erased
value" would be a claim that happens to be true rather than a property a test can defend.

## 6. The register append conflicts with three sibling pulses, and that is measured

Four open PRs now append a section to the same register: `#867` (§16, pulse 51), `#868` (§13,
pulse 52), `#869` (§17, pulse 53) and this one (§18). Each appends at end-of-file, so each pair
collides on that single hunk. The resolution is a union: keep §11, §12, §13, §16, §17, §18 in order.
Nothing is superseded by another pulse's section — they measure different things — so no merge
resolution needs a judgement call beyond "keep all of them".

Section 18 was chosen because 11, 12, 13, 16 and 17 are taken. Section 12 was left byte-identical:
renumbering another pulse's section would rewrite a measurement this pulse did not take.

## 7. What this pulse did not do

* It did not merge anything. All seven Arkadia drafts, both Media drafts and all three Farm drafts
  remain open; merge execution is a human decision.
* It did not repair Media OS `main`. `main` stays red until a human merges `#20`.
* It did not re-audit the Farm OS domain table, and does not claim Farm's states are current.
* It did not implement automatic retention destruction, cross-institution erasure, free-text search
  for a person inside other people's notes, object-storage lifecycle rules, or a self-service request
  status view. Each is recorded as follow-on work rather than implied coverage.
* It did not touch `api/main.py`, the platform adapter contract, or any Arkadia One capability row.

## 8. Directive section J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme
**PULSE:** 54
**SANDBOX:** fresh session; no inherited state
**DELIVERABLE:** Media OS (Deliverable 2) — domain 13
**REPOSITORY:** `Arkadia-Oversoul-Prism/church-media-os` (code), `Arkadia-Oversoul-Prism/Arkadia` (record)
**BASE SHA:** `586bfa4` (Media `#21` head) / `3716ef77` (Arkadia `main`)
**FINAL SHA:** Media `90a95ec` (PR **#22**); Arkadia — the commit carrying this record
**BOUNDED MOVE:** implement domain 13's missing protection half — retention, subject export, erasure
**IMPLEMENTATION:** 3 models + 3 enums + additive migration; domain module; 2 permissions; 4 schemas; 5 server actions; `/data-protection` surface; nav entry
**TESTS:** `npm test` 257/257 (baseline 220, +37 attributed); `tsc` and `lint` clean; production build EXIT=0; three negative controls
**CI:** measured after the push — Media `90a95ec` check-runs **3/3 `success`** (`validate`, `Typecheck, lint, tests, build`, `Vercel Preview Comments`); Arkadia `d7a8f6a1` check-runs **7/7 `success`**. The media commit carries one **`Vercel` deployment status `failure`**, which is present on media `main` `df3dd60d` itself and is therefore pre-existing and not attributable to this branch. A green check-run set is not a green commit status, and neither is a merge.
**PR:** **#22** (draft, base `feat/mediaos-finance-costing-domain-01`) — new; plus this record PR
**EVIDENCE:** `docs/programme/DOMAIN-13-AUDITABILITY-AND-DATA-PROTECTION.md` (Media); this file and register §18 (Arkadia)
**GATES CLOSED:** none. Domain 13 moves `PARTIAL` → `IMPLEMENTED` + `TESTED` on an unmerged branch
**GATES OPEN:** G5 (unread here), G6 unchanged, G7, G8, G9, G10
**BLOCKERS:** Media and Farm `main` red pending human merges (`#20`, `#14`); CONTRACT-01/02 unratified; no machine identity; no authorised identity has exercised a product workflow
**NEXT PULSE:** with Media's 13 domains now all `PRESENT` or `PARTIAL`, re-derive the Media domain table from the tree at `#22`'s head and take the highest-ranked remaining `PARTIAL` — domain 3 (production projects and briefs, no project or brief entity) or domain 8 (post-production workflows). If Farm is preferred, domains 5, 8, 9, 13 remain `PARTIAL`
**AUTHORITY REQUIRED:** human merge of `#20` → `#21` → `#22`; ratification of CONTRACT-01/02; the machine-identity decision
**STATUS:** COMPLETE
