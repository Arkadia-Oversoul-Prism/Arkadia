# Pulse 117 — the integration proof spoke to a stub, not to the application

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 117
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** cross-product integration (§E) — G6, the executable leg
**Directive §J report:** section 6

---

## 1. Pulse-start re-verification (nothing inherited)

| Repository | `main` (live) | Open PRs | Measured `main` CI |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `c49f6e6dd1e72d6aa4fa59670efc06942353ed4e` | **14** (#924, #926–#939) | red — the application cannot boot |
| `Arkadia-Oversoul-Prism/church-media-os` | `93acb10fec9466e01aef5335882129c1b4e31717` | **3** (#30, #31, #32) | green |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `8c6c6ac8bdc12fde404cd7c346ca11f01934f3ef` | **3** (#28, #29, #30) | red; every repair head green |

Four inherited claims were re-measured rather than assumed:

- **`main` does not import.** `compile()` over all **956** tracked Python files reports
  exactly **one** syntax error: `solspire/platform_workspace_router.py:1554`
  (`expected 'except' or 'finally' block`), introduced by `059d01af` (#917).
- **#917 was merged with 12 red check-runs**, including `boot-syntax`, `test`,
  `router-composition`, `persistence-contract`, `adapter-conformance` and
  `Deployed revision is the pushed revision`. The gate existed and fired; the merge ignored it.
- **The canonical runtime is stale, and for that reason.** `GET /api/version` on
  `https://arkadia-qzu4.onrender.com` reports `source_revision 08898620…` while `main` is
  `c49f6e6d…`: the deployment is pinned to the last revision that boots, seven merges back.
  `/health` answers `{"status":"radiant"}` and the SPA is served, so this is drift, not an outage.
- **The composed landing (#933) is sound.** Checked out and executed here: all 956 files
  compile, `api.main` imports, the app serves **392 OpenAPI paths / 460 operations** (73 under
  `/api/platform/v1`), all **11** universal types are bound, `/api/platform/v1/me` refuses
  anonymously with `401 IDENTITY_REQUIRED` in the CONTRACT-02 envelope, and the six platform
  suites pass **261 / 261**.

The register on `main` ends at §19; pulses 99–116 each appended on their own branch. §37–§40
are claimed by open heads, so this pulse appends **§41**.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security — F-2 dev-mode token verification; anonymous key-write handlers | **No.** Authorization-model change, reserved to the owner. |
| 2 | CONTRACT-01/02 ratification; branch protection / required checks | No — owner authority. |
| 3 | Broken pipelines — Arkadia import, Farm `main`, Media migrations | **No.** Every repair exists and is green (#933, #28/#29, #30). Human merges. |
| 4 | Missing universal capabilities | No — all **11** types are bound on #933; verified by execution this pulse. |
| 5 | **Integration contracts — §E/G6 has only ever been proven against a stub** | **Yes.** Unclaimed, and it is a correctness defect in the proof itself. |
| 6–8 | Product workflows, acceptance tests, documentation | No — claimed by the open product heads. |

Ranks 1–4 and 6–8 are claimed or reserved, so the only free item was the one this pulse took:
**the recorded integration proof does not speak to the application it claims to prove.**

## 3. The bounded move

**Make the operational integration proof speak to the real boot surface, and make silence
impossible.**

`scripts/platform_integration_proof.py` served the platform as
`FastAPI(title="Arkadia One platform — integration proof"); include_router(platform_router)` —
the one router, in a purpose-built app, with no composition root, no lifespan and none of the
~20 other routers the deployment mounts. §E/G6 asks whether the product adapter can talk to
*the actual target API*; the harness could only ever answer for a fragment of it.

The defect was reproduced by control before the repair, on a tree with a syntax error injected
into `api/key_routes.py` (imported by `api/main.py`, **outside** the platform router):

```
stub mode        14/14 passed -> PASS   exit 0   92 operations
application mode UNPROVEN: api.main could not be imported: SyntaxError (key_routes.py:260)  exit 2
```

A **full pass on a revision whose application cannot boot** — the same defect class this
repository has recorded as "a proof nobody runs" and "a green job that executed nothing".

### 3.1 The repair

- `--platform-app MODULE:ATTRIBUTE`, resolved by `_load_asgi_app`, raises
  `PlatformAppUnimportable`; the CLI reports **exit 2 UNPROVEN** naming the exception and
  `file:line`. It never degrades to the stub.
- The report carries `surface_mode`, `surface_target` and `operations_served`, so no artifact
  can claim the application surface while the stub answered it.
- The `integration-proof` job in `platform-adapter-conformance.yml` now passes
  `--platform-app api.main:app`. That job exists only on this composed branch, which is why
  the move composes here rather than on a new head: there is nothing on `main` to wire.
- Six new guard nodes plus a live control pin the mechanism, the fail-closed path, the
  stub-versus-application distinction, and the gate's own command.

## 4. Verification

| Check | Result |
| --- | --- |
| Farm adapter through `api.main:app` | **14/14 PASS**, 460 operations |
| Media adapter through `api.main:app` | **12/12 PASS**, 460 operations |
| Same commands on `main` today | **exit 2 UNPROVEN**, naming `platform_workspace_router.py:1554` |
| `pytest tests/test_platform_integration_proof.py tests/test_platform_adapter_conformance_ci_wiring.py` | **61 passed, 1 skipped** |
| `pytest tests/test_boot_syntax_boundary.py tests/architecture` | **20 passed** |
| Live negative control on the **real** workflow (flag removed) | **2 failed, 31 passed** → restored byte-identically → **33 passed, 1 skipped** |

## 5. What this does not do

- **No gate is closed.** G6 stays **PARTIAL**: no deployed leg, no signature verification, no
  product-database resolution.
- **No merge, no deployment, no data mutation, no credential change, no acceptance.**
- **This head cannot be green while `main` cannot boot**, by construction: the gate it wires
  fails closed. It is measured green on the composed landing, which is what the next merge
  produces.

## 6. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**PULSE:** 117
**SANDBOX:** fresh session; live `main`, open queues, CI and the canonical runtime re-read
before any mutation
**DELIVERABLE:** cross-product integration (§E) — G6
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `0d0610a37d6e6b10c903ec5a7e6601846a561e36` (the composed landing, PR #933)
**FINAL SHA:** this branch's head; PR #933 updated with one commit
**BOUNDED MOVE:** make the operational integration proof serve the real application, fail
closed when it cannot, and wire the gate to it
**IMPLEMENTATION:** `scripts/platform_integration_proof.py` (`--platform-app`,
`_load_asgi_app`, `PlatformAppUnimportable`, `surface_mode`/`surface_target`/
`operations_served`, exit-2 fail-closed path); `tests/test_platform_integration_proof.py`
(+6 nodes, +1 live control, corrected stand-in descriptor);
`.github/workflows/platform-adapter-conformance.yml` (gate names the application surface);
evidence `docs/control-plane/evidence/prog-pulse-117-real-application-proof/`.
**TESTS:** see §4 — 61 passed / 1 skipped, 20 passed, and the three proof runs.
**CI:** read after the push; G5 **UNKNOWN** until then, not claimed.
**PR:** `Arkadia-Oversoul-Prism/Arkadia` #933 (draft) — one commit added, body updated.
**GATES CLOSED:** none.
**GATES OPEN:** G5 (this head); G6 deployed leg (PARTIAL); G7, G8, G9, G10; CONTRACT-01/02.
**BLOCKERS:** human merges of Arkadia #933 (and the 13 heads around it), Media #30/#31/#32,
Farm #28/#29/#30; a deployment act for G6's deployed leg and G10; a Firebase credential for
the signature leg; CONTRACT-01/02 ratification; branch protection, without which a merge can
again land 12 red checks on `main`.
**NEXT PULSE:** after #933 lands, re-run the application-mode proof on the merged `main` and
record the deployed leg with `/api/version` naming that revision — that is the close of G6's
remaining gap. Until then, the highest-ranked free work is the Farm OS repair-queue composition
(#28 → #29 → #30), which no agent may merge.
**AUTHORITY REQUIRED:** merges (human-only); CONTRACT-01/02 ratification; deployment authority;
a credential decision for signature verification; branch protection.
**STATUS:** COMPLETE for the bounded move; no gate closed, nothing merged, nothing deployed.
