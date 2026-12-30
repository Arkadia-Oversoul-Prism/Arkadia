# Pulse 66 — an uncoded, uncorrelated 500 made failure isolation unproviable

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 66
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — directive section E item 8, failure isolation
**Directive section J report:** section 9

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Every claim below was re-read from GitHub or re-measured in
this sandbox.

| Claim | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` | `gh api .../commits/main` | `3716ef77` — **confirmed**, and its checks are **18 success / 2 skipped** |
| Arkadia open drafts = 18 (pulse 65 §8) | `gh pr list --state open` | **stale** — **19** open drafts (#863–#881) |
| Rank 1 (security F-1 / F-1b) closed | `pulls/852`, `pulls/856` | **merged** (`77f80082`, `58134ab9`); also `#855`, `#857`, `#858`, `#860`, `#861`, `#862` merged |
| Media OS `main` = `df3dd60d`, red | `commits/df3dd60d/check-runs` | unchanged — `Typecheck, lint, tests, build` **failure**, `validate` **failure** |
| Farm OS `main` = `f8e10472`, red | `commits/f8e10472/check-runs` | unchanged — `validate-and-test` **failure**, `validate` **failure** (two `backup` runs `success`) |
| Media queue = 6 (#20–#25) | `gh pr list` incl. `baseRefName` | confirmed, and it is a **6-deep stack**: #21→#20, #22→#21, #23→#22, #24→#23, #25→#24 |
| Farm queue = 9 (#14–#22) | same | confirmed; #15–#21 stacked on #14, #22 on `main` |

Two corrections to the register, stated rather than silently applied: the Arkadia queue is **19**,
not 18, and both product queues are **stacks**, so their merge order is a chain rather than a set —
merging #20 without #21–#25 strands five heads, and the same is true of #14 with #15–#21.

## 2. Move selection (directive section F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security — F-1 (credential mutation) and F-1b (credential reads) | **No — closed.** Both merged. |
| 2 | Architectural dependencies — CONTRACT-01/02 unratified | **No.** Owner authority. |
| 3 | Broken pipelines — Media OS and Farm OS `main` do not build | **No.** Repairs #20 (media) and #14 (farm) are green and unmerged; BLOCKED on human merge. |
| 4 | Missing universal capabilities | **No — occupied.** #863–#866 hold `platform_workspace_router.py`, the task/envelope/organisation/project entity modules and the OpenAPI pins. |
| 5 | Missing integration contracts — section E item 8, **failure isolation** | **Yes.** Nothing measured what the platform returns *when it fails*, and no open head touches `tests/test_platform_failure_isolation.py` or `scripts/platform_integration_proof.py`. |
| 6–8 | Product workflows, acceptance suites, ops docs | Blocked by rank 3, or contended. |

Rank 5 was selected, and the free-lane condition was verified by inventorying every path touched by
all 19 open heads (`gh api pulls/<n>/files`) before writing a line.

## 3. The defect

**An unexpected failure on a platform path did not obey CONTRACT-02 section 6.**

Section 6 fixes one error shape for *every* failure of `/api/platform/v1`, and section 8 item 7
requires an adapter to branch on `error.code` and never turn *unavailable* into an empty success.
Measured on `main` `3716ef77`, with a failure planted at the definition
(`ProductRegistry._transition`, the single method every installation transition passes through) and
the platform router mounted exactly as `api/main.py` mounts it:

```
status:       500
content-type: text/plain; charset=utf-8
x-request-id: None
body:         Internal Server Error
```

No machine code. No correlation id. The adapter has nothing to branch on and the operator has
nothing to quote. That is a failure-isolation defect in the strict sense the directive means: a
failure that arrives uncoded and uncorrelated is indistinguishable from a transport failure
*outside* the platform, so "the platform failed for product A" and "the network failed on the way to
the platform" look identical to every consumer.

The envelope already covered 401, 403, 404, 409, 422 and 429. The one case it did not cover was the
case where the platform is actually broken.

## 4. The bounded move

| Change | Path |
| --- | --- |
| The repair: `INTERNAL_ERROR` in the section-6 envelope, last in the catch chain | `solspire/platform_contract.py` |
| The guard: 19 nodes, behavioural, over the real router with two live installations | `tests/test_platform_failure_isolation.py` (new) |
| The operational counterpart: one new scenario, recorded on **both** product paths | `scripts/platform_integration_proof.py` |
| Gate selection: both `paths` filters and a new executing step | `.github/workflows/platform-adapter-conformance.yml` |
| This record, the register append, and the captured evidence | `docs/programme/` |

Three properties of the repair are load-bearing:

* **It is last in the chain.** `except Exception` runs only after `RequestValidationError` and
  `StarletteHTTPException`, so every failure that already carries a documented code keeps it. A
  broad catch placed first would turn a 403 into an apparent outage — the polarity cases below pin
  that it does not.
* **It publishes nothing about the failure.** The exception's message goes to the platform log with
  the correlation id; the caller receives the neutral contract code. Section 4.3 forbids reflecting
  credential-shaped detail, and an internal message is attacker-influenced in the general case.
  Measured with a planted `postgres://adapter:sup3rs3cret@db.internal/platform` message: the
  response body contains neither `sup3rs3cret` nor `db.internal`.
* **It is scoped to the platform prefix.** The envelope comes from `PlatformContractRoute`, which
  only the platform router uses. A sibling router raising the same exception still answers
  `text/plain` with no correlation id — asserted in-suite, so the repair cannot silently spread to
  surfaces it was never scoped to touch.

`_internal_error_response` is deliberately **private**: it keeps this change out of the module's
`__all__`, which is the one region a stacked sibling pulse also edits.

## 5. What the measurement found

**The state-isolation half already held; the failure-contract half did not.**

| Property | Measured | Verdict |
| --- | --- | --- |
| A's failure leaves B readable | A `500`, B `GET` `200` `ENABLED` | holds (pre-existing) |
| A's failure leaves B writable | A `500`, B suspend `200` `SUSPENDED` | holds (pre-existing) |
| A's failed write moves A's own row | A stays `ENABLED` | holds (pre-existing) |
| A's failed write leaves no provenance trace | audit rows byte-identical before/after | holds (pre-existing) |
| B's audit attribution is unaffected | `PRODUCT_SUSPENDED` rows name only B's installation | holds (pre-existing) |
| A recovers once the fault clears | A suspend `200` after the fault is removed | holds (pre-existing) |
| A failure does not poison a new workspace | second workspace, both products install `201` `ENABLED` | holds (pre-existing) |
| An unexpected failure is coded and correlated | `500` + `INTERNAL_ERROR` + echoed `X-Request-Id` | **repaired** |
| Documented refusals keep their own codes | 401 `IDENTITY_REQUIRED`, 403 `WORKSPACE_FORBIDDEN`, 409 `PRODUCT_INSTALLATION_CONFLICT`, 422 `PRODUCT_NOT_REGISTERED`, 422 `VALIDATION_FAILED` | pinned |

Two behaviours are recorded because they are contract questions, not defects and not repaired here:
an unknown **product id** is a `422 PRODUCT_NOT_REGISTERED` rather than a `404` (it is classified as
a workspace-invalid input, and the code is specific either way, so an adapter can branch), and a
failed operation writes **no audit row**. The audit chain is workspace-scoped and a failure can occur
before the workspace resolves, so failure auditability is a recorded gap rather than a proven
property.

## 6. Tests, controls and CI

| Measurement | Command | Result |
| --- | --- | --- |
| The new guard | `pytest -q tests/test_platform_failure_isolation.py` | **19 passed** |
| The whole conformance lane | `pytest -q tests/test_platform_adapter_conformance.py tests/test_platform_adapter_conformance_ci_wiring.py tests/test_platform_integration_proof.py tests/test_platform_cross_product_isolation.py tests/test_platform_failure_isolation.py tests/test_derive_adapter_manifest.py` | see §6.2 |
| Generic CI invariants + gate selection | `pytest -q tests/test_ci_gate_trigger_coverage.py tests/test_workflow_injection_boundary.py tests/test_gate_filter_selection.py …` | **446 passed, 1 skipped** |
| Operational proof, Media OS | `python scripts/platform_integration_proof.py --product-repo ../church-media-os` | **12/12 PASS**, exit `0`, incl. `platform.failure_isolation` |
| Operational proof, Farm OS | `… --product rhema-farm-os --product-repo ../rhema-farm-os` | **14/14 PASS**, exit `0`, incl. `platform.failure_isolation` |

### 6.1 Live negative control

The repair clause was removed from `PlatformContractRoute.contract_handler` in the **real** module —
the pre-repair shape, at the definition so every platform route inherits it
(`evidence/pulse-66/negative-control.txt`). Result: **6 failed, 13 passed**, and the six are exactly
the envelope assertions (`test_an_unexpected_failure_returns_the_documented_envelope`,
`test_the_failure_is_json_not_plain_text`,
`test_the_failure_response_echoes_the_correlation_id_the_caller_sent`,
`test_a_failure_without_a_correlation_id_still_gets_one`,
`test_the_failure_does_not_publish_the_exception_message`,
`test_the_platform_envelope_is_not_a_vacuous_true`). The file was restored byte-identically
(`sha256 1cfdb2a3…` before and after, `git diff --stat` unchanged) and the suite returned to
19 passed.

The thirteen that stayed green are the isolation assertions. That is the honest reading: **the
isolation half of this guard proves a property that already held**, and only the envelope half is a
repair. Reporting the whole file as a repair would overstate it.

### 6.2 The two operational runs

Each booted the **real** `/api/platform/v1` router on a loopback port with a disposable store and
drove the product's **own** adapter entry point (`scripts/arkadia-integration-proof.ts` via `tsx`)
over HTTP, at product revisions `df3dd60d` (Media) and `f8e10472` (Farm). No deployed origin and no
production data were touched. Both runs exercised the new scenario with a caller-supplied
correlation id and confirmed that neither refusal moved either product's installation row.

### 6.3 Full-suite regression, attributed by node identity

Both trees were run in this sandbox, same command, same dependency set, on a **full** (non-shallow)
clone (`PYTHONPATH=$PWD/archive/legacy_python python -m pytest tests/ -q -rEf
--continue-on-collection-errors`):

| Tree | Result | Failing/error nodes |
| --- | --- | --- |
| `main` `3716ef77` (detached worktree) | 14 failed, **6450** passed, 34 skipped, 2 xfailed, 1 error | **15**, `sha256 551609b6…` |
| this branch `b7ac4fe3` | 15 failed, **6469** passed, 33 skipped, 2 xfailed, 1 error | **16**, `sha256 dd1dbfd5…` |

`comm -3` is **not** empty, and the single node only on the branch is
`tests/test_forge_openapi_security_boundary.py::test_forge_uses_the_declared_sovereign_header_not_a_body_secret`.
It is **not** caused by this change, and the evidence is direct rather than argued:

* it **passes in isolation on both trees** (1 passed each);
* its full-suite failure is `assert 429 == 403`, with the captured log line
  `[RL] 429 key=ip:testclient|/api/ path=/api/forge retry=4` — the shared in-memory limiter, keyed
  by client IP with a wall-clock 60-second window;
* `tests/test_platform_failure_isolation.py` mounts **no** middleware and sorts **after** this file,
  so it cannot fill that bucket.

Whether 120 anonymous requests to `api.main.app` land inside one 60-second window depends on machine
speed and file order, which is why the same node is present in pulse 65's baseline and absent from
this run's `main` measurement. **The node set is stable up to one known timing artifact; the counts
are not.** The `+19` is attributed by `--collect-only` (`evidence/pulse-66/collect-new-file.txt`),
not inferred: the new guard collects exactly **19** nodes, and no workflow file was added.

The fifteen pre-existing nodes on `main` are `tests/test_autonomy.py` (the CE-01 module-vs-package
collision, sovereign-reserved), `test_ais_w2_living_gate_grove_handoff.py::test_no_firebase_persistence_in_gate`,
`test_arkadia_one_foundation_acceptance.py::test_no_row_claims_progress_without_an_executable_assertion`,
two OpenAPI boundary pins, and ten from `tests/test_mission_lifecycle_adapter_contract.py` (they need
`web/arkadia_console/node_modules`, an environment-only condition). None of them is touched by this
pulse.

### 6.4 Composition, measured rather than assumed

`evidence/pulse-66/composition.txt`. This branch merges **#881** with **zero conflicted paths** even
though both edit `solspire/platform_contract.py` and the same workflow — the response builder is
private (no `__all__` change) and the new clause sits after #881's negotiation block. The composed
conformance lane reads **117 passed**. It merges **#880** with zero conflicts too.

**#880 and #881 conflict with each other** on the register's tail, because both append a section at
end-of-file. That is pre-existing and not caused here; this pulse's own append makes the tail a
three-way union whose only correct resolution is a union of the appended blocks.

### 6.5 CI on this head

Measured at `5abff9e2`, the head this record is committed on:

| Check | Result | Attribution |
| --- | --- | --- |
| `adapter-conformance` | **pass** (39 s) | **the gate that now executes this pulse's guard**, and it passed on the head that carries the repair — runtime-proven wiring, not a source-level claim |
| `test`, `boundary`, `boot-syntax`, `trigger-coverage`, `verdict-step-integrity`, `posture-currency`, `stellar-contract`, `mvp2-validation`, `provider-forensics`, `root-doc-deployment-host`, `Full-history secret scan`, `beta-beta-01-english`, `beta-beta-02-hausa`, `bundle-beta-evidence` | pass | — |
| `router-composition` | **fail** | **pre-existing.** The failing node is `tests/test_arkadia_one_foundation_acceptance.py::test_no_row_claims_progress_without_an_executable_assertion` ("Error handling, observability and recovery: `test_a_documented_recovery_procedure_is_executed` is not defined here"), which is one of the fifteen nodes that fail on `main` itself. The workflow is path-filtered and `main` `3716ef77` carries **no** run of it, so this pulse's paths surfaced debt that was already there. |
| `security-metadata` | **fail** | **pre-existing.** `tests/test_openapi_boundary_determinism.py::test_every_composed_operation_keeps_its_adjudicated_boundary` — "expected the 392-operation inventory, got 399" — also one of `main`'s fifteen nodes. This pulse adds no route to `api.main.app`, so it cannot move that count. |

Both failures are the stale-pin class already recorded in the register, and repairing either would be
an unrelated scope expansion: the 399-operation inventory is a pin that merged pulses have outgrown,
and the acceptance-row node names a test that no revision defines. They are **reported, not repaired**.

`main` `3716ef77` carries neither check at all, so "green on `main`" is not available for them as a
control — the control is the failing-node set of `main`'s full suite, and both nodes are in it.



## 7. Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 Architecture | section 6's "every failure" clause had one unbound case | **bound** — the 500 now passes through the same contract module as 401/422 |
| G2 Implementation | an unexpected platform failure emitted no contract payload | **present**, scoped to the platform router |
| G3 Security | an internal message could only be kept off the wire by never failing | **the failure response publishes a neutral code**, with a negative control proving the secret-bearing message is not reflected |
| G4 Testing | nothing measured the platform's failure contract or cross-product failure confinement | **+19 nodes**, two live controls, one operational scenario on each product path |
| G5 CI | — | **UNKNOWN at this head** until its checks are read; the gate that executes the guard now selects it and both modules it judges |
| G6 Integration | read-only discovery, revocation and cross-product isolation proven per product | **advanced, not closed** — item 8 now has both a platform mechanism and an operational record, but the **deployed** leg remains unmeasured |
| G7 Operational acceptance | OPEN | **OPEN** — no authorised identity, no representative data |
| G8 Operations | runbook on #860 | unchanged here |
| G9 / G10 | OPEN | OPEN — no acceptance, no deployment |

**No programme gate was closed.**

## 8. What this does not claim

- **No audit row is written for a failed operation.** Failure auditability is a recorded gap, not a
  property this pulse proves. A separate bounded move would have to decide whether the audit chain
  can carry a failure that never resolved a workspace.
- **No deployed environment was contacted.** Every measurement is in-process or against a loopback
  origin with a disposable store; G6's deployed leg stays unmeasured, and Firebase token-signature
  verification remains BLOCKED.
- **No product adapter was changed.** Both products' adapters already consumed the envelope; the
  platform now emits it for its own failures too.
- **The `429` leg is not exercised here.** It belongs to the shared limiter (`api/rate_limit.py`),
  which already delegates to `rate_limited_response`; this pulse neither changed it nor measured it.
- **No merge, no deployment, no data mutation, no credential change, no acceptance.**

## 9. Directive section J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
**PULSE:** 66
**SANDBOX:** fresh session; three repositories re-read before any mutation
**DELIVERABLE:** Arkadia One (Deliverable 1) — failure isolation, directive section E item 8
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `3716ef77bebfd3b60b75a3745cc0af6b1e96f634`
**FINAL SHA:** this branch's head (recorded in the PR; the register cannot contain its own hash)
**BOUNDED MOVE:** make every failure of the platform prefix — including one nothing anticipated —
arrive in the CONTRACT-02 section 6 envelope with a correlation id, and prove that one product's
failure leaves the other product's reads, writes, rows and audit trail intact.
**IMPLEMENTATION:** an `INTERNAL_ERROR` envelope clause last in `PlatformContractRoute`'s catch
chain, with the failure logged and not published; a 19-node guard with a per-code polarity control
and an in-suite pre-repair control; a `platform.failure_isolation` scenario on both product paths of
the operational proof; the workflow filters and the step that select the guard.
**TESTS:** 19 passed (guard); 446 passed / 1 skipped (generic CI invariants and gate selection);
Media proof 12/12 PASS; Farm proof 14/14 PASS; one live negative control (6 failed / 13 passed)
restored byte-identically.
**CI:** UNKNOWN at this head until read; the gate that executes the guard selects the guard, the
contract module and the proof harness.
**PR:** draft, this branch, base `main`.
**EVIDENCE:** `docs/programme/evidence/pulse-66/`.
**GATES CLOSED:** none.
**GATES OPEN:** G1/G2/G3/G4 advanced; G5 UNKNOWN at head; G6 advanced-not-closed; G7, G8, G9, G10
open; CONTRACT-01/02 unratified.
**BLOCKERS:** rank 3 — media `main` and farm `main` are red and their repairs are green and
unmerged, so no product branch can produce a trustworthy verdict; rank 2 — contract ratification is
owner authority; rank 4 — every remaining capability row is claimed by #863–#866.
**NEXT PULSE:** rank 3 is still blocked on a human merge and rank 4 is still occupied, so the next
eligible move is the last unproven clause of section E: **item 7, provenance and audit trails across
the boundary** — the platform proves attribution of installation transitions, but nothing proves that
an adapter reading the audit trail sees a chain it can *verify* end to end (the
`/audit/verification` endpoint exists and is exercised by no product and no guard), nor that a
product's own provenance distinctions survive the boundary intact.
**AUTHORITY REQUIRED:** human merges (#863–#866 as a stack, #880, #881, this branch, media #20–#25,
farm #14–#22); ratification of CONTRACT-01/02; the entitlement-source and machine-identity
decisions; any deployment or commissioning act.
**STATUS:** COMPLETE (the bounded move landed on a branch, tested, with two live controls). Not
merged, not deployed, not accepted.
