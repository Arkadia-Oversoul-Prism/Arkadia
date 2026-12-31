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

## 0.2.1 The queue does not compose by append

**Established by pulse 69 (2026-12-31); heading normalized by pulse 70.** The superseded literal is kept here so this section stays reconstructable: `## 0.2.1 The queue does not compose by append — measured by pulse 69, 2026-12-31`. Pulse 64's `tests/test_programme_register_structure.py` judges every `##` heading whose title matches `measured by pulse <n>` as a *current authoritative state* section and requires those to be chronological. This section is a mechanism finding placed at a deliberately mid-file anchor, so under that predicate it read as a pulse-69 state section sitting above pulse 32 and the guard failed **only in composition** — neither #880 alone (no such section) nor #885 alone (no such guard) could observe it. The attribution moved into this line; the measurement is unchanged.

**This section is inserted at a mid-file anchor on purpose.** Every pulse since 47 has recorded its
authoritative state by appending a block at end-of-file, so those twenty-two blocks are mutually
exclusive insertions at one position: git reports every pair as a conflict even though each branch is
individually mergeable. That is measured, not argued (below), and it is why this entry is not an
append. A register that can only receive one pulse at a time is not durable programme memory.

Two head shapes exist in the queue opened after pulse 46, both re-read from GitHub at pulse start:
`#863 -> #866` is a four-head stack, and `#867`–`#884` are eighteen independent heads off `main`.

| Measurement (pulse 69, base `main` `3716ef77`) | Result |
| --- | --- |
| sequential merge of all 22 heads, no help | **18 of 22 conflict**, every one of them on this file, 17 of them on *nothing but* this file |
| the same 22, letting the composition oracle union pure end-of-file appends | **21 compose**; only `#884` remains unresolved, on two test files as well as this one |
| the three gates that are red on `main` (`security-metadata` ×2, `router-composition`) run on that composed tree | **95 passed** |
| full suite, composed tree | **16 failed / 6666 passed / 1 error** vs `main`'s **14 failed / 6451 passed / 1 error** |
| node identity | **+3 repaired** (the gates `main` is red on), **−5 introduced**, all in `tests/test_programme_register_structure.py` |
| ordering | the stack must merge first and in its own order; the eighteen siblings union in any order |

Three findings the composition produced that no individual pull request could observe:

1. **The queue does not compose green as it stands.** `#880` (pulse 64) adds
   `tests/test_programme_register_structure.py` *and* a 1,186-line append that reproduces pulses
   47–63's blocks; on `main` + `#880` alone the guard passes (**12 passed**), and composed with
   `#863`–`#883` it fails on **5 nodes** because each block then exists twice. A branch cannot observe
   a defect whose effect is a function of its siblings.
2. **`#884` is stale, not merely conflicting.** It re-pins the composed-operation inventory at `399`
   and restores a recovery assertion; the composed queue already pins **415** operations and already
   defines `test_a_documented_recovery_procedure_is_executed`, because later pulses added platform
   operations. Merging it would move the pin backwards.
3. **`main`'s red gates are repaired by the queue itself**, before `#884` exists. The queue is not a
   repair for `#884`; `#884` is a duplicate of a repair already in the queue.

The harness is `scripts/programme_queue_composition.py` (guards:
`tests/test_programme_queue_composition.py`, 14 nodes) and the decision record is
[`QUEUE-COMPOSITION-01.md`](QUEUE-COMPOSITION-01.md). It is read-only: it composes in a throw-away
detached worktree and never pushes. It resolves a conflict only when the incoming side is the merge
base plus a tail — a mid-file edit, a deletion, or a path outside the allowlist fails closed.

Measured here; **no merge, no deployment, no data mutation, no acceptance.** Which line supersedes
which remains the owner's decision, and the merge itself remains human-only (GOV-03/GOV-04).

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

## 13.1. Current authoritative state — measured by pulse 48 (2026-12-29)

Sections 0.1–0.6, 11 and 12 are left untouched as the pulse-05/31/32/34/35/37/46 measurements.
This section supersedes them where they disagree. It is appended at end-of-file, which is the
convention the later sections already follow.

| Repository | `main` | Open drafts | Note |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `3716ef77` | **2** (#863 pulse 47, and this pulse's branch) | `main` green |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **1** (#20, `c7b34c56`) | `main` red; repair green, unmerged |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **1** (#14, `5aafa0ce`) | `main` red; repair green, unmerged |

**This pulse's branch is stacked on #863, and that is a deliberate composition decision, not an
accident.** Pulse 47 rewrote the `Universal entity contracts` capability row and the
`_platform_sources()` tuple in `tests/test_arkadia_one_foundation_acceptance.py` — the two exact
places pulse 48 has to edit — and appended its own register section at end-of-file. Branching from
`main` would have produced three conflicted files whose resolution depends on merge order. Branching
from #863's head `4f9a4ebe` composes without conflict. **Merge order: #863 first, then this branch.**
If #863 is squash-merged, rebase this branch onto `main` before merging it: the content is a
superset, so the rebase is mechanical, but the ancestry will not contain #863's commits.

**What pulse 48 established (detail in [`pulses/PULSE-48.md`](pulses/PULSE-48.md)).** Directive D.1
item 8 (`Universal entity contracts`) named a gap that had been described in prose for four pulses:
six platform entities each published their own shape, the type discriminator was `entity_type` on
three of them, `workspace_type` on one and absent on two, and the state field was `lifecycle`,
`state` or `status` depending on which entity a consumer held. `solspire/platform_entity_envelope.py`
now publishes one versioned `entity_envelope` on every one of them - workspace (organisation and
personal), membership, installation, project, task, approval - **without renaming a single published
key**, so no adapter changes. Measured: `tests/test_platform_entity_envelope.py` **36 passed**,
foundation acceptance **85 passed** (84 + 1 new evidence node), the gate's whole step set
**182 passed**, the wider platform cluster **122 passed / 2 skipped**, and five live negative
controls that each redden the nodes they are supposed to redden and are restored byte-identically.

**The row stays `PARTIAL`, and the register says why.** Seven of the directive's entities still have
no universal contract: Organisation (modelled today as a workspace of class `ORGANISATION`, so it
carries the `WORKSPACE` envelope and no distinct entity), Person, Asset, Resource, Production, Event
and Deliverable. Its gap detector was rewritten to observe that remainder from the contract module
rather than from prose, and a planted `BOUND_TYPES = UNIVERSAL_TYPES` reddens
`test_declared_gaps_are_still_real[Universal entity contracts]` - so the row cannot keep claiming a
gap that has closed.

**Two properties the envelope is designed to state rather than hide.** An entity with no revision
counter (an approval, the personal workspace) publishes `revision: null` with
`revision_tracked: false` instead of a claimed revision of 1. An entity that deliberately does not
project its actor (a product installation does not tell ordinary members who installed it) publishes
`provenance.visibility: "WITHHELD"` with `created_by: null`, and the contract **rejects** the
combination of `WITHHELD` and an actor - withholding is a rule, not a convention.

**What has NOT changed:** CONTRACT-01 and CONTRACT-02 remain unratified, so no deliverable can be
`ACCEPTED`; the Task/Approval entities are still a contract amendment awaiting owner approval; G6's
deployed leg is unmeasured for both products and Firebase token-signature verification remains
BLOCKED; G7, G8, G9 and G10 are open; both product `main` branches stay red until a human merges
#20 and #14. **No gate was closed.** A shared envelope is not an accepted contract, and a green
branch is not a merge.

## 14. Current authoritative state — measured by pulse 49 (2026-12-30)

Sections 0.1–0.6, 11, 12 and both 13s are left untouched as the pulse-05/31/32/34/35/37/39/46/47/48
measurements. This section supersedes them where they disagree. It is appended at end-of-file,
which is the convention the later sections already follow.

| Repository | `main` | Open drafts | Note |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `3716ef77` | **3** (#863 pulse 47, #864 pulse 48, and this pulse's branch) | `main` green |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **1** (#20) | `main` red; repair green, unmerged |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **1** (#14) | `main` red; repair green, unmerged |

**The stack is now three deep and the merge order is load-bearing:** #863 → #864 → this branch. Both
earlier heads are `mergeable` and still drafts; none has been merged, and no agent may merge one.

**What pulse 49 established (detail in [`pulses/PULSE-49.md`](pulses/PULSE-49.md)).** Directive D.1
item 8 named seven universal entities with no contract. The first of them is now published:

- `solspire/platform_organisation_entity.py` emits an `ORGANISATION` envelope as a **projection over
  the workspace row an organisation already is** (CONTRACT-02 §5.2), not as a second store. It
  refuses a payload whose class is not `ORGANISATION`, so a personal workspace cannot be relabelled.
- Three operations on `/api/platform/v1`: `GET /organisations`, `GET /organisations/{id}`,
  `PATCH /organisations/{id}`. The rename **delegates** to the audited `update_display_name`, so it
  inherits the ADMIN/OWNER rule, the `If-Match` concurrency check and the `WORKSPACE_UPDATED` audit
  event instead of re-implementing them.
- Measured: organisation oracle **14 passed**, envelope **38** (36 at base), wiring guard **10** (9),
  foundation acceptance **88** (85), platform cluster **413 passed / 3 skipped / 1 pre-existing
  collection error**, wiring corpus **332**, architecture **11/11**, CP10 **PASS**. Three live
  negative controls each redden the node they should and restore byte-identically.

**The row stays `PARTIAL`, and the register says why.** Six of the directive's entities still have
no universal contract: `Person`, `Asset`, `Resource`, `Production`, `Event` and `Deliverable`.
`unbound_universal_types()` now returns exactly those six, and the row's gap detector reads it from
the contract module rather than from prose.

**One control changed the deliverable rather than confirming it.** The first draft asserted the
envelope's revision on a freshly created workspace, whose version is `1` — so a producer hardcoding
`1` passed. Hardcoding the revision (control C2) exposed it; the test now renames first, which makes
the row's version disagree with any constant. An assertion that cannot fail is not evidence, and
this one could not.

**What has NOT changed:** CONTRACT-01 and CONTRACT-02 remain unratified, so no deliverable can be
`ACCEPTED`; the Task/Approval entities and this Organisation entity are **contract amendments
awaiting owner approval**; every organisation mutation remains ADMIN/OWNER (a MEMBER cannot rename);
G6's deployed leg is unmeasured for both products and Firebase token-signature verification remains
BLOCKED; G7, G8, G9 and G10 are open; both product `main` branches stay red until a human merges
#20 and #14. **No gate was closed.** A projection over an existing row is not an accepted contract,
and a green branch is not a merge.

## 15. Current authoritative state — measured by pulse 50 (2026-12-30)

**Programme:** `ARK-ECOSYSTEM-001`. **Repository:** `Arkadia-Oversoul-Prism/Arkadia`.
**Branch:** `prog/pulse-50-membership-restore-01`, stacked on `prog/pulse-49-organisation-entity-01`.
**Base SHA:** `b038fdf125627afb87dc2267261fce1985e567ff`. **Arkadia `main`:** `3716ef77` (unchanged
by this pulse; nothing was pushed to it).

**Section numbering note (a defect in this document, not repaired here).** There are two sections
numbered 13 — pulse 47's and pulse 48's — so pulse 49 took 14 and this pulse takes 15. Renumbering
another pulse's record would rewrite history that a later reader may already have cited, so the
collision is recorded rather than silently renumbered. A future pulse may fix the numbering with a
note; this one did not.

### The move

Directive D.1 item 14 (`Error handling, observability and recovery`) was `PARTIAL` and its stated
gap was a one-way door: **membership suspension was irreversible**. `change_membership_status`
accepted only `SUSPENDED` and `REVOKED`, while workspaces and projects both expose `restore` and
installation suspension exposes `resume`. The only recovery was re-invitation, which **mints a new
membership id** — splitting one person's audit trail across two rows and orphaning every
product-side reference to the old id.

The move made suspension reversible in four coupled parts: `restore_membership()` on the manager,
a `status` filter on the member listing (a suspended row leaves the `ACTIVE` listing, so a restore
whose subject cannot be named is not a capability), `POST .../members/{membership_id}/restore` on
the router, and the documented procedure (runbook §6 R-7 + the drill that executes it).

`REVOKED` stays terminal. The platform already made that decision for installations — a revoked
installation is reinstated as a *new* row, never revived — and reviving a revocation would void the
act. The restore preserves the membership id, which is the whole value over re-invitation.

### Measured evidence

- Guard suite `tests/test_platform_membership_restore.py`: **17 nodes**; **16 failed / 1 passed** on
  the un-repaired tree, **17 passed** on the repair (`control-c0-prefix-tree.txt`).
- Five negative controls, one artifact each, each reddening exactly one node. **C2 had to be
  rewritten**: disabling only the explicit `REVOKED` branch left it green, because the terminal rule
  is enforced three times over (explicit branch, `!= "SUSPENDED"` check, and the `UPDATE`'s
  `WHERE … status='SUSPENDED'`). A single-layer control would have proven nothing.
- **The repository's own recovery drill caught the fourth part before this pulse committed it**:
  `pytest tests/test_platform_recovery_drill.py` failed with *"the runbook documents that no
  membership restore exists; the platform now serves one, so the procedure and the runbook are both
  stale (observed 200)"*. The runbook binding works because the procedure is executed, not merely
  described. R-7 and runbook §6 were updated in the same change.
- **A second documentation defect found while correcting the first.** Runbook §8 limitation 3
  claimed the audit trail had no read API; `GET .../audit` and `.../audit/verification` have been
  served since pulse 39 and the matrix row is `PRESENT`. Corrected to what is true: readable and
  verifiable by a workspace administrator, no bulk export, no cross-workspace read.
- OpenAPI boundary re-pinned by measurement, not by assumption: **1 added, 0 removed, 0 changed**
  (414 → 415), the addition `firebase_bearer`. Both count pins and the platform-operation set
  updated. The fixture was regenerated with `sort_keys=True`, which reproduces the committed file
  byte-for-byte, so the diff is the addition alone (+8 lines).
- The new guard is **executed and selected** by `solspire-route-composition.yml` — a step plus both
  event filters (14 paths each, symmetric). Gate/wiring corpus **425 passed**; architecture
  **11/11**; CP10 **PASS**.
- Regression: same `-k` cluster on the base tree and this branch — **1410 → 1429 passed**, failing/
  error node sets **identical** (`sha256 b8e10be9…`, 2 nodes: the sovereign-reserved CE-01
  `weaver.autonomy` collection error and the environment-only TypeScript-compiler node). The `+19`
  is attributed by collection: 17 new nodes plus foundation acceptance 88 → 90.

### Register fields

| Field | Value |
| --- | --- |
| Active milestone | Deliverable 1 — Arkadia One universal foundation (D.1 items 1–15) |
| Completed this pulse | D.1 item 14's recovery half: platform-native membership restore, in place, identity preserved |
| Outstanding blockers | CONTRACT-01/02 ratification (human); no machine identity (unattended recovery, item 10); product repairs #20 / #14 unmerged; Firebase token-signature verification; no commissioning authority |
| Dependencies | the new operation depends on the ratification of CONTRACT-02 as a **contract amendment**; the UI surface depends on a console decision, not on this API |
| Active PRs | #863 (Pulse 47) ← #864 (Pulse 48) ← #865 (Pulse 49) ← **#866 (this pulse)**, all draft, all based on the previous branch |
| CI evidence | head `3627d2e7`: **22 of 22 check-runs `completed/success`**. The wired gate is runtime-proven, not source-asserted — run `52654538302` job `162947664703` step 14 (`Membership restore lifecycle`) logged `17 passed in 1.85s`. Full suite once: `11 failed, 6589 passed, 33 skipped, 2 xfailed, 1 error`, 12 failing/error nodes each independently explained (10 environment-only TypeScript-compiler nodes, 1 recorded deliberately-failing Living Gate assertion, 1 sovereign-reserved CE-01 collection error). Artifacts in `docs/programme/evidence/pulse-50/` |
| Security findings | none new. The restore is `require_auth` + ADMIN/OWNER in-handler; `ADMIN` may not restore an `ADMIN` (OWNER only); non-members are concealed with `404`, not `403`; a suspended workspace refuses the restore |
| Migration status | none required — no schema change; `status` already admitted `ACTIVE`/`SUSPENDED`/`REVOKED`/`LEFT` |
| Acceptance criteria | G1–G5 met for the slice; G6 deployed leg unmeasured; G7–G10 open; the operation is an amendment awaiting owner approval |
| Last successful pulse | 50 |
| Next eligible bounded move | rank 4 again: the next unbound universal entity (`Person`, `Asset`, `Resource`, `Production`, `Event`, `Deliverable`), or item 14's observability half — the audit trail is readable but not exportable |
| Human approval required | contract ratification for the new operation; human merge of the four-PR stack, bottom-up |

**The row stays `PARTIAL`.** What remains is *unattended* recovery: with no machine identity, a
session cannot be recovered without a human caller — the same absence item 10 records, deferred to
the owner by CONTRACT-02 §4.2.

**No gate was closed.** A capability that is implemented, tested and wired is `IMPLEMENTED` and
`TESTED`, not `ACCEPTED`, `DELIVERED` or `COMMISSIONED`. A green branch is not a merge.

## 16. Current authoritative state — measured by pulse 51 (2026-12-30)

Sections 0.1–0.5, 11 and 12 are left untouched as earlier measurements. **Sections 13–15 are carried
by the open pulse 47–50 stack** (#863–#866) and are not on `main`; this pulse takes 16 rather than a
third §13, because the duplicate number is a defect this register already carries twice and adding a
third would compound it.

**Repository:** `Arkadia-Oversoul-Prism/Arkadia`, branch `prog/pulse-51-mediaos-finance-domain-01`.
**Base:** `3716ef77bebfd3b60b75a3745cc0af6b1e96f634` (Arkadia `main`; unchanged by this pulse).

| Repository | `main` | Open drafts | Measured CI on `main` |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `3716ef77` | **4**, a stack: #863 → #864 → #865 → #866 | not re-measured this pulse |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **2**: #20 (green) and #21 (this pulse) | `Typecheck, lint, tests, build` **failure**; `validate` **failure** |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **1**: #14 (green) | `validate` **failure**; `validate-and-test` **failure** |

**Security is closed at the handler level.** The F-1 / F-1b finding — credential-mutating and
credential-reading routes accepting anonymous callers — is repaired on `main`: every route in
`api/key_routes.py` now resolves `Depends(_require_auth)` or `Depends(_require_sovereign)` (#852
merged). Writes remain gated by `_require_execution_authority` where they were. This is a
source-level reading of the merged tree, not a new runtime probe.

**What pulse 51 established (detail in [`pulses/PULSE-51.md`](pulses/PULSE-51.md)).** The register's
Media OS domain audit (pulse 05, `f53fe438`) named three `ABSENT` domains — 4, 10, 12. Two of them
arrived afterwards (editorial calendar, #17; distribution, #19/#20), so the audit was stale. Re-audited
at #20's head, exactly **one** domain remained absent: **12, operational finance and costing**. It is
now implemented on product PR #21 — `Budget`/`BudgetLine`/`CostEntry` over integer minor units, a
provenance split that never counts an estimate as spend, one currency per institution with
foreign-currency rows flagged rather than summed, audited voids that keep the original entry, cost
refused against a draft or closed budget line, and least-privilege `finance.read`/`finance.manage`.

Measured on that branch, in a disposable `postgres:17` container with the ambient database variables
removed: **24** finance tests passed, **220** full-suite tests passed (196 before + 24), `tsc` and
`eslint` clean, `next build` success with `(app)/finance` in the route manifest, and two live negative
controls (estimate blended into actuals; currency filter removed) that each reddened exactly the
intended nodes and were reverted byte-identically.

**What has NOT changed:** CONTRACT-01 and CONTRACT-02 remain unratified, so no deliverable can be
`ACCEPTED`; no authorised identity has exercised a product workflow, so G7 is open for all three
deliverables; G6's **deployed** leg is unmeasured for both products; G5 is **not** green in full at
these heads — product #21 `586bfa44` has 3/3 check-runs but a `Vercel: failure` commit status that `main`
and the base branch carry identically, and this record's PR `35e1b4f3` has 6/7 check-runs with the
seventh red on the live external `native-arkadia-golden-workflow` (provider 503, two re-runs requested);
both product `main` branches remain red until a human merges #20 and #14. A domain that is
implemented and tested is not a domain that is accepted, and a green branch is not a merge.

## 16.1. Current authoritative state — measured by pulse 52 (2026-12-30)

Sections 0.1-0.5, 11 and 12 are left untouched as the pulse-05/31/32/34/35/37/39/46 measurements.
This section supersedes them where they disagree. It is appended at end-of-file deliberately: open
#863-#866 append to this register too, so an end-of-file record is textually disjoint from them and
any of the merge orders resolves by union of the appended blocks.

| Repository | `main` | Open drafts |
| --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `3716ef77` | **5** (#863-#867) |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **2** (#20, #21) |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **2** (#14, #15) |

**#863-#866 are a stack, not four candidates.** Each PR's base is the previous head
(`3716ef77 -> 4f9a4ebe -> a2e25f05 -> b038fdf1 -> ab07a530`), so they cannot be merged in any order
and cannot be merged independently. #867 (pulse 51's record) is based on `main` and is disjoint.

**The Farm OS domain table in §0.0 was stale, and this pulse measured it rather than repeating it.**
At `f8e10472` the tree measures **8 PRESENT / 7 PARTIAL / 0 ABSENT**, not the `7/7/1` recorded at
`241ae03c`; PR #11 (the facilities register) closed domain 2. The per-domain table and the method
are in [`evidence/pulse-52/measurements.txt`](evidence/pulse-52/measurements.txt).

**What pulse 52 established (detail in [`pulses/PULSE-52.md`](pulses/PULSE-52.md)).** Farm OS could
hold a harvest only as a *reconstruction*: the single occurrence of the concept was the
historical-import mapping of `RECON_09_harvests_and_sales.csv`. `HarvestRecord` is now the missing
primary-source record, with an explicit `UNKNOWN` quantity that is never stored as zero, provenance
classes that must name their source, a server-owned verification that only a separate audited human
decision can set, and organisation-level concealment rather than division-level refusal for a
foreign tenant. Measured: 17 harvest nodes, 152 unit, 71 atomicity, 9 acceptance, 15 e2e, `tsc`
clean, `next build` success. Two live negative controls reddened exactly one node each.

**Two defects the pulse found in its own work, recorded because they will recur.** The first cut of
the service used `assertDivisionAccess` alone, which short-circuits for `ADMIN`, so an administrator
of a different organisation could read this farm's harvests; every read is now additionally scoped
to the actor's own organisation. And `tests/acceptance/domain-coverage.test.ts` pinned a live
domain's declared state (`FARM_DOMAINS[2].state === "ABSENT"`), so correctly closing the facilities
gap would have reddened the positive control whose purpose is to prove closing a gap is safe. A
control that pins live state is not a control.

**What has NOT changed:** CONTRACT-01 and CONTRACT-02 remain unratified, so no deliverable can be
`ACCEPTED`; no authorised identity has exercised a product workflow, so G7 is open for all three
deliverables; G6's **deployed** leg is unmeasured for both products; G9 and G10 are open; both
product `main` branches are still red because their repairs (#20, #14) are green and unmerged. Six
Farm OS domains remain `PARTIAL`. No gate was closed. A green repair is not a repaired pipeline, and
a merge is not an acceptance.

## 17. Current authoritative state — measured by pulse 53 (2026-12-30)

Sections 0.1–0.5, 11 and 12 are left untouched as the pulse-05/31/32/34/35/37/39/46 measurements;
this section supersedes them where they disagree. It is appended at end-of-file deliberately and
numbered **17** because `#867` appends a section **16** and `#868` appends a section **13**; a
fourth copy of either number would repeat the defect this register already carries, and renumbering
another pulse's section would rewrite a measurement this pulse did not take.

| Repository | `main` | Open drafts | Measured CI on `main` |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `3716ef77` | **6** (#863–#868) | 17 `success`, 1 `skipped`, **0** failed, 0 cancelled |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **2** (#20, #21) | `Typecheck, lint, tests, build` **failure**, `validate` **failure** |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **3** (#14, #15, #16) | `validate-and-test` **failure**, `validate` **failure**, `backup` success |

**The security blockers are closed on `main`.** F-1 (`77f80082`) and F-1b (`58134ab9`) merged on
2026-12-29 at 15:25:43Z and 15:28:00Z. Directive §F rank 1 is no longer an implementation blocker;
F-2 (dev-mode unsigned identity) remains an owner decision plus a credential.

**Both product `main` branches are still red and both repairs are still unmerged**, so rank 3 stays
BLOCKED on human merge. `#21` is based on `#20`'s branch and `#15` on `#14`'s, so each product queue
is a stack with a fixed merge order: Media **#20 → #21**, Farm **#14 → #15 → #16**.

**What pulse 53 established (detail in [`pulses/PULSE-53.md`](pulses/PULSE-53.md)).** Farm OS domain
7 (*inventory and stock*, directive §D.3 item 7) had no item register: `StockMovement` keys off
`Ingredient` or `FinishedGood`, and an asset row tracks custody rather than quantity, so the
ordinary consumables of running the site — packaging, diesel, gloves, spares — could not be
recorded at all. `InventoryItem` and `InventoryMovement` are that register, reached through six
routes under `/api/inventory`.

**The item carries no quantity column.** The balance is the sum of its movements, computed on read,
so a correction is a new `ADJUSTMENT` row and history is never overwritten. The kind carries the
sign; quantities are stored to thousandths or refused rather than rounded; the unit is server-owned
so three kilograms plus two litres is never five of anything; a reconstruction must name its source;
and a human decision is the only way a movement becomes confirmed stock (`balance` vs
`verifiedBalance`). Measured: 165 unit, 24 acceptance and 83 atomicity nodes pass, `tsc` exit 0,
`prisma validate` valid, `next build` success, and four live negative controls each reddened a
different small set before being reverted byte-identically. The executable domain contract moves
`9 PRESENT / 6 PARTIAL / 0 ABSENT` → **`10 / 5 / 0`**, and its floor is raised from 9 to 10.

**What has NOT changed:** CONTRACT-01 and CONTRACT-02 remain unratified, so no deliverable can be
`ACCEPTED`; no authorised identity has exercised a product workflow, so G7 is open for all three
deliverables; G6's **deployed** leg is unmeasured for both products; Firebase token-signature
verification remains BLOCKED; G8's product-side runbooks are still absent. **No gate was closed.** A
ledger is not an acceptance, and a merge is not a delivery.

**G5 is green on pulse 53's own product head** `84fa66c3dcbfd5db810280b72077d3bb13193811`: run
`52677280636`, job `validate`, **15 of 15 steps `success`** — including `Apply and verify every
checked-in Prisma migration` against a real PostgreSQL 16, `typecheck`, `build`, and the unit,
acceptance, atomicity, e2e and backup suites. The counts were read from the step logs rather than
inferred from the job conclusion (`unit 165 pass`, `atomic 83 pass`, `e2e 15 pass`), because a green
job that executed zero tests is a defect this programme has already recorded. A green product head
is still not a merged product, and both product `main` branches stay red until #14 and #20 land.

## 18. Current authoritative state — measured by pulse 54 (2026-12-30)

Sections 0.1–0.5, 11 and 12 are left untouched as the pulse-05/31/32/34/35/37/39/46 measurements.
This section supersedes them where they disagree.

| Repository | `main` | Open drafts | Measured CI on `main` |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `3716ef77` | **8** (#863–#866 stacked, #867, #868, #869, #870 this record) | 17 `success`, 1 `skipped`, 0 failed, 0 cancelled |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **3** (#20, #21, #22) | `Typecheck, lint, tests, build` **failure**, `validate` **failure** |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **3** (#14, #15, #16) | `validate-and-test` **failure**, `validate` **failure**, `backup` `success` |

**The file header still reads "Last updated: pulse 17".** It is not rewritten here, because the
front matter is not this pulse's measurement to restate; measured at `3716ef77`, the newest section
is §12 and pulses 47–54 live only on unmerged branches. The structural defect pulse 31 recorded —
*"a register updated on a branch that never merges is volatile memory with extra steps"* — is
unchanged and is now eight pulses deep. Directory listing is the current state, not this file.

**What pulse 54 established (detail in [`pulses/PULSE-54.md`](pulses/PULSE-54.md)).** Media OS
domain 13 (auditability and data protection) was the one remaining gap in either product that is a
*data-protection* capability rather than workflow completeness, and it was still real at the branch
base: `git grep -in "retention|erasure|anonymi" -- 'src/*'` returns **zero** matches at `586bfa4`.
It no longer does. Retention is now a declared window read against the oldest surviving record
(undeclared reads `null`, an unresolvable age reads `AGE_UNKNOWN`, a zero-day policy is refused);
subject export states its own limitations rather than implying coverage; and erasure is now
**redaction to a non-identifying tombstone, never row deletion**, so the append-only accountability
chain survives an erasure while identity and authority do not.

Measured on the branch: 16 unit + 21 integration nodes, `tsc` and `lint` clean, `257/257` tests
against baseline `220` in the same environment (+2 files / +37 nodes, excluded-and-recounted), and a
production build with `ƒ /data-protection` routed. Three negative controls each redden exactly their
target node and were restored byte-identically; the load-bearing one re-introduces the erased email
into the erasure's own audit metadata and reddens precisely the node that forbids it. Evidence:
`docs/programme/DOMAIN-13-AUDITABILITY-AND-DATA-PROTECTION.md` (Media PR **#22**).

**CI, measured after the push and stated as two different things.** Media `90a95ec` carries
**3/3 `success`** check-runs (`validate`, `Typecheck, lint, tests, build`, `Vercel Preview Comments`)
and Arkadia `d7a8f6a1` carries **7/7**; but the media commit's **commit status** is `failure` on the
`Vercel` context, and that same `Vercel: failure` is on media `main` `df3dd60d` itself. So it is
pre-existing and not attributable to this branch — and it means the rollup reads `UNSTABLE` on
`#20`, `#21` and `#22` alike. A green check-run set is not a green commit status, and neither is a
merge.

**What has NOT changed.** No gate was closed. Domain 13 moves `PARTIAL` → **IMPLEMENTED + TESTED**
on an unmerged branch, which is not `ACCEPTED`. Both product `main` branches are still red and both
repairs (#20 Media, #14 Farm) are still green and unmerged, so directive §F rank 3 stays **BLOCKED
on a human merge**. CONTRACT-01 and CONTRACT-02 remain unratified; no machine identity exists;
no authorised identity has exercised a product workflow, so G7 is open for all three deliverables;
G6's **deployed** leg is unmeasured for both products; no adapter runbook or platform recovery
procedure exists (G8); G9 and G10 are untouched. A green branch is not a repaired pipeline, and a
merge is not an acceptance.

## 19. Current authoritative state — measured by pulse 55 (2026-12-30)

Sections 0.1–0.5, 11 and 12 are left untouched as the pulse-05/31/32/34/35/37/39/46 measurements.
This section supersedes them where they disagree. It is numbered **19** because 13, 16, 17 and 18
are already claimed by the four open pulses that append to this file (`#868` §13, `#867` §16, `#869`
§17, `#870` §18), and `main` stops at §12. Taking 13 would make two sections 13 the moment `#868`
merges — the duplicate-section defect this file already carries once. The union order on merge is
the one pulse 54 recorded: keep every section, renumber nothing.

| Repository | `main` | Open drafts | Measured CI on `main` |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `3716ef77` | **8** (#863–#870) | 18 runs: 17 `success`, 1 `skipped`, 0 failed |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **4** (#20–#23) | 2 runs, **both `failure`** |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **3** (#14–#16) | 3 runs: 2 `failure`, 1 `success` |

**The Arkadia queue is a stack plus four parallel heads, and that is measured, not inferred.**
`git merge-base` against `3716ef77` puts `#863`–`#866` on one base at 3 / 6 / 8 / 10 commits ahead —
each contains its predecessor, so they are one stack — while `#867`–`#870` sit at 3 / 2 / 3 / 2
commits ahead of the same base and contain none of the others. Four of them (`#867`–`#870`) append to
this file and will collide on the final hunk; the resolution is a union in the order they were
written.

**Finding — the Media OS domain audit in §2 is stale on four rows, and this pulse says which.**
§2 records domains **4** (editorial calendar), **10** (publishing/distribution), **12** (finance) as
`ABSENT` and domain **13** as `PARTIAL (protection)`, all measured against `f53fe438`. At `#22`'s
head `90a95ec` the tree carries `EditorialEntry` + `20261227120000_editorial_calendar`,
`DistributionDestination`/`DistributionRecord` + `20261228090000_distribution_records`,
`Budget`/`BudgetLine`/`CostEntry` + `20261230120000_operational_finance`, and
`RetentionPolicy`/`DataSubjectRequest`/`RedactionEntry` + `20261230051201_data_protection`. The audit
was right when it was taken. It is a measurement, not a current state, and the register has been
read as the latter.

**Domain 3, re-measured at `90a95ec` (row for row, as §2 defines the states).** `PARTIAL`: `Service`
(a service *event*) and `ProductionTask` existed; nothing carried a creative brief, a deliverable
list or a project lifecycle. After pulse 55 it is `IMPLEMENTED + TESTED` **on unmerged `#23`** —
not `ACCEPTED`, not `DELIVERED`.

**CI on the code head, measured after the push.** Media `8f25b66` carries **3/3 `success`**
(`Typecheck, lint, tests, build`, `validate`, `Vercel Preview Comments`). That job is the repository's
own gate — migrations against an isolated PostgreSQL service, the unit and integration suites, and a
production build — so the branch is green where it is judged, on a branch cut from a `main` that is
not. The commit **status** roll-up is `failure`, and the failing context is `Vercel`: `failure` on
media `main` `df3dd60d`, on `#21`'s head and on `#22`'s head as well, so it is pre-existing across the
stack and not attributable to `#23`.

**What pulse 55 established (detail in [`pulses/PULSE-55.md`](pulses/PULSE-55.md)).** Media OS gained
`Project`, an append-only `CreativeBrief` revision chain and `ProjectDeliverable` (evidence-bearing
delivery, second-person acceptance), a declared project lifecycle whose illegal edges are refused
with a reason, and a nullable `ProductionTask.projectId` that lets planning hang off the project it
serves. 23 new integration nodes; **257 → 280 passed**, the delta attributed by count and by file;
`tsc`, `lint` and the production build clean, with `/projects` and `/projects/[id]` emitted as
routes. Four negative controls each reddened exactly one node and the tree was restored
byte-identically.

**The one worth reusing.** Control B initially read `23 passed` — the "no brief" node passed *with
the brief requirement deleted*, because the empty-deliverable guard refused the same transition. A
node that asserts "this transition was refused" cannot tell two guards apart; it must arrange the
state so exactly one prerequisite is missing. That is a test-side defect class this register now
carries one instance of.

**What has NOT changed:** CONTRACT-01 and CONTRACT-02 remain unratified, so no deliverable can be
`ACCEPTED`; both product `main` branches are still red and their repairs (`#20`, `#14`) still
unmerged; G6's **deployed** leg is unmeasured for both products and Firebase token-signature
verification remains BLOCKED; G7, G8, G9 and G10 are open. No gate was closed. A branch is not a
capability, a green head is not a green `main`, and a merge is not an acceptance.

## 20. Current authoritative state — measured by pulse 56 (2026-12-30)

Sections 0.1–0.5, 11 and 12 are left byte-identical as the pulse-05/31/32/34/35/37/39/46
measurements. This section supersedes them where they disagree. Section 12 is the pulse-46 snapshot
and still describes that pulse's tree, not this one.

| Repository | `main` | Open drafts | Measured CI on `main` |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `3716ef77` | **9** (#863–#871) | 18 runs: **17 `success`**, 1 `skipped`, 0 `failure` |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **5** (#20, #21, #22, #23, #24) | 2 runs, **both `failure`** |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **3** (#14, #15, #16) | 3 runs: `validate` **failure**, `validate-and-test` **failure**, `backup` success |

Arkadia's `main` is green again. **Both product `main`s are still red**, and both are red *only*
because their repairs sit unmerged on green heads: Media `#20` and Farm `#14` are clean and waiting
for a human. That is a merge blocker, not a broken pipeline nobody has looked at.

**Correction to §12: the Arkadia queue is nine, not twelve, and not eight.** §12 counted twelve while
twelve were open; pulses 55 and 56 each measured the queue one short because a pulse cannot count the
record PR it is about to open. The queue depth is a live measurement, not a constant.

### 20.1 Media OS domain table — re-derived by measurement, not inherited

Pulse 55 recorded that §2's Media table was stale on four rows and deliberately deferred. This pulse
re-derived all thirteen rows against the tree at `01b60b2` (PR #24) while selecting its move, because
the ranking of remaining Media work is not trustworthy on a stale audit.

| # | Domain | State | Evidence |
| --- | --- | --- | --- |
| 1 | Organisation and workspace management | PRESENT (single workspace) | `Institution`/`Membership`/`Role`; `src/lib/auth/context.ts`; `tests/integration/authorization.test.ts` |
| 2 | Departments, people, teams and permissions | PRESENT | `Department`/`User`/`Membership`/`Role`; `src/lib/auth/policy.ts`; `/volunteers`, `/settings` |
| 3 | Production projects and briefs | PRESENT (was PARTIAL) | `Project`/`CreativeBrief`/`ProjectDeliverable`; `src/lib/domain/projects.ts`; `tests/integration/projects.test.ts` |
| 4 | Editorial calendars and scheduling | PRESENT (register said ABSENT) | `EditorialEntry`; `20261227120000_editorial_calendar`; `src/lib/domain/editorial.ts`; `tests/integration/editorial-calendar.test.ts`; `/calendar` |
| 5 | Production planning and task management | PRESENT | `ProductionTask`/`TaskNote`; `src/lib/domain/tasks.ts`; `tests/integration/tasks.test.ts` |
| 6 | Equipment and resource management | PRESENT | `Equipment`/`EquipmentCustody`/`MaintenanceRecord`/`Incident`; `tests/integration/equipment.test.ts` |
| 7 | Media asset library and metadata | PRESENT | `MediaAsset`/`MediaVersion`; `src/lib/domain/media.ts`; `tests/integration/media.test.ts` |
| 8 | Post-production workflows | **IMPLEMENTED + TESTED on #24** (was PARTIAL) | `PostProductionRun`/`PostProductionStageRecord`; `20261231090000_post_production`; `src/lib/domain/post-production.ts`; `tests/integration/post-production.test.ts` (27 nodes); `/post-production` |
| 9 | Review, revision and approvals | PRESENT | `MediaReview`; `src/lib/domain/media.ts`; `tests/integration/media-review.test.ts` |
| 10 | Publishing and distribution integrations | PARTIAL | `DistributionDestination`/`DistributionRecord`; `tests/integration/distribution.test.ts`. **`DISPATCH_ADAPTER` is `NOT_CONFIGURED`** — deliveries are recorded after they happen; nothing leaves the system |
| 11 | Reporting and analytics | PRESENT operational / PARTIAL analytics | `src/lib/domain/reports.ts`; `/reports`; no time-series or trend analysis |
| 12 | Operational finance and costing | PRESENT (register said ABSENT) | `Budget`/`BudgetLine`/`CostEntry`; `20261230120000_operational_finance`; `tests/integration/finance.test.ts` |
| 13 | Auditability and data protection | PRESENT (was PARTIAL) | `ActivityEvent`; `RetentionPolicy`/`DataSubjectRequest`/`RedactionEntry`; `20261230051201_data_protection`; `tests/integration/data-protection.test.ts` |

At `01b60b2`: **11 PRESENT / 2 PARTIAL / 0 ABSENT**, against §2's pulse-05 figure of 6 / 3 / 3 at an
older revision. **A stale audit is not a conservative audit — it understated the product by six
domains**, and domain 10's remaining gap is a *transport*, not a record.

### 20.2 What pulse 56 established

Media domain 8 was not merely thin: **the pipeline did not exist** between an upload and a review, so
a product that records every review decision could not say who edited, coloured, mixed or finished the
picture, and a quality-control decision could not be tied to the version it examined.
[`pulses/PULSE-56.md`](pulses/PULSE-56.md) records the slice: `PostProductionRun` plus append-only
`PostProductionStageRecord`s, derived on every read into `BLOCKED / PENDING / COMPLETE / STALE` over a
**dependency graph** (`ingest → edit → {graphics, colour, audio mix} → finish → quality control`), with
a sign-off bound to a media version and a review handoff that reuses `transitionMedia` so `REVIEW`
keeps one entry path.

Measured at `8f25b66` → `01b60b2`: baseline **280 passed / 25 files**, branch **307 / 26**; `tsc` and
`lint` clean; production build `EXIT=0` with both routes emitted; migration additivity checked by grep;
**five negative controls** each reddening exactly their intended nodes with the module restored to a
verified sha256. The first control run was invalid — `git checkout --` cannot restore an untracked file,
so the mutations stacked — and that mis-measurement is recorded rather than quietly re-run.

### 20.3 What has NOT changed

No gate was closed. Domain 8 is `DESIGNED → IMPLEMENTED → TESTED` **on an unmerged branch**; it is not
`ACCEPTED`, `DELIVERED` or `COMMISSIONED`, and nothing was merged or deployed by this pulse. CONTRACT-01
and CONTRACT-02 remain unratified, so no deliverable can be `ACCEPTED`; G6's deployed leg, G7, G8, G9
and G10 are open; no authorised identity has exercised any product workflow. The **Farm OS** domain
table has still not been re-derived since pulse 06 — Farm's remaining work cannot be ranked until it
is, which is why that is the recommended next measurement.

## 21. Current authoritative state — measured by pulse 57 (2026-12-30)

Sections 0.1–0.5, 11, 12 and (on their own branches) 13–20 are left byte-identical as the
measurements those pulses took. This section supersedes them where they disagree.

| Repository | `main` | Open drafts | Measured CI on `main` |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `3716ef77` | **10** (#863–#872) | 18 runs: 17 `success`, 1 `skipped`, 0 `failure` |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **5** (#20–#24) | 2 runs, **both `failure`** |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **4** (#14–#17) | `validate` **failure**, `validate-and-test` **failure**, `backup` success |

**Corrections to §12.** §12 is a pulse-46 snapshot and is now ten pulses old: pulses 47–56 are
unmerged drafts, so the capability table in §2 and the Farm domain table in §2's Deliverable 3
paragraph describe trees that no longer exist. §12's "12 open drafts" is now **10**, because #862
(the pulse-46 record) merged and #851–#861 closed as merged or superseded.

**New measurement — two queued heads are red, and neither is red for a reason in the tree.**
`commits/<head>/check-runs` at #865 (`b038fdf`) reports 3 failures and at #867 (`0175257`) reports
2. All five are the external N-ATLAS beta jobs (`bundle-beta-evidence`, `beta-beta-01-english`,
`beta-beta-02-hausa`), failing at `Run external N-ATLAS inference and build evidence` with
`"status": "FAILED"`, `"reason": "external runtime did not return usable inference"` and
`"errors": []`. An empty error list means the provider returned nothing. Every other check on both
heads is `success`, so the queue is **tree-green and provider-red** — not broken, and not
merge-ready either. This class is not attributable to the branch and is not repairable by code.

**That classification was corroborated the same session, not argued.** The record PR for this pulse
(`#873`, head `db6424b7`) carries the *same* three beta jobs and reads **7/7 `success`**, including
`bundle-beta-evidence`, `beta-beta-01-english` and `beta-beta-02-hausa`. Same workflow, same
provider, minutes apart, different tree: the jobs pass. A red beta job at #865/#867 is therefore
evidence about the provider's availability at the moment it ran, never about the commit — and the
converse also holds, so a green beta job on a docs-only PR proves nothing about the application.

**CI at the two heads this pulse created** (read at the full 40-character SHA, from
`commits/<sha>/check-runs`): farm `#17` at `45a03db` — `validate` `success`,
`validate-and-test` `success`, `Vercel Preview Comments` `success` (**3/3**); Arkadia `#873` at
`db6424b7` — **7/7 `success`**. Both are green *heads* on red *bases* (farm `main` `f8e10472`,
repaired by unmerged #14), which is precisely why a green head cannot be read as merge readiness.

**What pulse 57 established (detail in [`pulses/PULSE-57.md`](pulses/PULSE-57.md)).** Farm OS
domain 8 (procurement and suppliers) measured `PARTIAL` at the stack head `84fa66c` with
`PurchaseOrder` absent and no `procurement/purchase-orders` route, so a farm could hold 400 litres
of diesel and answer none of: ordered by whom, approved by whom, against which order, at what
price. It now has `SupplierEngagement` (the division-scoped tenant boundary, leaving `Supplier`
untouched), `PurchaseOrder`/`PurchaseOrderLine` with an approval workflow the requester cannot
self-authorise, and a receipt that writes a `PRIMARY` inventory movement naming the order in the
same transaction as its audit event. Received quantities are **derived** from the ledger rather
than stored, so an order and the stock it produced cannot disagree. Measured at `84fa66c` →
`45a03db`: unit **165 → 181**, acceptance **24** with domain 8 `PARTIAL → PRESENT` (floor 10 → 11),
atomicity **83 → 103**, `tsc` clean, build exit 0 with the migration applied to PostgreSQL 17, and
five negative controls each reddening exactly their intended nodes with sha256-verified restores.

**Farm OS domain table, re-measured at `84fa66c` and advanced by this pulse: 11 PRESENT /
4 PARTIAL / 0 ABSENT.** The remaining partials are domain 5 (canine operations), 9 (workforce and
operational responsibilities), 13 (reporting and forecasting) and 14 (AI-assisted capture). The
register's pulse-06 prose (`6 / 8 / 1` at `241ae03c`) is superseded: it predates PR #11, #15 and
#16, and the repository's own executable audit (`tests/acceptance/domain-contract.ts`) is now the
source of truth rather than any prose in this file.

**Two harness defects were found and are recorded rather than repaired elsewhere.**
`tests/unit/audit-coverage.test.ts` matches any `action: "…"` literal in the service layer, so a
non-audit field named `action` is reported as a phantom audit action — the procurement transition
field was renamed to `verb` rather than the scan being narrowed. And
`prisma migrate diff --from-migrations` emits pre-existing shadow-database churn (four aquaculture
`DROP CONSTRAINT`s and four `RENAME INDEX` statements) that has nothing to do with the change being
generated; a mechanically generated migration must be read and cut down to its additive set.

**What has NOT changed.** CONTRACT-01 and CONTRACT-02 remain unratified, so no deliverable can be
`ACCEPTED`; `P`'s role and `P`'s resource policy remain product-owned; G6's **deployed** leg is
unmeasured for both products and Firebase token-signature verification remains BLOCKED; G7, G8, G9
and G10 are open; no authorised identity has exercised a product workflow; domain 10 has no
transport. No gate was closed. Domain 8 is `IMPLEMENTED + TESTED` **on an unmerged branch**, which
is not `DELIVERED`, not `ACCEPTED` and not `COMMISSIONED`.


## 22. Current authoritative state — measured by pulse 58 (2026-12-30)

Sections 0.1–0.5, 11, 12 and (on their own branches) 13–21 are left byte-identical as the
measurements those pulses took. This section supersedes them where they disagree, and is appended at
end-of-file so it composes by union with #872 (#20) and #873 (#21).

| Repository | `main` | Open drafts | Node in this pulse |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `3716ef77` | **11** (#863–#873) | this record PR is the twelfth |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **6** (#20–#24 + **#25**) | #25 = this pulse's transport slice |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **4** (#14–#17) | untouched |

**Correction to §21.** §21 recorded Arkadia's queue as **10**; it is **11**. The missing head is
#873 — the record PR *for pulse 57 itself*, opened after §21 was written. A pulse cannot count the
record PR it is about to open, so the queue depth is a live measurement and never a constant.

**What pulse 58 established (detail in [`pulses/PULSE-58.md`](pulses/PULSE-58.md)).** Media domain
10 was `PARTIAL` for a functional reason, not an analytical one: `DISPATCH_ADAPTER` declared
`state: "NOT_CONFIGURED"`, `recordDistribution` refused `deliveryMode: "AUTOMATED"`, and
`git grep "fetch(\|https.request\|axios\|node:https" 01b60b2 -- src/lib` matched **nothing**. The
product could describe a delivery a person had performed elsewhere and could not perform one.

It now transmits. A destination may declare `transport = HTTP_WEBHOOK` with an endpoint and a
**credential reference** — the name of an environment variable, never the secret. Dispatch signs
`timestamp.body` with HMAC-SHA256, sends the approved version's bytes with their own sha256, and
writes a `DistributionRecord` (`deliveryMode: AUTOMATED`, `evidenceRef: dispatch:<id>`) **only** when
the destination acknowledges it. A refusal, a timeout or a 5xx after three bounded retries writes a
`DistributionDispatchAttempt` and **no record**, so "we tried" and "it happened" are different rows.
The attempt is written `PENDING` *before* the network call, and a partial unique index on
`(destinationId, mediaVersionId) WHERE state <> 'FAILED'` is the single-flight authority under
concurrency — a failed attempt deliberately does not block a retry.

Measured at `01b60b2` → `598e29d`: unit **10**, integration **14** (against a real `node:http`
receiver that verifies the HMAC and the content digest itself), whole suite **307 → 331 passed**,
`tsc` and `eslint` clean, the migration applied from scratch on an empty PostgreSQL 17 database with
`migrate diff` reporting *"This is an empty migration"*, the partial index present in `pg_indexes`,
and `npm run build` `EXIT=0` with `/distribution` emitted. **Five negative controls** each reddened
exactly their intended nodes (1, 3, 1, 1, 2) and every module was restored byte-identically.

**Two things this pulse deliberately did not change.** `recordDistribution` still refuses
`deliveryMode: "AUTOMATED"` with `DISPATCH_NOT_CONFIGURED` — recording a manual delivery as automated
is a lie whether or not a transport exists — while `getDistributionSummary().dispatchAdapter` is now
*derived* from the destinations whose transport actually resolves, so the badge no longer reports a
constant. And the *destination's* transport state is reported per destination, so an operator can see
which product can be dispatched to and why not.

**What has NOT changed.** CONTRACT-01 and CONTRACT-02 remain unratified, so no deliverable can be
`ACCEPTED`; `P`'s role and `P`'s resource policy remain product-owned; G6's **deployed** leg is
unmeasured for both products; G7, G8, G9 and G10 are open; no authorised identity has exercised a
product workflow; **no external publisher was contacted** — the transport is proven against a
receiver this sandbox controls, and a real destination needs its own endpoint and credential. Both
product `main`s are still red because their repairs (#20, #14) are green on unmerged heads. Domain 10
is `IMPLEMENTED + TESTED` **on an unmerged branch**, which is not `DELIVERED`, not `ACCEPTED` and not
`COMMISSIONED`. No gate was closed.

## 23. Current authoritative state — measured by pulse 59 (2026-12-30)

Sections 0.1–0.5, 11, 12 and (on their own branches) 13–22 are left byte-identical as the
measurements those pulses took. This section supersedes them where they disagree, and is appended at
end-of-file so it composes by union with #872 (#20), #873 (#21) and #874 (#22).

| Repository | `main` | Open drafts | Node in this pulse |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `3716ef77` | **12** (#863–#874) | this record PR is the thirteenth |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **6** (#20–#25) | untouched |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **5** (#14–#18) | **#18 = this pulse's slice** |

**Correction to §22.** §22 recorded the farm queue as **4** (#14–#17); it is **5**, because #18 is
this pulse's slice. A pulse cannot count the slice PR it is about to open, so the stack depth is
measured on the next wake. Arkadia's queue also moved by the record PR §22 itself named — 11 open at
the time of writing it, 12 now — for the same reason.

**What pulse 59 established (detail in [`pulses/PULSE-59.md`](pulses/PULSE-59.md)).** Directive
§D.3 item 14 was `PARTIAL` for a functional reason: the reconstruction pipeline could classify a
package a person had already exported, and nothing in `src/` could take a note from the pond bank,
ask a model what it says, and show that answer to somebody who was there. It is now `PRESENT`, and
`npm run test:acceptance` derives that from evidence rather than from prose.

The design decision worth carrying forward is that **a proposal and a record are different tables,
not a status on one table**. `AICaptureRun` and `AICaptureSuggestion` are the model's guess; a
`KnowledgeCapture` exists only because a named human confirmed one, and it stores which values are
still unknown by name rather than by a null somebody forgot about. `ACCEPT` is **refused** when the
proposal recorded an unknown — confirming it unchanged would write the fields and drop the absence,
which is precisely how an unknown becomes a number nobody questioned. And a proposal whose quoted
evidence is not in the text we sent is refused in full: a provider that cites a sentence nobody
wrote is not partially trusted.

Measured at `45a03db` → `36f71caa`: unit **181 → 211**, atomicity **103 → 125** (against
PostgreSQL 16 and a real `node:http` receiver that asserts on what crossed the wire), acceptance
**24**, `tsc` exit `0`, the migration applied from scratch on an empty database, `npm run build`
`EXIT=0` with five routes emitted, and at the exact head `validate` + `validate-and-test` +
`Vercel Preview Comments` + commit status `Vercel` all **success**, with the job log showing the new
nodes executed rather than skipped. **Five negative controls** reddened exactly their intended nodes
(1, 2, 1, 2, 3) and every file was restored byte-identically.

**Two defects found here and deliberately not repaired.** `src/lib/access.ts::assertDivisionAccess`
is org-blind for `ADMIN` and `EXECUTIVE`: an administrator of another farm passes it, so any service
that trusts it alone can be driven to write into a division whose id the caller learned. This slice
resolves the actor's organisation itself, as `harvests`, `inventory` and `procurement` already do,
and the `access.ts` repair is proposed as a separate bounded change because it alters every service.
Separately, `prisma migrate diff` on Farm OS reports a **48-line residual drift** in `Aquaculture*`
constraint and index naming that is byte-identical on the base tree — so "this is an empty
migration" is not achievable there and is not claimed.

**What has NOT changed.** No external capture provider was contacted: the transport is proven
against a receiver this sandbox ran, so G6 is **open** and a real model needs its own endpoint and
credential — an operator configuration act, not a repository change. A confirmed capture writes a
`KnowledgeCapture` and **not** a `HarvestRecord`, a stock movement or a finance transaction; those
remain domain-owned writes with their own authority. Farm `main` (`f8e10472`) and Media `main`
(`df3dd60d`) are both still red because their repairs (#14, #20) are green on unmerged heads, so
**nothing in either product is `DELIVERED`**. CONTRACT-01 and CONTRACT-02 remain unratified, so no
deliverable can be `ACCEPTED`; G7, G8 (complete), G9 and G10 are open and no authorised identity has
exercised a capture workflow. Domain 14 is `IMPLEMENTED + TESTED` **on an unmerged branch**. No gate
was closed, and this register's own PR is subject to the same rule: a merge is not an acceptance.

## 24. Current authoritative state — measured by pulse 60 (2026-12-30)

Sections 0.1–0.5, 11, 12 and (on their own branches) 13–23 are left byte-identical as the
measurements those pulses took. This section supersedes them where they disagree, and is appended at
end-of-file so it composes by union with the other record PRs.

| Repository | `main` | Open drafts | Node in this pulse |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `3716ef77` | **13** (#863–#875) | this record PR is the fourteenth |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **6** (#20–#25) | untouched |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **6** (#14–#19) | **#19 = this pulse's slice** |

Re-measured at pulse start with `git ls-remote` and `gh pr list`, not carried from §23: Arkadia `main`
is still `3716ef77` (thirteen commits of programme work are unmerged), and both product main lines are
still red — Media `df3dd60d` and Farm `f8e10472` — because their repairs (**#20**, **#14**) are green on
unmerged heads. The farm stack is a chain, `main → #14 → #15 → #16 → #17 → #18`; all five heads share
merge-base `f8e10472` and every one of them contains #14's head `5aafa0c`.

### What pulse 60 established (detail in [`pulses/PULSE-60.md`](pulses/PULSE-60.md))

Blocker class 1 of directive §F is security and data-integrity, and pulse 59 had recorded one and left
it: `src/lib/access.ts::assertDivisionAccess` is org-blind for `ADMIN`/`EXECUTIVE`. Pulse 60 measured the
same defect and found it is wider than the record said, because the **cause** is upstream of it.

`Actor` — the identity every service authorises against — was projected from `User` without `orgId`,
although `User.orgId` is a column. With the organisation dropped at the identity projection:

- `hasOrgWideAccess` could only ever answer by role;
- `assertDivisionAccess` returned early for an org-wide role before any tenancy check;
- `visibleDivisionIds` returned `null`, and **sixteen** call sites rendered that as `{}`, i.e. no
  filter at all.

So this was not only a write-side bypass requiring the caller to learn a division id. Reads of
`listDivisions`, `listLocations`, `listTransactions`, `operationalSummary` and `listUsers` returned
every organisation's rows with no id knowledge at all. Four separate services (`harvests`, `inventory`,
`procurement`, `ai-capture`) had each found the defect and written a private `actorOrgId()` workaround
with a comment naming it — four symptoms of one cause.

The repair makes the organisation part of the actor's identity and enforces it in the three helpers, so
the sixteen call sites are fixed once. It keeps the two refusals distinct, matching the convention those
services had already established: a division **outside** the organisation is concealed as absent (`404`)
and a division **inside** it without the level is refused (`403`). Three private `actorOrgId()` lookups
are deleted; `procurement::actorOrg` is kept because it also returns the organisation's currency.

Measured with a disposable `postgres:16`: `tsc` 0 errors, unit **211**, acceptance **24**, atomicity
**136** (125 + **11 new**), e2e **15** — the last of which caught a real regression the type checker
could not, because church-owned assets can be **division-less** and a concrete-id filter hid them. The
backup suite is **not runnable in this sandbox** (`spawnSync psql ENOENT`, and `apt` is blocked), and
that is stated rather than glossed.

**Negative control.** Reverting only `access.ts` to its pre-repair shape reddens **5 of the 11** new
nodes and the file was restored byte-identically. The other 6 pass on both trees because their property
lives in `organisation.ts`; the split is reported, not smoothed over.

### Found here, ranked, and deliberately not repaired

1. **Tenancy is not a property of most entities.** Only `Division` and `User` carry `orgId`.
   `Customer` carries neither `orgId` nor `divisionId`, so a customer record is not tenant-scoped at
   all; `Order`, `Product`, `Transaction`, `Asset`, `Media`, `FinishedGood`, `StockMovement` and
   `AuditEvent` reach a tenant only through a **nullable** `divisionId`. A division-less row therefore
   has no organisation and cannot be attributed. Closing this needs a schema column **and a backfill of
   existing rows** — a data decision, so a separate bounded change. This pulse documents the current
   behaviour (`withOrgWideRows`) and fails closed for an actor with no visible division; it does not
   pretend the gap is closed.
2. `assertOwnOrganisation` / `assertDivisionInOrg` wrappers are now redundant for the cross-organisation
   case but still conceal non-existent divisions and carry surface-specific messages. Cleanup, not repair.
3. The four `active` Vercel statuses on the farm stack remain a **pre-existing** property of `main`, not
   of any branch (only `Vercel` and `Vercel Preview Comments` are reported; the failure class already
   recorded for Arkadia holds there too and is not re-litigated here).

### What has NOT changed

Farm `main` is still red, so nothing in Farm OS is `DELIVERED`; #19 is stacked on #14 and cannot merge
before it. Media `main` is still red (#20). CONTRACT-01 and CONTRACT-02 remain unratified, so no
deliverable can be `ACCEPTED`. G7 is open: no authorised identity has exercised this boundary against
representative data, and the isolation proof runs on a fixture this sandbox created. G5 is read from the
exact head `583b880e`, and this register's own PR is subject to the same rule. **No gate was closed, no
merge was executed, and no deployment or acceptance is claimed.**

## 25. Current authoritative state — measured by pulse 61 (2026-12-30)

Sections 0.1–0.5, 11, 12 and (on their own branches) 13–24 are left byte-identical as the measurements
those pulses took. This section supersedes them where they disagree, and is appended at end-of-file so
it composes by union with the other record PRs.

| Repository | `main` | Open drafts | Node in this pulse |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `3716ef77` | **14** (#863–#876) | this record PR is the fifteenth |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **6** (#20–#25) | untouched |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **7** (#14–#20) | **#20 = this pulse's slice** |

Re-measured at pulse start with `git ls-remote` and `gh pr list`, not carried from §24: Arkadia `main` is
still `3716ef77`, Media `main` is still `df3dd60d` and Farm `main` is still `f8e10472`, so both product
pipelines stay red until their repairs (**#20** Media, **#14** Farm) are merged by a human. The farm
stack is a chain — `main → #14 → #15 → #16 → #17 → #18 → #19 → #20` — and each PR's base branch is the
previous head, so nothing in it can merge out of order.

### What pulse 61 established (detail in [`pulses/PULSE-61.md`](pulses/PULSE-61.md))

Blocker class 1 of directive §F is security and data integrity. Pulse 60 recorded one and deferred it as
"a schema column **and** a backfill of existing rows — a data decision". This pulse did it, for the model
that had no tenancy path at all.

`Customer` carried neither `orgId` nor `divisionId`, so it was not tenant-scoped by any route. The
customer register returned every organisation's names, phone numbers, email addresses, posted addresses
and notes to any actor with `sales:read`; `sales.createOrder` and `finance.createTransaction` resolved
`customerId` by id alone, so one organisation's order could name another organisation's customer and then
disclose that customer's name and phone through the relation; and `createCustomer` could not stamp an
owner because there was no column to stamp.

The repair adds `Customer.orgId` (nullable) with an index and relation, and enforces it in the three
paths that read or name a customer. The migration backfills **only** where the evidence agrees on exactly
one organisation — an order's division, or a transaction's non-null division — and leaves `NULL`
otherwise. A customer whose orders span two organisations, or that has no order and no transaction, is
not guessed into a tenant: an unattributed row is returned by no read path. Nothing is dropped, retyped
or overwritten, so the migration is additive and backward compatible.

Measured with a disposable `postgres:16`: `tsc` 0 errors, build success, unit **211**, acceptance **24**,
atomicity **142** (136 on the stack + **6 new**), e2e **15**. Negative control: reverting only
`sales.ts`/`finance.ts` reddens **5 of the 6** new nodes (12 pass / 5 fail) and the files were restored
byte-identically (17/17). Both the split and the one fixture correction it forced in
`tests/atomicity/audit.test.ts` are recorded rather than smoothed over.

### Found here, ranked, and deliberately not repaired

1. **Eight models still reach a tenant only through a nullable `divisionId`** — `Order`, `Product`,
   `Transaction`, `Asset`, `Media`, `FinishedGood`, `StockMovement`, `AuditEvent` — and `Supplier` has no
   organisation column at all. A division-less row still cannot be attributed. Same shape of work, once
   per model.
2. `finance.createTransaction` still resolves `orderId` and `supplierId` by id alone.
3. **A destructive hazard for any future pulse that runs product tests.** This sandbox injects a
   `DATABASE_URL` pointing at an unrelated remote Neon database. `tests/e2e/harness.mjs` refuses a
   non-local host; `tests/atomicity/*` do **not**, and they run `prisma migrate reset --force` against
   whatever `DATABASE_URL` they inherit. Media OS carries a `safety.ts` refusal for exactly this; Farm OS
   has none. Every command in this pulse overrode `DATABASE_URL` explicitly, so nothing remote was
   touched. This is the recommended next bounded move — a reset that no guard prevents is a data-loss
   path, not a style point.

### What has NOT changed

Farm `main` is still red, so nothing in Farm OS is `DELIVERED`, and #20 is stacked on #19 so it cannot
merge before it. Media `main` is still red (#20). CONTRACT-01 and CONTRACT-02 remain unratified, so no
deliverable can be `ACCEPTED`. G6's **deployed** leg is unmeasured for both products, Firebase
token-signature verification remains BLOCKED, and G7, G8, G9 and G10 are open. **No gate was closed, no
merge was executed, and no deployment, data mutation or acceptance is claimed.**

## 26. Current authoritative state — measured by pulse 62 (2026-12-30)

Appended at end-of-file so this record composes by union with the other open record PRs. Sections
0.1–0.6, 11–12 and 13–25 are left byte-identical as the measurements those pulses took.

| Repository | `main` | Open drafts | Node in this pulse |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `3716ef77` | **15** (#863–#877) | this record PR is the sixteenth |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **6** (#20–#25) | untouched |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **7** (#14–#20) | **+1 = this pulse's branch** |

Re-read at pulse start with `gh api .../commits/main` and `gh pr list`, not carried from §25. Arkadia
`main` and both product `main`s have not moved since pulse 61.

### Observation about the programme itself, recorded before the move

Pulses **51–61** (PRs #867–#877) each touched **only** `docs/programme/**`: eleven consecutive pulses
produced register sections and pulse records and **no** code, test or workflow change in the Arkadia
repository. The product-domain work those pulses report lives in the product repositories and is
correctly placed there, but it is all **unmerged**, and both product `main`s are red. A pulse ledger
that keeps appending status while nothing lands is the failure mode directive §A names ("do not merely
produce plans ... claims of completion"). This pulse therefore takes the rank-1 data-integrity item
pulse 61 discovered and left undone, and does it.

### The move (directive §F rank 1 — security and data integrity)

Farm OS shipped a one-command data-loss path. `tests/atomicity/audit.test.ts`,
`facilities.test.ts` and `historical-import.test.ts` each ran

    execFileSync("npx", ["prisma", "migrate", "reset", "--force", ...], { env: process.env })

so the reset target was whatever `DATABASE_URL` happened to be. This execution environment injects a
`DATABASE_URL` for an **unrelated remote Neon database**; `prisma/seed.ts` wrote to the same inherited
target, and `tests/backup/*` could DROP/CREATE databases on any admin URL given to it. Media OS already
carries a `src/lib/db/safety.ts` for this class; Farm OS had none, and its only host check was inline in
`tests/e2e/harness.mjs`.

Repaired in `Arkadia-Oversoul-Prism/rhema-farm-os`, branch
`gate/safety-01-farm-database-write-guard` off `main` `f8e10472`, head `6540e6f1`:

- `src/lib/db/safety.mjs` — one guard, plain ESM plus a `.d.mts` declaration so the TypeScript suites,
  the `node --test` `.mjs` suites and the tsx seed share a single implementation. Refuses: non-loopback
  hosts (unless that exact host is named in `RHEMA_FARM_OS_ALLOWED_REMOTE_HOSTS`), known foreign
  database names even on loopback, the Arkadia connection string, and empty/malformed/non-PostgreSQL
  URLs.
- `resetTestDatabase()` is now the only place the reset argv exists, and it binds the **validated** URL
  to the child rather than passing an ambient environment through.
- Wired into three atomicity resets, the readers' `migrate deploy`, `prisma/seed.ts`, the backup
  admin connection, and the e2e harness (which drops its private copy of the check).
- `tests/unit/destructive-database-paths.test.ts` derives its domain from the repository at test time,
  so a suite that copies a `migrate reset` fails until it is guarded.
  `scripts/production-migrations.mjs` keeps its own stricter production-only validation and is asserted
  to still carry it, so the exemption cannot become a hole.

**Measured.** Unit 165/165 (main 144/144; the `+21` is exactly the two new files). Atomicity 62/62
against a local PostgreSQL 17. Acceptance 23/24 with the single failure identical on `main`. Typecheck
4 errors on both trees with an identical sorted-set `sha256` (`comm -3` empty); all four are in
`scripts/arkadia-integration-proof.ts`, untouched here and owned by the main-restoration PR #14.

**CI, measured at `6540e6f1` (farm PR #21).** `validate-and-test` and `validate` both fail, and only because
the `Typecheck` step reports the same four pre-existing errors in `scripts/arkadia-integration-proof.ts`
that `main` carries — an independent instrument confirming the local 4/4 identical-error-set reading.
`Typecheck` runs before the suites in `validate.yml`, so **`test:atomic`, `test:e2e` and `test:backup`
execute on no branch until #14 lands**; the atomicity evidence at this head is local only. CI green is not
claimed.

**Live control.** The pre-change shape reset a loopback database named `personal_writer` and destroyed
its sentinel table; the guarded shape refused the same URL and the row survived. Through the real test
path, `ATOMIC_DATABASE_URL` naming that database made all 62 atomicity nodes fail closed with
`UnsafeDatabaseError` and the sentinel survived the run. Structural-scan control: a planted unguarded
reset reddened 2 of 5 nodes and named the file.

### What has NOT changed

Farm `main` is still red and this branch is **not merged**, so nothing is `DELIVERED`. The four
pre-existing typecheck errors and the one acceptance failure live on `main` and are #14's remit, not
this branch's. Media OS `main` is still red (#20 unmerged). CONTRACT-01 and CONTRACT-02 remain
unratified. G6's deployed leg is unmeasured for both products, Firebase token-signature verification is
still BLOCKED, and G7–G10 are open. **No gate was closed, no merge was executed, no deployment, no data
mutation and no acceptance is claimed.** A guard removes a data-loss path; it does not deliver a domain.

## 27. Current authoritative state — measured by pulse 63 (2026-12-30)

Appended at end-of-file so this record composes by union with the other open
record PRs. Sections 0.1–0.6, 11–12 and 13–26 are left byte-identical as the
measurements those pulses took. It is numbered 27 rather than 13 because the
sections 13–26 that pulses 47–62 wrote live on their own unmerged branches
(#863–#878); this copy is based on `main`, which stops at §12, and reusing a
number another open record PR already carries would create two sections with one
identifier. The gap is the register-currency defect §0.2 recorded, not an
omission here.

| Repository | `main` | Open drafts | Node in this pulse |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `3716ef77` | **16** (#863–#878) | this record PR is the seventeenth |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **6** (#20–#25) | untouched |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **8** (#14–#21) | **+1 = #22, this pulse's code** |

Re-read at pulse start with `gh api .../commits/main` and `gh pr list`, not carried
from §26. Arkadia `main` has not moved since pulse 62; both product `main`s are
still red and both product queues are still entirely unmerged.

### The move (directive §F rank 1 — security and data integrity)

Pulse 62 recommended this item and left it undone; no open head claimed it.

`divisionId` is nullable on `Asset`, `Product`, `Transaction`, `StockMovement`,
`FinishedGood`, `Media` and `AuditEvent`, and every creation site authorised it
**only when it was supplied**:

    if (data.divisionId) await assertDivisionAccess(actor, data.divisionId, "WRITE");
    ...
    divisionId: data.divisionId,

so an actor without organisation-wide access could omit the field and write a row
no division can guard. It is unreachable for the actor who wrote it (every
division-scoped read filter is `divisionId: { in: ids }`, which never matches
`null`) and unguarded for everyone else (every mutation guard is
`if (record.divisionId) assertDivisionAccess(...)`). Reachable by the Chief of
Operations — `OPERATIONS_MANAGER` holds `asset:write`, `sales:write` and
`ops:write` and is not org-wide — and by any role with `canAccessFinance`.

Repaired in `Arkadia-Oversoul-Prism/rhema-farm-os`, branch
`fix/farmos-record-division-ownership-01` off `main` `f8e10472`, head `d0f4c8d5`,
draft PR **#22**:

- `resolveRecordDivision(actor, divisionId, level)` in `src/lib/access.ts` is the
  single rule: a named division is authorised through the division table; no
  division is permitted only for an org-wide actor, whose organisation-level
  record legitimately has none; anything else is `403`.
- Wired into `finance.createTransaction`, `assets.createAsset`,
  `sales.createProduct` and `feed.recordIngredientStock`.
- `tests/unit/record-ownership-paths.test.ts` derives its domain from
  `prisma/schema.prisma` and `src/lib/services` **at test time**, so a new
  nullable-division model or a new creation site fails until it is routed through
  the resolver or registered as structurally owned **with a reason**; a further
  test asserts every allowlist entry still names a real site.

### Scope was narrowed by measurement, and the reason is recorded

The first draft also refused non-org-wide **reads and mutations** of ownerless
rows. Merging open farm #20 showed that branch implements the read half
differently — `withOrgWideRows(ids)` includes `divisionId: null` in every
org-scoped read, and its comment states that attributing those rows "needs an
organisation column and a backfill, i.e. a migration". Two competing designs on
one question is not a merge a human should be asked to adjudicate, so the read
half was dropped and left to #20. The creation half is complementary: #20 does
**not** close it, so under #20 an ownerless row can still be created and is then
shown to the whole organisation.

`media.createMedia` was likewise reverted to its own stricter rule (an ownerless
upload requires `org:manage`); the shared resolver would have **widened** access
for an org-wide role lacking that capability.

### Measured

| Measurement | `main` `f8e10472` | branch `d0f4c8d5` |
| --- | --- | --- |
| `tsc --noEmit` | 4 errors, `sha256 89b18c0f…` | **identical** (4, same sorted set) |
| `test:unit` | 144 / 144 | **154 / 154** |
| `test:atomic` (PostgreSQL 17) | 62 / 62 | **69 / 69** |
| `test:acceptance` | 23 / 1 | **23 / 1**, same node |

The `+10` and `+7` are attributed by node identity, not inferred: they are exactly
the new files' nodes. **Live negative control:** restoring the pre-repair
`createAsset` shape in the real module reddened 2 of 7 atomicity nodes and 1 of 5
structural nodes, then the file was restored byte-identically (`sha256 3c57854e…`).

**CI is NOT CLAIMED.** Farm `main` is red and `Typecheck` precedes the suites in
`validate.yml`, so `test:atomic` / `test:e2e` / `test:backup` execute on no branch
until #14 merges. The atomicity evidence is a local run against a disposable
container. A correction is recorded rather than smoothed over: the branch's first
commit said "unit 144 -> 153"; the measured value is **154**, corrected in a
follow-up commit.

### A queue-level finding worth more than the conflict

Merging open farm #20 into this branch conflicts in three files, and all three
resolve by union (both sides append a function at the same anchor; the imports
union). The measurement that matters is that **#20 alone carries 197 typecheck
errors** (`procurement.ts` 72, `inventory.ts` 43, `harvests.ts` 19,
`ai-capture.ts` 18 …). It is stacked on the other unmerged domain branches and
does not stand alone. The farm domain queue therefore cannot land as a stack;
each head's own compile state has to be measured before a merge order is chosen.

### What has NOT changed

Farm `main` is still red and this branch is **not merged**, so nothing is
`DELIVERED`. Existing ownerless rows are untouched — no backfill, no data
mutation; attributing them is the migration #20 records as required. Media OS
`main` is still red (#20 unmerged). CONTRACT-01 and CONTRACT-02 remain
unratified. G6's deployed leg is unmeasured for both products, Firebase
token-signature verification remains BLOCKED, and G7–G10 are open. **No gate was
closed, no merge was executed, no deployment, no data mutation and no acceptance
is claimed.** A boundary is not a domain.

## 28. Current authoritative state — measured by pulse 64 (2026-12-30)

Sections 0.1–0.6, 11 and 12 are left untouched as the pulse-05/31/32/34/35/36/37/46 measurements.
This section supersedes them where they disagree. Pulse 64 changes **no product code**; it repairs
the programme's own record substrate and is the only section in this register that reconciles
another pulse's heading.

| Repository | `main` | Open drafts | Measured at pulse start |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `3716ef77` | **17** (#863–#879) | all `MERGEABLE`; every failing check is the external-provider `N-ATLAS external beta validation` workflow |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **6** (#20–#25) | `main` red; #20 is the green repair, unmerged |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **9** (#14–#22) | `main` red; #14 is the green repair, unmerged |

**Finding — this register could not receive a pulse.** All 17 open Arkadia heads append a section to
this file at end-of-file. Measured in a detached worktree at `3716ef77`: #863–#866 compose (they are
a stack), and then **#867 through #879 each conflict** here — **13 consecutive conflicts on one
path**. Every head merges cleanly against `main` on its own, so the defect exists only in
composition and no single pulse could observe it. A register that conflicts with every other
pulse's record is not durable memory: it converts each landing into a hand-resolution, which is why
pulses 47–63 recorded their state on branches while `main`'s copy stopped at pulse 46.

**Finding — three pulses authored the same section number.** Pulse 47 (§13), pulse 48 (§13) and
pulse 52 (§13) each chose §13, and §14/§15 then followed from the stack. A cross-reference to "§13"
could not identify which measurement was meant, and two PR titles depend on these numbers
(#875 "register §23", #877 "register §25"), so the numbers are not free to renumber wholesale.

**What pulse 64 established (detail in [`pulses/PULSE-64.md`](pulses/PULSE-64.md)).** The queue is
reconciled into a single append carrying pulses 47–63 in pulse order, each section **body
byte-identical** to its authored source (verified against every source blob; see
`evidence/pulse-64/`). Only two headings changed, both to resolve the measured collision, and both
as sub-numbers of the section that immediately precedes them in pulse order so the sequence stays
monotonic:

| Pulse | Authored | Reconciled | Reason |
| --- | --- | --- | --- |
| 47 | §13 | §13 | first to claim 13 — unchanged |
| 48 | §13 | **§13.1** | collided with pulse 47 |
| 49 | §14 | §14 | unchanged |
| 50 | §15 | §15 | unchanged |
| 51 | §16 | §16 | unchanged |
| 52 | §13 | **§16.1** | collided with pulses 47 and 48 |
| 53–63 | §17–§27 | §17–§27 | unchanged |

The collision was already diagnosed and the union already specified: `pulses/PULSE-53.md` §3
measures it ("each pair collides on that single hunk") and names the resolution — "keep §11, §12,
§13, §16 and §17 in that order … no merge resolution needs a judgement call beyond 'keep all of
them'" — which `PULSE-54.md` extends to §18. This append applies that union. What a pulse could not
do is edit a sibling's branch, which is why the diagnosis stood unresolved across eleven pulses:
**diagnosis is not repair.** One absorbed record cites a moved section — `pulses/PULSE-48.md:234`
refers to `REGISTER.md §13`, now **§13.1** — and is left byte-identical rather than rewritten.

The records those pulses wrote (`pulses/PULSE-47.md` … `PULSE-63.md`) and their captured evidence
(`evidence/pulse-47/` … `evidence/pulse-63/`) land with this append, because a register section that
names a pulse record which does not exist is not a record. They are one file per pulse, so they
compose without conflict — which is exactly the property the shared register lacks.

**Guard.** [`tests/test_programme_register_structure.py`](../../tests/test_programme_register_structure.py)
makes the two defects machine-detectable: heading identifiers must be unique, each pulse may be
reported by at most one current-state section, every named pulse must have a record file, and the
current-state sequence must be chronological. Negative controls feed it the measured
pre-reconciliation shape (three §13 sections) and assert it reddens.

It is executed by `.github/workflows/programme-register-integrity.yml`, which is part of this move
because `grep -rn "docs/programme" .github/workflows/` matched **nothing** at `3716ef77` — a change
to this file ran no gate at all, which is how both defects survived seventeen pulses. That gate is
itself judged by `tests/test_programme_register_ci_wiring.py`, which requires it to execute the
guard, select it, select `docs/programme/**` for **each** declared event, select itself, be
dispatchable, and be able to fail; two live controls on the real workflow redden it and the file
restores byte-identically.

**Measured and NOT repaired — pre-existing duplicate headings.** `main` already carries duplicates
from earlier appends: **§0.4** (pulses 33 and 34), **§7** and **§8** (two each), and §1 and §9 were
never used. Renumbering those would rewrite section numbers other pulses chose, which this pulse is
not authorised to do; the guard instead pins them as a fixed known set and fails on any *new*
duplicate.

**What this does not claim.** No merge, no deployment, no data mutation, no credential change, no
acceptance. Closing the 13 redundant record-only heads (#867–#879) and dropping the register hunk
from #863–#866 are **human** actions: this append makes them mergeable, it does not merge them. G5
CI at this head is unread at the time of writing. Both product `main`s stay red until a human merges
media #20 and farm #14 — a green repair is not a repaired pipeline.
## 29. Current authoritative state — measured by pulse 65 (2026-12-30)

Appended at end-of-file so this record composes by union with the other open record PRs. Sections
0.1–0.6 and 11–12 are left byte-identical as the measurements those pulses took. It is numbered 29
rather than 13 because **#880 already carries §13–§28** for pulses 47–63; a copy based on `main`
stops at §12, so the gap 13–28 on `main` alone is the register-currency defect §0.2 records, not an
omission here. The composition with #880 was measured, not assumed
(`evidence/pulse-65/composition-with-880.txt`).

| Repository | `main` | Open drafts | Node in this pulse |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `3716ef77` | **18** (#863–#880) | this record PR is the nineteenth |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **6** (#20–#25) | untouched |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **9** (#14–#22) | untouched |

Re-read at pulse start with `gh api .../commits/main` and `gh pr list`, not carried from §12. Arkadia
`main` has not moved since pulse 46. Both product `main`s are still red and both product queues are
still entirely unmerged. **Every pulse-46 blocker that named a specific Arkadia PR is now closed**:
#852 (F-1), #856 (F-1b), #855, #857, #858, #860 and #861 all merged, so §12's rank-1 blocker and its
"12 open drafts" figure are both superseded by this section.

### The move (directive §F rank 5 — missing integration contracts, section E item 10)

Ranks 1 and 2 are closed or owner-reserved, rank 3 is blocked on human merges (#20, #14), and rank 4
is **occupied** — #863–#866 between them touch `platform_workspace_router.py`,
`platform_task_entity.py`, `platform_entity_envelope.py`, `platform_organisation_entity.py`,
`organisation_workspace_manager.py`, `platform_project_entity.py` and the four OpenAPI/foundation
test files, so a new universal-entity slice would be a competing branch on the same files. Rank 5's
contract lane is free.

**Finding — both adapters declared a contract version the platform never read.** Their derived
manifests list `X-Arkadia-Contract-Version` in `request_headers`, and at `3716ef77`
`grep -rn "Contract-Version" --include=*.py solspire/ api/ kernel/` returned **zero matches**. A
caller written against version 1 and a caller written against a future version 2 were therefore
indistinguishable: the platform answered both in the version-1 shape, and neither could discover the
mismatch. That is precisely what section E item 10 forbids.

**Finding — the oracle that exists to catch it could not.** `check_declaration` judged endpoints,
error-envelope paths and installation states, all derived from the platform, but for headers it
required exactly one — the correlation header. Deleting the contract-version header from a manifest
produced **zero findings** on `main` (measured, `evidence/pulse-65/pre-repair-measurement.txt`).

**What pulse 65 established** (detail in [`pulses/PULSE-65.md`](pulses/PULSE-65.md)):

* `solspire/platform_contract.py` gains `CONTRACT_VERSION_HEADER`, `CONTRACT_REQUEST_HEADERS` (the
  single declaration of the headers the contract reads), `served_contract_version()` (derived from
  `platform_product_registry.CONTRACT_VERSION`), `declared_contract_version()` and
  `contract_version_refusal()`, plus the negotiation check inside `PlatformContractRoute`. A caller
  that declares an unserved version receives **409 `CONTRACT_VERSION_UNSUPPORTED`** in the section-6
  envelope, with `X-Request-Id` echoed, **before the handler runs**. A caller that declares nothing
  is served, so every existing caller keeps working. The same machine code as the registry's
  install-time refusal, so a client branches on one code wherever the mismatch surfaces.
* **No router file was edited.** `PlatformContractRoute` is already the platform router's
  `route_class` (`platform_workspace_router.py:36`), which is what made rank 5 reachable while rank 4
  is occupied.
* `solspire/platform_adapter_conformance.py` derives its header requirement from
  `CONTRACT_REQUEST_HEADERS` instead of hardcoding the correlation header, so omitting a header the
  platform reads is now `CONTRACT_HEADER_ABSENT` (`CORRELATION_HEADER_ABSENT` is retained for the
  correlation header, preserving the existing vocabulary). Both committed manifests declare both
  headers and remain conformant — the repair added a requirement the products already meet.
* `tests/test_platform_contract_version_negotiation.py` (26 nodes) judges the negotiation
  behaviourally over the real router, including that a refused caller cannot mutate, that the refusal
  never invents a route, and that a caller declaring no version still meets the identity boundary
  first. `.github/workflows/platform-adapter-conformance.yml` selects it in both `paths` filters and
  executes it in a new step.

**One test-side pin was updated, not deleted.** `test_control_missing_correlation_header` dropped both
contract headers and asserted a single code, because one header was all the oracle judged. It now
asserts both, and its comment records that the single-code expectation *was* the defect.

### Measured

| Measurement | Result |
| --- | --- |
| The new guard | **26 passed** |
| The whole conformance lane (6 files) | **140 passed, 1 skipped** |
| Generic CI invariants + gate selection (4 files) | **373 passed** |
| `tests/architecture` | **11 passed** |
| CP10 mutation boundary on the new paths | **PASS**, exit `0` |
| Live control A: negotiation removed from the real module | **8 failed, 18 passed**, restored byte-identically (`sha256 de780bab…`) |
| Live control B: oracle reverted to correlation-only | **2 failed, 55 passed**, restored byte-identically (`sha256 d81d7c46…`) |

**Full-suite regression, attributed by node identity.** Both trees run in this sandbox, same command,
same dependency set:

| Tree | Result | Failing/error nodes |
| --- | --- | --- |
| `main` `3716ef77` (detached worktree) | 15 failed, **6450** passed, 33 skipped, 2 xfailed, 1 error | **16**, `sha256 dd1dbfd5…` |
| this branch | 15 failed, **6476** passed, 33 skipped, 2 xfailed, 1 error | **16**, `sha256 dd1dbfd5…` |

`comm -3` is **empty**. The `+26` is attributed by `--collect-only` — the new guard's 26 nodes — and
no workflow file was added, so the generic workflow-scanning suites gained nothing by construction.
The three pre-existing failures that could plausibly have been caused by this change (the two OpenAPI
boundary pins and the foundation-acceptance row pin) were re-measured **on `main` before the repair**
and fail identically there.

### What has NOT changed

Both product `main`s are still red and #20 / #14 are still unmerged, so nothing is `DELIVERED`.
CONTRACT-01 and CONTRACT-02 remain unratified. G6's deployed leg is unmeasured for both products,
Firebase token-signature verification remains BLOCKED, and G7–G10 are open. No product adapter was
re-derived. **No gate was closed, no merge was executed, no deployment, no data mutation and no
acceptance is claimed.** A declaration is not an enforcement, and a transport rule is not an
entitlement.
## 30. Current authoritative state — measured by pulse 66 (2026-12-30)

Sections 0.1–0.6, 11 and 12 are left untouched as the pulse-05/31/32/34/35/37/46 measurements; this
section is the newer reading and supersedes them where they disagree. The identifier is **30** and
not **13** deliberately: pulses 47, 48 and 52 each authored `## 13.` (measured; reconciled by pulse
64 on an unmerged head), and pulse 65 claims `## 29.`. Claiming `13` here would have added a fourth
collision, and claiming `29` would have collided with a head that is already open. `30` is the next
identifier no open head claims.

| Repository | `main` | Open drafts | Measured CI on `main` |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `3716ef77` | **19** (#863–#881) | 18 `success`, 2 `skipped` |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **6** (#20–#25) | `Typecheck, lint, tests, build` **failure**, `validate` **failure** |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **9** (#14–#22) | `validate-and-test` **failure**, `validate` **failure** |

**Two corrections to §12.** The Arkadia queue is **19**, not 12, and **every** pulse-46 blocker that
named a specific PR is now closed (#852, #855, #856, #857, #858, #860, #861, #862 all merged). What
remains is the product pipelines, red because their repairs are still unmerged — and both product
queues are **stacks**, not sets: media #21→#20→#22→#23→#24→#25 and farm #15–#21 on #14. Merging a
repair without the heads stacked on it strands them.

**What pulse 66 established (detail in [`pulses/PULSE-66.md`](pulses/PULSE-66.md)).** Directive
section E item 8 requires "failure isolation" to be proven. Section 9 of CONTRACT-02 already pinned
state independence; nothing measured what the platform returns *when it fails*, and the answer was a
`text/plain` "Internal Server Error" with **no machine code and no correlation id**. An adapter
therefore could not satisfy section 8 item 7 (never turn *unavailable* into an empty success), and an
operator could not correlate one product's failure with anything — so "the platform failed for
product A" and "the network failed before the platform" were indistinguishable. `PlatformContractRoute`
now carries an `INTERNAL_ERROR` clause **last** in its catch chain: every failure that already has a
documented code keeps it, the exception message is logged and never published, and the envelope stays
scoped to the platform prefix.

Measured: the new guard **19 passed**; the lane and generic CI invariants **446 passed / 1 skipped**;
the operational proof **12/12 PASS** for Media OS at `df3dd60d` and **14/14 PASS** for Farm OS at
`f8e10472`, each including the new `platform.failure_isolation` scenario with a caller-supplied
correlation id. A live negative control — the repair clause removed from the real module — reddens
exactly the six envelope nodes (**6 failed, 13 passed**) and restores byte-identically
(`sha256 1cfdb2a3…`). The thirteen that stay green are the isolation assertions: **that half of the
guard proves a property that already held**, and reporting the whole file as a repair would overstate
it.

**Composition, measured rather than assumed.** This branch merges `#881` with **zero conflicts** and
the composed conformance lane reads **117 passed**; it merges `#880` with **zero conflicts**. `#880`
and `#881` **conflict with each other** on this file's tail — both append a section at end-of-file —
so the tail is now a three-way append whose only correct resolution is a union. That is the structural
defect pulse 64 recorded, still open on `main`.

**What has NOT changed:** CONTRACT-01 and CONTRACT-02 remain unratified, so no deliverable can be
`ACCEPTED`; no audit row is written for a failed operation, so failure auditability is a recorded gap;
`P`'s role and resource policy are product-owned and proven nowhere here; G6's **deployed** leg is
unmeasured for both products and Firebase token-signature verification remains BLOCKED; G7, G8, G9
and G10 are open. No gate was closed. A guard is not a capability, and a merge is not an acceptance.
## 31. Current authoritative state — measured by pulse 67 (2026-12-30)

Section 12 (pulse 46) is left untouched as its own measurement. This section supersedes it where
they disagree. It is numbered **31** rather than 13 because thirteen is the most contested number
in this register: at the time of writing, **five** open drafts each claim `## 13.` (#863, #864,
#868, #880), one skips to `## 29.` (#881) and `## 28.` is claimed by nobody. Adding a sixth §13
would have deepened a defect that a sibling draft (#880) exists to repair. The numbering is
congested, not resolved — resolving it is #880's bounded move, not this pulse's.

| Repository | `main` | Open drafts | Measured CI on `main` |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `3716ef77` | **20** (#863–#882) | 18 `success`, 2 `skipped`, **0 failure** |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **6** (#20–#25) | `Typecheck, lint, tests, build` **failure**, `validate` **failure** |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **9** (#14–#22) | `validate` **failure**, `validate-and-test` **failure** |

**Three corrections to §12.** The Arkadia draft queue is **20** deep, not twelve. The product
queues are **6** and **9** deep, not one each. And both product `main`s have been red for the whole
interval: no product-side acceptance evidence has been producible since pulse 46, whatever any draft
head reports.

**What pulse 67 established (detail in [`pulses/PULSE-67.md`](pulses/PULSE-67.md)).** Both product
default branches fail their own typecheck, and the reason the repairs had not landed was
misdiagnosed. Farm `main` `f8e10472` fails `tsc` with **4 errors** in
`scripts/arkadia-integration-proof.ts`; all nine drafts branch from that base; `#14` repairs exactly
those four. Measured: `main` 4 errors, `main + #14` **0**, `main + #21` **4** (byte-identical),
`main + #22` **4** (byte-identical). **`#21` and `#22` are not defective on their own account —
they inherit the base defect.** The register previously read the product repairs as "green on their
own heads"; that held for `#14` and `#20` and not for `#21`/`#22`.

The nine Farm drafts now compose into one head, `4a37927` (branch `compose/farm-queue-01`, PR
rhema-farm-os#23). `#14` → `#21` merges cleanly and **every intermediate state typechecks**; only
`#22` conflicts, adjacently rather than contradictorily, on the two independent helpers
`withOrgWideRows` (read scoping, from `#21`) and `resolveRecordDivision` (write stamping, from
`#22`). Both are kept; creation sites take `#22`'s, which is a strict superset of `#21`'s inline
guard.

**Two defects exist only in the composition, and neither is visible on any branch.**
(a) `#22`'s `Actor` fixtures predate `#19` making `orgId` required — three type errors, repaired by
completing the fixtures. (b) **Five sibling suites bypass the database guard `#21` introduces.**
`#21` adds a guard that derives its domain from the tree at test time and requires every destructive
database operation to go through `src/lib/db/safety.mjs`; five drafts each added an atomicity suite
that runs `prisma migrate reset --force` directly, and each was green because the guard did not
exist when it was branched. This is the recorded composition-hazard class: **a content-derived
domain cannot be validated by the branch that adds a member to it, only by the composition.** All
six suites now route through the guard, and the guard's liveness assertion requires its named users
rather than enumerating them, so an adoption no longer reddens it while a dropped import still does.

Media OS needed no reconciliation: its six drafts are a **linear stack** (`#20` → `#25`, tip
`1e78466a` contains all six). Media `main` `df3dd60d` fails `tsc` with **38 errors**; the stack tip
is **0**. Media needs a merge order, not a repair.

| Tree | `tsc --noEmit` | `test:unit` | `test:atomic` (real PG 17) | `test:acceptance` |
| --- | --- | --- | --- | --- |
| Farm `main` `f8e10472` | **4 errors** | 144 passed | not reachable (base does not typecheck) | not reachable |
| Farm composed `4a37927` | **0 errors** | **242 passed** | **149 passed** | **24 passed** |
| Media `main` `df3dd60d` | **38 errors** | not measured | — | — |
| Media stack tip `1e78466a` | **0 errors** | — | — | — |

`test:e2e` and `test:backup` were not run in this sandbox (they need the Next build and a backup
target). CI on the composition head is the authority for those and had not completed at time of
writing — read it before relying on this section.

**What has NOT changed.** No merge was executed; all **35** open drafts across the three
repositories remain drafts, and every one is a human merge decision (GOV-03/GOV-04: a draft must be
made ready by its owner). No deployment, no production data access, no acceptance. `G6`'s deployed
leg, `G7`, `G8`, `G9` and `G10` are open for both products. CONTRACT-01 and CONTRACT-02 remain
unratified, so no deliverable can be `ACCEPTED`. **No gate was closed.** A green composition head is
not a repaired pipeline, and a repaired pipeline is not an acceptance.

**Highest-priority eligible next move.** Compose the Arkadia 20-head queue (#863–#882) and measure
whether `main`'s green state survives it — the precedent is pulse 45 (#861, ten heads, 25/25
green). The risk this pulse demonstrates is that twenty content-derived guards have landed in
twenty branches, so the composition is where their interactions become visible.

---

## 32. Current authoritative state — measured by pulse 70 (2026-12-31)

| Repository | `main` | Open drafts |
| --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `3716ef77` | **23** (#863–#885) |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` — `validate` and `Typecheck, lint, tests, build` **failure** | **6** (#20–#25) |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` — `validate` and `validate-and-test` **failure** | **10** (#14–#23) |

`main` is **23 pulses behind**. Pulse 69 measured that the queue does not compose by append. This
pulse composed it and measured the result.

**The queue composes into a tree that passes the gates `main` is red on.** 204 of 231 head pairs
conflict, every one on this file. With a resolution keyed on section identity rather than position,
**22 of 22 heads compose with 0 unresolved**, the two red gates report **95 passed**, pulse 64's
register guard reports **12 passed**, and the full suite reports **12 failing/error nodes against
`main`'s 16 — with zero nodes introduced**. Three of the four differences are genuine repairs; the
fourth (`test_forge_openapi_security_boundary`, `429 == 403`) is a rate-limiter ordering artifact that
passes in isolation on both trees and is **not** claimed as a repair.

**Two composition-only defects were found.** Neither could be observed by any single branch.

**D1, repaired.** Pulse 69's `## 0.2.1` heading carried `measured by pulse 69`, which pulse 64's guard
reads as a current-state section, so it sat out of chronological order — failing **only** in
composition. The attribution moved into the section's first line and the superseded literal is kept
verbatim in the body. The measurement is unchanged.

**D2, recorded, content restored here.** Pulse 64's §0 reconciliation is **not** content-preserving:
12 lines of pulse 47's §0 account appear nowhere else in the reconciled register. The detail survives
in full in `pulses/PULSE-47.md` on the same head, so this is a register-summary loss, not a loss of
programme evidence. Restored verbatim below. Pulse 64's authored §0 is deliberately **not** rewritten:
which account of §0 is canonical is an owner decision. The composition resolver now fails closed on
this shape, so it cannot recur silently.

### Content restored from pulse 47's §0 account (dropped by the pulse-64 reconciliation)

> **One pre-existing defect was repaired, one was recorded.** The OpenAPI boundary inventory pinned
> **392** operations while the fixture already carried **399** and `main` serves 399, so
> `tests/test_openapi_boundary_determinism.py` and `test_openapi_security_production_contract.py` were
> red on `main` before this change. It was repaired here because this pulse adds twelve operations the
> pin exists to adjudicate: **12 entries added, 0 changed, 0 removed** (all `firebase_bearer`), the
> literal moved `392 → 411`, and the fixture diff is additions-only. Both suites pass, and the
> `security-metadata` check is no longer red on that surface. The matrix's evidence-name defect was
> also repaired, by delegation rather than restatement: one node in the foundation module drives
> `tests/test_platform_recovery_drill.py`'s own extractors, with a live negative control (an invented
> `R-99` procedure in the runbook reddens exactly that node; the runbook restored byte-identically).
> The reason was the gate, not tidiness — on the first CI run the failing matrix step left the new task
> step `skipped`, so the checkpoint had no CI evidence at all.

### What has NOT changed

No merge was executed. **39** drafts remain across the three repositories and every one is a human
decision (GOV-03/GOV-04). No deployment, no production data access, no credential change, no
acceptance. `main` is still red on the two path-filtered gates until something merges. Both product
pipelines are still broken (#20, #14 unmerged). CONTRACT-01 and CONTRACT-02 remain unratified, so no
deliverable can be `ACCEPTED`. **No gate was closed.**

### Merge order, derived

`#885` (mid-file insert) → `#880` (the single reconciled copy of §13–§28) → `#863`–`#879` (their own
§13/§16 blocks are then superseded, not duplicated) → `#881`–`#883` (§29–§31 must land after §28).
**`#884` is not in this order**: it pins the 392-operation inventory the queue has already moved past
(415 operations), so merging it moves a pin backwards. Its one unique contribution — one count literal
instead of two — is not carried here and is a separate bounded slice.

### Highest-priority eligible next move

Re-slice `#884`'s unique contribution onto this branch and read this branch's CI. Do not open a
competing composition head.
## 12.1 Current authoritative state — measured by pulse 71 (2026-12-31)

Section 12 is left untouched as the pulse-46 measurement. This section is subordinate to it
(§12.1, not §13) on purpose: the open queue's branches carry §13–§32, and introducing another §13 on
`main`'s line would manufacture exactly the duplicate-identifier composition defect that pulse 70
had to build a resolver for. A section number is not worth a conflict.

**This register on `main` stops at pulse 46 while the open queue reaches pulse 70.** That is the
standing defect pulse 31 already recorded, now 24 pulses deep: records 47–70 exist only on unmerged
branches, and `#886` (`prog/pulse-70-queue-integration-and-register-serialization`) carries the
newest copy. Reading `main` therefore tells you about pulse 46, not about the programme.

| Repository | `main` | Open drafts | Measured CI on `main` |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `3716ef77` | **24** (#863–#886) | 18 `success`, 2 `skipped`, 0 `failure` — **and misleading**: the two gates that are red did not run at this revision |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **6** (#20–#25) | `Typecheck, lint, tests, build` **failure**, `validate` **failure**; repair #20 unmerged |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **10** (#14–#23) | `validate` **failure**, `validate-and-test` **failure**; repair #14 unmerged |

**What pulse 71 established** (detail in [`pulses/PULSE-71.md`](pulses/PULSE-71.md)). `main` was red
on its **own** gate pins, and had been since `3f117dff` / `f02eda54`. Two OpenAPI gates asserted a
`392`-operation inventory while the adjudicated fixture held `399` and matched the live app exactly —
the literal was duplicated in two files, so neither gate could tell that the pin it disagreed with
was its own stale copy. The inventory size is now derived from the single fixture. Separately,
capability row 14 listed `test_a_documented_recovery_procedure_is_executed`, a name that appears in
exactly one commit and has **never** been defined in any tree: the matrix's honesty guard caught a
false progress claim, and the row is now bound to an assertion that actually executes the recovery
drill (`PASS` plus `declared == executed`).

Measured: three gate suites **77 passed** (was 3 failed / 73 passed); architecture **11 passed**;
CP10 boundary **PASS**; full suite `main` **14F/6450P/1E → 15 nodes** vs branch **11F/6455P/1E → 12
nodes**, `only on branch: 0`. Four negative controls, each restored byte-identically. The branch's
12-node set hashes to `ecabb0fd…`, byte-identical to pulse 70's composed-tree fingerprint — an
independent cross-check on both measurements, not a replacement for the composition.

Of `main`'s 12 remaining failures, **10 are environment-only** (`test_mission_lifecycle_adapter_contract.py`
needs `web/arkadia_console/node_modules/typescript`), **1 is the sovereign-reserved CE-01**
`weaver.autonomy` collision, and **1** (`test_ais_w2_living_gate_grove_handoff.py::test_no_firebase_persistence_in_gate`)
is genuine unowned tree debt. That last node is the next bounded move.

**What has NOT changed:** CONTRACT-01 and CONTRACT-02 remain unratified, so no deliverable can be
`ACCEPTED`; both product `main`s stay red until #20 and #14 are merged by a human; the #884/#885
queue-structure decision is the owner's; G5 is unmeasured for this branch until CI runs; G6's
deployed leg, G7, G8, G9 and G10 are open. **No gate was closed.** A repaired pin is not a repaired
pipeline, and a merge is not an acceptance.
## 12.2 Current authoritative state — measured by pulse 72 (2026-12-31)

Section 12 is left untouched as the pulse-46 measurement and §12.1 as pulse 71's. This section is
subordinate to §12 for the same reason §12.1 was: the open queue's branches carry §13–§32, and a
second §13 on `main`'s line would manufacture the duplicate-identifier composition defect pulse 70
built a resolver for. A section number is not worth a conflict.

**This register on `main` still stops at pulse 46 while the open queue reaches pulse 71.** The
standing defect pulse 31 recorded is now 26 pulses deep. Reading `main` tells you about pulse 46,
not about the programme.

| Repository | `main` | Open drafts | Measured CI on `main` |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `3716ef77` | **25** (#863–#887) | 18 `success`, 3 `skipped`, 0 `failure` — **and misleading**: the two gates that are red did not run at this revision |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **7** (#20–#26) | `Typecheck, lint, tests, build` **failure**, `validate` **failure**; repair #20 unmerged — **every one of the six pre-existing heads is 3/3 `success`**, so the stack is green and `main` is red |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **10** (#14–#23) | `validate` **failure**, `validate-and-test` **failure**; repair #14 unmerged |

**Correction to §12.1.** It records 24 open Arkadia drafts; the live count is **25**, because #887 is
pulse 71's own branch. A queue count taken while the pulse's own PR is open is off by one, in the same
direction, every pulse.

**The move §12.1 recommended was not eligible.** It named
`test_ais_w2_living_gate_grove_handoff.py::test_no_firebase_persistence_in_gate` as "the one genuine
unowned tree-debt node on `main`". The node's own docstring says the opposite — it is a
**proxy-invalidation awaiting a sovereign decision**, deliberately left failing, because re-pinning it
would loosen a persistence boundary. It is `HUMAN_AUTHORITY_REQUIRED`, not unowned debt. A
recommendation to repair it would have been an agent widening a governance boundary.

**What pulse 72 established** (detail in [`pulses/PULSE-72.md`](pulses/PULSE-72.md)). Media OS
domain 11 — *reporting and analytics* — could report *how many* and not *which way*: every figure on
`/reports` was one window aggregate, so `published: 3` could not distinguish a recovering month from a
collapsing one, and the domain carried **no test at all**. It now carries a time series: a pure
bucketing module (`src/lib/domain/report-series.ts`) that assigns each instant by the institution's
calendar day and compares the window's second half with its first, five measures wired into the read
model, and a **Momentum** card on `/reports`. Two rules are pinned by tests rather than by prose: a
bucket boundary is the institution's day and not UTC's, and a window with no observations in its first
half reports `UNKNOWN` with a null percentage rather than `FLAT 0%`. The series is not a second
opinion — each measure's total is asserted equal to the aggregate it explains, to the sum of its
buckets, and to the sum of the trend's two halves.

Measured at `1e78466a` → `eb494e07`: suite **331 → 349 passed** (28 → 30 files, exactly the 18 new
nodes), `tsc` and `eslint` clean, production build `exit=0` with `/reports` emitted, four negative
controls each reddening exactly their intended nodes. A fifth attempt at a control was a
non-terminating loop that OOMed instead of failing and was replaced; a control that hangs is not a
control, and that is recorded rather than quietly re-run.

**The measurement that decided the domain was not the register's table.** §20.1 records Media at
11 PRESENT / 2 PARTIAL; the deciding facts were that domain 10 is closed by #25's transport, domain 11
is claimed by no open head, and `tests/integration/` held no `reports.test.ts` at all. A stale audit
is not a conservative audit, and a table is not a gap list.

**CI at the submitted head was read, not inferred.** Media #26 `eb494e07`: `validate` **success**;
`Typecheck, lint, tests, build` **failure** at the last step, `Production build`, on a build-time
`next/font` fetch of Google Fonts (`TypeError: Cannot read properties of null (reading '1')` in
`@next/font/dist/google/loader.js`). Every earlier step in the same job passed, including the 349
tests. Classified **NOT ATTRIBUTABLE**, on three measurements: the failing file
(`src/app/layout.tsx`) is untouched by the diff; the base tree `1e78466a` fails the same step when the
CDN is unreachable (reproduced locally, then restored); and Vercel is `failure` on the base **and** on
`main`, so the second builder's red is pre-existing. Re-run once, not until green — identical failure.
**One leg is left unmeasured rather than assumed:** whether the base would also fail this job on the
runner *today*. `ci.yml` has no `workflow_dispatch`, and no control PR was opened to force it. The
bounded repair — self-host the two families with `next/font/local` — is proposed, not performed, and
is the recommended next move ahead of the domain contract, because that one external fetch is the only
check standing between the Media queue and a green build gate.

**What has NOT changed.** CONTRACT-01 and CONTRACT-02 remain unratified, so no deliverable can be
`ACCEPTED`; both product `main`s stay red until #20 and #14 are merged by a human; every Arkadia
draft is still unmerged; the `#884`/`#885` queue-structure decision is the owner's; G6's **deployed**
leg, G7, G8, G9 and G10 are open. **No gate was closed.** A trend is not a forecast, and a green
branch is not a delivered product.
## 12.3 Correction and extension — measured by pulse 73 (2026-12-31)

> **Append-only.** Nothing above this line is rewritten. Subordinate numbering (`12.3`) rather than a
> new `## 13`-line section, because the open queue already carries `§13`–`§32` and a second
> `§13` on `main` would manufacture the duplicate-identifier composition defect pulse 70 built a
> resolver for. `§12.1` and `§12.2` live on `#887` and `#888`; this section composes by union.

### 12.3.1 Three inherited claims were wrong

| Claim | Re-measured | Correction |
| --- | --- | --- |
| Pulse 46 is the latest; the queue is 12 drafts `#851`–`#861` | `gh pr list --state open` | Pulse 46 **merged** as `#862` (`3716ef77`). The queue is **26** drafts `#863`–`#888` — pulses 47–72 |
| `main` is green | `commits/<full sha>/check-runs` | 18 success / 2 skipped / **0** failure, **and** `main` is red on **3 of its own gate nodes**. Both OpenAPI gates are path-filtered and `3716ef77` selected neither, so an absent run reads like a pass. Repair `#887`, unmerged |
| Media OS `main` is red | `tsc --noEmit` locally | Confirmed — 40+ `TS2305`. The `#19` merge discarded the distribution schema and validators. `#20` repairs it; this pulse verified `#20`'s head is `tsc` **exit 0** |

### 12.3.2 The measured `main` baseline, fully classified

`14 failed, 6451 passed, 33 skipped, 2 xfailed, 1 error` — 15 failing/error nodes, `sha256 5516f9b4…`:

* 1 CE-01 collection error (`weaver.autonomy`), sovereign-reserved;
* 1 F-01 `test_no_firebase_persistence_in_gate` — a **sovereign decision**, not stale drift;
* 10 `test_mission_lifecycle_adapter_contract.py` — environment-only (`web/arkadia_console/node_modules`);
* 3 gate nodes repaired by `#887`.

No node on `main` is unowned tree debt. `main`'s red set is fully classified.

### 12.3.3 DELIVERABLE 2 — the Media OS domain table is now executable, and two of its numbers were wrong

Media OS carried **no** `tests/acceptance/` directory, so §I item 2 had no artifact and the domain
table below could not notice work that landed after it was written. `church-media-os#27` adds a
thirteen-domain contract that resolves each state from the tree at test time.

| Tree | Tally |
| --- | --- |
| Media tip `eb494e07` | **13 PRESENT / 0 PARTIAL / 0 ABSENT** |
| Media `main` `df3dd60d` | **7 / 3 / 3**, exit 1 — domains 3 and 8 below their audited floor |

The `main` result is the `#19` merge loss expressed as a **regression below the audited floor**, with
the missing models, services, actions and tests named. Repairs are on the unmerged `#23` and `#24`.

**Two corrections to the DELIVERABLE 2 table above:**

1. Its prose summary reads *"6 PRESENT, 3 PARTIAL, 3 ABSENT"*. `6 + 3 + 3 = 12`, and the table has
   **thirteen** rows; **four** of them are `PARTIAL` (3, 8, 11, 13). The correct audited tally is
   **`6 / 4 / 3`**. The summary is off by one `PARTIAL`.
2. Domain 4 (editorial calendars) is recorded above as `ABSENT`. It measures **`PRESENT`** on
   `main` today — `EditorialEntry`, `src/lib/domain/editorial.ts`, `editorial-window.ts`,
   `src/app/actions/editorial.ts`, and two tests. The audit was measured at `f53fe438` and work
   landed after it.

Both are now pinned by test rather than by prose: `AUDITED_TALLY` is **derived** from the thirteen
rows so the tally and the table cannot disagree, and `REGISTER_STATED_TALLY` keeps the prose value
verbatim so the discrepancy stays visible and falsifiable.

**G5 is `NOT CLAIMED`.** At `church-media-os#27`'s head `9977ba78`, `validate` passes but
`Typecheck, lint, tests, build` fails — after reaching `Production build`, so typecheck, lint and the
suite all passed and only `next build` failed on a `next/font` Google-Fonts loader error. The base head
`eb494e07` carries the **identical** failure in run `52901461303` without that commit, so it is not
attributable to the change. Measured across the stack, `#20`–`#25` are **success** on that job and
`#26` is **failure** — which corrects pulse 72's claim that all six pre-existing Media heads were
green, and means `#26` carries an unowned rank-3 build defect that no open head repairs.

**`13/13` is `TESTED`, not `ACCEPTED`.** `PRESENT` means a model, a server path and a test resolve
under the programme's own definition carried from the pulse-05 audit. It is not a statement about
product quality, no authorised human exercised a workflow against representative data (G7), and no
deployed Media OS origin was contacted (G6's deployed leg).

### 12.3.4 Queue state, measured at the end of pulse 73

| Repository | `main` | Open drafts |
| --- | --- | --- |
| Arkadia | `3716ef77` | **26** (`#863`–`#888`) |
| church-media-os | `df3dd60d` | **7** (`#20`–`#26`) + `#27` |
| rhema-farm-os | `f8e10472` | **10** (`#14`–`#23`) |

The Media PRs are a **seven-deep stack** (`#20`→`#26`); `#27` stacks on `#26` because a branch off a
`main` that does not typecheck cannot produce a trustworthy verdict.

### 12.3.5 Next eligible bounded move

§F rank 3 remains the highest-ranked blocker and remains **BLOCKED on human merge** (`#887`, media
`#20`, farm `#14`). Ranks 1 and 2 are owner authority; 4 and 5 are claimed by open heads. The next
eligible move is the **Farm OS counterpart** of this contract: Farm OS has `domain-contract.ts` but
no regenerable report, and its audited 15-domain tally has never been re-measured against the tree
the way Media's now is.

## 12.74 Current authoritative state — measured by pulse 74 (2026-12-31)

Sections 0–12.3 are earlier pulses and are left untouched. This section is the newest reading and
supersedes them where they disagree. It is numbered by **pulse**, not by position, so it cannot
collide with a sibling head's `§12.N` while the register remains a union-merge target.

| Repository | `main` | Open drafts |
| --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `3716ef77` | **27** (`#863`–`#889`) |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **8** (`#20`–`#27`) + `#28` |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **10** (`#14`–`#23`) |

### 12.74.1 The Media build gate was nondeterministic, and that is a defect in its own right

`src/app/layout.tsx` loaded Inter and Newsreader through `next/font/google`, which downloads the font
CSS and files from `fonts.googleapis.com` **during `next build`**. `#20`–`#25` passed, `#26` and `#27`
failed on `Typecheck, lint, tests, build`, and the diff `#25`→`#26` contains **no font change** — so
the failure was neither attributable to the commit nor absent from the tree. Pulse 73 compared `#26`
against `#26` and concluded "not attributable"; that comparison cannot discriminate, because it is the
same tree.

A gate that passes or fails on the build runner's reachability of a third party is worse than a
deterministically red one: a green run is then evidence of nothing, which defeats the programme's own
rule that a green check is not a proof.

### 12.74.2 The repair, measured with the font hosts blocked

Same machine, same commit `9977ba78`, `fonts.googleapis.com` and `fonts.gstatic.com` resolving to
`127.0.0.1`:

| Tree | `next build` |
| --- | --- |
| base `9977ba78` | **exit 1** — ``Failed to fetch `Inter` from Google Fonts`` |
| `church-media-os#28` | **exit 0** — `Compiled successfully`, both assets emitted from the repo |

Fonts are vendored as the `latin` subset variable woff2 files that `subsets: ["latin"]` already
selected, so families, CSS variables and `display: "swap"` are unchanged. `tests/unit/font-build-determinism.test.ts`
(4 nodes, one a control) fails if any source file imports `next/font/google` or if a declared font is
missing or not a woff2. Suite measured against a disposable `postgres:17`: base **31 files / 361
tests**, head **32 / 365** — exactly the new guard. Guard control: pre-repair `layout.tsx` reddens
**3 of 4** nodes; restored byte-identically.

### 12.74.3 Two unowned deterministic pipeline defects, recorded for selection

* **Farm `#23` `validate`** is red on its own head while `validate-and-test` is **green** on the same
  head. The log reads `FATAL: database "rhema" does not exist`: the job's PostgreSQL service is
  created under a different database name than its `DATABASE_URL`. Deterministic, one workflow file,
  and it is on the composition head a human would merge.
* **Farm `#21` and `#22`** are red on both jobs on their own heads, while `#14`–`#20` are green.
  Unowned.

### 12.74.4 What has NOT changed

`main` is **28 pulses behind** the programme: pulses 47–73 exist only on unmerged branches, and pulse
70 measured **204 of 231** head pairs conflicting on this file. This section is an additive append,
not a reconciliation; the defect is stated rather than resolved. CONTRACT-01 and CONTRACT-02 remain
unratified, so no deliverable can be `ACCEPTED`; no deployed origin was contacted (G6's deployed leg
unmeasured); no authorised identity exercised a product workflow (G7 open); G9 and G10 are open. **No
gate was closed.** A deterministic build is a precondition for trusting G5, not G5 itself.

---

## 12.75 Current authoritative state — measured by pulse 75 (2026-12-31)

Purely additive. No line an earlier pulse wrote is rewritten; where this section contradicts a
recorded claim, the contradiction is stated here and the older text is left standing.

### 12.75.1 Queue, re-read from GitHub

| Repository | `main` | Open drafts |
| --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `3716ef77` | **28** (`#863`–`#890`) |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **9** (`#20`–`#28`) |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **10** (`#14`–`#23`) + `#24` this pulse |

`main` has not moved since pulse 46, so it remains **29 pulses behind** the programme. Both product
`main`s remain red; their repairs (`#20`, `#14`) remain green and unmerged, so rank 3's two largest
instances stay BLOCKED on human authority.

### 12.75.2 A correction to §12.74.3 — the Farm `#23` `validate` failure was not a database name

§12.74.3 recorded that the job's PostgreSQL service "is created under a different database name than
its `DATABASE_URL`". Measured, that is wrong. `gh api .../actions/jobs/163512469137` shows steps 7, 8
("Create isolated migration validation database", "Apply and verify every checked-in Prisma
migration") and 9–13 **success**; the red step is **14, `npm run test:e2e`**. The
`FATAL: database "rhema" does not exist` lines are the service container's own
`pg_isready -U rhema` health probe (pg_isready defaults the database to the role name) interleaved
into the job log, and the health check passes.

The real failure is an assertion — `403 !== 201` at `tests/e2e/workflows.test.mjs:82` and `:130`.
`#22`'s `resolveRecordDivision` refuses a division-less record for a non-org-wide actor, and the e2e
suite created three products and one ingredient-stock movement with no `divisionId` as the Chief of
Operations. Both endpoints accept an optional `divisionId`, so the caller was stale, not the rule
over-broad.

Two consecutive pulses have now recorded a cause that a single additional read disproved (pulse 73:
"not attributable", by comparing a tree to itself; pulse 74: a workflow configuration error, from
container log noise). The lesson is procedural, not incidental: **read the failing step and its
assertion before naming a cause.**

### 12.75.3 What pulse 75 changed

| Change | Path (`rhema-farm-os`) |
| --- | --- |
| Four creation sites name their division (RAB, FEED, AQUA, FEED) | `tests/e2e/workflows.test.mjs` |
| Two assertions carry their response body instead of `403 !== 201` | same |
| Node **O**: the ownership rule observed over HTTP, both polarities, with "no row left behind" | same |

Measured locally against disposable PostgreSQL: typecheck 0, build 0, unit **242**, acceptance
**24**, atomic **149**, e2e **base 2 failed → head 16 passed**, backup **14** (client/server major
match required `postgres:17` in this sandbox; CI installs client tools explicitly). The base failure
was reproduced before any edit at the same node ids and line numbers CI reported.

Live negative control: `resolveRecordDivision` patched **at its definition** to drop the org-wide
check reddens **exactly one** node — the new one — with `201 !== 403`, and no other node moves. The
file was restored byte-identically (`sha256sum -c` → OK) and the suite returned to 16 passed.

### 12.75.4 What has NOT changed

No programme gate was closed. `main` is 29 pulses behind; CONTRACT-01/02 remain unratified, so no
deliverable can be `ACCEPTED`; no deployed origin was contacted (G6's deployed leg unmeasured); no
authorised identity exercised a product workflow (G7 open); G9 and G10 are open. Farm `#21` and
`#22` are red on their own heads and **no pulse has read their failing steps** — `#22` is expected to
be this same e2e defect, `#21` is not explained by it, and neither expectation is evidence.
This section is an append, not a reconciliation; the register's currency defect (§12.74.4) is
unchanged.

## 12.76 Current authoritative state — measured by pulse 76 (2026-12-31)

Purely additive. No line an earlier pulse wrote is rewritten.

### 12.76.1 Queue, re-read from GitHub

| Repository | `main` | Open drafts |
| --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `3716ef77` | **29** (`#863`–`#891`) |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **9** (`#20`–`#28`) |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **11** (`#14`–`#24`) |

`main` has still not moved since pulse 46. Measured at `3716ef77`: **19 `success`, 4 `skipped`, 0
failures** — so Arkadia's own pipeline is green; the programme's problem is the unmerged queue, not a
red `main`.

### 12.76.2 What pulse 76 measured

The composition oracle (`scripts/programme_queue_composition.py`, pulses 69–70) was last run at pulse
70 over **24** heads. Five heads (`#887`–`#891`) have landed since and nobody re-ran it. Re-run over
the **current 28-head queue** from `main` (with `#884` excluded, pulse 70's classification), it reports
**two unresolved conflicts**:

| Step | Head | Outcome | Conflicted |
| --- | --- | --- | --- |
| 23 | `#886` | UNRESOLVED | the register — expected: it *is* the reconciled head |
| 24 | `#887` | UNRESOLVED | the register **and** `tests/test_openapi_boundary_determinism.py` **and** `tests/test_openapi_security_production_contract.py` |

`#887`'s second and third conflicts are **not register appends**. They are a semantic collision: the
composed queue hardcodes the OpenAPI inventory size (`== 415`, the 399 → 411 → 414 → 415 route
growth) while `#887` derives it from the fixture (`len(live) == len(pinned)`). Two pulses independently
pinned the same number in the same two files.

**The resolution is mechanically determined, not a design choice.** The composed fixture holds
**415** operations and the live app composes **415**, so the derived form and the literal assert the
same number *on this tree*; the derived form is strictly better because it removes the duplicate
literal that reddened `main` from `3f117dff`. Resolution: take `#887`'s derived assertion, keep the
composed fixture. Proven by a negative control — swapping in `main`'s 399-operation fixture reddens
both gates with their own derived messages (`415 == 399`), and restoring the fixture byte-identically
(`sha256 b160e249…`) returns 5 passed.

### 12.76.3 The composed head

`prog/pulse-76-queue-composition-current` contains **all 30 open Arkadia heads** (`#863`–`#883`,
`#885`–`#891`; `#884` excluded). It is built as `#886` + `#887`–`#891`, so it strictly contains the
pulse-70 composition. Measured on that tree:

| Measurement | Result |
| --- | --- |
| `tests/test_openapi_boundary_determinism.py` + `tests/test_openapi_security_production_contract.py` | **5 passed** |
| `tests/architecture` + `test_programme_register_structure.py` + `test_programme_queue_composition.py` + `test_programme_register_ci_wiring.py` | **60 passed** |
| platform / programme / register / queue / gate / openapi selection | **1473 passed**, 1 failed, 1 error |
| register pulse coverage | every composed pulse 47–75 present (`#884` absent by construction) |

The one failure (`test_ais_w2_living_gate_grove_handoff.py::test_no_firebase_persistence_in_gate`) and
the one error (`tests/test_autonomy.py`, the CE-01 collection collision) are both pre-existing on
`main` and are recorded as such, not attributed to the composition.

### 12.76.4 What has NOT changed

**G5 is read, not assumed.** At head `6ab6d47734bee7c838534b08d28f08e75ed1adc1` all **23** check-runs are
`completed/success` and `mergeStateStatus` is `CLEAN` — read from
`commits/<full 40-char sha>/check-runs`, because an abbreviated SHA silently returns `total_count: 0`.
`console-contract` was `in_progress` on the first read and `success` on the second; it is green here, so
no intermittency is claimed. A green head is a precondition for a trustworthy merge and is not an
acceptance.

No programme gate was closed. CONTRACT-01/02 remain unratified, so no deliverable can be `ACCEPTED`;
G6's deployed leg is unmeasured; G7, G8, G9 and G10 are open. Both product `main`s remain red with
their repairs (`#20`, `#14`) green and unmerged. `#884` remains open and outside the composition, so a
human must decide it separately. A composition is not an acceptance.

## 12.77 Current authoritative state — measured by pulse 77 (2026-12-31)

Purely additive. No line an earlier pulse wrote is rewritten.

### 12.77.1 Queue, re-read from GitHub

| Repository | `main` | Open drafts |
| --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `3716ef77` | **30** (`#863`–`#892`) |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **9** (`#20`–`#28`) + `#29` this pulse |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **11** (`#14`–`#24`) |

`main` has not moved since pulse 46 and remains **31 pulses behind** the programme. Measured at `3716ef77`:
**19 `success`, 4 `skipped`, 0 failures** — Arkadia's own pipeline is green. Both product `main`s remain
red; their repairs (`#20`, `#14`) remain green and unmerged, so rank 3's two largest instances stay
BLOCKED on human authority.

### 12.77.2 A correction to §12.76 — the recommended next move was already satisfied

§12.76's next-move note proposed measuring the Media OS queue's composition "as a whole". Re-measured by
ancestry in a fresh clone, that work does not exist to be done: the Media queue is a **linear stack rooted
at `main`** (`main` is an ancestor of all nine heads, and `pr20 → pr21 → … → pr28` each hold), so `#28`'s
tree *is* the composition and its three check-runs are `success`.

Farm is **not** linear — `pr20 → pr21` and `pr21 → pr22` both fail ancestry, because `#21`/`#22` are
siblings off `main`, and `#23` is the composition head with `#24` on top. `#24` is fully green;
`#23`'s `validate` job is red. So on Farm the composition was real work that already happened at `#23`.

This is the second consecutive pulse whose recorded next move did not survive re-measurement. **A next
move written from prose rather than from an ancestry query is a guess** — query the stack before proposing
to compose it.

### 12.77.3 What pulse 77 changed

| Change | Path |
| --- | --- |
| 15 nodes: one Media OS production lifecycle composed across nine domains | `church-media-os/tests/acceptance/operational-workflow.test.ts` (new) |
| The media PR (draft, stacked on `#28`) | `church-media-os` **#29** |
| This record and the captured evidence | `docs/programme/` |

No production code changed. No workflow file changed: Media's `ci.yml` runs `npm test` → `vitest run`,
which selects `tests/acceptance/**` by construction, so the suite is executed by an existing gate. That
is deliberate — a guard no workflow executes is decoration, and here no wiring was needed.

Measured: file alone **15 passed**; full suite **365 → 380** with the delta fully attributed to the new
file; typecheck 0 errors; lint 0 problems; production build compiles. Two live negative controls planted
at their definitions redden the suite (the distribution version binding: exactly **1** node, the continuity
claim; the self-acceptance guard: the lifecycle cannot complete at all) and both files were restored
byte-identically (`sha256sum -c` → OK). Evidence: `evidence/pulse-77/`.

### 12.77.4 What has NOT changed

No programme gate was closed. `main` is 31 pulses behind; CONTRACT-01/02 remain unratified, so no
deliverable can be `ACCEPTED`; no deployed origin was contacted (G6's deployed leg unmeasured); the
acceptance identities are fixtures, not authorised operators (G7's human-identity leg open); G8, G9 and
G10 are open. Media `main` stays red until a human merges `#20`, and a green `#28` does not change that.
This section is an append, not a reconciliation; the register's currency defect (§12.74.4) is unchanged.

## 12.78 Current authoritative state — measured by pulse 78 (2026-12-31)

Purely additive. No line an earlier pulse wrote is rewritten.

### 12.78.1 Queue, re-read from GitHub

| Repository | `main` | Open drafts |
| --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `3716ef77` | **31** (`#863`–`#893`) + this branch |
| `Arkadia-Oversoul-Prism/church-media-os` | `df3dd60d` | **10** (`#20`–`#29`) |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `f8e10472` | **11** (`#14`–`#24`) + **#25** this pulse |

`main` has not moved since pulse 46 and remains **32 pulses behind** the programme. Both product
`main`s remain red; their repairs (`#20`, `#14`) remain green and unmerged, so rank 3 stays
BLOCKED on human merge.

**A disposition that looked anomalous and was checked.** Pulse 46's queue (`#851`–`#861`) is no
longer open while `main` has not advanced. `GET /pulls/<n>` reports `state=closed` **and**
`merged=true` for every one of `#852`–`#862`, and `#862`'s merge produced `3716ef77`. The absence
is therefore a merge, and F-1 / F-1b are closed on `main` at source level. "Not open and `main`
not moved" must not be read as "closed unmerged": that reading would have re-opened a rank-1
security slice that is finished.

### 12.78.2 What pulse 78 changed

| Change | Path (`rhema-farm-os`) |
| --- | --- |
| three enums + `AnimalCertificate`, additive | `prisma/schema.prisma`, `prisma/migrations/20270102120000_canine_certificates/` |
| seven pure decisions | `src/lib/canine-validation.ts` |
| service + `UNKNOWN`-honest read model | `src/lib/services/canine.ts` |
| three routes | `api/animals/[id]/certificates`, `…/[certificateId]/verify`, `…/canine-profile` |
| 16 unit nodes + 21 database nodes | `tests/unit/canine-certificates.test.ts`, `tests/atomicity/canine-certificates.test.ts` |
| domain 5 `PARTIAL → PRESENT`, floor 12 → 13 | `tests/acceptance/domain-contract.ts`, `domain-coverage.test.ts` |
| three audit actions registered | `tests/unit/audit-coverage.test.ts` |

**Farm OS domain table, re-measured: 13 PRESENT / 2 PARTIAL / 0 ABSENT**, derived from the
repository's own executable audit rather than from prose. Domain 5 (canine operations) closed;
domains **9** (workforce, roster, competencies) and **13** (reporting and forecasting, "no
forecast path at all") remain `PARTIAL` and are the next two product-owned slices.

The property implemented is the directive's own distinction: a **claim is not a confirmation**.
A recorded certificate is `PENDING` and never reads as current; only `asset:verify` may decide
it; the recorder cannot decide their own claim; `VERIFIED` and `REJECTED` are terminal; a
`PEDIGREE` or `REGISTRATION` claim cannot be verified without document evidence **and** the
registry's reference; and expiry is derived from the clock rather than stored. The read model
reports an absent claim as `UNKNOWN`, never as a negative — no pedigree certificate means the
pedigree is *unknown*, not that the dog has none.

### 12.78.3 Measured, and one control that changed the deliverable

Base `ea7d10c` → head `3769966`: typecheck **0** → **0**; unit **242 → 258**; acceptance **24**;
atomicity **149 → 170**; e2e **16**; production build **0**. Migration drift is **0**
`AnimalCertificate` statements (the remaining output is the pre-existing aquaculture
shadow-database churn pulse 57 documented).

Three negative controls, each applied at its rule's **definition** and restored byte-identically
(`sha256sum -c` → OK): C1 reddened exactly 2 nodes, C2 exactly 3, C3 **1 on its first run and 2
after repair**. C3's first run exposed that no database-level test pinned derived expiry — the
atomicity test asserted a *pending* row stayed pending, which is a different property. A lapse
test was added and C3 re-run. A control that only confirms is a control that was not looking.

Two further defects were caught by an existing guard: the audit-action inventory is derived from
**literal** audit actions, so a computed action would have hidden both decision events from it
(the service now emits two literals), and a draft *comment* containing that literal pattern was
reported as a phantom audit action — the same class pulse 57 hit. The comment was reworded, not
the scanner.

### 12.78.4 What has NOT changed

No gate was closed. `main` is 32 pulses behind; CONTRACT-01/02 remain unratified, so no
deliverable can be `ACCEPTED`; **six universal entities** (`Person`, `Asset`, `Resource`,
`Production`, `Event`, `Deliverable`) remain unbound — and this pulse records *why* rank 4 keeps
not being taken: each would need a platform-side store that does not exist, which is a CONTRACT
decision rather than a slice, and taking it would be scope expansion dressed as progress. No
deployed origin was contacted (G6's deployed leg unmeasured); the acceptance actors are fixtures,
not authorised operators (G7 open); G8, G9 and G10 are open. **G5 for Farm `#25` is VERIFIED
green** at head `3769966`: `validate` (`validate.yml`, 20/20 steps, carrying `test:atomic` and
`test:e2e`) and `validate-and-test` (`ci.yml`, 12/12) both `success`, 3/3 check-runs green, and the
new database nodes appear in the `validate` step log. Both runs were required to make that claim —
`ci.yml` runs only typecheck, unit and acceptance, so a green `validate-and-test` is silent about
the 21 database nodes. Farm `#25` is stacked on `#24` → `#23`, because a branch off a red `main`
cannot produce a trustworthy verdict. A merge is not an acceptance.
