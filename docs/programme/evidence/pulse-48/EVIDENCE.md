# Pulse 48 evidence — universal entity envelope

Bounded move: directive D.1 item 8 (`Universal entity contracts`). Branch
`prog/pulse-48-universal-entity-envelope-01`, stacked on pulse 47's head `4f9a4ebe` (#863);
Arkadia `main` at measurement time `3716ef77`.

## What was measured, and with what

| Evidence | Command | Result |
| --- | --- | --- |
| Contract oracle | `python3 -m pytest tests/test_platform_entity_envelope.py -q` | **36 passed** |
| Wiring guard | `python3 -m pytest tests/test_platform_entity_envelope_ci_wiring.py -q` | **9 passed** |
| Foundation acceptance (matrix + evidence node) | `python3 -m pytest tests/test_arkadia_one_foundation_acceptance.py -q` | **85 passed** |
| Gate step set | `pytest` over the six files the gate executes | **182 passed** |
| Wider platform cluster | integration proof, isolation, conformance, idempotency, error contract, identity, recovery drill | **122 passed, 2 skipped** |
| OpenAPI + architecture | `test_openapi_boundary_determinism`, `test_openapi_security_production_contract`, `tests/architecture` | **16 passed** |
| Boot code compiles | `python3 -m py_compile api/main.py` | ok |
| Mutation boundary | `scripts/cp10_mutation_boundary_policy.py --judge` on the new paths | PASS |
| Full suite | `PYTHONPATH=$PWD/archive/legacy_python pytest tests/ -q -rEf --continue-on-collection-errors` | 13F / 6548P / 33S / 2 xfailed / 1E in 427 s (dirty tree) |
| Regression vs base | same four files on `4f9a4ebe` in a detached worktree, clean trees both sides | **12 nodes identical**, `comm -3` empty, both digests `650b48ac…` |

The full-suite run began before this pulse's changes were committed, so
`tests/test_d9_offline_demonstration.py` — which asserts a clean repository — failed by
construction for its whole duration. Both of its nodes pass on the committed tree. See
`regression.txt` for the node list and why each remaining node is pre-existing.
`regression-ci.txt` records CI on the pushed head, including that `router-composition` — the gate
this pulse wired — executed its new step and passed.

No route was added and `api/main.py` was not touched.

## Negative controls

Each control plants one defect in the working tree, runs the suites, restores the file, and verifies
the restored blob by `sha256sum` against a snapshot taken before the control. The transcripts in this
directory are the verbatim `FAILED`/summary lines from those runs.

| Transcript | Planted defect | Nodes reddened |
| --- | --- | --- |
| `control-01-no-envelope-on-project.txt` | `PlatformProject.to_dict` reverted to its pre-envelope dict | 8 |
| `control-02-withheld-provenance-leak.txt` | installation publishes its actor while claiming `WITHHELD` | 3 |
| `control-03-matrix-gap-detector.txt` | `BOUND_TYPES = UNIVERSAL_TYPES` — claim the gap closed | 4 |
| `control-04-gate-step-removed.txt` | the gate's envelope step deleted, filters kept | 1 |
| `control-05-gate-filter-narrowed.txt` | step kept, both `paths` filters narrowed | 2 |

Restored blob digests (snapshot taken before the controls, re-verified after each):

```
748c535e…e85  solspire/platform_project_entity.py
c72f8d35…027  solspire/platform_product_registry.py
88a58070…1df  solspire/platform_entity_envelope.py
08738607…b53  .github/workflows/solspire-route-composition.yml
```

## A control that was itself wrong, and was corrected

The first cut of `test_the_declared_bound_types_are_exactly_the_ones_a_producer_emits` read the
entity type from the test's own fixture label instead of from the emitted payload, so control 1 left
it green while the project published no envelope at all. The oracle now reads the type from the
payload and asserts the envelope is present; control 1 was re-run and reddened it. Recorded because a
green control result is only worth what the control actually discriminates.

## What this evidence does not establish

- **Not a closed gate.** A shared envelope is not an accepted contract; CONTRACT-01 and CONTRACT-02
  remain unratified, so no deliverable can be `ACCEPTED`.
- **Not a merge and not a deployment.** The branch is a draft. No production surface was touched.
- **Not CI evidence.** CI status is a property of the pushed head and is recorded on the PR, not
  claimed here. The local numbers above are evidence about this working tree.
- **Not the whole matrix.** Seven universal entities (Organisation, Person, Asset, Resource,
  Production, Event, Deliverable) still have no contract, which is why the capability row stays
  `PARTIAL`.
