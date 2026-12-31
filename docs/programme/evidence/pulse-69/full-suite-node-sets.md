# Full-suite node-set comparison — `main` vs the composed queue

Both trees run in this sandbox, same command, same dependency set, one full-suite pass each:

```
PYTHONPATH=$PWD/archive/legacy_python python -m pytest tests/ -q -rEf --continue-on-collection-errors -p no:cacheprovider
```

| Tree | Result |
| --- | --- |
| `main` `3716ef77` (detached worktree) | 14 failed, 6451 passed, 33 skipped, 2 xfailed, 1 error in 476.84s |
| composed `#863`-`#883` (append-union on the register) | 16 failed, 6666 passed, 34 skipped, 2 xfailed, 1 error in 509.81s |

## Nodes that fail on `main` and pass in the composition

- `tests/test_arkadia_one_foundation_acceptance.py::test_no_row_claims_progress_without_an_executable_assertion`
- `tests/test_openapi_boundary_determinism.py::test_every_composed_operation_keeps_its_adjudicated_boundary`
- `tests/test_openapi_security_production_contract.py::test_all_composed_operations_have_adjudicated_security_boundaries`

## Nodes that pass on `main` and fail in the composition

- `tests/test_programme_register_structure.py::test_current_state_sections_are_chronological`
- `tests/test_programme_register_structure.py::test_each_pulse_is_reported_by_at_most_one_section`
- `tests/test_programme_register_structure.py::test_known_duplicates_are_exactly_the_measured_set`
- `tests/test_programme_register_structure.py::test_no_new_duplicate_heading_identifiers`
- `tests/test_programme_register_structure.py::test_the_reconciled_headings_are_the_only_ones_reassigned`

Attribute by node identity, not by count. The three repaired nodes are the gates `main` is red
on today. The five new nodes are all in one file, `tests/test_programme_register_structure.py`,
which **does not exist on `main`**: #880 (pulse 64) adds that guard and, in the same head, embeds
copies of pulses 47-63's register blocks. On `main` + #880 alone the guard passes (measured:
**12 passed**); it fails only once #863-#883 are also present, because then each of those blocks
exists twice. This is a composition-only defect: no individual pull request can observe it.
