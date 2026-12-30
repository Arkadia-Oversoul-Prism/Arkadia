# Pulse 50 evidence — membership restore

Every file here is captured output, not prose about output. Reproduction commands are in the
header of each artifact and repeated below.

## The defect, measured before any change

```
git stash push -- solspire/organisation_workspace_manager.py solspire/platform_workspace_router.py
python -m pytest tests/test_platform_membership_restore.py -q -rEf
git stash pop
```

`control-c0-prefix-tree.txt` — `16 failed, 1 passed`. The one passing node asserts a *refusal*
(an unknown `status` filter is rejected); a defect is not proven by everything failing.

## Negative controls (each restored byte-identically afterwards)

| Artifact | Mutation | Expected and observed |
| --- | --- | --- |
| `control-c1-two-active-rows.txt` | the single-`ACTIVE`-row guard removed | one node reddens, on the database's `UNIQUE constraint failed` |
| `control-c2-revocation-terminal.txt` | revocation made revivable at all three enforcement points | one node reddens |
| `control-c3-admin-separation.txt` | `ADMIN`-may-not-restore-`ADMIN` removed | one node reddens |
| `control-c4-discovery-filter.txt` | the `status` filter ignored | one node reddens |

C2 failed to redden when only the explicit `REVOKED` branch was disabled, because the rule is
enforced three times over. The recorded control disables all three; the redundancy is the property,
and a single-layer control would have proven nothing.

## Suites

| Artifact | Command | Result |
| --- | --- | --- |
| `membership-suite.txt` | `pytest tests/test_platform_membership_restore.py -q` | 17 passed |
| `recovery-drill.txt` | `pytest tests/test_platform_recovery_drill.py -q` | 10 passed |
| `foundation-suite.txt` | `pytest tests/test_arkadia_one_foundation_acceptance.py -q` | 90 passed |
| `openapi-pins.txt` | `pytest tests/test_openapi_boundary_determinism.py tests/test_openapi_security_production_contract.py -q` | 5 passed |
| `gate-guards.txt` | the six workflow/wiring guards, `-q` | 425 passed |
| `architecture.txt` | `pytest tests/architecture -q` | 11 passed |

## Regression comparison

`cluster-base-tree.txt` and `cluster-branch-tree.txt` are the same `-k` selection run on
`origin/prog/pulse-49-organisation-entity-01` (in a detached worktree) and on this branch.
`node-set-comparison.txt` carries both failing/error node sets and `comm -3`.

* base: `1 failed, 1410 passed, 14 skipped, 1 error`
* branch: `1 failed, 1429 passed, 14 skipped, 1 error`
* failing/error node sets: **identical**, `sha256 b8e10be95db54a1f833acb84ae24f8c062c867769c02b5c27a7d91274e9d01c6`

The `+19` is attributed by collection, not by the delta: `tests/test_platform_membership_restore.py`
collects 17 nodes, and `tests/test_arkadia_one_foundation_acceptance.py` collects 88 → 90 (the new
recovery node plus the new route's anonymous-caller parametrization). 17 + 2 = 19.

The two nodes in the identical failing set are pre-existing and not attributable: the CE-01
`weaver.autonomy` collection error (sovereign-reserved), and
`test_mission_lifecycle_adapter_contract.py::test_a_verification_verdict_marks_verify_done`, which
needs `web/arkadia_console/node_modules/typescript` and fails on a missing compiler binary in this
sandbox.

## Mutation boundary

```
printf 'tests/test_platform_membership_restore.py\nsolspire/platform_workspace_router.py\nsolspire/organisation_workspace_manager.py\n' \
  | python scripts/cp10_mutation_boundary_policy.py --judge
```

`Mutation boundary PASS` (exit 0). The new test file is admitted by the existing `tests/…` rule; no
allowlist edit was needed.
