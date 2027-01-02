# Gate hygiene — a baseline collection error must not manufacture a regression

Pulse 118 of the Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001).
Evidence record for PR #941. Branch `gate-hygiene/provider-routing-uncollected-baseline-01`,
stacked on `fix/ao-integrity-01-composed-landing` (#933).

Everything below is a measurement made in this pulse. Nothing here is a merge, a
deployment, or an acceptance.

## 1. State reconstructed before any work

| Repository | `main` | Observed |
| --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `c49f6e6d…` | does **not** import; `provider-routing` red |
| `Arkadia-Oversoul-Prism/church-media-os` | `93acb10f…` | green (`validate`, `Typecheck, lint, tests, build`) |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `8c6c6ac8…` | red (`validate`, `validate-and-test`) — claimed by open Farm OS PRs |

`main` stops at pulse 105; pulses 106–117 exist only on open draft PRs. The
highest-ranked blocker (rank 3, broken build pipeline) is therefore **claimed and
BLOCKED on human merge**, not open. Per the directive, the pulse selects the next
independent eligible move.

## 2. Independent verification of the adjudicated repair (#933)

- `python -c "import api.main"` on #933's tree (`1b04b5a6`) → `PR933 IMPORT OK`.
  The composed repair does restore import.
- #933's head has **moved** since pulse 114 recorded it: that evidence was measured
  at `0d0610a3` ("24/24 success"); the live head is `1b04b5a6` and is **UNSTABLE**
  — 21 pass, 1 fail. Evidence binds to a revision, so the older green claim does not
  transfer.

## 3. A competing repair is provably incomplete

`#927` restores import but leaves `record_event` referencing an undefined
`_events`. The repository's own guard
(`tests/test_python_global_reference_integrity.py`, #720) catches it:

```
FAILED tests/test_python_global_reference_integrity.py::test_no_tracked_module_references_an_undefined_global
  solspire/platform_workspace_router.py: _events
```

So "#927 is subsumed by #933" is not a judgement call: #927 is **non-landable on
its own tree**. This corroborates pulse 114 by a different oracle.

A proposed new guard for this class was **not** written — the guard already exists.
Recording the negative result, because "no new work needed" is the correct finding.

## 4. The defect repaired here

`provider-routing` on #933 head `1b04b5a6` (run `53291204689`, job `165035832230`)
reported `FAIL — 3 newly failing node(s)`. The gate compares failing/error node
**ids** by set difference, but pytest reports a collection error against the
**file**. A module the baseline could not import therefore contributes no per-node
ids, and the set difference read that absence as "passed in the baseline".

The same module was consequently reported in two contradictory buckets:

```
resolved      : tests/test_kernel_plan_perimeter.py
resolved      : tests/test_forge_openapi_security_boundary.py
newly_failing : tests/test_kernel_plan_perimeter.py::test_agent_spawn_requires_auth
newly_failing : tests/test_kernel_plan_perimeter.py::test_plan_execution_authenticated_reaches_executor
newly_failing : tests/test_forge_openapi_security_boundary.py::test_forge_uses_the_declared_sovereign_header_not_a_body_secret
```

Baseline 311 nodes / candidate 20; **35** baseline modules were un-collectable
(file-level `ERROR`). The three flagged nodes are authorization-boundary tests and
**pass in isolation** on the same tree (`8 passed`).

## 5. Repair and its evidence

Classification: nodes belonging to an un-collectable baseline module are
`uncomparable`; `FAIL` if a real regression exists, else `INCONCLUSIVE` (exit 2,
fail-closed), else `PASS`.

Replaying #933's recorded id sets through both implementations:

| Implementation | Verdict | `newly_failing` | `uncomparable` |
| --- | --- | --- | --- |
| pre-fix (#933 head) | FAIL (exit 1) | 3 | 0 |
| post-fix (this branch) | INCONCLUSIVE (exit 2) | 0 | 3 |

Controls `tests/test_provider_routing_gate.py`: **28 passed** (24 before, +4).

Live negative control: `uncollected = set()` in the real script reddens 3 nodes;
restored byte-identically, 28 passed again. Three of the four new controls are the
negative controls — a regression in a collectable module still fails, a module that
stops collecting still fails, and a populated regression bucket outranks
`uncomparable`.

Selection: `provider-routing.yml` names `scripts/**` and the gate's test file in
`paths` and is dispatchable, so the change is judged by the gate it repairs.
`printf <evidence path> | python scripts/cp10_mutation_boundary_policy.py --judge`
→ PASS.

## 6. Full-suite measurement on the repair tree

`PYTHONPATH=<tree>/archive/legacy_python python -m pytest tests/ -q -rEf
--continue-on-collection-errors` on #933's tree (`1b04b5a6`):

```
11 failed, 7062 passed, 43 skipped, 2 xfailed, 1 error in 526.06s
```

12 failing/error nodes, and **none of them is one of the three the CI gate
flagged**:

- `ERROR tests/test_autonomy.py` — the CE-01 module-vs-package collision, reserved
  to the sovereign and pre-existing;
- 10 × `tests/test_mission_lifecycle_adapter_contract.py` — the documented
  environment-only class (needs `web/arkadia_console/node_modules/typescript`);
- 1 × `tests/test_ais_w2_living_gate_grove_handoff.py::test_no_firebase_persistence_in_gate`.

So the three nodes are not reproduced here: they pass in isolation (8 passed) and in
the full local run. CI's 20 nodes vs this 12 is an environment delta at the same
tree, not a divergence in the code — and it does not change the repair, which
addresses the gate's *classification*, not the nodes' outcomes.

## 7. What this does not do

- It does not make #933 green. The baseline must be **re-derived from a revision
  that imports** (the last one is `5727edfe`, #917's parent). That replaces the
  recorded baseline record and is a separate, human-authorised move.
- It does not merge, deploy, or accept anything. #941 is a draft.
- The full-suite figure above is this sandbox's environment; it is not a CI count
  and is not comparable to CI's node set without normalising by node identity.
