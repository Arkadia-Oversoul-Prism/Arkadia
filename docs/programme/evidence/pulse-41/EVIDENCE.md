# Pulse 41 evidence

Measured 2026-12-29T09:35:00Z. Branch `feat/platform-project-entity-01`, base
`7f6f8195` (PR #855 / pulse 39). Nothing here is a merge, a deployment or an acceptance.

| Artifact | What it proves |
| --- | --- |
| `route-table.txt` | The seven project operations are published on the platform router, and five of them are idempotency-wrapped. Derived from the live router object. |
| `openapi-fixture-diff.txt` | The boundary re-pin is **additions only**: `git diff --numstat` = 56 insertions, 0 deletions. |
| `negative-controls.txt` | Each detector bites, and each file was restored byte-identically (sha256 recorded). |
| `composition.txt` | The whole Arkadia queue composes: 2 documentation-line conflicts, 170 passed on the resolved tree. |
| `regression.txt` | Full-suite failing/error node set is identical to the base tree. |

## Regression fingerprint

`PYTHONPATH=$PWD/archive/legacy_python python -m pytest tests/ -q -rEf --continue-on-collection-errors`

| Tree | Result | Failing/error nodes |
| --- | --- | --- |
| base `7f6f8195` | 11 failed, 6351 passed, 35 skipped, 2 xfailed, 1 error | 12 |
| branch `25c74f10` | 11 failed, 6376 passed, 34 skipped, 2 xfailed, 1 error | 12 |

Node-set sha256 **identical on both**: `650b48ac3baa340eca56a181937fde64d1ca33112eb06a7d6f0d7bdc41557d3c`.
`comm -3` between the two sorted lists is empty.

`--collect-only` 6398 -> 6422 = **+24** nodes, which is exactly the 15 in
`tests/test_platform_project_entity.py` plus the 9 the foundation acceptance module gains
(7 anonymous-caller parametrizations + 2 journeys). The +25 passed / -1 skipped split
contains one skip that became a pass; it is **not attributed** to this diff, and it cannot
mask a regression because no node moved into the failing/error set.

## Suite results on the branch

- `tests/test_platform_project_entity.py` — 15 passed
- `tests/test_arkadia_one_foundation_acceptance.py` — 66 passed, 1 skipped
- platform + architecture regression (8 modules) — 137 passed, 2 skipped
- `tests/test_openapi_boundary_determinism.py` + `tests/test_openapi_security_production_contract.py` — 5 passed

The single skip is pre-existing and already recorded in register §0.6: the
"Error handling, observability and recovery" row still declares a gap its own detector
reports closed, so it skips with "promote to PRESENT with evidence".
