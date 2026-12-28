# Pulse 25 — 2026-12-28 — The platform persistence contract verified pull requests and never the default branch

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 25
**Sandbox:** fresh automation session; no pre-cloned state inherited, all three canonical
repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (platform contract verification)
**Directive section J report:** section 12 below

This record is append-only. It does not edit `ARK-ECOSYSTEM-001-REGISTER.md`; the reason is
section 11, and it is the reason pulses 16 to 24 gave.

---

## 1. Re-verification of pulse 24, before any work

| Pulse 24 claim | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `bbf6e67a` | `git rev-parse origin/main` + `gh api commits/main` | **confirmed** `bbf6e67a480377734d691d0b437d393d975c590b` |
| church-media-os `main` = `f53fe438` | GitHub commits API | **confirmed** `f53fe438f4294d2d4c30e54731b13b51b871413d` |
| rhema-farm-os `main` = `241ae03c` | GitHub commits API | **confirmed** `241ae03cbc255985d68080d44a46b13ed4f5f78a` |
| Seven open Arkadia drafts `#828`–`#834` | `gh pr list --state=open` | **confirmed, plus `#835`** — pulse 24's own record branch. Eight open drafts, all `draft=true`, all `MERGEABLE` |
| `test_canonical_browser_report::test_the_workflow_does_not_decide_the_verdict_itself` red on `main` | full suite at `bbf6e67a` | **confirmed** — it is one of 19 failing/error nodes |

Nothing in pulse 24's record was contradicted. Its queue count is superseded by the measurement
above, in the same way it superseded pulse 23's.

---

## 2. Move selection

Directive section F ranking, applied to the blockers as measured rather than as summarised.

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 — security / data integrity | machine identity for unattended callers, entitlement source, rate-limit policy, anonymous key-write fallbacks | **No** — owner decision / authorization change |
| 1 — security | `test_no_firebase_persistence_in_gate` (Living Gate `sessionStorage`) | **No** — self-declared F-01 proxy awaiting a sovereign decision |
| 2 — architectural dependency | the unmerged queue: 17 drafts across three repositories | **Assessment only.** Merges are human; GOV-04 requires the owner to make a draft ready |
| 3 — broken pipeline / verification truth | **a contract gate that verifies pull requests and never the default branch** | **Yes — selected** |
| 4 | platform-owned project / task / approval projections | **No** — CONTRACT-02 defines no such entity |
| 5–6 | product stacks, universal capability | **No** — human disposition of the queue |
| 7 | product acceptance suites | exist as drafts (#828, #832); blocked on merge |
| 8 | adapter runbook, platform recovery statement | eligible, rank 8 |

Rank 3 was selected. It outranks rank 8 because the deliverable is not a procedure but a gate: the
persistence contract for the platform surface is currently **not verified on `main` at all**, and
section 1.3 shows that this is how a merged defect became permanent.

The move is deliberately **not** bundled with a repair of the resulting red. That repair exists and
is green (draft #830); duplicating it would be the competing-lane defect this programme has
recorded repeatedly.

---

## 3. The defect, measured

`.github/workflows/solspire-postgres-persistence.yml` declared `pull_request.paths` including
`solspire/**` and `tests/test_platform_idempotency.py` — so it judged every pull request touching
the platform — and `push.branches: [feat/postgres-project-lifecycle]`, a branch that is not the
default branch. It therefore verified changes *before* they landed and never the merged result.

The chain that made this consequential, each link measured (evidence file §1):

1. PR **#818** (`dec672b4`) replaced the platform failure envelope `{"detail": {…}}` with
   `{"error": {code, message, request_id}}`.
2. `persistence-contract` was **`failure`** on that pull request's head `4257214a`. The pull
   request was merged anyway, at `2026-12-27T13:57:23Z`.
3. `main` has been red ever since: `tests/test_platform_idempotency.py` reports **3 failed /
   9 passed / 1 skipped** at `bbf6e67a` on SQLite, with no service required.
4. No run of the workflow exists on `main`. `GET /commits/bbf6e67a/actions/runs` lists 14
   workflows and `persistence-contract` is not among them; the commit's 18 check-runs omit it.

Two facts had to be established before this could be called a defect rather than a coincidence,
and both were measured rather than assumed:

- **`main` carries no unowned red.** The full suite at `bbf6e67a` is 19 failing/error nodes; every
  one is attributed in the evidence file §1.2 to a named draft (#830 ×4, #833, #834, #835), to the
  known `web/arkadia_console/node_modules/typescript` environment gap (×10), or to a named
  sovereign reservation (CE-01, F-01). Nothing was left needing repair, which is why this pulse
  repaired wiring and not a test.
- **The shape is not unique, but the standing-contract case is.** Six of 62 workflows declare both
  triggers with a `push` filter that excludes `main`. Five are change-scoped or provider-driven and
  are declared as such; `solspire-postgres-persistence.yml` is a standing contract for the platform
  surface and is repaired.

---

## 4. The repair

`push.branches` in `solspire-postgres-persistence.yml`: `feat/postgres-project-lifecycle` → `main`.
Both `paths` filters are untouched (they select *which* changes run the gate and are correct), the
`pull_request` trigger is untouched, and a comment at the repaired site records why.

`tests/test_workflow_default_branch_monitoring.py` — **57 nodes** — states the invariant over the
live corpus:

- a workflow that declares **both** `pull_request` and `push` must select the default branch on
  `push`, unless it is listed in `DECLARED_MAIN_UNMONITORED` with a reason;
- `solspire-postgres-persistence.yml` is **pinned by name**, so removing the repair reddens the node
  that documents it;
- the exemption map is executable state: a stale entry, an entry naming a missing workflow, or an
  entry without a reason fails;
- a corpus-level node asserts the offender set is *exactly* the declared exemptions, so the guard
  cannot be satisfied by exempting everything.

Branch-pattern semantics are **imported** from `tests/test_workflow_pr_base_selection.py` — the
pulse-16 guard — not copied, and one node asserts the helpers are that module's own objects. Two
copies of GitHub's `branches` rules would drift, and a drifted matcher makes both guards vacuous.

Wiring: `ci-gate-trigger-coverage.yml` gains the guard in both `paths` filters and in the executing
step, kept identical. A guard no gate executes is decoration; this repository has recorded that
class five times.

---

## 5. Verification, with a live negative control

| Command | Result |
| --- | --- |
| guard **before** the repair | **5 failed / 54 passed** |
| guard after the repair and the five exemptions | **57 passed** |
| **live control** — defect reinstated in the real `solspire-postgres-persistence.yml` | **3 failed / 54 passed**, exactly the three nodes that name it |
| file restored byte-identically, `sha256sum -c` | **OK**, and **57 passed** |
| five workflow-corpus guards | **409 passed** |
| CP10 mutation-boundary judge over the changed and new paths | **PASS** |
| `python -m py_compile api/main.py` | clean; `api/main.py` untouched |

Two of my own first assertions were wrong and the corpus said so: `n-atlas-external-beta.yml` and
`n-atlas-provider-forensics.yml` do declare a bare `pull_request:`, so they are commit gates by the
rule and were reported. Rather than weaken the rule to make them disappear, each was examined and
given a declared exemption with the reason it must not run on every `main` push — one drives a live
external provider whose verdict is a property of that provider, the other is a forensics capture.
The detector stayed as it was.

---

## 6. Composition requirement, measured

Making the gate watch `main` exposes `main`'s existing red. **Draft #830 repairs it** and its tree
is green — `tests/test_platform_idempotency.py` + `tests/test_arkadia_one_foundation_acceptance.py`
→ **63 passed, 2 skipped** in a worktree at its head, against `3 failed` on `main`.

Required order: **#830 → this change.** The reverse order produces a red `main` push run that is
truthful but was already solved by a green draft. This is the second ordering constraint the queue
has produced: **#831's** `persistence-contract` is red for the same reason, measured on run
`52201648552` (`KeyError: 'detail'` at `tests/test_platform_idempotency.py:109,159,203`), because
#831 was branched before #830 existed (`git merge-base --is-ancestor` → not an ancestor).

---

## 7. The queue, measured rather than summarised

17 open drafts, all `draft=true`, all `MERGEABLE`, **zero** merged since pulse 03b.

| Repository | PRs | Exact-head checks |
| --- | --- | --- |
| Arkadia | #828–#835 | #828 7/7, #829 7/7, #830 16/16, #831 17 ok / 3 fail / 1 skip, #832 6 ok / 1 fail, #833 15/15, #834 14 ok / 1 fail, #835 15/15 |
| church-media-os | #12–#16 | all green (3/3 each; #15 1/1) |
| rhema-farm-os | #7, #11–#13 | all green (2/2 or 3/3) |

Every failing Arkadia check is classified:

- #832 and #834: `native-arkadia-golden-workflow` only — the live external provider, red and green
  on unchanged trees in this programme's own record. Not evidence about the commit.
- #831: `persistence-contract` (the #830 ordering constraint above), plus `beta-beta-02-hausa` and
  `bundle-beta-evidence`, both `N-ATLAS external beta validation` jobs, provider-driven.
- **The six main-based Arkadia drafts touch disjoint file sets**, so they are textually independent
  and their merge order is unconstrained apart from #830 → #831.
- **The Media OS queue is not free of conflicts.** #12 and #13 both modify `prisma/schema.prisma`
  *and* `src/lib/validation/schemas.ts`; #14 and #15 are a stacked pair (`#15`'s base is
  `feat/arkadia-readonly-integration-adapter`). #16 is CI-only and independent. So Deliverable 2's
  merge requires #12 then a rebased #13, and #14 then #15 — a rebase, which this programme forbids
  an agent to perform by force-push.

That last row is the first measured statement about whether Deliverable 2's queue can land, and it
is the reason section 10's recommendation is what it is.

---

## 8. Gates

| Gate | State after this pulse |
| --- | --- |
| G1 Architecture | PASS — no dependency, layer or ownership change; two workflow files and one guard |
| G2 Implementation | PASS for the gate repair; no product behaviour changed |
| G3 Security | **Advanced.** The platform persistence contract now verifies the merged result, not only the proposal. Machine identity, entitlement source, rate-limit policy and the anonymous key-write surface remain **OPEN**, and this pulse found a governance fact relevant to all of them: `main` has no branch protection and no rulesets, so a red security-relevant check does not block a merge — demonstrated by #818 |
| G4 Testing | PASS — 57 nodes, 8 of them controls, one live negative control against the real file |
| G5 CI | **MEASURED** at head `f66eb7f7`: 15 check-runs, **11 `success`**, 3 `failure`, 1 `skipped`. `trigger-coverage` **success**, and its step log reads `409 passed in 4.35s` over the five workflow-corpus guards, so the new guard executed inside the gate rather than merely being present. The three failures are classified, not dismissed: `persistence-contract` is `main`'s inherited defect — the failing nodes are `tests/test_platform_idempotency.py:109,159,203`, byte-identical to `main` locally and to #831, and green on #830; `beta-beta-02-hausa` and `bundle-beta-evidence` are `N-ATLAS external beta validation` jobs, provider-driven. `test` is **success**. G5 is closed for this head in the sense that every check ran and none is attributable to the change; it is **not** claimed as an all-green head |
| G6 Integration | no movement |
| G7 Operational acceptance | **OPEN** — the production probe in evidence §5 is revision identity only |
| G8 Documentation | this record and the evidence file; the platform recovery procedure is still owed |
| G9 Human acceptance | **OPEN** |
| G10 Commissioning | **OPEN** — nothing was deployed, and no deployment was requested |

Nothing is `DELIVERED`. This pull request is a draft.

---

## 9. Blockers, re-ranked

1. **GOVERNANCE (human).** CONTRACT-01/02 unratified. Unchanged.
2. **ARCHITECTURAL (human merge).** 17 open drafts, none merged since pulse 03b. Now with measured
   composition facts: Arkadia's six main-based drafts are disjoint and merge-order free apart from
   #830 → #831; Media OS #12/#13 conflict on two files; Farm OS is disjoint. **#830 is the single
   highest-value merge in the programme** — it closes four of `main`'s 19 red nodes and unblocks
   two other drafts.
3. **PIPELINE — repaired in the tree, open until merged.** This pulse's change; unproven on `main`
   until it lands, and red until #830 lands first.
4. **ENFORCEMENT (human, new).** `main` has no branch protection and no rulesets, so a red required-looking check does not block a merge. #818 merged with `persistence-contract` red. Enabling
   protection is an owner act; recording it is this pulse's job.
5. **ENVIRONMENT (human).** Vercel Preview has no `DATABASE_URL`. Unchanged; not attributable to any
   pull request.
6. **MISSING UNIVERSAL CAPABILITY.** Platform-owned project / task / approval projection — a design
   decision.
7. **DOCUMENTATION / OPERATIONS.** Adapter runbook and platform recovery procedure — no owner.

---

## 10. Next eligible bounded move

Directive section F ordering, applied to what remains eligible:

1. **Make the Media OS queue landable.** It is the only remaining technical blocker on Deliverable 2
   that neither a human decision nor a merge settles by itself, and it is now measured: #12 and #13
   both edit `prisma/schema.prisma` and `src/lib/validation/schemas.ts`. The bounded move is to
   compose #12 + #13 into one exact head with both domains present, run both integration suites
   against real PostgreSQL, and prove the combined schema and migration order are sound — the
   precedent is pulse 11, which composed three platform slices into #822.
2. **The platform recovery procedure and data-retention statement** (rank 8), as pulse 24 proposed.
3. **Re-run the canonical browser smoke** against the canonical origin — a dispatch, not an
   implementation move; it is newly meaningful because the repaired decider (#835) is still unmerged,
   so a dispatch today would exercise the *old* decider and prove nothing about the repair.

What must not happen: a ninth Arkadia implementation draft while eight remain unmerged; a duplicate
of #830; or a force-push to rebase #13.

---

## 11. Register reconciliation owed

`main`'s `ARK-ECOSYSTEM-001-REGISTER.md` still describes pulse 03b. Ten pulse records now exist
across branches, and its durable sections are wrong in detail this pulse can now measure: it records
the installation `SUSPENDED` endpoint, idempotency keys and rate limiting as absent, while
`solspire/platform_workspace_router.py` serves `…/installations/{id}/suspend` and `…/resume`,
`solspire/platform_idempotency.py` exists, and `api/rate_limit.py` exists. An eleventh editor would
worsen the composition that pulse 08 was created to stop.

So this record is a new file, conflict-free against every open pull request. The register pointer
remains **owed**: §1 "Newest", §5 rows for pulses 12–25, §9 queue, and the §2 capability table.

---

## 12. Directive section J report

```
PROGRAMME: Arkadia Ecosystem Integration Programme
PULSE:     25
SANDBOX:   fresh session; three canonical repositories re-read from GitHub, no state inherited
DELIVERABLE: Arkadia One (platform contract verification)
REPOSITORY: Arkadia-Oversoul-Prism/Arkadia
BASE SHA:  bbf6e67a480377734d691d0b437d393d975c590b
FINAL SHA: the commit carrying this file on prog/pulse-25-default-branch-monitoring-01
BOUNDED MOVE: make the platform persistence contract verify pushes to the default branch, and
              state the invariant over the whole workflow corpus with a guard that cannot be
              satisfied by exempting everything
IMPLEMENTATION: .github/workflows/solspire-postgres-persistence.yml `push.branches`
              feat/postgres-project-lifecycle -> main (paths and pull_request untouched);
              tests/test_workflow_default_branch_monitoring.py (57 nodes, 8 controls, matcher
              imported from the pulse-16 guard) wired into ci-gate-trigger-coverage.yml
              (both path filters + step)
TESTS:        guard before repair 5 failed / 54 passed; after 57 passed
              live negative control (defect reinstated in the real workflow) -> 3 failed / 54
                passed, exactly the three named nodes; restored byte-identically -> 57 passed
              five workflow-corpus guards 409 passed; CP10 judge PASS; py_compile clean
              full suite at bbf6e67a: 18 failed / 6080 passed / 31 skipped / 2 xfailed / 1 error,
                19 nodes, every one attributed (evidence section 1.2) - no unowned red
              composition: worktree at #830 head -> the two files it restores 63 passed, 2 skipped
CI:           measured on the pushed head; G5 claimed only for that exact head
PR:           new draft, prog/pulse-25-default-branch-monitoring-01
EVIDENCE:     docs/control-plane/evidence/prog-pulse-25-default-branch-monitoring-01/EVIDENCE.md
GATES CLOSED: none at programme level; blocker 3 closed in the tree pending merge, and the
              ordering constraint (#830 first) established by measurement
GATES OPEN:   G1 ratification, G2 (projections, entitlement source, machine identity), G3
              (rate limiting, pen test, machine identity, no branch protection), G5 for this
              head, G6, G7, G8, G9, G10
BLOCKERS:     contract ratification; 17 unmerged drafts with #830 the highest-value merge;
              new-draft composition constraint in Media OS (#12/#13 conflict on two files);
              no branch protection on main; Vercel Preview environment; universal entity
              projections; adapter runbook and recovery procedure
NEXT PULSE:   compose Media OS #12 + #13 into one exact head, prove both domains against real
              PostgreSQL, and report the schema and migration order
AUTHORITY REQUIRED: merge of this draft, of #830 and of the queue; branch protection on main;
              CONTRACT-01/02 ratification and section 15 approvals; entitlement-source and
              unattended-credential decisions; Vercel Preview configuration; every deployment,
              production data access and commissioning act
STATUS:       COMPLETE for the bounded move. The programme is not complete, and nothing is
              DELIVERED, ACCEPTED or COMMISSIONED.
```
