# Evidence — pulse 25 — the platform persistence contract was never verified on the default branch

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 25
**Repository:** `Arkadia-Oversoul-Prism/Arkadia`
**Base SHA:** `bbf6e67a480377734d691d0b437d393d975c590b`
**Observed:** 2026-12-28T06:19:52Z (production probe), and the GitHub reads quoted below

This file records the measurements the pulse rests on. Every claim names the command or the
endpoint that produced it. Nothing here is inferred from a pulse record or from prose.

---

## 1. The chain, measured end to end

### 1.1 A pull request was merged with its own gate red

| Fact | Evidence |
| --- | --- |
| PR **#818** changed the platform failure envelope: `{"detail": {…}}` → `{"error": {code, message, request_id}}` | commit `dec672b4`, files `solspire/platform_contract.py`, `solspire/platform_workspace_router.py`, `api/rate_limit.py`, and 3 test files |
| Its head was `4257214a` | `GET /repos/.../pulls/818` → `headRefOid` |
| `persistence-contract` was **`failure`** on that head | `GET /repos/.../commits/4257214a/check-runs` → 20 checks, `persistence-contract :: failure` |
| The pull request was merged at `2026-12-27T13:57:23Z` as `dec672b4` | `GET /repos/.../pulls/818` → `mergedAt`, `mergeCommit.oid` |

The gate was right. The merge happened anyway. `main` has no branch protection and no
rulesets, so no check is *required* — recorded here as a governance fact, not repaired by this
pulse (it is an owner decision).

### 1.2 The break it left behind

```
$ python -m pytest tests/test_platform_idempotency.py -q      # at bbf6e67a, SQLite, no service needed
3 failed, 9 passed, 1 skipped
  FAILED test_same_key_different_digest_is_a_conflict        KeyError: 'detail'
  FAILED test_in_progress_claim_is_rejected_then_retryable   KeyError: 'detail'
  FAILED test_key_without_resolvable_subject_is_rejected     KeyError: 'detail'
```

Full suite on the same tree: **18 failed / 6080 passed / 31 skipped / 2 xfailed / 1 error**
(`19` failing-or-error nodes). All 19 are attributable:

| Nodes | Cause | Owner |
| --- | --- | --- |
| 3 | `tests/test_platform_idempotency.py` — the envelope change above | draft **#830** |
| 1 | `test_a_foreign_organisation_is_indistinguishable_from_an_absent_one` (tenant isolation) | draft **#830** |
| 1 | `test_the_workflow_does_not_decide_the_verdict_itself` | draft **#835** |
| 1 | `test_leading_comments_are_preserved_for_postgres_ddl` | draft **#833** |
| 1 | `test_live_webhook_surface_matches_the_recorded_inventory` | draft **#834** |
| 10 | `tests/test_mission_lifecycle_adapter_contract.py` — needs `web/arkadia_console/node_modules/typescript`; the module is absent in a bare sandbox | environment |
| 1 | `ERROR tests/test_autonomy.py` — the sovereign-reserved CE-01 `weaver.autonomy` module-vs-package collision | reserved |
| 1 | `test_no_firebase_persistence_in_gate` (F-01 proxy) | sovereign decision |

So `main` carries **no unowned red**. Everything either has a repair waiting as a draft or is a
named reservation. That is a stronger statement than "some tests are failing", and it is the
reason this pulse did not duplicate a repair.

### 1.3 Why no gate reported it on `main`

`.github/workflows/solspire-postgres-persistence.yml` declared:

```yaml
on:
  pull_request:
    paths: ["solspire/**", … , "tests/test_platform_idempotency.py", …]   # judges PRs
  push:
    branches: [feat/postgres-project-lifecycle]                            # does not judge main
```

Therefore:

- the suite ran on the *pull request* and was red there (§1.1);
- no run existed for `main`. `GET /commits/bbf6e67a/actions/runs` lists **14** workflows and the
  persistence contract is not among them; its 18 check-runs contain no `persistence-contract`.

An unexecuted gate is indistinguishable from a passing one, and this one was unexecuted on the
only branch where a merged defect becomes permanent.

### 1.4 Census of the shape across the corpus

Parsed all **62** tracked workflows with a YAML parser, selecting those that declare **both**
`pull_request` and `push` and whose `push` branch filter does not select `main`: **6**.

| Workflow | `push.branches` | Disposition |
| --- | --- | --- |
| `solspire-postgres-persistence.yml` | `feat/postgres-project-lifecycle` | **repaired** — it is a standing contract for `solspire/**` |
| `alxai-conformance.yml` | `feat/alxai-04-state-sync` | exempt, reason declared |
| `pr814-hardening-integration.yml` | `feat/arkadia-engineering-maturity-01` | exempt, reason declared |
| `prism-execution-workevent-governance.yml` | `feat/prism-execution-workevent-governance` | exempt, reason declared |
| `n-atlas-external-beta.yml` | `feat/n-atlas-developer-lab` | exempt — live provider, provider-driven verdict |
| `n-atlas-provider-forensics.yml` | `fix/natlas-forensics-capture-sse-payload` | exempt — forensics capture |

All six pinned branches still exist on the remote (`git ls-remote --heads`), so the pin is not
dead-by-deletion; it is dead-by-relevance in the first case and deliberately change-scoped in the
other five. The exemptions are executable state, not comments: a stale exemption fails
`test_declared_exemptions_stay_honest`.

---

## 2. The repair

`.github/workflows/solspire-postgres-persistence.yml`, `push.branches` only:

```diff
   push:
-    branches:
-      - feat/postgres-project-lifecycle
+    branches:
+      - main
```

`paths` filters are untouched in both triggers — they select *which* changes run the gate and are
correct. `pull_request` is untouched. A comment at the repaired site states why the filter names
`main`, so the next reader does not restore the old branch as an oversight.

`tests/test_workflow_default_branch_monitoring.py` — **57 nodes** — states the invariant once,
generically, over the live corpus. The domain is derived from `.github/workflows/*.yml` at test
time, so a new workflow is judged by the same rule without editing the guard. Branch-pattern
semantics (`*`, `**`, `?`, `+`, ordered `!` negation) are **imported from**
`tests/test_workflow_pr_base_selection.py` rather than copied, and a node asserts the helpers are
that module's objects, so the two guards cannot drift onto different readings of GitHub's rules.

`solspire-postgres-persistence.yml` is pinned by name in the guard, so deleting the repair reddens
the node that explains it.

Wiring: `ci-gate-trigger-coverage.yml` gains the guard in **both** `paths` filters and in the
executing step, which are kept identical (verified: `pull_request.paths == push.paths` → `True`).

---

## 3. Verification

| Command | Result |
| --- | --- |
| `pytest tests/test_workflow_default_branch_monitoring.py` **before** the repair | **5 failed / 54 passed** (the repaired workflow, two provider-driven workflows not yet exempted, and two corpus statements) |
| same, after the repair and the exemptions | **57 passed** |
| **live negative control** — defect reinstated in the real `solspire-postgres-persistence.yml` | **3 failed / 54 passed**: exactly `test_every_commit_gate_with_a_push_filter_monitors_the_default_branch[solspire-postgres-persistence.yml]`, `test_the_repaired_workflow_monitors_the_default_branch`, `test_the_offender_set_is_exactly_the_declared_exemptions` |
| file restored byte-identically (`sha256 c0b69064c609…`) and re-run | **57 passed** |
| `pytest` over the five workflow-corpus guards | **409 passed** |
| `git diff --name-only main \| python scripts/cp10_mutation_boundary_policy.py --judge` (+ the new untracked path) | **PASS** |
| `python -m py_compile api/main.py` | clean (not touched) |

The control reddens only its own nodes: the seven detector controls and the specificity nodes stay
green in the same run, so the guard is not "reports everything".

### 3.1 CI at head `f66eb7f77145a876f2f262a33eb8ec187f10d61a`

| Check | Conclusion |
| --- | --- |
| `trigger-coverage` | **success** — step log: `409 passed in 4.35s` over the five workflow-corpus guards, i.e. the new guard executed inside the gate |
| `test`, `boot-syntax`, `console-contract`, `posture-currency`, `provider-forensics`, `stellar-contract`, `verdict-step-integrity`, `root-doc-deployment-host`, `Full-history secret scan`, `beta-beta-01-english` | success (11 total) |
| `persistence-contract` | **failure** — `main`'s inherited defect, not this change: failing nodes `tests/test_platform_idempotency.py:109,159,203` (`KeyError: 'detail'`), byte-identical to a local run on `main` `bbf6e67a` and to #831's run `52201648552`, and green on #830's head |
| `beta-beta-02-hausa`, `bundle-beta-evidence` | **failure** — `N-ATLAS external beta validation`, provider-driven |
| `native-arkadia-golden-workflow` | skipped |

Reading the step log rather than the job conclusion is the point: a green `trigger-coverage` would
be satisfied by a step that never ran the guard.

---

## 4. Composition requirement — measured, not assumed

Making the gate watch `main` exposes `main`'s existing red. **Draft #830 repairs it**, and its tree
is green:

```
$ # worktree at origin/prog/pulse-19-platform-envelope-guard-restoration-01
$ python -m pytest tests/test_platform_idempotency.py tests/test_arkadia_one_foundation_acceptance.py -q
63 passed, 2 skipped
```

So the required order is **#830 → this change**. Merged in the other order, the new `main` push run
of the persistence contract is red — truthfully, but resolved by a draft that is already green.

This is the second ordering constraint this queue has produced (#831 needs #830 for the same
reason), and both are the same fact: one merged change invalidated four suites and only one draft
restores them.

---

## 5. Production observation, recorded because it is the only one this pulse has

```
observed_at  2026-12-28T06:19:52Z
GET https://arkadia-qzu4.onrender.com/api/version → HTTP 200
source_revision          bbf6e67a480377734d691d0b437d393d975c590b
revision_source          RENDER_GIT_COMMIT
revision_conflict        false
```

`main` == the deployed revision at that instant, so source↔runtime revision identity is
**VERIFIED** for that observation. That is necessary evidence and nothing more: it is not
behavioural verification, not acceptance, and not commissioning.

Separately, `main` `bbf6e67a` carries a **red** `Deployed revision is the pushed revision`
check-run (`2026-12-27T14:08`), whose log records

```
expected revision: bbf6e67a…
reported revision: cb644565e113f83cd198ac7ec7d7aa498dbd1f89
verdict: MISMATCH
```

`cb644565` is the pulse-11 merge commit, four commits behind `bbf6e67a`. That red is a **stale
red**: the deploy of `bbf6e67a` was still rolling out inside the check's 600-second window and has
since completed (measured above). It cannot be cleared on that commit without a re-run, and a
permanently red check on `main` for a transient is its own small truthfulness defect — recorded,
not repaired.
