# Pulse 42 evidence — the runtime-observation gate could not reach a verdict

**Pulse:** 42 of the Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Repository:** `Arkadia-Oversoul-Prism/Arkadia`
**Base revision:** `accd44b8a0afc6b77dcfea59171c41251bb1ce29` (`main`, re-read at pulse start)
**Branch:** `fix/runtime-probe-verdict-budget-01`
**Scope:** `scripts/production_runtime_probe.py`,
`.github/workflows/canonical-render-runtime-probe.yml`,
`tests/test_production_runtime_probe_budget.py`, and this programme record.
**No merge, no deployment, no production mutation, no credential change, no acceptance.**

---

## 1. The claim

The gate that observes the canonical deployment could not reach a verdict on `main`. It completed
`cancelled` on the two most recent pushes, left no artifact, and was measuring a deployment that was
live and sha-identical to `main`.

## 2. The measurement

### 2.1 The gate was cancelled, twice, at its own cap

`evidence/pulse-42/probe-run-history.txt` (captured from the Actions API) and
`evidence/pulse-42/cancelled-run.txt` (job and step table of run `52446522254`):

| Run | Event | Head | Duration | Cap | Artifacts |
| --- | --- | --- | --- | --- | --- |
| `52445207094` | push | `769242cb` | 621s | 600s | — |
| `52446522254` | push | `accd44b8` | 629s | 600s | **`total_count=0`** |
| `52437131124` | push | `89ee2c7c` | 287s | 600s | captured |
| `52419312745` | push | `f7c63a99` | 287s | 600s | captured |
| `52449308750`, later | pull_request | `a4870a0a`, later | 45–126s | 600s | captured |

The step that was killed is `Capture production route inventory` (`04:09:49Z` → `04:19:52Z`). The
`if: always()` upload step then ran and had nothing to upload.

### 2.2 The deployment was not the problem

`GET https://arkadia-qzu4.onrender.com/api/version` at pulse time:

```json
{"source_revision": "accd44b8a0afc6b77dcfea59171c41251bb1ce29",
 "revision_source": "RENDER_GIT_COMMIT",
 "revision_conflict": false}
```

That is `main` exactly. Warm responses are 0.12–0.27s; a cold first response was 3.2s. The origin
was healthy while the gate measuring it was being killed.

### 2.3 The arithmetic that explains it

Read from the pre-repair `scripts/production_runtime_probe.py`:

- A fixed deploy wait: `deadline = time.monotonic() + 420`, polling every 20s, **before** any capture.
- A 12-worker inventory of 173 GET routes with an 18s per-request timeout.
- **Sequential, unbounded retries**: every GET with no status was retried inline, one at a time.
- Job cap: `timeout-minutes: 10`.

Warm full run measured locally: **85s**. So `push` runs are marginal whenever the deploy wait is
long: 420s + inventory. And when the origin is restarting — which a push to `main` triggers — the
retries become the dominant term: 173 sequential 18s retries is ~52 minutes inside a 600s cap.

## 3. The repair

See `../pulses/PULSE-42.md` §3. In short: one declared budget (420s wait + 180s inventory reserve =
600s), a reserve the wait cannot eat, budget-checked inventory collection that names untouched routes
as untouched, bounded sequential retries, a `report["budget"]` block in every artifact, an explicit
`BUDGET_EXHAUSTED` exit code (`4`), and a job cap raised above the budget. The gate now executes its
own guard and selects it in both `paths` filters.

## 4. Proof the oracle can fail

`evidence/pulse-42/negative-controls.txt` — the pre-repair script restored and run against the new
guard: **4 failed, 2 passed**, exactly the four behaviour nodes; the two wiring nodes correctly stay
silent because the workflow was already repaired. Restored byte-identically (`sha256` recorded) and
the guard returns **6 passed**.

## 5. Proof the repaired gate reaches a verdict

Live run, exactly as the `push` gate invokes it (`GITHUB_EVENT_NAME=push`,
`GITHUB_SHA=accd44b8…`), against the canonical origin:

```text
exit=0   elapsed=34s
expected accd44b8…  observed accd44b8…  status matched
budget: declared 600s  elapsed 33.7s  remaining 566.3s  exhausted false  retries 0
openapi: 339 paths / 390 operations   GET routes probed: 173
classifications: reachable 40, protected 118, resource_not_found_route_present 6,
                 route_reachable_request_shape_rejected 9
```

`evidence/pulse-42/live-push-run.txt`, `evidence/pulse-42/live-artifact-summary.txt`.

This is the artifact the cancelled runs never produced. It is **source↔runtime consistency**:
necessary evidence of source-to-runtime agreement, not proof of correct application behaviour, and
not deployment acceptance.

## 6. Test runs

`evidence/pulse-42/test-runs.txt`. Guard **6 passed**; targeted suites **46 passed**; wiring and gate
suites **409 passed**; CP10 mutation-boundary judge **PASS**; full-suite regression recorded in
`evidence/pulse-42/regression.txt`.

## 7. Limitations — stated, not papered over

- The restarting-origin race was **not reproduced with a real deploy**. It is explained by the code's
  arithmetic and reproduced against a stub origin. What is proven is that budget exhaustion now
  yields a verdict and an artifact; what is **not** claimed is that the next slow deploy would have
  been observed without the repair.
- **No CI run exists at this head** in this record. G5 is open until the branch is pushed and its
  check-runs are read at the exact commit.
- The `push` gate is now `timeout-minutes: 15` and exits `4` on budget exhaustion, which turns the
  check red. That is intended, and it is a behaviour change for `main` the owner should see.
- G6's deployed leg is **instrumented**, not closed. G7, G8, G9 and G10 remain open, and CONTRACT-01 /
  CONTRACT-02 remain unratified, so nothing here can be `ACCEPTED`.
