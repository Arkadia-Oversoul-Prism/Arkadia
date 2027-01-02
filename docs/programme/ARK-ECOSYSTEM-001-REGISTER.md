# Arkadia Ecosystem Integration Programme — Canonical Register

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Directive form:** OpenHands × Hourly Weaver × Fresh-Sandbox Closure
**Register owner:** Arkadia (`Arkadia-Oversoul-Prism/Arkadia`), canonical location `docs/programme/`
**Last updated:** pulse 17 (Farm OS acceptance suite), 2026-12-27 — see §0.0 for the current
authoritative state and §10 for the pulse index. The pulse-05/06-era text in §0, §5–§8 is retained as
history and is superseded where it disagrees; it is not rewritten, because a register that silently
rewrites another pulse's record destroys provenance.
**Authority:** this register records state. It grants nothing. Merge, deployment, data mutation,
credential rotation and commissioning remain human decisions.

State vocabulary (never collapsed): `DESIGNED -> IMPLEMENTED -> TESTED -> ACCEPTED -> DELIVERED ->
COMMISSIONED`. A contract is not an endpoint; an endpoint is not acceptance; green CI is not
commissioning.

---

## 0. How this register is maintained

### 0.0 Current authoritative state — measured by pulse 17, 2026-12-27

| Repository | `main` | Open draft PRs |
| --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `bbf6e67a` | **0** |
| `Arkadia-Oversoul-Prism/church-media-os` | `f53fe438` | **5** (#12–#16, a stack: #12 and #13 on `main`, #14 the adapter, #15 stacked on #14, #16 the CI repair) |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `241ae03c` | **2** (#7 outside this programme, #11 facilities register) |

**The Arkadia queue that dominated pulses 04–16 is closed.** Twelve drafts (#813, #816–#823, #826, #827)
were merged by a human on 2026-12-27 between 13:28 and 14:08 UTC, so the platform slices, the composed
pulse-04–11 tree, the foundation acceptance suite and the pull-request gate repair are now on `main`.
That closes pulse 16's blocker 2 and is what made this register repairable.

**Pulse 17 measured the Farm OS domain table from evidence rather than from prose: 7 PRESENT / 7 PARTIAL
/ 1 ABSENT** at `241ae03c`. Pulse 06's summary line recorded 6/8/1, which contradicts its own table
(seven `PRESENT` rows: domains 1, 3, 4, 6, 10, 12, 15). The table was right and the summary was a
miscount; the suite now computes the number. See `pulses/PULSE-17.md` §3.

**One pre-existing defect was repaired, one was recorded.** The OpenAPI boundary inventory pinned
**392** operations while the fixture already carried **399** and `main` serves 399, so
`tests/test_openapi_boundary_determinism.py` and `test_openapi_security_production_contract.py` were
red on `main` before this change. It was repaired here because this pulse adds twelve operations the
pin exists to adjudicate: **12 entries added, 0 changed, 0 removed** (all `firebase_bearer`), the
literal moved `392 → 411`, and the fixture diff is additions-only. Both suites pass, and the
`security-metadata` check is no longer red on that surface. The matrix's evidence-name defect was
also repaired, by delegation rather than restatement: one node in the foundation module drives
`tests/test_platform_recovery_drill.py`'s own extractors, with a live negative control (an invented
`R-99` procedure in the runbook reddens exactly that node; the runbook restored byte-identically).
The reason was the gate, not tidiness — on the first CI run the failing matrix step left the new task
step `skipped`, so the checkpoint had no CI evidence at all.

**What has NOT changed:** CONTRACT-01 and CONTRACT-02 remain unratified, so no deliverable can be
`ACCEPTED`; no adapter exists for Farm OS (the catalogue still reports
`adapter_state: "NOT_IMPLEMENTED"`); and no authorised identity has exercised a product workflow, so G7
is open for all three deliverables. A merge is not an acceptance.

### 0.1 Historical maintenance note (pulse 05, superseded by §0.0)

Verified against GitHub on 2026-12-27 by pulse 05 (`git ls-remote` + `gh pr list`), not carried over
from prior checkpoints.

| Repository | Branch | Commit | Verification |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `main` | `07dda4bb` | verified by pulse 04 (`git ls-remote`); #810 register merged last |
| `Arkadia-Oversoul-Prism/church-media-os` | `main` | `f53fe438` | advanced by **#11**; `CI` and validation **success** on main |
| `Arkadia-Oversoul-Prism/church-media-os` | `fix/mediaos-ci-isolated-postgres` | `963ae91e` | PR **#11**, `CI` and `validate` **pass** |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `main` | `aa422a4b` | fetched; `validate` green |
| `Arkadia-Oversoul-Prism/Arkadia` | `docs/programme-register-01` | `8eefddb6` | PR **#810** this register |
| `Arkadia-Oversoul-Prism/Arkadia` | `feat/platform-product-registry-01` | `8b42c9ad` | PR **#811** — **MERGED** as `5c549348` |
| `Arkadia-Oversoul-Prism/Arkadia` | `feat/platform-identity-introspection-01` | `8bba4464` | PR **#812** — **MERGED** as `3f74ac9e` (rebased; original head `1d6340b4`) |
| `Arkadia-Oversoul-Prism/Arkadia` | `feat/platform-idempotency-01` | `39d665cb` | PR **#813** — draft, **open**, 2 commits behind `main` |
| `Arkadia-Oversoul-Prism/church-media-os` | `feat/mediaos-review-approval-domain` | `fded572` | PR **#12** — draft, **open**, this pulse |

Open PRs at pulse-05 start: Arkadia **1** (draft **#813**), church-media-os **0**, rhema-farm-os
**1** (draft **#7**). All three facts were re-read from `gh pr list` and `git ls-remote` at pulse
start; nothing in this section is carried over from a previous sandbox.

**Finding — the register's currency depends on an unmerged PR.** Pulse 04 recorded its own work in
this document *on the `feat/platform-idempotency-01` branch*, so `main`'s copy still describes pulse
03b while #813 is open. Anyone reading `main` therefore reads a register that is one pulse behind the
programme. Pulse 05 read the branch copy (`git show origin/feat/platform-idempotency-01:docs/...`) to
reconstruct pulse 04 and states the gap here instead of silently "correcting" it: until #813 merges,
`main` is not the current register.

**#813's check-runs on `39d665cb`:** 17 `success`, 1 `skipped` (`native-arkadia-golden-workflow`), 2
`failure` (`beta-beta-01-english`, `bundle-beta-evidence`). Both failures belong to the
`N-ATLAS external beta validation` workflow, which this register already classifies as a property of
the live external provider rather than of the tree (§5.2). Pulse 05 did not re-verify that
classification and does not claim #813 is green: G5 for #813 is **UNKNOWN** at this revision.

**Sandbox environment hazard, recorded because it will recur.** This automation sandbox injects
`DATABASE_URL` *and* `TEST_DATABASE_URL` pointing at an unrelated database. Church Media OS's
`src/lib/db/safety.ts` correctly refuses it (`Refusing to use database "personal_writer"`), so the
suite and `db:migrate` must be run with both variables unset (`env -u DATABASE_URL -u
TEST_DATABASE_URL …`) so the repository's own `.env` applies. PostgreSQL 17 for the tests was run as
a disposable `postgres:17` container via `sudo docker` (the daemon is not started by default). None
of this touches a real database. Pulse 03 re-verified pulse 02's claims with `git ls-remote`
and the check-run APIs before doing any work: `main` `6bfaa083`, #810 `a10e468f`, #811 `8b42c9ad`
with **20/20** check-runs `success`, Media `main` `a0cc17cc` with its known failing `CI` run,
PR **#11** head `963ae91e` green, Farm `main` `aa422a4b`, PR **#7** head `ecad5647`. Nothing in
pulse 02's record was contradicted.

A document cannot contain its own hash. Pulse 01's register commit is `8eefddb6`; pulse 02's are the
commits after it on this branch. Row values above are the state observed when the pulse started, and
the CI evidence in section 5.3 was read afterwards against PR #811's head `8b42c9ad`.

Branch protection / rulesets: `/branches/main/protection` returns 403 to this token on all three
repositories and each reports **0** rulesets. Required-check configuration therefore cannot be
asserted from this sandbox; treat it as unknown, not as "none".

### 0.2 Current authoritative state — measured by pulse 31, 2026-12-28

Sections 0 and 0.1 above are the pulse-05 measurement and are left untouched; this section is the
newer reading and supersedes them where they disagree.

| Repository | `main` | Open drafts |
| --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `bbf6e67a` | **13** (#828–#839, plus **#840** the pulse-29 composition head `79c8da7a`) |
| `Arkadia-Oversoul-Prism/church-media-os` | `f53fe438` | **8** (#12–#18, plus **#19** the pulse-30 composition head `9a01f19a`) |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `241ae03c` | **4** (#7, #11, #12, #13) |

**Finding — this file on `main` is twenty-five pulses behind the programme.** Section 10 below still
says "this register stops at pulse 03b" and names PRs #819/#820 as unmerged; those merged on
2026-12-27, and `docs/programme/pulses/` now carries records through `PULSE-16` on `main`. Pulse
records 17–30 exist **only** on unmerged branches — `prog/pulse-29-queue-composition-01` (#840) carries
the newest register copy and `PULSE-17.md`…`PULSE-29.md`; `prog/pulse-30-mediaos-queue-composition-01`
(#19, `church-media-os`) carries `PULSE-30.md`. Directive section B asks for durable programme memory in
the canonical repository, so this is a standing defect of the pulse model, not a documentation
oversight: a register updated on a branch that never merges is volatile memory with extra steps. Pulse
31 records it here instead of writing a third competing copy.

**What pulse 31 established (detail in [`pulses/PULSE-31.md`](pulses/PULSE-31.md)).** The read-only
integration is now *exercised*, not merely declared. `scripts/platform_integration_proof.py` boots the
real `/api/platform/v1` router on loopback with a disposable SQLite store and drives the product's own
adapter entry point against it over HTTP; **9/9 scenarios pass** against `main` `bbf6e67a` *and* against
the pulse-29 composition head `79c8da7a`, with `church-media-os` `9a01f19a` as the adapter under test.
Three planted defects in the platform (tenant predicate, §6 envelope, installation state filter) each
reddened a distinct subset of scenarios and were restored byte-identically, so the oracle is proved able
to fail. Evidence: `docs/programme/evidence/pulse-31/`.

**Two corrections to earlier records.** Pulse 30's "each chain's head already contains its parents" is
true of *content* and false of *ancestry* (the composed head does not contain #12/#13/#14 as commits).
Pulse 30's "the identical farm-os adapter defect" was **repaired** at `109a813` (2026-12-28T02:13Z); what
remains there is a *declaration* gap — farm's `contract.ts` does not name `ARKADIA_ERROR_ENVELOPE_PATH`,
so Arkadia's manifest for it can only be hand-derived. Arkadia's two conformance manifests still record
`["detail","code"]` and therefore report `NON-CONFORMANT` for adapters that have moved on; regenerating
them is the next bounded move, not this one.

---

## 0.3 Current authoritative state — measured by pulse 32, 2026-12-29

Sections 0.1 and 0.2 are left untouched as the pulse-05 and pulse-31 measurements; this section
supersedes them where they disagree.

| Repository | `main` | Open drafts |
| --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `f3c4a438` | **0** |
| `Arkadia-Oversoul-Prism/church-media-os` | `f53fe438` | **8** (#12–#19; #19 head `9a01f19a`) |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `241ae03c` | **4** (#7, #11, #12, #13) |

**The Arkadia queue is closed, and with it the register-currency defect §0.2 recorded.** All thirteen
drafts (#828–#840, plus #841 = pulse 31) were merged by a human on 2026-12-28 between 22:07:45Z and
22:14:41Z (`gh pr list --state merged`), so `docs/programme/pulses/PULSE-17.md` … `PULSE-31.md` and
the register text that describes them are now on `main`. §0.2's finding — "a register updated on a
branch that never merges is volatile memory with extra steps" — is therefore **closed by the human
merge, not by a repair**, and the same structural risk now applies to the Media and Farm queues: their
pulse records live only on their own unmerged branches.

**What pulse 32 established (detail in [`pulses/PULSE-32.md`](pulses/PULSE-32.md)).** The conformance
manifest is now a **derived artifact** rather than a hand-typed declaration.
`scripts/derive_adapter_manifest.py` reads the adapter's own `contract.ts` and `client.ts` and emits
the manifest, with `--verify` reproducing a committed file from a pinned checkout, and **exits 3 with
a gap list instead of inventing a value** when the product does not declare a fact. Consequences:

- `church-media-os.json` regenerated from `9a01f19a` → the oracle now reports Media **`CONFORMANT`**.
  It had been reporting a repaired adapter as broken, which is a measurement error the programme would
  otherwise quote as product debt.
- `rhema-farm-os.json` keeps its `NON-CONFORMANT` verdict and now **records that it cannot be derived**:
  farm's `contract.ts` declares no `ARKADIA_ERROR_ENVELOPE_PATH`, so the fixture's `["detail","code"]`
  is marked a hand-derived stand-in rather than a declaration the product makes. Repairing it is a
  change in the farm repository and is the next bounded move.

**Measured but NOT repaired (recorded so the next pulse does not re-derive it).** CI at PR #843's head
`296f88b6` is 15/17 `success`. The two failures are classified, not fixed: `native-arkadia-golden-workflow`
drives a live external provider (already classified in §5.2 as a property of that provider), and
`trigger-coverage` fails because `solspire-route-composition.yml` executes
`tests/test_platform_workspace_payload_contract.py` without selecting it in its `paths` filters —
reproduced identically on `main` `f3c4a438` (2 failed, 67 passed on both trees), so it is pre-existing
debt and a separate bounded repair. `main` carries no `trigger-coverage` run at that revision, which is
an absence of execution, not a pass.

**What has NOT changed:** CONTRACT-01 and CONTRACT-02 remain unratified, so no deliverable can be
`ACCEPTED`; no authorised identity has exercised a product workflow, so G7 is open for all three
deliverables; G6's deployed leg is unmeasured. A merge is not an acceptance, and a truthful static
oracle is not an operational integration.

## 0.4 Current authoritative state — measured by pulse 33, 2026-12-29

Sections 0.1–0.3 are left untouched as the pulse-05, pulse-31 and pulse-32 measurements; this
section supersedes them where they disagree.

| Repository | `main` | Open drafts |
| --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `d9985523` | **0** at pulse start |
| `Arkadia-Oversoul-Prism/church-media-os` | `f53fe438` | **8** (#12–#19; #19 head `9a01f19a`) |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `241ae03c` | **4** (#7, #11, #12, #13; #13 head `01cefe36`) |

**What pulse 33 established (detail in [`pulses/PULSE-33.md`](pulses/PULSE-33.md)).** The farm
adapter now *declares* the CONTRACT-02 §6 envelope it reads, so its conformance manifest is derived
from the product instead of typed beside it, and the oracle reports **both** adapters `CONFORMANT`:

- `rhema-farm-os` PR #13 (`01cefe36`) declares `ARKADIA_ERROR_ENVELOPE_PATH` /
  `ARKADIA_ERROR_REQUEST_ID_PATH` in `contract.ts` and reads them through `readDeclaredPath`, so the
  declaration decides behaviour rather than restating a literal. 133 unit tests pass, `tsc` clean;
  mutating the declared path reddens 7 product nodes.
- `tests/fixtures/adapter_conformance/rhema-farm-os.json` is regenerated from `01cefe36`; the
  oracle verdict moved `NON-CONFORMANT` → **`CONFORMANT`** (exit 1 → exit 0 for the whole fixture
  set).

**A defect the pulse found in its own tool, and repaired.** `derive_adapter_manifest.py --write`
preserved every pre-existing key, so writing over a manifest that recorded a *failed* derivation
produced a file carrying derived values **and** `derivation.status: "UNDERIVABLE"`. `--write` now
drops an inherited `derivation` block (keeping facts it cannot derive, such as
`product_pull_request`), and `--verify` reports `derivation.status` drift when a committed manifest
claims `UNDERIVABLE` while a fresh derivation succeeds.

**Measured, not asserted.** Full suite on the branch: `13 failed, 6280 passed, 33 skipped, 2
xfailed, 1 error`; the failing/error **node set** is byte-identical to `main` `d9985523` measured in
a worktree over the same files — 14 nodes, sha256 `edc8d6bbec42…`, `comm -3` empty. The `+22
passed` over pulse 32's `6258` decomposes as the `+19` pulse 32 added plus the `+3` new derivation
nodes this pulse adds (`--collect-only`: 17 → 20 in `tests/test_derive_adapter_manifest.py`).

**What has NOT changed:** CONTRACT-01 and CONTRACT-02 remain unratified, so no deliverable can be
`ACCEPTED`; no authorised identity has exercised a product workflow, so G7 is open for all three
deliverables; G6's **deployed** leg is unmeasured, and farm's adapter has not been driven against
the platform router the way Media's was in pulse 31. A truthful static oracle is not an operational
integration.

---


## 0.4 Current authoritative state — measured by pulse 34, 2026-12-29

Sections 0.1–0.3 are left untouched as the pulse-05, pulse-31 and pulse-32 measurements; this section
supersedes them where they disagree.

| Repository | `main` | Open drafts |
| --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `d9985523` | **2** — #844 (pulse 33) and #845 (a performance lane outside this programme) |
| `Arkadia-Oversoul-Prism/church-media-os` | `f53fe438` | **8** (#12–#19; #19 head `9a01f19a`) |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `241ae03c` | **4** (#7, #11, #12, #13; #13 head advanced to `ce53bb80`) |

**Pulse 33's record is not on `main`.** PR #844 (draft, head `f3cf9d64`, `MERGEABLE`/`CLEAN`, **14/14**
check-runs `success`) carries the farm envelope declaration, its derivation evidence and a register
section of its own. This section is written against `main`'s copy, so it cannot cite §0.4 from #844 —
that number is used here. Reading `main` therefore still shows the register one pulse behind until
#844 merges; the structural risk is the one §0.2 named, and the human merge is what closes it.

**What pulse 34 established (detail in [`pulses/PULSE-34.md`](pulses/PULSE-34.md)).** Farm OS's
read-only integration leg is now **measured against a running platform**, not inferred from a static
manifest. `scripts/platform_integration_proof.py` became product-parameterised (`--product`), the farm
repository gained the entry point that harness drives (`ce53bb80`, PR #13), and the run is **12/12
PASS** with six refusal scenarios. Media's leg re-ran **10/10 PASS** on the same harness, so making the
harness product-aware changed no verdict it had already established.

**The proof is now behind a gate.** `grep -rn test_platform_integration_proof .github/workflows/`
returned **0** before this pulse: the harness's own guards were executed by no workflow. The
`platform-adapter-conformance` gate now selects both harness files in both `paths` filters and
executes the suite, and its wiring guard asserts that (`GUARD_INPUTS` includes both).

**A control that did not bite, recorded.** Removing the platform's membership predicate left
`farm.cross_tenant` **PASSing**, because the adapter refused for a different reason (its installation
read still 404'd). The scenario was measuring "the adapter refused", not "the platform kept the
tenant". `platform.tenant_isolation` now asserts the listing directly and reddens under that defect.
A control that only proves *something* refused is not a tenant-isolation control.

**What has NOT changed:** CONTRACT-01 and CONTRACT-02 remain unratified, so no deliverable can be
`ACCEPTED`; no authorised identity has exercised a product workflow, so G7 is open for all three
deliverables; G6's **deployed** leg is unmeasured for both products. A loopback proof with a
disposable store is not a deployment observation, and a merge is not an acceptance.


## 0.5 Current authoritative state — measured by pulse 35, 2026-12-29

Sections 0.1–0.4 are left untouched as the pulse-05/31/32/34 measurements; this section supersedes
them where they disagree.

| Repository | `main` | Open drafts |
| --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `89ee2c7c` | **0** |
| `Arkadia-Oversoul-Prism/church-media-os` | `f53fe438` | **8** (#12–#19; #19 head `9a01f19a`) |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `241ae03c` | **4** (#7, #11, #12, #13; #13 head `ce53bb80`) |

**The Arkadia draft queue is empty again.** #844 (pulse 33) and #846 (pulse 34) were merged by a
human, followed by two lanes outside this programme (#845 performance, #847 transmissions), which is
what moved `main` from `d9985523` to `89ee2c7c`. Pulse records 17–34 are therefore on `main`; only the
Media OS and Farm OS pulse records remain on unmerged branches, because those queues are open.

**`main` was red on `trigger-coverage`, and a green `main` HEAD did not show it.** `ci-gate-trigger-
coverage.yml` is path-filtered to `tests/**` and `.github/workflows/**`; #847 touched neither, so at
`89ee2c7c` the check-run list carries **12 success + 1 skipped** and `trigger-coverage` is **absent**.
At `d9985523` it is present and `failure` (run `52419399685`). An absent check is not a passing check.

**What pulse 35 established (detail in [`pulses/PULSE-35.md`](pulses/PULSE-35.md)).**
`solspire-route-composition.yml` executed `tests/test_platform_workspace_payload_contract.py` in one
of its five steps and selected it in **neither** `paths` filter, so a change to that CONTRACT-02 §5.2
contract triggered no gate at all. `grep -rn` confirmed the workflow was the contract's only
execution site. Repaired with two filter entries; the global guard that caught it
(`tests/test_gate_filter_selection.py`) needed no change and no local second copy was added, because a
second detector for one property drifts from the first.

**What has NOT changed:** CONTRACT-01 and CONTRACT-02 remain unratified, so no deliverable can be
`ACCEPTED`; no authorised identity has exercised a product workflow, so G7 is open for all three
deliverables; G6's **deployed** leg is unmeasured for both products; no adapter runbook or platform
recovery procedure exists (G8). The repair lives on a branch: `main` stays red until a human merges it.
A repaired CI filter is not a capability, and a merge is not an acceptance.

---

## 0.6 Current authoritative state — measured by pulse 36, 2026-12-29

Sections 0.1–0.5 are left untouched as the pulse-05/31/32/34/35 measurements; this section
supersedes them where they disagree.

| Repository | `main` | Open drafts |
| --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `769242cb` | **0** in this programme (**#850** open outside it, Arkana conversation) |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **0** |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **0** |

**Both product queues are empty and both adapters are on `main`.** Pulse 35 measured Media OS
`f53fe438` with 8 open drafts and Farm OS `241ae03c` with 4. Between that reading and this one a
human merged them: Media OS advanced through **#19** ("compose the seven Media OS drafts into one
head, and repair the adapter's failure-envelope read"), Farm OS through **#13** (the Arkadia
read-only integration adapter). This contradicts two standing claims in earlier sections:

- §0.0's *"no adapter exists for Farm OS (the catalogue still reports `adapter_state:
  NOT_IMPLEMENTED`)"* is **superseded**. `rhema-farm-os@f8e10472` carries
  `src/lib/integration/arkadia/{client,contract,mapping,discovery,handler,port,repository,failures}.ts`
  plus `src/app/api/integration/arkadia/{discovery,health}` and five unit/atomicity test files.
  `church-media-os@df3dd60d` carries the same shape plus
  `src/components/integration/arkadia-integration-panel.tsx`. Both ship
  `scripts/arkadia-integration-proof.ts`.
- **F-1 is closed as a source-level defect by pulse 36** (this branch): 12 credential-mutating
  operations in `api/key_routes.py` refused an anonymous caller, 9 of them now additionally require
  `require_sovereign`. Detail in [`pulses/PULSE-36.md`](pulses/PULSE-36.md). `main` still carries the
  defect until a human merges the branch.

**What this does *not* close.** The adapters existing in `main` is repository evidence, not an
operational integration. G6 requires the adapter to talk to the **actual** target API with an
authorised identity; both products' adapters were exercised only against the platform's own
in-process/sandbox route (pulses 31–34), and no deployed leg has been observed. G7 is open for all
three deliverables. CONTRACT-01/02 remain unratified, so nothing is `ACCEPTED`. `execution_authority`
still gates **3 of 110** mutation routes (2.7%) — unchanged by pulse 36, which added an *identity*
guard, not envelope coverage. F-1b (anonymous credential reads) and F-2 (dev-mode JWT verification)
remain open.

**Measured at pulse 36, not inherited:** full suite on the branch is **11 failed / 6364 passed / 34
skipped / 2 xfailed / 1 error**, failing-or-error node set **12** nodes,
`sha256 650b48ac3baa340eca56a181937fde64d1ca33112eb06a7d6f0d7bdc41557d3c` — identical to
`origin/main` `769242cb` measured in a detached worktree in the same environment (`comm -3` empty).
Ten of the twelve are `test_mission_lifecycle_adapter_contract.py` (needs
`web/arkadia_console/node_modules/typescript`), one is the sovereign-reserved CE-01 collection error
(`tests/test_autonomy.py`), one is a Gate source assertion. **A fingerprint is environment-scoped:**
this one is mine, measured here, and supersedes older figures for this revision.

---

## 2. Deliverables

The programme has exactly three deliverables. A deliverable is `DELIVERED` only when it is merged,
and `ACCEPTED` or `COMMISSIONED` only by an explicit human act.

### DELIVERABLE 1 — Arkadia One (universal operating foundation)

Required capabilities and the state the evidence supports. Per-slice detail is in the pulse records;
this table records only what the evidence establishes.

| Capability | Contract | Implementation | Tests | Notes |
| --- | --- | --- | --- | --- |
| Personal subject workspace | frozen (INTEGRATION-005) | IMPLEMENTED (`solspire/workspace_manager.py`) | TESTED (existing suite) | `GET /solspire/workspace` provisions on read |
| Organisation workspace | CONTRACT-01 (PROPOSED) | IMPLEMENTED (`solspire/organisation_workspace_manager.py`, 642 lines) | TESTED (`tests/test_organisation_workspace_manager.py`) | create / read / rename / suspend / restore |
| Memberships, roles, invitations | CONTRACT-01 | IMPLEMENTED | TESTED | ADMIN / MEMBER / GUEST; hashed one-time tokens; expiry |
| Membership lifecycle | CONTRACT-01 | IMPLEMENTED | TESTED | suspend, revoke, ownership transfer + accept |
| Audit trail | CONTRACT-01 / CONTRACT-02 §5.6 (amendment, unratified) | IMPLEMENTED (`workspace_audit_events` + `workspace_audit_chain`); read/verify surface on the platform router (pulse 39) | TESTED (`tests/test_arkadia_one_foundation_acceptance.py`: 6 nodes) | per-workspace actor/event/request-id records, **plus** an OWNER/ADMIN read surface with a sequence cursor and a sha256 hash chain that reports the first break; pre-chain rows are counted as `unchained_events`, never as tampering |
| Versioned platform API | CONTRACT-02 (PROPOSED) | IMPLEMENTED `solspire/platform_workspace_router.py` at `/api/platform/v1` | TESTED (`tests/test_platform_workspace_router.py`) | router owns schema materialisation via lifespan |
| `GET /api/platform/v1/me` | CONTRACT-02 section 5.1 | IMPLEMENTED + TESTED (`solspire/platform_workspace_router.py`, `1d6340b4`, PR #812) | TESTED (13 new nodes) | canonical serialization frozen to `canonical_subject_ref()` — the key `workspace_memberships` uses — so introspection cannot hand out an unresolvable reference |
| Product registration / installation | CONTRACT-02 section 5.4 | IMPLEMENTED + TESTED (`solspire/platform_product_registry.py`, `8b42c9ad`, PR #811) | TESTED (15 new nodes) | catalogue is code-defined; installations are org-scoped durable rows; entitlement source unresolved, so entitlement is catalogue-wide |
| Installation revocation | CONTRACT-02 section 5.4 | IMPLEMENTED + TESTED (same branch) | TESTED | immediate, audited with request id; re-installation is a new audited row |
| Universal Project entity | CONTRACT-02 (amendment, unratified) | IMPLEMENTED (`solspire/platform_project_entity.py` + 7 operations on the platform router, pulse 41) | TESTED (`tests/test_platform_project_entity.py`: 15 nodes; foundation acceptance: 2 journeys + 7 anonymous-caller parametrizations) | create / list / read / rename / suspend / restore / archive; ADMIN-or-OWNER for every mutation; another workspace's project is the same 404 as an absent one; a `source_product` declaration needs a registered product installed and enabled in that workspace; the row carries **no** product domain data |
| Idempotency keys for mutations | CONTRACT-02 section 7 | IMPLEMENTED + TESTED (`solspire/platform_idempotency.py`, PR #813) | TESTED (12 SQLite + 1 PostgreSQL-parity node) | optional header; binds subject + operation + canonical digest; replay / `409 idempotency_key_conflict` / `409 idempotency_in_progress`; scoped by subject so tenants cannot cross-replay; all 13 mutating routes |
| Integration authentication for non-human callers | CONTRACT-02 section 4.2 | **NOT IMPLEMENTED** | — | contract deliberately selects no machine credential; user-delegated forwarding exists only as a design |
| Tenant isolation proof across products | CONTRACT-02 | **PARTIAL** | TESTED inside the platform | cross-organisation read/write/revoke are the same 404 as a nonexistent workspace; no adapter exists to prove it end to end |

Both contracts (`ARKADIA-ORGANISATIONAL-WORKSPACE-CONTRACT-01`,
`ARKADIA-PRODUCT-INTEGRATION-CONTRACTS-02`) still declare **Implementation authority: NONE** and
**HUMAN REVIEW REQUIRED**, and CONTRACT-02 §15 requires seven approvals before *any* implementation
PR. Code has outrun the contracts: five slices are merged or in review against an unratified design.
Nothing here can be `ACCEPTED` until the owner ratifies, or records the divergence.

### DELIVERABLE 2 — Media OS

- Application: `church-media-os` — Next.js 15, Prisma 6, PostgreSQL, Firebase identity
  (`arkadia-2d4a7`), institution-scoped authorization. Independently deployable.
- Integration adapter to Arkadia One: **IMPLEMENTED on unmerged PR #14** (read-only); its
  conformance manifest is `CONFORMANT` since pulse 32. State: IMPLEMENTED + TESTED inside the
  product and statically conformant; **not DELIVERED** (unmerged) and **not ACCEPTED**.

**Domain audit (pulse 05, measured against `f53fe438`).** Each row cites the artefact the claim
rests on. `PRESENT` means a model *and* a server-side path *and* a test exist; `PARTIAL` means some of
those are missing; `ABSENT` means the domain has no model at all. Nothing here is inferred from the
merged "premium operations" work or from page copy.

| # | Required domain | State | Evidence |
| --- | --- | --- | --- |
| 1 | Organisation and workspace management | PRESENT | `Institution`, `Membership`, `Role` models; `src/lib/auth/context.ts`; `app/setup`; `tests/integration/authorization.test.ts`. One institution per user (`User.activeInstitutionId`) — there is no multi-workspace switcher |
| 2 | Departments, people, teams and permissions | PRESENT | `Department`, `User`, `Membership`, `Role`; `src/lib/auth/policy.ts` (35 permissions × 5 roles); `app/(app)/volunteers`, `app/(app)/settings` |
| 3 | Production projects and briefs | PARTIAL | `Service` (a service *event*) + `ProductionTask`; `app/actions/production.ts`. **No project or brief entity**: nothing carries a creative brief, deliverables or a project lifecycle |
| 4 | Editorial calendars and scheduling | ABSENT | `grep -rn calendar src/app` matches only the page eyebrow "Service calendar" over a service list. Scheduling exists only as `PublishingStatus.SCHEDULED` (an unused enum value); there is no calendar model or scheduling surface |
| 5 | Production planning and task management | PRESENT | `ProductionTask`, `TaskNote`; `src/lib/domain/tasks.ts`; `tests/integration/tasks.test.ts` |
| 6 | Equipment and resource management | PRESENT | `Equipment`, `EquipmentCustody`, `MaintenanceRecord`, `Incident`, `ServiceEquipment`; `src/lib/domain/equipment.ts`; `tests/integration/equipment.test.ts` |
| 7 | Media asset library and metadata | PRESENT | `MediaAsset`, `MediaVersion`; `src/lib/domain/media.ts`; storage drivers (`src/lib/storage/{local,s3}.ts`); `app/api/files/[versionId]`; `tests/integration/media.test.ts` |
| 8 | Post-production workflows | PARTIAL | Version upload with a note, re-entry to `REVIEW`, immutable original (`addMediaVersion`). No editing/render stage tracking, no review-to-render handoff |
| 9 | Review, revision and approvals | **PRESENT after PR #12** (was PARTIAL) | Before: `MediaLifecycle.REVIEW/APPROVED` plus an `approvedById`/`approvedAt` stamp only — no decision record, no rationale, no route back to the author. After: `MediaReview` bound to the reviewed `MediaVersion`, mandatory rationale for change requests, append-only history, `tests/integration/media-review.test.ts` (11 nodes) |
| 10 | Publishing and distribution integrations | ABSENT | `PublishingStatus` and the `PUBLISHED` transition only. No channel, destination, schedule or distribution adapter; nothing leaves the system |
| 11 | Reporting and analytics | PRESENT (operational), PARTIAL (analytics) | `src/lib/domain/reports.ts`, `app/(app)/reports` — completion, equipment condition, incidents, participation, media lifecycle, plus an explicit "what these reports do not measure" panel. No time-series/trend analysis |
| 12 | Operational finance and costing | ABSENT | No `budget`, `cost` or `finance` model in `prisma/schema.prisma`; `Institution.currency` is the only money-adjacent field |
| 13 | Auditability and data protection | PRESENT (audit), PARTIAL (protection) | `ActivityEvent` + `src/lib/activity.ts` written inside the same transaction as every mutation; `canViewContactDetails` restricts personal contact data by role. No retention, export or erasure policy |

Summary: **6 PRESENT, 3 PARTIAL, 3 ABSENT** before this pulse; domain 9 moves to PRESENT with PR #12.
The three ABSENT domains are editorial calendar/scheduling (4), publishing/distribution (10) and
operational finance/costing (12) — all of them real product work, none of them blocked by a human
decision.

### DELIVERABLE 3 — Farm OS

- Application: `rhema-farm-os` — Next.js 15, Prisma 6, PostgreSQL, NextAuth v5 credentials +
  Argon2id, division-scoped capabilities, provenance-aware records.
- Production Prisma migration pipeline merged (`b6c3a355`, PR #8); recovery/migration alignment
  audit sits in draft PR #7.
- Domain coverage **measured at pulse 06** against the 15 required domains (first measurement in this
  programme): **6 PRESENT / 8 PARTIAL / 1 ABSENT** at `241ae03c`. Evidence per row is in §5.6; the
  counts are `PRESENT` for a domain only where a model, a route/service and a test all exist.
- Domain 2 (land, facilities and infrastructure) was the `ABSENT` one: `Location` carried a free-text
  `kind`, `facilities`/`infrastructure` matched 0 source files, and there was no hierarchy, extent,
  condition or maintenance history. Implemented on PR **#11** (`3371508`): typed facility register on
  the existing `Location`, hierarchy, area/capacity that stay `null` when unrecorded, decommission
  guards, and a maintenance log that enters `PENDING` and needs a management decision with evidence.
  State: **IMPLEMENTED + TESTED**, not DELIVERED (unmerged) and not ACCEPTED.
- Remaining PARTIAL domains and what each is missing are enumerated in §5.6; the largest are
  procurement (no purchase orders), workforce (no shifts/roster/training), forecasting (no forecast
  path at all) and AI-assisted capture (no model integration in `src/`, so only the human-verified
  import half exists).
- Integration adapter to Arkadia One: **IMPLEMENTED on unmerged PR #13** (read-only); its
  conformance manifest became derivable and `CONFORMANT` in pulse 33 (commit `01cefe36`). State:
  IMPLEMENTED + TESTED inside the product and statically conformant; **not DELIVERED** (unmerged)
  and **not ACCEPTED**. M6's *static* leg is measured; its *deployed* leg is not.

### Cross-product integration

No adapter, no authenticated service call by a product, no tenant mapping, no cross-product
visibility. Directive section E's ten proofs are all open. The platform half they will consume
(identity, memberships, installations, revocation, audit) exists; the product half is blocked by
CONTRACT-02 §15.

---

## 3. Milestones

| ID | Milestone | State |
| --- | --- | --- |
| M1 | Canonical contracts for organisational workspace and product integration | DESIGNED (merged #803) — human review outstanding |
| M2 | Organisation workspace, membership, invitation and audit implementation | IMPLEMENTED + TESTED (#805 and predecessors) |
| M3 | Versioned `/api/platform/v1` read surface for workspaces and identity introspection | IMPLEMENTED + TESTED (identity introspection on PR #812) |
| M4 | Product registry and installation (server-enforced, org-scoped) | IMPLEMENTED + TESTED, read-only slice (PR #811); idempotency keys delivered in pulse 04 (PR #813) — entitlement source, non-human identity and the `SUSPENDED` endpoint still open |
| M5 | Media OS read-only integration proof | **READ-ONLY LEG EXERCISED** — adapter on unmerged PR #14, 9/9 scenarios driven against the real platform router on loopback (pulse 31); deployed leg unmeasured; not ACCEPTED |
| M6 | Farm OS read-only integration proof | **PARTIAL** — adapter on unmerged PR #13, statically `CONFORMANT` since pulse 33 (`01cefe36`); the runtime read-only proof has not been exercised for farm, and the deployed leg is unmeasured |
| M7 | Governed cross-product visibility and orchestration | NOT STARTED |
| M8 | Media OS domain coverage against the 13 required domains | IN PROGRESS — audited (6 PRESENT / 3 PARTIAL / 3 ABSENT at `f53fe438`); domain 9 implemented on PR #12; domains 4, 10, 12 absent |

Dependencies: M4 -> M5, M4 -> M6; M5 and M6 -> M7; M8 and M9 are independent of M5/M6 and of
each other (different repositories), so they are the only eligible product moves while the adapters
stay blocked. M1 human review gates nothing technically but
gates any claim of acceptance for M2/M3.

---

## 4. Gate definitions and status

| Gate | Status | Evidence |
| --- | --- | --- |
| G1 Architecture | PARTIAL | CONTRACT-01/02 merged; both self-declare PROPOSED and unauthorised for implementation. The registry extends the same store and the same authorization primitives rather than creating a second authority |
| G2 Implementation | PARTIAL | organisation-workspace slice, the product registry, identity introspection and platform idempotency keys are real (PR #813 applies `@idempotent` to all 13 mutating routes); entitlement source, non-human identity, rate limiting and the `SUSPENDED` installation endpoint remain absent; both read-only adapters exist on unmerged product PRs (#14 media, #13 farm) |
| G3 Security | PARTIAL | 28 new nodes across pulses 02 and 03 cover cross-organisation concealment, admin-only mutation, smuggled scope fields, revoked membership, suspended workspace, immediate revocation, forged authorization claims, fail-closed subject resolution and non-cacheable identity responses. No pen-test, no rate limiting, no machine identity |
| G4 Testing | PARTIAL | platform suites re-run each pulse (52 workspace nodes, 15 registry nodes, 13 identity nodes); pulse 04 adds **12** idempotency nodes + 1 PostgreSQL-parity node, all green, with negative controls (reverting the router wiring reddens 5; dropping the subject from the scope reddens 1); Media OS **67/67** against real PostgreSQL 17 from pulse 01; pulse 33 adds **+3** derivation nodes (17 -> 20) with three live negative controls; product domain suites still unaudited |
| G5 CI | Media OS: CLOSED for PR #11 head `963ae91e` (`CI` pass, `validate` pass). Arkadia: **CLOSED** for PR #812 head `1d6340b4` — **20/20** check-runs `SUCCESS`, including `test`, `persistence-contract` (the identity suite under real PostgreSQL), `boundary`, `security-metadata` and `posture-currency`; also CLOSED for PR #811 head `8b42c9ad` (**20/20**). Farm OS `main` green. PR **#813** head `8b3373a0`: **19/19** `success` | see sections 5.0 to 5.3 |
| G6 Integration | PARTIAL | both read-only adapters exist on unmerged PRs (#14 media, #13 farm); Media's read-only leg was driven 9/9 against the real platform router on loopback (pulse 31), and both conformance manifests are statically `CONFORMANT` since pulse 33. No product has called a **deployed** platform, so the deployed leg is unmeasured |
| G7 Operational acceptance | OPEN | no authorised identity has exercised an integrated workflow |
| G8 Documentation | PARTIAL | contracts + this register; no adapter runbook, no recovery procedure for the platform |
| G9 Human acceptance | OPEN | no owner review recorded |
| G10 Commissioning | OPEN | no deployment or production change requested |

---

## 5. Pulse ledger

Newest first. **Pulses 05–17 are recorded as append-only files under `docs/programme/pulses/`; the
entries below stop at pulse 04 and are kept for provenance.** The index for all of them is §10.

### 5.5 Pulse 17 — Farm OS acceptance suite — 2026-12-27

Record: [`pulses/PULSE-17.md`](pulses/PULSE-17.md). The directive's fifteen Farm OS domains and its
seven provenance rules became executable in `rhema-farm-os` (`tests/acceptance/`, 24 nodes, wired into
both CI workflows, two live negative controls), and this register's §0/§5/§10 currency was repaired
after the Arkadia queue landed. No merge, deployment or acceptance. Each pulse begins by re-verifying the previous one against GitHub; a claim this
document makes is only as good as the evidence cited beside it.

### 5.0 Pulse 04 — platform idempotency (CONTRACT-02 section 7) — 2026-12-26

**PROGRAMME:** Arkadia Ecosystem Integration Programme
**PULSE:** 04
**SANDBOX:** fresh automation session (repos cloned; state re-derived from GitHub, not carried over)
**DELIVERABLE:** Arkadia One (universal foundation hardening)
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `07dda4bb`
**FINAL SHA:** code commit `f0ae0d83`; this register update is the commit after it on `feat/platform-idempotency-01`
**PR:** #813 (draft)

**PULSE-START RE-VERIFICATION.** `git ls-remote` + `gh pr list`: Arkadia `main` `07dda4bb` (#810
register merged last), church-media-os `main` `f53fe438` (**0** open PRs), rhema-farm-os `main`
`aa422a4b` (open: draft #7 and #10, neither in this programme). Nothing in pulse 03b's record was
contradicted.

**BOUNDED MOVE.** Implement idempotency keys for platform mutations — the security/data-integrity
ranked item (section F item 1) and the register's option A — applied uniformly to **every** mutating
`/api/platform/v1` route, or not at all.

**IMPLEMENTATION.** New `solspire/platform_idempotency.py`: a durable `platform_idempotency_keys`
store (unique scope `(subject_ref, operation, idem_key)`) via `persistence.durable`; `begin()`
authoritative insert-or-classify, `complete()` stores status+body after the handler commits,
`abort()` releases on failure; an `@idempotent` decorator that pins the introspected signature so
the OpenAPI surface is unchanged (**387** operations, identical to the pin). Applied to all **13**
mutating routes in `solspire/platform_workspace_router.py`. The header is optional (section 7 says
"accepts"); because the subject is in the key, one tenant cannot replay another's result.
`solspire-postgres-persistence.yml` now runs the suite with a PostgreSQL-parity node.

**TESTS.** `tests/test_platform_idempotency.py` → **12 passed, 1 skipped** (the skip is the PG-parity
node; it runs in `persistence-contract`). Existing platform + OpenAPI: **62 passed**. Architecture +
gate selectors: **285 passed**. Full suite on the branch: **14 failed / 5872 passed / 31 skipped /
2 xfailed / 1 error** — the **15 failing/error nodes are identical on pristine `main` `07dda4bb`**
(10 `test_mission_lifecycle_adapter_contract.py` env-gap nodes, the CE-01 `test_autonomy` collection
error, the F-01 node, and `test_durable_substrate`, `test_github_webhook_surface_inventory`,
`test_canonical_browser_report` re-confirmed failing on a clean `main` worktree). Zero regressions,
attributed by node identity not totals.
Negative controls: reverting only the router wiring reddens **5** idempotency nodes; dropping the
subject from the store scope reddens the subject-scope node.

**CI:** **19/19** check-runs concluded `success` on `8b3373a0`, including `test`, `persistence-contract`
(the idempotency suite under real PostgreSQL), `boundary`, `security-metadata`, `router-composition`,
`posture-currency`, `console-contract` and `native-arkadia-golden-workflow`. G5 is closed for that exact head.

**GATES CLOSED:** **G5** for `8b3373a0` (19/19 checks green on the exact submitted commit); **G2/G3/G4**
evidence refreshed for M4 idempotency (IMPLEMENTED + TESTED).
**GATES OPEN:** G1 (contract ratification), G2 (non-human identity, rate limiting, `SUSPENDED`
endpoint, adapters), G3 (pen-test, machine identity), G6, G7, G8 (adapter runbook), G9, G10.

**AUTHORITY REQUIRED:** merge decision on #813; the standing ratification / entitlement / credential /
Vercel decisions below.

**STATUS: COMPLETE** for the bounded move (implementation, tests, PR, register). The programme is not complete.

### 5.1 Pulse 03b — merge execution under explicit owner authorization — 2026-12-26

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

### 5.2 Pulse 03 — 2026-12-26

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

### 5.3 Pulse 02 — 2026-12-26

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

### 5.4 Pulse 01 re-verification — executed at the start of pulse 02

| Pulse-01 claim | Verified how | Result |
| --- | --- | --- |
| Arkadia `main` = `6bfaa083` | `git ls-remote` | confirmed |
| Register branch `docs/programme-register-01` = `8eefddb6` = PR #810 head | `git ls-remote` + `gh pr view 810` | confirmed |
| Media OS `main` = `a0cc17cc`; PR #11 head = `963ae91e` | `git ls-remote` | confirmed |
| Farm OS `main` = `aa422a4b`; PR #7 head = `ecad5647` | `git ls-remote` | confirmed |
| PR #11 checks: `CI` pass, `validate` pass, `Vercel` fail | `gh pr view 11 --json statusCheckRollup` | confirmed; the Vercel failure is the documented Preview-environment gap, not the PR |
| Product registry absent | repository-wide search for `product_installations` / `PRODUCT_INSTALLED` | confirmed — only the contract's proposed route names existed |
| `/api/platform/v1/me` absent | search for an exact `/me` route | confirmed — only `/me/workspaces` |

Newest first. Each file is that pulse's own record, append-only, and is the authority for its
measurements.

| Pulse | Date | Deliverable | Repository | Record | Disposition |
| --- | --- | --- | --- | --- | --- |
| 08 | 2026-12-27 | Programme (composition) | Arkadia | [`PULSE-08.md`](pulses/PULSE-08.md) | merge-queue reconciliation; companion patch required |
| 07 | 2026-12-27 | Arkadia One | Arkadia | [`PULSE-07.md`](pulses/PULSE-07.md) | PR #818 draft |
| 06 | 2026-12-27 | Farm OS | rhema-farm-os | [`PULSE-06.md`](pulses/PULSE-06.md) | audit plus PR #11 draft |
| 05 | 2026-12-27 | Media OS | church-media-os | [`PULSE-05.md`](pulses/PULSE-05.md) | audit plus PR #12 draft |
| 04 | 2026-12-26 | Arkadia One | Arkadia | [`PULSE-04.md`](pulses/PULSE-04.md) | PR #813 draft |
| 03b | 2026-12-26 | Merge execution (authorised) | Arkadia, Media OS | [`PULSE-03.md`](pulses/PULSE-03.md) | #811, #812, #810 and #11 merged |
| 03 | 2026-12-26 | Arkadia One | Arkadia | [`PULSE-03.md`](pulses/PULSE-03.md) | #812 |
| 02 | 2026-12-26 | Arkadia One | Arkadia | [`PULSE-03.md`](pulses/PULSE-03.md) | #811 |
| 01 | 2026-12-26 | Media OS (pipeline integrity) | church-media-os | [`PULSE-03.md`](pulses/PULSE-03.md) | #11 |

Pulses 01 to 03b were published inline in this register before the split; their records were moved
verbatim into `pulses/PULSE-03.md`, and pulses 04 to 07 into their own files, extracted from the
branch that owned each. No content was rewritten during the split.

---

## 6. Blockers, ranked by directive section F

1. **GOVERNANCE (human authority).** CONTRACT-01 and CONTRACT-02 declare `Implementation authority:
   NONE`, and CONTRACT-02 §15 requires seven approvals: ratification, resolution of the ten
   engineering choices, approval of the v1 route surface, selection of one first slice, a migration
   and rollback plan, tenant-mapping and revocation tests, and explicit authorization of the exact
   scope. Five slices are merged or in review without it. Authorising a *merge* is not ratifying a
   contract and is not G9 acceptance. This gates every acceptance claim for Deliverables 1 to 3 and
   hard-blocks M5, M6 and M7.
2. **SECURITY / DATA INTEGRITY (policy is human authority; partly buildable).** Non-human caller
   identity is deliberately unselected (§4.2) and matters only for unattended jobs. The entitlement
   source (§13 item 3) is the owner's decision, and the catalogue is the entitlement source today.
   Per-operation rate-limit policy is unratified. No pen-test has been run.
3. **COMPOSITION (technical, resolved by pulse 08 pending the human merge).** Four concurrent pulses
   produced four PRs that cannot all merge as they stand: #813 and #818 are green individually and
   turn `main` red together, and all four rewrote the register. Pulse 08 reconciles both problems;
   section 9 records the order.
4. **ENVIRONMENT (human authority).** Media OS Vercel **Preview** deployments fail because the
   Preview environment has no `DATABASE_URL`; it reproduces on `main` without the variable, so it is
   not attributable to a PR. Previews cannot serve as acceptance evidence until it is closed.
5. **MISSING UNIVERSAL CAPABILITY (technical, eligible).** The installation `SUSPENDED` state, and a
   platform-owned project / task / approval projection, do not exist. The first is small and named;
   the second is architectural.
6. **MISSING ACCEPTANCE SUITE (technical, eligible).** No suite measures Arkadia One's fifteen
   required capabilities end to end through the composed application. Completion criterion 1 cannot
   be claimed without it, and it is the artifact G9 review needs.
7. **UNAUDITED PRODUCT SCOPE (narrowed).** Both products are audited as of pulses 05 and 06. What
   remains is that neither audit is an acceptance suite tied to the directive's domain lists, and no
   product-side negative test proves cross-tenant isolation across products.
8. **DOCUMENTATION / OPERATIONS (technical, eligible).** No adapter runbook, no platform recovery
   procedure, no data-retention statement for the platform store.

---

## 7. Next eligible bounded move

> **Superseded by pulse 18 (2026-12-27).** The pulse-09/pulse-10 ordering recorded below was executed
> and is history; the current recommendation is in [`pulses/PULSE-18.md`](pulses/PULSE-18.md) §9: an
> Arkadia-side read-only conformance harness a *product* can run against a *deployed* platform, plus
> the explicit identity-link design record. Retained rather than rewritten, so the decision trail
> stays readable.

Blockers 1, 2 and 5 (entitlement) require the owner. Blocker 3 is closed by this pulse pending the
human merge. Under section F the highest-ranked *eligible* item is a technical Deliverable-1 gap,
and the two candidates do not overlap, so the order matters more than the choice:

- **Pulse 09 — installation `SUSPENDED` lifecycle** (blocker 5, smallest). Add the missing
  installation state to `platform_product_registry.py` with an audited transition, `active`
  resolution that fails closed for a suspended installation, and negative tests: a suspended
  installation must not resolve as usable, must be revivable only by a workspace administrator, and
  must not be conflated with `REVOKED`. This closes the last named M4 capability gap and touches no
  file that the pulse-08 branch contends beyond `solspire/platform_product_registry.py`, which
  #813 and #818 do not touch.
- **Pulse 10 — universal foundation acceptance suite** (blocker 6) once pulse 09 has landed, so the
  suite measures a settled surface rather than one moving under it.

---

## 8. Human approval requirements

- Ratification or rejection of CONTRACT-01 and CONTRACT-02 as governing design (blocker 1). Until
  then every merged slice is `DELIVERED` at most, never `ACCEPTED`.
- Decision on the installation entitlement source (§13 item 3) and on the credential model for
  unattended callers (§4.2) — the latter blocks background jobs only, not M5 or M6.
- Approval of CONTRACT-02 §15 items 4 to 7 in full, including the explicit tenant mapping, which is a
  controlled write.
- Vercel Preview environment configuration (blocker 4), which needs project settings access.
- Every merge (GOV-04 bounded delegation applies only to the designated operator within its
  authorization record), every deployment, every production data access, and any commissioning act
  (G9, G10).

---

## 7. Blockers, ranked by directive section F

Re-ranked by pulse 05. Item 3 is closed (Media OS pipeline) and a *second* pipeline defect found in
this pulse — a ~5% random `validate` failure in church-media-os — is closed on the same branch.
Items 1, 2, 4 and 5 still need a human decision, and item 1's implementation is complete on unmerged
PR #813. Under directive section F the highest-ranked *eligible* move is item 7, which pulse 05 began
for Media OS; the Farm OS half is untouched.

1. **SECURITY / DATA INTEGRITY — narrowed, still open (human authority).** A product can now be
   scoped to a workspace, read back and revoked (PR #811). Still absent: any contract for a
   non-human caller (CONTRACT-02 section 4.2 deliberately selects no credential format), any rate
   limiting. Idempotency keys for mutating requests are **implemented on unmerged PR #813** (pulse
   04), so this item is now blocked on a merge rather than on engineering. Adapters that run without
   a human present cannot be built until the owner selects a machine-identity contract.
2. **GOVERNANCE — open, and now sharper (human authority).** CONTRACT-01 and CONTRACT-02 both
   declare "Implementation authority: NONE / HUMAN REVIEW REQUIRED". Three slices (organisation
   workspaces, product registry, identity introspection) are now in `main`, merged under an explicit
   owner authorisation for *those merges*. Authorising a merge is not ratifying a contract, and it is
   not G9 acceptance: the owner must still ratify the contracts as the governing design or record
   the divergence. Until then M2/M3/M4 are DELIVERED but can never be ACCEPTED. Say it plainly in the
   next report rather than letting "merged" read as "accepted".
3. **BROKEN PIPELINE — CLOSED on evidence.** Media OS `CI` was red on `church-media-os` `main`
   since at least `73948c6e`. #11 merged as `f53fe438`; `main` now runs `CI` **success** and
   validation **success**, while `a0cc17cc` still shows the original failure. A Media OS branch can
   therefore reach G5 again, which removes the reason pulse 03 deferred the Deliverable 2 work.
   Pulse 05 found and repaired a second pipeline defect in the same repository: a ~5% random
   `validate` failure from a base64url tamper test (see §5.5). Closed on PR #12 with a 40-run
   measurement on both sides.
4. **ENVIRONMENT — open (human authority).** Vercel **Preview** deployments fail for Media OS
   because the Preview environment has no `DATABASE_URL`; `next build` refuses to collect page data
   for `/api/auth/demo` (`UnsafeDatabaseError`). Reproduced locally by building without the
   variable; prior commit `ef8c20e8` failed identically, so it is not attributable to PR #11.
   Fixing it needs Vercel project settings access. Previews cannot be used as acceptance evidence
   until it is closed.
5. **ENTITLEMENT SOURCE — open (human authority, new).** The registry's catalogue is the entitlement
   source today: any workspace administrator may install any registered product. CONTRACT-02
   section 13 item 3 reserves that decision. Do not read the slice as an entitlement model.
6. **MISSING INTEGRATION SURFACE — narrowed by pulse 04 (technical, partly eligible).**
   `GET /api/platform/v1/me` (#812) and idempotency keys for **all 13** mutating requests (#813,
   subject+operation+digest, replay/409/409) are IMPLEMENTED + TESTED. Still unbuilt: rate limiting,
   the installation `SUSPENDED` endpoint, and an entitlement source. Idempotency was delivered as a
   single uniform surface — store + binding helper + every mutating route — not a per-endpoint
   decoration, per the design warning that stood in the previous revision.
7. **UNAUDITED PRODUCT SCOPE — open (technical, eligible).** The 13 Media OS domains and the 15 Farm
   OS domains have never been checked against reality in this programme. A merged "premium
   operations" PR is not evidence of domain completeness, and neither product has an acceptance
   suite tied to those domain lists. A pre-audit read of `church-media-os` `main` while choosing
   this pulse's move found Prisma models for Institution, User/Role/Membership, Department, Service,
   ServiceNote, ProductionTask/TaskNote, Equipment/Custody/Maintenance/Incident,
   VolunteerProfile/Skill/TrainingRecord, ServiceAssignment, MediaAsset/MediaVersion, ArchiveRecord
   and ActivityEvent, with `MediaLifecycle` carrying REVIEW/APPROVED and `PublishingStatus`
   carrying SCHEDULED/PUBLISHED/WITHDRAWN. That is *inventory, not evidence*: it strongly suggests
   there is no review/revision record (no reviewer, decision, rationale or revision history), no
   editorial calendar model, no post-production workflow and no finance/costing domain — all of
   which must be measured, not assumed, before an approval domain is claimed.

Errata on earlier checkpoints: pulse 01 found **no** open PRs in Arkadia (earlier checkpoints
counted 49–51) and `main` advanced from `fd0a4fdc` to `6bfaa083` with #803–#809 merged. The
programme state is materially different from the 2026-11/12 checkpoints.

Arkadia open PRs at pulse 08: **#813** (idempotency, draft), **#816** (pulse 05 record, draft),
**#817** (pulse 06 record, draft), **#818** (error contract and rate limit, draft). Media OS **#12**
draft. Farm OS **#11** draft, and **#7** open outside this programme.

## 8. Next eligible bounded move

**Pulse 05.** Pulse 04 delivered the idempotency surface. The highest-ranked *eligible* technical
work now sits in section F item 1 (security) and item 6 (product workflow). In rank order:

- **A. Rate limiting on the platform API** (section F item 1; CONTRACT-02 section 6 lists `429`). No
  contract fixes the algorithm or thresholds, so a bounded move must choose conservative defaults,
  keep limits off health/read paths, test the `429` boundary *and* that unrelated paths are
  unaffected, and document the policy. If a threshold policy is genuinely an owner decision, record
  that and downgrade to a documented proposal — do not silently invent one.
- **B. The installation `SUSPENDED` endpoint** (CONTRACT-02 section 5.4): a first-class suspended
  state distinct from revoked, audited, server-enforced, and automatically covered by the new
  `@idempotent` decorator.
- **C. Media OS domain audit** (section F item 6): read-only domain × evidence table with file
  references, then implement exactly one `ABSENT`/`PARTIAL` domain without touching church-specific
  workflows. Eligible in `church-media-os` (its `main` is green after #11).

The standing rule: **one bounded move per pulse, complete or not landed.** Take the highest-ranked
move whose dependencies are satisfied.

**Blocked, not merely later:** M5 and M6 (the read-only adapters) stay BLOCKED on blocker 2
(ratification) and on the explicit tenant mapping (CONTRACT-02 section 5.5 / section 11 Slice 1),
which the directive reserves to human authority.

| Pair | Textual result |
| --- | --- |
| #818 onto `main` `a64b7a9c` | clean |
| plus #813 | `solspire/platform_workspace_router.py` **auto-merges**; the register conflicts in six regions |
| plus #816 and #817 | register conflicts only; no code path conflicts |

So the code slices are textually independent, and the contention was the register's design
(section 0). Textual independence is not semantic compatibility:

- **Merges granted 2026-12-26** for #812, #811, #810 and #11; executed in pulse 03b. Nothing else was
  authorised: rhema-farm-os #7 is still unmerged, and no deployment or commissioning happened.
- Merge decision on PR **#813** (pulse 04 platform idempotency) — it is a draft; a human must merge it,
  and nothing in it is deployed or commissioned.
- Ratification or rejection of CONTRACT-01 / CONTRACT-02 as governing design (blocker 2).
- Decision on the installation entitlement source (blocker 5) and on the credential model for
  non-human callers (blocker 1).
- Vercel Preview environment configuration (blocker 4) — needs project settings access.
- Approval of the explicit tenant mapping when an adapter pulse reaches it.
- Any deployment, production data access, or commissioning act (G9, G10).

---

## 10. Pulse records after this register's snapshot (append-only pointer)

This register stops at pulse 03b. Later pulses are recorded as append-only files under
`docs/programme/pulses/`, which is the structure PR **#819** introduces; the durable sections above
are reconciled by whichever of #819 or a later pulse merges second, not by hand here.

| Pulse | Record | Where |
| --- | --- | --- |
| 17 | [`pulses/PULSE-17.md`](pulses/PULSE-17.md) | Farm OS acceptance suite; register reconciliation |
| 16 | [`pulses/PULSE-16.md`](pulses/PULSE-16.md) | five Arkadia pull-request gates did not select stacked PRs |
| 15 | [`pulses/PULSE-15.md`](pulses/PULSE-15.md) | Media OS pull-request gate repair |
| 14 | [`pulses/PULSE-14.md`](pulses/PULSE-14.md) | Media OS workspace panel; why M6 is blocked |
| 13 | [`pulses/PULSE-13.md`](pulses/PULSE-13.md) | Media OS read-only Arkadia adapter (M5) |
| 12 | `pulses/PULSE-12.md` (on PR #823, merged as `65403304`) | Media OS editorial calendar |
| 04–11 | `docs/programme/pulses/PULSE-03.md` … `PULSE-11.md` | merged as `cb644565` (#822), `18a450d0`, `266ebf0e` |

This pointer is **current as of pulse 17**. Pulses 01–03b remain inline in §5 above.

Pulse 10 result in one line: the fifteen required deliverable-1 capabilities now have one executable
acceptance suite (`tests/test_arkadia_one_foundation_acceptance.py`, 50 nodes) that states five of
them as measured gaps with live detectors, plus one drift repair (the contract version had twelve
literal sources) and one workflow wiring change. `main` `a64b7a9c` and the pulse-10 branch have an
**identical** failing/error node set (15 nodes, `sha256 b52b1192…`). No gate at programme level was
closed; no merge, deployment, data mutation or acceptance occurred.

### 10.1 Correction and extension, measured by pulse 31 (2026-12-28)

The paragraph above ("this register stops at pulse 03b", #819/#820 "open, unmerged") is **superseded**:
`gh pr list --state merged` shows #811/#812/#810 (2026-12-26), #814/#815 (2026-12-26) and
#813, #816–#823, #824–#827 (2026-12-27, the last being `bbf6e67a` = `main`), and
`docs/programme/pulses/` on `main` carries `PULSE-03.md` … `PULSE-16.md`. Added rows:

| Pulse | Record | Where |
| --- | --- | --- |
| 11–16 | `docs/programme/pulses/PULSE-11.md` … `PULSE-16.md` | on `main` (merged with #822 and later) |
| 17–29 | `docs/programme/pulses/PULSE-17.md` … `PULSE-29.md` | **unmerged** — `prog/pulse-29-queue-composition-01`, PR #840 |
| 30 | `church-media-os` `docs/programme/pulses/PULSE-30.md` | **unmerged** — `prog/pulse-30-mediaos-queue-composition-01`, PR #19 |
| 31 | [`pulses/PULSE-31.md`](pulses/PULSE-31.md) | this branch |

### 10.2 Correction and extension, measured by pulse 32 (2026-12-29)

The pulse-31 rows above are **superseded in status, not in content**: `#840` merged as `90c71471` and
`#841` as `f3c4a438` (both 2026-12-28T22:14Z), so pulses 17–31 are now on `main`. Only the Media and
Farm pulse records remain unmerged, because those queues are still open.

| Pulse | Record | Where |
| --- | --- | --- |
| 17–31 | `docs/programme/pulses/PULSE-17.md` … `PULSE-31.md` | **on `main`** (merged 2026-12-28 via #828–#841) |
| 30 | `church-media-os` `docs/programme/pulses/PULSE-30.md` | **unmerged** — `prog/pulse-30-mediaos-queue-composition-01`, PR #19 |
| 32 | [`pulses/PULSE-32.md`](pulses/PULSE-32.md) | this branch |

Pulse 32 result in one line: the adapter conformance manifest is now derived from the adapter's own
source by `scripts/derive_adapter_manifest.py` (exit 3 with a gap list rather than an invented value),
the Media manifest was regenerated from `9a01f19a` so the oracle reports it `CONFORMANT` instead of
reporting a repaired product as broken, and the Farm manifest keeps its `NON-CONFORMANT` verdict while
recording that it cannot be derived until that product declares its error-envelope path. Full-suite
failing/error node set **identical** to `main` `f3c4a438` (14 nodes, `edc8d6bb…` / `91a195df…`). No
gate at programme level was closed; no merge, deployment, data mutation or acceptance occurred.

### 10.3 Correction and extension, measured by pulse 33 (2026-12-29)

| Pulse | Record | Where |
| --- | --- | --- |
| 17–32 | `docs/programme/pulses/PULSE-17.md` … `PULSE-32.md` | **on `main`** (merged 2026-12-28 via #828–#843) |
| 30 | `church-media-os` `docs/programme/pulses/PULSE-30.md` | **unmerged** — `prog/pulse-30-mediaos-queue-composition-01`, PR #19 |
| 33 | [`pulses/PULSE-33.md`](pulses/PULSE-33.md) | this branch |

Pulse 33 result in one line: the farm adapter declares the CONTRACT-02 §6 envelope paths and reads
them through that declaration, so its manifest is derived from `rhema-farm-os` `01cefe36` rather
than hand-typed; the oracle reports both adapters `CONFORMANT`, and the derivation tool no longer
carries a stale `UNDERIVABLE` block into a successful write (nor lets `--verify` accept one).
Full-suite failing/error node set **identical** to `main` `d9985523` (14 nodes, `edc8d6bb…`). No
gate at programme level was closed; no merge, deployment, data mutation or acceptance occurred.

### 10.4 Correction and extension, measured by pulse 35 (2026-12-29)

| Pulse | Record | Where |
| --- | --- | --- |
| 17–34 | `docs/programme/pulses/PULSE-17.md` … `PULSE-34.md` | **on `main`** (merged via #828–#846) |
| 30 | `church-media-os` `docs/programme/pulses/PULSE-30.md` | **unmerged** — `prog/pulse-30-mediaos-queue-composition-01`, PR #19 |
| 35 | [`pulses/PULSE-35.md`](pulses/PULSE-35.md) | this branch |

### 10.5 Correction and extension, measured by pulse 39 (2026-12-29)

| Pulse | Record | Where |
| --- | --- | --- |
| 17–35 | `docs/programme/pulses/PULSE-17.md` … `PULSE-35.md` | **on `main`** (merged via #828–#848) |
| 36 | `docs/programme/pulses/PULSE-36.md` | **unmerged** — `security/credential-route-authorization-01`, PR #852 |
| 37 | `docs/programme/pulses/PULSE-37.md` | **unmerged** — `prog/pulse-37-mediaos-merge-loss-restoration-01`, PR #853 |
| 38 | `docs/programme/pulses/PULSE-38.md` | **unmerged** — `prog/pulse-38-farmos-build-recovery-01`, PR #854 |
| 39 | [`pulses/PULSE-39.md`](pulses/PULSE-39.md) | **unmerged** — `feat/platform-audit-trail-read-01`, PR #855 |

Pulse 39 result in one line: the platform audit trail was write-only, so it gained a
tenant-scoped OWNER/ADMIN read surface and a hash chain written on the single audit write path
(five distinguishable break reasons, pre-chain rows counted rather than called tampering); the
"Audit trails and provenance" capability moved `PARTIAL` → `PRESENT` with four new evidence nodes,
the OpenAPI auth-boundary inventory was re-adjudicated 390 → 392 (additions only), and CONTRACT-02
gained §5.6 with implementation authority NONE. Three negative controls reddened exactly the nodes
they should. No gate at programme level was closed; no merge, deployment, data mutation or
acceptance occurred.

Pulse 35 result in one line: `solspire-route-composition.yml` executed
`tests/test_platform_workspace_payload_contract.py` and selected it in neither `paths` filter, so
`trigger-coverage` was red on `main` at `d9985523` and a change to that contract was judged nowhere;
the repair is two filter entries, proven by a live negative control on the real workflow and by the
gate's own five suites (**416 passed** and **100 passed, 1 skipped**). No gate at programme level was
closed; no merge, deployment, data mutation or acceptance occurred.

---

## 11. Current authoritative state — measured by pulse 37, 2026-12-29

Sections 0.1–0.5 are left untouched as the pulse-05/31/32/34/35 measurements; this section is the
newer reading and supersedes them where they disagree. It is appended at end-of-file deliberately:
open `#852` (pulse 36) inserts a single section at line 305, so an end-of-file record is textually
disjoint from it and the two can merge in either order.

| Repository | `main` | Open drafts |
| --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `accd44b8` | **2** (#851 register record, #852 pulse-36 F-1 credential authorization) |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **1** (#20, pulse 37 merge-loss restoration) |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **0** |

**Both product queues are empty — and both product `main` branches went red at the merge.**
`church-media-os` #12–#19 merged; `rhema-farm-os` #7, #11, #12, #13 merged. At `df3dd60d` the
`CI` and `Church Media OS validation` checks are **failure**; at `f8e10472` `Rhema Farm OS CI` and
`validate` are **failure**. An empty queue is not a closed milestone.

**Finding — a green head is not the head that merges.** `church-media-os` PR #19's earlier head
`9a01f19a` was green; its final head `2bacf2b3` — a *merge commit* — was red on both checks and was
merged anyway, and the squash `df3dd60d` carries the identical tree (`a62d3aff`). The merge
resolution took the `main` side for 6 of the 7 files it touched, so:
- `prisma/schema.prisma` declares **0** of the 5 objects its own migration
  `20261228090000_distribution_records` creates — the schema and the migration in the same tree
  disagree, and the distribution domain does not typecheck (41 errors);
- the CONTRACT-02 §6 envelope repair that #19 existed to deliver was discarded.

**What pulse 37 established (detail in [`pulses/PULSE-37.md`](pulses/PULSE-37.md)).** The repair is
restoration, not design: each of the seven files is restored to the merge's own discarded parent
blob, and for five of them the branch parent is a strict superset of `main` (+74/−0, +35/−0, +10/−0,
+35/−0, +2/−0). Measured on the branch: `prisma generate` OK, `prisma validate` valid, `tsc --noEmit`
**0 errors** (negative control: revert only the schema to `df3dd60d` → **41 errors**), lint clean,
`vitest tests/unit` **100 passed**, and the repository's own `CI` check — migrations against isolated
PostgreSQL, unit and integration tests, production build — **success** at `c7b34c56`. Evidence:
`docs/programme/evidence/pulse-37/`.

**Farm OS is diagnosed and left for the next pulse** (one bounded move per pulse):
`scripts/arkadia-integration-proof.ts` fails `tsc` at lines 211 and 286 — a `select` shape and
`MappedIdentity` field names that disagree with the types the file imports.

**What has NOT changed:** CONTRACT-01 and CONTRACT-02 remain unratified, so no deliverable can be
`ACCEPTED`; no authorised identity has exercised a product workflow, so G7 is open for all three
deliverables; G6's **deployed** leg is unmeasured for both products; no adapter runbook or platform
recovery procedure exists (G8); Vercel Preview still cannot serve (register blocker 4). F-1 is owned
by open `#852` and was not touched here. A buildable branch is not a capability, a merge is not an
acceptance, and neither product `main` is green until a human merges the repairs.
## 12. Current authoritative state — measured by pulse 46 (2026-12-29)

Sections 0.1–0.5 and section 11 are left untouched as the pulse-05/31/32/34/35/37/39 measurements.
This section supersedes them where they disagree. It is numbered 12 rather than 11 because section 11
already exists (pulse 37, merged as #860 while this pulse was running); introducing a second section
11 would have repeated a defect this register already carries elsewhere, and renumbering another
pulse's section would have rewritten a measurement this pulse did not take.

| Repository | `main` | Open drafts | Measured CI on `main` |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `accd44b8` | **12** (#851–#861) | 14 `success`, 2 `skipped`, 1 `cancelled` (`production-read-only-probe`, repaired on #858) |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **1** (#20) | `Typecheck, lint, tests, build` **failure**, `validate` **failure** |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **1** (#14) | `validate` **failure**, `validate-and-test` **failure** |

**Two corrections to §0.5.** The Arkadia draft queue is **not** empty — it is twelve heads deep
(#851–#861), and #861 is a composition of the other ten whose head `e8494a5d` carries **25/25**
`success`. And both product repositories have moved *and stayed red*: their repairs (#20, #14) are
green on their own heads and **unmerged**, so the pipelines stay broken until a human merges them.
A green repair is not a repaired pipeline.

**What pulse 46 established (detail in [`pulses/PULSE-46.md`](pulses/PULSE-46.md)).** Directive §E
items 4, 5, 8 and completion criterion §I item 5 require "cross-product authorization and isolation
are proven". Nothing measured it: the operational harness drives one product per run and every
platform suite installed one product, so the two-installation configuration had never been built.
It now has. `tests/test_platform_cross_product_isolation.py` (20 nodes) binds CONTRACT-02 §9 on a
workspace with two live installations, and `scripts/platform_integration_proof.py` records a
`platform.cross_product_isolation` scenario on **both** product paths. Measured live: Media OS
**11/11 PASS**, Farm OS **13/13 PASS**, each driving the product's own adapter over HTTP against a
loopback platform with a disposable store.

**The property held; no defect was found and this pulse repaired nothing.** Every independence,
non-grant, refusal, authorization and attribution case passed first time — suspending, resuming,
revoking and reinstalling one product leaves the other's row byte-identical; a refused operation
leaves no partial state; an `Idempotency-Key` reused across products is a `409`, never a replay of
the wrong installation's result. Two behaviours are recorded as **contract questions for the owner**,
not defects and not repaired here: a GUEST may read installation metadata for every product in the
workspace while every mutation is refused, and workspace suspension conceals at the *workspace* level
(`WORKSPACE_NOT_FOUND`), so the installation endpoint alone cannot distinguish "workspace suspended"
from "product never installed".

**What has NOT changed:** CONTRACT-01 and CONTRACT-02 remain unratified, so no deliverable can be
`ACCEPTED`; `P`'s role and `P`'s resource policy are product-owned and are proven nowhere here;
G6's **deployed** leg is unmeasured for both products and Firebase token-signature verification
remains BLOCKED; G7, G8, G9 and G10 are open. No gate was closed. A guard is not a capability, and
a merge is not an acceptance.

## 13. Current authoritative state — measured by pulse 47 (2026-12-29)

Sections 0.1–0.6, 11 and 12 are left untouched as the pulse-05/31/32/34/35/37/39/46 measurements.
This section supersedes them where they disagree.

| Repository | `main` | Open PRs | Measured CI on `main` |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `3716ef77` | **0** at pulse start | 12 `success`, 1 `skipped`, **0** failed, **0** cancelled |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **1** (#20, head `c7b34c56`) | `Typecheck, lint, tests, build` **failure**, `validate` **failure** |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **1** (#14, head `5aafa0ce`) | `validate` **failure**, `validate-and-test` **failure** |

**Two corrections to §12.** The Arkadia draft queue is **empty**: all twelve heads (#851–#861) were
merged by a human on 2026-12-29 between 15:25:43Z and 15:34:17Z, which is what moved `main` to
`3716ef77`. And `main` is **fully green** — the `production-read-only-probe` cancellation §12 recorded
was repaired by #858 and merged, so it no longer appears at all. F-1 and F-1b are therefore **closed
on `main`** (source-level), not merely on branches.

**What pulse 47 established (detail in [`pulses/PULSE-47.md`](pulses/PULSE-47.md)).** Directive D.1
items 12 and 13 were the last two `ABSENT` capabilities of Deliverable 1. Both are now implemented
against the versioned platform API:

- `solspire/platform_task_entity.py` adds the universal **Task** entity (`OPEN` → `IN_PROGRESS` →
  `READY_FOR_REVIEW` → `COMPLETED`, plus `CANCELLED`) and the **Approval** rows that govern it. The
  platform owns identity, lifecycle and the checkpoint; no product domain column exists, and the
  guard asserts the live table's column set so one cannot be added silently.
- **`COMPLETED` is unreachable without a recorded `APPROVED` decision** that was requested for this
  task, was decided by a subject **other than the requester**, and was decided **no earlier than the
  moment the task entered review**. A rejection returns the task to `IN_PROGRESS` and cannot be
  inherited by a later re-request.
- Twelve operations on `/api/platform/v1`, 37 new guard nodes, two foundation journeys, and one gate
  wiring: `solspire-route-composition.yml` both executes and selects the new suite, which no workflow
  did before.

**A pre-existing defect was found and recorded, not repaired.** The capability matrix names
`test_a_documented_recovery_procedure_is_executed` as evidence for the *Error handling, observability
and recovery* row, and **no such function exists anywhere in the repository**. The matrix's honesty
device therefore fails on `main` itself (`1 failed, 70 passed` in a detached worktree at `3716ef77`).
The property exists — pulse 44's runbook and `scripts/platform_recovery_drill.py` are bound by
`tests/test_platform_recovery_drill.py` — but the *reference* points at a name that suite never
carried. It is a separate bounded repair.

**What has NOT changed:** CONTRACT-01 and CONTRACT-02 remain unratified, so no deliverable can be
`ACCEPTED`; the Task/Approval entities are a **contract amendment**, recorded as a divergence, not
ratified; approvals gate task completion **only** (project archive, installation revoke and membership
revoke still require no approval record, and there is no pending-approval inbox); every task mutation
is ADMIN/OWNER, so a MEMBER cannot start their own assigned task; F-2 still caps production strength,
because dev-mode identity is unsigned without a Firebase service account; G6's **deployed** leg is
unmeasured for both products; G7, G8, G9 and G10 are open; six universal entities (`Person`, `Asset`,
`Resource`, `Production`, `Event`, `Deliverable`) still have no contract and there is no shared entity
envelope. A capability is not a delivery, and a merge is not an acceptance.

## 14. Current authoritative state — measured by pulse 87, 2027-01-01

Sections 0.1–0.6, 11, 12 and 13 are left untouched as the pulse-05/31/32/34/35/37/39/46/47
measurements. This section supersedes them where they disagree. It is appended at end-of-file and
uses a number no earlier pulse claimed, so it composes by union with any other pulse that appends.

| Repository | `main` | Open PRs | Measured CI on `main` |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `f604495d` | **0** | **six red gates**: `adapter-conformance`, `security-metadata`, `router-composition`, `persistence-contract`, `register-integrity`, `Deployed revision is the pushed revision` |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **10** (#20–#29) | `main` red; #20 green and unmerged |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **14** (#14–#27) | `main` red; #14 green and unmerged |

**Two corrections to §12 and §13.** The Arkadia draft queue is **empty** — the 39 heads #863–#901
were merged by a human, which is what moved `main` to `f604495d`. And Arkadia `main` is **not
green**: §13's "12 success, 0 failed" is superseded by six failing check-runs at `f604495d`.

**What pulse 87 established (detail in [`pulses/PULSE-87.md`](pulses/PULSE-87.md)).** PR #902 merged
the universal `Production` entity as a **manager with no address**: `solspire/platform_production_entity.py`
(434 lines), `tests/test_platform_production_entity.py` (524 lines, 18 nodes) and eight adjudicated
entries in `tests/fixtures/openapi_auth_boundaries.json` all landed, while the router diff that
merged was `2+/1-` — the import and a newline. The eight `@router` definitions never landed, so every
`POST .../productions` was `404` and 23 nodes were red on `main`. They are now restored, and the
authorization inventory describes the live application again: composed **423**, pinned **423**, with
**0** stale entries and the three Organisation operations the queue merged unadjudicated now
adjudicated from the live schema (additions only: 3 added, 0 changed, 0 removed).

Full-suite failing/error node set: `main` **48** nodes (`8d5d30a7…`) → branch **25** (`acbcf81f…`),
with **zero** nodes only on the branch. The 23 repaired nodes are the 18 Production guard, 3 gate
wiring and 2 boundary nodes.

**What has NOT changed:** CONTRACT-01 and CONTRACT-02 remain unratified, so no deliverable can be
`ACCEPTED`; both product `main`s stay red until a human merges #20 and #14; four of Arkadia's six red
gates are untouched; the **Task and Approval entities publish no `entity_envelope`**, so directive
D.1 item 8 ("universal entity contracts") is measurably absent for two live entities and
`test_arkadia_one_foundation_acceptance.py::test_every_universal_entity_carries_the_shared_envelope`
is red on `main`; G6's deployed leg is unmeasured; G7, G8, G9 and G10 are open. A restored route is
not an accepted capability, and a merge is not an acceptance.

---

## 15. Current authoritative state — measured by pulse 93, 2027-01-01

Sections 0.1–0.6, 11, 12, 13 and 14 are left untouched as earlier pulses' measurements. This
section supersedes them where they disagree. It is appended at end-of-file under a number no
earlier pulse claimed, so it composes by union with any other pulse that appends.

| Repository | `main` | Open PRs | Measured CI on `main` |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `b2ad91ef` | **0** | `security-metadata` and `router-composition` **failure**; others queued at read time |
| `Arkadia-Oversoul-Prism/Arkadia` | PR **#909** head `98cda111` | — | **24/24 check-runs success**, including both gates that were red on `main` |
| `Arkadia-Oversoul-Prism/church-media-os` | not re-measured this pulse | — | untouched |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | not re-measured this pulse | — | untouched |

**Two corrections to §14.** The Arkadia draft queue is **empty** — the heads #903–#907 were merged
by a human, which is what moved `main` to `b2ad91ef`. And pulse 92's bounded move **did not fully
land**: `pulls/908/files` shows `solspire/platform_workspace_router.py` at **1 addition, 0
deletions**, so the eight Deliverable operations the slice describes have never been served.

**What pulse 93 established (detail in [`pulses/PULSE-93.md`](pulses/PULSE-93.md)).** The merged
slice carried the entity module, its 25-node guard, its 10-node wiring guard and its fixture entries
while the router diff was the import line alone — the "manager with no address" class pulse 87
recorded for Production, recurring on the entity that replaced it. Because the fixture *did* land and
its base predated #903, `main` served eight Production operations the fixture no longer pinned while
pinning eight Deliverable operations it did not serve; both counts were 423, so the count literal
matched while the identity did not.

The eight operations are now mounted composed with the Production block (both schemas materialised),
the gate selects **and** executes both Deliverable suites, and the boundary inventory is re-derived
from the composed live schema: **431** operations, 8 added, 0 removed, 0 reclassified. Both count
literals are now `len(pinned)` rather than restated — they had been red on `main` three times
(392 against 399, 411 against 420, 423 against 431) for a reason unrelated to the tree they judged.

Full-suite failing/error node set: `main` **65** nodes (`268cc15b…`) → branch **14**
(`a3a5823b…`), with **zero** nodes only on the branch. The final tree carries **13**: the register
append in §15.1 postdates that run and repairs one more node, re-measured by targeted re-run of the
five files that carried the 14. The 51 repaired nodes are the 24 deliverable-entity nodes,
the wiring node, the boundary node, the foundation-acceptance envelope node and the **24
`test_platform_entity_envelope.py`** nodes, whose producer drives the real router and so 404'd on
every entity while no Deliverable route existed.

**What has NOT changed:** CONTRACT-01 and CONTRACT-02 remain unratified, so no deliverable can be
`ACCEPTED`; `ASSET`, `RESOURCE`, `PERSON` and `EVENT` remain unbound, so directive D.1 item 8 is
still incomplete and §D.3 proof item 6 ("asset and resource discovery") has no entity to discover;
both product `main`s were not re-measured this pulse; G6's deployed leg is unmeasured; G7, G8, G9 and
G10 are open. A restored route is not an accepted capability, and a merge is not an acceptance.

### 15.1 The §13 collision reconciliation is outstanding

Two earlier pulses claimed the same section number, and the reassignments (`13.1` for pulse 48,
`16.1` for pulse 52) are **not present** in this document. This section records that fact rather
than applying the reassignment: the register therefore reports `recorded-outstanding`, not
`applied-and-named`. Reconciling it means renumbering another pulse's section, which would rewrite a
record this pulse did not take; it is left as named, outstanding debt.

## 19. Current authoritative state — measured by pulse 98, 2027-01-01

Sections 0.1–0.6 and 11–15 are left untouched as the pulse-05/31/32/34/35/37/39/46/47/87/93
measurements. This section supersedes them where they disagree. It is appended at end-of-file with a
number no earlier pulse claimed, so it composes by union with any other pulse that appends (§§16–18
remain claimed by open heads; #912 merged without landing a register section).

| Repository | `main` | Open PRs | Measured CI on `main` |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `08898620` | **1** (#914, this pulse) | **green: 4 success / 1 skipped / 0 failure**, including `Deployed revision is the pushed revision` |
| `Arkadia-Oversoul-Prism/church-media-os` | `93acb10f` | **0** | **green** (`validate`, `Typecheck, lint, tests, build`) |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `8c6c6ac` | **1** (#28) | red (`validate`, `validate-and-test`); the repair on #28 is **green** and `MERGEABLE` |

**`main` moved twice during this pulse** (`b2ad91ef` → `8411f664` #909 → `08898620` #912), so the
table above is the live reading and the pulse-start reading is recorded in `pulses/PULSE-98.md` §1.
Arkadia `main` is **green**, and the deployment drift pulses 92 and 97 recorded as `MISMATCH` is
closed — by a human act, not by this pulse.

**Milestone active:** Deliverable 1 (Arkadia One) universal foundation — gate closure, not new
capability. **Last successful pulse:** 97 (PRODUCTION envelope, on #913). **Detail:**
[`pulses/PULSE-98.md`](pulses/PULSE-98.md).

**What pulse 98 established.** `main`'s four red checks are all BLOCKED on human authority (three
repaired on #909, one deployment drift), and Farm OS's red `main` is repaired on green #28 — so §F
rank 3 was free in exactly one place: `tests/architecture`, red on `main` from a single committed
evidence probe (`docs/programme/evidence/pulse-82/legacy-db-probe.py`, Layer 5 importing Layer 2).
That artifact cannot be fixed — it is a record of a measurement, and rewriting it to satisfy a later
gate would destroy the provenance of the measurement — so the **domain** was repaired: ADR-015
governs the import graph, and a probe is not a node in it. `NON_ARCHITECTURAL_PREFIXES` in
`tests/architecture/LAYER_MAP.py` declares two `docs/…/evidence` prefixes (never `docs`), applied by
`_in_architectural_domain` in `test_layer_boundaries.py`, plus four guards that refuse a vacuous, an
over-broad, and an unfalsifiable exemption and an importable package inside one. Architecture suite
**1 failed / 10 passed → 15 passed**; full-suite node set **65 → 64** with `comm -13` empty.

**A second finding, recorded because it is the selector and not the guard.** No architecture gate ran
at `b2ad91ef`: `architecture-budget.yml` is path-filtered to `api/**` and `tests/architecture/**`, and
the pulse-92 merge touched neither, so the gate was red and unexecuted at the same revision. This
branch changes `tests/architecture/**`, so both `architecture-budget.yml` and `provider-routing.yml`
fire and the repair is judged by the gate it repairs.

**Corrected count.** Pulse 97 recorded 13 `success` check-runs at `b2ad91ef`; the live tally is
**12** (`4 failure / 12 success / 2 skipped`). The four engineering reds and two skips are identical.

**What has NOT changed:** `main` remains red on four checks — merging this branch does not make it
green and this pulse does not claim it does; CONTRACT-01 and CONTRACT-02 remain unratified, so nothing
is `ACCEPTED`; no product adapter proof has been executed against the real platform API, so §D.2/§D.3
remain unproven by execution and G6's deployed leg is unmeasured; G7, G8, G9 and G10 are open. A green
architecture suite is not an acceptance, and a merge is not a commissioning.

**A merge is not a landing — the stack's upper three PRs are not on `main`.** #910 (Asset), #911
(Resource) and #913 (PRODUCTION envelope) all report `MERGED`, and **none of their merge commits is an
ancestor of `main`** (`07cbbed1`, `b0398de4`, `b4fb3f00` all `NO`): they were stacked, so each merged
into its parent *branch*, and #909 was squash-merged, so that branch will never reach `main`. The
content is **absent, not lagging** — `platform_asset_entity.py` and `platform_resource_entity.py` do
not exist on `main`, and `BOUND_TYPES` is six of nine. Recorded as the programme's highest-ranked open
engineering item (`docs/programme/evidence/pulse-98/drift-and-orphaned-stack.txt`), which is why the
next move is a re-landing rather than a new capability.

**Dependency relationships.** #914 is independent of everything; Farm OS #28 must merge before Farm OS
`main` can be green; the orphaned stack must be re-landed as **one** composition from `main` (merge
`b4fb3f00`, re-derive `BOUND_TYPES`/producers/`LEGACY_KEYS` and the OpenAPI boundary fixture from the
composed schema) rather than re-applied branch by branch.

**Human approval requirements (all still open).** Merge of #914 and of Farm OS #28 are human-only
under GOV-03/GOV-04; a decision on **re-landing the orphaned stack**, because re-opening or
re-targeting already-merged PRs is a human act; ratification of CONTRACT-01/02; the F-2 dev-mode
authorization decision; **branch protection / required checks for `main`** — `main` is green today by a
human's diligence, not by an enforced gate, and #908 previously merged five red check-runs with
nothing to stop it; any commissioning act.

**Next eligible bounded move.** **Re-land the orphaned stack** (§ "A merge is not a landing"). It
outranks new capability because the programme already records that work as done: recovering a merged
PR whose content never reached `main` is worth more than adding a fourth entity. After that, the **Media
OS read-only adapter proof** for §D.2 items 1–9 against the real platform API (G6's undemonstrated
leg), since Media OS is the only deliverable with a green `main` and no queue contention.

## 33. Current authoritative state — measured by pulse 106, 2027-01-02

Sections 0.1–0.6 and 11–19 are left untouched as the pulse-05/31/32/34/35/37/39/46/47/87/93/98
measurements. This section supersedes them where they disagree. It is appended at end-of-file with
an identifier no branch and no pulse record claims: §§16–18 are carried by open heads, §§20–27 and
§§29–32 are claimed by commit messages or pulse-record composition plans that never landed, and
§33 is unclaimed in the file, in `git log --all -S`, and in every pulse record.

| Field | Measurement |
| --- | --- |
| Programme | `ARK-ECOSYSTEM-001` |
| Repository | `Arkadia-Oversoul-Prism/Arkadia` |
| Branch | `fix/ao-integrity-r01-event-except` (base `main` `c49f6e6dd1e72d6aa4fa59670efc06942353ed4e`) |
| Commit SHA | see the branch head and its PR; base verified equal to the live `git/ref/heads/main` |
| Active milestone | Deliverable 1 (Arkadia One) — gate closure, not new capability |
| Completed milestones | see §2 (unchanged by this pulse) |
| Last successful pulse | 105 (Farm OS integration proof, executed) |
| Database migration status | **none added**; no schema change, no data mutation |

### 33.1 `main` did not import

Measured at `c49f6e6d`, before any change: `python -m py_compile
solspire/platform_workspace_router.py` raised `SyntaxError: expected 'except' or 'finally'
block` at line 1554. **One** syntax error across **956** tracked Python files.

`059d01af` (PR #917) added `record_event` with a `try:` and no `except`; the next route decorator
landed inside the `try`. `git log -S"except WorkspaceError as exc:"` does not list that commit, so
the clause was never written. The commit merged with **12 failing checks**, `boot-syntax` among
them — the guard detected it and nothing required it to pass, because none of the three
repositories has branch protection or a ruleset.

The same handler referenced two names that exist nowhere in the repository: `_events` (caught by
`test_python_global_reference_integrity.py`) and `CreateEventBody` (caught by nothing). Because the
module uses `from __future__ import annotations`, the second was a string, never a runtime name
load; FastAPI could not resolve it and **silently bound the request body as a query parameter
named `body`**. The operation published, compiled, imported, and answered `422
{"field":"query.body"}` for every correct caller. Reproduced on a synthetic router: `body_params
= []`, `query_params = ['body']`.

### 33.2 What this pulse repaired

`solspire/platform_workspace_router.py`, +28 lines: the `except` clause; `CreateEventBody`,
derived from `PlatformEventManager.create`'s own keyword signature with `extra="forbid"`; and the
`_events()` accessor every sibling entity already has. **Zero** route decorators added or removed.

`tests/test_platform_workspace_router.py`, +56 lines: `_degraded_bodies()` reports any route whose
declared `body` parameter was bound as something else, asserted empty on the live router and
asserted non-empty on a synthetic unresolvable annotation. The negative control was also run
against the real file with the model removed: it reddened on exactly `['POST']
/api/platform/v1/organisation-workspaces/{workspace_id}/events`, then the file was restored
byte-identically.

### 33.3 Evidence

| Check | Result |
| --- | --- |
| `import api.main` | **OK**, 64 routes (was `SyntaxError`) |
| boot-syntax + wiring + global-reference | **20 passed** (was 1 failed / 19 passed) |
| `test_platform_workspace_router.py` | 5 passed (was 3) |
| `test_platform_event_entity.py` | 19 passed / 11 failed (was 12 / 18) |
| CP10 mutation boundary judge | PASS |
| full suite, `main` `c49f6e6d` | 121 failed, 6136 passed, 43 skipped, 2 xfailed, 190 errors — **311 nodes**, **35 modules uncollectable** |
| full suite, this branch | 35 failed, 6959 passed, 43 skipped, 2 xfailed, 59 errors — **94 nodes**, **1 module uncollectable** |

**+823 tests execute.** The remaining uncollectable module is `tests/test_autonomy.py`, the CE-01
`weaver.autonomy` module-vs-package collision reserved to the sovereign.

The 78 nodes that appear only on this branch are **not regressions**: they are pre-existing defects
in modules that could not collect on `main`, so their nodes did not exist to be counted —
`test_platform_entity_envelope.py` 38, `test_platform_person_entity.py` 27,
`test_platform_event_entity.py` 11, and one each in the two OpenAPI boundary modules. The honest
statement is "34 modules became measurable again", not "217 nodes were repaired".

### 33.4 Outstanding blockers, ranked (§F)

1. **Security — F-2 dev-mode JWT verification.** Owner-reserved; untouched by this pulse.
2. **Architectural — CONTRACT-01/02 unratified.** Owner authority.
3. **Merge discipline — a 12-red commit reached `main`.** No branch protection and no ruleset on
   any of the three repositories. Not repairable by an agent; recorded, and the reason this pulse
   was needed at all.
4. **Missing universal capabilities — nine adjudicated operations are unserved.** The boundary
   fixture pins 460 operations; the application serves 451. This diff adds zero routes, so the gap
   is pre-existing and was simply unmeasurable while the schema could not be built.
5. **Deployment drift — production is 9 commits behind `main`.** See 33.5.
6. **Product workflows** — claimed by Media #30 and Farm #28/#29.

### 33.5 Deployment boundary (read-only)

`GET https://arkadia-qzu4.onrender.com/api/version` → `source_revision
08898620a964f561410e5e600a8e48ca3dc6fc47`; `/health` → `200`. `08898620` **is** an ancestor of
`main`, which is **9 commits ahead** of it — the `Deployed revision is the pushed revision` check on
`main` is `failure` for that reason.

`08898620` **predates** `059d01af`, so the syntax error never reached production: production has
served a working revision throughout. The consequence is the load-bearing one — **`main` was not
deployable**, and deploying it as it stood would have reproduced the P1-A boot failure. This repair
is a precondition for the next deployment. No deployment was performed, prepared or requested;
G10 remains open and human-only.

### 33.6 Dependency relationships and active PRs

- Arkadia **#924** (draft, AO-INTEGRITY-01 diagnosis — read-only evidence, no fix) and **#926**
  (draft, governed agent-workforce architecture). Neither repairs this defect; #924 named it as
  R-01 and this pulse implements that remediation.
- This pulse's PR is independent of both, and of Media #30 and Farm #28/#29.
- **Farm OS #28 must merge before Farm OS `main` can be green**; #29 composes on top of it.
- The nine unserved operations depend on this repair only in the sense that they could not be
  measured without it; they are otherwise independent.

### 33.7 Acceptance criteria and human approval requirements

Acceptance criteria for this move: `main` imports, the boot-syntax and global-reference guards are
green, the handler's body binds as a body, and the guard for that class reddens on the pre-repair
shape. All four are measured above.

Human approval required: merge of this PR and of #924/#926, Media #30, Farm #28/#29
(GOV-03/GOV-04); **branch protection or required checks for `main`**, because a green guard that
nothing enforces is what produced this pulse; deployment authority for G6's deployed leg and G10;
ratification of CONTRACT-01/02; the F-2 decision.

### 33.8 Next eligible bounded move

**Mount the nine adjudicated-but-unserved operations** — the EVENT read/supersede triple and the
six PERSON operations — and bind `EVENT` and `PERSON` in `BOUND_TYPES`. Both managers
(`platform_event_entity`, `platform_person_entity`) and both adjudicated boundary sets already
exist; only the router routes never landed. That single move turns the 460-operation fixture green,
clears the two OpenAPI nodes, and addresses the 38 envelope and 27 PERSON nodes this pulse made
visible. It is a rank-4 move and is measurable only because of this pulse.

## 34. Current authoritative state — measured by pulse 107, 2027-01-02

Sections 0.1–0.6 and 11–33 are left untouched as earlier measurements. This section supersedes them
where they disagree. It is appended at end-of-file with an identifier no other branch claims.

| Field | Measurement |
| --- | --- |
| Programme | `ARK-ECOSYSTEM-001` |
| Repository | `Arkadia-Oversoul-Prism/Arkadia` |
| Branch | `feat/event-read-surface-01` (base: #928 head `fe0109a1`, itself based on `main` `c49f6e6d`) |
| Active milestone | Deliverable 1 (Arkadia One) — universal foundation, capability closure |
| Last successful pulse | 106 (import integrity, on #928) |
| Database migration status | **none added**; no schema change, no data mutation |

### 34.1 What this pulse measured first: #927 is not a repair, and #928 is

Two open drafts repair `main`'s syntax error. Measured on each tree, not read from either body:

| Property | `main` `c49f6e6d` | #927 `bcd40b6b` | #928 `fe0109a1` |
| --- | --- | --- | --- |
| `py_compile` | **SyntaxError `:1554`** | clean | clean |
| `import api.main` | fails | OK (64 routes) | OK (64 routes) |
| EVENT `body_params` | n/a | **`[]`** | `['body']` |
| EVENT `query_params` | n/a | **`['body']`** | `[]` |
| `_events` defined | no | **no** | yes |
| `CreateEventBody` defined | no | **no** | yes |

#927 restores importability and leaves the route **dead**: its body is bound as a *query* parameter
named `body`, so every correct caller receives `422 {"field": "query.body"}`, and `_events` is a
`NameError` at execution. A route that publishes, compiles, imports and refuses every valid request
is worse than an absent one, because nothing reddens. **#928 is the sound repair; #927 is a strict
subset of it and should be closed as superseded, not merged.**

This matters because #927 has the smaller, more attractive diff (+4/−0 against #928's +28/−0) and
nothing in #927's own evidence could have caught the defect it leaves behind.

### 34.2 What this pulse repaired

`#928`'s repair makes `record_event` execute but leaves the EVENT entity with **one** of the four
operations its own test module requires. `PlatformEventManager` already implemented
`list_for_workspace`, `get` and `supersede`; only the HTTP surface was never mounted, and `EVENT`
was absent from `BOUND_TYPES`.

- `solspire/platform_workspace_router.py`, +71: `SupersedeEventBody` (`extra="forbid"`, so a
  caller cannot supply its own scope, lifecycle or version) and the three missing routes —
  `GET …/events` (filters `project_id`, `production_id`, `deliverable_id`), `GET …/events/{id}`,
  `POST …/events/{id}/supersede`. Every one follows the sibling entity's shape exactly:
  `{"items", "contract_version"}` for the collection, `{"event", "contract_version"}` for the
  record, `except WorkspaceError as exc: _raise(exc)` for the mapping.
- `solspire/platform_entity_envelope.py`, +1/−1: `EVENT` appended to `BOUND_TYPES`.

**No route was removed or renamed and no manager, schema or migration changed.** The entity stays
append-only: the new operation is `POST`, and the existing append-only detector scans every
`/events` path for `PATCH`/`PUT`/`DELETE` and stays silent, so the property is enforced against the
routes this pulse added rather than merely asserted before them.

### 34.3 Evidence

| Check | Before (#928 `fe0109a1`) | After |
| --- | --- | --- |
| `tests/test_platform_event_entity.py` + `test_platform_workspace_router.py` | **11 failed / 24 passed** | **35 passed** |
| `import api.main` | OK, 64 app routes / 83 platform routes | OK, 64 / **86** |
| `BOUND_TYPES` | 9, unbound `('PERSON', 'EVENT')` | **10**, unbound `('PERSON',)` |
| boot-syntax + global-reference + architecture | — | **28 passed** |
| CP10 mutation boundary judge | — | **PASS** |
| platform-wide failing/error node set (`-k platform`) | **81 nodes** | **70 nodes** |

**Attribution is by node identity, not by count.** `comm` between the two sorted node sets returns
**zero** nodes only-on-branch and exactly **eleven** only-on-base — the eleven EVENT nodes. Nothing
this pulse touched reddened anything else.

The pre-existing platform debt is **unchanged and unrepaired**, and the 70 remaining nodes
decompose by file as follows — every one of them red on the base tree before this change:

| File | Nodes | Cause |
| --- | --- | --- |
| `tests/test_platform_entity_envelope.py` | 38 | `PERSON` unbound; two PRODUCTION envelope nodes |
| `tests/test_platform_person_entity.py` | 27 (4 failed / 23 errors) | no `/people` routes are mounted |
| `tests/test_platform_adapter_conformance_ci_wiring.py` | 4 | pre-existing wiring debt |
| `tests/test_autonomy.py` | 1 (collection) | the sovereign-reserved CE-01 module/package collision |

### 34.4 The one node that is still red, and why its message got *smaller*

`tests/test_platform_entity_envelope.py::test_the_unbound_types_and_the_capability_row_agree` is a
one-directional tripwire: it asserts a gap exists while the capability row claims `PRESENT`. It is
red on both trees, but its message moved from

```
('PERSON', 'EVENT') publish no envelope, so the row may not claim PRESENT
```

to

```
('PERSON',) publish no envelope, so the row may not claim PRESENT
```

so `EVENT` is provably bound and `PERSON` is provably the last universal type without a producer.
Recorded as a reduced-scope pre-existing failure — **not** as fixed, and the capability row was
**not** edited to make it pass.

### 34.5 Outstanding blockers, ranked (§F)

1. **Security — F-2 dev-mode JWT verification.** Owner-reserved; untouched.
2. **Architectural — CONTRACT-01/02 unratified.** Owner authority.
3. **Merge discipline — a 12-red commit reached `main`; no protection or ruleset on any of the
   three repositories.** Not repairable by an agent.
4. **Missing universal capability — `PERSON` is the last unbound type**, and the six `/people`
   operations named in §33.8 remain unmounted. This pulse completed the EVENT half of that move.
5. **Deployment drift** — production serves `08898620`, which predates the syntax error, so
   production has stayed healthy while `main` was not deployable.
6. **Product workflows** — Media #30, Farm #28/#29.

### 34.6 Dependency, and why this branch is stacked

The EVENT surface **cannot** be mounted on `main`: the routes belong after `record_event`, which is
where the unclosed `try` is, so the file cannot parse. The dependency on #928 is therefore real
rather than stylistic. This branch is based on #928's head and its PR targets that branch.

**Merge order is load-bearing: #928 first, then retarget this PR to `main` and rebase.** This is a
*declared* stack — the programme's recorded orphaned-stack defect (#910/#911/#913 merged into parent
branches and never reached `main`) came from stacking that was not declared and not retargeted.

### 34.7 Human approval required

Merge of #928 and then this branch; closure of #927 as superseded; #924/#926; Media #30; Farm
#28/#29 — all human-only under GOV-03/GOV-04. **Branch protection or required checks for `main`**,
which is the structural reason this class of commit can land at all. Deployment authority for G6's
deployed leg and G10. Ratification of CONTRACT-01/02. The F-2 decision.

No merge, deployment, data mutation, credential change or acceptance was performed or requested.

### 34.8 Next eligible bounded move

**Mount the six `PERSON` operations and bind `PERSON`** — the other half of §33.8, and now the only
remaining unbound universal type. `platform_person_entity.py` and `tests/test_platform_person_entity.py`
already exist with **27** red nodes (4 failed / 23 errors) waiting on that surface, so the move is
measurable and its acceptance criteria are already written. It clears the last
`unbound_universal_types()` entry and should turn the envelope tripwire in §34.4 green.

### 34.9 The boundary fixture adjudicated these routes before they existed

`tests/fixtures/openapi_auth_boundaries.json` pins **460** operations. The composed application
served **451** on the base tree and serves **454** here, so the gap moved 9 → 6 and the remaining
six are exactly the `people` operations the fixture already adjudicates and no route serves:

```
$ python -m pytest tests/test_openapi_boundary_determinism.py -q
E  AssertionError: the composed application serves 454 operations while the boundary fixture
   pins 460: regenerate the fixture from the live schema and review the diff
1 failed, 3 passed
```

`grep -c people tests/fixtures/openapi_auth_boundaries.json` → **6**. All three operations this
pulse mounted are present in the fixture **verbatim**, including the supersede path:

```
GET  /api/platform/v1/organisation-workspaces/{workspace_id}/events
GET  /api/platform/v1/organisation-workspaces/{workspace_id}/events/{event_id}
POST /api/platform/v1/organisation-workspaces/{workspace_id}/events/{event_id}/supersede
```

So the routes were written to a contract that pre-existed them and the fixture was **not**
regenerated to accommodate the implementation. The three passing nodes in that module are the
per-operation boundary assertions, which now cover the new operations and find their adjudicated
auth boundary intact.

**The fixture must not be regenerated to clear this node.** Regenerating would delete the six
`people` entries and so delete the only record that those operations are owed — the failure is the
contract reporting an incomplete application, which is the correct direction. It is a
reduced-scope pre-existing failure: red at 9 operations on the base tree, red at 6 here.


## 20. Current authoritative state — measured by pulse 108, 2027-01-02

Appended at end-of-file under a number no earlier pulse claimed, so it composes by union with any
other pulse that appends. Sections 0–19 are left untouched: a register that rewrites another
pulse's record destroys the provenance it exists to hold.

| Repository | `main` | Open drafts | Measured CI on `main` |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `c49f6e6d` | **6** (#924, #926, #927, #928, #929, #930) | 2 `success`, 2 `skipped`, **1 `failure`** |
| `Arkadia-Oversoul-Prism/church-media-os` | `93acb10f` | **1** (#30) | 2 `success` |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `8c6c6ac8` | **2** (#28, #29) | 2 `failure`, 1 `success` |

**`main` does not import.** `solspire/platform_workspace_router.py:1554` raises `SyntaxError`
(`record_event`, added by `059d01af` / PR #917, lost its `except` clause). Three drafts repair or
withdraw it — #927 (minimal clause), #928 (clause plus the missing `CreateEventBody` and `_events`),
#929 (revert #917) — and #930 stacks a completed EVENT read surface on #928. The choice between
**completing** and **withdrawing** universal type 11 is a human decision, so no pulse may take it.
No fourth repair branch was opened.

### 20.1 A merge discarded the conformance gate's proof job, and the guard that proves it is unproven

PR #921 (pulse 105) reported that `platform-adapter-conformance.yml` "gains an integration-proof
job". It does not. The branch authored it in `3a32e9a2` (+69 lines) and still had it at
`9fdd8e8c`; the merge of `main` into that branch (`6053113a`) resolved the conflicted file to
`main`'s side and discarded it, so the job exists in **no** tree on `main`, and the squash
`3a44a6ed` was faithful to the 11-file branch it was given.

| Revision | `grep -c integration-proof` |
| --- | --- |
| `3a32e9a2` (authored) | 4 |
| `9fdd8e8c` (branch head pre-merge) | 4 |
| `ba0998c7` (`main`, second parent) | 0 |
| `6053113a` (the merge) | 0 |
| `c49f6e6d` (`main` now) | 0 |

The guard #921 added to prove a proof runs somewhere is red on `main` — 4 failed, 24 passed — and
**three of its four failures are its own negative controls**, raising `KeyError: 'integration-proof'`
because the job they mutate does not exist. The detector is not merely reporting a defect; it is
unproven, because the controls that demonstrate it reacts cannot run. That is the reason this defect
survived: every surface that would normally report it was itself disabled by it.

The same merge also discarded pulse 105's register section (`## 16. Current authoritative state —
measured by pulse 105`). It is readable at
`git show 9fdd8e8c:docs/programme/ARK-ECOSYSTEM-001-REGISTER.md` and is **recorded here as lost, not
re-created**: its currency is pulse 105's to state, and re-stamping it would assert measurements this
pulse did not take.

**Repaired** on `fix/platform-conformance-proof-job-restore-01` (`bf278e60`): +69 / −0, one file,
the discarded hunk restored byte-for-byte from `9fdd8e8c`. Not a whole-blob restore — `main` advanced
past that revision by #917's EVENT path filters and guard step, which the repair keeps. The guard
goes 4 failed / 24 passed → **28 passed**; the six-file selection goes 35 → 31 nodes with **zero**
introduced, attributed by node identity. Composed with #929 in a detached worktree: one conflicted
path, adjacency only, resolved to both intents, **108 passed / 1 skipped**. Evidence:
`docs/programme/evidence/pulse-108/`, record `pulses/PULSE-108.md`.

**Not claimed at the time of the repair.** The job's execution inside a GitHub runner was
unproven, and G5 was open because `main`'s `test` and `boot-syntax` are red on #917's defect. That
gap is now closed by measurement — §20.6.

### 20.2 Dependency relationships

#927, #928, #929 and #930 are mutually exclusive in pairs (#928 and #930 are a stack; #929
withdraws the same commit #928 completes). This pulse is independent of all four and composes with
#929. Media OS #30 and Farm OS #28 → #29 are independent of Arkadia and wait only on a human merge.

### 20.3 Blockers, ranked by directive §F

1. **Security** — credential-write authorization and F-2 dev-mode JWT verification. Repaired in
   code by a previous pulse and **unverifiable** while `main` cannot import. Owner-reserved. BLOCKED.
2. **Architectural** — CONTRACT-01 / CONTRACT-02 ratification. Owner authority. BLOCKED.
3. **Broken pipeline** — `main` does not import. Claimed by #927/#928/#929; human merge. BLOCKED.
4. **Nothing on `main` is required to be green.** No branch protection and no ruleset in any of the
   three repositories, which is how #917 merged with 12–13 red checks. Repository settings, human.
5. **The conformance gate's product pins are static.** Nothing re-derives them when a product `main`
   advances, so the gate can prove a revision nobody names any more. Recorded, not repaired.
6. **Neither product's §E read-only leg has ever run under a gate.** Both have passed — see §20.6 —
   but until this pulse no workflow executed either, so nothing would have reported if one stopped.
   What was missing was an executor, not a measurement.

### 20.4 Next eligible bounded move

**Make the conformance gate's product pins answer to the products' default branches — re-derive
them, or fail the gate when a pin no longer names one.** It is the same defect the `--verify` step
closes one layer down, it is measurable without a human merge, and until it exists a stale pin
silently converts "the integration is proven" into "it was proven at some revision".

### 20.5 Human approval requirements

Merge of #927/#928/#929/#930 and of this pulse's PR; the complete-vs-withdraw decision for the EVENT
entity; branch protection and required checks in all three repositories; CONTRACT-01/02 ratification;
the F-2 authorization decision; every commissioning act. **No deliverable may move to `ACCEPTED`,
and no merge is a commissioning.**

### 20.6 The gate has now executed the proof, and the proof passes on a tree that imports

Run **`53234235343`** on head `94426a0c` is the first execution of the operational proof in this
repository. Both matrix entries behave identically: **8 of 9 steps succeed**, including the manifest
`--verify` that pulse 105 added, and the single failure is `SyntaxError: expected 'except' or
'finally' block` — the platform router cannot be imported, so the proof cannot start a platform.
`adapter-conformance` in the same run is red on the same line. Both are pre-existing on `main` and
attributable to `059d01af`.

A red job is not evidence that the job is sound, so the claim was measured rather than inferred. In
a detached worktree at this branch's head with **#929's** import repair merged, each product checked
out at the exact revision the job pins, `node` 24 / `npx` 12:

| product | summary | verdict |
| --- | --- | --- |
| `church-media-os` `93acb10f` | 12 passed, 0 failed, 0 unproven | **PASS** |
| `rhema-farm-os` `8c6c6ac8` | 14 passed, 0 failed, 0 unproven | **PASS** |

The restored job is therefore not a permanently-red gate: it fails today for exactly one reason, and
on a tree where that reason is repaired both products pass the proof the job exists to run. Both
reports carry their own `not_claimed` list — Firebase token signature verification needs a project
credential, each product's entry point declares a stand-in for its own data resolution, and neither
is a deployed environment, production data or an acceptance.

**This is an executor claim, not a new capability claim.** Both products had already *passed* — Farm
14/14 in pulse 105, Media 12/12 as pulse 105's control. What did not exist was a gate that would
report if either stopped. G5 stays open (the job's one red step belongs to #917), G6's deployed leg
stays unmeasured, and no deliverable moves to `ACCEPTED`.
## 35. Current authoritative state — measured by pulse 109, 2027-01-02

Sections 0.1–0.6, 11–15, 19, 33 and 34 are left untouched as the
pulse-05/31/32/34/35/37/39/46/47/87/93/98/106/107 measurements. This section supersedes them
where they disagree. It is appended at end-of-file with a number no earlier pulse claimed.

| Repository | `main` | Open PRs | This branch measures |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `c49f6e6d` — **does not import** | 7 | base `86694c17` (#930) → branch |
| `Arkadia-Oversoul-Prism/church-media-os` | not re-measured this pulse | — | untouched |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | not re-measured this pulse | — | untouched |

**Milestone active:** Deliverable 1 (Arkadia One) universal foundation — capability completion,
not gate closure. **Last successful pulse:** 108 (#931, CI job restore). **Detail:**
[`pulses/PULSE-109.md`](pulses/PULSE-109.md).

**What pulse 109 established.** The rank-3 blocker (`main` does not import) is real — verified
independently, **1** syntax error across **956** tracked Python files — and is **already
claimed**: #927 restores the missing `except` only, #928 restores the `except`, the undefined
`CreateEventBody` and the undefined `_events()` accessor, so #928 is the complete repair and no
fourth repair branch was authored. The rank-4 blocker was therefore the eligible move, and §34
had already named its unclaimed half: **mount the six `PERSON` operations and bind `PERSON`**.

The manager (`PlatformPersonManager`, six operations) and the adjudication
(`tests/fixtures/openapi_auth_boundaries.json`, six `/people` operations) both existed. Nothing
served them. Measured on the composed OpenAPI schema: **454** operations served against **460**
pinned, and the six missing were exactly the six `PERSON` operations. After the mount: **460 /
460**, missing **0**. `BOUND_TYPES` is **11 of 11**, and the universal-entity equivalence is
measured in both directions for the first time — see below.

The conformance fixture had to be repaired to make that claim provable at all.
`tests/test_platform_entity_envelope.py` referenced `lab.asset`, `lab.resource` and
`lab.production`, none of which were defined, and #930 bound `EVENT` with no producer in the
fixture. So `test_the_declared_bound_types_are_exactly_the_ones_a_producer_emits` could not
build, and the "eleven types bound" claim was unprovable for **every** type on the tree — not
only for `PERSON`. Four producers were added and both directions of the equivalence given a
control. **The adjudicated fixture was not regenerated** (§34 forbade it, and mounting the
routes is the compliant resolution: the contract is satisfied rather than rewritten).

Full platform-wide failing/error node set: base `86694c17` **70** nodes (`43259a2c…`) → branch
**5** nodes (`6cf86a7f…`), with **zero** nodes only on the branch. The 65 repaired nodes are 38
in `test_platform_entity_envelope.py` (the fixture that could not build) and 27 in
`test_platform_person_entity.py` (every one a 404). The 5 remaining are not this pulse's: four
are `test_platform_adapter_conformance_ci_wiring.py` (the job #931 restores) and one is the
sovereign-reserved CE-01 `weaver.autonomy` collection error.

Both controls were run on the **live** tree, not on a copy: unbinding `PERSON` reddens 3 nodes;
unmounting the six routes reddens 6 and errors 23, including the route-table guard
`test_the_composed_route_table_serves_the_six_person_operations` that already existed and was
red. Architecture **15 passed**, CP10 boundary judge **PASS**.

**Dependency relationships.** This branch is **stacked** on #930, which is stacked on #928, and
that is a deliberate, documented reason: the routes append to the file both repair PRs own and
cannot be measured on `main`, which does not import. The cost is the hazard pulse 98 recorded —
a stack does not reach `main` on its own. Merge order is **#928 → #930 → this branch**, human-only
under GOV-03/GOV-04. Media #30 and Farm #28/#29 are independent of it.

**Human approval requirements (all still open).** Merge of #928, #930 and this branch; merge of
#924/#926, Media #30, Farm #28/#29; **branch protection or required checks on `main`** — #917
merged with 12–13 red checks because no ruleset required them; ratification of CONTRACT-01/02;
the F-2 dev-mode authorization decision; deployment authority for G6's deployed leg and G10.
Production is 9 commits behind `main` and predates the syntax error, so it has never served a
broken revision — deploying current `main` would.

**Gates closed by this pulse:** none of G1–G10 in full. Directive D.1 item 8
(`Universal entity contracts`) is now **implemented and tested** — 11 of 11 bound, produced and
equivalence-measured — which is `TESTED`, not `ACCEPTED`.

**Next eligible bounded move.** The **Media OS read-only adapter proof** for §D.2 items 1–9
against the real platform API (G6's undemonstrated leg). `PERSON` was the surface the identity-
mapping proof item needed; Media OS is the only deliverable with a green `main` and no queue
contention. A restored or newly mounted route is not an accepted capability, and a merge is not
an acceptance.

**Follow-on found by CI on the same diff (commit `2277c497`).** CI selected the composed-route
gate for this diff and it failed — not on the routes. The failing node was
`tests/test_arkadia_one_foundation_acceptance.py::test_every_universal_entity_carries_the_shared_envelope`,
which is the node the `Universal entity contracts` capability row **cites as its evidence**, and
it asserts `observed & UNIVERSAL_TYPES == BOUND_TYPES` against a hand-written dict of eleven
payloads that listed neither `EVENT` (bound by #930) nor `PERSON`. The row therefore claimed
`PRESENT` while the node certifying it was red — since #930, not since this pulse. The dict now
builds all thirteen payloads through the real router (that module: **134 passed**, was 133 / 1
failed). The `-k platform` selection in §4 of PULSE-109 does **not** select that module, so a
local selection comparison is a subset and cannot be substituted for the full suite.

---


## 36. Current authoritative state — measured by pulse 110, 2027-01-02

Sections 0.1–0.6 and 11–20, 33–35 are left untouched as the pulse-05/31/32/34/35/37/39/46/47/87/93/98/106/107/108/109 measurements. This section supersedes them where they disagree. It is appended at end-of-file with an identifier no branch, no pulse record and no commit message claims.

| Field | Measurement |
| --- | --- |
| Programme | `ARK-ECOSYSTEM-001` |
| Repository | `Arkadia-Oversoul-Prism/Arkadia` |
| `main` | `c49f6e6dd1e72d6aa4fa59670efc06942353ed4e` — **does not import** |
| Open PRs | **8** (#924, #926, #927, #928, #929, #930, #931, #932) |
| Active milestone | Deliverable 1 (Arkadia One) — restoring an importable, gate-passing `main` |
| Last successful pulse | 109 (PERSON bound; stack head) |
| Database migration status | **none added**; no schema change, no data mutation |

### 36.1 `main` does not import, and the guard that catches it is not required

`solspire/platform_workspace_router.py:1554` raises `SyntaxError: expected 'except' or 'finally'
block`. `record_event` (added by `059d01af`, PR #917) lost the `except WorkspaceError as exc:
_raise(exc)` clause every sibling handler carries, so the next route decorator sits inside the `try`.

A compile sweep over **all 956** tracked Python files reports **exactly one** broken file. The
defect is singular.

`tests/test_boot_syntax_boundary.py` detects it precisely (`1 failed, 4 passed`, naming the file and
line). **The guard is sound and wired; what is absent is a requirement.** #917 merged with 12–13 red
checks because none of the three repositories carries branch protection or a ruleset. This is R-03 and
it is a repository-settings act, human-only. Until it is done, this class will reproduce.

### 36.2 The repair queue is deadlocked under a green-CI rule

Three PRs compete for the one defect: #927 (restores the `except` only — a strict subset), #928
(restores the `except` **and** the `CreateEventBody`/`_events()` names `main` references but never
defines, plus a body-binding guard), #929 (reverts #917, withdrawing `EVENT`). Measured on #928's
head `fe0109a1`: module compiles, router serves **83** routes, and `record_event`'s `body` binds to
`body_params` — where #927's shape leaves the annotation a string that FastAPI binds as a **query
parameter**, answering `422` for every correct caller.

The queue cannot drain one PR at a time:

| PR alone | Required check | Why it fails alone |
| --- | --- | --- |
| #928 | `adapter-conformance` | needs the `integration-proof` job **#931** restores |
| #931 | `integration-proof` | needs **#928**'s router fix to import |

Neither can be green alone, so under G5 neither can merge. #928 is additionally red on
`security-metadata` (serves 451 operations against a 460 pin — the nine PERSON/EVENT operations the
stack adds) and on `router-composition` (the `Lab` fixture lacked `asset`/`resource`/`production`,
repaired by #932).

**The landable unit is the composition** `#928 → #930 → #932` plus `#931`. The two independent sides
conflict on **one** path, this register, because both append at end-of-file. The sides are distinct,
non-colliding pulse records (§33/§34/§35 and §20), so the resolution is a **union**, followed by a
reorder into pulse order (106, 107, 108, 109) that the guard's chronological property requires.
Content is preserved byte-for-byte; reordering is not rewriting.

### 36.3 Measured verification

| Tree | Measurement |
| --- | --- |
| `main` `c49f6e6d` | does not import; 1 of 956 tracked `.py` files fails to compile |
| #928 `fe0109a1` | imports; 83 routes; envelope suite 3 failed / 15 passed / **35 errors** |
| stack `a20ff8e3` | envelope **59 passed**; EVENT+PERSON+router **62 passed** |
| stack full suite | 27 failed / 7027 passed / 56 skipped / 2 xfailed / **1 error** — 28 nodes |
| composed (`+ #931`), ten gate files | **206 passed** |
| composed, register guards | **34 passed**, 0 conflict markers, chronological |
| composed, `test_openapi_boundary_determinism.py` | **4 passed** — the 451/460 pin resolved by #932 |

The four `test_platform_adapter_conformance_ci_wiring.py` nodes that leave the failing set on
composition are exactly #931's contribution; no node is added.

### 36.4 Dependency relationships

`#928 → #930 → #932` is a stack: the routes append to a file both repair PRs own and cannot be
measured on `main`, which does not import. `#931` is independent in content but **mutually dependent
in CI** with #928 (§36.2). #924 (diagnostic) and #926 (architecture doc) are independent. Media #30
and Farm #28/#29 are independent of all of it.

### 36.5 Human approval requirements (all still open)

Merge of the composed branch (or the stack in order); disposition of #927 and #929; **branch
protection or required checks on `main`** — R-03, the reason #917 landed; ratification of
CONTRACT-01/02; the F-2 dev-mode authorization decision; Media #30 and Farm #28/#29 merges; deployment
authority for G6's deployed leg and G10; any commissioning act.

### 36.6 Next eligible bounded move

After the composition lands, re-derive this register and the capability table from the **merged**
tree rather than from a branch, then take the **Media OS read-only adapter proof** (§D.2 items 1–9)
with the restored `integration-proof` job actually executing in CI — the §E integration for
Deliverable 2 whose only evidence to date is a single local run recorded by pulse 105.

## 41. Current authoritative state — measured by pulse 117, 2027-01-02

Sections 0–40 are left untouched as their pulses' measurements. This section supersedes them
where they disagree and is appended at end-of-file under a number no open head claims (§37–§40
belong to pulses 113–116).

| Repository | `main` | Open PRs | Measured `main` CI |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `c49f6e6d` | **14** (#924, #926–#939) | **red** — the application cannot boot |
| `Arkadia-Oversoul-Prism/church-media-os` | `93acb10f` | **3** (#30–#32) | green |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `8c6c6ac` | **3** (#28–#30) | red; every repair head green |

**Milestone active:** Deliverable 1 (Arkadia One) — landing, not new capability.
**Last successful pulse:** 116. **Detail:** [`pulses/PULSE-117.md`](pulses/PULSE-117.md).

**The programme is merge-blocked, and that is a measured condition, not an impression.**
This pulse checked every ranked item of §F against execution rather than prose: all **11**
universal types are bound on the composed landing; the platform serves **460** operations over
**392** OpenAPI paths (73 under `/api/platform/v1`); the six platform suites pass **261/261**;
and no directive domain in either product is unclaimed — Media's remaining domains sit in #30,
Farm's in #29. What remains is human merge execution, so §F rank 5 was taken where it was
genuinely free.

**What pulse 117 established.** The operational integration proof — the executable leg of §E /
G6 — never spoke to the application. It built `FastAPI(); include_router(platform_router)`, so
it could not see the composition root, the lifespan or any of the ~20 other mounted routers.
Measured with a boot defect injected **outside** that router (`api/key_routes.py`): stub mode
**14/14 PASS, exit 0**; application mode **exit 2 UNPROVEN**. A full pass on a revision whose
application cannot start. The harness now takes `--platform-app MODULE:ATTRIBUTE`, fails closed
when it cannot serve it, names the surface and operation count in its report, and the
`integration-proof` gate passes `api.main:app`. Farm then proves **14/14** and Media **12/12**
against the real boot surface (460 operations).

**A correction to the §19/§33-era framing.** "The platform router" and "the application" are
different surfaces, and only the second is what a deployment serves. A proof that names neither
cannot be audited; every future run states which one answered it.

**A second finding, recorded not repaired.** `059d01af` (#917) was merged with **12** failing
check-runs, `boot-syntax` among them, and the canonical runtime has been pinned to `08898620`
— the last revision that boots — ever since. The gate fired and the merge ignored it: the
defect is the absence of branch protection (§F rank 2, owner authority), not a missing guard.
Until small groups land, the same class can recur.
