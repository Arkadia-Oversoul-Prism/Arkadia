# Pulse 15 — 2026-12-27 — Media OS gates did not select stacked pull requests

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 15
**Sandbox:** fresh automation session; repositories cloned from GitHub, no prior state inherited
**Deliverable:** Media OS (pipeline integrity) + programme
**Directive section J report:** section 12 below

This record is append-only and is the authority for its own measurements. It does not edit any
other pulse record and it does not edit `ARK-ECOSYSTEM-001-REGISTER.md`; the reason is in section 11.

---

## 1. Re-verification of the previous pulse, before any work

Pulse 14's claims were re-measured against GitHub and the clones, not read from the record.

| Pulse 14 claim | How it was re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `a64b7a9c` | `git fetch` + `git rev-parse origin/main` | **confirmed** `a64b7a9cb90819b3ddb56b9e69004da701a7aa30` |
| church-media-os `main` = `f53fe438` | clone HEAD | **confirmed** `f53fe438f4294d2d4c30e54731b13b51b871413d` |
| rhema-farm-os `main` = `241ae03c` | clone HEAD | **confirmed** `241ae03cbc255985d68080d44a46b13ed4f5f78a` |
| Arkadia has 10 open PRs | `gh pr list --state open` | **11** — the delta is #825 itself, opened by pulse 14 after its own count |
| #822 is the composed candidate at 24/24 green | `gh pr checks 822` | **confirmed**: 24 checks, 24 `pass`, head `10ad774b` |
| church-media-os #15 reports only Vercel checks | `gh pr checks 15` | **confirmed** |
| #15's cause is `ci.yml`'s `pull_request: branches: [main]` | read the workflow; compared against #12/#13/#14 | **confirmed, and now repaired** (section 3) |
| M6 (Farm OS adapter) is `BLOCKED`, not eligible | `rhema-farm-os` `src/auth*` — NextAuth v5 credentials; CONTRACT-02 §4.2 requires a forwarded Firebase ID token | **not re-litigated**; accepted as recorded, and no work below depends on it |

Nothing in pulse 14's record was contradicted. Its queue table said "Arkadia 10 open PRs"; the
measured value at this pulse's start is **11** for the reason above.

---

## 2. Move selection

Directive section F ranking, applied to the blockers as measured — not as summarised.

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Non-human caller identity, entitlement source, rate-limit policy unratified | **No** — reserved to the owner |
| 2 | CONTRACT-01/02 unratified; the whole platform foundation exists only on unmerged branches | **No** — merge is human-only; a 12th concurrent lane is forbidden by pulse 11 |
| 3 | **Verification pipelines that do not run** | **Yes** |
| 4 | Universal entity projections (project / task / approval) | Yes, but the register records it as larger than one bounded move and it needs a design decision |
| 5 | Product acceptance suites tied to the domain lists | Yes |
| 6 | Adapter runbook, platform recovery procedure | Yes |

Rank 3 was selected because it is the highest-ranked item whose dependencies are satisfied, and
because the measurement in section 3 shows a *current* open PR carrying 23 unexecuted tests. A gate
that does not run is not a gate; the repository's own history already records this class twice
(`test_baseline_fingerprint.py`, `test_boot_syntax_boundary.py` both green and executed by no
workflow). This is the same defect one layer out: the workflow exists and is correct, and GitHub
does not select it.

---

## 3. The defect, measured

Both Media OS gates filtered `pull_request` by **base** branch:

```yaml
on:
  pull_request:
    branches: [main]
```

GitHub selects `pull_request` workflows on the **base** branch of the PR. A PR stacked on a feature
branch therefore matched nothing, and GitHub reports nothing for a workflow that did not run — so
the PR showed no failing check rather than an absent one.

Measured with `gh pr checks`, on the four Media OS PRs open at the start of this pulse:

| PR | Base | `Typecheck, lint, tests, build` | `validate` |
| --- | --- | --- | --- |
| #12 | `main` | pass | pass |
| #13 | `main` | pass | pass |
| #14 | `main` | pass | pass |
| **#15** | `feat/arkadia-readonly-integration-adapter` | **not reported** | **not reported** |

#15 is pulse 14's own delivery: a read-only Arkadia workspace panel with 23 new tests. None of them
had been executed by CI, and `next build` was unchecked as well, because the Vercel Preview
deployment fails for an unrelated pre-existing reason (no `DATABASE_URL` in the Preview
environment, recorded as blocker 4).

```
#15 as observed:  "no failing checks"     (reads as: verified)
#15 as measured:  zero gate executions    (nothing was verified)
```

This is the dangerous direction: an unrun gate is indistinguishable from a passing one in a PR's
check list.

---

## 4. The repair

`church-media-os` `.github/workflows/ci.yml` and `.github/workflows/validate.yml`:

```diff
 on:
-  pull_request:
-    branches: [main]
+  # No `branches` filter: it selects on the PR's BASE branch, so a stacked PR
+  # ran neither this job nor validate.yml and reported nothing about having
+  # skipped them. Every pull request is verified.
+  pull_request:
   push:
     branches: [main]
```

`push` filters are unchanged, so a push to `main` is still gated exactly once and a branch push does
not run the suite twice.

The guard extends the file that already guards this job's service container, database URLs and
migrate-before-test order — `tests/unit/ci-workflow.test.ts`, added when the gate was repaired in
#11. It carries a base-selection detector and, for **both** workflow files, asserts that a PR based
on a feature branch is selected and that a PR based on `main` is selected; that `push` still
carries a `branches` filter containing `main`; and, as a **negative control**, that the replaced
shape `{branches: ["main"]}` is reported as *not* selecting a stacked PR while still selecting
`main`. Without that control the positive assertions would pass on any workflow at all.

## 5. Verification, with a live negative control

| Command | Result |
| --- | --- |
| `npx vitest run tests/unit/ci-workflow.test.ts` | **11 passed** (4 pre-existing + 7 new) |
| Defect reinstated in **both real workflow files**, then the guard re-run | **2 failed / 9 passed** — exactly one failure per gate, on the stacked-base assertion; the `main` assertions correctly stayed green |
| Fix restored byte-identically, guard re-run | **11 passed** |
| `npx vitest run tests/unit` | **34 passed / 5 files** |
| `npm run typecheck` | clean |
| `npm run lint` | clean |

The negative control was executed against the repository's real workflow files, not a fixture, so
it demonstrates that the guard reads what this repository ships.

**Runtime evidence, read from the exact head `15d323d5`:** `Typecheck, lint, tests, build` **pass**
(1m29s) and `validate` **pass** (1m39s) on PR **#16**. Both gates that this pulse repaired now run on
a PR and pass. `Vercel` fails for the pre-existing Preview environment reason recorded as blocker 5
and is not attributable to this branch. The repair is verified by the gates it repaired.

**Effect on #15, stated precisely.** `pull_request` runs the workflow definition from the PR's merge
commit, so #15 does not gain its gate from #16 alone. The repair reaches a stacked PR once it is an
ancestor of that PR's base branch — after #16 lands on `main`, or is merged into
`feat/arkadia-readonly-integration-adapter`. #15 remains without gate evidence until then. That is
a limitation of this repair, not a claim it does not make.

---

## 6. The defect class across all three repositories — measured

Every workflow in the three canonical repositories was parsed with a real YAML parser
(`js-yaml`) and classified by its `pull_request` trigger.

| Repository | Workflows | Selects every PR | **Base-filtered** | No `pull_request` trigger |
| --- | --- | --- | --- | --- |
| `church-media-os` | 2 | **2** (after this repair; 0 before) | 0 | 0 |
| `rhema-farm-os` | 5 | 2 | 0 | 3 (`workflow_dispatch` / `schedule` only) |
| `Arkadia` | 62 | 51 | **5** | 6 |

The five base-filtered Arkadia workflows are:

| Workflow | What it gates |
| --- | --- |
| `executive-office-identity-governance.yml` | executive identity, delegation registry, dispatch revocation |
| `http-error-contract.yml` | the 5xx error contract — an error must not return the exception's own text |
| `n-atlas-external-beta.yml` | external provider beta validation |
| `n-atlas-provider-forensics.yml` | provider forensics capture |
| `openapi-security-metadata.yml` | OpenAPI security metadata contract |

Two of those are security surfaces. They are green on the current Arkadia queue only because every
open Arkadia PR happens to be based on `main`; the first stacked Arkadia PR that touches the error
or OpenAPI surfaces would lose its own gate silently. This is recorded, **not repaired**: it is a
different repository from this pulse's bounded move, and repairing five gates is not one move.

---

## 7. Gates

| Gate | Movement |
| --- | --- |
| G1 Architecture | none |
| G2 Implementation | none — this pulse changed no product behaviour |
| G3 Security | **advanced**: two security-adjacent gates in Arkadia were found to be unselected for stacked PRs (recorded, section 6). No security defect was found in the repaired surface |
| G4 Testing | **advanced**: 7 new nodes; the negative control proves the detector detects the defect it names |
| G5 CI | **CLOSED for church-media-os `15d323d5`** — `Typecheck, lint, tests, build` **pass** and `validate` **pass** on the exact head; the only red check is `Vercel`, pre-existing on `main` |
| G6 Integration | none — unchanged, `BLOCKED` |
| G7 Operational acceptance | none |
| G8 Documentation | none |
| G9 Human acceptance | **OPEN** |
| G10 Commissioning | **OPEN** |

**Nothing is `DELIVERED`.** No merge occurred, by anyone, on anything in this pulse. #16 is a draft.

---

## 8. Blockers, re-ranked

1. **GOVERNANCE (human).** CONTRACT-01/02 remain unratified; CONTRACT-02 §15 requires seven
   approvals. Every acceptance claim for Deliverables 1–3 is gated on this. Unchanged.
2. **ARCHITECTURAL (human merge).** The Arkadia One foundation exists only on branches. #822 is the
   composed candidate at 24/24 green and supersedes #813/#818/#819/#820/#821; #816/#817 are
   superseded docs audits; #823 is stacked on #822; #824/#825 are records. Eleven open Arkadia PRs,
   zero merged since pulse 03b. Unchanged and now the programme's dominant cost: every later pulse
   must work around an unmerged foundation.
3. **PIPELINE — Media OS: CLOSED (pending merge).** Repaired at the source in #16. It stays open
   until #16 merges, because the repair only takes effect for a stacked PR once it is an ancestor of
   that PR's base.
4. **PIPELINE — Arkadia (new, measured, eligible).** Five workflows select only PRs based on `main`,
   two of them security surfaces (section 6). Eligible and bounded; not repaired here to keep this
   pulse to one move.
5. **ENVIRONMENT (human).** Vercel Preview has no `DATABASE_URL`; every Media OS PR reports a red
   `Vercel` check for that reason, including #16. Pre-existing on `main`, not attributable to any PR.
6. **MISSING UNIVERSAL CAPABILITY.** Platform-owned project / task / approval projection. Unchanged;
   needs a design decision.
7. **MISSING ACCEPTANCE SUITES.** Neither product has an acceptance suite tied to the directive's
   domain lists. Unchanged.
8. **DOCUMENTATION / OPERATIONS.** No adapter runbook, no platform recovery procedure. Unchanged.

---

## 9. Next eligible bounded move

**Pulse 16 — repair the same selection defect in Arkadia's five base-filtered workflows, with one
guard that is parametrized over the workflow corpus.** It is rank 4 in section 8, fully eligible,
touches no product code, and it is the same defect already proven in this pulse — so the detector
and its negative control exist and only need to be moved to the repository where the remaining
occurrences are. `http-error-contract.yml` and `openapi-security-metadata.yml` make it a
security-adjacent repair rather than tidying.

It must not be done by deleting the `paths` filters: those select *which* PRs run a gate, and they
are correct. Only the `branches` filter under `pull_request` is the defect.

Alternative, if the owner prefers product progress: the Media OS or Farm OS acceptance suite tied to
the directive's domain lists (section 8 item 7), which is completion criteria 2 and 3.

What must not happen is a twelfth Arkadia implementation PR opened while eleven remain unmerged.

---

## 10. Human approval required

- Merge of `church-media-os` **#16** (this pulse's bounded move). It changes CI selection for the
  whole repository, so it should be read before it lands.
- Merge disposition of the eleven open Arkadia PRs, and specifically of **#822** as the composed
  candidate, with #813/#816/#817/#818/#819/#820/#821 closed as superseded once it lands.
- Ratification or rejection of CONTRACT-01 / CONTRACT-02; the entitlement source; the credential
  model for unattended callers; CONTRACT-02 §15 items 4–7 including the explicit tenant mapping.
- Vercel Preview environment configuration (blocker 5).
- Every deployment, production data access, and any commissioning act (G9, G10).

---

## 11. Why this pulse does not edit the register, and what is owed

`docs/programme/pulses/` exists only on the unmerged #822 branch; `main` still carries the
monolithic register last updated at pulse 03b. Eight open drafts already rewrite or append to
`ARK-ECOSYSTEM-001-REGISTER.md` (#816, #817, #819, #820, #821, #822, #823). A ninth editor would
worsen the next composition, which is exactly the failure pulse 08 was created to stop.

So this record is a new file, conflict-free against every open PR, and the register pointer is
**owed**:

- **§1 pointer** — "Newest: `pulses/PULSE-15.md`".
- **§5 index** — rows for pulses 12, 13, 14 and 15.
- **§9 queue** — the measured inventory in section 8 above.

The owner of that edit is whoever lands #822 together with #823; this record supplies the content
and does not compete for the file.

**Register drift, stated plainly:** `main`'s register says "Last updated: pulse 03b" while twelve
pulse records exist across branches. That is a governance gap, not a technical one, and it is
recorded here rather than papered over.

---

## 12. Directive section J report

```
PROGRAMME: Arkadia Ecosystem Integration Programme
PULSE:     15
SANDBOX:   fresh session; three canonical repositories cloned, state reconstructed from GitHub
DELIVERABLE: Media OS (pipeline integrity) + programme
REPOSITORY: Arkadia-Oversoul-Prism/church-media-os (bounded move)
            Arkadia-Oversoul-Prism/Arkadia (this record)
BASE SHA:  church-media-os f53fe438f4294d2d4c30e54731b13b51b871413d
           Arkadia a64b7a9cb90819b3ddb56b9e69004da701a7aa30
FINAL SHA: church-media-os 15d323d55e01e68a7e02effa15f70fa9e2e90207
           Arkadia <this commit>
BOUNDED MOVE: make both Media OS gates select every pull request, so a stacked PR
              can no longer carry unexecuted tests while reporting no failing check
IMPLEMENTATION: .github/workflows/ci.yml and validate.yml drop the pull_request
              `branches: [main]` filter (push filters unchanged); 7 new guard nodes
              in tests/unit/ci-workflow.test.ts with a base-selection detector and a
              negative control
TESTS:        vitest tests/unit/ci-workflow.test.ts -> 11 passed
              live negative control (defect reinstated in both real files) -> 2 failed / 9 passed
              restored -> 11 passed; vitest tests/unit -> 34 passed; typecheck and lint clean
CI:           church-media-os 15d323d5 -> "Typecheck, lint, tests, build" PASS (1m29s);
              "validate" PASS (1m39s); "Vercel" fail (pre-existing Preview environment gap,
              reproduced on main, not attributable to this PR)
PR:           church-media-os #16 (draft, base main)
EVIDENCE:     this file; PR #16 description and its check-runs; section 6 audit of all
              69 workflows across the three repositories
GATES CLOSED: G5 for church-media-os 15d323d5
GATES OPEN:   G1, G2, G3 (advanced, not closed), G4 (advanced), G6, G7, G8, G9, G10
BLOCKERS:     contract ratification; eleven unmerged Arkadia PRs; Vercel Preview environment;
              five base-filtered Arkadia workflows; universal entity projections;
              product acceptance suites; adapter runbook
NEXT PULSE:   repair the five base-filtered Arkadia workflows with one corpus-parametrized
              guard (section 9)
AUTHORITY REQUIRED: merge of #16; disposition of the eleven Arkadia PRs and of #822 as the
              composed candidate; CONTRACT-01/02 ratification and the §15 approvals; the
              entitlement-source and unattended-credential decisions; Vercel Preview config;
              any deployment or commissioning act
STATUS:       COMPLETE for the bounded move. The programme is not complete and nothing is
              DELIVERED or ACCEPTED.
```
