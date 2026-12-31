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
| Media OS `main` = `df3dd60d`, red | `gh api .../commits/main` | **confirmed**; 10 open drafts (#20–#29) |
| Farm OS `main` = `f8e10472`, red | same | **confirmed**; 14 open drafts (#14–#27) |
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

I did not infer that those files matter: they were executed directly and **810 passed, 2 skipped**
(§4). The gap was real coverage, not hypothetical.

**Two measurement traps worth recording, both of which produced a confident wrong answer first.**

1. A line-oriented `grep`/`shlex` scan sees only a `run: |` block's first line, so it matched
   nothing and reported "0 workflows run the whole suite".
2. PyYAML resolves a bare `on:` key to the boolean `True` under YAML 1.1, so `doc.get("on")`
   returned `None` and **every** workflow was skipped as untriggered — which printed as "every tree
   is uncovered", i.e. a uniform verdict across a heterogeneous corpus. A detector that returns the
   same answer for everything is broken, not thorough; that symptom is what exposed the bug.

## 3. The bounded move

One property, two files: a change to a source tree that has tests executes a test that imports it.

| Change | Path |
| --- | --- |
| The gate selects the seven trees no other gate reaches | `.github/workflows/provider-routing.yml` |
| The invariant, derived at test time, plus three controls | `tests/test_whole_suite_tree_selection.py` (new) |
| This record, the register append, the captured evidence | `docs/programme/` |

### 3.1 The repair shape was chosen by measurement — the first shape failed

A corpus-wide `**/*.py` + `*.py` filter was written first, because it needs no list and cannot go
stale. It is wrong, and CI said so: `posture-currency` and `root-doc-deployment-host` went red on the
first push. The reason is structural, not a typo.

A corpus glob also makes this workflow a **selector of every guard file**, which promotes it into
"the gate" for every per-guard wiring test in the repository. Those tests then apply their own
input-selection rules to it and demand that it select `api/**`, `**/*.md` and
`architecture/runtime_manifest.yaml` — inputs of guards that already have dedicated gates. Measured
blast radius, running all 27 `*_ci_wiring.py` files locally: **exactly 4 nodes**, in
`test_console_posture_currency_ci_wiring.py` (2) and `test_root_doc_deployment_host_ci_wiring.py` (2).

> Widening a **differential** gate is safe *because it is differential*. Widening it into the
> selector of **every guard** is a different change with a different blast radius.

The narrow shape names the seven trees explicitly, and drift is handled by the derived guard rather
than by breadth: a new tree with tests and no gate fails
`test_every_source_tree_with_importing_tests_is_judged_by_a_gate_that_selects_it` and has to be added
to the filter. That explicit-list-plus-derived-guard shape is the one this repository already uses
for a workflow's inputs.

Evidence that the narrow shape restores the wiring-guard corpus exactly: `--collect-only` over the
27 `*_ci_wiring.py` files gives **380** on both trees; the glob shape produced 385 (5 extra
gate-parametrisations, 4 of them failing). Counted per tree, not inferred from the failure count.

Two further shapes were considered and rejected rather than assumed:

- **A narrow gate per tree** (seven workflows) would restate the corpus seven times and drift the
  moment a tree is added — the class this repository has recorded repeatedly.
- **`push` was deliberately not added.** On `push`, the gate resolves its baseline as
  `git merge-base origin/main <sha>`, which on `main` is the candidate itself, so a push trigger
  would compare a tree to itself and pass **vacuously**. A vacuous pass is worse than no trigger.
  This is pulse 85's recommended next move (§8), not an edit made blind here.

## 4. What the measurement found

| Measurement | Command | Result |
| --- | --- | --- |
| Uncovered trees, before → after | `evidence/pulse-85/derivation.txt` | **7 → 0** (`NONE`) |
| New guard | `pytest tests/test_whole_suite_tree_selection.py -q` | **21 passed, 10 skipped** |
| All 27 CI-wiring guards | `pytest tests/*_ci_wiring.py -q` | **380 passed** (0 failed) |
| Wiring-guard node count, both trees | `--collect-only` | **380 / 380** — identical |
| Architecture suite | `pytest tests/architecture -q` | **11 passed** |
| The 44 previously-unreachable files | `pytest <44 files> -q` | **810 passed, 2 skipped** |
| CP10 mutation boundary | `scripts/cp10_mutation_boundary_policy.py --judge` | **PASS**, no allowlist edit |

The ten skips are the parametrised per-tree nodes whose tree has no tracked importer — honest domain,
not a suppressed failure.

### 4.0 Full-suite regression, attributed by node identity

Both trees, same sandbox, same dependency set, `-q -rEf --continue-on-collection-errors`
(`evidence/pulse-85/test-runs.txt` §7). Base is `main` `3716ef77` in a detached worktree.

| Tree | Result | Failing/error nodes |
| --- | --- | --- |
| base `3716ef77` | 14 failed, **6449** passed, 35 skipped, 2 xfailed, 1 error, 428.7 s | **15**, `sha256 eca4bf9f…` |
| this branch | 14 failed, **6471** passed, 44 skipped, 2 xfailed, 1 error, 431.8 s | **15**, `sha256 eca4bf9f…` |

`comm -3` between the two sorted node lists is **empty**: no node fails on the branch that passes on
the base, and no pre-existing failure is masked. The `+22 passed` / `+9 skipped` / `+31` total
decomposes as exactly the new file's own collection — `--collect-only` on
`tests/test_whole_suite_tree_selection.py` reports **31** — measured rather than inferred from the
delta.

### 4.1 Live negative control

`evidence/pulse-85/negative-controls.txt`. The seven tree lines were removed from the **real**
workflow file, the **real** guard was run, and the file restored byte-identically
(`sha256 6ea866c2…` before and after, `git diff` empty).

Result: **9 failed, 12 passed, 10 skipped** — the seven trees, the suite-level assertion, and the
naming control. Not all seventeen, not none: precisely the defect set.

## 5. Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 Architecture | 44 test files unjudged from their own tree's changes | **every tree with importing tests is judged by a gate its changes select** |
| G2 Implementation | — | unchanged (no product capability touched) |
| G3 Security | — | unchanged |
| G4 Testing | the invariant was stated for named files only | **+21 nodes**, derived domain, three controls |
| G5 CI | seven source trees selected by no judging gate | **seven trees now judged**; CI status at this head is read in the PR, not asserted here |
| G6 / G7 / G8 / G9 / G10 | OPEN | **OPEN** |

**No programme gate was closed.** Widening an execution surface is not acceptance, and a local pass
is not a CI pass.

## 6. What this does not claim

- **`main` is not made green by this.** Nothing here changes source.
- **The gate is not proven by CI yet.** Selection is proven by the derived guard and a live negative
  control on the real file; the check-runs at this head are read in the PR.
- **Cost is real and is accepted, not hidden.** `provider-routing.yml` now runs the ~6 400-test suite
  twice on any pull request that touches one of the seven trees. The alternative is that 810 tests
  never execute when the code they test changes. The differential verdict is what keeps the cost
  from becoming a false red.
- **The seven-tree list is explicit.** Its completeness is enforced by the derived guard, not by the
  list itself.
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
**BOUNDED MOVE:** make a change to each of the seven source trees whose tests no gate executed
execute a test that imports that tree, and pin the property with a derived guard.
**IMPLEMENTATION:** `provider-routing.yml` `pull_request.paths` gains the seven tree patterns; a new
derived-corpus guard with three controls; no production source changed.
**TESTS:** 21 passed / 10 skipped (guard); 380 passed (27 CI-wiring guards); 380/380 collected on
both trees; 11 passed (architecture); 810 passed / 2 skipped (the 44 previously-unreachable files);
CP10 PASS; one live negative control reddening exactly the seven trees and restoring byte-identically.
**CI:** UNKNOWN at this head until its check-runs are read. The first push was **red** on
`posture-currency` and `root-doc-deployment-host` under the rejected glob shape; the narrowed shape
is the response to that measurement, not a workaround for it.
**PR:** draft, base `main`.
**EVIDENCE:** `docs/programme/evidence/pulse-85/` (`derivation.txt`, `negative-controls.txt`,
`test-runs.txt`).
**GATES CLOSED:** none.
**GATES OPEN:** G5 widened its execution surface; G6's deployed leg, G7, G8, G9, G10 open;
CONTRACT-01/02 unratified.
**BLOCKERS:** rank 3 (Media `main` red, #20 unmerged; Farm `main` red, #14 unmerged) — human merge;
rank 2 contract ratification — owner authority; the 30-deep Arkadia queue — human merge.
**NEXT PULSE:** the same property applied to the **`push`** surface. `provider-routing.yml` has no
`push` trigger and, as written, a naive one would pass vacuously (§3.1). A non-vacuous `main`
execution needs a baseline that is not the candidate — most plausibly the previous `main` commit —
and that is a design decision about what a `main`-side regression gate means, so it is the next
bounded move rather than an edit made blind here.
**AUTHORITY REQUIRED:** merge of #20 (Media) and #14 (Farm); ratification of CONTRACT-01/02;
whatever merge order the owner chooses for the 30 Arkadia drafts.
**STATUS:** COMPLETE for the bounded move; no gate closed.
