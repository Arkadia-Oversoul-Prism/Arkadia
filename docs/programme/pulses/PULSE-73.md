# Pulse 73 — Media OS domain completeness was prose, and the register's own table could not add up

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 73
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Media OS (Deliverable 2) — completion criterion §I item 2
**Directive §J report:** section 9

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Every claim was re-read from GitHub, and three were wrong.

| Claim inherited | How re-measured | Result |
| --- | --- | --- |
| Pulse 46 is the latest pulse; the queue is 12 drafts `#851`–`#861` | `gh pr list --state open` | **stale.** Pulse 46 **merged** as `#862` (`3716ef77`), and the queue is **26** drafts `#863`–`#888`, i.e. pulses 47–72 |
| `main` is green at `3716ef77` | `commits/<full sha>/check-runs` | **true and misleading** — 18 success, 2 skipped, 0 failure, yet `main` is red on 3 of its own gate nodes (see below) |
| Media OS `main` = `df3dd60d`, red | `check-runs`, then `tsc --noEmit` locally | **confirmed red** — 40+ `TS2305` errors; the `#19` merge discarded the distribution schema and validators |
| Farm OS `main` = `f8e10472`, red | same | **confirmed** — `validate` and `validate-and-test` failure |
| Media `#20` repairs the base | fetched `#20`'s head, `prisma generate`, `tsc` | **confirmed sufficient** — `tsc` exit **0** |

### `main` is red on its own gate pins

`main` `3716ef77` carries 18 `success` / 2 `skiped` / **0** `failure`. Re-measured directly:

```
$ pytest tests/test_openapi_boundary_determinism.py \
         tests/test_openapi_security_production_contract.py \
         tests/test_arkadia_one_foundation_acceptance.py -q
3 failed, 73 passed
```

The three nodes are the two OpenAPI inventory pins and capability row 14's missing evidence
assertion. Both OpenAPI gates are path-filtered, and `3716ef77` selected neither, so **an absent run
reads exactly like a pass**. Repair `#887` exists, is green on its own head, and is **unmerged**;
that is a human act and this pulse did not duplicate it.

### The measured `main` baseline

`PYTHONPATH=$PWD/archive/legacy_python python -m pytest tests/ -q -rEf --continue-on-collection-errors`
→ **14 failed, 6451 passed, 33 skiped, 2 xfailed, 1 error**, 15 failing/error nodes, `sha256 5516f9b4…`:

| Class | Nodes |
| --- | --- |
| CE-01 `weaver.autonomy` collection error | 1 — sovereign-reserved |
| F-01 `test_no_firebase_persistence_in_gate` | 1 — **sovereign decision**, not stale drift (its own docstring says so) |
| `test_mission_lifecicle_adapter_contract.py` | 10 — environment-only: needs `web/arkadia_console/node_modules/typescript` |
| Gate nodes repaired by `#887` | 3 |

No node here is unowned tree debt. That is the finding: `main`'s red set is fully classified.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible? |
| --- | --- | --- |
| 1 | Security / data integrity | No — F-1 and F-1b merged (`#852`, `#856`); the remaining security rows (machine identity, entitlement source, rate-limit policy) are **owner decisions** |
| 2 | Architectural dependencies | No — CONTRACT-01/02 ratification is owner authority |
| 3 | Broken pipelines | **No — BLOCKED on human merge.** Every repair exists and is green on its own head: Arkadia `#887`, Media `#20` (verified sufficient by this pulse), Farm `#14`. All unmerged |
| 4 | Missing universal capabilities | No — all fifteen rows claimed (`#863` 12/13, `#864` 8, `#866` 14) |
| 5 | Missing integration contracts | No — `#881` and `#882` hold the open slices |
| 6 | Incomplete product workflows | No — pulse 72 took Media domain 11 on `#26` |
| 7 | **Missing acceptance tests — completion criterion §I item 2** | **Yes** |
| 8 | Documentation / operations | Blocked behind 3 |

Rank 7 was selected. The decisive fact is not that Media OS's domains were believed incomplete — it
is that **nothing measured them**. Farm OS has carried an executable domain contract since pulse 06
(`tests/acceptance/{domain-contract,domain-coverage,authority,provenance}`); Media OS carried **no**
`tests/acceptance/` directory at all. So §I item 2 had no artifact, and the register's Media domain
table could not notice that work landed after it was written.

## 3. The bounded move

The product change lives on `church-media-os#27`; this PR carries the programme record.

| Change | Path |
| --- | --- |
| The contract: 13 domains, evidence specs, `measure()` | `church-media-os/tests/acceptance/domain-contract.ts` (new) |
| The guard: 12 nodes including 6 controls | `church-media-os/tests/acceptance/domain-coverage.test.ts` (new) |
| The register's table becomes regenerable | `church-media-os/tests/acceptance/report.ts` (new) |
| Two npm scripts | `church-media-os/package.json` |
| This record, the register append, the evidence | `docs/programme/` |

`npm test` is `vitest run`, whose default include picks up `tests/acceptance/*.test.ts`, so the
contract runs in the existing `CI` and `validate` jobs with **no workflow change**.

### The evidence shape is Media's, not Farm's

A naive port would have declared `route.ts` handlers, as Farm does. Measured:

```
farm:   src/app/api/**/route.ts   60+ handlers   -> route evidence resolves
media:  src/app/api/**/route.ts    9 handlers    -> every domain would read ABSENT
        src/app/actions/*.ts     14 files       -> the real mutation surface
```

Media OS serves mutations through Next.js **server actions**. Declaring routes would have made all
thirteen domains unprovable for a reason unrelated to any domain. The contract declares the shape
this application actually has: `prisma/schema.prisma`, `src/lib/domain/*.ts`, `src/app/actions/*.ts`,
and the test tree.

## 4. What the meassurement found

| Tree | Tally | Detail |
| --- | --- | --- |
| Media tip `eb494e07` | **13 PRESENT / 0 PARTIAL / 0 ABSENT** | every declared item resolves (4/4 to 9/9 per domain) |
| Media `main` `df3dd60d` | **7 / 3 / 3**, exit **1** | domains 3 and 8 below their audited floor |

The `main` run is the contract earning its keep. Domains 3 and 8 measure **ABSENT** against an
audited floor of **PARTIAL**, and the contract names exactly what is missing — `Project`,
`CreativeBrief`, `ProjectDeliverable`, `PostProductionRun`, `PostProductionStageRecord` and their
services, actions and tests. That is the `#19` merge loss expressed as a **regression below the
audited floor** rather than as a red typecheck an operator has to interpret. The repairs are on the
unmerged `#23` and `#24`.

So the contract measures the queue's product value: `main` 7/3/3 → tip 13/0/0.

### Two defects in the register's own table

The register summarises its thirteen-row table as *"6 PRESENT, 3 PARTIAL, 3 ABSENT"*.

```
6 + 3 + 3 = 12          the table has 13 rows
rows 3, 8, 11, 13       are PARTIAL -> four, not three
```

`AUDITED_TALLY` is now **derived** from the rows, so the tally and the table cannot disagree.
`REGISTER_STATED_TALLY` keeps the prose value verbatim, and a test asserts the discrepancy is
isolated to the `PARTIAL` bucket — so the correction is visible and falsifiable rather than a
silently rewritten document. `AUDITED_TALLY` is `{6, 4, 3}`; the register's prose is `{6, 3, 3}`.

## 5. Tests, controls and CI

| Meassurement (media repo) | Command | Result |
| --- | --- | --- |
| The contract alone | `npx vitest run tests/acceptance` | **12 passed** |
| The register's table, regenerable | `npm run acceptance:report` | exit **0**, 13/0/0 |
| Typecheck | `npx tsc --noEmit` | exit **0** |
| Lint | `npx eslint .` | clean |
| Full suite | `npx vitest run` | **361** assertions vs **349** at `eb494e07` |
| Failing-file set | `diff` against the base run | **identical**, 15 files |

The `+12` is exactly the new nodes, attributed by the assertion count rather than inferred. All 15
failing files are the DB-dependent integration suites: this sandbox has no PostgreSQL, so they fail
at `prisma.institution.deleteMany`. That is an environment condition, present identically on the
base — not a regression.

### The guard had to be strengthened before it was a guard

The first cut set each domain's floor to its audited state — which is what Farm OS does, and is **too
weak here**. Any state better than `f53fe438` satisfies the floor, so a regression from thirteen
`PRESENT` domains back to seven would pass every assertion.

A live control proved it. Renaming one model in `prisma/schema.prisma` reddened **only** the
synthetic precondition; the substantive assertions all stayed green.

`BASELINE_TALLY` pins the measured `13/0/0`, and the same control then reddened the tally assertion too:

| Control | Nodes reddened |
| --- | --- |
| model removed, **before** the pin | **1** — synthetic precondition only |
| model removed, **after** the pin | **2** — synthetic precondition **and** the tally assertion |

Schema restored byte-identically (`sha256 847a0a71…`, `diff` empty). This is the pulse's own
self-correction: the first version of the guard would have passed the regression it existed to catch.

## 6. Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 Architecture | §I item 2 had no artifact | **artifact exists**; the contract declares its evidence shape and cites why it differs from Farm's |
| G2 Implementation | unchanged | unchanged — this adds a measurement, not a capability |
| G3 Security | unchanged | unchanged |
| G4 Testing | Media `tests/acceptance/` absent | **+12 nodes**, six controls, executed by the existing `CI` job |
| G5 CI | — | **UNKNOWN at this head** until its checks are read; the contract is collected by the unchanged `npm test` |
| G6 Integration | deployed leg unmeasured | unchanged — no deployed origin contacted |
| G7 Operational acceptance | OPEN | **OPEN** — no authorised identity, no representative data |
| G8 Documentation | register table was prose and wrong | **table regenerable**; prose defects corrected by test |
| G9 / G10 | OPEN | OPEN — no acceptance, no deployment |

**No programme gate was closed.** §I item 2 now has an executable artifact and a measured 13/0/0 at
the queue tip; that is not delivery, not acceptance, and not commissioning.

## 7. What this does not claim

- **`13/13` is `TESTED`, not `ACCEPTED`.** The directive's states are separate. `PRESENT` means a
  model, a server path and a test resolve under the programme's own definition — carried over from
  the pulse-05 audit. It says nothing about whether a workflow was exercised by an authorised human
  against representative data (G7).
- **No deployed Media OS origin was contacted.** G6's deployed leg is untouched.
- **No product behaviour changed.** No Prisma model, no migration, no route, no action, no
  authorisation path.
- **No merge, no deployment, no data mutation, no credential change, no acceptance.**

## 8. Queue state at the end of this pulse (measured)

| Repository | `main` | Open drafts | Note |
| --- | --- | --- | --- |
| Arkadia | `3716ef77` | **26** (`#863`–`#888`) + this branch | red on 3 of its own gate nodes; `#887` repairs |
| church-media-os | `df3dd60d` | **7** (`#20`–`#26`) + this branch (`#27`) | `main` does not typecheck; `#20` repairs, verified sufficient |
| rhema-farm-os | `f8e10472` | **10** (`#14`–`#23`) | `main` red; `#14` repairs |

The Media PRs are a **seven-deep stack**: `#20` (base `main`) → `#21` → `#22` → `#23` → `#24` →
`#25` → `#26`. This pulse's `#27` stacks on `#26`, because a branch off `main` `df3dd60d` cannot
produce a trustworthy verdict — `main` does not typecheck, so every check would be red for a reason
unrelated to the change.

This branch touches only `docs/programme/**`. It touches no file that any open head contends.

## 9. Directve §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**PULSE:** 73
**SANDBOX:** fresh session; three repositories re-read before any mutation
**DELIVERABLE:** Media OS (Deliverable 2) — completion criterion §I item 2
**REPOSITORY:** `Arkadia-Oversoul-Prism/church-media-os` (product) + `Arkadia-Oversoul-Prism/Arkadia` (record)
**BASE SHA:** Arkadia `3716ef77bebfd3b60b75a3745cc0af6b1e96f634`; media `eb494e0723165b4e7cc7416ac0f7b6a29c170274` (stack tip)
**FINAL SHA:** recorded in each PR; a register cannot contain its own hash
**BOUNDED MOVE:** give §I item 2 its missing artifact — an executable Media OS domain contract for the
directive's thirteen domains, with a regenerable register table and controls that can fail.
**IMPLEMENTATION:** `tests/acceptance/domain-contract.ts`, `domain-coverage.test.ts` (12 nodes, 6
controls), `report.ts`, two npm scripts.
**TESTS:** 12 passed (contract); report exit 0 at 13/0/0; `tsc` exit 0; `eslint` clean; full suite
361 vs 349 assertions with an identical 15-file failing set.
**CI:** UNKNOWN at this head until read; the contract is collected by the unchanged `npm test`.
**PR:** `church-media-os#27` (draft, stacked on `#26`); this docs PR.
**EVIDENCE:** `docs/programme/evidence/pulse-73/`; the PR body carries the meassurement tables.
**GATES CLOSED:** none.
**GATES OPEN:** G1/G4/G8 advanced; G5 UNKNOWN at head; G6 unchanged; G7, G9, G10 open;
CONTRACT-01/02 unratified.
**BLOCKERS:** §F rank 1 and 2 are owner authority; rank 3 is BLOCKED on human merge (`#887`,
media `#20`, farm `#14`); rank 4 and 5 are claimed by open heads.
**NEXT PULSE:** rank 3 is still the highest-ranked blocker and still blocked on a human merge, and
the Media stack cannot be re-based until `#20` lands. The next eligible move is the **Farm OS
counterpart of this contract**: Farm OS has `domain-contract.ts` but its `main` is red and its
`audit` talle has never been re-measured against the tree the way Media's now is — a
`acceptance:report` equivalent would make Farm's 15-domain table regenerable too, and would expose
whether the nine open Farm heads move it.
**AUTHORITY REQUIRED:** human merges (Arcadia `#863`–`#888`, media `#20`–`#27`, farm `#14`–`#23`);
ratification of CONTRACT-01/02; the entitlement-source and machine-identity decisions; any
deployment or commissioning act.
**STATUS:** COMPLETE (the bounded move landed on a branch, tested, with controls). Not merged, not
deployed, not accepted.

---

## 10. Post-push CI measurement — G5 is NOT green, and the base is why

Measured after `church-media-os#27` was pushed, at head `9977ba78`:

| Check | Result |
| --- | --- |
| `validate` | **pass** (2m3s) |
| `Typecheck, lint, tests, build` | **fail** |
| `Vercel` | fail — pre-existing (Preview has no `DATABASE_URL`) |

The failing job reached **`Production build`**, so `typecheck`, `lint` and `tests` all passed and only
`next build` failed:

```
Production build   An error occurred in `next/font`.
Production build   TypeError: Cannot read properties of null (reading '1')
Production build       at @next/font/dist/google/loader.js:122:78
```

**Not attributable to this change.** The base head `eb494e07` carries the identical failure, at the
same loader line, in run `52901461303`, without this commit. A Google-Fonts loader failure is a
network condition of the build runner, not a statement about the source tree.

**G5 stays `NOT CLAIMED`.** Not because the change is unverified — typecheck, lint and the suite all
ran and passed — but because the gate it must pass is already red on the tree it is based on. Saying
"CI is green" here would be exactly the overclaim this programme exists to avoid.

### A correction to pulse 72's claim about the Media stack

Pulse 72 recorded that *"All six pre-existing Media heads carry 3/3 `success`"*. Measured, that is
wrong. `#26` — pulse 72's own head, and this pulse's base — is **red**:

| PR | `Typecheck, lint, tests, build` |
| --- | --- |
| `#20` | success |
| `#21` | success |
| `#22` | success |
| `#23` | success |
| `#24` | success |
| `#25` | success |
| `#26` | **failure** |

Six of seven are green. The failure arrived at `#26` and is not a property of the stack as a whole —
which also means `mergeStateStatus: UNSTABLE` on `#26` is **not** merely "an artifact of the red
base", as pulse 72 recorded. For `#20`–`#25` that explanation holds; for `#26` it does not.

### What this changes about the next pulse

`#26` being red on its own head means the Media stack's tip has an unexplained build failure that
predates this pulse. It is a **rank 3 (broken pipeline)** defect and it is unowned: no open Media head
repairs it, and `#20`–`#25` do not exhibit it. It should be the next eligible Media-side move, ahead
of the Farm OS counterpart named in §9, unless a Farm OS move is preferred for independence.
