# Pulse 112 — Farm OS could be observed but never identified

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 112
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Farm OS (Deliverable 3) — directive §E integration contract
**Directive §J report:** section 6

---

## 1. Pulse-start re-verification (nothing inherited)

| Claim inherited from pulse 111 | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `c49f6e6d`, and it does not import | `git rev-parse HEAD` + `import api.main` | **confirmed** — `SyntaxError` at `solspire/platform_workspace_router.py:1554` |
| Rank 3 repair exists and is green | `commits/<sha>/check-runs` on #933's head | **confirmed** — **24 / 24** `success`, `MERGEABLE/CLEAN`, draft |
| Media `main` = `93acb10f`, two PRs open | `git/ref/heads/main` + `pulls?state=open` | **confirmed** — #30, #31 |
| Farm `main` = `8c6c6ac8`, #28/#29 open | same | **confirmed** — #28, #29 both `CLEAN`; `main` still red |
| Media and Farm can name their revision | live route inventory | **superseded** — Media can (pulse 111); **Farm cannot** |

The repair for `main`'s import failure is written and green, and waits on a human merge. Nothing in
this pulse competes with it.

## 2. Move selection (directive §F)

| §F rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security — F-2 dev-mode JWT fail-open | **No.** Authorization-model change, owner-reserved. |
| 2 | Architectural — CONTRACT-01/02 ratification | No — owner authority. |
| 3 | Broken build — `main` does not import | **No.** Repair green on #933; #927/#928 are alternative repairs of the same node. |
| 4 | Missing universal capabilities — PERSON, EVENT | No — claimed by #930/#932, composed in #933. |
| 5 | **Missing integration contract — a deployed Farm OS cannot name its revision** | **Yes.** The Media half exists (#31); the Farm half claimed nothing. |
| 6 | Incomplete product workflows | No — Media #30, Farm #28 → #29. |
| 7, 8 | Acceptance tests, documentation | Reachable only after rank 5. |

## 3. The bounded move

**Give Farm OS a revision identity, so a deployment can be identified rather than assumed — and
make CI prove it against a running server.**

### 3.1 The measurement, first

`GET /api/version` did not exist on Farm OS. `/api/health` answers `status`/`service`/`time`;
`/api/integration/arkadia/health` answers configuration state. Neither names the commit serving the
request, so no observation of a deployed Farm OS could say which revision was running. G6's deployed
leg and G10 were unclosable for this product by any amount of further work.

### 3.2 What was built

- `src/lib/integration/arkadia/revision.ts` — the platform's `kernel/revision_identity.py`
  semantics, restated for this product so the two sides cannot disagree about "absent".
- `src/lib/integration/arkadia/version-report.ts` — the `arkadia.product.version/v1` body as a pure
  function, so the payload is exercisable without a Next.js runtime and the route stays transport.
- `src/app/api/version/route.ts` — read-only, **no database read**, **always `200`**, `no-store`,
  allowlisted variables only.
- `scripts/verify-revision-probe.mjs` — asserts a *running* server's report; exit status is the verdict.
- `docs/integration/PRODUCT-REVISION-IDENTITY.md` — contract, classification table, operator
  procedure, non-claims.

### 3.3 Farm's CI never built the application

`.github/workflows/ci.yml` ran `prisma validate`, `generate`, `typecheck`, unit and acceptance
suites — and no build. Two additions: a build step, and a step that drives **two real servers**.

| Run | Configuration | Asserted |
| --- | --- | --- |
| 1 | no revision variable | `metadata_present: false`, `source_revision: "unknown"` — absence reported, not invented |
| 2 | `RENDER_GIT_COMMIT` = the checked-out commit | exact `source_revision` and `revision_source` |

### 3.4 A defect I measured in my own control

The first version of the step shared one port between the two runs and **failed**:

```
[revision-probe] FAIL: a served artefact must name its commit;
  received metadata_present=false source_revision=unknown revision_source=null
```

The probe was correct. `npm start` spawns a child, so killing the npm wrapper left the first server
alive, and the **second run was answered by the first process** — a control that could not tell "the
variable did not arrive" from "you are talking to the old server". That is worse than no control,
because it fails in the direction that looks like a product defect.

Repair: distinct ports per run, the real server binary (one PID that can be killed and observed), and
a readiness check on the **process** (`kill -0`), not only on the port. Both properties are pinned by
guards, and sharing a port now reddens them.

## 4. Verification

| Check | Result |
| --- | --- |
| `npm run typecheck` | clean |
| `npm run test:unit` | **311 passed** (baseline on the #29 tree **279**; `+32` = 17 identity + 15 wiring nodes) |
| `npm run test:acceptance` | **29 passed** |
| `npx prisma validate` | valid |
| `npm run build` | exit 0; `/api/version` emitted as a dynamic route |
| The workflow step, extracted from the YAML and executed verbatim | exit **0** — absence on :3000, exact commit `f24f925` on :3001 |
| Live negative control: one port for both runs | guard **reddens** (`notStrictEqual '3000' '3000'`); workflow restored byte-identically (md5 `542dc8b9…`) → **15/15** |
| **CI on the submitted head**, read from the step log | `validate-and-test` **pass** (1m36s): `[revision-probe] OK — absence reported as unknown` then `OK — f9c5721dd0eb… via RENDER_GIT_COMMIT`; unit **311 passed**, acceptance **29 passed** |

`+32` is attributed by node identity, not by the count delta: `279 → 311` is exactly the two new
files' node counts.

## 5. What this does not do

- **No deployed leg.** No host was contacted. G6 stays **PARTIAL**: a probe that exists is not a
  deployment observed, and only a deployment can close it.
- **No parity claim.** A reported revision is necessary evidence of source-to-runtime consistency; it
  is not proof the application works and it is not acceptance.
- **No token-signature verification** — still needs a credential decision.
- **No merge, no auto-merge, no deployment, no data mutation, no credential change, no acceptance.**

## 6. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**PULSE:** 112
**SANDBOX:** fresh session; `main`, the open queues and CI re-read from GitHub before any mutation
**DELIVERABLE:** Farm OS (Deliverable 3)
**REPOSITORY:** `Arkadia-Oversoul-Prism/rhema-farm-os` (implementation);
`Arkadia-Oversoul-Prism/Arkadia` (record)
**BASE SHA:** `3926c38c86f3f7c2010848255376cc68a3c866bb` (Farm #29 head); Arkadia
`c49f6e6dd1e72d6aa4fa59670efc06942353ed4e` (main)
**FINAL SHA:** Farm `f24f9259cd268de8dd3d9b93611829521963b15d`; Arkadia — this branch
**BOUNDED MOVE:** publish a revision-identity probe for Farm OS so a deployment can be identified,
and make CI build the application and prove the probe over real HTTP against a running server.
**IMPLEMENTATION:** `src/lib/integration/arkadia/revision.ts`,
`src/lib/integration/arkadia/version-report.ts`, `src/app/api/version/route.ts`,
`scripts/verify-revision-probe.mjs`, `tests/unit/revision-identity.test.ts` (17 nodes),
`tests/unit/revision-probe-wiring.test.ts` (15 nodes, 4 controls),
`.github/workflows/ci.yml` (+ build step, + HTTP probe step), `docs/integration/PRODUCT-REVISION-IDENTITY.md`.
**TESTS:** see §4.
**CI:** Farm `f24f925` — `validate-and-test` **pass** in run `53258716541`, and the step log (not the
job conclusion) shows both probe runs: absence reported, then `f9c5721dd0eb…` via
`RENDER_GIT_COMMIT` — the merge commit CI built the artefact from. `validate` is read separately;
G5 is claimed only for the check that reported.
**PR:** Farm **#30** (draft, base `compose/farmos-stranded-domains-01`); Arkadia — this branch's PR.
**EVIDENCE:** `docs/programme/evidence/pulse-112/`.
**GATES CLOSED:** none.
**GATES OPEN:** G5 for this branch until its checks report; G6 deployed leg (PARTIAL — now
*closable*, not closed); G7, G8, G9, G10; Arkadia G2/G4 stay BLOCKED on `main` until #933 merges.
**BLOCKERS:** human merges — Arkadia #924/#927–#934, Media #30/#31, Farm #28/#29/#30; deployment
authority for G6/G10; a Firebase credential for signature verification; CONTRACT-01/02 ratification;
branch protection on all three `main` branches (F-02).
**NEXT PULSE:** wire both products' revision probes into `scripts/platform_integration_proof.py` so
G6's deployed leg compares a *served* revision to the revision the proof was driven from — the leg is
now measurable for both products and measurable-by-nobody until that comparison exists.
**AUTHORITY REQUIRED:** all merges (human-only); deployment authority; CONTRACT-01/02 ratification;
repository settings for required checks; a decision on **re-targeting this branch to `main`** after
Farm #28 → #29 land (see §7).
**STATUS:** COMPLETE for the bounded move; no gate closed, nothing merged, nothing deployed.

## 7. Two defects recorded, not repaired

### 7.1 Stacked PRs strand their content

This branch is stacked on Farm #29 because `main` is red without #28/#29 and the work must be
testable. The programme has already paid for this: Arkadia #910/#911/#913 all report `MERGED` and
none of their merge commits is an ancestor of `main`. When #28 → #29 land, this branch must be
**re-targeted to `main` or rebased**, or its content is stranded while GitHub says `MERGED`. That is a
human act, so it is named here rather than performed.

### 7.2 Two open PRs independently claim register §20

Measured, not inferred (`docs/programme/evidence/pulse-112/register-numbering-collision.txt`):

| PR | Register headings it adds |
| --- | --- |
| #933 | `## 33.` (pulse 106), `## 34.` (107), **`## 20.` (108)**, `## 35.` (109), `## 36.` (110) |
| #934 | **`## 20.` (111)** |

Both append at the **same anchor** (`@@ -1461,3 +1461,N @@`), so their register hunks conflict
textually, and even a hand-resolved merge would leave **two `## 20.` sections**. #933's own sequence
is also out of order (`33, 34, 20, 35, 36`).

This pulse therefore does **not** allocate a new `## N.` section. It records the pulse in
`docs/programme/pulses/` and adds a pointer row to the append-only table in §10.1 — the structure that
section already declares for exactly this case. Allocating a fourth competing number would have made
the collision worse.
