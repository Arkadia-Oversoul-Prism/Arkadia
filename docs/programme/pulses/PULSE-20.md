# Pulse 20 — 2026-12-28 — the adapters read an error envelope the platform no longer emits

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 20
**Sandbox:** fresh automation session; the three canonical repositories re-read from GitHub before any
work; no pre-cloned state inherited
**Deliverable:** Arkadia One (Deliverable 1) — cross-product integration conformance
**Directive section J report:** section 11 below

This record is append-only. It adds `pulses/PULSE-20.md` and names the register pointers it owes
(section 12) without applying them, for the reason pulse 19 gave: three open drafts already edit
`ARK-ECOSYSTEM-001-REGISTER.md`, and a fourth competing hunk is the composition failure pulse 08 was
created to stop.

---

## 1. Re-verification of pulse 19, before any work

| Pulse 19 claim | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `bbf6e67a` | `git rev-parse origin/main` | **confirmed** `bbf6e67a480377734d691d0b437d393d975c590b` |
| church-media-os `main` = `f53fe438` | `commits/main` | **confirmed** `f53fe438f4294d2d4c30e54731b13b51b871413d` |
| rhema-farm-os `main` = `241ae03c` | `commits/main` | **confirmed** `241ae03cbc255985d68080d44a46b13ed4f5f78a` |
| Arkadia open PRs = 2 (`#828`, `#829`) | `gh pr list --state open` | **3** — `#830` (pulse 19's own branch) plus those two |
| Media OS open drafts = 5 | `gh pr list` | **confirmed, 5** (`#12`–`#16`) |
| Farm OS open drafts = 4 | `gh pr list` | **confirmed, 4** (`#7`, `#11`, `#12`, `#13`) |
| Pulse 19's four guard repairs are in the tree | `git show origin/main:tests/test_platform_idempotency.py` | **not in `main`** — they live on `prog/pulse-19-...` (`#830`), unmerged. Section 6 measures the consequence rather than assuming it |

Nothing in pulse 19's record was contradicted. Its queue count is superseded by the measurement above.

**Queue at this pulse's start:** Arkadia `bbf6e67a`, 3 open drafts (`#828` pulse-17 record + register,
`#829` pulse-18 record, `#830` pulse-19 guard restoration). Media OS `f53fe438`, 5 drafts. Farm OS
`241ae03c`, 4 drafts.

---

## 2. Move selection

Pulse 19 recommended, as pulse 20, "the Arkadia-side read-only conformance harness for a product
adapter", wired with the executes-to-selects invariant, noting that Media OS `#14` and Farm OS `#13`
would then share one oracle.

Directive section F ranking, applied to the blockers as measured:

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Non-human caller identity, entitlement source, rate-limit policy unratified | **No** — owner decision |
| 2 | CONTRACT-01/02 unratified; 12 open drafts, none merged since pulse 03b | **No** — merge is human-only; a thirteenth Arkadia implementation lane is forbidden |
| 3 | G6 live half needs an authorised identity and deployment access | **No** — human/environment |
| 4 | Verification surfaces that do not exist or do not run | **Yes** |
| 5 | Product acceptance suites / per-domain workflow acceptance | Partly — needs authorised identities for G7 |
| 6 | Platform projections, machine identity | Needs a design decision |

Rank 4 was selected, in the form pulse 19 named. The reason it outranks product work is that the two
adapters currently claim an integration whose failure semantics are wrong, and **nothing in either
repository could observe it**: each adapter's tests assert against the adapter's own restatement of
the platform contract. A defect that both sides' tests are structurally blind to is a verification
defect before it is a product defect.

---

## 3. The defect, measured

CONTRACT-02 section 6 fixes one error shape for every failure of `/api/platform/v1`:

```json
{"error": {"code": "...", "message": "...", "request_id": "..."}}
```

It has been the platform's only emitted error shape since the envelope landed
(`solspire/platform_contract.py::error_body`). Measured in-process at `bbf6e67a`:

```
$ python -c "from solspire.platform_contract import error_body; print(error_body('PROBE','probe','REQ-PROBE'))"
{'error': {'code': 'PROBE', 'message': 'probe', 'request_id': 'REQ-PROBE'}}
```

Both open adapters read the **pre-envelope** shape instead:

| Adapter | File | What it reads | Consequence |
| --- | --- | --- | --- |
| Farm OS `#13` (`512dda42`) | `src/lib/integration/arkadia/client.ts::readErrorEnvelope` | `body.detail.code`, then `body.detail` (string), then `body.code` | `null` on every platform failure |
| Media OS `#14` (`b822222d`) | `src/lib/integration/arkadia/client.ts::readErrorEnvelope` | `body.detail.code`, then `body.detail` (string) | `null` on every platform failure |

Neither reader consults `body.error.code`. Every domain machine code — `PRODUCT_INSTALLATION_SUSPENDED`,
`PRODUCT_NOT_REGISTERED`, `CONTRACT_VERSION_UNSUPPORTED`, the idempotency refusals, the workspace
codes — is therefore invisible to both adapters. They fall back to `statusToCode(status)`, which is
correct for the status-derived subset and loses everything the status does not carry.

Both adapters' test suites mock the `detail` shape, so they pass against a body the platform never
sends. This is the same class this repository has recorded for test-side literal pins: the assertion
matches the test's own expectation, not the producer.

**Not a defect, checked before claiming one:** the success shapes are correct. `/me`, `/me/workspaces`,
`/products` and `.../product-installations/{product_id}` all emit `contract_version` and the field
names the adapters read (`subject`, `items`, `membership.role`, `installation`). The adapters'
`parseEnvelope` requiring a top-level `contract_version` is satisfied. Only the failure path drifts.

---

## 4. The oracle

`solspire/platform_adapter_conformance.py` — a read-only oracle that judges an adapter's *declared*
platform dependencies against the platform **as it actually is**. It performs no request, opens no
database, authenticates nothing and mutates nothing.

Every platform fact is **derived from the code that serves it**, never restated:

| Fact | Derived from |
| --- | --- |
| namespace `/api/platform/v1` | `platform_contract.PLATFORM_PREFIX` |
| correlation header | `platform_contract.REQUEST_ID_HEADER` |
| error envelope | `error_body()` itself, called |
| contract version | `platform_product_registry.CONTRACT_VERSION` |
| product catalogue | `get_product_registry().catalogue()` |
| installation states | the registry's own DDL `CHECK (state IN (...))` |
| served GET routes | the router's route table |

An adapter publishes a manifest naming what it relies on. The oracle's checks:

| Code | What it decides |
| --- | --- |
| `MANIFEST_INCOMPLETE` / `MANIFEST_VERSION_UNSUPPORTED` | a declaration that cannot be judged is not conformant |
| `PLATFORM_PATH_MISMATCH` | the namespace the adapter addresses |
| `PRODUCT_UNKNOWN` / `CONTRACT_VERSION_UNSUPPORTED` | the product is registered and the version supported |
| `CORRELATION_HEADER_ABSENT` | the adapter sends `X-Request-Id`, so a platform failure can be correlated |
| `READ_ONLY_NOT_DECLARED` | read-only is declared, because governed writes are unaccepted |
| `ENDPOINT_METHOD_NOT_READ_ONLY` | every declared endpoint is `GET` |
| `ENDPOINT_NOT_SERVED` | every declared endpoint is a route the platform serves |
| `ERROR_ENVELOPE_PATH_UNRESOLVED` | the path the adapter reads inside the error body resolves to a non-empty string |
| `INSTALLATION_STATE_UNKNOWN` | every state the adapter branches on exists |

Route identity normalises `{...}` on **both** sides, so a page-local parameter name
(`{workspaceId}`) is not drift, while an invented route cannot collapse onto a real one by removing
a prefix from one side only — the falsification both directions of which this repository has already
recorded.

The two manifests committed under `tests/fixtures/adapter_conformance/` are the **measured**
declarations of the two open adapter pull requests, each pinned to its repository, commit and source
files, so the fixture is reproducible rather than remembered.

`scripts/arkadia_adapter_conformance.py` is the human-run surface: exit 0 conformant, exit 1 the
declaration and the platform disagree.

---

## 5. Verification

| Command | Result |
| --- | --- |
| `python -m pytest tests/test_platform_adapter_conformance.py -q` | **31 passed** |
| `python -m pytest tests/test_platform_adapter_conformance_ci_wiring.py -q` | **18 passed** |
| `pytest` the two new files + `tests/architecture` + `test_workflow_pr_base_selection.py` + `test_ci_gate_trigger_coverage.py` + `test_workflow_injection_boundary.py` | **410 passed** |
| `python scripts/arkadia_adapter_conformance.py` | exit **1** — one finding per adapter, `ERROR_ENVELOPE_PATH_UNRESOLVED` |
| same, with the fixture's error path repaired to `["error","code"]` | exit **0** — the oracle is silent on a conformant declaration |
| `git diff --name-only \| python scripts/cp10_mutation_boundary_policy.py --judge` | **PASS** |
| `python -m py_compile api/main.py` and both new modules | clean |

**Live negative controls, each against the real files, each restored byte-identically:**

| Control | Result |
| --- | --- |
| fixture `rhema-farm-os.json` error path repaired → oracle | exit 0; restored (`sha256 16bdddf6…` **OK**) → exit 1 |
| one input deleted from the real `pull_request` filter → wiring guard | **3 failed / 15 passed**; restored (`sha256 42bcf0cb…` **OK**) → 18 passed |
| the executing step replaced by `echo pytest <suite>` → wiring guard | **1 failed / 17 passed** (`test_the_gate_is_the_workflow_that_executes_the_oracle`); restored → 18 passed |

The `echo` control is the one that matters most: the guard tokenises commands and requires `pytest`
to be the **invoked** command with the suite as its argument, so a mention is not execution.

**Regression attribution by node identity, measured in this sandbox.** The platform subset
(`-k "platform or foundation or organisation_workspace"`) reports **4 failed / 206 passed / 3 skipped /
33 errors** on the branch. A pristine `origin/main` worktree in the same environment reports the same
**37** failing/error nodes; sorted node sets hash identically at
`db8dc13b069c638997fcd1e6a01330da50a60bc228656985cb024bb3f4d55761` and `comm -3` is empty. Zero
regression is attributable to this branch.

**Two limits, stated rather than glossed:**

- The 33 errors and 4 failures are **sandbox dependency and unmerged-repair state**, not product
  defects: the errors are `ModuleNotFoundError` for modules outside this sandbox's install set, and two
  of the four failures are exactly the nodes pulse 19 repaired on unmerged `#830`
  (`test_a_foreign_organisation_is_indistinguishable_from_an_absent_one`,
  `test_key_without_resolvable_subject_is_rejected`). Both sit in the failing set on `main` too, which
  is why the node-set comparison is the load-bearing claim and the absolute counts are not.
- This is a **static** oracle. It proves the declaration matches the platform's code. It does not
  prove an adapter works against a running deployment, which needs an authorised identity and is the
  G6 live half — unchanged and still `BLOCKED`.

---

## 6. Gates

| Gate | Movement |
| --- | --- |
| G1 Architecture | **advanced** — the product↔platform contract now has a single executable oracle, and the oracle derives every fact instead of restating it. No boundary or ownership change |
| G2 Implementation | none — no production behaviour changed; no product code touched |
| G3 Security | **advanced** — an adapter that cannot read the platform's failure code cannot distinguish a refused write from an outage; the drift is now detected rather than trusted |
| G4 Testing | **advanced** — 49 new nodes, 15 of them negative controls, plus 3 live controls against the real files |
| G5 CI | **pending on the pushed head** — see section 11 |
| G6 Integration | **narrowed, still `BLOCKED`** — the static half is now executable; the live half needs an authorised identity and deployment access |
| G7 Operational acceptance | none |
| G8 Documentation | **advanced** — the wiring requirement is executable, so "is this gate selected" is answered by a test |
| G9 Human acceptance | **OPEN** |
| G10 Commissioning | **OPEN** |

**Nothing is `DELIVERED`.** No merge, no deployment, no data mutation, no acceptance.

---

## 7. What this pulse did **not** do, and why

- **It did not open a second adapter PR on either product.** `#13` and `#14` are open; pulse 19
  forbade a competing lane and the prohibition still holds. The repair for the measured defect belongs
  in those two pull requests: change `readErrorEnvelope` to read `body.error.code`, and change the
  adapters' mocks to the envelope shape so their tests stop asserting a body the platform never sends.
  That work is **identified, scoped and unperformed** — it is the next eligible move for the product
  repositories, not something this pulse could land.
- **It did not redden `main` for a product's defect.** The gate pins the measured verdict in a test
  (`test_open_adapters_are_non_conformant_on_the_error_envelope_only`) rather than exiting non-zero
  from the CLI. That keeps the gate green while still detecting drift in **both** directions: a
  repaired product reddens it until its fixture is regenerated, and a platform change that moves the
  envelope reddens it immediately. Making the workflow fail on the current fixtures would have been
  attributing an unmerged product branch's defect to the platform tree.
- **It did not edit the register** (section 12).

---

## 8. Blockers, re-ranked

1. **GOVERNANCE (human).** CONTRACT-01/02 remain unratified. Every acceptance claim for Deliverables
   1–3 is gated on it. Unchanged.
2. **HUMAN DISPOSITION OF THE QUEUE.** 12 open drafts: Arkadia `#828`, `#829`, `#830`; Media OS
   `#12`–`#16`; Farm OS `#7`, `#11`, `#12`, `#13`. `#828`/`#829` are a stack.
3. **PRODUCT-SIDE CONFORMANCE DEFECT (technical, in the products).** Both adapters read the
   pre-envelope error shape. Repair belongs in `#13` and `#14`.
4. **G6 LIVE HALF (human/environment).** Needs an authorised identity and deployment access.
5. **G7 PER-DOMAIN WORKFLOW ACCEPTANCE.** Needs authorised test identities on a real database.
6. **MISSING UNIVERSAL CAPABILITY.** Platform-owned project / task / approval projections — a design
   decision CONTRACT-02 does not answer.
7. **MACHINE IDENTITY + ENTITLEMENT SOURCE.** CONTRACT-02 section 4.2 selects no machine credential.
8. **SEPARATE TECHNICAL DEFECTS** carried from pulse 19: the Postgres DDL parity failure, the webhook
   inventory drift, the workflow that decides its own verdict, `provider-routing`'s asymmetric `push`
   filter.
9. **ENVIRONMENT (human).** Media OS Vercel Preview has no `DATABASE_URL`.

---

## 9. Next eligible bounded move

**Pulse 21 — repair the error-envelope read in the two open adapter pull requests.** Both are open,
both are drafts, and both now have a measured defect with a one-function repair and a fixture that
will confirm it. Concretely, in each product: `readErrorEnvelope` reads `body.error.code` first and
keeps the status-derived fallback; the adapter's tests mock the envelope rather than `detail`; and the
product's conformance manifest is regenerated from the new source, which flips Arkadia's pinned
verdict to conformant.

That is the only remaining move that advances Deliverables 2 and 3 without a human decision, and it
consumes the oracle this pulse built rather than adding a thirteenth Arkadia lane.

**What must not happen:** a second adapter PR on either product; any change to `adapter_state` without
a live conformance run; any edit to the oracle that weakens a check to make a product pass; and no
pulse may re-open the provenance rules — they are executable and controlled.

**Alternative if the owner prefers platform-side work first:** the Postgres DDL parity defect, which is
directive section F rank 3 and independent of every human decision.

---

## 10. Directive section J report

```
PROGRAMME: Arkadia Ecosystem Integration Programme
PULSE:     20
SANDBOX:   fresh session; three canonical repositories re-read from GitHub, no state inherited
DELIVERABLE: Arkadia One (Deliverable 1) — cross-product integration conformance
REPOSITORY: Arkadia-Oversoul-Prism/Arkadia
BASE SHA:  bbf6e67a480377734d691d0b437d393d975c590b
FINAL SHA: the commit carrying this file on prog/pulse-20-adapter-conformance-01
BOUNDED MOVE: an Arkadia-side read-only conformance oracle that judges a product adapter's
              declared platform dependencies against the platform as it actually is, with a
              gate that executes it and selects every input it reads
IMPLEMENTATION: solspire/platform_adapter_conformance.py (derived facts, 11 finding codes,
              two-way route normalisation); scripts/arkadia_adapter_conformance.py (CLI,
              exit status is the verdict); tests/fixtures/adapter_conformance/*.json (the two
              open adapters' measured declarations, pinned to repo + commit + source files);
              tests/test_platform_adapter_conformance.py (31 nodes, 15 controls);
              tests/test_platform_adapter_conformance_ci_wiring.py (18 nodes);
              .github/workflows/platform-adapter-conformance.yml (new gate)
              No production code changed; no product repository touched.
TESTS:        oracle 31 passed; wiring 18 passed; oracle+wiring+architecture+three
              workflow-scanning suites 410 passed; CP10 judge PASS; py_compile clean
              live controls: fixture repaired -> exit 0, restored (sha256 OK) -> exit 1;
                filter input removed -> 3 failed, restored -> 18 passed;
                step replaced by `echo pytest` -> 1 failed, restored -> 18 passed
              platform subset: 4F/206P/3S/33E on the branch and 37 identical failing/error
                nodes on pristine main (sha256 db8dc13b...), comm -3 empty
CI:           to be read on the exact pushed head; G5 is claimed for that head only
PR:           new draft, prog/pulse-20-adapter-conformance-01
EVIDENCE:     this file; the two manifests; the three live-control transcripts; the
              node-set hashes
GATES CLOSED: none at programme level
GATES OPEN:   G1 (projections), G2 (governed writes), G3 (machine identity, rate limiting,
              pen test), G5 (this head, pending), G6 (live half), G7, G9, G10
BLOCKERS:     contract ratification; disposition of 12 open drafts across three repositories;
              both adapters read the pre-envelope error shape; live G6 needs an authorised
              identity and deployment access; G7; platform projections; machine identity and
              entitlement source; four separate technical defects; Media OS Vercel Preview
NEXT PULSE:   repair readErrorEnvelope in Farm OS #13 and Media OS #14, and regenerate their
              conformance manifests; alternative: the Postgres DDL parity defect
AUTHORITY REQUIRED: merge of this branch and of #828/#829/#830; disposition of the Media OS and
              Farm OS stacks; CONTRACT-01/02 ratification and the section 15 approvals;
              entitlement-source, machine-credential and rate-limit decisions; any change to a
              product's adapter_state; every deployment, production data access and
              commissioning act
STATUS:       COMPLETE for the bounded move. The programme is not complete and nothing is
              DELIVERED or ACCEPTED.
```

---

## 11. Register pointers — owed, not applied

`ARK-ECOSYSTEM-001-REGISTER.md` is edited by three open drafts (`#828` repoints sections 0/5/10,
`#829` adds 5.6 and a section 10 row, `#830` names its own pointers). This pulse does not become a
fourth editor. The debt, stated so whoever lands the stack applies it mechanically:

- **§0.0** — one line: "Pulse 20 added `solspire/platform_adapter_conformance.py` and
  `scripts/arkadia_adapter_conformance.py`; the platform now has one executable oracle for a product
  adapter's declared dependencies, and both open adapters are measured non-conformant on the
  CONTRACT-02 section 6 error envelope."
- **§2 Deliverable 1, "Tenant isolation proof across products"** — add: "the static half is now
  executable; the live half remains `BLOCKED`."
- **§2 Deliverables 2 and 3, "Integration adapter"** — change `NOT IMPLEMENTED` to
  "IMPLEMENTED on unmerged `#13` / `#14`; **NON-CONFORMANT on the error envelope** as measured by
  `scripts/arkadia_adapter_conformance.py`."
- **§5 index** — a row for pulse 20.
- **§9 queue** — the 12-draft inventory in section 8 above.

---

## 13. CI measured on the pushed head, and one red that is not this branch's

Read at head `a0775eb809aa481f46126bda18b152728e0e804c` (PR **#831**, draft):
**21 checks — 19 `pass`, 1 `fail`, 1 `pending`.**

The new gate executed and passed: `adapter-conformance` **pass** (38 s). That is the only evidence
that matters for G5 on this change — a green job is not a pass, a green *execution of the new gate*
is.

The single red is `persistence-contract` (`tests/test_platform_idempotency.py`, 3 failed / 59 passed),
and its cause is `KeyError: 'detail'` on:

```
test_same_key_different_digest_is_a_conflict
test_in_progress_claim_is_rejected_then_retryable
test_key_without_resolvable_subject_is_rejected
```

Those are **exactly** the nodes pulse 19 measured on `main` and repaired on unmerged **#830**: the
CONTRACT-02 section 6 envelope replaced `detail`, and those assertions still read it. This branch
touches no file in that suite.

Re-measured to be certain, in the same environment, on a pristine `origin/main` worktree and on this
branch:

| Tree | `tests/test_platform_idempotency.py` |
| --- | --- |
| pristine `origin/main` `bbf6e67a` | 1 failed / 4 passed / 1 skipped / 7 errors |
| this branch | 1 failed / 4 passed / 1 skipped / 7 errors |

Identical. The red is `main` debt owned by #830, not attributable to this change, and it is **not**
repaired here: doing so would duplicate #830 and turn this branch into a competing repair of the same
defect.

`console-contract` was still pending when this was read. It is recorded in this repository as
intermittent on `main` itself, so a red there would also need attribution by node identity before
being attributed to this branch.

This is the lesson the repository has already recorded for a red on an unrelated pull request: read the
failing **node**, resolve the check to its workflow, and compare against the base tree before calling
it yours.

