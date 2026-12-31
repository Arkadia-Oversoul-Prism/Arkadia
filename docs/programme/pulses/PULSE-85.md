# Pulse 85 — seven source trees had tests, and no gate that selects them executed one

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 85
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — G5 CI execution surface / G1 architecture
**Directive section J report:** §8
**Base:** `main` `3716ef77bebfd3b60b75a3745cc0af6b1e96f634`. Based on `main`, **not** on the
`#898 → #899 → #900` stack, so this PR merges independently of that chain.

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Each claim was re-read from GitHub.

| Claim inherited from pulse 84 / the register | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `3716ef77` | `git rev-parse HEAD`, `origin/main` | **confirmed**, unchanged |
| Arkadia open drafts = **37** (#863–#899) | `gh pr list --state open --limit 200` | **stale** — **30** (#871–**#900**); #863–#870 are no longer open |
| `main` is green at `3716ef77` | pulse 84's own measurement | **not re-measured this pulse**; nothing here depends on it, and the claim is left as pulse 84's rather than inherited as mine |
| Media OS `main` = `df3dd60d`, red | `gh api .../commits/main` | **confirmed**; 10 open drafts (#20–#29), all `mergeable: true` |
| Farm OS `main` = `f8e10472`, red | same | **confirmed**; 14 open drafts (#14–#27), all `mergeable: true` |
| #20 / #14 are green but unmerged | `pulls/{n}` mergeability | **confirmed** — both `mergeable: true`, so the human merge is available and is not blocked by a conflict |
| Pulse 84's next-move claim: "exactly two workflows contain a whole-suite `pytest tests/` step, and neither selects `solspire/**`" | tokenised every `run:` block in all 54 `pull_request` workflows | **confirmed in form, corrected in framing** — see §2 |

**Correction to pulse 84's framing, stated rather than silently applied.** The narrow claim is true:
`provider-routing.yml` and `sg-02-fe-2-v.yml` are the only two workflows with a whole-suite
`pytest tests/` invocation. But "a change to `solspire/**` runs the full suite nowhere" understates
the defect and mis-names the remedy. `solspire/**` **is** judged — four gates
(`solspire-project-execution.yml`, `solspire-route-composition.yml`,
`solspire-postgres-persistence.yml`, `weaver-mvp2-validation.yml`) select it and run 100 of its
importing test files in steps that can fail. The trees that were genuinely unjudged are different
ones, and pulse 84 did not measure them.

## 2. The defect, measured

The property that matters is not "is the whole suite run somewhere" but:

> for every top-level source tree `T` that has tracked tests importing it, there is a workflow that
> a change to `T/**` **selects**, and that executes one of those tests in a step that **can fail**.

`tests/test_gate_filter_selection.py` states this for test files a step names explicitly and
deliberately excludes directory arguments; its docstring hands that half to
`tests/test_ci_gate_trigger_coverage.py`, which asserts only self-selection, filter symmetry and
architecture-suite selection. So the directory half was judged by nothing — and it was wrong.

Measured at `main` `3716ef77` (`evidence/pulse-85/derivation.txt`):

| Tree | importing test files | judged by a gate its own changes trigger? |
| --- | --- | --- |
| `kernel` | 20 | **no** |
| `scripts` | 12 | **no** |
| `runtime_worker` | 5 | **no** |
| `spiral_grove` | 5 | **no** |
| `alxai` | 1 | **no** |
| `execution_authority` | 1 | **no** |
| `growth` | 1 | **no** |
| `api`, `knowledge`, `lab`, `persistence`, `solspire`, `weaver`, `providers`, `federation`, `economic_seams`, `executive_office` | 2–112 each | yes |

**44 distinct test files** were reachable from no judging gate when their tree changed. The sharpest
instance: `kernel` tracks 23 modules and only four (`jobs.py`, `worker.py`, `revision_identity.py`,
`stellar.py`) are named by any workflow filter. A change to `kernel/tts.py` — the Oracle voice
engine, Aetheria's emotional tuning — selected `boot-syntax.yml`, a `compile()` sweep, and
**no test at all**, including `tests/test_aetheria_voice.py`, which imports it.

I did not infer that those 44 files exist and matter: they were executed directly and **810 passed,
2 skipped** (§4). The gap was real coverage, not hypothetical.

**A measurement trap worth recording.** My first two attempts at this measurement returned "0
workflows run the whole suite" and then "every tree is covered (`NO` for all 17)". Both were wrong,
from the tooling rather than the tree: (a) a line-oriented `grep`/`shlex` scan only sees a
`run: |` block's first line, so it matched nothing; (b) PyYAML resolves a bare `on:` key to the
boolean `True` under YAML 1.1, so `doc.get("on")` returned `None` and **every** workflow was
skipped as untriggered — which reads as "nothing is covered". A detector that silently reports a
uniform verdict across a heterogeneous corpus is broken, not thorough.

## 3. The bounded move

One property, two files: a change to any tracked `.py` file executes the repository's only
*judging* whole-suite gate.

| Change | Path |
| --- | --- |
| The gate selects the corpus it judges | `.github/workflows/provider-routing.yml` |
| The invariant, derived at test time, plus three controls | `tests/test_whole_suite_tree_selection.py` (new) |
| This record, the register append, the captured evidence | `docs/programme/` |

**Why this gate.** `provider-routing.yml` is the only whole-suite surface that *judges*: it runs the
suite at the candidate's **merge base** and at the head, and exits with a differential verdict
(`scripts/provider_routing_gate.py`), so a candidate that introduces no new failing node passes even
though `main` carries debt. That is what makes it safe to widen — a narrow, non-differential gate
widened to the whole corpus would redden every pull request for debt it did not introduce, which is
the reason `tests/test_ci_gate_trigger_coverage.py` records for *not* widening such a gate.

**Why not a narrow gate per tree.** Seven narrow gates would restate the corpus and drift the moment
a tree is added — the class this repository has recorded repeatedly. The derived-corpus guard judges
a tree the day it appears, without an edit.

**The change is two lines of `paths` filter.** Both glob forms (`**/*.py`, `*.py`) are kept as
defence in depth, and **neither is claimed to be necessary**: this module's own glob translation
makes `**/*.py` match root files, while GitHub's minimatch semantics for a leading `**/` are not
measurable from this sandbox. Pulse 84's control asserts `**/*.py` alone leaves `conftest.py` and
`github_corpus.py` unselected; that assertion is **not reproducible here**, so it was not repeated.
An unverified claim about a provider's glob semantics is the same defect as unmeasured prose.

## 4. What the measurement found

| Measurement | Command | Result |
| --- | --- | --- |
| Uncovered trees, before | `evidence/pulse-85/derivation.txt` | **7** |
| Uncovered trees, after | same | **0** (`NONE`) |
| New guard | `pytest tests/test_whole_suite_tree_selection.py -q` | **22 passed, 10 skipped** |
| Workflow / gate-filter guard suites | five suites, `-q` | **524 passed** |
| Architecture suite | `pytest tests/architecture -q` | **11 passed** |
| The 44 previously-unreachable files | `pytest <44 files> -q` | **810 passed, 2 skipped** |
| CP10 mutation boundary | `scripts/cp10_mutation_boundary_policy.py --judge` | **PASS**, no allowlist edit |

The ten skips are the parametrised per-tree nodes whose tree has no tracked importer — honest
domain, not a suppressed failure.

### 4.1 Live negative control

`evidence/pulse-85/negative-controls.txt`. The two glob lines were removed from the **real**
workflow file, the **real** guard was run, and the file was restored byte-identically
(`sha256 cb97ff21…` before and after, `git diff` empty).

Result: **9 failed, 13 passed, 10 skipped**. The nine are the corpus assertion, the suite-level
assertion, and exactly the seven trees — `alxai`, `execution_authority`, `growth`, `kernel`,
`runtime_worker`, `scripts`, `spiral_grove`. A control that reddens on all seventeen, or on none,
would be measuring the wrong thing; this one reddens on precisely the defect set.

## 5. Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 Architecture | 44 test files unjudged from their own tree's changes | **every tree with importing tests is judged by a gate its changes select** |
| G2 Implementation | — | unchanged (no product capability touched) |
| G3 Security | — | unchanged |
| G4 Testing | the invariant was stated for named files only | **+22 nodes**, derived domain, three controls |
| G5 CI | the only judging whole-suite gate selected 2 of 17 source trees | **selected by every tracked `.py` file**; CI status at this head is read in the PR, not asserted here |
| G6 / G7 / G8 / G9 / G10 | OPEN | **OPEN** |

**No programme gate was closed.** Widening an execution surface is not acceptance, and a local pass
is not a CI pass.

## 6. What this does not claim

- **`main` is not made green by this.** Nothing here changes source; whether `main` is green is a
  separate measurement I did not take (§1).
- **The gate is not proven by CI yet.** Its selection is proven by the derived guard and a live
  negative control on the real file. The check-runs at this head are read in the PR.
- **Cost is real and is accepted, not hidden.** `provider-routing.yml` now runs the ~6 400-test
  suite twice on **every** Python pull request. The alternative — the seven-tree gap — is that 810
  tests never execute when the code they test changes. The differential verdict is what keeps the
  cost from becoming a false red.
- **`push` was deliberately not added.** On `push`, the gate resolves its baseline as
  `git merge-base origin/main <sha>`, which on `main` is the candidate itself — so a push trigger
  would compare a tree to itself and pass vacuously. A vacuous pass is worse than no trigger; the
  gap is recorded, not papered over.
- **No merge, no deployment, no data mutation, no credential change, no acceptance.**

## 7. Queue state at the end of this pulse (measured, `--limit 200`)

| Repository | `main` | Open drafts | Note |
| --- | --- | --- | --- |
| Arkadia | `3716ef77` | **30** (#871–#900) | plus this branch; independent of the #898/#899/#900 stack |
| church-media-os | `df3dd60d` | **10** (#20–#29) | `main` red; all mergeable |
| rhema-farm-os | `f8e10472` | **14** (#14–#27) | `main` red; all mergeable |

**The queue remains the programme's binding risk and this pulse does not reduce it.** Both product
`main`s are red and their repairs are green and mergeable, so rank 3 of directive §F is BLOCKED on
human merge and not on engineering. Every remaining Arkadia technical row is claimed by an open head.
Merge execution is human-only (GOV-03/GOV-04); this pulse records the queue, it does not act on it.

## 8. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
**PULSE:** 85
**SANDBOX:** fresh session; three repositories re-read before any mutation
**DELIVERABLE:** Arkadia One (Deliverable 1)
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `3716ef77bebfd3b60b75a3745cc0af6b1e96f634`
**FINAL SHA:** this branch's head (recorded in the PR; a document cannot contain its own hash)
**BOUNDED MOVE:** make a change to any tracked `.py` file execute the repository's only judging
whole-suite gate, closing the seven source trees whose tests no gate that selects them executed.
**IMPLEMENTATION:** `provider-routing.yml` `pull_request.paths` gains `**/*.py` and `*.py`; a new
derived-corpus guard with three controls; no production source changed.
**TESTS:** 22 passed / 10 skipped (guard); 524 passed (five workflow guard suites); 11 passed
(architecture); 810 passed / 2 skipped (the 44 previously-unreachable files); CP10 PASS; one live
negative control reddening exactly the seven trees and restoring byte-identically.
**CI:** UNKNOWN at this head until its check-runs are read; the gate selects the whole corpus and
selects itself.
**PR:** draft, base `main`.
**EVIDENCE:** `docs/programme/evidence/pulse-85/` (`derivation.txt`, `negative-controls.txt`,
`test-runs.txt`).
**GATES CLOSED:** none.
**GATES OPEN:** G5 widened its execution surface; G6's deployed leg, G7, G8, G9, G10 open;
CONTRACT-01/02 unratified.
**BLOCKERS:** rank 3 (Media `main` red, #20 unmerged; Farm `main` red, #14 unmerged) — human merge;
rank 2 contract ratification — owner authority; the 30-deep Arkadia queue — human merge.
**NEXT PULSE:** the same property applied to the **`push`** surface. `provider-routing.yml` has no
`push` trigger and, as written, a naive one would pass vacuously (§6). A non-vacuous `main`
execution needs a baseline that is not the candidate — most plausibly the previous `main` commit —
and that is a design decision about what a `main`-side regression gate means, so it is the next
bounded move rather than an edit made blind here.
**AUTHORITY REQUIRED:** merge of #20 (Media) and #14 (Farm); ratification of CONTRACT-01/02;
whatever merge order the owner chooses for the 30 Arkadia drafts.
**STATUS:** COMPLETE for the bounded move; no gate closed.
