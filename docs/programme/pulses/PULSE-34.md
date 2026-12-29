# Pulse 34 — the farm adapter is exercised against the running platform, not inferred from a manifest

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 34
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Farm OS integration (Deliverable 3 / M6), read-only leg
**Directive section J report:** section 8

---

## 1. Pulse-start re-verification

| Claim inherited from pulse 33 | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `f3c4a438` | `git ls-remote`, `git log -1` | **advanced** twice: `f3c4a438` → `d9985523` (PR #843, pulse 32, merged) |
| Arkadia holds **0** open drafts | `gh pr list --state open` | **stale** — **2** open: **#844** (pulse 33, draft, head `f3cf9d64`, `MERGEABLE`/`CLEAN`, **14/14** checks `success`) and **#845** (`perf/arkadia-one-schema-lock-and-session-hygiene`, not this programme, not touched) |
| Media OS `main` = `f53fe438`, 8 drafts | `git ls-remote`, `gh pr list` | **confirmed** — 8 drafts (#12–#19), #19 head `9a01f19a` |
| Farm OS `main` = `241ae03c`, 4 drafts | same | **confirmed** — #7, #11, #12, #13; #13 head `01cefe36` |
| Pulse 33 is the current bounded move | read #844's body and evidence | **confirmed complete** — it merged nothing, and its own recorded next action is this pulse |

Pulse 33 had already executed its bounded move (the farm envelope declaration) and its CI was green at
the exact head, so this pulse did not re-open it and did not duplicate it. **No competing branch was
created for pulse 33's work.** #845 is a separate performance lane and is untouched here.

## 2. Move selection

Directive §F ranking applied to the blockers as measured:

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Non-human caller identity, entitlement source, rate-limit policy unratified | No — owner decision |
| 2 | CONTRACT-01/02 unratified | No — owner decision |
| 3 | Verification pipelines — the operational proof's guards were executed by **no** workflow | **Yes, and repaired** |
| 4 | Universal entity projections (project / task / approval) | Needs a design decision |
| 5 | Integration contracts — farm's read-only leg **unmeasured** | **Yes, and selected** |
| 6 | Product acceptance suites tied to the domain lists | Yes |
| 7 | Adapter runbook, recovery procedure | Yes |

Pulse 33 named this exact move: *"exercise the farm adapter against the real `/api/platform/v1` router
on loopback the way pulse 31 did for Media"*. Pulse 31 measured the **Media** read-only leg; farm's
was a static `CONFORMANT` verdict and nothing more. Rank 3 was discovered while doing it: `grep -rn
test_platform_integration_proof .github/workflows/` returned **0**, so the proof's own guards ran
nowhere — the class this repository has recorded three times ("a guard no workflow executes is
decoration").

## 3. The bounded move

**Drive the farm adapter against a real platform router over HTTP, and put the proof behind a gate.**

### 3.1 Product side — `rhema-farm-os` (PR #13 branch)

`scripts/arkadia-integration-proof.ts` is new at `ce53bb80`. It constructs the **real**
`createArkadiaClient`, calls the **real** `discover()`, and prints either the discovery payload or the
refusal code as JSON. It is GET-only and never prints the bearer token.

The **Farm database** is supplied by a declared stand-in port, stated in the output
(`product_data_source`), because the integration boundary under test is farm ↔ platform. Farm's own
Prisma queries are covered by its unit and atomicity suites.

Four productions carry four different provenance shapes, so the run proves the product's provenance
rules rather than restating them:

| Record | Evidence on the record | Class | Promotable |
| --- | --- | --- | --- |
| `prod-unknown` | none; quantity `null`, status `UNKNOWN` | `UNKNOWN` | **false** |
| `prod-primary` | `quantityStatus: CONFIRMED` | `PRIMARY_SOURCE` | **true** |
| `prod-reconstructed` | `reconstructed: true` | `RECONSTRUCTED` | **false** |
| `prod-derived` | `quantityStatus: ESTIMATED` | `DERIVED` | **false** |

### 3.2 Arkadia side — this branch

`scripts/platform_integration_proof.py` becomes product-aware instead of media-hardcoded:

- a `PRODUCTS` registry (`product_id` → entry point + payload shape), selected with `--product`;
- `run_adapter` parses a **refusal** payload too. A product that exits 1 with its failure code as JSON
  is a result, not an absent result; the old code discarded it whenever `returncode != 0`;
- two pure predicates — `farm_discovery_ok`, `farm_provenance_ok` — so each claim can be fed a
  planted defect in the harness's own suite;
- `platform.tenant_isolation` added as a **platform** scenario asserted for both products;
- nine farm scenarios, six of which are refusals the adapter must produce.

`counts` are compared with the collections beside them rather than with remembered literals: a
summary that disagrees with its own rows is a defect, and a pinned count would pass while the rows
said something else. (`not_promotable` is 4, not the 3 the four productions suggest — one
non-production record also carries a non-promotable view. That was found by the first run, not
guessed.)

### 3.3 The gate

`platform-adapter-conformance.yml` now selects `tests/test_platform_integration_proof.py` and
`scripts/platform_integration_proof.py` in **both** `paths` filters and executes the suite in its own
step. `tests/test_platform_adapter_conformance_ci_wiring.py` gained three assertions: the gate executes
the proof suite, the proof suite is executed by that gate and no other, and both harness files are in
`GUARD_INPUTS` (so a change to either selects the gate).

## 4. Observed results

```text
$ python scripts/platform_integration_proof.py --product rhema-farm-os --product-repo <farm @ ce53bb80>
[proof] PASS  platform.setup              a workspace owner can create an organisation workspace
[proof] PASS  platform.install            the workspace owner can install the product
[proof] PASS  platform.tenant_isolation   a non-member's listing contains no organisation workspace of the tenant
[proof] PASS  farm.discovery              the farm adapter binds the verified identity and the ENABLED installation
[proof] PASS  farm.provenance             unknown is not zero, and reconstructed or derived records are not promotable
[proof] PASS  farm.cross_tenant           a mapped farm user who is not a member of the tenant is refused
[proof] PASS  farm.unmapped_identity      a verified platform identity with no farm account is refused by the product
[proof] PASS  platform.foreign_workspace  a non-member's workspace read is an enveloped 404, not a 403 oracle
[proof] PASS  platform.unauthenticated    an unauthenticated read is a 401 in the section 6 envelope
[proof] PASS  farm.revoked                revocation stops farm discovery immediately
[proof] PASS  farm.suspended              a suspended installation is refused as SUSPENDED and resumes
[proof] PASS  farm.unauthenticated        the adapter refuses to run with no caller token
[proof] 12/12 passed, 0 failed, 0 unproven -> PASS
```

Media re-run on the same harness: **10/10 PASS** (`church-media-os` `9a01f19a`) — no regression from
making the harness product-aware.

## 5. Negative controls — every new claim proved able to fail

| Control | Defect planted | Outcome |
| --- | --- | --- |
| NC-1 (product) | every provenance class becomes `promotable: true` | **3 failed** — `farm.discovery`, `farm.provenance`, `farm.suspended` → 8/12 |
| NC-2 (product) | `resolveWorkspaceBinding` ignores installation state | **2 failed** — `farm.revoked`, `farm.suspended` → 9/12 |
| NC-3 (platform) | membership predicate removed from `list_for_subject` | **1 failed** — `platform.tenant_isolation` → 11/12 |
| NC-4…NC-10 (harness) | planted defects in the payload the predicates read | each reddens exactly its own node (`tests/test_platform_integration_proof.py`) |

**NC-3 did not bite on its first attempt, and that is recorded rather than quietly re-run.** With the
predicate removed, the non-member subject *did* see the tenant's workspace in the listing, but its
installation read still returned 404, so the adapter refused with `PRODUCT_NOT_INSTALLED` and
`farm.cross_tenant` passed. The scenario was measuring "the adapter refused", not "the platform kept
the tenant". `platform.tenant_isolation` asserts the listing directly, and only then did the control
bite. Each mutated file was restored byte-identically and the driver asserts it.

## 6. Tests

| Command | Result |
| --- | --- |
| `pytest -q` on the four conformance-gate suites | **91 passed, 1 skipped** |
| `--collect-only` per file | 31 / 17 / 21 / **23** — the proof suite grew 11 → 23 |
| farm unit suite | unchanged by this pulse (133 passed at `01cefe36`, pulse 33) |

## 7. Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 Architecture | PARTIAL | PARTIAL — the harness is product-parameterised; no product-specific branch leaks into the platform |
| G2 Implementation | PARTIAL | advanced — the farm entry point exists and executes |
| G3 Security | PARTIAL, open | advanced — refusals measured: unmapped identity, non-member, revoked, suspended, unauthenticated |
| G4 Testing | PARTIAL | advanced — +12 harness nodes with a control each |
| G5 CI | — | 14/15 pass at `750d9f87`; the one failure is pre-existing on `main` (§9) |
| G6 Integration | OPEN for farm (static only) | **PARTIAL** — farm's read-only leg is now **measured** against the real router; the **deployed** leg is still unmeasured |
| G7 / G9 / G10 | OPEN | OPEN — no authorised identity, no acceptance, no deployment |

## 8. Directive §J report

- **PROGRAMME:** Arkadia Ecosystem Integration Programme
- **PULSE:** 34
- **SANDBOX:** fresh session, 2026-12-29
- **DELIVERABLE:** Farm OS integration (Deliverable 3), read-only leg
- **REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia` (+ `rhema-farm-os` for the entry point)
- **BASE SHA:** `d9985523d118bccc9958599e96efb3f7ac18ae24` (Arkadia `main`); `01cefe36` (farm PR #13 head)
- **FINAL SHA:** this branch's commits; farm `ce53bb80ab5c1a9a2adf1adc58afcc37952cd822`
- **BOUNDED MOVE:** exercise the farm adapter against the real `/api/platform/v1` router and gate the proof
- **IMPLEMENTATION:** farm proof entry point; product registry, refusal parsing, two pure predicates,
  nine farm scenarios, one platform scenario; gate wiring; 12 new harness nodes
- **TESTS:** 91 passed / 1 skipped across the gate's four suites
- **CI:** §9
- **PR:** draft, `prog/pulse-34-farm-adapter-live-proof-01`; farm PR **#13** updated
- **EVIDENCE:** `docs/programme/evidence/pulse-34/`
- **GATES CLOSED:** none in the programme's vocabulary (a measured read-only leg is not acceptance)
- **GATES OPEN:** G3 (partially), G6 (deployed leg), G7, G8, G9, G10; CONTRACT-01/02 unratified
- **BLOCKERS:** Firebase credential for the token-signature leg; merge decisions on 12 product drafts;
  contract ratification
- **NEXT PULSE:** make the farm adapter's *declaration* match what it now does — or, if the ranking
  says otherwise, repair `solspire-route-composition.yml`'s `paths` filter, which still fails
  `trigger-coverage` on `main`
- **AUTHORITY REQUIRED:** merge of this PR and of the product drafts; contract ratification;
  deployment and acceptance
- **STATUS:** COMPLETE (bounded move), programme not complete

## 9. CI at the exact head

PR **#846**, head `750d9f87`: **14 pass, 1 fail** (`docs/programme/evidence/pulse-34/ci-at-head.txt`).

| Check | Result |
| --- | --- |
| `adapter-conformance` | **pass** — the gate now executes the proof's guards |
| `test`, `boot-syntax`, `console-contract`, `stellar-contract`, `posture-currency`, `provider-forensics`, `root-doc-deployment-host`, `verdict-step-integrity`, `Full-history secret scan`, `native-arkadia-golden-workflow`, `beta-beta-01-english`, `beta-beta-02-hausa`, `bundle-beta-evidence` | pass |
| `trigger-coverage` | **fail — pre-existing on `main`** |

The failing check is not attributable to this branch. It fails at `main` `d9985523` itself
(`commits/<full sha>/check-runs` → `trigger-coverage failure 2026-12-29T00:45:02Z`), and its nodes
concern `solspire-route-composition.yml`, a file this branch does not touch: that workflow executes
`tests/test_platform_workspace_payload_contract.py` without selecting it in either `paths` filter.
Repairing it is pulse 35's bounded move, not a scope expansion here.

## 10. Limitations — not claimed

- The **deployed** platform leg is unmeasured; this ran on loopback with a disposable SQLite store.
- Token **signature** verification is not proved: the platform runs in documented dev-mode.
- The farm **database** is a stand-in in the proof entry point; Prisma reads are covered by farm's own
  suites, not by this run.
- Static conformance is not an operational integration, and this is not acceptance.
- No merge, no deployment, no production data, no acceptance.
