# ARK-OPS-CONTINUOUS-001 — cycle 42: FSN's fourteen drafts are green when the queue is actually executed

**Executed:** 2026-11-28T17:05Z–17:25Z
**Contract:** `docs/control-plane/openhands/hourly-weaver/2026-11-22-continuous-reconciliation-contract.md`
**Portfolio directive:** `PORTFOLIO-WEAVER-2026-11-26-01` (three repositories, one bounded task per pulse)
**Authority:** read-only reconstruction, one bounded measurement, one continuation commit on the
existing FSN draft that owns the composition work. No merge, no deployment, no acceptance.
No FSN migration, branch or pull request was reordered, rebased or closed.

## 1. Fresh-sandbox reconstruction

Identity: `GH_TOKEN="$GITHUB_TOKEN" gh api user` → `Arkadia-Oversoul-Prism`.
Re-measured: `GITHUB_PERSONAL_ACCESS_TOKEN` returns `401 Bad credentials`; `GITHUB_TOKEN` is the
working credential in this sandbox. All three canonical repositories discovered; none omitted.

| repository | default branch | head SHA | open PRs | open issues | last_progress_at |
|---|---|---|---|---|---|
| `Arkadia-Oversoul-Prism/sonata` | `feature/sonata-tts-app` | `7c4e6a64` | 5 (all drafts) | 1 | 2026-11-28T15:19:01Z |
| `Arkadia-Oversoul-Prism/family-safety-network` | `main` | `18c72973` | 14 (all drafts) | 9 | **2026-11-28T13:13:53Z** |
| `Arkadia-Oversoul-Prism/Arkadia` | `main` | `8f746f9e` | 64 (all drafts) | 10 | 2026-11-28T16:13:08Z |

### Observation limits recorded, not worked around

- **FSN per-commit check-runs remain unobservable to this credential**
  (`403 Resource not accessible by integration`). Per-commit CI state is **UNKNOWN**; the
  observable surface is the Actions run list, where every one of the fourteen draft heads carries
  `FSN CI` `completed/success`.
- Arkadia's `last_progress_at` above is `#744`'s own ledger-refresh push, not product progress. The
  cursor already carries that caveat; it is repeated here because it is what makes FSN the oldest.

## 2. The selection

FSN at `13:13:53Z` is the oldest verified `last_progress_at`, so FSN is selected. Sonata last moved
at `15:19:01Z`, Arkadia at `16:13:08Z` (ledger refresh). Fairness order is not disputed.

After this pulse's single push, `scripts/portfolio_state_refresh.py` re-derives
FSN `progress=2026-11-28T17:10:38Z` and selects **sonata** next — the clock moved with real work,
which is what the cycle-39 clock note asked for.

## 3. The task, and why it was the unowned one

FSN's queue is fully owned: nine open issues map onto thirteen drafts, `#31` carries the
migration-graph invariant, and the only unowned issue (`#30`, account erasure `500`) is a
three-way schema decision explicitly reserved as `HUMAN_DECISION_REQUIRED`. Opening a parallel slice
would have duplicated owned work.

What no cycle had carried is the question `#31` explicitly declined and cycle 41 explicitly deferred:
**does the composed queue actually run?** Cycle 41 measured the queue textually and recorded
`baseline_suite: not re-run this pulse: the composed tree cannot apply migrations`. `#31` recorded
the same gap and attributed it to a missing database runtime.

**That attribution was false.** Docker is available in this sandbox — `sudo dockerd` (a `dockerd`
started unprivileged fails with *"needs to be started with root privileges"*, which is the trap that
produced the earlier "no Docker daemon available" record). This is the second time the environment
has been recorded as absent when it was merely unprovisioned, and the first time it has been
recorded as absent for FSN.

## 4. Measurement

Tree: `main` `18c729735fd428622ea70b76571aa38e518a9774`, full clone (`git rev-parse
--is-shallow-repository` → `false`; a shallow clone refuses the composition outright with
*"refusing to merge unrelated histories"*, so depth is load-bearing here too).
Database: `postgis/postgis:15-3.3` on `localhost:5432`, schema from `alembic upgrade head`.

### 4.1 Baseline (control)

| Step | Result |
|---|---|
| `alembic upgrade head` on `main` | OK → `0002_retention_idx` |
| `pytest tests/ -q -rEf` on `main` | **61 passed** |

### 4.2 Composition

Fourteen draft branches merged in descending PR-number order
(`31,29,27,25,23,21,19,18,17,16,15,14,12,10`):

- **13 merged clean.**
- **`#15` conflicted** on `documentation/api/API-CONTRACT-v1.md` — section 3.13's
  `GET /v1/devices/{device_id}/last-location` sentence, rewritten by both `#21` and `#15`.

The conflict was resolved for the measurement by keeping **both** PRs' clauses verbatim.
**That union is a measurement artefact, not a proposed resolution**: it preserves the known
contradiction (`#21` claims the denied outcome is audited alike; `#15`'s
`require_membership_hidden` returns `404 device_not_found` *before* `authorize_view`, so a non-member
denial is not the audited `location.read` path). Resolving it decides authorization semantics and is
not done here.

38 files differ from `main` across the composed tree; **0** are under `android/`.

### 4.3 The migration head collision, and the suite behind it

| Composed tree state | `alembic heads` | `alembic upgrade head` | `pytest tests/` |
|---|---|---|---|
| chain unresolved | `0003_audit_immu`, `0003_erasure_identity` | `CommandError: Multiple head revisions` | not runnable |
| chain applied (`0003_erasure_identity` → `0003_audit_immu`) | `0003_erasure_identity` | OK | **156 passed, 0 failed** |

`alembic check` on the composed tree: *No new upgrade operations detected* — the migrated schema
matches the composed ORM models, so the two migrations do not merely apply, they agree.

The chain was applied in a **disposable worktree only**. No branch, migration or PR was modified.

### 4.4 The guard, re-measured on the real tree

`#31`'s controls construct the two-headed shape synthetically, so they prove the detector agrees
with itself. Re-run against the actual composed tree:

| Composed tree state | `pytest tests/test_migration_graph.py` |
|---|---|
| two heads | **2 failed, 2 passed** — `test_the_repository_graph_has_exactly_one_head`, `test_the_head_resolves_and_the_chain_reaches_the_base` |
| one head | **4 passed** |

The guard detects the real defect, not just a fabricated one.

## 5. What was changed

One continuation commit `62f410a8` on `#31` (`fsn/f0-migration-graph-guard-01`), the draft that
already owns the composition work — no new PR, per the one-PR-per-task rule:

- `documentation/F0-INTEGRATION-COMPOSITION.md`: a new *Defect C* section with the three-tree table,
  the two measurement notes, and the guard's live-tree result; the stale *"No backend test suite was
  run … it needs PostgreSQL + PostGIS"* bullet is replaced, with the reason it was wrong stated.
- PR body rewritten to match the diff, including the correction that the earlier "no database
  runtime" claim was an unprovisioned environment.

PR state after the push: `draft=true`, `mergeable=true`, head `62f410a8`, 2 files +245/−0.
**Not marked ready** — under FSN's governance that is the owner's action, and no merge is authorized.

## 6. Ledger

`portfolio-cursor.json` updated for FSN (cycle 42) and Arkadia (the clock note, extended).
`portfolio-state.json` re-derived by `scripts/portfolio_state_refresh.py --write`, not hand-edited.

Recorded in passing, not repaired: `#744`'s merge base is `cb284195` (the directive merge), so this
branch's tree does **not** contain `docs/control-plane/evidence/ark-ops-continuous-001/LEDGER.md`,
which `main` gained in `#705` at `8f746f9e`. The PR is `mergeable=true` against current `main`, so
this is base staleness, not a conflict — but a reader of this branch alone cannot see the cycle
ledger. Rebasing a twenty-file additive branch is a decision for its owner, not a side effect of a
pulse.

## 7. Not claimed

- No merge, no deployment, no acceptance. `#31` stays a draft.
- Physical-device acceptance is not addressed; CI and a JVM harness are not device evidence.
- `#21` × `#15` contract semantics and the migration predecessor choice remain the owner's.
- `#30` remains `HUMAN_DECISION_REQUIRED`.
- No branch cleanup was performed: nothing was proven obsolete this pulse.

## 8. Deterministic next action

**State:** FSN's fourteen drafts compose green (156 passed) once the single migration head collision
is chained; the collision and the contract conflict are the only integration blockers, both reserved.
**Evidence:** this record; `#31` head `62f410a8`.
**Blockers:** two head revisions that must be chained by the owner's chosen order; `#21`/`#15`
authorization semantics; `#30` schema decision.
**Authorized next action:** the fair selection is now **sonata** (oldest `last_progress_at`),
continuing `#9`/`#10`/`#11`/`#12`/`#13` or the unowned S2 slice.
**Forbidden:** merge, mark-ready, deployment, direct push to any canonical branch, branch deletion
without per-branch proof, opening a parallel PR for owned work.
**Completion condition for this workstream:** a human merges `#31`, `#12` and `#27` in the recorded
order (or in the reverse with the mirrored chain), and `alembic upgrade head` succeeds on `main`.
