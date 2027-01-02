# Pulse 117 — the integration proof spoke to a stub, not to the application

**Programme:** ARK-ECOSYSTEM-001 · **Pulse:** 117 · **Deliverable:** cross-product
integration (§E), G6 · **Repository:** `Arkadia-Oversoul-Prism/Arkadia` ·
**Composed onto:** branch `fix/ao-integrity-01-composed-landing` (PR #933), head
`0d0610a37d6e6b10c903ec5a7e6601846a561e36`

State vocabulary is not collapsed: an executable proof is `TESTED`, never `ACCEPTED`.

---

## 1. The defect, measured before any change

`scripts/platform_integration_proof.py` is the repository's operational integration
proof — the leg of §E / G6 that "the real product adapter communicates with the
actual target API". It served the platform itself:

```python
self.app = FastAPI(title="Arkadia One platform — integration proof", lifespan=None)
self.app.include_router(router)          # only solspire.platform_workspace_router
```

That object is **not the application**. It has no composition root, no lifespan, and
none of the ~20 routers `api/main.py` mounts. Everything the deployment does before a
request reaches `/api/platform/v1` is outside the proof's field of view, and the proof
therefore cannot observe the one failure that has blocked this programme since
`059d01af` (#917): *the application does not boot*.

### 1.1 The control that decides it

A syntax error was injected into `api/key_routes.py`, a module `api/main.py` imports
(deliberately **outside** the platform router, so the stub is unaffected), then both
surfaces were asked to prove the same farm adapter on the same tree:

```
$ python -m py_compile api/key_routes.py
SyntaxError: invalid syntax            (key_routes.py, line 260)

$ python scripts/platform_integration_proof.py --product-repo <farm> --product rhema-farm-os
[proof] surface  router_stub solspire.platform_workspace_router:router 92 operations
[proof] 14/14 passed, 0 failed, 0 unproven -> PASS          EXIT 0

$ python scripts/platform_integration_proof.py --product-repo <farm> --product rhema-farm-os \
      --platform-app api.main:app
[proof] UNPROVEN: platform application 'api.main:app' could not be served:
        api.main could not be imported: SyntaxError: invalid syntax (key_routes.py, line 260)
                                                            EXIT 2
```

**A full pass on a revision whose application cannot start.** The stub is honest about
the surface it can see; the report was not honest about the surface it claimed. That is
the harness-level form of a class this repository has already recorded twice: *a proof
nobody runs*, and *a green job that executes nothing*.

## 2. The repair

| Change | Effect |
| --- | --- |
| `--platform-app MODULE:ATTRIBUTE` (`_load_asgi_app`, `PlatformAppUnimportable`) | the proof can serve the real boot surface |
| fail closed: an unservable application is exit **2 UNPROVEN**, naming the exception and file:line | it never silently degrades to the stub |
| report gains `surface_mode` / `surface_target` / `operations_served` | no artifact can claim the application surface while the stub answered it |
| `platform-adapter-conformance.yml` `integration-proof` step passes `--platform-app api.main:app` | the gate now speaks to the application |
| `tests/test_platform_integration_proof.py` +6 nodes, 1 live control | the mechanism, the fail-closed path, the stub-vs-application distinction, and the gate wiring |

The router-scoped mode is retained and *named*: it is the surface that isolates a
platform-router defect from a boot defect. It is no longer the surface the gate proves.

## 3. What the repaired proof measured

Both product adapters, driven through **`api.main:app`** — 460 operations, i.e. the real
composition root with its lifespan and every mounted router:

| Product | Result | Evidence |
| --- | --- | --- |
| `rhema-farm-os` @ `8c6c6ac` | **14/14 PASS**, 0 failed, 0 unproven | `farm-proof-application.json` |
| `church-media-os` @ `93acb10f` | **12/12 PASS**, 0 failed, 0 unproven | `media-proof-application.json` |

§E items proven by execution on the real application: product registration and
organisation association (`platform.install`), authenticated service communication, server
-side authorization (`platform.unauthenticated` 401 envelope, `platform.foreign_workspace`
enveloped 404), tenant isolation (`platform.tenant_isolation`, `adapter.cross_tenant`),
read-only discovery, provenance (`farm.provenance`: unknown is not zero; reconstructed and
derived records are not promotable), failure isolation (`platform.failure_isolation`,
`platform.cross_product_isolation`), and revocation (`adapter.revoked`, `adapter.suspended`).

On today's `main` (`c49f6e6d`) the same command reports the #917 defect instead:

```
[proof] UNPROVEN: platform application 'api.main:app' could not be served:
        api.main could not be imported: SyntaxError: expected 'except' or 'finally'
        block (platform_workspace_router.py, line 1554)                   EXIT 2
```

## 4. Verification actually run

| Command | Result |
| --- | --- |
| `pytest tests/test_platform_integration_proof.py tests/test_platform_adapter_conformance_ci_wiring.py` | **61 passed, 1 skipped** (the skip is the env-gated live run) |
| `pytest tests/test_boot_syntax_boundary.py tests/architecture` | **20 passed** |
| live negative control: `--platform-app api.main:app` removed from the **real** workflow | **2 failed, 31 passed** — then restored byte-identically → **33 passed, 1 skipped** |
| application-mode proof, farm | **14/14 PASS**, exit 0 |
| application-mode proof, media | **12/12 PASS**, exit 0 |
| stub mode on a boot-broken tree | 14/14 PASS, exit 0 — *the defect, reproduced* |

## 5. What this does not do

- **No deployed leg.** Both runs are loopback with a disposable store. G6 stays **PARTIAL**.
- **No signature verification** — needs a Firebase credential; `BLOCKED`, not assumed.
- **No product-database resolution** — each adapter's own data leg is a declared stand-in.
- **No merge, deployment, data mutation, credential change or acceptance.** Merge is human-only.
- **This change cannot be green on `main` as it stands.** The gate it wires fails closed by
  design, and `main` cannot boot. It is measured green on the composed landing (#933), which
  is the tree the programme's next merge produces.

## 6. Executed in CI, and the artifact — not the conclusion — is the evidence

Run `53289941856` on head `9844f9333bd91d1b10e03fdac46137f1696e272c`. Both matrix jobs
conclude `success`; that is not the evidence. The uploaded artifacts are:

```
integration-proof-church-media-os  PASS 12/0/0  mode: application  api.main:app  460 ops
integration-proof-rhema-farm-os    PASS 14/0/0  mode: application  api.main:app  460 ops
```

`platform.surface_mode == "application"` in a machine-produced artifact is what makes the
claim auditable: before this change the same two jobs would have read `router_stub` and
92 operations, and would have passed on a tree whose application cannot boot.

(The artifact's `platform.revision` reads `e6de92ea` — GitHub's merge-preview commit for
this head, which is what the checkout resolves to. It is the same tree; state it, do not
round it.)

Still **not** evidence of a deployed leg: both artifacts are loopback with a disposable
store. G6 remains PARTIAL.
