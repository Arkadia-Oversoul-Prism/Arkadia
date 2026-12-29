# Pulse 33 — the farm adapter declares the envelope it reads, so its manifest is derived

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 33
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Farm OS integration (Deliverable 3 / M6), with the Arkadia One conformance oracle
**Directive section J report:** section 8

---

## 1. Pulse-start re-verification

| Claim inherited from pulse 32 | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `f3c4a438` | `git ls-remote`, `git rev-parse origin/main` | **advanced** to `d9985523d118bccc9958599e96efb3f7ac18ae24` (pulse 32 merged) |
| Arkadia holds **0** open PRs | `gh pr list --state open` | **confirmed** — `[]` |
| Media OS `main` = `f53fe438`, **8** open drafts | `git ls-remote`, `gh pr list` | **confirmed** — #12–#19, #19 head `9a01f19a` |
| Farm OS `main` = `241ae03c`, **4** open drafts | same | **confirmed** — #7, #11, #12, #13 |
| Media manifest `CONFORMANT`, farm `NON-CONFORMANT` | `python scripts/arkadia_adapter_conformance.py` | **confirmed** — Media conformant, farm `ERROR_ENVELOPE_PATH_UNRESOLVED` |
| Farm adapter repaired at `109a813` and reads `body.error.code` | `git show 109a813:src/lib/integration/arkadia/client.ts` | **confirmed** — `readErrorEnvelope` reads `error.code` first, `detail` kept as fallback |
| Farm's `contract.ts` declares no envelope path | `git show 109a813:…/contract.ts \| grep ERROR` | **confirmed** — no match; the dependency is read but never stated |

The inherited state was accurate; nothing had to be corrected this pulse. The farm adapter pull
request **#13**'s head is exactly the `109a813` pulse 32 derived from, so the gap was still live.

## 2. Move selection

Directive §F ranking applied to the blockers as measured:

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Non-human caller identity, entitlement source, rate-limit policy unratified | No — owner decision |
| 2 | CONTRACT-01/02 unratified | No — owner decision |
| 3 | Verification pipelines | No measured defect this pulse |
| 4 | Universal entity projections | Needs a design decision |
| 5 | Integration contracts — **the farm adapter reads a path it never declares** | **Yes, and selected** |
| 6 | Product acceptance suites | Yes |
| 7 | Adapter runbook, recovery procedure | Yes |

Pulse 32 named this exact move as the next one. It is also the only remaining *declaration* gap in
the programme's static integration oracle: the oracle cannot tell whether farm conforms, because
farm never says what it depends on.

## 3. The bounded move

**The farm adapter states the CONTRACT-02 §6 envelope in its own contract module, reads it through
that declaration, and its manifest is then derived rather than typed.**

### 3.1 The product change — `rhema-farm-os`, PR #13, commit `01cefe36`

```ts
// src/lib/integration/arkadia/contract.ts
export const ARKADIA_ERROR_ENVELOPE_PATH = ["error", "code"] as const;
export const ARKADIA_ERROR_REQUEST_ID_PATH = ["error", "request_id"] as const;
```

```ts
// src/lib/integration/arkadia/client.ts
export function readDeclaredPath(body: unknown, path: readonly string[]): string | null { … }

function readErrorEnvelope(body: unknown): string | null {
  const declared = readDeclaredPath(body, ARKADIA_ERROR_ENVELOPE_PATH);
  if (declared !== null) return declared;
  … // pre-envelope `detail` shapes, consulted only after the contract path misses
}
```

The correlation id now falls back to the envelope's `request_id` when the response carries no
`X-Request-Id` header, so the second declaration is load-bearing too rather than decorative.

The declaration is **not** a rename of a literal: `readDeclaredPath` walks whatever path it is
handed, and the client passes the contract module's path. The negative control in §5 proves the
declaration decides behaviour.

### 3.2 The derivation — the manifest stops being hand-typed

```text
$ python scripts/derive_adapter_manifest.py --product-repo <rhema-farm-os @ 01cefe36>
product_id:            rhema-farm-os
product_commit:        01cefe36446aa07548da8bed894be293c2e2919a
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

`tests/fixtures/adapter_conformance/rhema-farm-os.json` is now that output, plus the one fact the
tool cannot derive (the pull request it was taken from). The oracle reports it **`CONFORMANT`**;
before, it reported `NON-CONFORMANT` at `['detail', 'code']`.

### 3.3 The defect this pulse found in its own tool

Running `--write` over the committed farm manifest produced a file that carried **derived values
and** `derivation.status: "UNDERIVABLE"` at the same time: `--write` preserved every existing key
via `setdefault`, so a recorded *failed attempt* survived a successful derivation. A manifest that
claims it could not be derived while carrying derived values is the same class of stale record the
programme keeps finding, and it was one `--write` away from being committed.

Two repairs, both with controls (§5):

- `--write` drops an inherited `derivation` block. It still preserves facts the tool cannot derive
  (`product_pull_request`), so the merge behaviour is unchanged for everything else.
- `--verify` reports `derivation.status` drift when a committed manifest claims `UNDERIVABLE`
  while a fresh derivation succeeds: the two cannot both be true.

## 4. Results

| Artifact | Before | After |
| --- | --- | --- |
| `rhema-farm-os` `contract.ts` | declares no envelope path | declares `ARKADIA_ERROR_ENVELOPE_PATH` / `ARKADIA_ERROR_REQUEST_ID_PATH` |
| `rhema-farm-os` `client.ts` | hard-coded `body.error.code` read | `readDeclaredPath(body, ARKADIA_ERROR_ENVELOPE_PATH)`, legacy shapes after |
| `rhema-farm-os` unit suite | 133 passed (at `109a813`, same environment) | **133 passed** |
| `rhema-farm-os` `tsc --noEmit` | clean | clean |
| `scripts/derive_adapter_manifest.py` | `--write` could carry a stale `UNDERIVABLE` block | drops it; `--verify` reports it as drift |
| `rhema-farm-os.json` | `NON-CONFORMANT`, hand-typed path, `UNDERIVABLE` record | **`CONFORMANT`**, derived from `01cefe36`, no failed-attempt block |
| `tests/test_derive_adapter_manifest.py` | 17 nodes | **20 nodes** (+3) |
| `tests/test_platform_adapter_conformance.py` | 31 nodes, pinned farm broken | 31 nodes, farm conformant, non-conformant case planted |

Arkadia adapter suites: **70 passed** (31 + 20 + 19). The `+3` over pulse 32's 67 is exactly the
three derivation nodes; `--collect-only` per file attributes it rather than inferring it from the
delta.

Full suite on the branch: `13 failed, 6280 passed, 33 skipped, 2 xfailed, 1 error`. The
failing/error **node set** is byte-identical to `main` `d9985523`, measured in a worktree over the
same four files — 14 nodes on both trees, sha256
`edc8d6bbec4218e43981f0f18bdf5302b43ba4d227f36ad45e6e256824a90250`, `comm -3` empty. Zero
regression, attributed by node identity rather than by count; the `+22 passed` over pulse 32's
`6258` is pulse 32's own `+19` plus this pulse's `+3`.

## 5. Negative controls — every new claim was proved able to fail

Each defect was planted in the **real** artifact, the affected suite run, and the artifact restored
byte-identically (`cmp` verified). Transcripts: `evidence/pulse-33/`.

| Control | Defect planted | Outcome |
| --- | --- | --- |
| NC-1 | committed farm manifest reverted to `["detail","code"]` | **13 failed**, 18 passed → restored → 31 passed |
| NC-2 | `--write` keeps the inherited `derivation` block again | **1 failed** — `test_write_drops_a_stale_underivable_block_and_keeps_the_pr_number`; restored → 20 passed |
| NC-3 | `--verify` ignores a committed `UNDERIVABLE` claim | **1 failed** — `test_verify_rejects_a_manifest_that_claims_it_was_underivable`; restored → 20 passed |
| NC-4 (product) | `ARKADIA_ERROR_ENVELOPE_PATH` mutated to `["detail","code"]` | **7 nodes failed** in `arkadia-platform-client.test.ts`; restored byte-identically → 22 passed |

NC-4 is the one that proves the product change is real rather than cosmetic: the constant is not a
restatement of a literal, it decides which body the client reads.

## 6. Gates

| Gate | Before | After | Evidence |
| --- | --- | --- | --- |
| G1 Architecture | PARTIAL | PARTIAL | the adapter's dependency on the §6 shape is now declared where the shape is consumed; no platform surface changed |
| G2 Implementation | PARTIAL | **advanced** | farm's contract module and client state and use the envelope path; no platform feature added |
| G3 Security | PARTIAL, open | PARTIAL, open | unchanged: no credential, no request, no data touched |
| G4 Testing | PARTIAL | **advanced** | +3 Arkadia nodes, +4 product nodes, four live negative controls |
| G5 CI | per-PR | **pending** | recorded against both PR heads in §9 |
| G6 Integration | OPEN, read-only leg measured for Media | **PARTIAL** | both manifests statically `CONFORMANT`; Media's read-only leg exercised (pulse 31); the **deployed** leg remains unmeasured and farm's runtime leg is not yet exercised |
| G7 Operational acceptance | OPEN | OPEN | no authorised identity, no human-run workflow |
| G8 Documentation | PARTIAL | **advanced** | the farm manifest is reproducible from the revision it names (`--verify`); the adapter runbook is still absent |
| G9 / G10 | OPEN | OPEN | no acceptance, no deployment |

**Still BLOCKED, unchanged and not narrowed by this pulse:** Firebase credential for the token
signature leg; CONTRACT-01/02 ratification; the Media (8) and Farm (4) draft queues each await a
human merge decision; the deployed leg of G6.

## 7. What this pulse does not do

- It does not merge, close or reopen any pull request.
- It does not deploy, contact a deployed environment, or read or write production data.
- It does not modify the Media repository.
- It does not claim that farm's adapter has been exercised against a running platform. Static
  conformance is not an operational integration: the adapter's own unit suite serves the envelope,
  and the oracle compares declarations, but no farm adapter call has reached the platform router.
- It does not claim acceptance, commissioning, or parity between any branch and any deployment.

## 8. Directive section J report

```
PROGRAMME:  Arkadia Ecosystem Integration Programme
PULSE:      33
SANDBOX:    fresh session (three repositories re-read from GitHub; no inherited state)
DELIVERABLE: Farm OS integration (M6) + the Arkadia One conformance oracle
REPOSITORY: Arkadia-Oversoul-Prism/rhema-farm-os (product change)
            Arkadia-Oversoul-Prism/Arkadia (tool repair, fixture, pins, record)
BASE SHA:   Arkadia main d9985523d118bccc9958599e96efb3f7ac18ae24
            rhema-farm-os main 241ae03c; PR #13 head at pulse start 109a813
FINAL SHA:  rhema-farm-os 01cefe36446aa07548da8bed894be293c2e2919a (PR #13)
            Arkadia: the PR head recorded in section 9
BOUNDED MOVE:
            declare the CONTRACT-02 section 6 envelope paths in the farm adapter, read them through
            the declaration, and derive the farm conformance manifest from that revision
IMPLEMENTATION:
            rhema-farm-os: contract.ts declares ARKADIA_ERROR_ENVELOPE_PATH and
              ARKADIA_ERROR_REQUEST_ID_PATH; client.ts gains readDeclaredPath and uses both;
              tests/unit/arkadia-platform-client.test.ts +4 nodes
            Arkadia: scripts/derive_adapter_manifest.py drops a stale derivation block on --write
              and reports derivation.status drift on --verify; rhema-farm-os.json regenerated;
              tests/test_derive_adapter_manifest.py +3 nodes; conformance pins re-pointed
TESTS:      python -m pytest -q tests/test_platform_adapter_conformance.py
                tests/test_derive_adapter_manifest.py
                tests/test_platform_adapter_conformance_ci_wiring.py   -> 70 passed
            python scripts/arkadia_adapter_conformance.py               -> media CONFORMANT,
                                                                           farm CONFORMANT, exit 0
            python scripts/derive_adapter_manifest.py --verify <farm>   -> reproduced
            node --import tsx --test tests/unit/*.test.ts (farm)        -> 133 passed
            npx tsc --noEmit (farm)                                     -> clean
            full suite: see section 4 and evidence/pulse-33/test-runs-arkadia.txt
CI:         recorded against both PR heads (section 9)
PR:         rhema-farm-os #13 (existing draft, branch updated)
            Arkadia prog/pulse-33-farm-envelope-declaration-01 (new draft)
EVIDENCE:   docs/programme/evidence/pulse-33/{derivation,oracle-verdicts,negative-control-1,
            negative-controls-2-3,test-runs-arkadia,test-runs-farm}.txt
GATES CLOSED:  none
GATES OPEN:    G1, G2 (advanced), G3, G6 (deployed leg), G7, G9, G10 — G4/G8 advanced, G5 pending
BLOCKERS:   (a) Firebase credential for the signature leg; (b) CONTRACT-01/02 ratification (owner);
            (c) 8 Media + 4 Farm drafts await human merge decisions; (d) G6's deployed leg is
            unmeasured for both products; (e) farm's adapter has not been driven against the
            platform router the way Media's was in pulse 31
NEXT PULSE: exercise the farm adapter against the real `/api/platform/v1` router on loopback the way
            pulse 31 did for Media, so M6's read-only leg is measured rather than inferred from a
            static oracle
AUTHORITY REQUIRED:
            merge decisions for the Media and Farm queues; ratification of CONTRACT-01/02; a Firebase
            credential if the signature leg is to be measured; any deployment or acceptance
STATUS:     COMPLETE for the bounded move. The programme is not complete: no deliverable is
            ACCEPTED, and G6's deployed leg is unmeasured.
```

## 9. CI, read at the pushed heads

Read via `commits/<full 40-char sha>/check-runs` (the abbreviated form returns zero runs silently).

**`rhema-farm-os` `01cefe36446aa07548da8bed894be293c2e2919a`** (PR #13): 3 check-runs, **3
`success`** — `validate`, `validate-and-test`, `Vercel Preview Comments`.

**`Arkadia-Oversoul-Prism/Arkadia` `030ef41d41773c588fbb5f543fe915e73aafb297`** (PR #844): 14
check-runs, **14 `success`** — including `adapter-conformance` (the gate this pulse edits, so its
new `paths`/fixture state is executed by CI rather than asserted here), `test` (full suite),
`console-contract`, `boot-syntax`, `baseline-fingerprint`, `Full-history secret scan`,
`posture-currency`, `stellar-contract`, `provider-forensics`, `root-doc-deployment-host`,
`beta-beta-01-english`, `beta-beta-02-hausa`, `bundle-beta-evidence` and
`native-arkadia-golden-workflow`. No failure to classify: `trigger-coverage` is path-filtered and
did not run at this revision, which is an absence of execution, not a pass.

The commit that adds this section is documentation and evidence only, so the code under test at
that head is byte-identical to the head whose checks are tabulated above.
