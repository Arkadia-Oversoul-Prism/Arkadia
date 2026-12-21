# The OpenAPI auth-boundary oracle is deterministic, and cannot silently call a guarded route anonymous

**Branch:** `feat/arkadia-one-governed-campaign`
**Files:** `api/openapi_security.py`, `tests/test_openapi_boundary_determinism.py`,
`tests/fixtures/openapi_auth_boundaries.json`

---

## 1. The defect

`tests/test_openapi_security_production_contract.py::test_all_composed_operations_have_adjudicated_security_boundaries`
failed on 1 of 5 full-suite runs:

```
assert schema["paths"]["/api/forge"]["post"]["security"] == [{"SovereignKeyHeader": []}]
E   assert [] == [{'SovereignKeyHeader': []}]
```

`/api/forge` authenticates **inside the handler** (`request.headers.get("X-Sovereign-Key")`),
so it has no FastAPI dependency to read. `api.openapi_security._boundary` therefore
classified it from handler **source text**, obtained with `inspect.getsource`.

The operation count stayed 361, the binding resolved to the real `api.main.forge`, and
`unreviewed` did not fire — so the route was bound, adjudicated, and reported as
`anonymous_no_auth_guard`. A **false claim that a sovereign-gated endpoint has no guard**,
which is worse than a missing classification.

## 2. Mechanism, demonstrated

`inspect.getsource` resolves through the mutable global `linecache`. A cache entry that
carries the file's **real** `(size, mtime)` survives `linecache.checkcache()`, so the stale
lines are returned **with no exception**:

```python
import inspect, linecache, os, api.main as m
f = m.forge.__code__.co_filename
print('before poison :', 'X-Sovereign-Key' in inspect.getsource(m.forge))   # True
st = os.stat(f)
linecache.cache[f] = (st.st_size, st.st_mtime, ['# placeholder\n'] * 4000, f)
print('after poison  :', 'X-Sovereign-Key' in inspect.getsource(m.forge))   # False
```

Measured output:

```
before poison : True
after poison  : False | first line: # placeholder
```

`_boundary` then finds no marker and returns `anonymous_no_auth_guard`. The second
degradation path was explicit in the old code: any `OSError`/`TypeError` from
`getsource` set `source = ""`, which reached the **same** anonymous verdict.

Two mechanisms, one silent outcome: *"I could not read the handler"* was reported as
*"the handler has no guard."*

## 3. What was **not** established

Two instrumented full-suite runs (env-gated diagnostics recording every `getsource`
failure, every binding, every schema build, and every `linecache` write to
`api/main.py`) both **passed** the node:

- zero `getsource` exceptions;
- `/api/forge` bound to `api.main.forge` in both schema builds;
- exactly **one** `linecache` write to `api/main.py`, and its stack was
  `linecache.updatecache` — the cache's own legitimate population.

So the **mechanism is proven and the actor is not**. This record does not claim to have
identified what poisoned the cache in the failing run. The fix removes the dependency
rather than chasing the actor, which is why the actor no longer matters.

## 4. The fix

**`_handler_source(endpoint)`** reads the handler's own lines straight from its compiled
file — `co_filename` plus `co_firstlineno` through `max(co_lines())` — with a plain
`open()`. No `linecache`, no module lookup, no mutable global cache. It raises `OSError`
when the file cannot be read or the line range falls outside it.

**Unreadable source is now an unknown boundary, not an anonymous one:**

```python
except (OSError, TypeError, ValueError) as exc:
    return [], {
        "classification": "source_unavailable",
        "runtime_guard": None,
        "review_required": True,
        "note": f"handler source unreadable ({type(exc).__name__}); boundary not adjudicated",
    }
```

`review_required: True` is exactly what the production contract gate already rejects, so
the failure is loud and names the operation instead of quietly downgrading it.

## 5. Behaviour preserved

The refactor is not a redesign. Boundary map before and after, all 361 operations,
`security` **and** `classification`:

```
before ops: 361 | after ops: 361
DIFFERENCES: 0
```

## 6. Controls

`tests/test_openapi_boundary_determinism.py` (4 nodes):

| Test | Property |
|---|---|
| `test_every_composed_operation_keeps_its_adjudicated_boundary` | all 361 operations match `tests/fixtures/openapi_auth_boundaries.json`; adding or removing an operation is a visible diff |
| `test_a_poisoned_linecache_cannot_change_any_classification` | poisons the cache with the real stat, **asserts the poison is effective**, then asserts no classification moved |
| `test_an_unreadable_handler_is_unadjudicated_not_anonymous` | `source_unavailable` + `review_required`, and explicitly not `anonymous_no_auth_guard` |
| `test_every_source_unavailable_boundary_demands_review` | the gate's invariant, stated over every affected operation |

**The controls were proved to bite.** Reverting `_boundary` to the old
`inspect.getsource` / `source = ""` shape reddens exactly the three defect-detecting
nodes and leaves the golden pin green (it is behaviour-preserving):

```
FAILED test_a_poisoned_linecache_cannot_change_any_classification
FAILED test_an_unreadable_handler_is_unadjudicated_not_anonymous
FAILED test_every_source_unavailable_boundary_demands_review
3 failed, 1 passed
```

The poison test failed on `assert after == before` — **after** its own
`assert "X-Sovereign-Key" not in degraded` sanity check passed, i.e. it failed because the
poison took effect and the classification moved, not because the control was inert. The
file was then restored byte-identically (`cmp -s` clean) and all 20 nodes passed.

## 7. Measurement

Full suite, same environment, `-q -rEf --continue-on-collection-errors`:

| Tree | Nodes |
|---|---|
| branch before the fix | 4 (`ais_w2`, `canonical_browser_report`, `github_webhook_surface_inventory`, `test_autonomy` ERROR) |
| branch after the fix | **4** — identical |

`5553 -> 5557 passed` is the four new nodes. Node-set delta: zero.
`api/main.py` is untouched (2578 / 2600).

## 8. Residual

One green run does not prove absence of an intermittent failure. What is claimed is
narrower and stronger: the **dependency that produced the observed wrong value is gone**,
and a control that reproduces that dependency now fails against the old code and passes
against the new one. If the node ever fails again, `source_unavailable` will name the
operation and the reason instead of reporting it as anonymous.
