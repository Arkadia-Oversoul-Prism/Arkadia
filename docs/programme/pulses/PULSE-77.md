# Pulse 77 — Media OS had no operational acceptance, and the recommended next move was already satisfied

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 77
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Media OS (Deliverable 2) — independent product acceptance
**Directive section J report:** section 9

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Each claim was re-read from GitHub.

| Claim inherited from pulse 76 / the register | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `3716ef77` | `gh api .../commits/main` | **confirmed** — still `3716ef77`, 2026-12-29T15:34:16Z |
| Arkadia open drafts = 29 (`#863`–`#891`) | `gh pr list --state open` | **stale** — **30** open (`#863`–`#892`, pulse 76's own head among them) |
| Media `main` = `df3dd60d`, open `#20`–`#28` | same | **confirmed** — 9 open |
| Farm `main` = `f8e10472`, open `#14`–`#24` | same | **confirmed** — 11 open |
| `main` is green | `commits/3716ef77.../check-runs`, full 40-char SHA | **confirmed** — 19 `success`, 4 `skipped`, **0 failures** |
| Media / Farm `main` red | `commits/<sha>/check-runs` | **confirmed** — Media both jobs `failure`; Farm `validate` + `validate-and-test` `failure` |

The register's own summary is therefore one head behind itself: pulse 76 counted 29 and its own PR makes 30.
Recorded rather than silently corrected.

## 2. The recommended next move was already satisfied — and nobody had checked

Pulse 76's §9 named this move:

> the next eligible move is the same treatment for the **Media OS** queue, whose tip `#28` is green
> but whose composition has never been measured as a whole

That premise is false, and it is checkable in two `git merge-base` calls. Measured in a fresh clone of
`church-media-os`, fetching every open head:

```
#20..#28  main-ancestor = YES   (all nine)
pr20 -> pr21 YES   pr21 -> pr22 YES   pr22 -> pr23 YES   pr23 -> pr24 YES
pr24 -> pr25 YES   pr25 -> pr26 YES   pr26 -> pr27 YES   pr27 -> pr28 YES
```

The Media queue is a **linear stack rooted at `main`**, so `#28`'s tree *is* the composition of all nine
heads, and `#28`'s three check-runs are `success`. There is no composition to measure and no conflict to
resolve; the queue's only blocker is that a human has not merged it.

Farm is **not** the same shape, and the difference is load-bearing:

```
pr14 -> pr15 .. pr19 -> pr20 YES
pr20 -> pr21 NO      pr21 -> pr22 NO      pr22 -> pr23 YES      pr23 -> pr24 YES
```

`#21` and `#22` are siblings off `main`; `#23` is the composition head and `#24` sits on it. `#24` is fully
green (`validate` + `validate-and-test` + Vercel), while `#23`'s `validate` job is red — so on Farm the
composition is real work that already happened at `#23`, and the tip is green.

**This is the second consecutive pulse whose stated next move did not survive re-measurement** (pulse 75
recorded the same class for a failure cause). The lesson is procedural: a "next move" written from prose
rather than from an ancestry query is a guess.

## 3. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security / data integrity | **No** — F-1 (`#852`) and F-1b (`#856`) merged. What remains is F-2 (dev-mode unsigned identity), the entitlement source, machine identity and rate-limit policy: all owner authority plus a credential. |
| 2 | Architectural dependencies | **No** — CONTRACT-01/02 ratification is owner authority. |
| 3 | Broken build pipelines | **No** — both product `main`s are red and their repairs are green **and unmerged**. BLOCKED on human merges (media `#20`, farm `#14`). Arkadia `main` is green. |
| 4 | Missing universal capabilities | **No — occupied.** `/tasks` (`#857`), `/approvals` (`#863`), the entity envelope (`#864`), `/entities`, membership restore and version negotiation (`#881`) are each carried by an open head. A new slice would duplicate one. |
| 5 | Missing integration contracts | **No** — read-only integration is proven (pulses 31, 46); governed **write** operations require read-only *acceptance*, which is human (G9). |
| 6 | Incomplete product workflows | **No** — Media domains 1–13 and Farm domains 1–15 are carried by the product queues. |
| 7 | **Missing acceptance tests** — §I item 2, "Media OS passes its independent product acceptance tests" | **Yes.** See §4. |
| 8 | Documentation / operational readiness | Behind 7. |

Rank 7 was selected, and within it the gap is specific rather than general. Media OS already has 16
integration files proving each domain in isolation, plus a `domain-coverage` acceptance contract that
measures *evidence presence* per domain. **Nothing proved the domains compose.** That is not a restatement
of rank 6: every domain can be individually complete while the product workflow that joins them is broken,
and a per-domain suite structurally cannot observe the join.

## 4. The bounded move

One file, plus this record.

| Change | Path |
| --- | --- |
| 15 nodes: one production lifecycle composed across nine domains, real PostgreSQL, real role contexts | `church-media-os/tests/acceptance/operational-workflow.test.ts` (new) |
| PR | `church-media-os` **#29**, draft, stacked on `#28` |
| This record, the register append, and the captured evidence | `docs/programme/` |

No workflow file was touched. Media's `ci.yml` runs `npm test` → `vitest run`, which selects
`tests/acceptance/**` by construction, so the new suite is executed by an existing gate rather than by a
new one. That is the point: a guard no workflow executes is decoration, and here no wiring was needed.

## 5. What the suite measures

It drives the product's own domain services — not mocks, not HTTP stubs — through:

```
3  project + brief (revised, not overwritten) + deliverable
5  planning task assigned to a named member, completed by that member
6  equipment checkout -> return to custody
7  media asset registered, graded version 2 added, original preserved
8  INGEST -> EDIT -> GRAPHICS -> COLOR -> AUDIO_MIX -> FINISH -> QUALITY_CHECK, then handoff
9  review records; approval bound to the reviewed version, by a second identity
4  editorial entry planned -> scheduled -> published
10 destination registered; delivery recorded against the approved version
3  deliverable delivered by OWNER, accepted by ADMIN; project COMPLETE
13 ordered audit trail naming every composed step
```

Two properties are measured that a per-domain suite cannot:

- **continuity** — the graded cut is version 2; the run signs off version 2; the approval is bound to
  version 2; the distribution record names version 2. One artefact identity crosses five domains.
- **refusal under composition** — `VIEWER` is refused at all twelve composed mutations **and the activity
  count is unchanged afterwards**, so a refusal provably writes nothing; a second institution resolves
  `null` for the project, the calendar entry and the run, sees no distribution records, has an empty audit
  trail, and is refused a mutation on the first institution's project.

Separations of duty are exercised, not worked around: `OWNER` delivers and `ADMIN` accepts, and the
self-acceptance refusal is asserted rather than assumed.

## 6. Tests, controls and CI

| Measurement | Command | Result |
| --- | --- | --- |
| The new file alone | `npx vitest run tests/acceptance/operational-workflow.test.ts` | **15 passed** |
| Full suite without the file | `npx vitest run` | **32 files / 365 passed** |
| Full suite with the file | `npx vitest run` | **33 files / 380 passed** |
| Typecheck | `npx tsc --noEmit` | 0 errors |
| Lint | `npx eslint tests/acceptance/operational-workflow.test.ts` | 0 problems |
| Production build | `npm run build` | `Compiled successfully in 9.6s` |

The `365 → 380` delta is exactly this file's 15 nodes; no other file's count moved. Environment: disposable
`postgres:17` via `sudo docker`, `npm run db:migrate` applied, `TEST_DATABASE_URL` naming
`church_media_os_test` so the repository's own `_test` guard applied. Evidence:
`evidence/pulse-77/{suite,typecheck,lint,build}.txt`.

**Two live negative controls**, planted at their definitions so every call site inherited them, then
restored byte-identically (`sha256sum -c` → OK; `git status` clean apart from the new file).

*Control A — the continuity binding.* `recordDistribution`'s media-version lookup changed from
`id: input.mediaVersionId` to `versionNumber: 1`, so a delivery would record the original cut rather than
the approved one. Result: **1 failed, 14 passed**, and the single red node is exactly
`distributes the exact version that was approved, not merely the asset`. This is the discriminating
control: it proves the continuity claim is measured, not described.

*Control B — the separation-of-duties guard.* The `deliveredById === ctx.user.id` refusal in
`transitionDeliverable` was disabled. Result: the lifecycle helper **cannot complete at all**, so all
twelve composed nodes redden. Coarse, but it establishes the stronger fact — the chain depends on the rule
rather than merely narrating it.

Evidence: `evidence/pulse-77/negative-control-{a,b}.txt`, `source-hashes-before.txt`.

**CI:** read from GitHub after the push, in §10. Not assumed here.

## 7. Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 Architecture | — | unchanged — no contract or boundary changed |
| G2 Implementation | — | unchanged — this pulse adds no capability |
| G3 Security | — | **advanced** — `VIEWER` refusal and tenant isolation are now proven *across* the composed chain, not only per domain |
| G4 Testing | Media had per-domain coverage only | **+15 nodes** proving composition; suite 365 → 380 |
| G5 CI | — | read at the pushed head in §10 |
| G6 Integration | read-only discovery proven | unchanged — no deployed origin contacted |
| G7 Operational acceptance | OPEN | **advanced, not closed** — a real workflow now runs with real role contexts against real PostgreSQL, but the identities are fixtures, not authorised operators |
| G8 Operations | — | unchanged |
| G9 / G10 | OPEN | OPEN — no acceptance, no deployment |

**No programme gate was closed.** A green suite is evidence about a tree.

## 8. What this does not claim

- **`#28` being green does not make Media `main` green.** `main` stays red until a human merges `#20`.
- **The new suite is not a substitute for per-domain tests**, and it does not re-test domain internals.
  It measures the join, which is the thing that was missing.
- **No deployed origin was contacted**; G6's deployed leg is unmeasured.
- **No authorised production identity was used**; G7's human-identity leg is open.
- **No merge, no deployment, no data mutation, no credential change, no acceptance.**

## 9. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**PULSE:** 77
**SANDBOX:** fresh session; three repositories re-read from GitHub before any mutation
**DELIVERABLE:** Media OS (Deliverable 2) — independent product acceptance
**REPOSITORY:** `Arkadia-Oversoul-Prism/church-media-os` (work); `Arkadia-Oversoul-Prism/Arkadia` (record)
**BASE SHA:** Arkadia `3716ef77bebfd3b60b75a3745cc0af6b1e96f634`; Media work branched from `#28` head
`78059e7c76dfaa7c6e65cc2fe0a3d6c2f5e53315`, because a branch off a red `main` cannot produce a trustworthy
verdict
**FINAL SHA:** the media branch head, recorded in PR #29; this record's own head is in its PR
**BOUNDED MOVE:** build and measure the missing Media OS operational acceptance — one production lifecycle
composed across nine domains with real role contexts — and prove it can fail (directive §I item 2).
**IMPLEMENTATION:** `tests/acceptance/operational-workflow.test.ts` (496 lines, 15 nodes); no production
code changed; no workflow file changed because the existing `npm test` gate already selects the file.
**TESTS:** 15 passed (file); 365 → 380 (full suite, delta fully attributed); typecheck 0 errors; lint 0
problems; production build compiles; two live negative controls redden the suite and restore
byte-identically.
**CI:** read at the pushed head in §10.
**PR:** `church-media-os` **#29**, draft, base `fix/mediaos-deterministic-font-build-01` (#28).
**EVIDENCE:** `docs/programme/evidence/pulse-77/`.
**GATES CLOSED:** none.
**GATES OPEN:** G5 read-not-assumed; G6 deployed leg; G7 human-identity leg; G8; G9; G10;
CONTRACT-01/02 unratified.
**BLOCKERS:** §F rank 1 (owner: F-2, entitlement source, machine identity), rank 2 (CONTRACT ratification),
rank 3 (both product `main`s red; repairs green and unmerged), rank 4 (every remaining capability row is
claimed by an open head), rank 5 (governed writes require human acceptance).
**NEXT PULSE:** the symmetric gap is **Farm OS**, which has an e2e harness but no test that composes its
domains into one operational lifecycle; the eligible move is the Farm OS equivalent of this suite. Do not
take it before checking, by ancestry, that no open Farm head already carries it.
**AUTHORITY REQUIRED:** human merges (Arkadia `#863`–`#892`, media `#20`–`#29`, farm `#14`–`#24`);
ratification of CONTRACT-01/02; the F-2 / entitlement-source / machine-identity decisions; any deployment
or commissioning act.
**STATUS:** COMPLETE (the bounded move landed on a draft branch, tested, with live controls). Not merged,
not deployed, not accepted.

## 10. CI at the pushed head (read, not assumed)

Read from `commits/02cea1d225d12fe7a5934b074ba1e67ce18738ca/check-runs` — the **full 40-character SHA**,
because an abbreviated SHA silently returns `total_count: 0` and reads as "no runs" rather than "bad
query". Run `52938277670`.

| Check | Conclusion |
| --- | --- |
| `Vercel Preview Comments` | `completed/success` |
| `Typecheck, lint, tests, build` | `completed/success` |
| `validate` | `completed/success` |

**3/3 `success`.** The job conclusion is not the claim; the step log is. From job
`Typecheck, lint, tests, build`:

```
✓ tests/acceptance/operational-workflow.test.ts (15 tests) 3464ms
 Test Files  33 passed (33)
```

So the 15 nodes executed in CI — the same count and the same file as measured locally, which also
confirms the local `365 → 380` attribution independently. `33 passed (33)` matches the local full-suite
reading exactly.

Evidence: `evidence/pulse-77/ci-at-head.txt`. **G5 is a per-commit reading, not a programme gate**, and a
green head is a precondition for a trustworthy merge rather than an acceptance.

### 10.1 CI on this record's own head

Read at `43bad6302886423b47b8126bb19c6fea51b23416` (full SHA): **6 `success`, 2 `failure`, 1 `skipped`**.

| Check | Conclusion | Attribution |
| --- | --- | --- |
| `Full-history secret scan` | success | — |
| `N-ATLAS provider forensics` | success | — |
| `Root Doc Deployment Host Currency` | success | — |
| `Programme register integrity` | **success** | the gate that judges this record |
| `beta-beta-01-english` | success | — |
| `beta-beta-02-hausa` | failure | live external provider |
| `bundle-beta-evidence` | failure | downstream of the Hausa leg (it asserts both evidence files pass) |
| `native-arkadia-golden-workflow` | skipped | — |

**The two failures are not attributable to this change, and that is measured rather than assumed.**
This branch touches only `docs/programme/**` — a docs-only change cannot alter a live Gradio Space's
Hausa generation. The same workflow is `failure` on sibling head `da5f3737` (pulse 73) and `success` on
`640e6e1d`, `4dc9d09f` and `cea400fd`, so it is **intermittent across sibling heads** rather than caused
by any of them. This is the class §5.2 of this register already records: a property of the live external
provider, not of the tree.

**A second fact worth stating:** this head carries **8** check-runs where `main` `3716ef77` carries
**23**. Most gates here are path-filtered, so a docs-only head is *less* gated than `main` — the same
structural property pulses 61 and 68 recorded. A green `main` is not evidence about a branch, and a
branch's green is not evidence about `main`.
