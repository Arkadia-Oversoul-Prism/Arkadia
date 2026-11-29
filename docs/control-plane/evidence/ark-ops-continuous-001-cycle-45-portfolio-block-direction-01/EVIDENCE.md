# ARK-OPS-CONTINUOUS-001 — cycle 45: the dated block could not see the future

AI-generated evidence record (OpenHands, on behalf of the repository owner), under
`PORTFOLIO-WEAVER-2026-11-26-01`. Read-only observation of `sonata` and
`family-safety-network`; no merge, no deployment, no acceptance, no draft conversion.

## 1. Reconstruction

| item | observed |
|---|---|
| observed at | 2026-11-29T01:10Z |
| Arkadia `main` | `8f746f9eab6df51733f6d43c8bab26af63eb6471` (unchanged since 2026-11-27T00:13:03Z) |
| `sonata` default branch | `feature/sonata-tts-app` @ `7c4e6a64e39e34685b06e2e1698cf9eb896b9720` (`main` does not exist → 422) |
| `family-safety-network` default branch | `main` @ `18c729735fd428622ea70b76571aa38e518a9774` |
| open PRs | Arkadia 64 (all drafts), sonata 5 (all drafts), FSN 14 (all drafts) |
| open issues | Arkadia 10, sonata 1, FSN 9 |

Selection is derived, not chosen: `scripts/portfolio_state.py --select` returns **Arkadia**
because `sonata` and `family-safety-network` are each blocked with a dated block, not because
Arkadia has the oldest clock (`sonata` 2026-11-28T15:18:50Z and FSN 2026-11-28T17:10:38Z are
both older than Arkadia's 2026-11-29T00:15:14Z).

## 2. The defect

`scripts/portfolio_state.py` decided whether a cursor block still attested the measurement it
was attached to with a **one-sided** age test:

```python
if parse_iso(derived_at) - parse_iso(at) > PULSE_BLOCK_MAX_AGE:   # cannot see a future date
```

A block dated after its own measurement gives a **negative** age, so it never exceeds
`PULSE_BLOCK_MAX_AGE` and never ages out. Cycle 44 introduced `blocked_at` precisely so that a
pulse could tell a re-derived block from an inherited one; the direction it could not see is the
one that makes the exclusion permanent.

Reproduced against the real artefacts on the pre-repair module:

```
blocked_at = 2099-01-01T00:00:00Z  (sonata)
findings(state, cursor)        -> []            # exit 0, nothing reported
select_next(state, cursor)     -> Arkadia       # sonata excluded for 73 years
```

The positive control shows the detector was not inert, only half-blind:

```
blocked_at = 2020-01-01T00:00:00Z  (sonata)
findings -> ["... block declared at 2020-01-01T00:00:00Z is more than 2h00m before the
              measurement at ...; re-derive it instead of inheriting it"]
```

This is the class already recorded twice in this repository: a guard that computes the right
answer for one polarity and is silent for the other (`classify_marker_oracle`'s absent-control
literal; the `declared_idle` first-versus-last pointer). A silent `[]` is indistinguishable from
a clean ledger, and the exclusion it hides is exactly the starvation the fairness rule exists to
prevent.

## 3. The repair

The comparison is made symmetric in both places that carry a copy of it (`_block_problems` and
`select_next`):

```diff
-            and parse_iso(derived_at) - parse_iso(at) > PULSE_BLOCK_MAX_AGE
+            and abs(parse_iso(derived_at) - parse_iso(at)) > PULSE_BLOCK_MAX_AGE
```

```diff
-                age = measured - parse_iso(at)
-                if age > PULSE_BLOCK_MAX_AGE:
+                offset = parse_iso(at) - measured
+                if abs(offset) > PULSE_BLOCK_MAX_AGE:
+                    side = "after" if offset > datetime.timedelta(0) else "before"
```

A tolerance rather than `blocked_at <= derived_at` is deliberate: a pulse may legitimately
re-derive the ledger first and author its judgement second, so a strict ordering would redden
every correctly ordered pulse. The rule stated is "a block must sit within one cadence-plus-slack
of the measurement it claims to describe, in either direction".

## 4. Verification

```
python -m pytest -q tests/test_portfolio_state_ledger.py                 -> 36 passed  (33 -> 36)
python scripts/portfolio_state.py --check                                -> PASS (exit 0)
python scripts/portfolio_state.py --check --verify-live                  -> PASS (exit 0)
pytest tests/architecture tests/test_ci_gate_trigger_coverage.py \
       tests/test_workflow_injection_boundary.py \
       tests/test_m02a_ci_gate_integrity.py \
       tests/test_ci_suite_collection_continuation.py                    -> 343 passed
cp10_mutation_boundary_policy.py --judge (5 changed paths)               -> PASS
```

`--collect-only` attributes the delta: 33 → 36 is exactly the three nodes added, not a count
inferred from the summary line.

Live negative control against the **real** module, then restored byte-identically
(`sha256sum -c` → OK):

| control | observed |
|---|---|
| `abs(...)` reverted to one-sided in both sites | **3 failed, 33 passed** |
| restored | **36 passed** |

The three that redden are the two new detectors plus `test_a_stale_block_is_named_in_the_selection_and_still_not_chosen`,
which is the pre-existing detector for the opposite direction — so the repair did not trade one
direction for the other.

## 5. Ledger re-derived, blocks re-attested

`python scripts/portfolio_state_refresh.py --write` (live `GET` only, token never printed):

```
sonata:                VERIFIED head=7c4e6a64e39e pulls=5  issues=1 progress=2026-11-28T15:18:50Z
family-safety-network: VERIFIED head=18c729735fd4 pulls=14 issues=9 progress=2026-11-28T17:10:38Z
Arkadia:               VERIFIED head=8f746f9eab6d pulls=64 issues=10 progress=2026-11-29T00:15:14Z
next: Arkadia-Oversoul-Prism/Arkadia
```

Both blocks were re-derived rather than inherited, each with the measurement in the cursor:

- **sonata** — all five drafts (#9 `1031701a`, #10 `e1f952a0`, #11 `f85e779b`, #12 `206344da`,
  #13 `5f2c9002`) are `draft=true`, `mergeable=true`, `mergeable_state=clean`, 0 reviews. #9's
  head carries three distinct check names (`Build Release APK`, `Instrumented tests (API 34
  emulator)`, `JVM verification (app core + narration core)`), every one `success`.
- **family-safety-network** — 14 open drafts; the two-heads collision persists (#12 carries
  `backend/alembic/versions/0003_audit_immutability.py`, #27 carries
  `backend/alembic/versions/0003_user_erasure_identity.py`, both still open).

## 6. Recorded, not repaired (scope)

`scripts/portfolio_state_refresh.py::observe` records truncation for the issues list
(`"open issues truncated at the first 100"`) but **not** for the pulls list, so a repository with
more than 100 open pulls is recorded as exactly `100` with `observation: "VERIFIED"` and no
detail. Arkadia carries 64 open drafts and is the repository most likely to cross that bound,
after which the cursor's own blocker text would cite a silently wrong queue size. Left for a
separate bounded change.

## 7. Known limitation, stated

A ledger commit cannot record the push that carries it: `derived_at` precedes the push, so live
`pushed_at` will exceed the committed value by exactly that push. This is the self-reference
already recorded for `lane_state` head pins, and it is why `--verify-live` measures drift rather
than asserting tip equality.

## 8. Not claimed

No merge, no deployment, no production acceptance, no draft conversion. `api/main.py`
untouched. `sonata` and `family-safety-network` were inspected read-only; no branch, pull request
or file in either was modified. The full suite was not run this pulse.
