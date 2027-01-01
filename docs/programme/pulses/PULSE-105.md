# Pulse 105 — the Farm OS read-only integration, executed for the first time

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 105
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Farm OS (Deliverable 3) — directive §E cross-product integration
**Directive §J report:** section 6

---

## 1. Pulse-start re-verification (nothing inherited)

| Claim inherited from pulse 104 | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `08898620`, green | `git/ref/heads/main` + `check-runs` | **unchanged** — `08898620`, five `success`, one `skipped`, zero `failure` |
| Arkadia drafts = 6 (#914–#919) | `pulls?state=open` | **superseded** — **7** (#914–#920); #920 is pulse 104's register PR |
| Media OS `main` = `93acb10f`, #30 open | `git/ref/heads/main` + check-runs | **unchanged** — green; #30 `CLEAN`, 3/3 checks `success` |
| Farm OS `main` = `8c6c6ac`, red, #28/#29 open | `git/ref/heads/main` + check-runs | **unchanged** — both required checks `failure`; #28 and #29 both `CLEAN` with 3/3 `success` |

Every open head is green. Ranks 3, 4 and 6 are therefore not free: the repair exists and waits
on a human merge. The register on `main` still ends at §15.1 while pulses 97–104 append on their
own branches — reading `main` alone reads a register nine pulses behind.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security — F-2 dev-mode JWT verification | **No.** Authorization-model change, reserved to the owner. |
| 2 | Architectural — CONTRACT-01/02 ratification | No — owner authority. |
| 3 | Broken pipelines — Farm OS `main` | **No.** Claimed: #28 and #29 are open and green. |
| 4 | Missing universal capabilities | No — claimed by #915–#918. |
| 5 | **Missing integration contracts — §E has never been proven by execution for Farm OS** | **Yes.** Nothing claimed it; pulse 104 named it as the next honest gap. |
| 6 | Incomplete product workflows | No — Farm is claimed by #29, Media by #30. |

Rank 5 was taken because it is the only free rank, and because a proof nobody runs is the same
class of defect this repository has already recorded three times.

## 3. The bounded move

**Prove the Farm OS read-only integration by executing it, and make the proof something CI
executes rather than something the repository describes.**

### 3.1 The measurement, first

`python scripts/platform_integration_proof.py --product-repo <farm> --product rhema-farm-os`

**14 / 14 PASS** — the real platform router on loopback, driven by the Farm repository's own
`scripts/arkadia-integration-proof.ts` through `tsx`. §E items 1–9 have executing evidence;
item 10 is covered by a separate guard in the same gate. Media OS at `93acb10f` exits 0 as the
control, so the harness is not simply failing everything.

### 3.2 A false failure that belonged to the harness

`--product` defaults to `church-media-os`. My first run passed only `--product-repo <farm>` and
got **4 failed / 8 passed, exit 1** — `adapter.discovery`, `adapter.cross_tenant`,
`adapter.revoked`, `adapter.suspended`. Those are **Media** scenario names. The Farm adapter was
healthy and was being scored against another product's payload predicates.

The first control that resolved it was the Media run: the same harness, the same minute, exit 0.
A verdict that cannot be told apart from a real integration defect is worse than no verdict, so
the run is now **unscorable (exit 2)** when the checkout's own `contract.ts` declares a product
other than `--product`. The declaration, not the flag, decides — which is also the id the
platform catalogue keys on.

### 3.3 Two declarations that had drifted, and the missing executor

Both committed conformance manifests named a revision that is not the product's default branch,
and **no workflow anywhere executed `--verify`**:

```
church-media-os.json  committed 9a01f19a (a PR head)  derived 93acb10f (main)
rhema-farm-os.json    committed 01cefe36               derived 8c6c6ac (main)
```

Both were re-derived by the tool, not hand-edited. **Only the recorded revision had moved;
every derived fact was identical.** The declarations were substantively accurate and their
provenance was stale — a hygiene defect, not a contract defect, and stated that way.

Two prose claims were stale in the same direction: `scripts/derive_adapter_manifest.py` and
`tests/test_platform_adapter_conformance.py` each named the Farm adapter as the live example of
a product that "declares no envelope path". Its `contract.ts` declares
`ARKADIA_ENVELOPE_PATH`, and derivation exits 0.

### 3.4 What now executes it

An `integration-proof` job in `platform-adapter-conformance.yml`: both products, each pinned to a
40-character revision, dependencies installed, the committed manifest re-derived from that
checkout, the proof driven, and the report uploaded as an artifact. A detector in the wiring
guard fails if the job is removed, if a revision floats, if the matrix is mis-pointed, or if the
re-derivation step disappears — each with a control.

## 4. Verification

| Check | Result |
| --- | --- |
| Farm proof, executed | **14/14 PASS**, report in `docs/control-plane/evidence/prog-pulse-105-farm-integration-proof-01/farm-proof.json` |
| Media proof, control | exit 0 |
| Mismatch run | exit **2** `UNPROVEN`, with the reason, instead of the false 4-scenario FAIL |
| Manifest `--verify`, both products | exit 0 (was exit 1 on both) |
| Conformance + derivation + wiring + proof suites | **105 passed, 1 skipped** |
| Live end-to-end proof under pytest (farm) | **28 passed** |
| Register structure/queue/wiring suites | **48 passed** |
| Live negative control: proof job deleted from the real workflow | `3 failed, 23 passed`, then restored byte-identically → `26 passed` |

## 5. What this does not do

- **No deployed leg.** Loopback platform, temporary store. G6 is **PARTIAL**, not closed.
- **No product-database resolution.** The farm entry point declares a stand-in for its own
  repository; the platform leg is real, the farm data leg is a declared stand-in.
- **No token-signature verification** — needs a Firebase credential, `BLOCKED`, not assumed.
- **No merge, deployment, data mutation, credential change or acceptance.**

## 6. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**PULSE:** 105
**SANDBOX:** fresh session; `main`, the open queues and CI re-read from GitHub before any mutation
**DELIVERABLE:** Farm OS (Deliverable 3)
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `08898620a964f561410e5e600a8e48ca3dc6fc47`
**FINAL SHA:** see the branch `feat/platform-farm-integration-proof-01` and its PR
**BOUNDED MOVE:** execute the Farm OS read-only integration proof, repair the harness defect that
made an uncorrect invocation look like a product failure, re-derive both drifted conformance
manifests, and make the gate execute the proof and the derivation.
**IMPLEMENTATION:** `scripts/platform_integration_proof.py` (+`declared_product_id`,
`product_mismatch`, fail-closed in `main`/`prove`); `tests/test_platform_integration_proof.py`
(+5 nodes, 2 controls, product selectable end-to-end; 23 → 28 collected);
`tests/test_platform_adapter_conformance_ci_wiring.py` (+6 nodes, 5 controls; 21 → 27 collected);
`.github/workflows/platform-adapter-conformance.yml` (+`integration-proof` job, 11 steps);
both `tests/fixtures/adapter_conformance/*.json` re-derived;
`tests/test_derive_adapter_manifest.py` provenance pins; two stale docstrings.
**TESTS:** see §4. CI is read after the push; G5 is **UNKNOWN** until then, not claimed.
**PR:** `Arkadia-Oversoul-Prism/Arkadia` — draft, base `main`.
**EVIDENCE:** `docs/control-plane/evidence/prog-pulse-105-farm-integration-proof-01/`.
**GATES CLOSED:** none.
**GATES OPEN:** G5 (this head); G6 deployed leg (PARTIAL); G7, G8, G9, G10; CONTRACT-01/02 unratified.
**BLOCKERS:** human merges of Arkadia #914–#920, Media #30, Farm #28/#29; deployment authority for
G6's deployed leg and G10; Firebase credential for the signature leg; CONTRACT-01/02 ratification.
**NEXT PULSE:** the **Media OS** half of the same proof is green but unevidenced in the register —
record it against a named revision and reconcile the register on `main`, which is nine pulses behind.
**AUTHORITY REQUIRED:** merges (human-only); CONTRACT-01/02 ratification; deployment authority;
a credential decision for signature verification.
**STATUS:** COMPLETE for the bounded move; no gate closed, nothing merged, nothing deployed.
