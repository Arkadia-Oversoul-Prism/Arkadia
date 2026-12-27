<!-- Extracted verbatim from origin/main (docs/programme/ARK-ECOSYSTEM-001-REGISTER.md)
     during the pulse-08 register split. Pulses 01, 02, 03 and 03b are recorded here
     exactly as they were published inline. Append-only: do not edit. -->

## Pulse 03b — merge execution under explicit owner authorization — 2026-12-26

**PROGRAMME:** Arkadia Ecosystem Integration Programme
**PULSE:** 03b (same sandbox as pulse 03, merge-only)
**AUTHORITY:** the owner wrote "merges of #812, #811, #810 and #11 authorized". That authorises the
four merges and nothing else: no deployment, no data mutation, no credential action, no
commissioning. rhema-farm-os **#7** was not authorised and was left untouched.
**REPOSITORIES:** `Arkadia-Oversoul-Prism/Arkadia`, `Arkadia-Oversoul-Prism/church-media-os`
**BASE SHA:** Arkadia `6bfaa083`, church-media-os `a0cc17cc`
**FINAL SHA:** Arkadia `3f74ac9e`, church-media-os `f53fe438`

**BOUNDED MOVE:** merge the four authorised PRs, in dependency order, with the exact head verified
and its checks read before each merge.

**MERGE RECORD**

| PR | Repo | Head verified | Checks at merge | Result |
| --- | --- | --- | --- | --- |
| #811 | Arkadia | `8b42c9ad` | 20/20 `SUCCESS` | merged `5c549348` |
| #812 | Arkadia | `1d6340b4` → rebased `8bba4464` | 20/20 `SUCCESS` on the rebased head | merged `3f74ac9e` |
| #11 | church-media-os | `963ae91e` | `CI`, validation, Vercel comments `SUCCESS` | merged `f53fe438` |
| #810 | Arkadia | this commit | see the PR | merged last, so it records final `main` |

**THE COMPOSITION DEFECT THE ORDER EXPOSED, AND HOW IT WAS HANDLED.** #811 and #812 both re-pinned
the same OpenAPI inventory and both edited the same assertion lines, so merging #811 first turned
#812 `CONFLICTING` within seconds. The conflict was not resolved by choosing a side:

1. The branch was rebased onto `5c549348` and every conflict read individually.
2. The inventory figure was re-derived from the **composed application**, not from arithmetic:
   `#811` took the tree from 381 to **386** (five registry operations, not the fifteen the pulse-02
   sweep implied), so `/me` makes **387**. Both count pins were set to 387.
3. The fixture was regenerated from the composed app and compared to the auto-merged file:
   **byte-identical**. The pin is therefore a measurement; the textual auto-merge happened to be
   right, and the register says so rather than claiming a repair was needed.
4. `solspire-postgres-persistence.yml` was resolved as a **union**, so the gate runs registry **and**
   identity suites rather than one silently replacing the other.
5. `/me` now returns the shared `CONTRACT_VERSION` instead of a second `"1"` literal — the rebase
   would otherwise have introduced exactly the two-sources-of-truth drift this programme keeps
   finding.
6. Composed-tree evidence before pushing: **261 passed** (identity + registry + workspace + manager
   + both pins + route composition + trigger coverage), **24 passed** (architecture + gov04), CP10
   judge **PASS**, and 20/20 checks green on the rebased head before the merge.

**POST-MERGE VERIFICATION.** church-media-os `main` `f53fe438` now runs `CI` **success** and
validation **success**; `a0cc17cc` failed `CI` identically to the registered defect, so the repair is
proven on `main`, not just on the branch. Arkadia `main` `3f74ac9e` carries the merged slices; its
post-merge check-runs were still settling when this register commit was written, so they are recorded
as *pending* rather than claimed green.

**GATES CLOSED:** G5 for `5c549348`, `8bba4464`/`3f74ac9e` and `963ae91e`; the platform registry
slice and the identity slice move IMPLEMENTED + TESTED → **DELIVERED** (in `main`). Blocker 3
(broken Media OS pipeline) closes on evidence: green `CI` on `main`.
**GATES OPEN:** G1, G2 (entitlement source, idempotency keys, non-human identity, installation
`SUSPENDED`, both adapters), G3 (rate limiting, pen-test, machine identity), G6, G7, G8, G9, G10.

**STATUS: COMPLETE** for the bounded move.

## Pulse 03 — 2026-12-26

**PROGRAMME:** Arkadia Ecosystem Integration Programme
**PULSE:** 03
**SANDBOX:** fresh automation session (no pre-cloned state; all three repositories re-read from
GitHub, nothing carried over from pulse 02's sandbox)
**DELIVERABLE:** Arkadia One (universal foundation)
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `6bfaa083947de26b8748c7d6644e7573d1ae25b3` — verified with `git ls-remote` at pulse start
**FINAL SHA:** `1d6340b4` on `feat/platform-identity-introspection-01`
**PR:** **#812** (draft); this register update rides on **#810**

**RE-RANKING AT PULSE START, AND WHY PULSE 02's RECOMMENDATION WAS NOT FOLLOWED VERBATIM.**
Pulse 02 section 8 recommended a Media OS domain audit plus one missing domain. Two measured facts
changed the ranking, so the departure is recorded rather than silent:

1. Directive section F ranks *missing universal capabilities* (item 4) above *incomplete product
   workflows* (item 6), and section D makes Deliverable 1 the foundation Deliverables 2 and 3
   depend on. `/api/platform/v1/me` is specified in CONTRACT-02 section 5.1 and was unbuilt.
2. Media OS `CI` is still red on `main`: `a0cc17cc` carries one failing check-run, and the `verify`
   job in `.github/workflows/ci.yml` sets `DATABASE_URL` to `127.0.0.1:5432` without declaring a
   PostgreSQL service. A Media OS implementation pulse therefore cannot reach **G5** on its own
   branch without duplicating #11 or stacking on it — both of which this programme treats as
   defects to avoid, not conveniences.

Blocker 6 was therefore promoted above blocker 7. The Media OS domain audit and the first missing
domain stay open, unchanged, as the next product-side move.

**BOUNDED MOVE:** implement identity introspection at `GET /api/platform/v1/me`
(CONTRACT-02 section 5.1), freezing one canonical subject serialization, on the Arkadia tree whose
CI is green.

**IMPLEMENTATION**

- `solspire/platform_workspace_router.py`: `GET /me` returns `subject_ref`, `provider`, `email`,
  `email_verified`, `contract_version` and sets `Cache-Control: no-store`. A blank subject returns
  401 `subject_unresolved` instead of a placeholder identity.
- `solspire/organisation_workspace_manager.py`: new `canonical_subject_ref()`; `create()`,
  `list_for_subject()` and `get_for_subject()` now share it. This is the whole point of the slice:
  the reference `/me` returns is the exact key membership rows use, so the two surfaces cannot
  drift onto different serializations.
- `email_verified` requires the boolean `true`. A claim value of the string `"false"` is *not*
  coerced into a verified address; fail-closed beats convenient.
- The response carries no authorization: `role`, `access_level`, `status` and any forged claim on
  the `user` dict are asserted absent from the serialized body.
- OpenAPI auth-boundary inventory re-pinned **381 -> 382**, additions only, all `firebase_bearer`,
  no existing operation reclassified. Both count pins and the named-route inventory set were
  updated in the same commit.
- `solspire-postgres-persistence.yml` now selects and runs the new suite, so the dual-dialect
  proof is CI evidence, not a local claim.

**TESTS (local, SQLite, this branch)**

| Command | Outcome |
| --- | --- |
| `pytest tests/test_platform_identity_introspection.py` | **13 passed** |
| `pytest …test_platform_identity_introspection.py …test_openapi_boundary_determinism.py …test_openapi_security_production_contract.py …test_platform_workspace_router.py …test_organisation_workspace_manager.py` | **35 passed** |
| `pytest tests/architecture tests/test_gov04_platform_preconditions.py tests/test_platform_workspace_router.py` | **27 passed** |
| `pytest tests/test_ci_gate_trigger_coverage.py tests/test_gate_filter_selection.py` | **274 passed** |
| `pytest tests/ -q -rEf --continue-on-collection-errors` | **19 failed / 5840 passed / 30 skipped / 2 xfailed / 1 error** in 362 s |
| `git diff --name-only main \| python scripts/cp10_mutation_boundary_policy.py --judge` | **PASS** |

**Attribution, measured in this sandbox rather than assumed.** A pristine `6bfaa083` worktree run
over the nine files containing the failures reports **18 failed + 1 error**; this branch's
identical nine-file run reports **18 failed + 1 error** — the same node set. The passed counts are
not comparable across trees (dependency-set dependent) and are not used as evidence.

One node appears **only** in the full-suite run:
`tests/test_console_posture_currency.py::test_the_map_derivation_point_is_a_real_commit`. It passes
in isolation on both trees (**32 passed** each) and passes in an identical 81-module ordered
prefix run on this branch. It reads `MAP_DERIVED_FROM=ae847dd` from `web/console/src/lib/revision.ts`,
which this branch does not touch, and `git cat-file -e ae847dd^{commit}` succeeds locally. Ten of the
nineteen failures are the known `test_mission_lifecycle_adapter_contract.py` environment gap and the
single error is the sovereign-reserved CE-01 `weaver.autonomy` collision. **The polluter was not
identified** — that is recorded as an open question, not as a resolved non-regression. Treat this
node as an unisolated full-suite side effect until someone bisects it; do not cite it against any
branch.

**CI:** **20/20 check-runs `SUCCESS` on `1d6340b4caf54ed1957646a67a121ccb554f9930`** — `test`
(full suite), `persistence-contract` (the new suite under real PostgreSQL), `boundary`,
`security-metadata`, `router-composition`, `posture-currency`, `trigger-coverage`, `boot-syntax`,
`baseline-fingerprint`, `stellar-contract`, `mvp2-validation`, `identity-governance`,
`verdict-step-integrity`, `provider-forensics`, `beta-beta-01-english`, `beta-beta-02-hausa`,
`bundle-beta-evidence`, `native-arkadia-golden-workflow`, `console-contract` and the full-history
secret scan. Two notes for future attribution: `posture-currency` is **green in CI**, which
independently confirms the extra full-suite node above was a sandbox artifact rather than a property
of the tree; and `test` being green while the sandbox reported 19 failures is the known dependency-set
gap, so node identity — never totals — is the comparable quantity.

**EVIDENCE:** this section; PR **#812**; `tests/test_platform_identity_introspection.py`; the
regenerated `tests/fixtures/openapi_auth_boundaries.json`; the check-run list for `1d6340b4`.

**Note on this register's own PR.** #810's head is `UNSTABLE`, and the cause is the live external
provider, measured twice on the same commit. On `378fdb10` the workflow `N-ATLAS external beta
validation` failed with `RUN_FAILED: external runtime did not return usable inference` in
`beta-01-english` (and `bundle-beta-evidence` then failed only because that evidence file said
FAILED). Rerunning the failed jobs on that same commit turned both green and moved the failure to
`native-arkadia-golden-workflow` with
`ModelUnavailable: N-ATLaS Gradio runtime error: provider emitted error event with null/empty data`.
The same workflow was green two commits earlier at `600052d0`. A failure that migrates between jobs
on an unchanged tree is a property of the provider, never of the tree; do not cite this workflow's
result as evidence about a commit.

**GATES CLOSED:** **G5** for `1d6340b4` (20/20 `SUCCESS`). G2 for CONTRACT-02 section 5.1 moved from
absent to IMPLEMENTED + TESTED; G3 gained forged-claim, fail-closed-subject and no-store properties;
G4 evidence refreshed. No programme-level deliverable gate closed.
**GATES OPEN:** G1, G2 (entitlement source, idempotency keys, non-human identity, installation
`SUSPENDED` endpoint, both adapters), G3 (rate limiting, pen-test, machine identity), G6, G7, G8 (no
adapter runbook), G9, G10.

**AUTHORITY REQUIRED:** merge of #812 (and the still-open #810/#811/#11); everything in section 9.

**STATUS: COMPLETE** for the bounded move. The programme is not complete and no gate was marked
closed that lacks evidence.

## Pulse 02 — 2026-12-26

**PROGRAMME:** Arkadia Ecosystem Integration Programme
**PULSE:** 02
**SANDBOX:** fresh automation session (no pre-cloned state; repositories cloned from GitHub)
**DELIVERABLE:** Arkadia One (universal foundation)
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `6bfaa083947de26b8748c7d6644e7573d1ae25b3` — verified with `git ls-remote` at pulse start
**FINAL SHA:** `8b42c9ad` on `feat/platform-product-registry-01`
**PR:** **#811** (draft), this register update rides on **#810**

**BOUNDED MOVE (M4):** implement the product registry and installation slice of CONTRACT-02
section 5.4 at `/api/platform/v1` — registration, organisation association, installation state and
revocation — server-enforced, bound to authenticated organisation administrators, with no machine
credential and no adapter. Chosen because it is the highest-ranked blocker whose dependencies are
already merged: without a registry there is no scoped, revocable product identity for any adapter,
and every future adapter would either forward a human token implicitly or invent trust.

**IMPLEMENTATION**

- `solspire/platform_product_registry.py` (new): code-defined catalogue (`church-media-os`,
  `rhema-farm-os`, contract version `1`), `platform_product_installations` table with one live
  installation per `(workspace_id, product_id)` and `REVOKED` treated as history, install / list /
  read / revoke methods, audit events `PRODUCT_INSTALLED` and `PRODUCT_REVOKED`.
- `solspire/organisation_workspace_manager.py`: extracted the audit writer, the workspace row locks
  and the membership role checks into module-level functions so the registry and the workspace
  authority share one implementation instead of forking it. Behaviour of the existing manager is
  unchanged (its `_audit` / `_lock_workspace` / `_bump_workspace` / `_actor_role` / `_require_admin`
  now delegate). Added `active_workspace_role` for read paths: an active membership in an **ACTIVE**
  workspace, which is what makes a suspended workspace fail closed without breaking OWNER restore.
- `solspire/platform_workspace_router.py`: five operations, all `require_auth`; `InstallProductBody`
  uses `extra="forbid"` so a smuggled `workspace_id` / `role` / `subject_ref` / `organisation_id` is
  a 422 instead of an ignored value; the lifespan materialises both stores.
- Registry resolves the workspace store's `_DB_PATH` at call time, so installation authority and
  membership authority cannot drift onto two databases.
- OpenAPI inventory re-pinned 381 → 386 (additions only, all `firebase_bearer`), fixture regenerated
  and diffed: 5 additions, 0 removals, 0 reclassifications.
- `solspire-postgres-persistence.yml` now selects **and** runs both new test files; the dual-dialect
  proof is CI evidence, not a local claim (this sandbox has no container runtime and no PostgreSQL).

**TESTS (local, SQLite, this branch)**

| Command | Outcome |
| --- | --- |
| `pytest tests/test_platform_product_registry.py` | **9 passed** |
| `pytest tests/test_platform_product_registry_router.py` | **6 passed** |
| `pytest tests/test_organisation_workspace_manager.py tests/test_platform_workspace_router.py` | **17 passed** |
| `pytest tests/test_openapi_security_production_contract.py tests/test_openapi_boundary_determinism.py` | **5 passed** |
| `pytest tests/architecture` | **11 passed** |
| `pytest tests/test_gate_filter_selection.py tests/test_ci_gate_trigger_coverage.py` | **274 passed** |
| `pytest tests/ -q -rEf --continue-on-collection-errors` | **15 failed / 5847 passed / 29 skipped / 2 xfailed / 1 error** in 360 s |

The 15 failing nodes and the single error are **node-identical** to a pristine `6bfaa083` worktree
running the same files: sorted `FAILED`/`ERROR` node sets compared with `diff`, no output. Ten of
them are the known `test_mission_lifecycle_adapter_contract.py` environment gap (it needs
`web/arkadia_console/node_modules/typescript`). The passed count is dependency-set dependent and is
not comparable across pulses; attribute by node identity.

**CI:** on the exact head `8b42c9ad`, all **20** check-runs concluded `success` — `persistence-contract`
(the PostgreSQL parity proof for the new DDL, which this sandbox could not run), `boundary`,
`security-metadata`, `router-composition`, `baseline-fingerprint`, `trigger-coverage`,
`console-contract`, `native-arkadia-golden-workflow`, `test` and the rest. The two checks still
pending when first read (`console-contract`, `native-arkadia-golden-workflow`) both finished green; neither is
evidence of anything about production.

**EVIDENCE:** this section; PR **#811** description; the pinned fixture
`tests/fixtures/openapi_auth_boundaries.json`; the tests themselves; the check-run list for
`8b42c9ad`.

**GATES CLOSED:** **G5** for `8b42c9ad` — required checks green on the exact submitted commit.
G4 evidence for the platform slice was refreshed; G2 for M4 moved from absent to IMPLEMENTED + TESTED.
**GATES OPEN:** G1 (contract ratification), G2 (entitlement source, `/me`, adapters), G3 (no machine
identity, no rate limiting, no pen-test), G6, G7, G8 (no adapter runbook), G9, G10.

**AUTHORITY REQUIRED:** merge of #811; ratification or rejection of CONTRACT-02 (blocker 2 below);
the entitlement-source decision; the Vercel Preview environment fix.

**STATUS: COMPLETE** for the bounded move (implementation, tests, PR, register). The programme is
of course not complete.

## Pulse 01 re-verification — executed at the start of pulse 02

| Pulse-01 claim | Verified how | Result |
| --- | --- | --- |
| Arkadia `main` = `6bfaa083` | `git ls-remote` | confirmed |
| Register branch `docs/programme-register-01` = `8eefddb6` = PR #810 head | `git ls-remote` + `gh pr view 810` | confirmed |
| Media OS `main` = `a0cc17cc`; PR #11 head = `963ae91e` | `git ls-remote` | confirmed |
| Farm OS `main` = `aa422a4b`; PR #7 head = `ecad5647` | `git ls-remote` | confirmed |
| PR #11 checks: `CI` pass, `validate` pass, `Vercel` fail | `gh pr view 11 --json statusCheckRollup` | confirmed; the Vercel failure is the documented Preview-environment gap, not the PR |
| Product registry absent | repository-wide search for `product_installations` / `PRODUCT_INSTALLED` | confirmed — only the contract's proposed route names existed |
| `/api/platform/v1/me` absent | search for an exact `/me` route | confirmed — only `/me/workspaces` |

Nothing in pulse 01's record was contradicted. Pulse 01's own bounded move (Media OS CI repair) is
still unmerged, so Media OS CI risk remains open until a human merges #11.

---

## Pulse 01 — 2026-12-26 (historic record)

**PROGRAMME:** Arkadia Ecosystem Integration Programme
**PULSE:** 01
**SANDBOX:** fresh automation session (repo not pre-cloned; state reconstructed from GitHub)
**DELIVERABLE:** Media OS (pipeline integrity prerequisite)
**REPOSITORY:** `Arkadia-Oversoul-Prism/church-media-os`
**BASE SHA:** `a0cc17cc`
**FINAL SHA:** `963ae91e` on `fix/mediaos-ci-isolated-postgres`
**PR:** #11 (draft)

**BOUNDED MOVE:** restore determinism of the `CI` verification job, which had been red on every
commit since at least `73948c6e` (2026-12-18), before any further Media OS work could produce
trustworthy test evidence.

**Diagnosis (from the run, not from the diff):** the `verify` job set `DATABASE_URL` to
`127.0.0.1:5432` without declaring a service container, so integration tests failed on connection
refused. A second latent fault sat behind it: no step applied the Prisma migrations, so the suite
would have failed next on missing tables.

**Implementation:** add `postgres:17` with a `pg_isready` health check; point `DATABASE_URL`,
`CHURCH_MEDIA_OS_DATABASE_URL` and `TEST_DATABASE_URL` at the disposable `church_media_os_test`
database; run `npm run db:migrate` after install and before `npm test`; add
`tests/unit/ci-workflow.test.ts` guarding the service, the isolated database name, the
migrate-before-test order and the absence of a job-level `EXPECTED_DB_NAME`.

**Tests:** local PostgreSQL 17, exact job sequence from a clean `npm ci`:
`db:generate` ok -> `typecheck` ok -> `lint` ok -> `db:migrate` applied 2 migrations ->
`npm test` **67 passed / 67** (11 files) -> `next build` compiled. Reproduction of the original
defect first confirmed both faults (`Can't reach database server at 127.0.0.1:5432`; then
`The table public.Institution does not exist`).
Negative control: with the original `ci.yml` restored, the new guard is **3 failed / 1 passed**;
with this branch it is **4 passed**.

**CI:** run `51892540248` (`CI`) **pass** 1m30s; run `51892540250` (`validate`) **pass** 1m32s, both
on `963ae91e`. `Vercel` (preview) **fail** — pre-existing and environmental, see BLOCKERS.

**Register/checkpoint:** this document, on `docs/programme-register-01`.

**GATES CLOSED:** G5 for the Media OS repository at `963ae91e`.
**GATES OPEN:** G1, G2, G3, G4 (platform/product domains), G6, G7, G8, G9, G10.
