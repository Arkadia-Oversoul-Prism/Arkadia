# Pulse 113 — `main` was judged by nothing, and the one gate that could judge it was two defects away from working

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 113
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — the CI/verification substrate every other gate depends on
**Directive §J report:** section 6

---

## 1. Pulse-start re-verification (nothing inherited)

Re-read from GitHub at the start of this pulse.

| Claim inherited from pulse 112 (#935) | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `c49f6e6d`, and it does not import | `git/ref/heads/main`, `git rev-parse`, `python -c "import api.main"` | **confirmed** — `SyntaxError` at `solspire/platform_workspace_router.py:1554` |
| The rank-3 repair is green on #933 | `commits/<sha>/check-runs` on the open heads | **confirmed** — #933 `MERGEABLE`/`CLEAN`, all checks `success`, draft |
| Media `main` = `93acb10f` with #30/#31 open | `git/ref/heads/main` + `pulls?state=open` | **confirmed** |
| Farm `main` = `8c6c6ac8` with #28/#29/#30 open | same | **confirmed**; `main` still red |
| Open Arkadia PRs = 12 | `pulls?state=open` | **confirmed** — #924, #926–#935 |
| `main` is green | `commits/c49f6e6d/check-runs` | **false** — `1 failure / 2 success / 2 skipped`; the failure is `Deployed revision is the pushed revision` |

Every open head is green and waits on a human merge (GOV-03/GOV-04). Nothing in this pulse competes
with them: no file this pulse touched is touched by any open PR.

## 2. Move selection (directive §F)

| §F rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security — F-2 dev-mode JWT fail-open | **No.** Authorization-model change, owner-reserved. The credential-write hole (`/api/provider-keys`, `/api/tts/keys`) is already repaired in code (`require_sovereign`), re-verified by reading `api/key_routes.py`. |
| 2 | Architectural — CONTRACT-01/02 ratification | No — owner authority. |
| 3 | **Broken build — `main` does not import, and no gate on `main` reports it** | **Partly.** The import repair is claimed by #928/#933 (a fourth competing repair would be a duplicate). The *other half* of rank 3 is free: the reason a 294-node regression landed unobserved. |
| 4 | Missing universal capabilities — PERSON, EVENT | No — claimed by #930/#932, composed in #933. |
| 5 | Integration contracts — revision identity | No — Media #31, Farm #30/#935. |
| 6 | Incomplete product workflows | No — Media #30, Farm #28 → #29. |

Measured first, then chosen:

```
$ python - <<'PY'  # every .github/workflows/*.yml, derived at measurement time
...pull_request present, push absent...
PRE-REPAIR  (c49f6e6d): 6 of 65 workflows
  * arkadia-android-webview-poc.yml
  * arkadia-engineering-scheduler.yml
  * authenticated-canonical-render-acceptance.yml
  * n-atlas-developer-lab.yml
  * provider-routing.yml
  * solspire-project-execution.yml
```

`provider-routing.yml` calls itself, in its own header, "the only *judging* whole-suite surface in
the repository". It declared `pull_request` and `workflow_dispatch` and **no `push` trigger at all**,
so it judged every proposed change and never a merged result. The guard written for exactly this
class (`tests/test_workflow_default_branch_monitoring.py`) selected its domain as "declares
`pull_request` **and** `push`", which excludes the blinder of the two shapes and admits only the
weaker one.

That is the measured reason PR #917 (`059d01af`) merged with a syntax error and 12–13 red checks and
`main` stayed broken: the gate that could have reported it on `main` did not run there, and the guard
that should have demanded it could not see a workflow with no `push` key.

## 3. The bounded move

**Make the whole-suite gate judge the merged result, and make that judgement real rather than
self-comparing.**

Adding the missing trigger alone would have been worse than the absence. The workflow resolved its
comparison base inline as `git merge-base origin/main "$GITHUB_SHA"`; on a push to `main` that is the
tip itself:

```
$ git rev-parse origin/main            -> c49f6e6dd1e72d6aa4fa59670efc06942353ed4e
$ git merge-base origin/main origin/main -> c49f6e6dd1e72d6aa4fa59670efc06942353ed4e
identical: True
```

Both suite runs would describe one tree, the node-set difference would be empty, and the gate would
pass for every candidate — a self-comparison wearing a verdict. So the move is three joined parts:

1. **`scripts/provider_routing_baseline.py`** — one rule, executable and tested. `pull_request` uses
   the merge base with its target; a **push uses the commit the push replaced**
   (`github.event.before`); a dispatch on the default-branch tip uses its first parent. Every rule
   ends in the same invariant: the base must exist, be an ancestor of the candidate, and **not be the
   candidate**. A base failing any of those is `INCONCLUSIVE` (exit 2), never compared.
2. **`provider-routing.yml`** — `push: branches: [main]` (deliberately unfiltered: this gate's domain
   is every tracked test, so any `paths` list would be a subset of its own domain), `PUSH_BEFORE`
   passed from `github.event.before`, and the inline `git merge-base` replaced by the script. A
   non-zero resolution now fails the job with a message that names the shape.
3. **`tests/test_workflow_default_branch_monitoring.py`** — the domain is now "declares
   `pull_request`"; "declares `push`" was the property under test and must not also be the selector.
   Five workflows remain unmonitored; each is declared with the reason it cannot be a post-merge
   contract (a Firebase secret a push cannot supply; a live external provider; an APK artefact with
   no pytest surface; two whose pytest domain the whole-suite gate now executes on `main`).

## 4. Verification

| Check | Result |
| --- | --- |
| Boundary inventory, pre-repair → post-repair | **6 → 5** of 65 workflows (`boundary-inventory.txt`) |
| Self-comparison proof on the real repository | `merge-base origin/main origin/main == origin/main`; the script refuses it, exit **2** (`self-comparison-proof.txt`) |
| The workflow's exact argument form, simulated | push → baseline `3a44a6ed` (exit 0); dispatch at tip → first parent (exit 0) (`workflow-invocation.txt`) |
| `test_provider_routing_baseline.py` + `test_workflow_default_branch_monitoring.py` | **79 passed**; `--collect-only` 15 + 64 (`guard-repair.txt`) |
| Live negative control 1 — remove the `push` trigger from the **real** file | **4 failed, 75 passed**, restored byte-identically (`sha256 26c8e043…`) |
| Live negative control 2 — revert to the inline `git merge-base` | **2 failed, 13 passed**, restored byte-identically |
| Every workflow-scanning guard + `tests/architecture` + register guards | **637 passed** (`adjacent-guards.txt`) |
| CP10 mutation boundary over the changed paths | **PASS** |
| Full suite, `main` `c49f6e6d` | **121 failed / 6136 passed / 43 skipped / 190 errors**, 306 failing/error nodes in 88 files (node-set `sha256 04cdfbba…`) |
| CI on this head `cf23f331` | see §4.1 — five red checks, every one attributed to the measured base debt, none to this change |

### 4.1 CI at head, attributed rather than read

`cf23f331` carries **11 `success`, 5 `failure`** (`ci-at-head.txt`). The five are all
suite-executing surfaces on a base that does not import, and each is attributed by file identity
against the measured `main` baseline above:

| Check | Attribution |
| --- | --- |
| `test` (economic-seam whole suite) | failing files **not** on the `main` baseline: **none** |
| `stellar-contract` | failing files **not** on the `main` baseline: **none** |
| `posture-currency` | failing files **not** on the `main` baseline: **none** |
| `boot-syntax` | one tracked file does not parse — `solspire/platform_workspace_router.py:1554`, base debt; this PR's own file compiles |
| `console-contract` | boots `uvicorn api.main:app`, which cannot import on this base (same `SyntaxError`), so the gate never reaches its assertions |

`provider-routing` — the gate this pulse repairs — **executed on this head and passed**: run
`53265044813`, `conclusion=success`, with all 15 substantive steps `success`, including
`Resolve comparison revisions` (step 9, which now runs `scripts/provider_routing_baseline.py`
instead of the inline `git merge-base`), `Baseline suite at the merge base` (10), `Judge the
candidate suite` (12) and `Enforce the gate verdict` (15). That is runtime evidence that the
rewritten resolution step works inside CI, scoped honestly: a `pull_request` event exercises the
**merge-base** rule only. The **push** rule (`--before`, the commit the push replaced) has no
`pull_request` analogue; it is proven by its tests and by the simulated invocation in
`workflow-invocation.txt`, and first executes for real after a human merge.


## 5. What this does not do

- **The gate has never executed on `main`.** It executed on this pull request and passed (§4.1), but its `push` trigger begins working when a human merges
  this branch; until then the wiring is proven by the tests the same gate runs on this pull request
  (`provider-routing.yml` selects `.github/workflows/provider-routing.yml`, so it judges its own
  rewrite). G5 for the post-merge execution is **UNPROVEN**.
- **It does not make `main` importable.** That is #928/#933, waiting on a human merge.
- **It does not add branch protection.** R-03's settings half — required checks and rulesets — is a
  repository-settings act reserved to the human; recorded, not attempted.
- **One full-suite baseline run was started on `main` and did not complete inside this cycle.** The
  regression claim is therefore scoped to the affected domain (637 guard/architecture nodes and 79
  direct nodes), not to the whole corpus. No node-set delta is claimed.
- No merge, deployment, data mutation, credential change or acceptance.

## 6. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**PULSE:** 113
**SANDBOX:** fresh session; `main`, the open queues and CI re-read from GitHub before any mutation
**DELIVERABLE:** Arkadia One (Deliverable 1)
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `c49f6e6dd1e72d6aa4fa59670efc06942353ed4e`
**FINAL SHA:** see the branch `programme/pulse-113-post-merge-suite-judgement` and its draft PR
**BOUNDED MOVE:** make the repository's only judging whole-suite gate judge the merged result, with a
comparison base that cannot be the candidate, and widen the default-branch guard whose domain
excluded the shape that hid it.
**IMPLEMENTATION:** `scripts/provider_routing_baseline.py` (new, 3 rules + 1 invariant);
`tests/test_provider_routing_baseline.py` (new, 15 nodes, 2 controls); `provider-routing.yml`
(+`push: branches: [main]`, +`PUSH_BEFORE`, inline `merge-base` → script);
`tests/test_workflow_default_branch_monitoring.py` (domain widened, 2 new controls,
`WHOLE_SUITE_WORKFLOW` pin, 5 exemptions with reasons).
**TESTS:** see §4. **CI:** read after the push; G5 is **UNKNOWN** until then, not claimed.
**PR:** `Arkadia-Oversoul-Prism/Arkadia` — draft, base `main`.
**EVIDENCE:** `docs/programme/evidence/pulse-113/`.
**GATES CLOSED:** none.
**GATES OPEN:** G2/G4 for Arkadia One (`main` does not import — repair waits on a human merge);
G5 for every open head; G6 deployed leg; G7, G8, G9, G10; CONTRACT-01/02 unratified.
**BLOCKERS:** human merges of Arkadia #924–#935 (and #933 in particular), Media #30/#31, Farm
#28/#29/#30; branch protection and required checks on `main` (repository settings); deployment
authority for G6's deployed leg and G10; Firebase credential for the signature leg;
CONTRACT-01/02 ratification.
**NEXT PULSE:** after a merge lands, **execute the push-triggered gate against the resulting `main`**
and confirm its recorded baseline is the previous `main` commit (not the tip) — the first runtime
observation of the chain this pulse wires. If no merge has landed, R-04 (re-measure the capability
matrix on the repaired tree) remains blocked on the same merge, so the next free move is rank 7.
**AUTHORITY REQUIRED:** merges (human-only under GOV-03/GOV-04); repository settings for required
checks; CONTRACT-01/02 ratification; deployment authority.
**STATUS:** COMPLETE for the bounded move; no gate closed, nothing merged, nothing deployed.
