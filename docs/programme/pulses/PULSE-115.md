# Pulse 115 — the queue was adjudicated but never executed; it is executed now

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 115
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Deliverable 1 (Arkadia One) — the merge queue that restores its build pipeline
**Directive §J report:** section 6

---

## 1. Pulse-start re-verification (nothing inherited)

Every claim below was re-measured against GitHub at pulse start, 2027-01-02T09:0xZ.

| Claim inherited | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `c49f6e6d`, does not import | `git/ref/heads/main` + `python -c "import api.main"` | **confirmed** — `SyntaxError: expected 'except' or 'finally' block` at `solspire/platform_workspace_router.py:1554` |
| 12 Arkadia draft heads surround the defect | `pulls?state=open` | **confirmed** — #924, #926–#937, 12 open, all draft |
| #933 is the landable unit | `pulls/933` + `pulls/933/checks` | **confirmed** — head `0d0610a3`, `MERGEABLE`/`CLEAN`, **24 success / 0 failure** |
| Media OS `main` green, #30/#31 open | `commits/main/check-runs` | **confirmed** — `93acb10f`, `validate` + `Typecheck, lint, tests, build` both `success` |
| Farm OS `main` red, #28/#29/#30 green | `commits/main/check-runs` + PR checks | **confirmed** — `8c6c6ac` carries `validate` and `validate-and-test` **failure**; #28, #29, #30 each 4/4 `success` |

Ranks 3 and 4 are therefore **not free in any repository**: in all three, the repair exists, is
green, and waits on a human merge. That is unchanged by this pulse and this pulse does not
pretend otherwise.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security — F-2 dev-mode token verification; anonymous key-write handlers | **No.** Authorization-model change, reserved to the owner. |
| 2 | Architectural — CONTRACT-01/02 ratification; branch protection/rulesets | **No.** Owner authority. |
| 3 | Broken pipelines — Arkadia import, Farm `main`, Media's four absent migrations | **No.** Every repair exists and is green: #933, #29, #30. Human merges. |
| 3 | **The queue the human must act on has never been executed as a composition** | **Yes.** Pulse 114 composed it and said so explicitly: "Only run A's tree was test-executed; B and C were not." |
| 4 | Missing universal capabilities — `EVENT`/`PERSON` unbound on `main` | No — carried by #933 itself. |
| 5–8 | Integration contracts, product workflows, acceptance tests, documentation | No — each sits behind an unmerged head in the same three repositories. |

Rank 3 was taken because it is the only free part of rank 3, and because the programme's own
recorded defect class is *"a merge is not a landing"*: the single most expensive failure mode
here is a human merging a sequence that produces another broken `main`. Pulse 114 produced the
order but measured one tree of it. This pulse measures the composition.

## 3. The bounded move

**Execute the composed queue tree and prove, by running it, that the repair-then-re-measure
sequence lands a tree with no new failing node.**

Two disposable detached worktrees, no merge, no push, no deployment:

```
/tmp/w936   PR #936 head 2bcc9560  (based on broken main c49f6e6d)      the "before"
/tmp/wcomp  PR #933 head 0d0610a3  + merge of PR #936 head 2bcc9560
            merge ef5d111e; register resolved as append-only union (§33–36 + §37)
```

## 4. What the execution established

Pulse 114 classified five of #936's checks as "import-caused — re-measure after the repair
rather than repair now". That classification is now **measured, not asserted**. Every command
below is the command the corresponding workflow itself runs:

| Gate | #936 alone (broken base) | composed | verdict |
| --- | --- | --- | --- |
| `boot-syntax` | 1 failed, 12 passed | **118 passed** | import-caused |
| `test` (economic-seam domain) | 183 passed, **3 errors** | **186 passed** | import-caused |
| `stellar-contract` | **7 failed**, 25 passed | **32 passed** | import-caused |
| `console-contract` | **55 failed**, 1520 passed | 10 failed, **1565 passed** | 45 repaired; 10 residual are sandbox-only |
| `posture-currency` | **12 failed**, 20 passed | **32 passed** | import-caused |

Full suite on the composed tree: **11 failed, 7075 passed, 43 skipped, 2 xfailed, 1 error** —
**12 nodes**, and the identical 12 nodes reproduce on `#933` alone in this same environment:

```
10  tests/test_mission_lifecycle_adapter_contract.py   needs web/arkadia_console/node_modules/typescript
 1  tests/test_ais_w2_living_gate_grove_handoff.py     pre-existing Firebase pin
 1  tests/test_autonomy.py                             ERROR — CE-01, reserved to the sovereign
```

**#936 introduces zero failing/error nodes onto the repaired tree**, and 80 of the 87 nodes red
on its own broken base execute and pass once the import boundary is restored. The human's
step 1 → step 2 ("merge #933, then re-measure") is now evidenced rather than argued.

## 5. A second measurement: Media OS #30 is not blocked by Vercel

`#30` carries Media OS's four missing Prisma migrations and six of the thirteen directive D.2
domains, and its only red check is `Vercel`. The control decides it:

```
main 93acb10f   Vercel: success
PR #20 … #31    Vercel: FAILURE   (all twelve)
```

`#20`'s merge **is** main, and main deploys successfully. A gate red on every PR head and green
on the commit one of them produced is measuring the preview environment, not the branch. The
independent check agrees: a clone of `#30` builds (`npm ci && npm run build`, `BUILD_EXIT=0`)
with a `DATABASE_URL` present; without one it fails on the repository's own
`UnsafeDatabaseError` guard, which is the guard working, not a defect.

Media #30 is landable on its engineering gates. Details:
`evidence/pulse-115/media-vercel-classification.txt`.

## 6. Directive §J report

```
PROGRAMME:   Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
PULSE:       115
SANDBOX:     fresh session, independent of pulse 114
DELIVERABLE: Arkadia One (Deliverable 1) — the merge queue restoring its build pipeline
REPOSITORY:  Arkadia-Oversoul-Prism/Arkadia
BASE SHA:    c49f6e6d (verified live; unchanged through this pulse)
FINAL SHA:   this branch's head (docs-only; no source change)
BOUNDED MOVE: execute the composed repair queue (#933 + #936) and measure whether the
              merge sequence lands new failing nodes
IMPLEMENTATION: no source change. Two detached worktrees, one append-only register merge,
              five gate commands executed on both sides, one full suite on the composition.
TESTS:       boot-syntax 118P; economic-seam 186P (was 3E); stellar 32P (was 7F);
             console-contract 1565P/10 env-only (was 55F); posture 32P (was 12F);
             full suite composed 11F/7075P/1E = 12 nodes, identical on #933 alone.
CI:          not applicable to this head beyond its own docs gates — see section 5 of the
             PR body for what was and was not observed.
PR:          draft, this branch. No merge requested.
EVIDENCE:    docs/programme/evidence/pulse-115/
GATES CLOSED: none.
GATES OPEN:  G5 for main (FAIL until #933 merges) · G2/G4 for Arkadia One (BLOCKED on the
             same act) · G6 deployed leg (unmeasured) · G7, G8, G9, G10 (open) ·
             CONTRACT-01/02 unratified, so nothing is ACCEPTED.
BLOCKERS:    human merge of #933 (Arkadia), #29 (Farm), #30 (Media); branch protection and
             required checks — a repository-settings act; #926's two red checks remain
             unexplained and are outside every tree measured here.
NEXT PULSE:  once #933 is merged, re-measure the remaining queue heads at their own heads
             (pulse 114 step 2) and execute #936's push-triggered baseline against the
             resulting main — the first runtime observation of the chain pulse 113 wired.
AUTHORITY REQUIRED: the three merges; required-check and ruleset configuration; the
             re-landing decision for superseded heads; any commissioning act.
STATUS:      COMPLETE (bounded move executed and measured) — programme gates remain OPEN.
```

## 7. Limits, stated plainly

* **No merge, no deployment, no data mutation, no credential change, no acceptance.** This
  pulse changes documentation and evidence only.
* **The composition is not a review boundary.** This says #933 + #936 is *sufficient and
  non-regressive*; it does not say it is the right thing to land, and only a human decides.
* **`console-contract`'s 10 residual nodes are a sandbox property**, not a claim that the gate
  is green everywhere. CI installs the TypeScript the suite needs; this sandbox does not.
* **#926's two red checks are not explained by anything measured here.** Pulse 114 left them
  unexplained and this pulse does not close them.
* **A measured composition is not a green `main`.** `main` stays unimportable until a human
  merges #933.
