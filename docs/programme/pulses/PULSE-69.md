# Pulse 69 — the queue composes, it is not green, and nobody had measured either

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 69
**Sandbox:** fresh session; all three repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — programme integration, not a product capability
**Directive section J report:** section 8

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Each claim was re-read from GitHub and re-measured locally.

| Claim inherited from pulse 68 (#884) | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `3716ef77` | `gh api .../commits/main`, `git log -1` | **confirmed** |
| `main` is red on `security-metadata` | reproduced in a detached worktree at `3716ef77` | **confirmed** — `2 failed, 3 passed` |
| `main` is red on `router-composition` | same | **confirmed** — `1 failed, 70 passed` |
| neither gate appears in `main`'s check-runs | `commits/3716ef77/check-runs` | **confirmed** — both workflows are path-filtered to trees the merge did not touch |
| the queue is "two sibling lines" | `baseRefName` + `git merge-base main <head>` per head | **corrected** — it is a **four-head stack** (#863→#866) plus **eighteen independent heads** off `main`; the eighteen contain neither the stack nor each other |
| `#884` repairs both gates | check-runs at `cc8078d3` | **confirmed green** on 14 of 15 checks; the one failure is `native-arkadia-golden-workflow`, the live external provider |

Two corrections to the inherited picture, stated rather than silently applied: the queue is not two
lines but one stack plus eighteen parallel heads, and `#884`'s repairs are **not needed** (§4.2).

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security / data integrity | **No.** Pulse 46's F-1 and F-1b repairs are already merged; no open security finding is unclaimed. |
| 2 | Architectural dependencies | No — CONTRACT-01/02 ratification is owner authority. |
| 3 | **Broken pipelines** — all three `main`s red | **No as a repair.** Every repair already exists on an open head (`#884`); a new one would be a competing branch on the same files. But *why* integration never happens had never been measured. |
| 4 | Missing universal capabilities | **No — occupied.** #857/#855/#860-style rows are claimed by open heads. |
| 5–8 | Integration contracts, product workflows, acceptance, ops docs | Blocked by rank 3 or contended. |

Rank 3 was selected, in its measurement half. The decisive fact is not that the queue is large — it is
that **nobody had ever asked whether the queue composes**, while three consecutive pulses (46, 67, 68)
passed the question back and forth. Pulse 68 recorded explicitly: *"what has never happened is a
measurement of whether the result is green."*

## 3. The bounded move

| Change | Path |
| --- | --- |
| The instrument: an ordered merge-and-measure oracle with a fail-closed append resolver | `scripts/programme_queue_composition.py` (new) |
| Its guards, on real git repositories rather than mocks | `tests/test_programme_queue_composition.py` (new, **14 nodes**) |
| The decision record | `docs/programme/QUEUE-COMPOSITION-01.md` (new) |
| The register entry — inserted at a **mid-file** anchor, because an append is what breaks the queue | `docs/programme/ARK-ECOSYSTEM-001-REGISTER.md` §0.2.1 |
| This record and the captured evidence | `docs/programme/pulses/PULSE-69.md`, `docs/programme/evidence/pulse-69/` |

The instrument's whole design is one distinction: **a clean merge is not a green tree.** Every step is
reported as `CLEAN`, `RESOLVED_APPEND_ONLY` or `UNRESOLVED`, and the test leg is a separate opt-in
measurement that fails the run.

## 4. What the measurement found

### 4.1 One file blocks every combination

Merging all 22 heads sequentially with no help: **18 of 22 conflict**. The conflicted file in every one
of those steps is the register, and for 17 of them it is the only one. All 22 heads append at the same
anchor (`@@ -1228,0 +1229,N @@`), so the programme's durable-memory file is what prevents the
programme's work from integrating.

With the oracle's append-union, **21 of 22 compose**; only `#884` stays unresolved.

### 4.2 The composed tree repairs three nodes and introduces five

| Tree | Full suite | Failing/error nodes |
| --- | --- | --- |
| `main` `3716ef77` | 14 failed, 6451 passed, 33 skipped, 2 xfailed, 1 error | **15** |
| composed `#863`–`#883` | 16 failed, 6666 passed, 34 skipped, 2 xfailed, 1 error | **17** |

By node identity (`evidence/pulse-69/full-suite-node-sets.md`):

- **+3 repaired:** `test_every_composed_operation_keeps_its_adjudicated_boundary`,
  `test_all_composed_operations_have_adjudicated_security_boundaries`,
  `test_no_row_claims_progress_without_an_executable_assertion` — the queue fixes `main`'s red gates
  without `#884`.
- **−5 introduced:** five nodes of `tests/test_programme_register_structure.py`, a file that does not
  exist on `main`.

The five exist because `#880` (pulse 64) adds that guard *and* a 1,186-line register append that
reproduces pulses 47–63's blocks. Measured: on `main` + `#880` alone the guard is **12 passed**; only in
composition does it fail, because each block then exists twice. **The branch that would have to catch
this defect cannot observe it.**

`#884` is therefore stale rather than merely conflicting: it re-pins the inventory at `399` and
restores a recovery assertion, while the composed queue pins **415** operations and already defines
that assertion at `tests/test_arkadia_one_foundation_acceptance.py:329`.

### 4.3 The order is necessary, not sufficient

The stack must land first and in stack order; the eighteen siblings union in any order. Measured by
reversing the sequence: the siblings still union, the four stack heads do not, because each carries a
13-line mid-file insertion as well as its appended block and so is not a pure end-of-file append
(`evidence/pulse-69/reversed-order.md`).

## 5. Tests, controls and CI

| Measurement | Command | Result |
| --- | --- | --- |
| the instrument's guards | `pytest tests/test_programme_queue_composition.py -q` | **14 passed** |
| the real queue, pulse order | `scripts/programme_queue_composition.py --base main --sequence <22 refs> --resolve-append <register>` | **21 composed, 1 unresolved**, exit `2` |
| the gates on the composed tree | `--test` the three red gate files | **95 passed** |
| the full suite, both trees | `pytest tests/ -q -rEf --continue-on-collection-errors` | `main` 14F/6451P; composed 16F/6666P |
| `#880` alone against its own guard | `--sequence refs/pr/880 --test tests/test_programme_register_structure.py` | **12 passed** — the duplication is invisible without its siblings |

**Two negative controls, one of which caught a defect in this pulse's own work.**

1. A conflict on a path outside the allowlist is never resolved, and a failed step restores the tree it
   was given (asserted in the guards).
2. The resolver's **first** design required *both* sides to be pure appends. Running it against the
   real queue returned `UNRESOLVED` for all 18 siblings, because the stack inserts mid-file. The
   soundness condition is one-sided — only the incoming side must be the base plus a tail — and the
   first version was wrong. It is now stated in the code, pinned by
   `test_a_stacked_pulse_that_also_inserts_midfile_still_unions`, and recorded here rather than
   quietly fixed.

## 6. Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 Architecture | queue composition unmodelled | **modelled** — one instrument, one allowlist, one fail-closed rule |
| G2 Implementation | unchanged | unchanged |
| G3 Security | unchanged | unchanged (the instrument holds no credential and mutates nothing) |
| G4 Testing | no composition test existed anywhere | **+14 nodes**, plus 2 real-tree full-suite measurements |
| G5 CI | — | **UNKNOWN** at this head until its checks are read |
| G6 Integration | read-only discovery per product | **unchanged** — the product queues were not composed |
| G7–G10 | OPEN | **OPEN** |

**No programme gate was closed.** Measuring why the programme cannot integrate is not integrating it.

## 7. What this does not claim

- **No merge, no deployment, no production data, no credential change, no acceptance.** The
  composition ran in `/tmp` in a detached worktree and was removed.
- **The composed tree is red, and this pulse says so.** Five nodes are introduced by the composition;
  that is the finding, not a repair.
- **The product repositories were not composed.** `church-media-os` (6 heads) and `rhema-farm-os`
  (10 heads) are queues of the same shape; measuring them is a separate bounded move.
- **Which line supersedes which is the owner's decision**, and every merge remains human-only.
- **The durable fix is not here.** Append-only per-pulse register entries would remove the whole
  conflict class; that changes what the register is and needs its own bounded move.

## 8. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
**PULSE:** 69
**SANDBOX:** fresh session; three repositories re-read from GitHub before any mutation
**DELIVERABLE:** Arkadia One (Deliverable 1) — programme integration evidence
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `3716ef77bebfd3b60b75a3745cc0af6b1e96f634`
**FINAL SHA:** this branch's head (recorded in the PR; a document cannot contain its own hash)
**BOUNDED MOVE:** build the instrument that answers "does the queue compose, and is the composed tree
green?", then run it on the 22-head Arkadia queue and record the measured merge order.
**IMPLEMENTATION:** `scripts/programme_queue_composition.py` (ordered merge, per-step outcome,
fail-closed append resolver, optional test leg, JSON/markdown artifacts) and
`tests/test_programme_queue_composition.py` (14 nodes over real git repositories).
**TESTS:** 14 passed (instrument); 95 passed (three gates on the composed tree); full suite on both
trees with the node set attributed by identity.
**CI:** not yet read at this head; the PR carries the measured local evidence and the exact commands.
**PR:** this branch's draft PR.
**EVIDENCE:** `docs/programme/evidence/pulse-69/` (`composition.json`, `composition.md`,
`reversed-order.json`/`.md`, `register-duplication.md`, `full-suite-node-sets.md`, both suite logs, both
node lists) and `docs/programme/QUEUE-COMPOSITION-01.md`.
**GATES CLOSED:** none.
**GATES OPEN:** G5 (this head's CI), G6's deployed leg, G7, G8, G9, G10; and the five register-structure
nodes the composition introduces.
**BLOCKERS:** (a) `#880`'s register duplication must be removed before the composed queue is green —
owner-decided, on `#880`'s own head; (b) `#884` is subsumed and needs closing or re-cutting; (c) every
merge is human-only under GOV-03/GOV-04; (d) CONTRACT-01/02 ratification, deployed-origin integration
and G7 identities remain owner/provider boundaries.
**NEXT PULSE:** remove the duplication `#880` carries in the register so the composed queue is green,
gated by `tests/test_programme_register_structure.py` and re-measured with this instrument; then apply
the instrument to the two product queues.
**AUTHORITY REQUIRED:** merge execution and the choice of which line supersedes; whether `#884` is
closed as subsumed; whether the register becomes append-only per pulse.
**STATUS:** COMPLETE — the move was executed and measured; it closes no gate and the tree it measures
is red.
