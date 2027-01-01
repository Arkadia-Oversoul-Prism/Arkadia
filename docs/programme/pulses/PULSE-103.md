# Pulse 103 — Nine Media OS pull requests were merged, and `main` received none of them

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 103
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Media OS (Deliverable 2) — incomplete product workflows (directive §F rank 6, with the
integration failure of nine merged PRs as its cause)
**Repository:** `Arkadia-Oversoul-Prism/church-media-os`

---

## 0. This pulse is 103, not 102 — and that is a recorded collision

This session began at **17:06Z** on 2027-01-01. A **concurrent sandbox had already claimed pulse 102**
at **16:26Z**, appending `## 23. Current authoritative state — measured by pulse 102` to the register
on `Arkadia-Oversoul-Prism/Arkadia` branch `feat/platform-universal-entity-composition-01` (PR #918,
open). Its section is about the universal-entity composition and does not describe this work.

Two sandboxes therefore ran overlapping pulses, which directive §C forbids. It was not visible from
this session when the work started — the register on `main` said pulse 96 — and it was found by reading
the **open branches'** register copies, not `main`'s. The later claim is renumbered rather than the
earlier one: **renumbering another pulse's record would rewrite a measurement this pulse did not take.**

Recorded so that a future pulse does not read "pulse 102" in this repository's history and conclude the
Arkadia entity work and the Media OS composition were the same pulse. They were not.

---

## 1. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security — F-2 (dev-mode JWT signature verification) | **No.** Changing when authentication is enforced is an authorization-model change, reserved to the owner. F-1 and F-1b are closed. |
| 2 | Architectural — CONTRACT-01/02 ratification | No — owner authority. |
| 3 | Broken pipelines — Arkadia `main` | **No.** Green at `08898620`: every check-run `success`/`skipped`. |
| 3 | Broken pipelines — Farm OS `main` | **No.** Red at `8c6c6ac`, but unclaimed no longer: PR #28 is open and **now green** in CI (`validate`, `validate-and-test` both `success`). Awaiting a human merge. |
| 3 | Broken pipelines — Media OS `main` | Green (`validate`, `Typecheck, lint, tests, build` both `success`) — **and incomplete**: see §3. |
| 4 | Missing universal capabilities | **No.** `ASSET`/`RESOURCE`/`PRODUCTION` (#915), `PERSON` (#916), `EVENT` (#917) and the four-way composition (#918) are open drafts. `ASSET`/`RESOURCE` are being bound in an existing lane. |
| 6 | **Incomplete product workflows — six required Media OS domains recorded as merged and absent from the default branch** | **Yes.** Media OS has **zero** open PRs, so nothing claims it. |

Ranks 1–5 were all either reserved, green, or claimed by an open head. Rank 6 was selected in the one
repository where it was actually free.

## 2. Pulse-start re-verification (nothing inherited)

| Claim inherited from pulse 96 | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `b2ad91ef`, 4 red checks | `git/ref/heads/main` + `check-runs` | **superseded** — `08898620`, and it is **green** |
| Arkadia drafts = 3 (#909–#911) | `pulls?state=open` | **superseded** — **5** (#914–#918, pulses 98–101 + a composition head) |
| Farm OS `main` = `8c6c6ac`, both checks red | `check-runs` | unchanged — still red, and #28 is still open, but **#28's own CI is now green** (pulse 96 recorded G5 as UNKNOWN; it is now measured `success`) |
| Media OS `main` = `93acb10f`, 0 open PRs, green | `git/ref/heads/main` + `check-runs` + `pulls?state=open` | unchanged — and that is exactly the misleading part |

## 3. The bounded move

Media OS's `main` is green and its queue is empty, which reads like a finished product. It is not:
**nine merged pull requests are not on `main`.**

`#21`–`#29` were merged between `06:17:47Z` and `06:20:03Z` on 2027-01-01, each naming the **previous
PR's head branch** as its base, so the chain merged into itself and terminated on
`fix/mediaos-deterministic-font-build-01`. `main` remained on `93acb10f` — the `#20` merge, seventeen
seconds *before* the chain started.

Six of the thirteen required directive D.2 domains are in that chain: **3** (projects and briefs),
**8** (post-production), **10** (distribution transport), **11** (report series), **12** (operational
finance and costing), **13** (auditability and data protection) — plus the executable thirteen-domain
coverage contract, the operational-workflow acceptance suite, the deterministic font build, and five
forward migrations.

`grep -rniE "\b(budget|cost|finance|expense|invoice)\b" src` on `main` returns **10** lines, all of
them `Equipment.cost` and report labels: domain 12 does not exist on the default branch.

### 3.1 The composition is lossless by construction

Squash merges destroy ancestry, so a naive `git merge` conflicted on `prisma/schema.prisma` and
`src/lib/validation/schemas.ts` even though both sides agree on `#20` — `main` carries it as the squash
`93acb10f`, the chain carries it as `#20`'s own head `c7b34c5`.

Two measurements settle the resolution, and neither is a design argument:

```
git diff --stat origin/main c7b34c5                      -> empty   (main's tree IS #20's head tree)
git merge-base --is-ancestor c7b34c5 02cea1d             -> exit 0  (#20's content is inside the tip)
```

Therefore every path in `main` is already inside the chain tip, and every conflict resolves to the
**stack** side. The result is verified, not trusted:

```
git diff --stat 02cea1d                                  -> empty   (composed tree IS the tip tree)
```

**A merge cannot have invented a state present in neither parent here**, because the composed tree is
byte-identical to one parent's tree and that parent contains the other's entire content.

## 4. Verification (executed, not asserted)

Full `ci.yml` chain reproduced in this sandbox against a disposable `postgres:17`, with CI's own
environment variables (including `DATABASE_URL` naming `church_media_os_test`, which the repository's
own `src/lib/db/safety.ts` guard accepts; the sandbox-injected unrelated URL is refused by that guard,
which is correct).

| Step | Result |
| --- | --- |
| `npm ci` | ok |
| `npm run db:generate` | exit 0 |
| `npm run typecheck` | **exit 0**, 0 errors |
| `npm run lint` | **exit 0** |
| `npm run db:migrate` on a **clean** database | **exit 0** — the five new migrations apply in order |
| `npm test` | **380 passed / 380**, 33 files |
| `npm run build` | **Compiled successfully**, new `/finance`, `/data-protection`, `/projects`, `/post-production` routes |

A clean database plus `db:migrate` also exercises migration correctness from empty (D.1 item 15), not
merely as an amendment to an existing schema.

## 5. The finding this pulse records and does not repair

**A squash merge is not a CI subject.** The chain tip `02cea1d2` was fully green (`Typecheck, lint,
tests, build` **success**, `validate` **success**), but the squash commit `8a5e68c` that the chain
terminated on carries **only** `Vercel Preview Comments`:

- `ci.yml` pushes only on `main`, and a squash commit is not a pull-request head, so **no CI ran on it**;
- `validate.yml` likewise reported nothing.

So nine PRs each green in CI produced a merged commit whose tree was **never verified by CI**. The
branch this pulse pushes is what creates the missing CI subject, and G5 is read from *its* result, not
from the constituent PRs.

**Also recorded:** Media OS's `main` CI being green says only that the tree it does contain is healthy.
A green default branch and an empty queue are not evidence that merged work is present.

## 6. What this does not do

- **No merge, no deployment, no data mutation, no credential change, no acceptance.**
- **No product code was written.** Every line in this PR was already merged on `#21`–`#29`; the PR is
  a composition, and it is byte-identical to a tree that already exists.
- **CONTRACT-01/02 remain unratified**, so nothing is `ACCEPTED`; G6's deployed leg, G7, G8, G9 and G10
  remain open.

## 7. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**PULSE:** 103
**SANDBOX:** fresh session; `main`, the open queues and CI re-read from GitHub before any mutation
**DELIVERABLE:** Media OS (Deliverable 2)
**REPOSITORY:** `Arkadia-Oversoul-Prism/church-media-os`
**BASE SHA:** `93acb10fec9466e01aef5335882129c1b4e31717`
**FINAL SHA:** `3c55ab60825c754172f63045b1aae2c0f1a2b195` (branch `compose/mediaos-stranded-domains-01`)
**BOUNDED MOVE:** integrate the nine merged-but-stranded PRs (#21–#29) into Media OS `main` and prove
the composed tree executes.
**IMPLEMENTATION:** merge of `02cea1d2` (`#21`–`#29`) into `main`; 43 new files, +10,898/−128 across 58
paths; five forward migrations; two conflicts resolved to the stack side and proved lossless.
**TESTS:** typecheck 0 errors; lint clean; `db:migrate` on a clean database; **380/380** tests across 33
files; production build compiled.
**CI:** read after the push; recorded in PR #30. G5 is **UNKNOWN** until then, not claimed.
**PR:** `Arkadia-Oversoul-Prism/church-media-os#30` — **draft**, base `main`.
**EVIDENCE:** `docs/programme/evidence/pulse-103/` (`derivation.txt`, `new-files-on-main.txt`,
`main-absence.txt`, `verification.txt`).
**GATES CLOSED:** none (G2 evidence strengthened; nothing merges).
**GATES OPEN:** G5 (this head), G6 deployed leg, G7, G8, G9, G10; CONTRACT-01/02 unratified.
**BLOCKERS:** human merge of Media OS #30; human merges of Arkadia #914–#918; human merge of Farm OS
#28; Farm OS `#25`–`#27` still merged onto non-`main` bases; `PERSON`/`EVENT` binding sits in drafts;
deployment authority for G6/G10.
**NEXT PULSE:** compose the **Farm OS** stranded set (`#25`, `#26`, `#27`) onto `main` — the same
class, three domains (canine operations, reporting/forecasting, data protection), measured not assumed.
**AUTHORITY REQUIRED:** merge of Media OS #30 (human-only under GOV-03/GOV-04); merges of the Arkadia
and Farm queues; CONTRACT-01/02 ratification; deployment authority.
**STATUS:** COMPLETE for the bounded move; no gate closed, nothing merged, nothing deployed.
