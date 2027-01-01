# Pulse 99 — three PRs recorded as merged, and none of them on `main`

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 99
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — universal entity coverage / integration integrity
**Directive §J report:** section 8

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Every row was re-read from the GitHub API at pulse start.

| Claim inherited | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `b2ad91ef` (pulse 93) / `f604495d` (pulse 87) | `git/ref/heads/main` | **superseded** — `08898620` |
| Arkadia open queue = 3 drafts #909–#911 | `pulls?state=open` | **superseded** — **1** open PR (#914), and #909–#913 are all `merged=true` |
| Pulse 96: `main` red on four checks | `commits/08898620…/check-runs` | **superseded** — the five check-runs that ran are `success` (one `skipped`) |
| Media OS `main` = `93acb10f`, 0 open PRs | `git/ref/heads/main`, `pulls` | **confirmed** |
| Farm OS `main` = `8c6c6ac`, 1 open PR (#28) | `git/ref/heads/main`, `pulls` | **confirmed** |

**`main` being green does not mean the programme's recorded work is on it.** The five checks that
ran at `08898620` are the path-filtered subset that a docs-only commit selects (`register-integrity`,
`Full-history secret scan`, `root-doc-deployment-host`, `Deployed revision is the pushed revision`,
`validate-workflow`). `security-metadata`, `router-composition`, `architecture` and
`adapter-conformance` did not run at that revision at all, so their state there was **UNKNOWN**, not
green.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security — F-2 dev-mode JWT signature verification | **No.** `tests/test_auth_deployment_posture.py` pins the fallback as intended contract, so changing it changes *when authentication is enforced* — reserved to the owner. |
| 2 | Architectural — CONTRACT-01/02 ratification | No — owner authority. |
| 3 | Broken pipelines | **No.** Arkadia's red gates are repaired on #914 (architecture) and #909 (merged); Farm OS #28 is open and unmerged. |
| 4 | **Missing universal capabilities** — directive §D.1 item 8 | **Yes, and it is not what the register says it is.** `ASSET`, `RESOURCE` and `PRODUCTION` are recorded as merged (#910, #911, #913) and are **absent from `main`**. |
| 5–8 | Contracts, product workflows, acceptance, docs | Blocked by rank 3/4. |

Rank 4 was selected in the form the evidence actually supports: the capability is not missing
because nobody wrote it, it is missing because **the merges landed on branches that are not the
default branch**.

## 3. The bounded move

Integrate the three merged-but-unintegrated platform entity PRs onto `main`, and measure every gate
the composition affects.

### 3.1 Root cause — a linear stack merged into its own bases

`#910`, `#911` and `#913` were opened with the **previous PR's head** as their base, forming a stack:

| PR | Base | Merge commit | Ancestor of `main`? |
| --- | --- | --- | --- |
| #909 (Deliverable repair) | `main` | `8411f664` | **yes** |
| #910 (Asset entity) | `fix/platform-deliverable-routes-restore-01` | `07cbbed1` | **no** |
| #911 (Resource entity) | `feat/platform-asset-entity-01` | `b0398de4` | **no** |
| #913 (Production envelope) | `feat/platform-resource-entity-01` | `b4fb3f00` | **no** |

A human merged all four. GitHub honours a PR's **base**, so three of them were merged into the
previous PR's branch and never reached `main`. `git merge-base --is-ancestor` proves it: only
`8411f664` is on `main`. **A merge is not an integration**, and this is the third recorded instance
of the class in this programme (Arkadia's own 39-head queue, Farm OS `#24`–`#27`, now this).

### 3.2 What that cost on `main`

| Universal type | On `main` | On the composed tree |
| --- | --- | --- |
| `ORGANISATION`, `WORKSPACE`, `PROJECT`, `TASK`, `APPROVAL`, `DELIVERABLE` | bound | bound |
| **`ASSET`** | **absent** — no `solspire/platform_asset_entity.py` | bound |
| **`RESOURCE`** | **absent** — no `solspire/platform_resource_entity.py` | bound |
| **`PRODUCTION`** | **present but unbound** — `platform_production_entity.py` carries no `entity_envelope` | bound |
| `PERSON`, `EVENT` | unbound | unbound |

`BOUND_TYPES` on `main` is 6 of 11; on the composed tree it is **9 of 11**. Directive §D.3 proof
item 6 ("asset and resource discovery") had **no entity to discover** on the default branch, so the
Farm OS read-only integration could not have been accepted against `main` at all.

### 3.3 Resolution is lossless, and that is a measurement

The merge base is `b2ad91ef`, not `8411f664`, because the stack was built on #909's *head* while
`main` received a separate merge commit. Four paths conflicted. For each, `git diff main stack` is
**additions only**:

| Path | Δ main → stack |
| --- | --- |
| `solspire/platform_workspace_router.py` | +472, −0 |
| `tests/test_arkadia_one_foundation_acceptance.py` | +33, −0 |
| `docs/programme/ARK-ECOSYSTEM-001-REGISTER.md` | +163, −0 (§16, §17, §18) |
| `.github/workflows/solspire-route-composition.yml` | +29, −1 (a comment line, replaced by its plural form plus the two suites) |

So every conflict was resolved to the stack side, and the resolved files were verified **byte-identical
to the stack** (`git diff b4fb3f00 -- <path>` empty for all four). This is loss restoration, not a
design decision — no design argument is needed to review it. The composed tree differs from the stack
only by `main`'s two pulse-96 documentation files (+245), so nothing on `main` was dropped either.

## 4. Measured result

Live functional probe against a throwaway store (transcript in
`evidence/pulse-99/live-probe.txt`), independent of the unit suites:

```
BOUND_TYPES: ORGANISATION, WORKSPACE, PROJECT, TASK, APPROVAL, DELIVERABLE, ASSET, RESOURCE, PRODUCTION
POST /organisation-workspaces                                          -> 201
POST /organisation-workspaces/{id}/assets      -> 201 envelope=ASSET      version=1.0 lifecycle=ACTIVE
POST /organisation-workspaces/{id}/resources   -> 201 envelope=RESOURCE   version=1.0 lifecycle=ACTIVE
POST /organisation-workspaces/{id}/productions -> 201 envelope=PRODUCTION version=1.0 lifecycle=ACTIVE
negative control, unauthenticated POST /assets  -> 401 (expected 401)
RESULT: PASS
```

| Suite | `main` `08898620` | composed tree |
| --- | --- | --- |
| **full suite** (`tests/`, `-rEf --continue-on-collection-errors`) | targeted re-run of the 13 nodes: **12 failed, 1 error** | **12 failed, 6955 passed, 43 skipped, 2 xfailed, 1 error** |
| `test_platform_asset_entity` + `resource` + `entity_envelope` + `deliverable_ci_wiring` | the two entity suites do not exist | **119 passed** |
| `openapi_boundary_determinism` + `security_production_contract` + `foundation_acceptance` + `architecture` | — | **140 passed, 1 failed** |
| `programme_register_structure` + `ci_wiring` + `queue_composition` + `solspire_route_composition` | — | **52 passed** |
| `tests/architecture` (isolated, both trees) | **1 failed, 10 passed** | **1 failed, 10 passed** |

**Zero regression, attributed by node identity rather than by count.** The composed tree's
failing/error set is 13 nodes; the same 13 nodes fail on `main`, and `comm -3` between the two sorted
lists is **empty** — so both hashes are identical
(`40f0231e9def1ccf77bd6ab27d058cb9669bb7d3bda112b98755fd9df82e457a`). Every one of the 13 is
pre-existing and either environmental or owned elsewhere:

| Node | Why it is not this pulse's |
| --- | --- |
| `test_layer_boundaries.py::test_no_layer_inversions` | an evidence probe read as product code; **#914** owns it |
| `test_mission_lifecycle_adapter_contract.py` (10 nodes) | requires `web/arkadia_console/node_modules/typescript`, absent in this sandbox |
| `test_ais_w2_living_gate_grove_handoff.py::test_no_firebase_persistence_in_gate` | pre-existing on `main` |
| `test_autonomy.py` (error) | CE-01 `weaver.autonomy` module-vs-package collision, sovereign-reserved |

The `main`-side figure is a **targeted** re-run of the four files that carry those nodes, not a second
full-suite pass; the counts are therefore not comparable to the composed run and only the node set is.

`python -m py_compile api/main.py` clean; `api/main.py` **2600** lines (at budget, untouched);
CP10 mutation boundary judge over this change's paths → **PASS**.

### 4.1 A self-inflicted defect caught before the push

The live probe was first written as `docs/programme/evidence/pulse-99/live-probe.py`. It imports
`solspire.*` and `api.auth` — the layers it measures — and `tests/architecture/test_layer_boundaries.py`
collects its corpus with `directory.rglob("*.py")`, i.e. **it walks the filesystem, not `git ls-files`**.
The gate therefore read the probe as layer-5 product code and reported **4** layer inversions where
`main` has **1**: three of them mine, in the very move whose evidence file caused them.

Renamed to `live-probe.py.txt` and the gate returns to **1 failed / 10 passed**, the `main` baseline.
Recorded rather than quietly fixed, because the shape recurs: **an evidence probe written as `.py`
under `docs/` registers new layer violations until #914 lands the `docs/**/evidence/**` exemption.**
The transcript in `live-probe.txt` is from the renamed file, so it is reproducible.

## 5. What this does not do

- **No new capability.** Nothing was written that did not already exist on a merged branch. The
  move restores recorded work to the default branch; it does not extend it.
- **No repair of the architecture node.** `test_no_layer_inversions` is red on both trees and belongs
  to #914.
- **`PERSON` and `EVENT` remain unbound**, so directive §D.1 item 8 is complete only for the nine
  entities that exist. Neither has a surface or a consumer.
- **No merge, no deployment, no data mutation, no credential change, no acceptance.** G5 is
  **UNKNOWN** until CI is read at the pushed head.
- **The stack branches are not deleted.** `fix/platform-deliverable-routes-restore-01`,
  `feat/platform-asset-entity-01` and `feat/platform-resource-entity-01` still exist; deleting them
  is a human act.

## 6. Register merge-order constraint (recorded, not resolved)

This PR appends register **§20** (pulse 99). #914 appends **§19** (pulse 98) and is open. The
register's chronology guard requires current-state sections to read in pulse order, so:

- merging **#914 first**, then this PR (re-resolving the end-of-file append so §20 follows §19), is
  chronological and green;
- merging **this PR first** leaves §20 before §19, so #914 must be renumbered to §21 before it lands.

This is recorded here rather than left for the next pulse to discover. It is the same append-collision
class pulse 64's guard exists to make visible.

## 7. Queue state at the end of this pulse (measured)

| Repository | `main` | Open PRs | `main` CI |
| --- | --- | --- | --- |
| Arkadia | `08898620` | 2 (#914, this pulse) | green on the 5 checks that ran; four path-filtered gates did not run at that revision |
| church-media-os | `93acb10f` | 0 | green |
| rhema-farm-os | `8c6c6ac` | 1 (#28) | red on both checks; repaired by #28 |

## 8. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**PULSE:** 99
**SANDBOX:** fresh session; live `main`, the open queue and all three repositories re-read before any mutation
**DELIVERABLE:** Arkadia One (Deliverable 1) — universal entity coverage
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `08898620a964f561410e5e600a8e48ca3dc6fc47`
**FINAL SHA:** recorded in PR (a document cannot contain its own hash)
**BOUNDED MOVE:** integrate the merged-but-unintegrated platform entity stack (#910 Asset,
#911 Resource, #913 Production envelope) onto `main`, and measure every gate the composition affects.
**IMPLEMENTATION:** a merge commit bringing `b4fb3f00` onto `main`; four conflicts resolved to the
stack side after proving each is an additions-only superset; `solspire/platform_asset_entity.py`
(614), `solspire/platform_resource_entity.py` (713), `solspire/platform_workspace_router.py` (+472),
`solspire/platform_production_entity.py` envelope, the boundary fixture (+216), the Asset and Resource
suites, register §16–§18, pulse records 94/95/97, plus this pulse's record and evidence.
**TESTS:** full suite **12 failed / 6955 passed / 43 skipped / 2 xfailed / 1 error**; the failing/error
node set is **13 nodes and byte-identical to `main`** (`comm -3` empty, sha256
`40f0231e…`), so zero regression; 119 passed (entity suites), 140 passed / 1 failed (boundary +
foundation + architecture), 52 passed (register + route composition); live probe PASS with a 401
negative control; CP10 judge PASS; `py_compile` clean.
**CI:** measured at `d1bb0edd` — **23/23 check-runs `completed/success`, 0 failures**, including
`security-metadata`, `router-composition`, `persistence-contract`, `adapter-conformance` and
`register-integrity`. Four of those did not execute at `main` `08898620` at all, so this PR also
establishes their state at a revision for the first time since the stack landed. **G5 is VERIFIED at
`d1bb0edd`** and is not claimed for the documentation head that records it.
**PR:** `Arkadia-Oversoul-Prism/Arkadia#915` — **draft**, base `main`.
**EVIDENCE:** `docs/programme/evidence/pulse-99/` (`diagnosis.txt`, `live-probe.py.txt`, `live-probe.txt`, `gates.txt`).
**GATES CLOSED:** G5 for this change, at `d1bb0edd` only (23/23 check-runs success). A green CI run is not acceptance, and this gate closes for the revision that produced it, not for the programme.
**GATES OPEN:** G6 deployed leg unmeasured; G7, G8, G9, G10 open;
CONTRACT-01/02 unratified; `test_no_layer_inversions` red on both trees (#914 owns it).
**BLOCKERS:** the §20/§19 register merge-order constraint in section 6; `PERSON` and `EVENT` remain
unbound; #914 unmerged; Farm OS #28 unmerged; Farm OS `#24`–`#27` still absent from its default branch;
deployment drift and the F-2 dev-mode decision are reserved to the owner.
**NEXT PULSE:** `PERSON` — the last universal entity with no binding, and the identity the
`PERSON`/`APPROVAL`/`TASK` chain needs before any cross-product acceptance can name an actor.
**AUTHORITY REQUIRED:** merge of this PR and #914, in the order recorded in section 6; merge of
Farm OS #28; a compose PR for Farm OS `#25`–`#27`; ratification of CONTRACT-01/02; the F-2 dev-mode
authorization decision; deployment authority for the revision mismatch; any commissioning act.
**STATUS:** COMPLETE for the bounded move; no gate closed, nothing merged, nothing deployed.
