# Pulse 32 — the adapter manifest is derived from the adapter, not typed beside it

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 32
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) + Media OS integration (Deliverable 2 / M5)
**Directive section J report:** section 8

---

## 1. Pulse-start re-verification

| Claim inherited from pulse 31 | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `bbf6e67a` | `git ls-remote` + `git rev-parse origin/main` | **advanced** to `f3c4a438200af4e8d86689666119e16d7fa615df` |
| Arkadia holds **13** open drafts (#828–#839 + #840) | `gh pr list --state open` | **stale** — **0** open. All thirteen were merged by a human on 2026-12-28 between 22:07:45Z and 22:14:41Z (`gh pr list --state merged`); `#841` (pulse 31) is the last, and `main` is that merge |
| Media OS `main` = `f53fe438`, **8** open drafts | `git ls-remote`, `gh pr list` | **confirmed** — 8 open drafts (#12–#19); #19 head `9a01f19a` |
| Farm OS `main` = `241ae03c`, **4** open drafts | same | **confirmed** — #7, #11, #12, #13 |
| Both conformance manifests are `NON-CONFORMANT` on the error envelope | `python scripts/arkadia_adapter_conformance.py` | **confirmed** — 2/2 `ERROR_ENVELOPE_PATH_UNRESOLVED` |
| Farm's adapter was repaired at `109a813` and now reads `body.error.code` | `git clone` + read `client.ts` | **confirmed** — `readErrorEnvelope` reads `error.code` first, `detail` retained as fallback |

Two inherited facts were stale and are corrected above rather than carried forward. The **closing of
the Arkadia queue is the material change**: pulse 31 recorded that "a register updated on a branch
that never merges is volatile memory with extra steps", and that standing defect is now **closed by
the human merge**, not by a repair. `docs/programme/pulses/PULSE-17.md` … `PULSE-31.md` and the
register copy that describes them are all on `main` at `f3c4a438`.

## 2. Move selection

Directive §F ranking applied to the blockers as measured:

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Non-human caller identity, entitlement source, rate-limit policy unratified | No — owner decision |
| 2 | CONTRACT-01/02 unratified | No — owner decision |
| 3 | Verification pipelines | No measured defect this pulse |
| 4 | Universal entity projections (project / task / approval) | Needs a design decision |
| 5 | Integration contracts — **the static oracle's verdict on Media is false** | **Yes, and selected** |
| 6 | Product acceptance suites tied to the domain lists | Yes |
| 7 | Adapter runbook, recovery procedure | Yes |

Pulse 31 named this exact move as the next one, and re-measurement shows why it matters: the
programme's only static integration oracle reports **`church-media-os` as non-conformant** when the
adapter repaired that defect in `9a01f19a`. A gate that reports a repaired product as broken is not a
conservative gate; it is a measurement error that will be quoted as product debt. The ranking is
unchanged from pulse 31; the eligibility is what pulse 31 left open.

## 3. The bounded move

**The manifest becomes a derived artifact, and the Media manifest is regenerated from the revision it
names.** A hand-typed manifest records what someone believed; the oracle's verdict can then only be
as current as that belief. Pulse 31's own §2.2 named the failure mode ("the oracle's dependency can
only be hand-derived from control flow — the drift mode pulse 30 itself named") and then proposed a
hand repair of the same artifact. This pulse removes the hand.

`scripts/derive_adapter_manifest.py` reads the adapter's own `contract.ts` and `client.ts` and emits
the declaration from them:

| Manifest fact | Derived from |
| --- | --- |
| `product_id`, `contract_version`, `platform_path`, `installation_states` | `export const` declarations in `contract.ts` |
| `error_envelope_path`, `error_request_id_path` | the adapter's own declared key paths |
| `request_headers` | the `headers:` block of the client's request, with `[CONSTANT]` keys resolved through `contract.ts` |
| `endpoints` | every `this.getJson(token, <literal>)` call site, template literals reduced to `{param}` |
| `read_only` | the HTTP methods the client actually states |
| `product_commit`, `product_repo` | the local checkout (`rev-parse HEAD`, `remote get-url origin`) |

**It refuses to invent a value.** A fact the adapter does not declare is a *gap*, and the run exits
**3** with no manifest. That is not a limitation; it is the tool's central claim, and the farm adapter
is the live example: it reads the platform's failure code but declares no envelope path, so no
manifest can be produced from it without guessing.

### 3.1 Media OS, derived

```text
$ python scripts/derive_adapter_manifest.py --product-repo <church-media-os @ 9a01f19a>
product_id:            church-media-os
product_commit:        9a01f19a08f964335f32b6b2d2493a6791ce7162
contract_version:      1
platform_path:         /api/platform/v1
error_envelope_path:   ["error", "code"]
error_request_id_path: ["error", "request_id"]
request_headers:       authorization, accept, X-Arkadia-Contract-Version, X-Request-Id
endpoints:             GET /me
                       GET /me/workspaces
                       GET /organisation-workspaces/{workspaceId}/product-installations/{productId}
read_only:             true
```

Written to `tests/fixtures/adapter_conformance/church-media-os.json`, which the oracle now judges
**`CONFORMANT`**. `--verify` reproduces the committed file from the same source, so the record is
checkable by anyone with a checkout.

### 3.2 Farm OS, refused

```text
$ python scripts/derive_adapter_manifest.py --product-repo <rhema-farm-os @ 109a813>
UNDERIVABLE — the adapter does not declare every fact a manifest records:
  ERROR_ENVELOPE_PATH_UNDECLARED: contract.ts declares no ARKADIA_ERROR_ENVELOPE_PATH; ...
No manifest was written. A guessed value would hide the defect this tool exists to find.
exit=3
```

The farm manifest therefore keeps its pinned `NON-CONFORMANT` verdict, and now **says why**: a
`derivation` block records `status: "UNDERIVABLE"` with the gap, so the fixture's
`["detail", "code"]` can no longer be misread as a declaration the product makes. Its verdict was
already right and its record was not — pulse 31 noted the farm adapter had moved on while the fixture
still described the old read.

Repairing that is a change **in the farm repository** (declaring `ARKADIA_ERROR_ENVELOPE_PATH` in
`src/lib/integration/arkadia/contract.ts`). It is a second-repository change, so it is recorded as
the next bounded move rather than smuggled into this one.

## 4. Results

| Artifact | Before | After |
| --- | --- | --- |
| `church-media-os.json` | `NON-CONFORMANT` (`ERROR_ENVELOPE_PATH_UNRESOLVED`) | **`CONFORMANT`**, derived from `9a01f19a` |
| `rhema-farm-os.json` | `NON-CONFORMANT`, path hand-typed, adapter had moved on | `NON-CONFORMANT`, **records that it cannot be derived** |
| `scripts/derive_adapter_manifest.py` | — | new: derivation + `--write` + `--verify`, exits 3 on a gap |
| `tests/test_derive_adapter_manifest.py` | — | 17 nodes |
| `tests/test_platform_adapter_conformance.py` | 31 nodes, pinned both adapters broken | 31 nodes, Media conformant + Farm non-conformant, each with its own pin |
| `tests/test_platform_adapter_conformance_ci_wiring.py` | 18 nodes | 19 nodes (+1: the gate must execute the derivation suite) |
| `.github/workflows/platform-adapter-conformance.yml` | 8 selected paths, 2 executing steps | 10 selected paths in **both** filters, 3 executing steps |

Suites: `67 passed` across the three files. Full suite: `13 failed, 6277 passed, 33 skipped,
2 xfailed, 1 error`; `main` `f3c4a438` in the same environment: `13 failed, 6258 passed, 34 skipped,
2 xfailed, 1 error`. The failing/error **node set is identical** — 14 nodes, outcomes
`edc8d6bb…`, ids `91a195df…` on both trees, `comm -3` empty. Zero regression, attributed by node
identity rather than by count.

The `+19 passed` is **not** all new work: `--collect-only` attributes 18 of it (17 derivation nodes
+ 1 wiring node), and the remaining **+1 passed / −1 skipped** is a single node that skipped on
`main` and passed on the branch. It is **unattributed**: no failing node moved, and the candidate
skip sites (`test_arkadia_one_foundation_acceptance.py::test_declared_gaps_are_still_real`, the
`jsonschema` importorskip suites) behave identically on both trees when run directly. Recorded as a
measurement gap rather than reconciled by argument.

## 5. Negative controls — the oracle was proved able to fail

Each defect was planted in the **real** artifact, the affected suite run, and the artifact restored
byte-identically (`cmp` verified). Transcript: `evidence/pulse-32/negative-controls.txt`.

| Control | Defect planted | Outcome |
| --- | --- | --- |
| NC-1 | committed Media manifest reverted to `["detail","code"]` | **1 failed** — `test_the_media_adapter_declares_the_envelope_the_platform_serves`; restored → 31 passed |
| NC-2 | the derivation tool guesses a value instead of reporting a gap | **2 failed** — `test_an_undeclared_envelope_path_is_a_gap_and_never_a_guess`, `test_cli_exits_three_and_writes_nothing_when_the_adapter_undeclares_a_fact`; restored → 17 passed |
| NC-3 | the gate stops selecting **and** executing its derivation inputs | **3 failed** — the execution node and both `paths` filter nodes; restored → 19 passed |

NC-2 is the load-bearing one: the tool's promise is "never invent a value", and the control proves
that promise is enforced by a test rather than by the docstring.

## 6. Gates

| Gate | Before | After | Evidence |
| --- | --- | --- | --- |
| G1 Architecture | PARTIAL | PARTIAL | the manifest is a derived artifact of the product's source; no platform surface changed |
| G2 Implementation | PARTIAL | PARTIAL | no platform or product feature added |
| G3 Security | PARTIAL, open | PARTIAL, open | unchanged this pulse; read-only derivation, no credential, no request |
| G4 Testing | PARTIAL | **advanced** | 17 new nodes + 1 wiring node, three live negative controls |
| G5 CI | per-PR | **pending** | recorded against the PR's exact head in §8 |
| G6 Integration | OPEN, read-only leg measured | **OPEN, read-only leg measured and its static oracle now truthful** | the oracle no longer reports a repaired adapter as broken; the **deployed** leg remains unmeasured |
| G7 Operational acceptance | OPEN | OPEN | no authorised identity, no human-run workflow |
| G8 Documentation | PARTIAL | **advanced** | the derivation is runnable and reproducible; the adapter runbook is still absent |
| G9 / G10 | OPEN | OPEN | no acceptance, no deployment |

**Still BLOCKED, unchanged and not narrowed by this pulse:** Firebase credential for the token
signature leg; CONTRACT-01/02 ratification; the Media (8) and Farm (4) draft queues each await a
human merge decision; the deployed leg of G6.

## 7. What this pulse does not do

- It does not merge, close or reopen any pull request.
- It does not deploy, contact a deployed environment, or read or write production data.
- It does not modify the media or farm repositories. Both were cloned read-only and read at a pinned
  commit.
- It does not repair the farm adapter. That is a change in `rhema-farm-os` and is the next move.
- It does not claim acceptance, commissioning, or parity between any branch and any deployment.

## 8. Directive section J report

```
PROGRAMME:  Arkadia Ecosystem Integration Programme
PULSE:      32
SANDBOX:    fresh session (three repositories re-read from GitHub; no inherited state)
DELIVERABLE: Arkadia One + Media OS integration (M5)
REPOSITORY: Arkadia-Oversoul-Prism/Arkadia (tool, fixtures, gate, record)
BASE SHA:   f3c4a438200af4e8d86689666119e16d7fa615df  (Arkadia main, verified by ls-remote)
            f53fe438 (church-media-os main) / 9a01f19a (the adapter the manifest is derived from)
            241ae03c (rhema-farm-os main) / 109a813 (the adapter that refuses derivation)
FINAL SHA:  see the PR head recorded in section 9
BOUNDED MOVE:
            make the conformance manifest a derived artifact of the adapter source, regenerate the
            Media manifest from 9a01f19a, and re-pin the oracle's verdict
IMPLEMENTATION:
            scripts/derive_adapter_manifest.py (parse contract.ts + client.ts; --write / --verify;
            exit 3 with a gap list rather than an invented value)
            tests/test_derive_adapter_manifest.py (17 nodes, hermetic synthetic adapters)
            tests/fixtures/adapter_conformance/church-media-os.json (regenerated, conformant)
            tests/fixtures/adapter_conformance/rhema-farm-os.json (records UNDERIVABLE + the gap)
            tests/test_platform_adapter_conformance.py (per-adapter pins replace the both-broken pin)
            tests/test_platform_adapter_conformance_ci_wiring.py (+1 node, 2 new inputs)
            .github/workflows/platform-adapter-conformance.yml (both filters + executing step)
TESTS:      python -m pytest -q tests/test_derive_adapter_manifest.py
                tests/test_platform_adapter_conformance.py
                tests/test_platform_adapter_conformance_ci_wiring.py   -> 67 passed
            python scripts/arkadia_adapter_conformance.py               -> media CONFORMANT,
                                                                           farm NON-CONFORMANT
            python scripts/derive_adapter_manifest.py --verify <media>  -> reproduced
            full suite: branch 13F/6277P/33S/1E, main 13F/6258P/34S/1E,
            identical failing/error node set (14 nodes, edc8d6bb…/91a195df…)
CI:         recorded against the PR's exact head (section 9)
PR:         prog/pulse-32-derived-adapter-manifest-01 (draft)
EVIDENCE:   docs/programme/evidence/pulse-32/{derivation,oracle-verdicts,negative-controls,
            test-runs}.txt and capture.sh
GATES CLOSED:  none
GATES OPEN:    G1, G2, G3 (pen-test, rate limiting, machine identity), G6 (deployed leg), G7, G9, G10
               — G4/G8 advanced, G5 pending on the PR head
BLOCKERS:   (a) Firebase credential for the signature leg; (b) CONTRACT-01/02 ratification (owner);
            (c) 8 Media + 4 Farm drafts await human merge decisions; (d) farm's contract module
            declares no error-envelope path, so its manifest cannot be derived until that product
            changes; (e) one skip/pass node flip in the full suite is unattributed
NEXT PULSE: declare `ARKADIA_ERROR_ENVELOPE_PATH` in `rhema-farm-os`
            `src/lib/integration/arkadia/contract.ts` (a second-repository change), then regenerate
            the farm manifest with the same tool and re-pin its verdict to conformant
AUTHORITY REQUIRED:
            merge decisions for the Media and Farm queues; ratification of CONTRACT-01/02; a Firebase
            credential if the signature leg is to be measured; any deployment or acceptance
STATUS:     COMPLETE for the bounded move. The programme is not complete: no deliverable is
            ACCEPTED, and G6's deployed leg is unmeasured.
```

## 9. CI, read at the pushed head

Read on **`296f88b6021ffe3815a873769644afd7033f47d9`** (the PR's only head) via
`commits/<full 40-char sha>/check-runs` — the abbreviated form returns zero runs silently, so the
full SHA is used. 17 check-runs, **15 `success`**, 2 `failure`.

| Check | Conclusion |
| --- | --- |
| **`adapter-conformance`** | **success** — the gate this pulse edits ran on the exact head and passed, which also proves the new `paths` entries select it |
| `test` (full suite) | **success** |
| `boot-syntax`, `console-contract`, `baseline-fingerprint`, `verdict-step-integrity` | **success** |
| `Full-history secret scan` | **success** |
| `posture-currency`, `stellar-contract`, `provider-forensics`, `root-doc-deployment-host` | **success** |
| `beta-beta-01-english`, `beta-beta-02-hausa`, `bundle-beta-evidence` | **success** |
| `trigger-coverage` | **failure — pre-existing, not attributable.** The failing assertions are `tests/test_gate_filter_selection.py::test_no_workflow_omits_a_test_file_it_executes` and `::test_executed_files_are_selected_or_the_workflow_is_unfiltered[solspire-route-composition.yml]`; the defect is `solspire-route-composition.yml` executing `tests/test_platform_workspace_payload_contract.py` without selecting it. Reproduced on `main` `f3c4a438` in a detached worktree: **2 failed, 67 passed** — identical on the branch. `main` carries no `trigger-coverage` run at that revision (the workflow is path-filtered and the merge did not touch its paths), so the base-tree comparison is a local re-measurement, not a CI run. Not repaired here: it is a different workflow and a different guard, and repairing it is separate bounded work |
| `native-arkadia-golden-workflow` | **failure — live external provider.** The N-ATLAS external beta workflow drives a live provider; the register already classifies its verdicts as a property of that provider rather than of the tree. Not claimed as green, not claimed as red |

`G5` for this PR is therefore **15/17 success with both failures classified pre-existing**. The two
failing checks are the same class the repository has recorded before (a workflow that executes a test
file its filter omits), and neither touches a path this pulse changed.

The commit carrying this section is documentation and evidence only, so the code under test at that
head is byte-identical to the head whose checks are tabulated above.
