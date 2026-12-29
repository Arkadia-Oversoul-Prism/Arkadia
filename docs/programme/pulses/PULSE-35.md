# Pulse 35 — the route-composition gate selected a contract it executed in neither filter

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 35
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — verification-pipeline integrity
**Directive section J report:** section 8

---

## 1. Pulse-start re-verification

Every inherited claim was re-measured, not carried over.

| Claim inherited from pulse 34 | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `d9985523` | `git ls-remote`, `git fetch` | **advanced** twice: `d9985523` → `89ee2c7c` (#845 performance lane, #847 transmissions perf) |
| Arkadia holds 2 open PRs (#844, #845) | `gh pr list --state open` | **stale** — **0** open. #844 and #845 both merged. |
| Media OS `main` = `f53fe438`, 8 drafts | `git ls-remote`, `gh pr list` | **confirmed** — 8 drafts (#12–#19) |
| Farm OS `main` = `241ae03c`, 4 drafts | same | **confirmed** — #7, #11, #12, #13 |
| `trigger-coverage` red on `main` | `commits/<full sha>/check-runs` at `89ee2c7c`, then local reproduction | **confirmed as a tree defect** — see §2 |

`main` advanced between the pulse-34 record and this pulse's start, so pulse 34's `NEXT PULSE` was
re-read rather than assumed: it named exactly this repair (`solspire-route-composition.yml`'s `paths`
filter). Nothing in pulse 34's record was contradicted.

**Check-run reading hazard, stated because it changes the result.** At `89ee2c7c` the check-runs
report **12 success + 1 skipped (`validate-workflow`)** and `trigger-coverage` is **absent**, because
`ci-gate-trigger-coverage.yml` is path-filtered to `tests/**` and `.github/workflows/**` and #847
touched neither. The red is real but only observable at a revision that selects the gate — at
`d9985523` it is `failure` (run `52419399685`). An absent check is not a passing check, and a green
`main` HEAD does not mean `main` is green.

## 2. Move selection

Directive §F ranking applied to the measured blockers:

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security / data-integrity policy: non-human caller identity, entitlement source, rate limits | No — owner decision |
| 2 | CONTRACT-01 / CONTRACT-02 unratified | No — owner decision |
| 3 | **Verification pipelines — `trigger-coverage` red on `main`** | **Yes, and repaired** |
| 4 | Missing universal capability (platform-owned project / task / approval projection) | Needs a design decision |
| 5 | Integration contracts — the **deployed** leg for both adapters | Blocked on deployment authority |
| 6 | Product acceptance suites tied to the domain lists | Yes, but larger than one pulse |
| 7 | Adapter runbook / recovery procedure | Yes |

Rank 3 was selected: it is a broken verification pipeline, it is dependency-free, and it is the
defect pulse 34 explicitly handed forward. It is also the cheapest kind of blocker to leave standing
by accident, because the gate that would report it is the gate that is misfiring.

## 3. The bounded move

**Make the route-composition gate select the contract it executes.**

### 3.1 The defect

`solspire-route-composition.yml` runs five test files in five steps. Its `paths` filters named four of
them plus `solspire/**`, `scripts/production_runtime_probe.py` and itself. The fifth step —

```yaml
      - name: Platform workspace payload contract (CONTRACT-02 §5.2)
        run: python -m pytest tests/test_platform_workspace_payload_contract.py -q
```

— executes `tests/test_platform_workspace_payload_contract.py`, and **neither** the `pull_request`
nor the `push` filter selected it. A change to that contract therefore triggered no gate anywhere:

```text
AssertionError: a workflow executes a test file that its paths filter does not select, so a
change to that file is never judged by the gate that runs it:
  solspire-route-composition.yml [pull_request]: 1 omitted
      tests/test_platform_workspace_payload_contract.py
  solspire-route-composition.yml [push]: 1 omitted
      tests/test_platform_workspace_payload_contract.py
```

`grep -rn test_platform_workspace_payload_contract .github/workflows/` returned exactly two lines,
both inside that one file — a step and a comment. There was no other execution site, so the
contract had no selection surface at all.

### 3.2 The repair

One path added to each of the two filters, with the provenance in a comment. Two inserted lines of
YAML plus comment; no Python change; `api/main.py` untouched.

### 3.3 Why no second detector was added

`tests/test_gate_filter_selection.py` already states execution-implies-selection over the **whole**
tracked workflow corpus, and `ci-gate-trigger-coverage.yml` executes it while selecting
`.github/workflows/**`. That guard is what caught this defect, and it will catch the next one.

Adding a local copy of the same invariant inside `test_solspire_route_composition_ci_wiring.py` was
considered and **rejected**: a second detector for one property drifts from the first, so the two can
disagree about the same tree — the defect this repository has recorded more than once (the CP10
allowlist had two copies; the workflow mirror disagreed with the policy module). The existing global
guard is the single oracle, and it is already wired to a gate a workflow change selects.

## 4. Observed results

| Measurement | Tree | Result |
| --- | --- | --- |
| The failing guard suite | clean worktree at `89ee2c7c` | **2 failed, 414 passed** — exactly the two nodes above |
| The failing guard suite | this branch | **416 passed** |
| The route-composition gate's own five suites | this branch | **100 passed, 1 skipped** |

The `+2` is not a mystery: the suite's node count is unchanged at 416 (414 + the 2 that now pass —
the per-workflow node was already parametrized over this workflow). No node was added, so nothing has
to be attributed to a collection delta.

## 5. Negative and positive controls

| Control | What was done | Outcome |
| --- | --- | --- |
| NC-1 (live, on the real workflow) | the two added `paths` entries removed from the real file | **2 failed, 67 passed** — exactly `test_no_workflow_omits_a_test_file_it_executes` and `test_executed_files_are_selected_or_the_workflow_is_unfiltered[solspire-route-composition.yml]` |
| NC-1 restore | `cp` back from the pre-edit copy | byte-identical (`sha256 357dddab1caafe3668479c3176bbe5cc37fbc401d886c32a8c90d57c7351f026`), **69 passed** |
| PC-1 (positive) | drive the guard's own `_selects_path` / `_executed_named_tests` against the repaired file | `pull_request selects payload contract: True`, `push ...: True`, `omits: []` for both events |

NC-1 bites on the real file rather than a synthetic fixture, so it proves the detector reads this
workflow. PC-1 is the control that distinguishes a working selection from a filter that merely
*looks* extended.

## 6. Tests

| Command | Result |
| --- | --- |
| `pytest tests/test_ci_gate_trigger_coverage.py tests/test_ci_gate_trigger_coverage_ci_wiring.py tests/test_gate_filter_selection.py tests/test_workflow_pr_base_selection.py tests/test_workflow_default_branch_monitoring.py -q` | **416 passed** (was 2 failed / 414 passed at `89ee2c7c`) |
| `pytest tests/test_solspire_route_composition.py tests/test_platform_workspace_payload_contract.py tests/test_solspire_route_composition_ci_wiring.py tests/test_arkadia_one_foundation_acceptance.py tests/test_arkadia_one_foundation_ci_wiring.py -q` | **100 passed, 1 skipped** |
| every test file that reads the workflow corpus (`grep -rln "github/workflows\|WORKFLOWS" tests/*.py` → 50 files) | see `evidence/pulse-35/workflow-corpus-guards.txt` |
| `printf … \| python scripts/cp10_mutation_boundary_policy.py --judge` | `PASS` — all three touched paths admitted |

Evidence: `docs/programme/evidence/pulse-35/`.

## 7. Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 Architecture | PARTIAL | PARTIAL — unchanged; a filter selects an existing gate, no boundary moves |
| G2 Implementation | PARTIAL | PARTIAL — unchanged |
| G3 Security | PARTIAL, open | PARTIAL — no change; this pulse closed a *selection* gap, not a security control |
| G4 Testing | PARTIAL | PARTIAL, advanced — the payload contract is now judged by a gate on any change to it |
| G5 CI | **RED on `main`** (`trigger-coverage`) | green at the PR head (§9); `main` goes green only on a human merge |
| G6 Integration | PARTIAL | PARTIAL — unchanged |
| G7 / G8 / G9 / G10 | OPEN | OPEN — no authorised identity, no runbook, no acceptance, no deployment |

**No programme gate was closed by this pulse.** A repaired CI filter is not a capability, and this
record does not claim otherwise.

## 8. Directive §J report

- **PROGRAMME:** Arkadia Ecosystem Integration Programme
- **PULSE:** 35
- **SANDBOX:** fresh session, 2026-12-29
- **DELIVERABLE:** Arkadia One (Deliverable 1) — verification-pipeline integrity
- **REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
- **BASE SHA:** `89ee2c7c1071a4e00c4f6f7833a81a7ada1ef6bc` (`origin/main`)
- **FINAL SHA:** `55208bdc` (the repair commit; the record commit is a later head, §9)
- **BOUNDED MOVE:** select `tests/test_platform_workspace_payload_contract.py` in both `paths` filters
  of `solspire-route-composition.yml`, the gate that already executes it
- **IMPLEMENTATION:** 2 added filter entries + provenance comments in one workflow file; no code change
- **TESTS:** §6
- **CI:** §9
- **PR:** draft, `fix/route-composition-selects-what-it-executes-01`
- **EVIDENCE:** `docs/programme/evidence/pulse-35/`
- **GATES CLOSED:** none in the programme's vocabulary
- **GATES OPEN:** G3 (partially), G6 (deployed leg), G7, G8, G9, G10; CONTRACT-01/02 unratified
- **BLOCKERS:** contract ratification; merge decisions on the 12 product drafts; a deployment
  observation for G6; the `runtime-revision-identity` flake noted in §10
- **NEXT PULSE:** rank §2 again against the tree that exists after this merges. The two standing
  technical candidates are (a) the platform-owned project / task / approval projection (needs a
  design decision, rank 4) and (b) the adapter runbook and platform recovery procedure (rank 7,
  dependency-free). Prefer (b) unless a design decision on (a) is available, because (b) closes a
  Gate-8 requirement that has no owner.
- **AUTHORITY REQUIRED:** merge of this PR; ratification of CONTRACT-01/02; deployment and
  acceptance; any decision on non-human caller identity or rate-limit policy
- **STATUS:** COMPLETE (bounded move), programme not complete

## 9. CI at the exact head

PR **#848**, head `55208bdcec8321b3dffa141a7f16048fa3a57319` (base `main` `89ee2c7c`): **10/10
check-runs `success`** — `evidence/pulse-35/ci-at-head.txt`.

| Check | Result |
| --- | --- |
| `trigger-coverage` | **success** — the repaired invariant, judged by the gate it repairs |
| `router-composition` | **success** — the gate selects itself, because the branch touches `.github/workflows/**` |
| `Full-history secret scan`, `root-doc-deployment-host`, `verdict-step-integrity`, `provider-forensics` | success |
| `native-arkadia-golden-workflow`, `beta-beta-01-english`, `beta-beta-02-hausa`, `bundle-beta-evidence` | success |

**`native-arkadia-golden-workflow` failed on its first attempt and passed on re-run.** The failure was
`ModelUnavailable: N-ATLaS Gradio runtime error: provider emitted error event with null/empty data
(event_id=d389e7258c564510bc1c88ca65de4f83, raw_data='null', events=['error'])` — the live external
model, not the tree. It is intermittent across branches and revisions (10 of its last 12 runs
succeeded, including two failures at unrelated heads), and this branch touches a `paths` filter and two
documents, so it cannot cause a provider event. Recorded as a re-run rather than as a pass on the first
observation.

This section describes head `55208bdc`. The commit that adds this record is a later head; its own
checks are read separately and are not claimed here.

## 10. Limitations — not claimed

- **`main` is not green yet.** The repair is on a branch. Until a human merges, `main` at `89ee2c7c`
  still carries the omission, and the fix is a claim about the branch, not about `main`.
- **`runtime-revision-identity` ("Deployed revision is the pushed revision") failed at `d9985523`**
  and passed at `89ee2c7c`. That is one observation of a flake, not a diagnosis; this pulse did not
  investigate it and does not claim it is resolved.
- **The filter is still a hand-maintained list.** The repair makes this gate's list complete; it does
  not make it self-maintaining. Executing the derived domain directly (one committed runner script)
  would remove the class, and that widens an execution surface, so it is a separate bounded move.
- No merge, no deployment, no production data, no credential change, no acceptance.
