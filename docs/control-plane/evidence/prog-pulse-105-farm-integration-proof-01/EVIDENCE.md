# Pulse 105 — the Farm OS read-only integration, executed

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 105
**Deliverable:** Farm OS (Deliverable 3) — directive §E cross-product integration
**Measured:** 2027-01-01, `Arkadia` `main` `08898620`, `rhema-farm-os` `main` `8c6c6ac`

This record exists because a proof that no workflow executes and no artifact carries is
decoration. Before this pulse the harness, its guards and both manifests existed, and
**nothing had ever run the proof against Farm OS**, and nothing anywhere executed the
manifests' own `--verify` path.

## 1. The measurement

`python scripts/platform_integration_proof.py --product-repo <farm> --product rhema-farm-os --json`

**14 / 14 scenarios PASS.** The platform leg runs the real `/api/platform/v1` router on
loopback with a disposable SQLite store; the product leg runs the farm repository's own
`scripts/arkadia-integration-proof.ts` through `tsx`. The full report is beside this file as
`farm-proof.json`.

| Scenario | Verdict | Assertion |
| --- | --- | --- |
| `platform.setup` | PASS | a workspace owner can create an organisation workspace |
| `platform.install` | PASS | the workspace owner can install the product |
| `platform.tenant_isolation` | PASS | a non-member's workspace listing contains no organisation workspace of the tenant |
| `platform.cross_product_isolation` | PASS | a second product's suspend, resume and revoke move no field of this product's installation, and its revocation conceals only itself |
| `platform.failure_isolation` | PASS | every refusal carries a machine code and the caller's correlation id, and neither refusal moves this product's installation or the paired one |
| `farm.discovery` | PASS | the farm adapter binds the verified identity and the ENABLED installation |
| `farm.provenance` | PASS | unknown is not zero, and reconstructed or derived records are not promotable |
| `farm.cross_tenant` | PASS | a mapped farm user who is not a member of the tenant is refused, not shown data |
| `farm.unmapped_identity` | PASS | a verified platform identity with no farm account is refused by the product |
| `platform.foreign_workspace` | PASS | a non-member's workspace read is an enveloped 404, not a 403 oracle |
| `platform.unauthenticated` | PASS | an unauthenticated read is a 401 in the CONTRACT-02 section 6 envelope |
| `farm.revoked` | PASS | revocation stops farm discovery immediately |
| `farm.suspended` | PASS | a suspended installation is refused as SUSPENDED and resumes to a working binding |
| `farm.unauthenticated` | PASS | the adapter refuses to run with no caller token |

Media OS is the control: the same harness against `church-media-os` at `93acb10f` exits 0.
A harness that failed everything would prove nothing about either product.

## 2. Directive §E — what is now proven by execution, and what is not

| # | §E proof | State | Evidence |
| --- | --- | --- | --- |
| 1 | Product registration | **PROVEN** | `platform.install` |
| 2 | Organisation association | **PROVEN** | `platform.setup` + `farm.discovery` binds `organisation.workspace_id` to the tenant that installed it |
| 3 | Authenticated service communication | **PROVEN, signature leg NOT TESTED** | caller token is a user-delegated bearer; the platform runs its documented dev-mode, which does not verify signatures. The harness reports this rather than assuming it |
| 4 | Server-side authorization | **PROVEN** | `farm.cross_tenant`, `platform.foreign_workspace`, `platform.unauthenticated` |
| 5 | Tenant isolation | **PROVEN** | `platform.tenant_isolation`, `farm.cross_tenant`, `platform.cross_product_isolation` |
| 6 | Read-only data discovery | **PROVEN** | `farm.discovery`; the adapter reports `read_only: true` |
| 7 | Provenance and audit trails | **PROVEN for provenance, NOT TESTED for the audit chain** | `farm.provenance`: `UNKNOWN` is `null` not `0`, `RECONSTRUCTED`/`DERIVED` are not promotable, a `PRIMARY_SOURCE` stays promotable. The platform's audit-chain read surface is not exercised by this proof |
| 8 | Failure isolation | **PROVEN** | `platform.failure_isolation` |
| 9 | Revocation | **PROVEN** | `farm.revoked`, `farm.suspended` |
| 10 | Backward compatibility | **covered by a different guard** | `tests/test_platform_contract_version_negotiation.py`, executed by the same gate; not in this run |

## 3. What this does not claim

* **No deployed leg.** The platform is a loopback process with a temporary store. G6's
  deployed leg stays unmeasured, so G6 is **PARTIAL**, not closed.
* **No product-side database resolution.** The farm entry point declares a stand-in for its
  own repository ("stand-in port (not the Prisma repository)") and says so in the report. The
  platform leg is real; the farm *data* leg is a declared stand-in.
* **No token-signature verification.** That needs a Firebase project credential and is
  `BLOCKED`, not assumed.
* **No merge, deployment, data mutation, credential change or acceptance.** G7–G10 stay open
  and CONTRACT-01/02 stay unratified.

## 4. The defect this pulse repaired on the way

`--product` **defaults** to `church-media-os`. Running
`--product-repo <rhema-farm-os>` therefore scored a healthy Farm adapter against **Media**
predicates and reported `4 failed / 8 passed`, exit 1 — a product failure that belonged
entirely to the harness. Measured before the repair:

```
FAIL adapter.discovery    FAIL adapter.cross_tenant
FAIL adapter.revoked      FAIL adapter.suspended
verdict: FAIL  {'passed': 8, 'failed': 4, 'total': 12}
```

The run is now **unscorable rather than failed** when the checkout declares another product.
Exit 2 (unproven), with the reason stated:

```
[proof] UNPROVEN: /workspace/project/rhema-farm-os declares product 'rhema-farm-os'
but --product is 'church-media-os'; refusing to score one product's adapter against
another product's predicates
```

The declaration is read from the product's own `contract.ts` (`ARKADIA_PRODUCT_ID`), not from
the flag, so the harness cannot be told which product it is looking at by the operator. Exit 2
is deliberate: a mismatch says nothing about either product, so it is *unproven*, never a
failure.

## 5. Declarations that had drifted, and the executor they lacked

Both committed conformance manifests named a product revision that is not the product's
default branch, and **nothing anywhere executed `--verify`**:

| Manifest | Committed `product_commit` | Derived from |
| --- | --- | --- |
| `church-media-os.json` | `9a01f19a` (a PR head) | `93acb10f` (main) |
| `rhema-farm-os.json` | `01cefe36` | `8c6c6ac` (main) |

Both were re-derived by the tool rather than hand-edited. **Only the recorded revision had
moved — every derived fact was unchanged**, so the declarations were substantively accurate
and their provenance was stale. That distinction is the reason this is a hygiene repair and
not a contract defect.

Two prose claims were also stale and are corrected in place: `scripts/derive_adapter_manifest.py`
and `tests/test_platform_adapter_conformance.py` both named the Farm adapter as the live example
of a product that "declares no envelope path". The Farm `contract.ts` declares
`ARKADIA_ERROR_ENVELOPE_PATH`, and derivation exits 0 against it.

## 6. What now executes it

`.github/workflows/platform-adapter-conformance.yml` gains an `integration-proof` job: a matrix
over **both** products, each checked out at an exact 40-character revision, dependencies
installed, the committed manifest re-derived from that checkout (`--verify`), then the proof
itself driven, with the JSON report uploaded as an artifact.

`tests/test_platform_adapter_conformance_ci_wiring.py` gains a detector so the job cannot be
deleted or hollowed out silently, with three controls: a gate without the job, a floating
revision (`main`), a mis-pointed matrix entry, and a job that never re-derives the manifest.

**Live negative control.** The `integration-proof` job was removed from the *real* workflow
file: `3 failed, 23 passed`, exactly the three nodes that depend on it. Restored
byte-identically (sha256 `c8302b15…`): `26 passed`.

## 7. Tests run

```
python -m pytest tests/test_platform_adapter_conformance_ci_wiring.py \
                 tests/test_platform_adapter_conformance.py \
                 tests/test_derive_adapter_manifest.py \
                 tests/test_platform_integration_proof.py -q
105 passed, 1 skipped
```

```
ARKADIA_PROOF_PRODUCT_REPO=<farm> ARKADIA_PROOF_PRODUCT=rhema-farm-os \
  python -m pytest tests/test_platform_integration_proof.py -q
28 passed          # includes the live end-to-end Proof
```

## 8. Regression

Full suite on the branch, and the same failing files re-run on `main` `08898620` in a detached
worktree, measured in the same environment:

```
branch: 12 failed, 6875 passed, 43 skipped, 2 xfailed, 1 error in 485.95s
main:   12 failed,   19 passed,  1 error        (the same three files, targeted)
```

Failing/error **node set delta: empty** — both sets hash to `40f0231e9def1ccf` (13 nodes), and
`diff` between them is empty. The 13 nodes are `tests/test_autonomy.py` (the sovereign-reserved
CE-01 module/package collision), the nine `tests/test_mission_lifecycle_adapter_contract.py`
nodes (need `web/arkadia_console/node_modules/typescript`), `test_layer_boundaries.py`
`test_no_layer_inversions`, and `test_ais_w2_living_gate_grove_handoff.py`
`test_no_firebase_persistence_in_gate`. None of them is a file this change touches, and all
thirteen are red on `main` before it.

Attribution is by node identity, never by count: the passed count (6875) moves with the
installed dependency set and says nothing about this change.

## 9. CI on the submitted head — including the new job, which this PR itself triggers

`gh pr checks 921` on `3a32e9a2`: **16 pass, 1 fail, 1 pending** (plus the two matrix legs of the
new job, counted in the passes).

The two legs of the job this PR adds ran and passed **in CI**, which is the runtime proof the
wiring guard can only assert in source:

```
integration-proof (church-media-os, .../church-media-os, 93acb10f...)   pass  52s
integration-proof (rhema-farm-os,  .../rhema-farm-os,  8c6c6ac8...)     pass  1m18s
```

Both legs also executed the new manifest re-derivation step against the pinned checkout, so the
fixtures repaired here are proven against the product revisions they name.

Also green: `adapter-conformance`, `register-integrity`, `trigger-coverage`, `boot-syntax`,
`baseline-fingerprint`, `test`, `verdict-step-integrity`, `Full-history secret scan`.

### The one red is pre-existing debt in the base tree

`provider-routing` fails at `tests/architecture/test_layer_boundaries.py::test_no_layer_inversions`
with **one** violation:

```
docs/programme/evidence/pulse-82/legacy-db-probe.py:
  Layer 5 imports from Layer 2: 'solspire.organisation_workspace_manager' (ADR-015)
```

That file predates this pulse by 23 pulses and this change does not touch it. Re-run in a
detached worktree at `main` `08898620`, the same node fails with the same violation, so it is
**not attributable to this branch**. It surfaces here only because `provider-routing` is
path-filtered and this PR matches its filter — the same class already recorded in this
repository ("a path-filtered gate's red can surface on an unrelated PR; the failing assertion can
live in the base tree").

**Not repaired here, deliberately.** Registering the import in `REGISTERED_ARCHITECTURAL_DEBT`
needs an owner, a workstream and an exit criterion, and `LAYER_MAP.py` carries a freeze rule that
forbids adding entries casually. It is a separate bounded change.
