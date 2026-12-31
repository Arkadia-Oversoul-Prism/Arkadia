# Regression: this branch changes no failing/error node

Both trees run in this sandbox, same command, same dependency set, one full-suite pass each:

```
PYTHONPATH=$PWD/archive/legacy_python python -m pytest tests/ -q -rEf \
  --continue-on-collection-errors -p no:cacheprovider
```

| Tree | Result |
| --- | --- |
| `main` `3716ef77` | 14 failed, 6451 passed, 33 skipped, 2 xfailed, 1 error in 476.84s |
| this branch `6a660bca` | 14 failed, 6465 passed, 33 skipped, 2 xfailed, 1 error in 439.43s |

Failing/error **node set** (15 nodes on both), `comm -3` **empty**, `sha256` identical:

    eca4bf9fa1dfcc4cd6ab5174db83f6c59ec0feb1b74f71bcedd82482326a0157

The `+14 passed` is attributed by construction, not by inference: the only new test file in the
diff is `tests/test_programme_queue_composition.py`, and it reports **14 passed** on its own.

The 15 pre-existing nodes are unchanged debt and are not repaired here: `tests/test_autonomy.py`
(the CE-01 module-vs-package collection error, sovereign-reserved),
`tests/test_ais_w2_living_gate_grove_handoff.py::test_no_firebase_persistence_in_gate`, ten from
`tests/test_mission_lifecycle_adapter_contract.py` (they need `web/arkadia_console/node_modules`,
an environment-only condition), and the three nodes this pulse's own composition shows the *queue*
repairs (`test_openapi_boundary_determinism`, `test_openapi_security_production_contract`,
`test_arkadia_one_foundation_acceptance`).
