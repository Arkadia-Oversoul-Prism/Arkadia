# Pulse 111 — the products could be observed but never identified

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 111
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Media OS (Deliverable 2) — directive §E integration contract
**Directive §J report:** section 6

---

## 1. Pulse-start re-verification (nothing inherited)

| Claim inherited | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `c49f6e6d` | `git rev-parse HEAD` + `py_compile` sweep | **confirmed** — `c49f6e6d`, and `main` does **not** import |
| Rank 3 (broken build) needs a repair | open-PR inventory | **superseded** — the repair exists: **#933**, 24/24 checks `success`, `MERGEABLE`, draft |
| Media `main` = `93acb10f`, one open PR | `git/ref/heads/main` + `pulls?state=open` | **superseded** — `93acb10f`, **two** PRs open (#30, and #31 opened by this pulse) |
| Farm `main` = `8c6c6ac8`, #28/#29 open | same | **unchanged** |
| The register is current | blob hash vs `HEAD~8` | **false** — see §2.2 |

**`main` is red, and the repair is written.** Measured over all **956** tracked Python
files, exactly **one** fails to compile
(`docs/programme/evidence/pulse-111/arkadia-main-state.txt`). PR #933 composes
`#928 → #930 → #932 → #931` and every one of its 24 checks is green. So rank 3 is
*claimed and green*, not free: it waits on a human merge, not on engineering.

## 2. Two measurements that decided the move

### 2.1 Every rank above 5 is claimed or reserved

| §F rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security — F-2 dev-mode JWT fail-open | **No.** Authorization-model change, owner-reserved. |
| 2 | Architectural — CONTRACT-01/02 ratification | No — owner authority. |
| 3 | Broken build — `main` does not import | **No.** Repair is green on #933 (#927/#928 alternatives exist). |
| 4 | Missing universal capabilities — PERSON, EVENT | No — claimed by #930/#932, composed in #933. |
| 5 | **Missing integration contract — a deployed product cannot name its revision** | **Yes.** Nothing claimed it. |
| 6 | Incomplete product workflows | No — Media #30, Farm #28 → #29, both green. |
| 7, 8 | Acceptance tests, documentation | Reachable only after rank 5. |

Rank 5 was taken because it is the only free rank, and because it is the one that keeps
two whole gates permanently unclosable.

### 2.2 The canonical register has not been written for eight merged commits

The register on `main` ends at §19, measured by **pulse 98**. Its blob is
**byte-identical** at `HEAD` and at `HEAD~8` (`b8a18813…`), and **none** of the eight
PRs merged since (`#915`–`#922`) touched it — every one recorded state only in
`docs/programme/pulses/` (`docs/programme/evidence/pulse-111/register-drift.txt`).

One of those titles contradicts its own diff: **#920 is titled "Programme register §25
and pulse 104"**, its diff is `docs/programme/pulses/PULSE-104.md` and nothing else, and
`## 25.` matches **0** times on `main`. A register that is eight pulses stale cannot
detect drift, which is the class of defect it exists to prevent. Recorded, and this
pulse writes §20 rather than only a pulse file.

## 3. The bounded move

**Give Media OS a revision identity, so a deployment can be identified rather than
assumed.**

### 3.1 The measurement, first

```
church-media-os   /api/health                     -> status, app, database, time   (no revision)
church-media-os   /api/integration/arkadia/health -> config state                  (no revision)
rhema-farm-os     /api/health, .../arkadia/health                                  (no revision)
Arkadia           /api/version                    -> arkadia.version/v1            (has one)
```

No observation of a deployed Media OS could say which commit was serving. Every
"production runs revision X" claim about a product was therefore unprovable, and
**G6's deployed leg and G10 could not be closed for either product by any amount of
work** — the platform could identify itself and its products could not.

### 3.2 What was built

`GET /api/version` on Media OS, publishing `arkadia.product.version/v1`, reusing the
platform's semantics from `kernel/revision_identity.py` so the two sides cannot disagree
about what "absent" means.

- `src/lib/integration/arkadia/revision.ts` — pure classification and resolution.
- `src/app/api/version/route.ts` — the probe.
- `scripts/smoke.mjs` — asserts `metadata_present` and fails otherwise.
- `.github/workflows/ci.yml` — serves the built artefact and runs that smoke check.
- `docs/integration/PRODUCT-REVISION-IDENTITY.md` — contract, operator procedure,
  explicit non-claims.

Three boundaries are load-bearing: **no database read** (identity must stay answerable
while degraded), **always `200`** (absence is a report, not an outage), and **six
allowlisted variables only** (nothing dumps the environment).

### 3.3 A test of mine was wrong, and the code was right

My first control asserted that `9a01f19` is not a revision. It is — seven hexadecimal
characters is the shortest Git abbreviation. The code was correct and the assertion was
not, so the **test** was repaired and an explicit abbreviation-length test added, rather
than widening the codec to satisfy a mistaken expectation.

## 4. Verification

| Check | Result |
| --- | --- |
| Typecheck / lint / build | **PASS** (`/api/version` emitted as a dynamic route) |
| Full suite, real PostgreSQL 17 + migrations, as CI does | **218 / 218 passed** (21 files) |
| Baseline, same sandbox, no database | 84 failed / 108 passed / 4 skipped |
| Branch, same sandbox, no database | 84 failed / **130** passed / 4 skipped |
| Live HTTP probe | `200`, `source_revision` = the served commit, `no-store` + `noindex` |
| **CI, exact head** `6a3d4f8` | `Typecheck, lint, tests, build` **pass**, `validate` **pass**, **222 passed** in the step log |
| CI step log, not the job conclusion | `[smoke] revision d28f74fb… via RENDER_GIT_COMMIT` |
| Live negative control | no revision configured → `unknown`/`metadata_present: false`, smoke **exit 1** naming the reason |
| Vercel `failure` | **pre-existing** — every historical PR head (#16, #17, #19, #20, #30) also fails; `main` passes |

**Attribution by node identity, never by count.** The no-database failure count is
identical on both trees (84) and every failure is `Can't reach database server at
127.0.0.1:5432`; the `+22 passed` is exactly the 22 new nodes.

**PR:** `Arkadia-Oversoul-Prism/church-media-os` **#31**, draft, base `main`, head
`6a3d4f81e6687bbc79228967fbf79875c6d44889`.

## 5. What this does not do

- **No deployment.** Repository source only; no host was contacted.
- **No parity claim.** A reported revision is *necessary* evidence of source-to-runtime
  consistency. It is not proof the application works and it is not acceptance.
- **Not yet consumed.** Observing a *deployed* Media OS for G6 still needs Arkadia's
  `scripts/platform_integration_proof.py` to fetch `source_revision` and compare it to
  the revision the proof was driven from. Until then G6's deployed leg stays `PARTIAL`.
- **Farm OS not yet given the same probe** — same gap, but Farm `main` is red pending
  #28/#29, so that work must stack on the recovery branch rather than compete with it.
- **No merge, no auto-merge, no branch-protection change, no credential change.**

## 6. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**PULSE:** 111
**SANDBOX:** fresh session; `main`, all open PRs and CI re-read from GitHub before any mutation
**DELIVERABLE:** Media OS (Deliverable 2)
**REPOSITORY:** `Arkadia-Oversoul-Prism/church-media-os` (implementation);
`Arkadia-Oversoul-Prism/Arkadia` (record)
**BASE SHA:** `93acb10fec9466e01aef5335882129c1b4e31717` (Media `main`);
`c49f6e6dd1e72d6aa4fa59670efc06942353ed4e` (Arkadia `main`)
**FINAL SHA:** Media `6a3d4f81e6687bbc79228967fbf79875c6d44889`; Arkadia — this branch
**BOUNDED MOVE:** publish a revision-identity probe for Media OS so a deployment can be
identified, and make CI serve the built artefact and assert it reports the exact commit.
**IMPLEMENTATION:** `src/lib/integration/arkadia/revision.ts`, `src/app/api/version/route.ts`,
`tests/unit/revision-identity.test.ts` (22 nodes, 3 negative controls + 1 absence control),
`tests/unit/ci-workflow.test.ts` (+4 nodes incl. a control), `scripts/smoke.mjs`,
`.github/workflows/ci.yml` (+1 step), `docs/integration/PRODUCT-REVISION-IDENTITY.md`.
**TESTS:** see §4.
**CI:** Media `6a3d4f8` — `Typecheck, lint, tests, build` pass, `validate` pass, 222 passed.
**PR:** Media **#31** (draft, base `main`); Arkadia — this branch's PR (draft, base `main`).
**EVIDENCE:** `docs/programme/evidence/pulse-111/`.
**GATES CLOSED:** none.
**GATES OPEN:** G5 for this Arkadia branch until its checks report; G6 deployed leg
(PARTIAL — now *closable*, not closed); G7, G8, G9, G10; Arkadia G2/G4 remain BLOCKED on
`main` until #933 merges.
**BLOCKERS:** human merges — Arkadia #924/#927–#933, Media #30 and #31, Farm #28/#29;
deployment authority for G6/G10; a Firebase credential for signature verification;
CONTRACT-01/02 ratification; branch protection on all three `main` branches (F-02).
**NEXT PULSE:** the **Farm OS** revision probe, stacked on Farm #28/#29 so it does not
compete with the recovery queue; then wire both probes into
`scripts/platform_integration_proof.py` so G6's deployed leg becomes measurable.
**AUTHORITY REQUIRED:** all merges (human); deployment authority; CONTRACT-01/02
ratification; repository settings for required checks.
**STATUS:** COMPLETE for the bounded move; no gate closed, nothing merged, nothing deployed.
