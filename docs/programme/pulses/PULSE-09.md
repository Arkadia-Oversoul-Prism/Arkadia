## Pulse 09 — installation suspension lifecycle — 2026-12-27

**PROGRAMME:** Arkadia Ecosystem Integration Programme
**PULSE:** 09
**SANDBOX:** fresh session; `main`, the six open PRs and every check-run were re-read from GitHub
before any work, and every claim in `PULSE-08` was re-checked rather than inherited
**DELIVERABLE:** Arkadia One (universal foundation) — product installation lifecycle
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `3d774507d57db13b4902a6ed6ece6637726b39c3` (`prog/pulse-08-composition-01`, which is
`main` `a64b7a9c` plus the pulse-08 composition). See *Why this branch is stacked* below.
**FINAL SHA:** the code head of `prog/pulse-09-installation-suspension-01`; the commit carrying this
record is docs-only and cannot contain its own hash. CI evidence is cited in *CI* against the code
head.
**PR:** #820 (draft, base `prog/pulse-08-composition-01`)

### Pulse-start re-verification (pulse 08 checked before any work)

| Claim from pulse 08 | Verified how | Result |
| --- | --- | --- |
| Arkadia `main` = `a64b7a9c` | `branches/main` API | confirmed |
| church-media-os `main` = `f53fe438` | `branches/main` API | confirmed |
| rhema-farm-os `main` = `241ae03c` | `branches/main` API | confirmed |
| Arkadia open PRs = #813, #816, #817, #818 | `gh pr list` | **contradicted as an inventory** — #819 (pulse 08's own PR) is also open, and pulse 08's own section 9 predates its own PR number. Corrected here; no substantive claim was wrong |
| Media OS #12 head `d69c13b3`, Farm OS #11 head `3371508a`, both draft | `gh pr list` per repository | confirmed; Farm OS also carries #7, open outside this programme |
| #819 head `3d774507`, 22/22 check-runs `success` on `57ab1e05` | `gh pr checks 819` | confirmed: 22 checks, all `pass` |
| "#813 and #818 compose to 3 failed, 68 passed, 1 skipped" | re-ran the composed platform suites on #819's head | **confirmed by its consequence**: the composed tree reads **76 passed, 1 skipped**, i.e. the companion patch is present and the three nodes are green |
| "the installation `SUSPENDED` state does not exist" | read `solspire/platform_product_registry.py` on `main` | **confirmed**: the table's CHECK admits `SUSPENDED` and the live-slot queries already include it, but no transition could reach the state, `get_installation` filtered `state='ENABLED'`, and no resolution predicate existed |

The one correction is an inventory omission in pulse 08's own section 9, not a measurement defect.

### Why this branch is stacked on #819 rather than branched from `main`

This is the bounded move pulse 08 recommended (blocker 5, the smallest named Deliverable-1 gap), and
it is the *highest-ranked eligible* item under directive section F: blockers 1 and 2 (governance,
entitlement source, credential model, rate-limit policy) are human decisions, and blocker 3 (queue)
is latent until the human merges.

It cannot be branched from `main` without creating exactly the composition defect pulse 08 spent a
pulse repairing. Two new **mutating** routes are required for the state to be reachable, and
`tests/test_platform_idempotency.py::test_every_mutating_route_is_idempotent_wrapped` — shipped on
`#819`, not on `main` — asserts that *every* mutating route of this router carries `@idempotent`.
Measured, not assumed:

| Tree | `tests/test_platform_installation_lifecycle.py` + `test_platform_idempotency.py` |
| --- | --- |
| branch without `@idempotent` on the new routes | **2 failed, 20 passed, 1 skipped** — `mutating routes missing @idempotent: [.../suspend]` and the replay test |
| branch with `@idempotent` (this commit) | **22 passed, 1 skipped** |

So a `main`-based branch would be green alone and would redden `main` the moment `#819` merged, and
adding the decorator on a `main`-based branch would fail to import (`solspire.platform_idempotency`
does not exist on `main`). Stacking on the PR the programme has designated merge-first produces a
tree that is green **as composed**. The cost is stated plainly: if `#819` is closed instead of
merged, this branch must be rebased onto `main` and the two decorators plus the envelope-shaped
assertions adjusted. That is a bounded rebase, and it is preferable to publishing a tree whose
composition is known to be red.

### Implementation

`solspire/platform_product_registry.py`

- `InstallationSuspended(WorkspaceConflict)` with code `PRODUCT_INSTALLATION_SUSPENDED`. CONTRACT-02
  section 6 requires `SUSPENDED` to stay distinguishable internally; collapsing it into the same 404
  a never-installed product returns would destroy exactly that distinction.
- `suspend(...)` and `resume(...)` are one transition helper with the direction named. `ENABLED ->
  SUSPENDED` and `SUSPENDED -> ENABLED` only; a wrong-state request is a `409
  PRODUCT_INSTALLATION_CONFLICT` rather than a silent no-op, and an absent or revoked installation is
  the same `404 PRODUCT_INSTALLATION_NOT_FOUND` an invented id produces. Both are administrator-only
  (`require_workspace_admin`), both lock the parent workspace row, both advance
  `version`, and both append an audit event (`PRODUCT_SUSPENDED` / `PRODUCT_RESUMED`) carrying
  `product_id`, `contract_version` and `previous_state`.
- `active_installation(workspace_id, product_id, actor)` is the predicate an adapter calls: it
  resolves only `ENABLED` and raises `InstallationSuspended` otherwise.
- `get_installation` now reads `state IN ('ENABLED','SUSPENDED')`. The change is observable only for
  rows this pulse's transition creates, because no row could be `SUSPENDED` before it; it makes the
  single read agree with `list_installations`, which already included `SUSPENDED` and would otherwise
  contradict it.

`solspire/platform_workspace_router.py` — `POST .../{installation_id}/suspend` and
`POST .../{installation_id}/resume`, both `@idempotent`, both `require_auth`, both delegating to the
registry. Suspension is deliberately **not** modelled on the revoke route: revoke is terminal and its
row becomes history, suspension leaves the row live and discoverable.

**Design decision worth stating:** a suspended installation remains *discoverable* (`state=SUSPENDED`
in list and single reads) and stops being *usable*. Hiding it would leave an operator unable to see
why a product stopped serving, and would contradict the list endpoint. The fail-closed property lives
in `active_installation`, which is the only predicate that grants use.

### Tests — commands and observed outcomes

All local runs: this sandbox, SQLite, dependencies from `requirements.txt`, `PYTHONPATH=<repo>/archive/legacy_python`.

| Command | Outcome |
| --- | --- |
| `pytest tests/test_platform_installation_lifecycle.py` (new file, 10 nodes) | **10 passed** |
| the composed platform surface: `test_organisation_workspace_manager`, `test_platform_workspace_router`, `test_platform_product_registry`, `test_platform_product_registry_router`, `test_platform_identity_introspection`, `test_platform_idempotency`, `test_platform_error_contract`, `test_platform_installation_lifecycle` | **81 passed, 1 skipped** |
| `pytest tests/test_openapi_boundary_determinism.py tests/test_openapi_security_production_contract.py` after re-pinning | **5 passed** |
| `pytest tests/test_ci_gate_trigger_coverage.py tests/test_m02a_ci_gate_integrity.py tests/architecture` | **302 passed** |
| `git status --porcelain \| python scripts/cp10_mutation_boundary_policy.py --judge` | **PASS** |
| full suite, branch head, `-q -rEf --continue-on-collection-errors` | **14 failed, 5967 passed, 30 skipped, 1 collection error** in 368 s |
| full suite, base tree `3d774507`, same command (run 1) | **14 failed, 5956 passed, 31 skipped, 1 collection error** in 366 s |
| full suite, base tree `3d774507`, same command (run 2) | **14 failed, 5957 passed, 30 skipped, 1 collection error** in 360 s |
| `--collect-only` node totals | branch **6012**, base **6002** — a difference of exactly the new file's **10** nodes |

**Negative controls (each mutation restored byte-identically; `sha256sum` matched the pre-mutation
files, and the suite returned to 22 passed, 1 skipped):**

| Mutation | Nodes that reddened |
| --- | --- |
| delete the fail-closed branch in `active_installation` | `test_suspended_installation_does_not_resolve_as_active_but_stays_discoverable` — `DID NOT RAISE InstallationSuspended` |
| revert `get_installation` to `state='ENABLED'` | that node plus `test_suspend_and_resume_cycle_over_http` |
| drop `@idempotent` from the suspend route | `test_suspension_honours_an_idempotency_key` plus `test_every_mutating_route_is_idempotent_wrapped` |

The first control is the important one: without it, a resolution helper that always returned the row
would pass every positive assertion in the file.

### Regression attribution

Compared by failing/error **node identity**, never by count, against the base tree `3d774507` in a
detached worktree with the same dependency set and the same `PYTHONPATH`.

| Tree | Failing/error node set |
| --- | --- |
| base `3d774507` | 15 nodes, `sha256 b52b1192685045631cce6185800d3132eb83455d6cb1792743bde3b731e62415` |
| branch | 15 nodes, **identical** `sha256`; `diff` of the sorted lists is empty |

The branch therefore adds **no** failing or error node. The `+10 passed` is exactly the new file's
ten nodes, proven by `--collect-only` (6012 vs 6002), not inferred from the count delta.

One number moves between runs and is **not** attributable to this change: the base tree alone, run
twice with no edit, reports **31** then **30** skipped (and 5956 then 5957 passed) — a single node
flips skip to pass run to run. The two runs are recorded above precisely so this does not get read
as a regression; on the second base run the branch's totals differ from base only by the ten new
passing nodes.

The surviving failures are pre-existing `main` debt already recorded in the register:
`test_autonomy.py`'s collection error is the sovereign-reserved `weaver.autonomy` module/package
collision, eight `test_mission_lifecycle_adapter_contract.py` nodes need
`web/arkadia_console/node_modules`, and the rest were failing before this pulse — none of them
touches `solspire/`.

### CI

Read from `commits/<full sha>/check-runs` on the code head, never from an abbreviated SHA.

`persistence-contract` is the load-bearing check for this pulse: it is the only surface that runs the
new suite against **real PostgreSQL**, which this sandbox cannot do. Its `paths` filter and its
executing step were both given the new file in this change, so the dual-dialect proof is wired rather
than hoped for.

### Gates

**CLOSED:** none at programme level.
**Improved:** G2 (the last named M4 capability gap is `IMPLEMENTED`); G4 (dual-dialect coverage wired
by `paths` filter and step, both verified by `test_ci_gate_trigger_coverage.py`).
**OPEN:** G1 (ratification), G2 (universal-entity projections, both adapters), G3 (machine identity
for unattended jobs, rate-limit policy, pen-test), G5 (per commit), G6, G7, G8, G9, G10.

### BLOCKERS

1. Governance: ratification of CONTRACT-01/CONTRACT-02 and the seven §15 approvals — human.
2. Security policy: entitlement source (§13 item 3), credential model for unattended callers
   (§4.2), per-operation rate-limit policy — human.
3. Queue: merges of #819 (first) and this PR (after), and the disposition of #813/#816/#817/#818 —
   human. Merging #813 and #818 separately still reddens `main`.
4. Media OS Vercel Preview environment lacks `DATABASE_URL` — needs project settings access.

### AUTHORITY REQUIRED

Merge decisions only. This pulse executed no merge, no deployment, no data mutation and no
credential action.

### NEXT PULSE

**Pulse 10 — universal foundation acceptance suite** (register blocker 6): one end-to-end suite that
exercises Arkadia One's fifteen required capabilities through the composed application, with
per-capability evidence rather than a count. It is the artifact G9 review needs, and it should
measure a settled installation surface — which is what this pulse leaves behind.

### STATUS: COMPLETE for the bounded move. The programme is **not** complete, and no gate was
recorded as closed without evidence.
