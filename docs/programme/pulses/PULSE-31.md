# Pulse 31 — the read-only integration, exercised against a running platform

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 31
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) + Media OS integration (Deliverable 2 / M5)
**Directive section J report:** section 8

---

## 1. Pulse-start re-verification

| Claim inherited | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `bbf6e67a` | `git fetch` + `git rev-parse origin/main` | **confirmed** `bbf6e67a480377734d691d0b437d393d975c590b` |
| Arkadia queue = 12 drafts #828–#839 + #840 composition | `gh pr list --state open` | **confirmed and superseded** — **13** open drafts; #840 is the composition head on `prog/pulse-29-queue-composition-01` (`79c8da7a`) |
| Media OS = `f53fe438`, 7 open drafts | `gh api .../commits`, `gh pr list` | **stale** — **8** open (#12–#19); #19 is pulse 30's composition (`9a01f19a`, opened 18:31Z) |
| Farm OS = `241ae03c`, 4 open drafts | same | **confirmed** — #7, #11, #12, #13, all drafts |
| Pulse 30 composed the seven Media drafts into one head | `git clone` + content comparison | **confirmed in substance, corrected in form** — see §2.1 |

Nothing in pulses 29–30 was contradicted by a measurement. Two claims needed qualification, recorded
in §2.1 and §2.2 rather than silently corrected.

## 2. Pulse-30 verification, and two corrections

### 2.1 "Each chain's head already contains its parents" — true of content, not of ancestry

Pulse 30 states the three Media chains each terminate in a head that contains its parents. Measured on
`9a01f19a`:

| Parent branch | `git merge-base --is-ancestor <parent> <composed>` |
| --- | --- |
| `feat/mediaos-review-approval-domain` (#12) | **NO** |
| `feat/mediaos-editorial-calendar` (#13) | **NO** |
| `feat/arkadia-readonly-integration-adapter` (#14) | **NO** (into #15) |

The parents are not commits in the composed head. Their *content* is: a file-by-file comparison of each
parent's changed paths against the composed head differs in exactly the files a later branch is
expected to extend (`prisma/schema.prisma`, `src/lib/validation/schemas.ts` are cumulative) plus
`client.ts` and `tests/unit/arkadia-platform-client.test.ts`, which pulse 30's own repair commit changed
on the tip. So the composition is faithful, and the claim should be read as *content containment*. An
ancestry check is the wrong oracle for a squashed/copied stack, and pulse 31 records that rather than
inheriting an untested phrasing.

### 2.2 The static oracle's `NON-CONFORMANT` verdict is about a **manifest**, not an adapter

Ran `scripts/arkadia_adapter_conformance.py` on the Arkadia composition head:

```
church-media-os: NON-CONFORMANT — ERROR_ENVELOPE_PATH_UNRESOLVED: reads the failure
  code at ['detail','code'] ...
rhema-farm-os:   NON-CONFORMANT — ERROR_ENVELOPE_PATH_UNRESOLVED: reads the failure
  code at ['detail','code'] ...
```

Both verdicts come from `tests/fixtures/adapter_conformance/*.json`, whose `error_envelope_path` is
still `["detail","code"]`. The **adapters moved on**:

- Media (`9a01f19a`) declares `ARKADIA_ERROR_ENVELOPE_PATH = ["error","code"]` in
  `src/lib/integration/arkadia/contract.ts` and reads it through one helper.
- Farm (`109a813`, 2026-12-28T02:13Z — **after** pulse 30 measured it) reads `body.error.code` first in
  `readErrorEnvelope`, with the `detail` shapes retained only as a fallback for a pre-envelope
  deployment. Pulse 30's "the identical farm-os adapter defect" is therefore **repaired**, and what
  remains is a *declaration* defect: farm's `contract.ts` names the contract version, the platform path
  and the product id but **not** `ARKADIA_ERROR_ENVELOPE_PATH`, so the oracle's dependency can only be
  hand-derived from control flow — the drift mode pulse 30 itself named.

Consequence: the fixture update is a real but separate bounded move (§7). It is **not** in this pulse's
scope, and the pin that currently expects both fixtures non-conformant stays truthful until then.

## 3. Move selection

Directive §F ranking applied to the blockers as measured:

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Non-human caller identity, entitlement source, rate-limit policy unratified | No — owner decision |
| 2 | CONTRACT-01/02 unratified; the foundation exists only on unmerged branches | Partly — the *composition* was pulses 29/30; a third composition PR is not a new move |
| 3 | Verification pipelines | Mostly repaired inside the queues |
| 4 | Universal entity projections (project / task / approval) | Needs a design decision |
| 5 | Integration contracts — **declared vs actually exercised** | **Yes, and selected** |
| 6 | Product acceptance suites tied to the domain lists | Yes |
| 7 | Adapter runbook, recovery procedure | Yes |

Rank 5 was selected because the programme's central claim — *a product adapter integrates with Arkadia
One* — had never been executed. Every piece of integration evidence in pulses 13–30 is either a static
manifest comparison or a unit test against a hand-built fixture. Pulse 30 said it plainly: "No
authenticated call to a running deployment was made, so the operational half of G6 is untouched." The
directive forbids exactly that substitution (§ mission: no mock integrations, no documentation-only
implementations). Running the real adapter against a real platform was the single largest measured gap.

## 4. The bounded move

Add an **operational** integration oracle beside the existing static one:

`scripts/platform_integration_proof.py` boots the real `/api/platform/v1` router on a loopback port with
a disposable SQLite store, then drives a **product's own adapter entry point** against it over HTTP, and
asserts nine integration properties with an observed payload for each.

Design constraints, each enforced rather than promised:

- **No deployment is contacted.** The base URL is `http://127.0.0.1:<ephemeral>` built inside the
  harness; there is no host argument to give it (`--base-url` is rejected by argparse, pinned by a test).
- **No ambient database is touched.** `DATABASE_URL` / `TEST_DATABASE_URL` are *removed*, not
  overridden — `persistence.durable.postgres_enabled()` treats any value as "PostgreSQL is canonical",
  and this automation sandbox injects a `DATABASE_URL` naming an unrelated database. Removing them
  forces SQLite in a fresh temporary directory.
- **The store is disposable**, created with `tempfile.mkdtemp` per run, so no row survives the proof.
- **Unproven is a verdict, not a pass.** A missing adapter entry point exits `2` with `UNPROVEN`; a
  skipped scenario makes the report `SKIPPED`.
- **What it cannot claim is printed in the report** under `not_claimed`, so an evidence reader cannot
  mistake it for acceptance.

Nine scenarios, one per integration property:

| Scenario | Property (directive §E / CONTRACT-02) |
| --- | --- |
| `platform.setup` | an owner can create an organisation workspace (§5.2) |
| `platform.install` | the owner can install the product (§5.4) |
| `adapter.discovery` | the adapter resolves identity + workspace + an `ENABLED` installation, `integrated: true` (§5.1–§5.4, §9) |
| `adapter.cross_tenant` | a different subject sees **no** organisation workspace of that tenant (tenant isolation) |
| `platform.foreign_workspace` | a non-member's read is an enveloped `404`, not a `403` existence oracle |
| `platform.unauthenticated` | an unauthenticated read is `401` in the CONTRACT-02 §6 envelope, and the body's `request_id` equals the `X-Request-Id` header |
| `adapter.revoked` | revocation removes the installation from discovery immediately |
| `adapter.suspended` | a suspended installation reads `SUSPENDED` and `integrated: false`, and resumes |
| `adapter.fail_closed` | the adapter refuses to run unless unverified mode is explicitly accepted |

## 5. Results

Product adapter: `church-media-os` **`9a01f19a`** (pulse 30's composition head), entry point
`scripts/arkadia-integration-proof.ts`, executed with `npx tsx` (no install of the product's dependency
tree was needed: the adapter modules import only each other and `node:crypto`).

| Platform tree | Verdict | Scenarios |
| --- | --- | --- |
| `main` **`bbf6e67a`** (merged) | **PASS** | 9/9 passed, 0 failed, 0 unproven |
| composition **`79c8da7a`** (pulse 29 head) | **PASS** | 9/9 passed, 0 failed, 0 unproven |

Observed on `main` `bbf6e67a` (`docs/programme/evidence/pulse-31/proof-main-bbf6e67a.json`):

```json
"identity": {"subject_ref": "proof-owner-…", "provider": "firebase",
             "email": "proof-owner-…@proof.invalid", "email_verified": true},
"organisation_workspace": {"workspace_id": "a13af159-…", "workspace_type": "ORGANISATION",
  "lifecycle": "ACTIVE", "caller_role": "OWNER", "caller_status": "ACTIVE",
  "installation": {"installation_id": "6e51d66f-…", "state": "ENABLED"},
  "integrated": true}
```

and after revocation the same workspace reads `"installation": null, "integrated": false`.

**This is the first evidence in the programme that a product adapter and the platform actually
exchange requests.** It binds to `church-media-os` `9a01f19a` × Arkadia `bbf6e67a` — two revisions, one
merged — and it is **not** an acceptance, a deployment observation or a claim about any running product.

## 6. Negative controls — the harness was proved able to fail

A guard that reports `PASS` on everything is not a guard. Three source-level defects were planted in a
detached `main` worktree, each run, then restored byte-identically (empty `git status`), and the baseline
re-run (`docs/programme/evidence/pulse-31/negative-controls.txt`):

| Control | Defect planted | Outcome |
| --- | --- | --- |
| NC-0 | none | **9/9 PASS** |
| NC-A | membership `subject_ref` predicate removed (tenant leak) | **4 FAIL** — `adapter.discovery`, `adapter.cross_tenant`, `adapter.revoked`, `adapter.suspended` |
| NC-B | `is_platform_path()` forced `False` (§6 envelope disabled) | **2 FAIL** — `platform.foreign_workspace`, `platform.unauthenticated` |
| NC-C | installation state filter dropped (revoked rows still resolve) | **2 FAIL** — `adapter.revoked`, `adapter.suspended` |
| NC-0′ | restores verified | **9/9 PASS** |

Each control reddens a *different* subset, so the scenarios are not measuring one property three times.

A fourth control was run against the new guard tests themselves: hardcoding the verdict to `PASS` in
`_package()` reddens exactly `test_a_failing_scenario_makes_the_whole_proof_fail` and
`test_an_unproven_scenario_is_not_a_pass` (`2 failed, 7 passed, 1 skipped`), then restored.

## 7. Gates

| Gate | Before | After | Evidence |
| --- | --- | --- | --- |
| G1 Architecture | PARTIAL | PARTIAL | no contract change; harness is read-only and adds no surface |
| G2 Implementation | PARTIAL | PARTIAL | no platform/product feature added |
| G3 Security | PARTIAL | **advanced, open** | tenant isolation, server-side authorization, enveloped 401/404 and immediate revocation are now **operationally observed**, not asserted. Pen-test, rate limiting and machine identity remain absent |
| G4 Testing | PARTIAL | **advanced** | 9 operational scenarios + 10 guard nodes; three harness-level and one test-level negative control |
| G5 CI | per-PR | **pending** | recorded against the PR's exact head in §8 |
| G6 Integration | OPEN | **OPEN, operational read-only leg MEASURED** | adapter↔platform requests observed; **no deployment was contacted**, so the deployed half stays open |
| G7 Operational acceptance | OPEN | OPEN | no authorised identity, no human-run workflow |
| G8 Documentation | PARTIAL | **advanced** | runnable oracle + this record; adapter runbook still absent |
| G9 / G10 | OPEN | OPEN | no acceptance, no deployment |

**BLOCKED, recorded rather than assumed:**

- **Token signature verification.** The platform runs in its documented dev-mode (no
  `FIREBASE_SERVICE_ACCOUNT_JSON`) and the adapter is given `ARKADIA_PROOF_ACCEPT_UNVERIFIED=1`.
  Proving the signature leg needs a Firebase project credential. The harness reports this in
  `not_claimed` and in `platform.auth_mode` on every run.
- **Product-side membership resolution.** The product's proof entry point declares a stand-in
  membership and says so; proving it needs a product database with a real membership row.
- **A deployed platform.** ADR-016's canonical deployment boundary is untouched by this pulse.

## 8. Directive section J report

```
PROGRAMME:  Arkadia Ecosystem Integration Programme
PULSE:      31
SANDBOX:    fresh session (three repositories re-read from GitHub; no inherited state)
DELIVERABLE: Arkadia One + Media OS integration (M5)
REPOSITORY: Arkadia-Oversoul-Prism/Arkadia (harness + record); church-media-os (adapter under test)
BASE SHA:   bbf6e67a480377734d691d0b437d393d975c590b  (Arkadia main, verified)
            f53fe438 (church-media-os main) / 9a01f19a (pulse-30 head, the adapter exercised)
FINAL SHA:  see the PR head recorded in section 9
BOUNDED MOVE:
            give the programme an operational integration oracle and run the real Media OS
            adapter against the real platform router, with a negative control per property
IMPLEMENTATION:
            scripts/platform_integration_proof.py (loopback platform + product adapter drive,
            nine scenarios, JSON evidence, UNPROVEN=exit 2)
            tests/test_platform_integration_proof.py (10 nodes: loopback-only, no ambient
            database, unproven-never-pass, verdict polarity, scenario completeness)
            docs/programme/evidence/pulse-31/ (2 proof reports + negative-control transcript)
TESTS:      python -m pytest tests/test_platform_integration_proof.py -q
            -> 9 passed, 1 skipped (the skip is the on-demand proof: it needs a product checkout)
            python scripts/platform_integration_proof.py --product-repo ../church-media-os
            -> 9/9 passed on main bbf6e67a AND on composition 79c8da7a
            NC-A 4 failed / NC-B 2 failed / NC-C 2 failed / restores byte-identical / NC-0' 9/9
CI:         recorded against the PR's exact head (section 9)
PR:         prog/pulse-31-operational-integration-proof-01 (draft), PR #841
EVIDENCE:   docs/programme/evidence/pulse-31/*
GATES CLOSED:  none
GATES OPEN:    G1, G2, G3 (pen-test, rate limiting, machine identity), G6 (deployed leg),
               G7, G9, G10 — plus G4/G8 advanced and G5 pending on the PR head
BLOCKERS:   (a) Firebase credential for the signature leg; (b) contract ratification (owner);
            (c) 13 Arkadia + 8 Media + 4 Farm drafts await one human merge decision each queue;
            (d) Arkadia's two adapter-conformance manifests are stale (§2.2) and farm declares
            no error-envelope path, so a regenerated manifest cannot be derived
NEXT PULSE: regenerate the `church-media-os` conformance manifest against `9a01f19a` and re-pin the
            expectation, then decide whether the farm `contract.ts` declaration belongs to the
            farm repository (a second-repository change) — one bounded move, not two
AUTHORITY REQUIRED:
            merge decisions for the three queues; ratification of CONTRACT-01/02; a Firebase
            credential if the signature leg is to be measured; any deployment or acceptance
STATUS:     COMPLETE for the bounded move. The programme is not complete: no deliverable is
            ACCEPTED, and G6's deployed leg is unmeasured.
```

## 9. What this pulse does not do

- It does not merge, close or reopen any pull request.
- It does not deploy, contact a deployed environment, or read/write production data.
- It does not modify the media or farm repositories. The adapter was exercised **as it stands**.
- It does not regenerate Arkadia's conformance manifests, and it leaves the pin that expects them
  non-conformant truthful (§2.2).
- It does not claim acceptance, commissioning, or parity between any branch and any deployment.

## 10. CI, read at the pushed head

Checks were read on **`f786989da581c18c7f033a829df1f4bc6280db4c`** (PR #841's first head) via
`commits/<full sha>/check-runs` — the abbreviated form returns zero runs silently, so the full SHA is
used.

| Check | Conclusion |
| --- | --- |
| `test` (full suite) | **success** |
| `boot-syntax` | **success** |
| `Full-history secret scan` | **success** |
| `console-contract` | **success** |
| `posture-currency`, `stellar-contract`, `provider-forensics`, `root-doc-deployment-host`, `beta-beta-02-hausa` | **success** |
| `beta-beta-01-english` | **in progress** when this record was written — the N-ATLAS external beta workflow, which drives a live external provider and is classified in §0 of the register as a property of that provider, not of the tree. `main` `bbf6e67a` carries **no** check-run for it (the workflow is path-filtered), so there is no base-tree comparison at this revision. **Not claimed as green, not claimed as red.** |

The commit carrying this section is documentation and evidence only — no test, script or workflow
path changes — so the code under test at that head is byte-identical to the head whose checks are
tabulated above.
