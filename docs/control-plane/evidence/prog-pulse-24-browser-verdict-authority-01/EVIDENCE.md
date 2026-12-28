# Evidence — pulse 24: the canonical browser smoke decided two verdicts that its gate never enforced

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`), pulse 24
**Repository:** `Arkadia-Oversoul-Prism/Arkadia`
**Base:** `main` @ `bbf6e67a480377734d691d0b437d393d975c590b` (verified `git rev-parse origin/main`)
**Branch:** `prog/pulse-24-browser-verdict-authority-01`
**Measured:** 2026-12-28
**Authority:** repository-source change only. No merge, no deployment, no production data, no
credential. Nothing here is `ACCEPTED` or `COMMISSIONED`.

---

## 1. The defect, measured before any change

`scripts/canonical_browser_report.py` explains in its own docstring that the verdict was moved out
of the workflow so "the pass condition is testable and cannot drift inside a heredoc". The gate
indeed exits on that module's code. But the workflow still computed two verdicts and wrote them into
the retained artifact, and the module read neither of them:

| Inline verdict | Where | Read by the deciding authority? |
| --- | --- | --- |
| `record.ok = … && !record.fell_back && …` | workflow, capture step | **no** — `judge`/`judge_route` never read `ok` |
| `report.result = 'FAIL'`; `report.revision_mismatch = true` | workflow, capture step | **no** — `judge` recomputed from `routes` alone |

Two fixture reports were fed to the untouched decider. Both are shapes the workflow itself produces.

```
=== CASE 1: fell_back=true (the workflow's own ok=false) ===
routes 1  passed 1  failed 0  origin https://arkadia-qzu4.onrender.com
  PASS  /solariun/engineering-lab
RESULT: PASS
EXIT=0

=== CASE 2: inline result=FAIL + revision_mismatch, clean routes ===
routes 1  passed 1  failed 0  origin https://arkadia-qzu4.onrender.com
  PASS  /
RESULT: PASS
EXIT=0
```

Reading of the two measurements, stated separately because they are different defects:

1. **The single-page-app fallback was recorded and discarded.** `vercel.json`-style SPA rewriting
   answers an unresolvable path with `index.html`, a `200` and a full body. The workflow computes
   `fell_back: finalPath !== route.resolvesTo` precisely because a 200 plus a body is not evidence a
   route resolved — and then the decider ignored it, so the smoke could not detect the one failure it
   exists to detect. Its own comment claimed "Scored below via `ok`"; `ok` was written into the
   artifact and never read by the process whose exit code is the gate.
2. **The revision requirement was declared and discarded.** On a push to `main` the capture sets
   `require_revision = '1'` and the workflow wrote `report.result = 'FAIL'` when
   `deployed_revision !== repository_sha`. The gate exited 0 on exactly that report. The artifact
   could therefore publish `"result": "FAIL"` beside a green check — a record contradicting the gate
   that published it.

Both are the class this repository has recorded repeatedly: **a value that names a verdict, and that
the deciding authority does not read, is not a guard.**

## 2. The repair

`scripts/canonical_browser_report.py` becomes the sole deciding authority. It now scores the two
facts the capture already produced:

- `judge_route` fails a route whose `fell_back` is truthy, naming the address bar and the expected
  path. The capture keeps the fact because only the capture knows the alias table.
- `judge_revision` (new) is vacuous unless the report declares `require_revision == "1"`. When it is
  declared, a mismatch fails, and **missing or non-commit-id evidence also fails** — a declared
  requirement whose evidence is absent is unproven, not satisfied. `COMMIT_ID_RE` is what makes that
  real: the Render hibernation wake page answers `200` with no revision, so a non-empty string is not
  a revision.
- `judge` folds `revision_reasons` into `result`, returns a `revision` sub-verdict, and publishes
  `summary.revision_required` / `summary.revision_mismatch`. `render` prints the revision judgement.

The workflow now **captures facts only**: `fell_back`, `anonymous_auth_errors` (the 401 count, kept
as provenance rather than deleted), `require_revision`, `deployed_revision`, `repository_sha`. The
removed fields are `record.ok`, `unexpected`, `report.result`, `report.revision_mismatch`. The
`unexpected` helper existed only to feed `ok`.

`tests/test_aeas05_canonical_frontend_acceptance.py` pinned `"!record.fell_back" in SMOKE` with the
message "the fallback is recorded but not scored". That assertion was a **false witness**: the
literal it demanded was inside the very field the gate never read, so it passed while the property it
named was false. It is replaced by the property — `judge_route` must fail a fallen-back record — with
a negative control asserting the detector stays silent on a resolved route.

## 3. Verification

**Targeted suites.** `tests/test_canonical_browser_report.py` + `tests/test_aeas05_canonical_frontend_acceptance.py`:
`55 passed` on the branch; the same two files on `main` `bbf6e67a` are `1 failed, 44 passed` (0 skips
either side). `44 + 10 new nodes + 1 repaired node = 55`; `--collect-only` confirms the 10
(`tests/test_canonical_browser_report.py` 29 → 39, aeas05 16 → 16 because that pin was re-pointed,
not added).

**The repaired decider refuses both measured shapes** (same fixtures, same tree, opposite verdict):

```
=== CASE 1 after repair ===
  FAIL  /solariun/engineering-lab
        - route fell back to the single-page-app shell: the address bar did not resolve to the
          expected path (final_url None)
RESULT: FAIL
EXIT=1

=== CASE 2 after repair ===
  PASS  /
  FAIL  (revision attribution)
        - canonical runtime served bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb, but the repository
          revision is aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa: the observation is not
          attributable to this deployment
RESULT: FAIL
EXIT=1
```

**Three live negative controls, each applied to the real file and restored byte-identically**
(`sha256sum -c` on both files after each):

| Control | How the behaviour was disabled | Observed |
| --- | --- | --- |
| fallback scoring | `if record.get("fell_back"):` → `if False and …` at the **definition** | `2 failed, 53 passed` — exactly the two fallback nodes, including the re-pointed aeas05 node |
| revision judgement | the vacuity guard → `if True: return []` at the **definition** | `5 failed, 34 passed` — every revision node, while the matching-revision and not-required controls stayed green |
| workflow wiring guard | the real `canonical-render-browser-smoke.yml` mutated to reinstate `report.result = 'FAIL'` | `test_the_workflow_does_not_decide_the_verdict_itself` reddens; restored → `55 passed` |

Each control reddens only its own nodes and leaves the specificity controls green, so the guards are
not trivially true.

**Static checks.** `node --check` on the extracted capture heredoc (`NODE SYNTAX OK`); `yaml.safe_load`
on the workflow; `python -m py_compile scripts/canonical_browser_report.py`.

**Adjacent suites.** canonical + routing + architecture `74 passed` (`tests/architecture` `11 passed`);
the six workflow-scanning guards `566 passed`.

**CP10.** `python scripts/cp10_mutation_boundary_policy.py --judge` → `PASS` for all four changed
paths and both new document paths.

**Full suite, attributed by node identity.** Both trees, same environment, same command
(`PYTHONPATH=<repo>/archive/legacy_python python -m pytest tests/ -q -rEf --continue-on-collection-errors`):

| | main `bbf6e67a` | branch |
| --- | --- | --- |
| totals | 18 failed, 6079 passed, 32 skipped, 2 xfailed, 1 error | 17 failed, 6091 passed, 31 skipped, 2 xfailed, 1 error |
| failing/error nodes | **19** | **18** |
| node-set sha256 | `211296302d77305d6e27098c2fd181ea6ecf479e419ea427219c19abee6e9a95` | `4c22321e58623a6a5f63189171b7bd92252970055d227fc73f0080ee41e85ea9` |

`comm -23 main branch` (only on main) is exactly one node:

```
tests/test_canonical_browser_report.py::test_the_workflow_does_not_decide_the_verdict_itself
```

`comm -13` (only on branch) is **empty**. So the change repairs one node and introduces none.

**One delta this record does not explain, and will not claim.** The suite-level skip count is 32 on
`main` and 31 on the branch. Both touched files contribute **0** skips on both sides, and the
failing/error node set does not move, so it is not attributable to this change; order- and
environment-dependent skip counts are a documented property of this suite. It is recorded as
unexplained rather than reconciled. Counts are never the attribution here — the node set is.

## 4. What this does not do

- It does not make the smoke pass on production. It makes the smoke able to **fail** for the two
  reasons it already claimed to detect. The gate is unrun against the canonical origin by this pulse.
- It does not exercise a real browser run. The verdict is proven on captured report shapes, which is
  the contract between the capture and the decider; the capture step itself is syntax-checked, not
  executed here.
- No adapter, no platform capability and no product domain is touched. **G6 is unmoved.**
- Nothing is `DELIVERED`, `ACCEPTED` or `COMMISSIONED`.
