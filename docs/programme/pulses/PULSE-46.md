# Pulse 46 — cross-product authorization and isolation had no test, and the harness could only see one product

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 46
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — cross-product integration evidence
**Directive section J report:** section 9

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Each claim was re-read from GitHub.

| Claim inherited from pulse 35 / the register | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` | `git log`, `gh api .../commits/main` | **advanced** to `accd44b8` (#847, #848, #849, #850) |
| Arkadia open drafts = **0** (register §0.5) | `gh pr list --state open` | **stale** — **12** open drafts (#851–#861) |
| Media OS `main` = `f53fe438` | `gh api .../commits/main` | **advanced** to `df3dd60d`, `CI` **failure**, `validate` **failure** |
| Farm OS `main` = `241ae03c` | same | **advanced** to `f8e10472`, `validate` **failure**, `validate-and-test` **failure** |
| Media #20 / Farm #14 repair `main` | `check-runs` at their exact heads | **confirmed green** on both; both **unmerged** |
| Pulse 45's composition (#861) is green | `commits/e8494a5d.../check-runs` | **confirmed** — 25 runs, all `success`, `mergeStateStatus: CLEAN` |
| `main` is green at `accd44b8` | same API, full 40-char SHA | **confirmed except** `production-read-only-probe: cancelled` (#858 repairs it) |

Two corrections to the register, stated rather than silently applied: the Arkadia draft queue is
**not** empty (12), and both product repositories have moved *and stayed red* — their repairs are
green but unmerged, so the pipelines remain broken until a human merges #20 and #14.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | **Security** — F-1 (credential-mutating routes) and F-1b (credential reads) accepted anonymous callers | **No.** Both repairs exist and are green (#852, #856) and are **unmerged**. A new slice would be a competing branch on the same file — forbidden by §D and by pulse 45's own lesson. BLOCKED on human merge. |
| 2 | Architectural dependencies | No — CONTRACT-01/02 ratification is owner authority. |
| 3 | **Broken pipelines** — Media OS and Farm OS `main` do not build | **No.** Repairs exist (#20, #14), are green, and are unmerged. BLOCKED on human merge. |
| 4 | Missing universal capabilities | **No — occupied.** Every open technical row is claimed by an open head: Project entity (#857), audit read (#855), error envelope + recovery (#860), and rows 12/13 are reserved by CONTRACT-02 §2.6. |
| 5 | **Missing integration proofs** — directive §E items 4, 5, 8 and completion criterion §I item 5: "cross-product authorization and isolation are proven" | **Yes.** No test, no harness scenario, no evidence — and no open PR touches `scripts/platform_integration_proof.py`. |
| 6–8 | Product workflows, acceptance suites, ops docs | Blocked by rank 3 (red product mains) or contended (#860). |

Rank 5 was selected. The decisive fact is not that the property was believed to hold — it is that
**nothing measured it**: the operational harness drives exactly one product per run
(`--product` selects one), and every platform suite installs one product, so the two-installation
configuration that makes "cross-product" mean anything had never been built in this programme.

## 3. The bounded move

Two surfaces, one property, plus the gate that selects them.

| Change | Path |
| --- | --- |
| The guard: 20 nodes over the real router with **two live installations** | `tests/test_platform_cross_product_isolation.py` (new) |
| The operational counterpart: one new scenario, recorded on **both** product paths | `scripts/platform_integration_proof.py` |
| Gate selection: the guard is executed by a workflow that also selects it | `.github/workflows/platform-adapter-conformance.yml` |
| This record, the register append, and the captured evidence | `docs/programme/` |

The guard binds **CONTRACT-02 §9**, not observed behaviour. §9 makes the predicates conjunctive —
`valid human token` AND `active workspace membership` AND `active product installation /
entitlement` AND `active membership in P` AND `P's role permits the action` AND `P's resource policy
permits R` — and names the non-grant: a Church Media OS VIEWER role "does not become an Arkadia One
role or a role in Rhema Farm OS". The platform owns the first three predicates and none of the last
three, so the file proves exactly the platform's half and says so in its own docstring.

## 4. What the measurement found

**The property holds. No defect was found, and this pulse repairs nothing.** That is the result, not
a weaker version of one: §I item 5 required proof, and there was none.

Every behaviour below was measured on the real router (in-process) and re-measured over HTTP against
a running platform.

| Property | Measured |
| --- | --- |
| Two products are two entitlements | both install `201`, distinct installation ids, both `ENABLED`, listed together |
| Installing A does not enable B | `active_installation(B)` is `PRODUCT_INSTALLATION_NOT_FOUND`; `GET .../B` is `404` |
| Suspending A leaves B serving | A `SUSPENDED` and fails closed for use (`InstallationSuspended`), B `ENABLED` with an **identical row** (id, state, version) |
| Resuming A does not resume B | B stays `SUSPENDED` |
| Revoking B conceals only B | B `404` + not usable; A's row unchanged |
| Reinstall after revocation | new audited row; A's row unchanged |
| Refused installs leak nothing | unregistered `422`, unsupported version `409`, duplicate `409` — both rows unchanged, no partial insert |
| Refused transition | resuming an `ENABLED` installation is `409`; **neither** row moves |
| Unknown installation id | `404`; neither row moves |
| Idempotency key reuse across products | `409 idempotency_key_conflict`; the second product is **not** suspended (no cross-product replay) |
| MEMBER and GUEST | read installations `200`, refused every mutation (`403`) for **both** products; rows unchanged |
| Non-member | `404` for the list and for both products |
| Workspace suspended | both products fail closed, with `WORKSPACE_NOT_FOUND` — the *workspace* code, not the installation one |
| Audit attribution | `PRODUCT_INSTALLED(A)`, `PRODUCT_INSTALLED(B)`, `PRODUCT_SUSPENDED(A)`, `PRODUCT_REVOKED(B)` — each target is the installation it moved |

Two behaviours are recorded because they are contract questions, not because they are defects and
not because this pulse changed them:

* a **GUEST** may read installation metadata for every product in the workspace (`200`) while every
  mutation is refused. Same-tenant metadata is plausibly intended; whether a guest should see the
  product inventory is a CONTRACT-02 §9 question for the owner, not an agent edit.
* workspace suspension conceals at the **workspace** level, so an operator reading only the
  installation endpoint cannot distinguish "workspace suspended" from "product never installed".
  The distinct code (`WORKSPACE_NOT_FOUND` vs `PRODUCT_INSTALLATION_NOT_FOUND`) preserves the
  distinction for a reader that inspects it; the guard pins that.

## 5. Tests, controls and CI

| Measurement | Command | Result |
| --- | --- | --- |
| Guard alone | `pytest tests/test_platform_cross_product_isolation.py -q` | **20 passed** |
| Operational proof, Media OS | `python scripts/platform_integration_proof.py --product-repo ../church-media-os` | **11/11 PASS**, exit `0`, including `platform.cross_product_isolation` |
| Operational proof, Farm OS | `... --product rhema-farm-os` | **13/13 PASS**, exit `0`, including `platform.cross_product_isolation` |
| The proof's own guards | `pytest tests/test_platform_integration_proof.py -q` | **22 passed, 1 skipped** |
| Gate wiring + selection | `pytest tests/test_platform_adapter_conformance_ci_wiring.py tests/test_gate_filter_selection.py tests/test_ci_gate_trigger_coverage.py -q` | **305 passed** |

**Full-suite regression, attributed by node identity** (`evidence/pulse-46/regression.txt`). Both
trees were run in this sandbox with the same command and dependency set:

| Tree | Result | Failing/error nodes |
| --- | --- | --- |
| `main` `accd44b8` (detached worktree) | 11 failed, **6345** passed, 35 skipped, 2 xfailed, 1 error | **12**, `sha256 267d9933…` |
| this branch `f2e08409` | 11 failed, **6366** passed, 34 skipped, 2 xfailed, 1 error | **12**, `sha256 267d9933…` |

`comm -3` between the two sorted node lists is **empty**: no node failed on the branch that passed
on `main`, and no pre-existing failure was masked. The `+21` is attributed by `--collect-only`
rather than by inference — **6392 → 6412** collected nodes, exactly the new guard's 20 — leaving one
pre-existing node that *skipped* on the main run and executed on the branch run. That node is in
neither failing set; this pulse does not claim to have identified which it was. The twelve
pre-existing nodes are `tests/test_autonomy.py` (the CE-01 collection error, sovereign-reserved),
`test_ais_w2_living_gate_grove_handoff.py::test_no_firebase_persistence_in_gate`, and ten from
`tests/test_mission_lifecycle_adapter_contract.py` (they need `web/arkadia_console/node_modules`,
an environment-only condition).

The two operational runs are the point: each booted the **real** `/api/platform/v1` router on a
loopback port with a disposable SQLite store and drove the product's **own** adapter entry point
(`scripts/arkadia-integration-proof.ts` via `tsx`) over HTTP, at product revisions
`df3dd60d` (Media) and `f8e10472` (Farm). No deployed origin and no production data were touched.

**Live negative control** (`evidence/pulse-46/negative-control.txt`). `_transition` in the real
module was edited so its `UPDATE` dropped the `id=?` predicate — suspending product A also suspended
product B. That is the coupling the guard exists to catch, planted at the definition so every
call site inherits it. Result: **3 failed, 17 passed**, and the three that reddened are exactly the
three independence assertions. The file was restored byte-identically
(`sha256 93b27a90…` before and after, `git diff --stat` empty) and the suite returned to 20 passed.

The in-suite control (`test_the_isolation_invariant_is_not_vacuously_true`) additionally drives the
same invariant function under a monkeypatched coupling, so the guard cannot be disarmed by deleting
the live experiment.

## 6. Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 Architecture | §9's platform half unbound by any test | **bound** — the guard cites the clause it judges |
| G2 Implementation | unchanged | unchanged |
| G3 Security | cross-product authorization unproven | **platform half proven**, with refusals for both roles and a non-member |
| G4 Testing | no cross-product test anywhere | **+20 nodes**, plus one live scenario on each product path |
| G5 CI | — | **UNKNOWN at this head** until its checks are read. The guard is wired into a gate that selects it. |
| G6 Integration | read-only discovery proven per product | **advanced, not closed** — the two-product property is now proven against a *running* platform, but the **deployed** leg remains unmeasured |
| G7 Operational acceptance | OPEN | **OPEN** — no authorised identity, no representative data |
| G8 Operations | runbook on #860 | unchanged here |
| G9 / G10 | OPEN | OPEN — no acceptance, no deployment |

**No programme gate was closed.** §I item 5 is now *evidenced* rather than assumed; that is not the
same as delivered, and nothing here is accepted.

## 7. What this does not claim

- **`P`'s role and `P`'s resource policy are not proven.** They are product-domain authority
  (Media OS owns its membership table; Farm OS owns its divisions). A platform-level pass is not a
  product-level authorization pass.
- **No deployed environment was contacted.** Both proof runs used a loopback origin with a disposable
  store; G6's deployed leg stays unmeasured, and Firebase token *signature* verification is still
  the BLOCKED leg (#861 records the same boundary).
- **No product capability was added.** The guard proves an existing property; it repairs nothing.
- **No merge, no deployment, no data mutation, no credential change, no acceptance.**

## 8. Queue state at the end of this pulse (measured)

| Repository | `main` | Open drafts | Note |
| --- | --- | --- | --- |
| Arkadia | `accd44b8` | **12** (#851–#861) + this branch | #861 is the ten-head composition, 25/25 green |
| church-media-os | `df3dd60d` | **1** (#20) | `main` red; #20 green |
| rhema-farm-os | `f8e10472` | **1** (#14) | `main` red; #14 green |

This branch touches `scripts/platform_integration_proof.py` and
`.github/workflows/platform-adapter-conformance.yml` — **neither is touched by any open head** — and
`docs/programme/ARK-ECOSYSTEM-001-REGISTER.md`, which #859, #860 and #861 also append to. The
register append is written to be **purely additive** so any of the four merge orders resolve by union
of the appended blocks; no line an earlier pulse wrote is rewritten.

## 9. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
**PULSE:** 46
**SANDBOX:** fresh session; three repositories re-read before any mutation
**DELIVERABLE:** Arkadia One (Deliverable 1) — cross-product integration evidence
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `accd44b8a0afc6b77dcfea59171c41251bb1ce29`
**FINAL SHA:** this branch's head (recorded in the PR; the register cannot contain its own hash)
**BOUNDED MOVE:** prove — and pin with a gate-selected guard — cross-product authorization and
failure isolation on a workspace with two live product installations (directive §E items 4, 5, 8;
completion criterion §I item 5).
**IMPLEMENTATION:** a 20-node guard over the real router; a `platform.cross_product_isolation`
scenario recorded on both product paths of the operational proof; the workflow step and both path
filters that select the guard.
**TESTS:** 20 passed (guard); 22 passed / 1 skipped (proof guards); 305 passed (gate wiring and
selection); Media proof 11/11 PASS; Farm proof 13/13 PASS.
**CI:** UNKNOWN at this head until read; the gate that executes the guard selects both the guard and
the two modules it judges.
**PR:** draft, this branch, base `main`.
**EVIDENCE:** `docs/programme/evidence/pulse-46/` (suite output, both live proof reports, the live
negative control, the wiring measurement).
**GATES CLOSED:** none.
**GATES OPEN:** G1/G3/G4 advanced; G5 UNKNOWN at head; G6 advanced-not-closed; G7, G8, G9, G10 open;
CONTRACT-01/02 unratified.
**BLOCKERS:** §F rank 1 (security repairs unmerged #852/#856), rank 3 (both product pipelines red,
repairs unmerged #20/#14), rank 2 (contract ratification), rank 4 (every remaining capability row is
claimed by an open head).
**NEXT PULSE:** rank 1 is still the highest-ranked blocker and still blocked on a human merge, so the
next eligible move is the **first Media OS product acceptance suite tied to a named domain** — but it
must be sliced *after* #20 merges, because a branch off a red `main` cannot produce a trustworthy
verdict. If #20 has not merged, take instead the fail-closed **entitlement check in the adapter
conformance oracle**: the catalogue currently lets any workspace administrator install any registered
product (blocker 5), and the oracle can at least *report* that the platform has no entitlement source
without inventing one.
**AUTHORITY REQUIRED:** human merges (#852, #856, #855, #857, #858, #860, #861 or the queue,
media #20, farm #14); ratification of CONTRACT-01/02; the entitlement-source and machine-identity
decisions; any deployment or commissioning act.
**STATUS:** COMPLETE (the bounded move landed on a branch, tested, with controls). Not merged, not
deployed, not accepted.
