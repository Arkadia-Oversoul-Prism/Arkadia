# PULSE-42 — the runtime-observation gate could not reach a verdict

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Deliverable:** Arkadia One (universal operating foundation) — the verification substrate
**Date:** 2026-12-29
**Base revision:** `Arkadia-Oversoul-Prism/Arkadia` `main` `accd44b8a0afc6b77dcfea59171c41251bb1ce29`
(re-read with `git ls-remote` at pulse start)
**Branch:** `fix/runtime-probe-verdict-budget-01`
**Authority:** none exercised. No merge, no deployment, no production mutation, no credential
change, no acceptance.

---

## 0. Why this pulse is numbered 42

Pulse records 36–39 live on unmerged branches (`#852`, `#853`, `#854`, `#855`) and `#857` labels
itself **pulse 41**. No repository artefact, branch or pull request claims **pulse 40**: the recent
closed-PR inventory contains no unmerged pulse-40 work, and `git ls-remote --heads` carries no
pulse-40 branch. The gap is recorded rather than filled by renumbering anyone's work. This pulse is
the forty-second authored, so it is `PULSE-42`; `PULSE-40` stays **unaccounted**, which is a fact
about the record, not a defect this pulse repairs.

## 1. State reconstruction (before any change)

| Repository | `main` at pulse start | Checks at that `main` | Open PRs |
| --- | --- | --- | --- |
| `Arkadia` | `accd44b8` | 14 `success`, 1 `skipped`, **1 `cancelled`** | 7 drafts: #851–#857 |
| `church-media-os` | `df3dd60d` | **`failure`** ×2 (`Typecheck, lint, tests, build`; `validate`) | #20 (pulse 37's repair) |
| `rhema-farm-os` | `f8e10472` | **`failure`** ×2 (`validate-and-test`; `validate`) | #14 (pulse 38's repair) |

Ranked against the directive's blocker order (§F), and the reason each candidate was **not** taken:

| Rank | Blocker | Disposition |
| --- | --- | --- |
| 1 | Credential **write** authorization (F-1) and credential **read** authorization (F-1b) | **In flight** — #852 and #856 implement them. A new slice would duplicate reviewed work. |
| 3 | Both product `main` branches are red | **In flight** — #20 (Media, seven files the #19 merge discarded) and #14 (Farm, proof script never compiled). |
| 3 | **The runtime-observation gate produced no verdict** on the last two `main` pushes | **Unrepaired, eligible.** Taken. |
| 4 | Eight of ten universal entities have no contract (`Task`, `Asset`, `Resource`, `Production`, `Approval`, `Deliverable`, `Person`, shared envelope) | Blocked on contract ratification (human) and #857 is in flight on the platform router. |

The one `cancelled` check-run in an otherwise green `main` is what the pulse opened on. A cancelled
check is not a passing check: it carries no verdict and, as §3 shows, no artifact.

## 2. The defect, measured

`.github/workflows/canonical-render-runtime-probe.yml` is the gate that observes the canonical
deployment. On the two most recent pushes to `main` it completed **`cancelled`**:

| Run | Event | Head | Duration | Cap | Artifacts |
| --- | --- | --- | --- | --- | --- |
| `52445207094` | push | `769242cb` | **621s** | 600s | — |
| `52446522254` | push | `accd44b8` | **629s** | 600s | **`total_count=0`** |
| `52437131124` | push | `89ee2c7c` | 287s | 600s | captured |
| `52419312745` | push | `f7c63a99` | 287s | 600s | captured |
| `52449308750` and later | pull_request | `a4870a0a` and later | **45–126s** | 600s | captured |

Step table of `52446522254`: step 5 (`Capture production route inventory`) began
`04:09:49Z` and was `cancelled` at `04:19:52Z`; step 6 (`Upload live HTTP/OpenAPI evidence`,
`if: always()`) then ran and found nothing. Full capture: `evidence/pulse-42/cancelled-run.txt`.

Three measurements establish the cause. All are local, read-only, and reproducible:

1. **The inventory is cheap when the origin is warm: 85s** end to end (`accd44b8` tree, PR mode).
2. **The deploy wait is a fixed 420s** (`deadline = time.monotonic() + 420`, polling every 20s) and
   runs *before* the inventory, with no accounting of what the 600s job cap leaves behind.
3. **The retry loop was sequential and unbounded**: every GET whose first attempt returned no status
   was retried one at a time, inline, each up to the 18s socket timeout. When the origin is
   restarting — which is exactly what a push to `main` triggers — 173 sequential 18s retries are
   ~52 minutes of work inside a 600s cap.

So `push` runs are structurally marginal: 420s of waiting plus an inventory that degrades precisely
when the deployment it is measuring is restarting. The 287s pushes fit; the 621s and 629s pushes did
not. **The gate's own failure mode is silence**, and `cancelled` is indistinguishable from "the gate
never ran" — the same class this programme recorded at pulse 35 for an absent `trigger-coverage`
check.

**The deployment was not the problem.** The canonical origin was serving
`source_revision = accd44b8a0afc6b77dcfea59171c41251bb1ce29` — identical to `main` — while the gate
that exists to observe it was being killed.

## 3. The bounded move

Make the observation gate reach a verdict inside its own declared budget, and make
budget exhaustion an explicit verdict with an artifact instead of a silent kill.

`scripts/production_runtime_probe.py`:

- One declared budget, env-overridable: `ARKADIA_PROBE_DEPLOY_WAIT_SECONDS` (420) +
  `ARKADIA_PROBE_INVENTORY_RESERVE_SECONDS` (180) = **600s**. The deploy wait is bounded by *both*
  its own budget and the inventory's reserve, so waiting for a deployment can never starve the
  capture that exists to observe it.
- The report skeleton is built before the wait, so a capture that finds the budget already gone can
  still write `production-route-inventory.json` and exit `4` (`BUDGET_EXHAUSTED`).
- The inventory loop checks the remaining budget before collecting each future. Routes the budget
  does not reach are recorded as `probe: "not_probed_budget_exhausted"` /
  `classification: "not_probed"` — named as untouched, with a limitation stating they are **not
  evidence of absence**.
- Sequential retries are bounded by a remaining-budget floor (45s) **and** a hard count (40), so a
  restarting origin cannot multiply into the job cap.
- `report["budget"]` records declared/elapsed/remaining/exhausted/phase/retries in every artifact,
  including the two pre-existing `BLOCKED` exit-2 paths.
- Exit codes: `0` CAPTURED · `2` BLOCKED (no OpenAPI) · `3` deploy identity not observed ·
  **`4` BUDGET_EXHAUSTED (partial capture, artifact present)**. A partial capture never reports as a
  pass and always leaves evidence.

`.github/workflows/canonical-render-runtime-probe.yml`:

- `timeout-minutes: 10` → **`15`**, above the 600s declared budget, so the cap can no longer kill a
  capture that is about to produce a verdict.
- The two budget values are declared in the job `env`, so the workflow states the numbers the code
  uses instead of leaving them implicit.
- The gate now **executes its own guard** (`tests/test_production_runtime_probe_budget.py`) and
  selects it in both `paths` filters.

## 4. Tests

`tests/test_production_runtime_probe_budget.py` — six nodes, driving the **real script** as a
subprocess against a local stub origin over HTTP. Nothing is mocked: the stub speaks HTTP, the
script's own arithmetic decides when it stops, and the assertions are about the exit code and the
artifact the process leaves behind.

| Node | Property |
| --- | --- |
| `test_an_exhausted_budget_still_emits_a_verdict_and_an_artifact` | exit `4`, artifact written, untouched routes named, no route reported as absent |
| `test_a_cold_origin_during_the_deploy_wait_still_leaves_an_artifact` | a stalled revision probe yields exit `4` + artifact, not a job-cap kill |
| `test_the_deploy_wait_is_bounded_by_its_own_budget` | wait stops at its budget, reserve survives, capture still runs, exit `3` |
| `test_a_matched_deployment_is_reported_as_matched` | positive control: the wait still recognises the revision it waits for |
| `test_the_job_cap_leaves_room_above_the_declared_probe_budget` | cap > budget, budget read from the workflow's own `env` |
| `test_the_gate_selects_and_executes_its_own_guard` | a guard no gate executes is decoration |

Live negative control (the pre-repair script restored, workflow unchanged): **4 failed, 2 passed**
— exactly the four behaviour nodes, with the two wiring nodes correctly silent because the workflow
was already repaired. Restored byte-identically (`sha256` recorded in `evidence/pulse-42/`) and the
guard returns **6 passed**. Full matrix: `evidence/pulse-42/negative-controls.txt`.

### 4.1 A defect CI found in this change, and its repair

The gate could not execute the guard added by this pulse. Run `52499662305` at head `462c009c` failed
step 4 (`Judge the served-asset manifest detector`) with a **collection error**, not an assertion
failure:

```text
tests/test_production_runtime_probe_budget.py:30: in <module>
    import yaml
E   ModuleNotFoundError: No module named 'yaml'
Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!!!!!!!!!
```

The guard reads the workflow to assert the wiring invariants and uses `PyYAML`, as the repository's
other wiring guards do; the probe job's step installed **only** `pytest`. So the step that was
supposed to judge the gate aborted before running a single node — the same "a guard no gate executes
is decoration" class this pulse is about, in its dependency form, and caught by CI rather than by the
local sandbox (which has `pyyaml` installed for other guards).

The repair adds `pyyaml` to that install line. It fails **closed**: an absent dependency is a
collection error and a red step, never a silent pass. Reproduced faithfully in a clean virtualenv
with only the two declared packages:

```text
$ /tmp/venv-ci/bin/python -m pytest tests/test_served_asset_manifest.py       tests/test_production_runtime_probe_budget.py -q
23 passed in 16.24s
```

This is why G5 is recorded as open until the exact head is green: a local suite that passes under a
richer dependency set is not evidence that the gate can run it.

Also run: `tests/test_served_asset_manifest.py`, `test_deployment_guide_truth.py`,
`tests/architecture` → **46 passed**; `test_gate_filter_selection.py`,
`test_ci_gate_trigger_coverage.py`, `test_gate2_production_observation.py`,
`test_workflow_injection_boundary.py` → **409 passed** (the new `paths` entry and the new test file
break neither filter symmetry, trigger coverage, nor the injection boundary).
`python scripts/cp10_mutation_boundary_policy.py --judge` → **PASS** for all touched paths.

## 5. Live proof, against the canonical origin

The repaired probe run exactly as the `push` gate runs it, with `GITHUB_EVENT_NAME=push` and
`GITHUB_SHA=accd44b8…`:

```text
exit=0   elapsed=34s
deployment_identity: expected accd44b8…  observed accd44b8…  status matched
budget: declared 600s  elapsed 33.7s  remaining 566.3s  exhausted false  retries 0
openapi: 339 paths / 390 operations    GET routes probed: 173
classifications: reachable 40, protected 118,
                 resource_not_found_route_present 6, route_reachable_request_shape_rejected 9
```

Capture: `evidence/pulse-42/live-push-run.txt`, `evidence/pulse-42/live-artifact-summary.txt`.

This is the evidence the cancelled runs never produced. It is **source↔runtime consistency**, which
is necessary and not sufficient: it is not application correctness and it is not acceptance.

## 6. What this pulse did NOT establish

- **The restarting-origin race was not reproduced live.** The two cancellations are explained by the
  code's arithmetic and reproduced with a stub, not by re-running a real deploy. What is proven is
  that budget exhaustion now yields a verdict and an artifact; what is *not* claimed is that the
  next slow deploy would have been observed without the repair.
- **No CI run exists at this head.** G5 is open until the branch is pushed and its checks are read at
  the exact commit; local passes are not CI evidence.
- **The `push` gate is now `timeout-minutes: 15`.** A run that exhausts its 600s budget exits `4` and
  turns the check red. That is intended — a deployment not observed within budget is a real result —
  but it is a behaviour change for `main` that the owner should see before merging.
- G6's deployed leg is **instrumented**, not closed: the probe observes the canonical origin, and the
  observation is not production acceptance.
- No authorised identity exercised a product workflow (G7 open); no adapter runbook or recovery
  procedure exists (G8 open); nothing was merged, deployed, or commissioned (G9/G10 human).

## 7. Section J report

```text
PROGRAMME:  Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
PULSE:      42
SANDBOX:    fresh OpenHands sandbox, 2026-12-29
DELIVERABLE: Arkadia One — verification substrate
REPOSITORY: Arkadia-Oversoul-Prism/Arkadia
BASE SHA:   accd44b8a0afc6b77dcfea59171c41251bb1ce29
FINAL SHA:  this branch head (recorded in the pull request)
BOUNDED MOVE: make the canonical runtime-observation gate reach a verdict inside a
            declared budget, and make budget exhaustion an explicit verdict with an
            artifact rather than a cancelled job with none
IMPLEMENTATION: scripts/production_runtime_probe.py (budget accounting, bounded retries,
            partial-capture verdict, exit 4, budget block in every artifact);
            .github/workflows/canonical-render-runtime-probe.yml (cap 10->15 min,
            declared budgets, executes its own guard, selects it in both filters);
            tests/test_production_runtime_probe_budget.py (6 nodes);
            docs/programme record + evidence
TESTS:      guard 6 passed; live negative control 4 failed/2 passed, restored and 6 passed;
            targeted 46 passed; wiring/gate suites 409 passed; CP10 judge PASS
CI:         none at this head yet — pushed after recording (G5 open)
PR:         this branch opens a draft; merge is human-only
EVIDENCE:   docs/programme/evidence/pulse-42/
GATES CLOSED: G1 (no new layer edge, api/main.py untouched), G2 (implementation exists),
            G4 (tests)
GATES OPEN: G5 (no exact-head CI yet), G6 deployed leg (instrumented, not closed),
            G7, G8, G9 (human), G10 (human)
BLOCKERS:   contract ratification (human) gates every ACCEPTED state; #852/#856 security lane
            and #20/#14 product repairs all await human merge
NEXT PULSE: compose the seven-draft Arkadia queue (pulses 36-39 records + register appends)
            into one exact head, as #855 recommends and #857 measured
AUTHORITY REQUIRED: merge of this branch; ratification of CONTRACT-01/02; acceptance
STATUS:     PARTIAL  (implemented + tested; CI at head not yet observed; unmerged)
```
