# Pulse 84 — the architecture contract was executed for 53 of 920 Python files

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 84
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — G1 architecture / G5 CI execution surface
**Directive section J report:** §9
**Depends on:** PR **#899** (pulse 83). This branch is stacked on its head `364888bc` because the
defect it repairs lives in pulse 82's evidence artifact, which is not on `main`. Nothing here is
mergeable before #898 and #899.

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Each claim was re-read from GitHub.

| Claim inherited from the register (§12.83, pulse 83) | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `3716ef77` | `git rev-parse HEAD`, `git ls-remote origin main` | **confirmed**, unchanged |
| Arkadia open drafts = **36** (#863–#898) | `gh pr list --state open --limit 200` | **37** (#863–**#899**) — #899 is pulse 83's own PR, still open |
| `main` is green | `commits/3716ef77bebf…/check-runs` (full 40-char SHA) | **confirmed** — 20 `success`, 5 `skipped`, **0 failure** |
| Media OS `main` = `df3dd60d`, red | `git ls-remote`, `commits/<sha>/check-runs` | **confirmed** — `Typecheck, lint, tests, build` failure, `validate` failure |
| Farm OS `main` = `f8e10472`, red | same | **confirmed** — `validate` failure, `validate-and-test` failure |
| #898's evidence artifact violates ADR-015 | `pytest tests/architecture` on `364888bc` | **confirmed** — 1 failed, 10 passed, node `test_no_layer_inversions` |

**Measurement trap recorded, because it produced a wrong number in this pulse's first pass.**
`gh pr list` defaults to **30** results. `gh pr list --state open --json number --jq 'length'` returned
**30** and looked like a plausible queue depth; with `--limit 200` the true count is **37**. A count
taken without an explicit limit is a *page size*, not a queue. Every queue number below was measured
with `--limit 200`.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security / data integrity | **No — closed.** F-1 / F-1b merged (#852, #856); re-read as `merged: true` by pulse 83 and not contradicted here. |
| 2 | Architectural dependencies | **Partly.** CONTRACT-01/02 ratification is owner authority. But a *concrete* architectural defect is eligible and unclaimed: a Layer-5 → Layer-2 violation is queued for merge in #898, and the gate that would catch it does not select it. |
| 3 | Broken build / migration pipelines | **No — BLOCKED.** Both product `main`s are red and both repairs (#20, #14) are green but unmerged → human merge. Arkadia's half was taken by pulses 82 and 83. |
| 4 | Missing universal capabilities | No — every open technical row is claimed by an open head (#863–#899). |
| 5–8 | Integration proofs, product workflows, acceptance, ops docs | Blocked by rank 3 or contended. |

Rank 2 was selected, in the architectural-contract half. Pulse 83 named this defect and handed it
forward explicitly: *"the minimal remedy, for whoever holds #898, is to store the probe as
`legacy-db-probe.py.txt` … The consequence is stated plainly: **merging #898 turns `main`'s
architecture suite red**."* A defect that is queued for merge and judged by no gate is a rank-2
blocker with a satisfied dependency, which is exactly what §F asks for.

**No open head touches** `.github/workflows/architecture-budget.yml` or
`tests/test_architecture_budget_ci_wiring.py` — measured by querying `pulls/{n}/files` for the open
Arkadia drafts. #898/#899 touch `persistence/`, `solspire/`, `scripts/` and `docs/programme/`, and the
probe file is this branch's own base content.

## 3. The bounded move

One property — **a change to any tracked `.py` file executes the architecture fitness suite** —
plus the repair of the one violation already queued behind it, plus the guard that keeps the
property true.

| Change | Path |
| --- | --- |
| The gate selects the corpus it judges | `.github/workflows/architecture-budget.yml` |
| The corpus invariant and its four controls | `tests/test_architecture_budget_ci_wiring.py` |
| The queued violation, renamed so it leaves the import graph | `docs/programme/evidence/pulse-82/legacy-db-probe.py` → `.py.txt` |
| This record, the register append, the captured evidence | `docs/programme/` |

### 3.1 The defect, measured

`tests/architecture/LAYER_MAP.py` assigns a layer to **eleven** trees, not one:

```
solspire 2, lab 2, kernel 2, knowledge 3, providers 3, web 0, app 0, persistence 4,
docs 5, .agents 5, api 1
```

`architecture-budget.yml` selected `api/**`, `tests/architecture/**`, itself and its own wiring
guard. Measured against the live tracked corpus:

| Tree | tracked `.py` | selected | unselected | layer-mapped and unselected |
| --- | --- | --- | --- | --- |
| `main` `3716ef77` | 920 | **53** | 867 | **187** |
| stack tip `364888bc` | 926 | **53** | 873 | **189** |

Breakdown at `main`, by layer-mapped tree left unjudged: `solspire` 65, `lab` 60, `kernel` 23,
`knowledge` 19, `providers` 8, `web` 5, `docs` 3, `app` 2, `persistence` 2.

So **187 of the 920 files the architecture suite is written to judge could invert an import
direction with the suite executed nowhere**, and one of them did:
`docs/programme/evidence/pulse-82/legacy-db-probe.py` (layer 5) imports
`solspire.organisation_workspace_manager` (layer 2). `provider-routing.yml` also executes the suite
and also does not select `docs/**`. Neither gate ran on #898, which touched no path either one
selects.

### 3.2 The repair

**The gate.** The `pull_request` and `push` `paths` filters gain `**/*.py` and `*.py`. Both halves are
load-bearing: a leading `**/` crosses directories but still requires a separator, so `**/*.py` alone
leaves the two root modules (`conftest.py`, `github_corpus.py`) unselected — measured, and asserted
with a negative control. With both, the filter selects **925 of 925** tracked `.py` files on this
branch.

**The artifact.** The probe is renamed to `legacy-db-probe.py.txt`. It stays **byte-identical**
(`sha256 7fb42b29…` before and after) and stays runnable (`python - < file` reproduces pulse 82's
recorded result: the column added in place, the original row preserved). Renaming is the right shape
because the file is *evidence*, not product code: it was written to be read and re-run once, and it
belongs to the constitution layer that the layer map forbids importing from layer 2. Registering it
in `REGISTERED_ARCHITECTURAL_DEBT` would have been wrong — the freeze rule says fix the import rather
than register it, and a `.txt` extension *is* the fix for an evidence artifact whose whole purpose is
to be a one-shot probe.

**The guard.** `tests/test_architecture_budget_ci_wiring.py` gains a fifth invariant, stated over
**every** workflow that effectively executes the suite, with the corpus derived from
`git ls-files -- '*.py'` at test time rather than restated:

5. a workflow that executes the suite must be selected by a change to **any** tracked `.py` file,
   must be dispatchable, and its executing step must be able to fail.

## 4. What the measurement found

| Measurement | Command | Result |
| --- | --- | --- |
| Corpus coverage, before | `derivation.txt` | 53 / 920 selected at `main`; 187 layer-mapped unjudged |
| Corpus coverage, after | same | **925 / 925** selected |
| Control: `**/*.py` alone | same | 923 / 925 — exactly `conftest.py`, `github_corpus.py` |
| Architecture suite at `main` | `pytest tests/architecture -q` | **11 passed** |
| Architecture suite at base `364888bc` | same | **1 failed, 10 passed** |
| Architecture suite on this branch | same | **11 passed** |
| Wiring guard | `pytest tests/test_architecture_budget_ci_wiring.py -q` | **16 passed** (was 11) |
| Architecture + workflow scanners | six suites, `-q -rEf` | **524 passed** |
| CP10 mutation boundary | `scripts/cp10_mutation_boundary_policy.py --judge` | **PASS**, no allowlist edit |
| Full-suite regression, node identity | see §5 | see §5 |

### 4.1 Full-suite regression, attributed by node identity

Both trees, same sandbox, same dependencies, against **this branch's own parent** `364888bc`:

| Tree | Result | Failing/error nodes |
| --- | --- | --- |
| base `364888bc` | 19 failed, **6512** passed, 35 skipped, 1 error, 454.3 s | **20**, `sha256 559f3fa3…` |
| this branch | 18 failed, **6519** passed, 34 skipped, 1 error, 451.0 s | **19**, `sha256 ab23ce64…` |

`comm -3` is exactly one line, on the base side:
`tests/architecture/test_layer_boundaries.py::test_no_layer_inversions` — the node this pulse
repairs. **Zero nodes fail on the branch that pass on the base.** The `+7 passed` decomposes as
`+5` new nodes (11 → 16, `--collect-only` on both trees) `+1` recovered node `+1` node that skipped
on the base run, which is attribution by measurement rather than by count.

### 4.2 Live negative controls

Detail in `evidence/pulse-84/negative-controls.txt`. Each edits the **real** file, runs the **real**
suite, and restores byte-identically.

* **Control 1** — narrow the real gate back to the pre-repair filter: **1 failed, 15 passed**, the
  corpus assertion. Restored, **16 passed**.
* **Control 2** — drop only `*.py`: **1 failed**, and the report names *exactly* the two root
  modules. This is the control that proves `**/*.py` alone is not a substitute.
* **Control 3** — copy the artifact back to a `.py` name: `tests/architecture` returns **1 failed,
  10 passed** with the ADR-015 message. So the repair removes the violation without disarming the
  assertion.
* **Control 4** — run the artifact from its `.txt`: it reproduces pulse 82's recorded result, so the
  evidence is preserved rather than deleted.

## 5. Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 Architecture | a Layer-5 → Layer-2 violation queued for merge, judged by no gate | **repaired, and the corpus that can produce one is now judged** |
| G2 Implementation | — | unchanged (no product capability touched) |
| G3 Security | — | unchanged |
| G4 Testing | 11 wiring nodes | **+5 nodes**, each with a control |
| G5 CI | the architecture suite executed for 53 of 920 files | **a gate exists that selects 925 of 925 and can fail**; CI status at this head is read in the PR, not asserted here |
| G6 Integration | unchanged | unchanged — no product or deployed service contacted |
| G7 / G8 / G9 / G10 | OPEN | **OPEN** |

**No programme gate was closed.** G5's execution surface widened and G1's queued regression is
repaired; neither is acceptance.

## 6. What this does not claim

- **The gate is not proven by CI yet.** Its wiring is proven by a live negative control on the real
  file and by the guard's own nodes; the check-runs at this head are read in the PR, and a local pass
  is not a CI pass.
- **`provider-routing.yml` was deliberately not widened.** It also runs the full suite, which carries
  pre-existing `main` debt, so widening its filter would redden every Python pull request for debt it
  did not introduce. The narrow architecture gate is the right home, and it runs the suite in ~2 s
  with no application dependency.
- **This does not make `main` green after #898 merges by itself** — it makes the *branch* green and
  the *gate* able to see a recurrence. #898 and #899 still have to be merged by a human, in that
  order, and this branch after them.
- **A `.txt` rename is a convention, not an enforcement.** Nothing stops a future pulse from adding
  a `.py` evidence probe again; the point is that the architecture gate now selects it and reddens.
- **No merge, no deployment, no data mutation, no credential change, no acceptance.**

## 7. Queue state at the end of this pulse (measured, `--limit 200`)

| Repository | `main` | Open drafts | Note |
| --- | --- | --- | --- |
| Arkadia | `3716ef77` | **37** (#863–#899) + this branch | `main` green; #899 is this branch's base |
| church-media-os | `df3dd60d` | **10** (#20–#29) | `main` red; #20 green, unmerged |
| rhema-farm-os | `f8e10472` | **14** (#14–#27) | `main` red; #14 green, unmerged |

**The queue is the programme's binding risk, and this pulse does not reduce it.** Thirty-seven Arkadia
drafts now form a merge chain, and `main` has not moved since 2026-12-29T15:34Z. Every pulse since 46
has stacked on the previous one, so the programme's durable memory and its product capability are
both held in unmerged branches. §F does not rank "drain the queue" as a blocker because it is not a
defect in a tree; it is the consequence of merge being human-only (GOV-03/GOV-04). It is recorded
here as the first item for the owner, not as work an agent may perform.

## 8. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
**PULSE:** 84
**SANDBOX:** fresh session; three repositories re-read before any mutation
**DELIVERABLE:** Arkadia One (Deliverable 1)
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `364888bca891bf1a908e71e32d1b3e5ae357ebca` (PR #899 head; `main` is `3716ef77`)
**FINAL SHA:** this branch's head (recorded in the PR; a document cannot contain its own hash)
**BOUNDED MOVE:** make a change to any tracked `.py` file execute the architecture fitness suite, and
repair the Layer-5 → Layer-2 violation that was queued for merge behind a gate that never selected it.
**IMPLEMENTATION:** `architecture-budget.yml` paths filters gain `**/*.py` + `*.py`; a fifth invariant
plus four controls in `tests/test_architecture_budget_ci_wiring.py`; the pulse-82 evidence probe
renamed to `legacy-db-probe.py.txt` with content byte-identical.
**TESTS:** architecture 11/11 (was 1F/10P on the base); wiring guard 16 passed (was 11); combined
architecture + workflow scanners 524 passed; CP10 PASS; four live negative controls.
**CI:** UNKNOWN at this head until its check-runs are read; the gate selects the whole corpus and
selects itself.
**PR:** draft, stacked on `#899`, base `prog/pulse-83-schema-currency-report`.
**EVIDENCE:** `docs/programme/evidence/pulse-84/` (`derivation.txt`, `negative-controls.txt`,
`test-runs.txt`, `regression.txt`).
**GATES CLOSED:** none.
**GATES OPEN:** G5 widened its execution surface; G1's queued regression repaired; G6's deployed leg,
G7, G9, G10 open; CONTRACT-01/02 unratified.
**BLOCKERS:** rank 3 product half (Media `main` red, #20 unmerged; Farm `main` red, #14 unmerged) —
human merge; rank 2 contract ratification; the 37-deep Arkadia merge chain — human merge.
**NEXT PULSE:** the same class this pulse repaired one layer up, at the *whole-suite* surface.
Measured on this tree (`evidence/pulse-84/derivation.txt` records the corpus half): exactly **two**
workflows contain a whole-suite `pytest tests/` step — `provider-routing.yml` and `sg-02-fe-2-v.yml` —
and **neither selects `solspire/**`**, while **ten** workflows select `solspire/**` and none of them
runs the full suite. `sg-02-fe-2-v.yml`'s whole-suite step is additionally `continue-on-error: true`.
So a change to the 65 layer-mapped `solspire` modules runs the full suite nowhere. That is the larger
half of the same defect and is the recommended bounded move.
**AUTHORITY REQUIRED:** merge of #898 → #899 → this branch; ratification of CONTRACT-01/02.
**STATUS:** COMPLETE for the bounded move; no gate closed.
