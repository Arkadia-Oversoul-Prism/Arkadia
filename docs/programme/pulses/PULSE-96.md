# Pulse 96 — Farm OS `main` was red at step five, and the step it died in was hiding four more

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 96
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Farm OS (Deliverable 3) — broken build pipeline (directive §F rank 3)
**Directive §J report:** section 8

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Every row was re-read from the GitHub API at pulse start.

| Claim inherited from pulse 92 | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `f604495d` | `git/ref/heads/main` | **superseded** — `b2ad91ef`; pulses 87–92 are all merged (`#903`–`#908`) |
| Arkadia open drafts = 5 (#903–#907) | `pulls?state=open` | **superseded** — **3** drafts: #909 (93), #910 (94), #911 (95), a stack |
| Media OS `main` = `df3dd60d`, 10 open PRs, `main` red | `git/ref/heads/main` + `check-runs` | **superseded** — `93acb10f`, **0** open PRs, `validate` + `Typecheck, lint, tests, build` **both success** |
| Farm OS `main` = `f8e10472`, 14 open PRs, `main` red | `git/ref/heads/main` + `check-runs` | **superseded** — `8c6c6ac`, **0** open PRs, both checks **failure** |

**Media OS `main` is green for the first time in the programme's recorded history.** That is a
state change nobody had recorded, and it is the one fact that removes Media OS from rank 3.

**Arkadia `main` is red on four checks** (`security-metadata`, `router-composition`,
`register-integrity`, `Deployed revision is the pushed revision`), not six. All three
engineering failures are repaired by the open stack:

| Check | Failing assertion at `b2ad91ef` | Owner |
| --- | --- | --- |
| `security-metadata` | `test_every_composed_operation_keeps_its_adjudicated_boundary` — the composed app serves the **8 Production** operations and **no Deliverable** operation, while the fixture pins the **8 Deliverable** operations and **no Production** one | **#909** |
| `router-composition` | `tests/test_platform_entity_envelope.py:83` → `404 == 201` on Deliverable creation | **#909** |
| `register-integrity` | `reconciliation_state == 'silently-dropped'` — no revision of the register has ever carried the `§13` collision sentence | **#909** (`§15.1`) |
| `Deployed revision is the pushed revision` | `MISMATCH` | **nobody** — deployment authority (ADR-016) |

The boundary fixture and the router disagree in **both** directions at equal length (423 = 423),
which is why the count literal did not catch it and the *set* assertion did. That is the pulse-92
composition hazard arriving exactly as pulse 92 predicted it would.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security — F-2 dev-mode JWT signature verification | **No.** Changing when authentication is enforced is an authorization-model change, reserved to the owner. |
| 2 | Architectural — CONTRACT-01/02 ratification | No — owner authority. |
| 3 | **Broken pipelines** — Arkadia's three | **No.** Claimed by #909–#911; needs human merges. |
| 3 | **Broken pipelines** — **Farm OS `main`, both required checks** | **Yes.** Zero open PRs. Unclaimed. |
| 4 | Missing universal capabilities — `PERSON`, `PRODUCTION`, `EVENT` still unbound | Eligible, but rank 3 outranks it. |
| 5–8 | Contracts, product workflows, acceptance, docs | Blocked by rank 3. |

Rank 3 was selected **in the repository where rank 3 was actually free**, rather than
duplicating a repair three open heads already carry.

## 3. The bounded move

Farm OS `main` `8c6c6ac`: `validate` (`53099316515`) and `Rhema Farm OS CI` (`53099316550`)
both `failure`. Both die at `npm run typecheck`, which is the **fifth** step of `validate`, so
build, unit, acceptance, atomic, e2e and backup were **skipped, not passed**.

### 3.1 Root cause — a merge invented a state present in neither parent

`withOrgWideRows` was defined at `583b880` and re-established at `4a37927` on the compose
branch. `4f8c228` ("Merge branch 'main' into compose/farm-queue-01") took `access.ts` from
`main` and the two **callers** from the compose branch:

| Revision | `access.ts` defines `withOrgWideRows` |
| --- | --- |
| `583b880` | yes |
| `1a0c2ea` (main lineage) | no |
| `4a37927` (compose resolution) | yes |
| `1f299d5` (2nd parent of the #23 merge) | yes |
| `f267ebc` (1st parent of the #23 merge, `main`) | no |
| `4f8c228` | **no** |
| `8c6c6ac` (`main`) | **no** |

The result is a call site with no import and no definition — a hybrid resolution that existed
in neither parent. The callers are **tenant scoping**, so the loss is behavioural: two
atomicity nodes are red on `main` for it
(`the operational summary counts this organisation's divisions only`,
`the operations manager still records an asset in a division it works in`).

Four files are restored **byte-identically** to `1f299d5`, the merge's own discarded parent.
When the repaired blob equals the merge's discarded parent, the change is *loss restoration*,
not design, and it needs no design argument.

### 3.2 Three red steps the typecheck failure was hiding

| Defect | Measurement on `main` | Repair |
| --- | --- | --- |
| `tests/atomicity/record-ownership.test.ts` built `prisma migrate reset` itself | 2 unit nodes red | restored to route through `resetTestDatabase` |
| the guard's pinned user list held 8 files while the tree has 14 | 1 unit node red | pin = the measured set |
| `a missing URL is refused rather than defaulted` asserted against a default parameter that reads `process.env.DATABASE_URL` | 1 unit node red **in CI's environment**, green in this sandbox | the test deletes the ambient variable for the assertion and restores it |
| `test:e2e` → `403 !== 201` ×2: `#22` made a division-less record illegal for a non-org-wide actor | 2 e2e nodes red | restored `ea7d10c` (merged as **#24**, not an ancestor of `main`) |

The third is worth stating precisely: the assertion held **only because this sandbox injects a
foreign `personal_writer` URL** that the guard refuses. In `validate.yml`, `DATABASE_URL` names
a permitted local database, so the default parameter resolved and the assertion inverted. The
implementation was **not** changed — narrowing the default would change runtime behaviour, not
a test. Verified directly: with no ambient URL, `assertSafeDatabaseUrl(undefined, {})` raises
`UnsafeDatabaseError`.

### 3.3 Measured result

`DATABASE_URL` exported as `validate.yml` exports it, against a disposable `postgres:17` server
(`pg_dump` 17 matches the server major; `postgres:16` + client 17 is refused by the backup
script's own guard, which is correct behaviour and an environment mismatch, not a tree defect).

| Step | `main` `8c6c6ac` | branch `7315fef` |
| --- | --- | --- |
| `npm run typecheck` | **6 errors** | **0 errors** |
| `npm run build` | not reached | **Compiled successfully** |
| `npm run test:unit` | 238 / 242 | **242 / 242** |
| `npm run test:acceptance` | 24 / 24 | **24 / 24** |
| `npm run test:atomic` | 147 / 149 | **149 / 149** |
| `npm run test:e2e` | 0 / 15 (app never booted) | **16 / 16** |
| `npm run test:backup` | not reached | **14 / 14** |

`main`'s e2e figure is not fifteen assertion failures: the harness could not start the
application (`health endpoint reports ready` timed out after 60 s), so every node failed at
setup. The suite only executes after the typecheck repair.

## 4. The finding this pulse records and does not repair

PRs **#24–#27** were merged between `06:15:50Z` and `06:17:03Z` with **non-`main` bases**, so
four PRs recorded as merged are absent from the default branch:

| PR | Merged | Base | On `main`? |
| --- | --- | --- | --- |
| #24 | 06:15:50Z | `compose/farm-queue-01` | **no** (carried by this pulse, test-side only) |
| #25 | 06:16:31Z | `fix/farmos-e2e-record-division-01` | **no** |
| #26 | 06:16:48Z | `feat/farmos-canine-operations-01` | **no** |
| #27 | 06:17:03Z | `feat/farmos-reporting-forecasting` | **no** |

`main..origin/compose/farm-queue-01` is `c6ea0b1` + `ea7d10c`. Farm OS domains 5, 13 and 9 are
merged somewhere that is not the default branch. **A merge is not an integration**, and this is
the second recorded instance of that class in this programme (the first being Arkadia's own
39-head queue).

Only `ea7d10c` is carried, because it repairs an existing red step. Carrying three product
domains inside a pipeline repair would be scope expansion; they are left for a compose PR under
human authority.

## 5. What the measurement corrects

* **Pulse 74's diagnosis was wrong.** It attributed the Farm `validate` failure to a "wrong
  database name in the PostgreSQL service". `FATAL: database "rhema" does not exist` is printed
  by the service container's own `pg_isready -U rhema` health probe, which defaults the database
  to the role name. It is interleaved log noise. The step that failed was `npm run test:e2e`,
  and it failed on an assertion. `ea7d10c`'s own commit message records this correction; this
  pulse confirms it by reproducing the assertion locally.
* **A red pipeline that dies at step five is not evidence about steps six to eleven.** Every
  prior statement about Farm OS's build, unit, acceptance, atomic, e2e or backup health at
  `8c6c6ac` was unmeasured, because those steps never ran.

## 6. What this does not do

- **No product capability was added.** Farm OS domains 1–15 are unchanged.
- **No adapter work.** Farm OS still reports `adapter_state: "NOT_IMPLEMENTED"`; §D.3 proof
  items 5–9 remain unproven by execution.
- **No merge, no deployment, no data mutation, no credential change, no acceptance.**
- **`validate` is not claimed green in CI.** It is green locally on the composed tree; CI is the
  authority for CI, and its result is read after the push and recorded in the PR.

## 7. Queue state at the end of this pulse (measured)

| Repository | `main` | Open PRs | `main` CI |
| --- | --- | --- | --- |
| Arkadia | `b2ad91ef` | 3 drafts (#909–#911, a stack) + this register PR | 4 red: 3 repaired by #909, 1 is deployment drift |
| church-media-os | `93acb10f` | 0 | **green** |
| rhema-farm-os | `8c6c6ac` | 1 (#28, this pulse) | red on both checks; repaired by #28 |

## 8. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**PULSE:** 96
**SANDBOX:** fresh session; live `main`, the open queue and all three repositories re-read before any mutation
**DELIVERABLE:** Farm OS (Deliverable 3) — broken build pipeline
**REPOSITORY:** `Arkadia-Oversoul-Prism/rhema-farm-os`
**BASE SHA:** `8c6c6ac8bdc12fde404cd7c346ca11f01934f3ef`
**FINAL SHA:** `7315feff784f1c3e8536135ec34874f4051ca63e` (branch `fix/farmos-main-typecheck-loss-restore-01`)
**BOUNDED MOVE:** restore the tenant-scoping helper a hybrid merge dropped, and the three pins
that drift invalidated, so that Farm OS `main` typechecks and its whole `validate` chain executes.
**IMPLEMENTATION:** `src/lib/access.ts` (+15, byte-identical to `1f299d5`),
`src/lib/services/assets.ts` (import), `tests/atomicity/record-ownership.test.ts` (guard route +
`orgId`), `tests/unit/record-ownership.test.ts` (`orgId`), `tests/unit/destructive-database-paths.test.ts`
(guard-user pin 8 → 14), `tests/unit/database-safety.test.ts` (ambient-URL control),
`tests/e2e/workflows.test.mjs` (`ea7d10c`), plus `docs/programme/evidence/pulse-96/`.
**TESTS:** typecheck 0 errors (main: 6); build compiled; unit 242/242 (main 238/242);
acceptance 24/24; atomic 149/149 (main 147/149); e2e 16/16 (main 0/15); backup 14/14.
**CI:** not yet measured at this head — read after the push and recorded in PR #28. G5 is
**UNKNOWN** until then, not claimed.
**PR:** `Arkadia-Oversoul-Prism/rhema-farm-os#28` — **draft**, base `main`.
**EVIDENCE:** `rhema-farm-os` `docs/programme/evidence/pulse-96/` (`DIAGNOSIS.md`,
`validate-chain.txt`).
**GATES CLOSED:** none.
**GATES OPEN:** G5 UNKNOWN at the head; G6 (deployed leg) unmeasured; G7, G8, G9, G10 open;
CONTRACT-01/02 unratified.
**BLOCKERS:** Farm OS #25/#26/#27 merged onto non-`main` bases and absent from the default
branch; Arkadia's three engineering red checks await human merges of #909–#911; Arkadia's fourth
red check is deployment drift requiring deployment authority; `PERSON`, `PRODUCTION` and `EVENT`
remain unbound universal entities.
**NEXT PULSE:** a **compose PR** bringing #25/#26/#27 onto Farm OS `main` — three domains are
recorded as merged and are not integrated, and the compose branch `compose/farm-queue-01` is
`c6ea0b1`. Do this **after** #28 merges, or compose #28 into it, because #28 restores the tree
those domains were built on.
**AUTHORITY REQUIRED:** merge of #28 (human-only under GOV-03/GOV-04); merges of #909–#911;
ratification of CONTRACT-01/02; deployment authority for the Arkadia revision mismatch.
**STATUS:** COMPLETE for the bounded move; no gate closed, nothing merged, nothing deployed.
