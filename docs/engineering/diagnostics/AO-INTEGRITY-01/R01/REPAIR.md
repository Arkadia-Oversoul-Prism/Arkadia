# R-01 — Restore Arkadia `main` import integrity

Bounded remediation authorised after AO-INTEGRITY-01. One defect, one change, no scope beyond it.

| Item | Value |
|---|---|
| Base | `c49f6e6dd1e72d6aa4fa59670efc06942353ed4e` (`main`) |
| Branch | `fix/ao-integrity-01-r01-import-integrity` |
| Change | `solspire/platform_workspace_router.py`, **+4 / −0** |
| Precondition proved | `py_compile` failed at `:1554`; `import api.main` failed |
| Postcondition proved | `py_compile` clean; `import api.main` OK, 83 platform routes served |

## 1. The defect

`record_event` — added by `059d01af1` (PR #917) — ends its `try` body and runs straight into the
next route decorator:

```python
        return {"event": event.to_dict(), "contract_version": CONTRACT_VERSION}
@router.post("/organisation-workspaces/{workspace_id}/assets/{asset_id}/maintenance")
```

Every sibling handler in the same file closes with `except WorkspaceError as exc: _raise(exc)`.
That clause is absent, so the file does not parse and no route in the module is served.

The defect is **in the authored commit, not in the merge**: PR #917's head `5f6f9f43` carries the
same shape, which is consistent with the 13 checks that were red when it merged.

## 2. The change

```diff
         return {"event": event.to_dict(), "contract_version": CONTRACT_VERSION}
+    except WorkspaceError as exc:
+        _raise(exc)
+
+
 @router.post("/organisation-workspaces/{workspace_id}/assets/{asset_id}/maintenance")
```

Nothing else. No model added, no route added, no envelope edited, no test edited, no formatting
sweep. Full patch: `evidence/repair.patch`.

Why this clause and not a bare `except: pass`: `PlatformEventManager.create` raises
`WorkspaceInvalid`, `WorkspaceNotFound` and `WorkspaceConflict`, and
`tests/test_platform_event_entity.py` demands 422/404/409 for exactly those conditions.
`_raise` is the file's single mapping from those types to HTTP status.

## 3. Test evidence

| Run | Before (`main` `c49f6e6d`) | After repair | Baseline `5727edfe` |
|---|---|---|---|
| full suite | 111 failed / 6146 passed / 190 errors | **96 failed / 6894 passed / 61 errors** | 17 failed / 6969 passed / 24 errors |
| failing/error nodes | 296 (261 failures + 35 collection errors) | **157 (156 + 1)** | 41 (40 + 1) |

Node-identity attribution (`evidence/failing-nodes-*.txt`):

| Class | Count | Meaning |
|---|---|---|
| Repaired | **199** | failed on `main`, pass now |
| Modules restored to collectable | **34** | previously died at import |
| Revealed | **93** | module was uncollectable on `main`; the tests now run and some fail — previously hidden, not newly broken |
| True regressions | **1** | see §4 |
| Still failing, also red at baseline | 30 | pre-existing |

Entity suites after the repair:

| Suite | Pass | Fail |
|---|---|---|
| organisation entity | 14 | 0 |
| organisation workspace manager | 14 | 0 |
| project entity | 15 | 0 |
| task entity (incl. approvals) | 37 | 0 |
| deliverable entity | 25 | 0 |
| asset entity | 22 | 0 |
| resource entity | 28 | 0 |
| production entity | 18 | 0 |
| workspace router | 3 | 0 |
| **person entity** | **0** | **27** |
| **event entity** | **12** | **18** |

Nine of eleven universal surfaces are green. The two that are not fail for reasons that predate
this repair and are outside its scope — see §4.

## 4. What the repair exposed, and did not fix

**The EVENT surface was never functional.** Restoring the syntax let the module be inspected, and
its own guard now reports it:

```
tests/test_python_global_reference_integrity
  these tracked modules reference global names they never define or import:
      solspire/platform_workspace_router.py: _events
```

Three defects, all from #917, all present on its head commit:

1. `CreateEventBody` is used in an annotation and defined nowhere. FastAPI therefore treats
   `body` as a query parameter and **every `POST /events` returns 422**
   `query.body: Field required` — proved with a dependency-overridden TestClient in
   `evidence/event-surface-probe.txt`.
2. `_events()` is referenced and never defined (`get_event_manager` is imported at line 22 and
   never called). A request that got past validation would raise `NameError`.
3. `EVENT` is still absent from `BOUND_TYPES`, so the envelope reports **9 of 11**, not the 11 of
   11 that #918 claims.

**PERSON has no route at all** — 27 failures, every one a 404. This is F-07, unchanged by R-01.

Fixing any of these means authoring a request model, an accessor and an envelope binding — i.e.
completing #917's feature. That is exactly the scope R-01 excludes, so it stops here and is
reported instead (F-12, F-13 in `registers/05-integrity-findings.json`).

**The single true regression is a correct signal.** `test_python_global_reference_integrity`
passed on `main` only because the file it should inspect could not be parsed. It is red now
because the defect it exists to catch is real. Suppressing it would be the wrong repair.

## 5. The repair is necessary but not sufficient — the app still cannot publish its schema

Fixing the syntax let the app be imported and its route table be built. It did not make the app
whole, because the same function still references a type that does not exist:

```
>>> import api.main; api.main.app.openapi()
PydanticUserError: TypeAdapter[typing.Annotated[ForwardRef('CreateEventBody'), ...]]
is not fully defined
```

Every endpoint that reads the OpenAPI document — the console's endpoint registry, the security
metadata gate, the MVP2 boundary gate — is therefore still broken. That is why `security-metadata`,
`mvp2-validation` and `adapter-conformance` are red on this branch, and it is why the repair cannot
be the whole answer.

### Measured alternatives

Three trees, same harness:

| tree | `import api.main` | `app.openapi()` | platform routes | full suite | failing/error nodes |
|---|---|---|---|---|---|
| baseline `5727edfe` | OK | OK | 82 | 17F / 6969P / 24E | 41 |
| `main` `c49f6e6d` | **fails** (SyntaxError) | fails | 0 served | 111F / 6146P / 190E | 296 |
| + except clause (this branch) | OK | **fails** (`CreateEventBody`) | 83 | 96F / 6894P / 61E | 157 |
| `main` with `059d01af1` reverted | OK | **OK** | 82 | **22F / 6973P / 24E** | **46** |

The reverted tree's 46 nodes are the baseline's 41 plus exactly five, and every one of the five is
a post-baseline claim that the tree does not support: four in
`test_platform_adapter_conformance_ci_wiring` (F-11, a gate that declares an `integration-proof` job
the workflow does not contain) and one in `test_platform_entity_envelope`
(`test_the_unbound_types_and_the_capability_row_agree`, F-04, a capability row that still claims
EVENT is bound). Nothing else is red. That is what "the foundation was sound before #917" looks
like when measured.

The single failure on the reverted tree is `test_the_unbound_types_and_the_capability_row_agree` —
the repository's own guard reporting that the capability row still claims EVENT is bound. That is
F-04, and it is the correct signal.

The revert was probed in a scratch worktree at `c49f6e6d` with `git revert --no-commit 059d01af1`:
no conflicts; two files auto-merged (`tests/test_platform_adapter_conformance_ci_wiring.py`,
`tests/test_platform_entity_envelope.py`). Nothing was committed or pushed.

### Consequence for the next move

R-01 cannot close G5 on its own. The EVENT feature must be either completed — accessor, request
model, envelope binding, corrected capability row — or withdrawn and re-implemented under its own
directive. That choice is the owner's: it is a scope decision, not a repair decision.

## 6. State of the gates after R-01

| Gate | Before | After | Why not closed |
|---|---|---|---|
| G2 implementation | BLOCKED | **PARTIAL** | importable and serving; EVENT and PERSON surfaces still incomplete |
| G4 testing | FAIL | **PARTIAL** | 9 of 11 entity suites green; 96 failures remain, 30 of them pre-existing |
| G5 CI | FAIL | **not closed** | requires a green run on the submitted commit; `main` health is still unobserved (F-03) |

Nothing was merged, deployed, or reconfigured. No stranded PR was touched. Human review is
required before merge.
