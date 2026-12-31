# Pulse 65 — the adapters declared a contract version the platform never read

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 65
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — integration contract, directive section E item 10
**Directive section J report:** section 9

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Every claim below was re-read from GitHub or re-measured in
this sandbox.

| Claim | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` | `gh api .../commits/main` | `3716ef77` — unchanged since pulse 46 |
| Arkadia open drafts = 12 (pulse 46 §8) | `gh pr list --state open` | **stale** — **18** open drafts (#863–#880) |
| Security F-1 / F-1b repairs unmerged (pulse 46 blocker 1) | `pulls/852`, `pulls/856` | **merged** — rank 1 is closed |
| #855, #857, #858, #860, #861 unmerged | `pulls/<n>` | **all merged** |
| Media OS `main` = `df3dd60d`, red | `commits/main` | unchanged; **6** open drafts (#20–#25) |
| Farm OS `main` = `f8e10472`, red | `commits/main` | unchanged; **9** open drafts (#14–#22) |
| The register could not receive a pulse | `pulls/880`, `commits/b74e3a36/check-runs` | **reconciled** — #880 is a 98-file append carrying pulses 47–63, 15/15 checks `success` |
| `main` is green at `3716ef77` | `commits/3716ef77/check-runs` | **confirmed**, 19/19 `success`/`skipped` |

Two corrections to the register, stated rather than silently applied: the Arkadia queue is **18**,
not 12, and **every** pulse-46 blocker that named a specific PR is now closed. What remains is the
product pipelines, which are still red because their repairs are still unmerged.

## 2. Move selection (directive section F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security — F-1 (credential mutation) and F-1b (credential reads) accepted anonymous callers | **No — closed.** Both repairs merged (#852, #856). |
| 2 | Architectural dependencies — CONTRACT-01/02 unratified | **No.** Owner authority. |
| 3 | **Broken pipelines** — Media OS and Farm OS `main` do not build | **No.** Repairs #20 (media) and #14 (farm) exist, are green, and are unmerged. BLOCKED on human merge. |
| 4 | Missing universal capabilities | **No — occupied.** `solspire/platform_workspace_router.py`, `platform_task_entity.py`, `platform_entity_envelope.py`, `platform_organisation_entity.py`, `organisation_workspace_manager.py`, `platform_project_entity.py` and the four OpenAPI/foundation test files are all touched by #863–#866. A new slice would be a competing branch on the same files. |
| 5 | **Missing integration contracts** — directive section E item 10, "backward compatibility" | **Yes.** No open head touches `solspire/platform_contract.py`, `solspire/platform_adapter_conformance.py` or the conformance workflow. Nothing in the programme measured version compatibility. |
| 6–8 | Product workflows, acceptance suites, ops docs | Blocked by rank 3, or owned by an open head. |

Rank 5 was selected.

## 3. The defect

**Both product adapters declare `X-Arkadia-Contract-Version`, and no platform code read it.**

```
$ grep -rn "Contract-Version" --include=*.py solspire/ api/ kernel/
(exit 1 — zero matches)
```

`tests/fixtures/adapter_conformance/church-media-os.json` and `rhema-farm-os.json` both list it in
`request_headers`; those fixtures are derived from the adapters' own `contract.ts` / `client.ts` by
`scripts/derive_adapter_manifest.py`, so the declaration is the products' real claim.

The consequence is exactly what section E item 10 forbids. A caller written against version 1 and a
caller written against a future version 2 were **indistinguishable** to the platform: it answered
both in the version-1 shape regardless of what was declared. A caller could not discover that it was
talking to a platform it was not written for, and the platform could not refuse one.

**The oracle that exists to catch this could not see it.** `check_declaration` judged endpoints,
error-envelope paths and installation states — every one derived from the platform — but for headers
it required exactly one, the correlation header. Measured on `main` `3716ef77` with the header
deleted from a manifest:

```
church-media-os.json: declaring NO contract-version header -> findings []
rhema-farm-os.json:   declaring NO contract-version header -> findings []
```

(`evidence/pulse-65/pre-repair-measurement.txt`.) A declaration the platform ignores was reported
conformant.

## 4. The bounded move

Three surfaces, one property, plus the gate that selects them.

| Change | Path |
| --- | --- |
| Transport-level version negotiation, in the route class the platform already uses | `solspire/platform_contract.py` |
| The oracle's header requirement, derived from the contract module instead of hardcoded | `solspire/platform_adapter_conformance.py` |
| The guard: 26 nodes, behavioural, over the real router | `tests/test_platform_contract_version_negotiation.py` (new) |
| Gate selection: both `paths` filters and a new executing step | `.github/workflows/platform-adapter-conformance.yml` |
| This record, the register append, the captured evidence | `docs/programme/` |

**No router file was edited.** `PlatformContractRoute` is already the `route_class` of the platform
router (`solspire/platform_workspace_router.py:36`), so a check inside `get_route_handler` applies to
every platform route without touching the file that #863–#866 all modify. That is what made rank 5
reachable while rank 4 is occupied.

### What the negotiation does

| Caller | Result |
| --- | --- |
| sends no version header | served — every existing caller keeps working |
| declares `1`, `v1`, `V1`, ` 1 ` | served |
| declares `2`, `v2`, `0`, `1.0`, `latest` | **409** `CONTRACT_VERSION_UNSUPPORTED`, in the section-6 envelope, `X-Request-Id` echoed, **before the handler runs** |
| declares an unserved version on an unregistered path | **404** — the refusal never invents a route |
| declares no version and holds no token | **401** `IDENTITY_REQUIRED` — negotiation did not displace identity for the ordinary caller |

The served version is **derived** (`served_contract_version()` reads
`platform_product_registry.CONTRACT_VERSION`), not restated. The machine code is the same one the
registry already uses for its install-time refusal, so a client branches on one code whether the
mismatch is found at the transport boundary or inside the installation flow.

### What the oracle now judges

`CONTRACT_REQUEST_HEADERS` in `platform_contract.py` is the single declaration of the headers the
contract reads. `platform_facts()` derives its requirement from that tuple, so a manifest that omits
a header the platform reads is `CONTRACT_HEADER_ABSENT` (or `CORRELATION_HEADER_ABSENT`, the
pre-existing code, when the header is the correlation one). Deleting the contract-version header now
produces a finding where it previously produced none.

Both committed manifests declare both headers and remain **conformant** — the repair added a
requirement the products already meet, which is the only acceptable direction for a conformance
oracle.

## 5. Tests, controls and CI

| Measurement | Command | Result |
| --- | --- | --- |
| The new guard | `pytest -q tests/test_platform_contract_version_negotiation.py` | **26 passed** |
| The whole conformance lane | `pytest -q tests/test_platform_adapter_conformance.py tests/test_derive_adapter_manifest.py tests/test_platform_adapter_conformance_ci_wiring.py tests/test_platform_cross_product_isolation.py tests/test_platform_integration_proof.py tests/test_platform_contract_version_negotiation.py` | **140 passed, 1 skipped** |
| Generic CI invariants + gate selection | `pytest -q tests/test_ci_gate_trigger_coverage.py tests/test_workflow_injection_boundary.py tests/test_gate_filter_selection.py tests/test_platform_adapter_conformance_ci_wiring.py` | **373 passed** |
| Architecture | `pytest -q tests/architecture` | **11 passed** |
| CP10 mutation boundary on the new paths | `python scripts/cp10_mutation_boundary_policy.py --judge` | **PASS**, exit `0` |

**Live negative control A** (`evidence/pulse-65/negative-control.txt`). The negotiation block was
removed from `PlatformContractRoute.contract_handler` in the real module — the pre-repair shape, at
the definition so every platform route inherits it. Result: **8 failed, 18 passed**, and the eight
are exactly the refusal assertions (`test_an_unserved_version_is_refused` ×5,
`test_the_refusal_is_in_the_documented_envelope_and_echoes_the_correlation_id`,
`test_negotiation_runs_before_the_handler_so_a_refused_caller_cannot_mutate`,
`test_a_negotiation_refusal_precedes_identity_on_a_registered_platform_route`). The file was restored
byte-identically (`sha256 de780bab…` before and after, `git diff --stat` empty) and the suite
returned to 26 passed.

**Live negative control B** (`evidence/pulse-65/negative-control-oracle.txt`). The oracle's
requirement was reverted to correlation-only in the real module. Result: **2 failed, 55 passed** —
`test_a_manifest_that_omits_a_contract_header_is_flagged[x-arkadia-contract-version]` and the
pre-existing `test_control_missing_correlation_header`. Restored byte-identically
(`sha256 d81d7c46…` both sides).

**One test-side pin was updated, not deleted.** `test_control_missing_correlation_header` dropped
*both* contract headers and asserted a single code, because the correlation header was the only one
judged. It now asserts both codes, and its comment records that the single-code expectation was the
defect. This is the recurring class this repository records: a test that pins the pre-repair shape.

### Full-suite regression, attributed by node identity

Both trees were run in this sandbox, same command, same dependency set
(`PYTHONPATH=$PWD/archive/legacy_python python3 -m pytest tests/ -q -rEf --continue-on-collection-errors`):

| Tree | Result | Failing/error nodes |
| --- | --- | --- |
| `main` `3716ef77` (detached worktree) | 15 failed, **6450** passed, 33 skipped, 2 xfailed, 1 error | **16**, `sha256 dd1dbfd5…` |
| this branch | 15 failed, **6476** passed, 33 skipped, 2 xfailed, 1 error | **16**, `sha256 dd1dbfd5…` |

`comm -3` between the two sorted node lists is **empty** — no node failed on the branch that passed
on `main`, and no pre-existing failure was masked. The `+26` is attributed by `--collect-only`, not
inferred: the new guard collects exactly **26** nodes
(`evidence/pulse-65/collect-new-file.txt`), and no new workflow file was added, so the generic
workflow-scanning suites gained nothing by construction.

The sixteen pre-existing nodes are `tests/test_autonomy.py` (the CE-01 module-vs-package collision,
sovereign-reserved), `test_ais_w2_living_gate_grove_handoff.py::test_no_firebase_persistence_in_gate`,
`test_forge_openapi_security_boundary.py::test_forge_uses_the_declared_sovereign_header_not_a_body_secret`,
`test_arkadia_one_foundation_acceptance.py::test_no_row_claims_progress_without_an_executable_assertion`,
the two OpenAPI boundary pins, and ten from `tests/test_mission_lifecycle_adapter_contract.py`
(they need `web/arkadia_console/node_modules`, an environment-only condition). The three that could
plausibly have been mine — the two OpenAPI boundary pins and the foundation-acceptance row pin —
were re-measured **on `main` in a detached worktree before the repair** and fail identically there.

**CI is NOT CLAIMED at this head.** It is unread at the time of writing; the gate that executes the
guard now selects the guard, both contract modules and itself.

## 6. Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 Architecture | the contract declared a correlation header only; the adapters' version declaration had no counterpart | **bound** — one declaration (`CONTRACT_REQUEST_HEADERS`) serves both the negotiation and the oracle |
| G2 Implementation | version negotiation absent | **present** in the transport contract, on every platform route |
| G3 Security | an unserved-version caller reached the handler | **fail-closed refusal before the handler**, with a negative control proving a refused caller cannot mutate |
| G4 Testing | nothing measured version compatibility | **+26 nodes**, two live controls |
| G5 CI | — | **UNKNOWN at this head** until its checks are read |
| G6 Integration | read-only discovery and revocation proven per product | **advanced, not closed** — item 10 now has a platform-side mechanism, but no product adapter was re-derived and the deployed leg remains unmeasured |
| G7 Operational acceptance | OPEN | **OPEN** — no authorised identity, no representative data |
| G8 Operations | runbook on #860 | unchanged here |
| G9 / G10 | OPEN | OPEN — no acceptance, no deployment |

**No programme gate was closed.**

## 7. What this does not claim

- **No product adapter was changed.** The manifests already declared the header; the platform now
  honours it. Re-deriving the manifests against the products' current heads is product work, and
  both product `main`s are red.
- **No deployed environment was contacted.** Every measurement is in-process or against a
  loopback/disposable store.
- **The refusal is a transport-level rule, not an entitlement.** A caller declaring a served version
  is admitted to the identity boundary exactly as before; nothing here grants or withholds a product
  capability.
- **A negotiation refusal precedes identity for a caller that declares a version.** That ordering is
  deliberate and pinned: the served version is already public in `PLATFORM_PREFIX` and in the
  catalogue, and the refusal is scoped to registered routes, so an unregistered path still answers
  `404`. A caller that declares **no** version still meets the identity boundary first.
- **No merge, no deployment, no data mutation, no credential change, no acceptance.**

## 8. Queue state at the end of this pulse (measured)

| Repository | `main` | Open drafts | Note |
| --- | --- | --- | --- |
| Arkadia | `3716ef77` | **18** (#863–#880) + this branch | #880 reconciles the register and carries pulses 47–63 |
| church-media-os | `df3dd60d` | **6** (#20–#25) | `main` red; #20 is the green repair |
| rhema-farm-os | `f8e10472` | **9** (#14–#22) | `main` red; #14 is the green repair |

This branch touches `solspire/platform_contract.py`, `solspire/platform_adapter_conformance.py`,
`tests/test_platform_contract_version_negotiation.py`, `tests/test_platform_adapter_conformance.py`
and `.github/workflows/platform-adapter-conformance.yml` — **none** of which any open head touches.
It also appends §29 to the register, which #880 also appends to: that is one hunk at end-of-file and
the resolution is a union (§28 then §29). The composition was **measured**, not assumed — see
`evidence/pulse-65/composition-with-880.txt`.

## 9. Directive section J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
**PULSE:** 65
**SANDBOX:** fresh session; three repositories re-read before any mutation
**DELIVERABLE:** Arkadia One (Deliverable 1) — integration contract, directive section E item 10
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `3716ef77bebfd3b60b75a3745cc0af6b1e96f634`
**FINAL SHA:** this branch's head (recorded in the PR; the register cannot contain its own hash)
**BOUNDED MOVE:** make the platform honour the contract-version header its adapters declare, and make
the conformance oracle judge every header the contract reads instead of one.
**IMPLEMENTATION:** transport-level negotiation in `PlatformContractRoute` with a fail-closed 409 in
the section-6 envelope; `CONTRACT_REQUEST_HEADERS` as the single declaration; the oracle's header
requirement derived from it; 26-node guard; both workflow filters and a new executing step.
**TESTS:** 26 passed (guard); 140 passed / 1 skipped (conformance lane); 373 passed (generic CI
invariants); 11 passed (architecture); two live negative controls (8 failed / 18 passed, and
2 failed / 55 passed) restored byte-identically.
**CI:** UNKNOWN at this head until read.
**PR:** draft, this branch, base `main`.
**EVIDENCE:** `docs/programme/evidence/pulse-65/`.
**GATES CLOSED:** none.
**GATES OPEN:** G1/G2/G3/G4 advanced; G5 UNKNOWN at head; G6 advanced-not-closed; G7, G8, G9, G10
open; CONTRACT-01/02 unratified.
**BLOCKERS:** rank 3 — media `main` and farm `main` are red and their repairs (#20, #14) are green and
unmerged, so no product branch can produce a trustworthy verdict; rank 2 — contract ratification is
owner authority; rank 4 — every remaining capability row is claimed by #863–#866.
**NEXT PULSE:** rank 3 is still blocked on a human merge, and rank 4 is still occupied by the
#863–#866 stack, so the next eligible move is the remaining section E item in the free lane: **§E
item 8, failure isolation between the two products when one adapter's transport fails** — the proof
harness records per-product scenarios but nothing asserts that one product's outage leaves the
other's discovery, installation row and audit trail untouched *at the platform boundary*, and
`tests/test_platform_cross_product_isolation.py` covers state independence, not transport failure.
If #20 and #14 merge first, take instead the first Media OS product acceptance suite tied to a named
domain, which is rank 6 and only then trustworthy.
**AUTHORITY REQUIRED:** human merges (#863–#866 as a stack, #880, this branch, media #20–#25, farm
#14–#22); ratification of CONTRACT-01/02; the entitlement-source and machine-identity decisions; any
deployment or commissioning act.
**STATUS:** COMPLETE (the bounded move landed on a branch, tested, with two live controls). Not
merged, not deployed, not accepted.
