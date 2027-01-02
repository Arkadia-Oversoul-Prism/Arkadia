# AO-INTEGRITY-01 — Ecosystem reconciliation and acceptance

Programme: ARK-ECOSYSTEM-001 · Issue: #923 · Mode: **read / inspect / measure / report only**

No fix, no merge, no deployment, no data mutation and no production call that writes was
performed. Every claim below carries the command or artifact that produced it.

| Item | Value |
|---|---|
| Sandbox | fresh container, `python3.13`, `gh` 2.x, deps from `requirements.txt` |
| Verified heads | `Arkadia` `c49f6e6dd1e72d6aa4fa59670efc06942353ed4e` · `church-media-os` `93acb10fec9466e01aef5335882129c1b4e31717` · `rhema-farm-os` `8c6c6ac8bdc12fde404cd7c346ca11f01934f3ef` |
| Method | `gh api` reads, `git` object inspection, local test execution, one read-only HTTP GET per product host |
| Registers | `registers/01`–`06`, raw evidence in `evidence/` |

---

## 1. Headline

Three facts determine the state of the programme, and all three are measured, not inferred:

1. **`Arkadia` `main` does not import.** `solspire/platform_workspace_router.py:1554` raises
   `SyntaxError: expected 'except' or 'finally' block`. The `record_event` handler
   (introduced by `059d01af1`, PR #917) lost its `except` clause and the next route decorator was
   glued onto the `try` body. `python3 -m py_compile` on that file fails, so the platform surface
   cannot be served at all.
2. **That PR was merged with 13 failing checks**, including `test`, `boot-syntax`,
   `router-composition`, `adapter-conformance` and `security-metadata`. `main` has no branch
   protection and no rulesets, so nothing was required to be green.
3. **Most of the work the programme reports as merged is not on any default branch.** 14 Arkadia,
   11 Media OS and 4 Farm OS pull requests were merged into short-lived feature branches. The
   default branches are missing 54 (Arkadia), 43 (Media) and 34 (Farm) files that exist on those
   branches — including four Media OS Prisma migrations and three Farm OS ones.

Consequence: Arkadia One cannot serve a request, both product adapters therefore cannot reach it,
and the capability matrix's `PRESENT` rows describe code that is not executing anywhere.

---

## 2. Repository and merge-graph reconciliation

### 2.1 Repository register (register 01)

| Repository | Default | Verified head | Pushed | Protection | Rulesets |
|---|---|---|---|---|---|
| Arkadia | `main` | `c49f6e6d` | 2027-01-01T23:10:39Z | `enabled: false` | 0 |
| church-media-os | `main` | `93acb10f` | 2027-01-01T17:13:58Z | `enabled: false` | 0 |
| rhema-farm-os | `main` | `8c6c6ac8` | 2027-01-01T18:14:11Z | `enabled: false` | 0 |

`GET /repos/{r}/branches/main` reports `protection.enabled = false` on all three.
`GET /repos/{r}/branches/main/protection` returns **403 `Resource not accessible by
integration`**, so the admin-scoped detail (required checks, review counts) is *unreadable* with
this credential rather than proven absent. Rulesets are readable and are empty. Practical effect
is the same either way: **no check was required for the merges below.**

### 2.2 PR inclusion (register 02)

Classification is by ancestry of the merge commit *and* the PR head against the verified default
branch, then by per-file blob comparison for anything not integrated.

| Repository | PRs read | Integrated | Merged to a feature branch | Open |
|---|---|---|---|---|
| Arkadia | 100 | 86 | **14** | 0 |
| church-media-os | 30 | 18 | **11** | 1 (#30) |
| rhema-farm-os | 29 | 23 | **4** | 2 (#28, #29) |

Stranded Arkadia PRs: #823, #829, #856, #857, #864, #865, #866, #893, #894, #899, #900, #910,
#911, #913. Each was merged into a `prog/pulse-*`, `feat/*`, `fix/*` or `security/*` branch that
is not an ancestor of `main`.

Stranded Media OS PRs: #15, #18, #21–#29 — the entire second half of the product
(finance/costing, data protection, production projects, post-production, distribution,
reporting/analytics, domain acceptance).

Stranded Farm OS PRs: #24–#27 (queue composition, e2e record/division repair, canine operations,
reporting/forecasting).

### 2.3 What is actually absent (not merely "different")

Per-file blob comparison against each default branch, taking the head of each chain:

| Chain head | Files changed | Absent from `main` | What the absence means |
|---|---|---|---|
| media `#29` (`02cea1d2`) | 61 | **43** | 4 Prisma migrations (`data_protection`, `production_projects`, `operational_finance`, `post_production`), 7 `src/lib/domain` modules, 6 app pages, 15 tests |
| farm `#27` (`0959ffc0`) | 40 | **34** | 3 Prisma migrations (`canine_certificates`, `farm_forecasts`, `workforce_and_responsibilities`), 16 API route files, 6 lib/service modules, 7 tests |
| arkadia `#913` (`14ffb29b`) | 47 | 0 | content reached `main` by another route; the PR is redundant, not lost |

`files_absent_from_main` is the only sound measure here. A non-empty `git diff main...head` alone
proves nothing, because a stranded branch is also *behind* `main`; the blob comparison separates
"absent" from "older version of a file that is present".

### 2.4 The composition PRs, verified against the tree

| PR | Merge | Files carried | Verified effect on `main` |
|---|---|---|---|
| #918 "all eleven universal types bound" | `52bbb2e7` | **7** (4 docs, 2 tests, 1 doc) | **claim not reproducible** — see §3.2 |
| #919 pulse 103 | `152fe4bc` | 1 (doc) | record only |
| #920 pulse 104 | `ba0998c7` | 1 (doc) | record only |
| #921 pulse 105 Farm proof | `3a44a6ed` | 11 (proof script, fixtures, tests, evidence, doc) | present, but the proof ran against a **local dev-mode** platform at revision `08898620` (§5.2) |
| #922 strategic records | `c49f6e6d` | 3 (docs) | record only |

The two product recovery PRs are open, unmerged, and mergeable against the verified heads:
media **#30** (63 files, +11 180/−128) and farm **#28** (9 files, +356/−12) followed by **#29**
(52 files, +4 932/−64, stacked on #28).

---

## 3. Universal platform contract

### 3.1 Measured capability matrix (register 03)

Static inventory plus a real test run per entity, on `main` `c49f6e6d`:

| Universal type | Module | Lines | Routes declared | Tests present | Tests execute on `main` |
|---|---|---|---|---|---|
| ORGANISATION | `platform_organisation_entity.py` | 106 | yes | yes | **no — collection error** |
| WORKSPACE | `organisation_workspace_manager.py` | 1023 | yes | yes | **no — collection error** |
| PERSON | `platform_person_entity.py` | 486 | **0** | yes | **no — collection error** |
| PROJECT | `platform_project_entity.py` | 382 | 7 | yes | **no — collection error** |
| TASK | `platform_task_entity.py` | 701 | 10 | yes | **no — collection error** |
| APPROVAL | `platform_task_entity.py` | 701 | 4 | inside task suite | **no — collection error** |
| DELIVERABLE | `platform_deliverable_entity.py` | 585 | 8 | yes | **no — collection error** |
| ASSET | `platform_asset_entity.py` | 614 | 10 | yes | **no — collection error** |
| RESOURCE | `platform_resource_entity.py` | 713 | 9 | yes | **no — collection error** |
| PRODUCTION | `platform_production_entity.py` | 445 | 8 | yes | **no — collection error** |
| EVENT | `platform_event_entity.py` | 458 | 1 (**inside the broken file**) | yes | **no — collection error** |

Every one of the eleven is `IMPLEMENTED` as a module. **None is `EXECUTED` or `TESTED` on
`main`**, because every suite imports the router that does not compile. `PERSON` is additionally
unrouted: `platform_workspace_router.py:26` imports `get_person_manager` and never uses it.

The baseline at `5727edfe` (the parent of the breaking merge) collects these suites and reports
**891 passed** in the same subset, which is why the breakage is attributable rather than assumed.

### 3.2 Claim versus tree

`solspire/platform_entity_envelope.py` on `main` declares:

```
BOUND_TYPES = (ORGANISATION, WORKSPACE, PROJECT, TASK, APPROVAL, DELIVERABLE, ASSET, RESOURCE, PRODUCTION)
unbound_universal_types() -> ('PERSON', 'EVENT')
```

PR #918's body states `BOUND_TYPES: 6 of 11 ──▶ … ──▶ 11 of 11 unbound == ()`, a router of
**2106 lines with 92 decorators**, and that it promoted the `Universal entity contracts` row from
`PARTIAL` to `PRESENT`. Measured on `main`: **9 of 11 bound**, `unbound == ('PERSON','EVENT')`,
router **1846 lines / 83 decorators**, and `52bbb2e7` touches neither the envelope nor the
router.

The composition happened on the PR branch; the merge carried the documentation and the tests
only. The capability row therefore claims a state the tree does not have. This is the single most
important integrity finding after the broken build, because the row is what a reader trusts.

---

## 4. Security and trust boundary

| Control | Where enforced | Code state on `main` | Test state |
|---|---|---|---|
| Token signature verification | `api/auth.py` `verify_firebase_token` | verified when Firebase credentials exist; **in `_dev_mode` the JWT payload is decoded with no signature check** and only a debug log records it | `test_platform_identity_introspection` — **error (blocked)** |
| Credential routes | `api/key_routes.py` | `/api/provider-keys` and `/api/tts/keys` now require `require_sovereign` (access_level ≥ 3), with a fail-closed import fallback | `test_credential_route_authorization` — **error (blocked)** |
| Tenant isolation | workspace managers resolve membership before returning records | present in code; the 14-scenario proof exercised two subjects | proof PASS locally; not re-runnable on `main` |
| Audit provenance | `solspire/platform_audit_chain.py` | hash-chained, verifier present | suite blocked by import error |
| Product trust model | both adapters | **per-request user bearer token**, no service account, no shared secret, one token per outbound request | conforms to CONTRACT-02 §4.3 as written |
| Revocation | `…/product-installations/{id}/revoke|suspend|resume` | routes declared | blocked |

The previous pulse's Critical finding **F-1 (unauthenticated credential writes) is repaired in
code** — `Depends(_require_sovereign)` is present on `POST /api/provider-keys`,
`DELETE /api/provider-keys/{provider}` and both `/api/tts/keys` routes. It cannot be *verified*
today because the test that proves it cannot import the application. `IMPLEMENTED`, not `TESTED`.

`F-2` (dev-mode decodes without verifying a signature) remains open and is only dangerous where a
deployment runs without Firebase credentials; the fail-open is silent apart from a debug log.

---

## 5. CI, regression and deployment

### 5.1 CI cannot see the default branch

- `provider-routing.yml` is the workflow that runs the **full suite**
  (`python -m pytest tests/ -q -rEf --continue-on-collection-errors`). Its triggers are
  `pull_request` + `workflow_dispatch` — **there is no `push` trigger**, and on PRs it is gated by
  ~25 path filters.
- 57 of 65 workflows have a `push` trigger and **51 of those are path-filtered**, so a merge that
  touches only documentation runs almost nothing. At `c49f6e6d` a `main` push produced two runs
  (`security-secret-scan`, `Runtime Revision Identity`).
- At `3a44a6ed` the `main` push ran the suite-bearing checks and **failed**: `Boot Syntax
  Boundary`, `Platform adapter conformance`, `Stellar Cartography Contract`, `Operator Console
  Posture Currency`, `economic-seam-engine`. Those failures were not acted on.

So "CI is green on the PR" is not evidence about the merge commit, and no workflow asserts the
default branch's health.

This pull request demonstrates the filter blindness directly: a 36-file documentation-only change
runs **7** checks, and none of them imports the application, so the break in §1 is invisible to
them. The one failure, `native-arkadia-golden-workflow`, is the live N-ATLaS provider returning
503 from an external runtime — not evidence about the tree.


### 5.2 Local execution on the verified head

| Run | Command | Result |
|---|---|---|
| platform/entity subset, `main` | `pytest tests/ -k "platform or entity or foundation_acceptance"` | **19 failed, 366 passed, 81 errors** |
| same subset, baseline `5727edfe` | same | **4 failed, 891 passed, 24 errors** |
| full suite, `main` `c49f6e6d` | `pytest tests/ -q --continue-on-collection-errors` | **111 failed, 6146 passed, 43 skipped, 2 xfailed, 190 errors** (427 s), **296 distinct failing/error nodes** |
| full suite, baseline `5727edfe` | same | **17 failed, 6969 passed, 43 skipped, 2 xfailed, 24 errors** (496 s), **41 distinct nodes** |
| Farm proof artifact | `docs/control-plane/evidence/prog-pulse-105-farm-integration-proof-01/farm-proof.json` | 14/14 PASS against `http://127.0.0.1:57193`, `auth_mode: dev-mode (token signature NOT verified)`, platform revision **`08898620`**, disposable SQLite |

The proof is a real HTTP exchange, not a mock, and it declares its own exclusions (no Firebase
signature verification, product-side stand-in database, no deployed environment, no acceptance).
That honesty is worth preserving; what it does **not** establish is a deployed or commissioned
integration, and it predates the break in §1.

Attribution by node identity, not by count: **294 nodes fail on `main` that did not fail at
`5727edfe`**, and every one sampled traces to the import error (e.g.
`tests/test_credential_route_authorization.py` → `from solspire.platform_workspace_router import
router` → `SyntaxError: line 1554`). 39 nodes failed at the baseline and do not fail on `main`;
they are **not** repairs — `tests/test_mission_lifecycle_adapter_contract.py` passes 10/10 in
isolation on both trees, which is the order-dependent class already recorded for that module.
Node sets are preserved verbatim in `evidence/failing-nodes-*.txt`.


### 5.3 Deployment reconciliation (register 01, `deployment` blocks)

| Product | Config | Observed |
|---|---|---|
| Arkadia | `railway.json`, healthcheck `/api/heartbeat`, revision endpoint `/api/version` | **unreachable** — DNS resolves (Cloudflare/Render edge), 100 s across two attempts, 0 bytes. Cannot distinguish cold start, outage or egress block from here. |
| Media OS | `render.yaml` (`church-media-os`, `autoDeploy: true`), `vercel.json` | no public host recorded in the repository; **deployed revision unknown** |
| Farm OS | Vercel | `GET /api/health` → **200** `{"status":"ok","service":"rhema-farm-os","time":"2027-01-01T23:26:47Z"}`; **no revision field**, so the running commit cannot be tied to `8c6c6ac8` |

No product reports the revision it is running in a form this audit can compare. `G7` and `G10`
are therefore open for all three, independently of the code state.

### 5.4 Performance

The issue asks whether performance regressed. It cannot be measured: the API does not import, so
no latency baseline can be taken on `main`. Recorded as `NOT RUN (blocked by F-01)`, not as a pass.

---

## 6. Findings, ranked

| ID | Sev | Finding | Evidence |
|---|---|---|---|
| F-01 | **Critical** | `Arkadia` `main` is not importable (`platform_workspace_router.py:1554`); the API cannot start; 190 collection errors | `py_compile`, blame `059d01af1`, junit |
| F-02 | **Critical** | A PR with 13 failing checks was merged to `main`; no branch protection or ruleset on any of the three repositories | `gh pr checks 917`, `branches/main` |
| F-03 | **High** | The full-suite workflow has no `push` trigger and is path-gated on PRs; `main` health is never asserted | `provider-routing.yml` |
| F-04 | **High** | Capability claim ≠ tree: #918 reports 11/11 bound, 92 decorators, row `PRESENT`; tree has 9/11 and 83 | envelope module, `show --stat` |
| F-05 | **High** | 29 PRs across three repos merged to feature branches; 43 Media and 34 Farm files, including 7 migrations, absent from default branches | per-file blob comparison |
| F-06 | **High** | Media OS and Farm OS are therefore incomplete on their default branches: finance, data protection, production projects, post-production, distribution, reporting (Media); canine operations, forecasting, workforce (Farm) | absent migration list |
| F-07 | Medium | `PERSON` has no route; `EVENT`'s only route sits inside the broken file — 2 of 11 universal types have no working surface | router inventory |
| F-08 | Medium | Dev-mode auth decodes JWTs without signature verification (fail-open, debug-log only) | `api/auth.py` `_dev_mode` path |
| F-09 | Medium | Deployed revision unverifiable for all three products; Arkadia host unreachable | HTTP observations |
| F-10 | Medium | The integration proof runs dev-mode, local, at a superseded revision; `G7` cannot close on it | `farm-proof.json` |
| F-11 | Low | No product-side test asserts the platform contract against a *running* platform in CI | workflow inventory |

Verified as **sound** and worth protecting: product pins match the live default branches exactly
(`93acb10f`, `8c6c6ac8`), the adapter files exist at those pins, all six adapter endpoint shapes
match declared routes, both adapters use per-request user tokens with no shared secret, and the
farm proof declares what it does not claim.

---

## 7. Remediation candidates (not implemented)

Ordered by the directive's rank. None of these was executed; each needs authority.

| # | Move | Why first | Gate closed | Authority |
|---|---|---|---|---|
| R-01 | Restore the missing `except WorkspaceError` clause in `record_event` and prove `import api.main` | everything else is unmeasurable while the app cannot import; smallest possible diff | G2, G4, G5 | engineering (PR only) |
| R-02 | Land the product recovery PRs (media #30, farm #28 then #29) after R-01 | recovers 7 migrations and ~77 files that the programme already reports as delivered | G2, G4 | **human merge** |
| R-03 | Require `boot-syntax` + `test` + `router-composition` on `main`, and add a `push` trigger to the full-suite workflow | prevents F-02/F-03 recurring; without it every later gate is advisory | G5 | **human, repo settings** |
| R-04 | Re-run the eleven entity suites on the repaired tree; correct the capability row to the measured value | F-04 is a documentation-integrity defect and must be closed by measurement | G2, G4, G8 | engineering |
| R-05 | Route `PERSON`, and move `EVENT` out of the broken block | completes the 11-type surface claim honestly | G2 | engineering |
| R-06 | Publish a revision identity for all three products and re-run the proof against a real deployment with verified tokens | the only route to `G7`; requires deployment authority | G6, G7, G10 | **human, deploy** |

---

## 8. Gate ledger

| Deliverable | G1 arch | G2 impl | G3 sec | G4 test | G5 CI | G6 integ | G7 ops | G8 docs | G9 accept | G10 comm |
|---|---|---|---|---|---|---|---|---|---|---|
| Arkadia One | PARTIAL | **BLOCKED** (F-01) | PARTIAL | **FAIL** | **FAIL** | n/a | OPEN | PARTIAL | OPEN | OPEN |
| Media OS | PARTIAL | PARTIAL (F-05) | UNPROVEN | PARTIAL | UNPROVEN | PARTIAL | OPEN | PARTIAL | OPEN | OPEN |
| Farm OS | PARTIAL | PARTIAL (F-05) | UNPROVEN | PARTIAL | UNPROVEN | PARTIAL | OPEN | PARTIAL | OPEN | OPEN |

`PARTIAL` means some evidence exists and some required element is missing; `UNPROVEN` means the
evidence could not be obtained in this sandbox. No gate is recorded as closed on inference.

---

## 9. What this audit could not determine

- Branch-protection detail (required checks, review requirements) — the API returns 403 for this
  credential. Rulesets are readable and empty.
- Whether `arkadia-qzu4.onrender.com` is down, cold, or blocked — 100 s, 0 bytes, DNS resolving.
- The deployed revision of any of the three products.
- Media OS's public host.
- Performance characteristics on `main`.
- Whether the stranded branches still build after rebasing; only their content relative to
  `main` was measured.

## 10. Reproduction

```bash
export GH_TOKEN="$GITHUB_TOKEN"
git fetch --all --prune
git rev-parse origin/main                       # c49f6e6dd1e72d6aa4fa59670efc06942353ed4e
python3 -m py_compile solspire/platform_workspace_router.py   # SyntaxError at :1554
gh pr checks 917                                # 13 failing
python3 -m pytest tests/ -q --continue-on-collection-errors   # 111F / 6146P / 190E
python3 -c "from solspire.platform_entity_envelope import unbound_universal_types as u; print(u())"
```

Registers: `registers/01-repository-register.json` … `registers/06-remediation-candidates.json`.
Raw captures: `evidence/`.
