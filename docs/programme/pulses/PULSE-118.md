# Pulse 118 — the landing path was never measured, and its last red is a correct refusal

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 118
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — directive §F selection, §G gate truth, §H stop conditions
**Directive §J report:** section 7

---

## 1. Pulse-start re-verification (nothing inherited)

Every inherited claim was re-measured against live GitHub. Three were superseded.

| Claim inherited from pulse 117 | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `c49f6e6d` | `git/ref/heads/main` | **unchanged** — `c49f6e6dd1e72d6aa4fa59670efc06942353ed4e` |
| open PRs = 16 (#924, #926–#939) | `pulls?state=open` | **superseded** — **19** open (#924, #926–#941); #940 and #941 are new |
| `main` cannot import | `import api.main` after `pip install -r requirements.txt` | **confirmed**, and now with the exact mechanism (§3.1) |
| canonical runtime unmeasurable | `GET /` and `GET /api/version` | **superseded** — 503 in 0.5 s with a Render body; `/api/version` never returns bytes (§3.4) |
| Media OS `main` green, Farm `main` unchanged | `git/ref/heads/main` | **confirmed** — `93acb10f`, `8c6c6ac` |

`main` is `c49f6e6dd1e72d6aa4fa59670efc06942353ed4e`. The queue has grown by three PRs and
`main` has not moved: every ranked repair is still waiting on a human merge.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security — F-2 dev-mode token verification; anonymous key-write handlers | **No.** Authorization-model change, reserved to the owner. |
| 2 | CONTRACT-01/02 ratification; branch protection / required checks | **No** — owner authority. |
| 3 | Broken pipelines — Arkadia import; Farm `main`; Media migrations | **No.** Repairs exist (#928, #933, Farm #28–#30) and are human-merge-bound. |
| 4 | Missing universal capabilities (`EVENT`, `PERSON`) | **No** — mounted by #933; awaiting merge. |
| 5 | Integration contracts — §E proof | **No.** Read-only legs executed for both products; deployed leg needs deployment authority. |
| 6 | Incomplete product workflows | **No** — #29 / #30 claim them. |
| 7 | **Missing acceptance evidence: the landing path had never been executed or measured as a whole** | **Yes.** Nothing claimed it; every rank above it is both claimed and human-bound. |

Rank 7 was taken because it is the only free rank, and because the queue is the bottleneck: for
twelve pulses every ranked repair has been correct, green on its own branch, and unmerged. An
agent cannot merge, so the highest-value thing an agent can produce is a *correct* landing
decision. It had never been measured — §3 shows the measurement changes the answer.

## 3. What was measured

### 3.1 `main` cannot import, and it is merge loss, not a typo

```
solspire/platform_workspace_router.py, line 1554
  SyntaxError: expected 'except' or 'finally' block
```

`record_event` opens `try:` and the next token is the following route's decorator. The visible
fault is one missing `except`, but the repair in #928 shows what a merge actually discarded: the
`CreateEventBody` model and the `_events()` accessor are **also absent** from `main`, so the file
is a half-applied merge. This is the merge-loss class already recorded in `AGENTS.md`
(`ff80b8c`, "a merge can invent a state present in neither parent").

The break is confined to the router: all eight platform entity modules import cleanly on `main`
(`asset, deliverable, event, person, project, production, resource, task` → OK). The suite cannot
collect anyway, because `tests/test_platform_task_entity.py` and
`tests/test_platform_asset_entity.py` both import the router:

```
ERROR tests/test_platform_task_entity.py
ERROR tests/test_platform_asset_entity.py
Interrupted: 2 errors during collection
```

So on `main`, **100 % of Arkadia One's capability is untestable**. This is why no verified new
work is possible on a branch based on `main` — a fact the queue matrix in §3.3 proves from the
other direction.

### 3.2 The composed landing works

`#933` (`fix/ao-integrity-01-composed-landing`, head `1b04b5a60e66`) is stacked directly on
`main` (`main` is an ancestor; **0** commits behind). On that tree:

| Measurement | Result |
| --- | --- |
| `import api.main` | **OK** |
| published platform routes | **92**; `/events` and `/people` mounted |
| Deliverable 1 acceptance suite | **134 passed** in 19.40 s |
| platform-wide surface (`-k platform/organisation_workspace/workspace`) | **878 passed, 8 skipped, 1 error** |
| the single error | the sovereign-reserved CE-01 `weaver.autonomy` module/package collision |

The 134 acceptance nodes include the capability matrix, so **13 of Deliverable 1's 15 capabilities
are `PRESENT` with an executable assertion, on a tree that runs.**

### 3.3 The queue, measured per head

`#933` is not merely the best candidate — it is the **only** self-sufficient one.

| PR | conclusion counts | failing checks |
| --- | --- | --- |
| **#933** composed landing | **24 success / 1 failure** | `provider-routing` |
| #941 gate hygiene | 12 success / 1 failure | `provider-routing` |
| #928 import repair alone | 17 success / 3 failure | adapter-conformance, router-composition, security-metadata |
| #927 import repair (alt) | 10 success / 5 failure | + boot-syntax, mvp2-validation |
| #929 / #930 / #931 / #932 | 3 / 3 / 3 / 2 failures | superset of #928's three |
| #936 / #940 | 5 failures | boot-syntax, console-contract, posture-currency, stellar-contract, test |

Two facts follow, and neither is a matter of opinion:

1. **#928 alone does not land.** Pulse 117 said so; this is the check-run proof. #933 is the
   composition and it is the one that is green.
2. **Any branch based on broken `main` cannot be green.** #940 is a docs-and-guard change and
   carries five red checks, including `boot-syntax`, because it inherits `main`'s break. This is
   the mechanical deadlock, visible in CI rather than argued in prose.

### 3.4 The canonical runtime is not serving

```
GET /            -> HTTP 503 in 0.537 s, body: <title>Render - Application loading</title>
GET /api/version -> no bytes within 125 s (curl exit 28)
```

Classified: `site reachable` = **no application bytes**; `cause` = **UNKNOWN** (no Render
credential, no deploy authority); **consistent with** a deploy of `main` failing at boot. This is a
stronger reading than pulse 117's `UNKNOWN`, and it still is not a production-parity claim.
Production parity: **NOT CLAIMED.**

### 3.5 The last red is a correct refusal, not a defect

`provider-routing` is the only failing check on #933. The gate derives its baseline from
`BASE_SHA`, i.e. from broken `main`:

```
baseline (main c49f6e6d) : 121 failed, 6136 passed, 190 errors
candidate (#933)         :  19 failed, 7055 passed,   1 error
```

The candidate is dramatically *better* than the baseline, yet the gate refuses it — correctly. A
run with 190 collection errors reports those errors against the **file**, so those nodes never
existed in the baseline's per-node set. When the module is repaired, its nodes appear as
"newly failing": the module's own recovery is scored as the regression that broke it.

**PR #941 already implements exactly this rule** — it adds `uncomparable` for nodes from modules
the baseline could not collect, and returns `INCONCLUSIVE` with the reason *"re-derive the baseline
from a revision that imports"*. `INCONCLUSIVE` exits **2**, so **#941's `provider-routing` check is
still `failure`**, identically to #933's. The PR's title describes its intent accurately and its
effect does not close the check.

This is the finding that matters most, because it is the one an agent is most tempted to fix badly:
making this check green requires treating `INCONCLUSIVE` as a pass, which is weakening a gate to
manufacture green — forbidden by the directive and by the gate's own contract. The deadlock is
real and it is a *bootstrap* problem: the baseline can only be derived from a revision that
imports, and the only such revision is the landing itself.

## 4. Hypotheses this pulse disproved (recorded so they are not re-derived)

Each was a plausible gap; each was measured and found already closed. Recording them is worth
more than the code they would have produced.

| Hypothesis | Measurement | Verdict |
| --- | --- | --- |
| Deliverable 1 item 15 (backward-compatible migrations) is unimplemented | `persistence/durable.py` already carries `_reconcile` / `reconcile_additive_columns`, documented as "close the gap `CREATE TABLE IF NOT EXISTS` leaves", and `tests/test_schema_migrations.py` exists | **already implemented and tested** |
| `GUEST` is declared but not enforced, so a guest could write (a §D.1 item 3 / G3 defect) | on the runnable landing tree, `test_a_member_and_a_guest_read_but_cannot_mutate`, `test_a_guest_reads_the_inventory_but_cannot_change_it` + the deliverable suite → **27 passed** | **already enforced**; not a defect |
| a stdlib undefined-name guard would close the merge-loss class that broke `main` | a prototype AST detector produced **136 findings across 17 files**, almost all artefacts of flat-scope modelling | **abandoned** — a hand-rolled linter is not a bounded move, and a noisy guard is either red on `main` or decoration |

The third is the one worth repeating: the *defect class* is real (a merge can drop a name that no
syntax check sees), but the honest repair is a real linter with a real baseline, which is its own
workstream, not a same-pulse add-on.

## 5. A structural defect in the durable memory

Directive §B requires one canonical register updated every pulse. Every pulse appends a numbered
section to **one** file, and the open queue has already collided:

```
#931 adds §20   and #934 adds §20     <-- collision
#928 adds §33   and #933 adds §33     <-- collision
max number in use across the queue: §40 (#939)
```

The register is therefore structurally conflicted, which is the same class pulse 112 recorded as
"register-numbering-collision". This pulse appends **§41** — above every number in use — and
records the collision instead of repairing it: changing the register's format is an owner
decision, and inventing a second register would breach §B and §H.

## 6. Directives obeyed

No merge, no auto-merge, no deployment, no production mutation, no credential change, no data
migration, no acceptance. No direct push to `main`. No competing branch was created for a repair
another PR carries (§H). `main` was not modified.

## 7. Directive §J report

```
PROGRAMME: Arkadia Ecosystem Integration Programme
PULSE: 118
SANDBOX: fresh session (no inherited state; all three repositories re-read from GitHub)
DELIVERABLE: Arkadia One (Deliverable 1) — §F selection, §G gate truth, §H stop conditions
REPOSITORY: Arkadia-Oversoul-Prism/Arkadia
BASE SHA: c49f6e6dd1e72d6aa4fa59670efc06942353ed4e
FINAL SHA: see the pull request head (branch pulse-118-landing-decision)
BOUNDED MOVE: measure the landing path as a whole — establish which open PR actually
              restores a working main, prove it by running Deliverable 1's acceptance
              suite on that tree, and determine whether the last red check can be
              repaired by an agent
IMPLEMENTATION: no production code changed. docs/programme/pulses/PULSE-118.md;
              docs/programme/evidence/pulse-118/ (6 measurement artifacts);
              register §41
TESTS: 134 passed (foundation acceptance, landing tree); 878 passed / 8 skipped /
       1 known error (platform-wide, landing tree); 27 passed (guest-refusal +
       deliverable suite); 2 collection errors on main (the break)
CI: measured per head — #933 is 24 success / 1 failure; the full matrix is in
       docs/programme/evidence/pulse-118/queue-check-run-matrix.txt
PR: opened as a draft on branch pulse-118-landing-decision, base main, never to main directly
EVIDENCE: docs/programme/evidence/pulse-118/{main-boundary,landing-verification,
       queue-check-run-matrix,canonical-runtime,gate-deadlock,
       register-numbering-collision}.txt
GATES CLOSED: none of G1–G10.
GATES OPEN: G1 PARTIAL, G2 PARTIAL, G3 PARTIAL, G4 PARTIAL (134 acceptance nodes pass on
       the landing tree, but the landing is unmerged so `main` fails G4 outright),
       G5 red on main, G6 deployed leg unmeasured (runtime not serving), G7 OPEN,
       G8 PARTIAL, G9 OPEN, G10 OPEN
BLOCKERS: merge authority (#933 first, then Farm #28, Media #30); the `provider-routing`
       bootstrap deadlock (§3.5) which no agent may resolve by weakening the gate;
       branch protection absent so red checks can merge; CONTRACT-01/02 unratified;
       F-2 dev-mode token verification; canonical runtime not serving (cause UNKNOWN,
       no credential); register append collision (§5)
NEXT PULSE: verify whether the queue moved. If #933 has merged, re-derive the
       provider-routing baseline from the merged tree and confirm the nine operations
       and both new surfaces on `main` before claiming rank-3 closure. If it has not
       moved, do not open another PR: the honest next unit is the linter workstream
       (§4, third row) which must be built with a real baseline, or nothing.
AUTHORITY REQUIRED: merge of #933 (or of the #927→#928→#930→#932 stack in order);
       resolution of the provider-routing bootstrap deadlock; branch protection and
       required checks for main; CONTRACT-01/02 ratification; the F-2 decision;
       any deployment or commissioning act
STATUS: COMPLETE for the bounded move; no gate closed, nothing merged, nothing deployed
```

## 8. Deterministic next-action block

**Current state.** `main` `c49f6e6d` cannot import; on `main`, Arkadia One is 0 % testable and the
canonical runtime serves 503. **#933 is the only PR that restores a working tree** — 24/25 checks
green, 134/134 foundation acceptance, 878 platform-wide passed. Every other candidate is either
incomplete alone (#928: 3 reds) or unable to be green on broken `main` (#940: 5 reds).

**Evidence.** The six artifacts in `docs/programme/evidence/pulse-118/`, and this record.

**Blockers.** (1) Merge authority — #933 is human-only. (2) The `provider-routing`
INCONCLUSIVE deadlock, which is a correct refusal; it cannot be greened without weakening the gate
and must be resolved by an authority decision after the landing, not by a patch. (3) Branch
protection is absent, which is how an unimportable tree reached `main`.

**Authorized action for the next pulse.** Read-only re-measurement. If the queue has moved, verify
integration (post-merge `main` SHA, the nine operations restored, both new surfaces, a re-derived
baseline) before claiming anything. If it has not moved, do **not** open another PR.
