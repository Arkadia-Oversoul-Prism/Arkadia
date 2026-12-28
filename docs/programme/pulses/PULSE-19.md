# Pulse 19 — 2026-12-28 — the platform guards the §6 envelope invalidated, and the gate that never selected them

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 19
**Sandbox:** fresh automation session; the three canonical repositories re-read from GitHub before
any work; no pre-cloned state inherited
**Deliverable:** Arkadia One (Deliverable 1) — security and idempotency verification
**Directive section J report:** section 10 below

This record is append-only. It adds a new `pulses/PULSE-19.md` and a register-pointer block that is
**owed**, not applied (section 11). It rewrites no earlier pulse's text.

---

## 1. Re-verification of pulse 18, before any work

| Pulse 18 claim | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `bbf6e67a` | `repos/.../commits/main` | **confirmed** `bbf6e67a480377734d691d0b437d393d975c590b` |
| church-media-os `main` = `f53fe438` | same | **confirmed** `f53fe438f4294d2d4c30e54731b13b51b871413d` |
| rhema-farm-os `main` = `241ae03c` | same | **confirmed** `241ae03cbc255985d68080d44a46b13ed4f5f78a` |
| Arkadia open PRs = **1** (`#828`) | `gh pr list --state open` | **2** — `#829` (pulse 18's own record) plus `#828`. Same convention delta pulses 16 and 18 recorded |
| Media OS open drafts = 5 (`#12`–`#16`) | `gh pr list` | **confirmed, 5** |
| Farm OS open drafts = 3 (`#7`, `#11`, `#12`) | `gh pr list` | **4** — `#13` (pulse 18's adapter) plus those three |
| Farm OS `#13` head `512dda42`, `validate` and `validate-and-test` pass | not re-run here | **NOT RE-MEASURED** — pulse 19 did no Farm OS work and makes no claim about it |

Nothing in pulse 18's record was contradicted. Its queue table is superseded by the measurement above.

**Queue at this pulse's start:**

| Repository | `main` | Open draft PRs |
| --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `bbf6e67a` | 2 (`#828` pulse-17 record + register reconciliation, `#829` pulse-18 record) |
| `Arkadia-Oversoul-Prism/church-media-os` | `f53fe438` | 5 (`#12`–`#16`, a stack) |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `241ae03c` | 4 (`#7` outside this programme, `#11`, `#12`, `#13`) |

---

## 2. Move selection

Pulse 18 recommended, as pulse 19, "an Arkadia-side read-only conformance harness a product can run
against a deployed platform". That was **not** selected. Directive section F ranks security and
data-integrity risks first, and a measurement of `main`'s live suite found one in the platform core.

**The measurement.** `main` `bbf6e67a`, `python -m pytest tests/ -q -rEf
--continue-on-collection-errors`: **18 failed, 6080 passed, 31 skipped, 2 xfailed, 1 error**
(370.74 s). Nineteen failing/error nodes, `sha256 211296302d…`. Four of them are in the two suites
that pin the platform's security and idempotency behaviour:

```
tests/test_arkadia_one_foundation_acceptance.py::test_a_foreign_organisation_is_indistinguishable_from_an_absent_one
tests/test_platform_idempotency.py::test_same_key_different_digest_is_a_conflict
tests/test_platform_idempotency.py::test_in_progress_claim_is_rejected_then_retryable
tests/test_platform_idempotency.py::test_key_without_resolvable_subject_is_rejected
```

Three of the four failed with `KeyError: 'detail'`. That is not a domain failure: it is an assertion
reading a body shape that no longer exists.

| Rank (directive §F) | Candidate | Eligible? |
| --- | --- | --- |
| 1 — security / data integrity | **four red guards over tenant concealment and idempotency refusal codes** | **Yes — selected** |
| 1 — security | Living Gate `sessionStorage` guard (`test_no_firebase_persistence_in_gate`) | **No** — the node documents itself as F-01, a proxy-invalidation awaiting a **sovereign decision**; re-pinning it would loosen a persistence boundary. Left exactly as `main` carries it |
| 2 — architectural dependencies | platform-owned project / task / approval projections | **No** — CONTRACT-02 defines no such entity (`grep -n "Project\|Task\|Approval"` in the contract matches only §15 "Approval gates"), so it is a design decision, not implementation of an existing contract |
| 3 — broken pipelines | `test_durable_substrate.py::test_leading_comments_are_preserved_for_postgres_ddl` | Yes, but a **different** defect (a DDL translation dropping `BIGSERIAL`). Recorded in §8 as separate work; not bundled |
| 3 — broken pipelines | `test_github_webhook_surface_inventory`, `test_canonical_browser_report` | Yes, different defects. Recorded, not bundled |
| 4 — missing universal capability | installation entitlement source | **No** — owner decision |
| 5 — missing integration contract | the conformance harness pulse 18 proposed | Yes, and deferred to pulse 20 (§9) |
| 6 — incomplete product workflows | Media / Farm drafts | **No** — human disposition |

`tests/test_mission_lifecycle_adapter_contract.py` contributes **10** of the 19 nodes and fails on
`the repository TypeScript compiler is missing at web/arkadia_console/node_modules/typescript/lib/typescript.js`.
That is an **environment-only** failure in this sandbox (no `pnpm install`), not a defect in the tree.
It is counted in the baseline and excluded from attribution; pulse 19 did not attempt to repair it.

---

## 3. The defect, measured

`solspire/platform_contract.py` implements CONTRACT-02 section 6: **one** failure envelope,
`{"error": {"code", "message", "request_id"}}`, enforced by `PlatformContractRoute` on every route of
`/api/platform/v1`. The envelope landed with #818 and was merged as part of the pulse-11 composition
(#822). Two suites that pin platform behaviour were written against the **pre-contract** shape and
were never reconciled with it.

Measured directly, through the real router, not inferred:

```
FIRST     201 {"workspace": {...}}
CONFLICT  409 {"error":{"code":"idempotency_key_conflict","message":"Idempotency-Key was already
                  used for a different request","request_id":"REQ-02cd78214c8a4ecf"}}
FOREIGN   404 {"error":{"code":"WORKSPACE_NOT_FOUND","message":"Organisation workspace not found",
                  "request_id":"REQ-0534d5b01ddc4046"}}
MISSING   404 {"error":{"code":"WORKSPACE_NOT_FOUND","message":"Organisation workspace not found",
                  "request_id":"REQ-5e04919ebf954c3a"}}
```

Two distinct defects, both test-side, both with a correct implementation underneath:

1. **Three idempotency nodes read a retired body.** `response.json()["detail"]["code"]` raises
   `KeyError` before any refusal code is checked. The behaviours they exist to pin — 409 on a
   different digest, 409 while a claim is `IN_PROGRESS`, 401 `subject_unresolved` for an
   unresolvable subject — were **not being asserted at all**. A red node that raises `KeyError` is
   not evidence that the property holds or fails.
2. **The concealment node compared whole bodies byte-for-byte** (`foreign.text == missing.text`).
   `request_id` is per-request **by contract** (`request_id_for` echoes or generates one, and the
   envelope must always be correlatable), so the two bodies can never be byte-identical. The
   property it meant to assert — a foreign organisation is indistinguishable from an absent one —
   was true and unverified.

**The second finding is the more serious one, and it is a genuine gap rather than drift.** Byte
equality is *weaker* than the property: it forbids the correlation id the contract requires, and it
cannot see a leak that makes the ids identical. Section 5 proves that with a control.

### 3.1 The second defect: the suite that carries the guard was selected by no gate

The concealment assertion lives in `tests/test_arkadia_one_foundation_acceptance.py`, the artifact
programme blocker 6 names as the evidence G9 review needs. Measured at `bbf6e67a`:

```
grep -rn test_arkadia_one_foundation_acceptance .github/          -> 0 matches
```

Repairing an assertion in a file no gate selects would have shipped with green checks that never ran
it. Measuring further — this is where the first reading was **wrong and was corrected**:

| workflow | executes the suite | selects the suite |
| --- | --- | --- |
| `provider-routing.yml` | **yes** (`pytest tests/ -q -rEf --continue-on-collection-errors`) | **no** (21 `paths`, neither event) |
| `sg-02-fe-2-v.yml` | **yes** (CP10-B broader backend regression) | **no** (30 `paths`, neither event) |

So the suite *does* execute whenever those broad gates are selected by some **other** path. The
defect is the executes-to-selects pair this repository has already recorded for
`test_baseline_fingerprint.py`: "a workflow executes this file" is not "a change to this file
executes this workflow". A revision editing only the suite triggers nothing.

Neither broad step can be repointed at the suite. `provider-routing`'s baseline step and **nine**
`sg-02` steps carry `continue-on-error` by design — they are reporting surfaces, not judging ones —
and both whole-suite runs also carry pre-existing unrelated failures. Turning either into a judging
surface for this suite would redden every `solspire/**` pull request for debt it did not introduce.
The repair is therefore a dedicated host, not a change to those two.

---

## 4. The implementation

Branch `prog/pulse-19-platform-envelope-guard-restoration-01`, based on `main` `bbf6e67a`.

| File | Change |
| --- | --- |
| `tests/test_arkadia_one_foundation_acceptance.py` | `_error_code` reads **only** the contract envelope and treats the legacy `{"detail": …}` body as a failure; the concealment node asserts the two refusals are identical in everything **except** the correlation id, that the id differs per request, and that it equals the `X-Request-Id` header |
| `tests/test_platform_idempotency.py` | new `_refusal()` helper asserts the envelope, a present `request_id`, and that it matches `X-Request-Id`; the three `KeyError` assertions read the refusal code through it |
| `tests/test_arkadia_one_foundation_ci_wiring.py` | **new**, 14 nodes: the executes-to-selects invariant over every workflow, with seven negative controls |
| `.github/workflows/solspire-route-composition.yml` | the suite and its wiring guard added to **both** `paths` filters and executed by two new steps |

**No production code changed.** The implementation was correct in all four cases; the assertions were
not. Nothing here changes a route, a status code, a body shape, an authorization decision or a
database.

**The repairs are strictly stronger than what they replace**, which is the point:

- The concealment assertion previously accepted *any* two identical bodies. It now requires the
  bodies to be identical **except** `request_id`, requires the ids to be **distinct** (a shared id
  would let an outsider correlate a foreign workspace with an absent one), and requires each id to
  equal its response header. Section 5 control B shows the old assertion **passed** the defect the
  new one catches.
- The idempotency assertions previously could not execute. They now check the exact refusal code
  **and** refuse the retired body shape, so a regression to `{"detail": …}` fails here.
- `_error_code` previously tolerated both shapes. It now asserts the platform publishes exactly one.

### 4.1 The wiring guard

`tests/test_arkadia_one_foundation_ci_wiring.py` states the invariant over **every** workflow that
both executes and selects the suite, not against one file, so a second wiring is judged by the same
rule and deleting this host cannot make the assertions vacuous. Per host: both conditions hold
somewhere; the filter selects the suite, the judge and the workflow itself; the filter selects
`solspire/**` (the surface the suite judges); the judge is executed too; no step- or job-level
`continue-on-error` and no `if: false`; `workflow_dispatch` present; the two event filters stay
symmetric.

The detector tokenises each `run:` with `shlex`, drops comments, and requires `pytest` to be the
**invoked command word** (`pytest …` or `python -m pytest …`). A substring or word-anywhere match
would pass `echo pytest <file>`, which executes nothing — the hole this repository has recorded twice.

---

## 5. Verification, measured in this sandbox

Python 3.13.15, `pip install -r requirements.txt` + `pytest`, `PYTHONPATH=$PWD:archive/legacy_python`.

| Command | Result |
| --- | --- |
| `pytest tests/test_arkadia_one_foundation_acceptance.py` (before) | **1 failed**, 50 passed, 1 skipped |
| `pytest tests/test_platform_idempotency.py` (before) | **3 failed** (`KeyError: 'detail'`), rest passed |
| the seven platform suites together (after) | **109 passed**, 2 skipped |
| `pytest tests/test_arkadia_one_foundation_ci_wiring.py` (before wiring) | **1 failed**, 7 passed, 6 skipped — `the Arkadia One foundation suite is executed by no gate that selects it … provider-routing.yml, sg-02-fe-2-v.yml` |
| same, after wiring | **14 passed** |
| wiring guard + route-composition judge + contract + generic workflow suites | **320 passed** |
| `pytest tests/architecture` | **11 passed** |
| `python scripts/cp10_mutation_boundary_policy.py --judge` on all five changed paths | **PASS** |
| `python -m py_compile api/main.py` | clean (2600 lines, untouched) |

### 5.1 Live negative controls — each restored byte-identically (`sha256sum -c` → OK)

| # | Defect planted in real source | Observed |
| --- | --- | --- |
| A | `get_for_subject` raises `WorkspaceForbidden` instead of `WorkspaceNotFound` (leaks that a foreign workspace exists) | concealment node **1 failed** |
| B | `request_id_for` returns a **constant** instead of a fresh id | concealment node **1 failed** on the distinctness assertion |
| C | the idempotency refusal code renamed to `idempotency_conflict` | `test_same_key_different_digest_is_a_conflict` **1 failed** |
| D | the suite dropped from **both** real `paths` filters of `solspire-route-composition.yml` | wiring guard **1 failed** |
| E | `continue-on-error: true` added to the judging step of the real workflow | `test_a_host_can_fail[solspire-route-composition.yml]` **1 failed** |

**Control B is the one that justifies the repair.** Under the same planted defect the *pre-repair*
assertion evaluates to **true**:

```
old assertion `foreign.text == missing.text` would be: True
bodies identical: True | {"error":{"code":"WORKSPACE_NOT_FOUND",…,"request_id":"REQ-constantcorrelation"}}
```

So the old assertion would have reported a passing concealment guard while the correlation id — the
only field that could distinguish two refusals — was a constant. The repaired assertion reddens. The
repair adds detection power; it does not trade a red node for a green one.

### 5.2 Full-suite regression, attributed by node identity

| Tree | Result | Failing/error node set |
| --- | --- | --- |
| `main` `bbf6e67a` | 18 failed, **6080** passed, 31 skipped, 2 xfailed, 1 error | **19** nodes, `sha256 211296302d77305d6e27098c2fd181ea6ecf479e419ea427219c19abee6e9a95` |
| branch | 14 failed, **6098** passed, 31 skipped, 2 xfailed, 1 error | **15** nodes, `sha256 6e0681b0d6eb18375b0974dfe743661ef629a4f3f931654fe29266e379b9f936` |

`comm` on the sorted node lists is **empty in one direction**: the four nodes above are removed and
**no node is added**. The `+18 passed` decomposes exactly: 4 previously-failing nodes now pass, plus
**14** nodes from the new wiring guard (`--collect-only` → 14). The two repaired files still collect
**65** nodes on both trees, so no test was added, removed or skipped to make the tree green.

The 15 remaining nodes are **not** this pulse's: 10 are the environment-only TypeScript failures, 1
is the Living Gate F-01 node held for a sovereign decision, 3 are separate defects recorded in §8,
and 1 is the sovereign-reserved CE-01 `weaver.autonomy` collection error.

---

## 6. Findings recorded, not repaired

1. **The suite was executed-but-not-selected, and the first reading of that was wrong.** §3.1
   records both the corrected measurement and the fact that the initial `grep` for the filename
   produced a *false* "no workflow executes it". A filename grep cannot see a directory argument;
   the wiring guard measures execution, not mention.
2. **`provider-routing.yml`'s `push` filter has one path while its `pull_request` filter has 21.**
   `tests/test_ci_gate_trigger_coverage.py::test_push_and_pull_request_filters_are_identical`
   therefore cannot cover that workflow, and the asymmetry is pre-existing. Not repaired: it is a
   selection-surface change on a gate this pulse does not own.
3. **Nine `sg-02-fe-2-v.yml` steps and one `provider-routing.yml` step are `continue-on-error`.**
   That is deliberate for reporting surfaces. Recorded because it is why the suite could execute
   there and still produce no verdict.
4. **`test_durable_substrate.py::test_leading_comments_are_preserved_for_postgres_ddl`** fails
   because the SQLite→PostgreSQL DDL translation emits `id INTEGER PRIMARY KEY` where the test
   requires `BIGSERIAL PRIMARY KEY`. That is a **migration-parity** defect (directive §F rank 3), not
   a test-shape defect. Separate bounded work.
5. **`test_github_webhook_surface_inventory`** reports
   `POST /api/lab/engineering/pr-review/webhook` as a webhook operation absent from the recorded
   inventory — an inventory/observability drift, separate work.
6. **`test_canonical_browser_report.py::test_the_workflow_does_not_decide_the_verdict_itself`** finds
   `report.result = 'FAIL';` inside the workflow — a workflow deciding a verdict it should report.
   Separate work.
7. **The foundation suite's capability matrix still declares gaps** (platform project entity,
   universal entity projections, service accounts, audit query surface, task entity, approval
   entity). Those rows are detectors, not failures; they flip when the slices land. Nothing here
   changed them, and no row was promoted.
8. **`api/main.py` is exactly 2600 lines — the budget ceiling, with zero headroom.** Untouched by
   this pulse, but any future line added there breaches
   `tests/architecture/test_layer_boundaries.py::test_api_main_line_count_within_budget`. Recorded so
   the next pulse does not discover it mid-change.

---

## 7. Gates

| Gate | Movement |
| --- | --- |
| G1 Architecture | **unchanged** — no contract, boundary or ownership change |
| G2 Implementation | **unchanged** — no production code changed; the implementation was already correct |
| G3 Security | **advanced and re-pinned** — tenant concealment is now asserted at a strength it never had (id-distinctness, header agreement, single-envelope), and a leak of workspace existence reddens it (control A) |
| G4 Testing | **advanced** — 4 dead nodes restored to real assertions; 14 new wiring nodes; 5 live negative controls |
| G5 CI | **pending on the pushed head** — §9.1. A green job is not read as evidence that tests ran |
| G6 Integration | **unchanged** — the live half still needs an authorised identity and deployment access |
| G7 Operational acceptance | **open** — no authorised identity exercised a workflow |
| G8 Documentation | **advanced** — the wiring requirement is executable, so the "how is this gate selected" question is answered by a test rather than by prose |
| G9 Human acceptance | **OPEN** |
| G10 Commissioning | **OPEN** |

**Nothing is `DELIVERED`.** No merge, no deployment, no data mutation, no acceptance. Both this
pulse's branch and the two prior pulse branches remain drafts.

---

## 8. Blockers, re-ranked

1. **GOVERNANCE (human).** CONTRACT-01/02 remain unratified. Unchanged; it gates every acceptance
   claim for Deliverables 1–3.
2. **HUMAN DISPOSITION OF THE QUEUE.** 11 open drafts: Arkadia `#828`, `#829`; Media OS `#12`–`#16`;
   Farm OS `#7`, `#11`, `#12`, `#13`. Merge order is a human decision, and #828/#829 are a stack.
3. **G6 LIVE HALF (human/environment).** A real product↔platform exchange needs an authorised
   identity and deployment access.
4. **G7 PER-DOMAIN WORKFLOW ACCEPTANCE.** Needs authorised test identities on a real database.
5. **MISSING UNIVERSAL CAPABILITY.** Platform-owned project / task / approval projections — a design
   decision CONTRACT-02 does not currently answer.
6. **MACHINE IDENTITY + ENTITLEMENT SOURCE.** CONTRACT-02 §4.2 selects no machine credential.
7. **SEPARATE TECHNICAL DEFECTS.** The Postgres DDL parity failure, the webhook inventory drift, the
   workflow that decides its own verdict, and `provider-routing`'s asymmetric `push` filter (§6).
8. **ENVIRONMENT (human).** Media OS Vercel Preview has no `DATABASE_URL`.

---

## 9. Next eligible bounded move

**Pulse 20 — the Arkadia-side read-only conformance harness for a product adapter**, as pulse 18
proposed, now with a corrected scope note.

Rationale: blocker 3 is the only remaining item that is code-shaped and unblocked. It cannot prove
the live exchange by itself — that needs a credential — but it can remove every ambiguity about *how*
the exchange is judged, so the human-run step becomes one command with a recorded verdict rather than
an improvised sequence. Media OS `#14` and Farm OS `#13` then share one oracle.

It should be **wired the way this pulse had to repair**: the harness must be executed *and* selected
by a gate in the same change, with the executes-to-selects invariant stated over it. Pulse 19 exists
because that was skipped once.

What must **not** happen: a second adapter PR on either product while `#13`/`#14` are open; any change
to a product's `adapter_state` without a live conformance run; and no pulse may re-open the provenance
rules — they are executable and controlled.

**An alternative if the owner prefers technical debt first:** the Postgres DDL parity defect (§6.4),
which is directive §F rank 3 and independent of every human decision. It is smaller than the harness
and touches the migration pipeline both products will consume.

---

## 10. Directive section J report

```
PROGRAMME: Arkadia Ecosystem Integration Programme
PULSE:     19
SANDBOX:   fresh session; three canonical repositories re-read from GitHub, no state inherited
DELIVERABLE: Arkadia One (Deliverable 1) — security and idempotency verification
REPOSITORY: Arkadia-Oversoul-Prism/Arkadia
BASE SHA:  bbf6e67a480377734d691d0b437d393d975c590b
FINAL SHA: the commit carrying this file (a document cannot contain its own hash)
BOUNDED MOVE: restore the four platform guards that the CONTRACT-02 section 6 envelope
              invalidated — tenant concealment and the idempotency refusal codes — and make
              the gate that carries them select and execute them
IMPLEMENTATION: tests/test_arkadia_one_foundation_acceptance.py (_error_code reads only the
              contract envelope; concealment asserts identity-except-request-id plus id
              distinctness and header agreement); tests/test_platform_idempotency.py
              (_refusal() asserts the envelope; three KeyError assertions restored);
              tests/test_arkadia_one_foundation_ci_wiring.py (new, 14 nodes);
              .github/workflows/solspire-route-composition.yml (suite + judge in both path
              filters and two executing steps). No production code changed.
TESTS:        before: foundation 1 failed/50 passed/1 skipped; idempotency 3 failed
              after:  seven platform suites 109 passed/2 skipped
              wiring guard before wiring: 1 failed/7 passed/6 skipped; after: 14 passed
              wiring + judge + contract + generic workflow suites: 320 passed
              architecture: 11 passed; CP10 judge: PASS; py_compile api/main.py: clean
              full suite: main 18F/6080P/31S/2xf/1E (19 nodes, 211296302d…)
                          branch 14F/6098P/31S/2xf/1E (15 nodes, 6e0681b0…)
                          comm empty in the added direction; +18 passed = 4 repaired + 14 new
              five live negative controls, each restored byte-identically (sha256sum -c OK)
CI:           to be read on the exact head on the pull request; G5 is claimed for that head only
PR:           new draft, prog/pulse-19-platform-envelope-guard-restoration-01
EVIDENCE:     this file; the five control transcripts; the two full-suite logs and their node-set
              hashes; the wiring guard and its negative controls
GATES CLOSED: none at programme level
GATES OPEN:   G1 (projections), G2 (governed writes), G3 (machine identity, rate limiting,
              pen test), G5 (this head, pending), G6 (live half), G7, G9, G10
BLOCKERS:     contract ratification; disposition of 11 open drafts across three repositories;
              live G6 needs deployment access and an authorised identity; G7; platform
              projections; machine identity and entitlement source; three separate technical
              defects recorded in section 6; Media OS Vercel Preview environment
NEXT PULSE:   the Arkadia-side read-only conformance harness, wired with the executes-to-selects
              invariant; alternative: the Postgres DDL parity defect
AUTHORITY REQUIRED: merge of this branch and of #828/#829; disposition of the Media OS and Farm OS
              stacks; CONTRACT-01/02 ratification and the section 15 approvals; entitlement-source,
              machine-credential and rate-limit decisions; any change to a product's adapter_state;
              every deployment, production data access and commissioning act
STATUS:       COMPLETE for the bounded move. The programme is not complete and nothing is
              DELIVERED or ACCEPTED.
```

---

## 11. Register pointers — OWED, and why they are not applied here

`docs/programme/ARK-ECOSYSTEM-001-REGISTER.md` is edited by two open drafts (`#828` repoints §0/§5/§10;
`#829` adds §5.6 and a §10 row). This pulse deliberately does **not** become a third editor of that
file: a fourth competing hunk is exactly the composition failure pulse 08 was created to stop, and it
would make this otherwise conflict-free branch unmergeable against both.

The debt is therefore named precisely, so whoever lands the stack can apply it mechanically:

- **§0.0** — append one line: "Pulse 19 restored four platform guards the CONTRACT-02 §6 envelope had
  invalidated (tenant concealment, idempotency refusal codes) and wired the foundation acceptance
  suite into `solspire-route-composition.yml`; see `pulses/PULSE-19.md`."
- **§5** — new subsection `### 5.7 Pulse 19 — platform envelope guard restoration — 2026-12-28`,
  linking `pulses/PULSE-19.md`, recording: 4 dead assertions restored, 14 new wiring nodes, 5 live
  negative controls, failing/error node set 19 → 15 with zero additions, no merge.
- **§10** — one index row: `| 19 | docs/programme/pulses/PULSE-19.md | this branch |`.

**Register drift, restated:** `main`'s register header still reads "Last updated: pulse 04" while
eighteen pulse records exist across branches. #828 repairs the currency; it is unmerged. Repeating
this here does not close it.
