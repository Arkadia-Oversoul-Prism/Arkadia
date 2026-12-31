# Pulse 49 — regression measurement

One full-suite pass per pulse is the contract, so the baseline is a **targeted re-run of the
pre-existing failing files at base `a2e25f05` in a detached worktree**, not a second full pass.

## 1. Full suite on the committed branch tree (`845a7b40`, clean tree)

```
PYTHONPATH=$PWD/archive/legacy_python \
  python -m pytest tests/ -q -rEf --continue-on-collection-errors
```

`12 failed, 6569 passed, 33 skipped, 2 xfailed, 8 warnings, 1 error in 433.84s (0:07:13)`

Transcript: `full-suite-845a7b40.txt`. Failing/error node set (13 nodes):
`nodes-full-run-845a7b40.txt`.

## 2. Of those 13, exactly one was attributable to this pulse

`tests/test_openapi_boundary_determinism.py::test_every_composed_operation_keeps_its_adjudicated_boundary`

The pin held a **411**-operation inventory and the pulse adds three operations, so the assertion read
`assert 414 == 411`. That is the pin working as designed: "adding an operation is a deliberate act:
regenerate this fixture and review the diff."

Regenerated as **additions only**, measured before writing:

| | |
| --- | --- |
| live operations | 414 |
| pinned operations | 411 |
| **added** | `GET /organisations`, `GET /organisations/{organisation_id}`, `PATCH /organisations/{organisation_id}` |
| **removed** | none |
| **changed classification** | none |

All three are `firebase_bearer` with the `FirebaseBearer` scheme. Fixture diff: `24 insertions(+)`,
0 deletions. The count literal and its docstring were moved in the same change, and the docstring
records the step (`411 -> 414`) the way every earlier step is recorded.

Re-run: `python -m pytest tests/test_openapi_boundary_determinism.py -q` → **4 passed**.

The rename also enforces ADMIN/OWNER in-handler. That is authorization, not authentication, so the
recorded boundary is unchanged in kind — the same reasoning the audit-trail slice recorded.

## 3. The remaining 12 nodes are pre-existing and environment-only

| Node(s) | Cause | Present at base `a2e25f05`? |
| --- | --- | --- |
| `tests/test_mission_lifecycle_adapter_contract.py` (10 nodes) | requires `web/arkadia_console/node_modules/typescript`, absent in this sandbox | **yes** |
| `tests/test_ais_w2_living_gate_grove_handoff.py::test_no_firebase_persistence_in_gate` (1) | same dependency family | **yes** |
| `ERROR tests/test_autonomy.py` | CE-01 `weaver.autonomy` module-vs-package collision, reserved to the sovereign | **yes** |

**Proven by node identity, not by count.** The same two files were run on base `a2e25f05` in a
detached worktree and on the branch:

```
base   a2e25f05 : 11 failed, 9 passed
branch 845a7b40 : 11 failed, 9 passed
diff /tmp/nodes-base.txt /tmp/nodes-branch-11.txt  ->  (empty)
sha256 both: 7219c73dd1cab92729dafcb07de6d731212058c1f7a2116109f298c1ddd95fbc
```

`nodes-pre-existing-base-a2e25f05.txt` is that set. Zero nodes were introduced, zero repaired.

## 4. What is NOT claimed

- A green local suite is not a green CI run. CI on the pushed head is recorded on the PR.
- Neither is a merge, a deployment, an acceptance or a commissioning.
- The 10 `mission_lifecycle_adapter_contract` nodes are **unresolved**, not waived: they are
  environment-limited here and unowned, and repairing them is not this pulse's scope.
