# Pulse 81 — the audit chain was verifiable only by the store that wrote it

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 81
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — directive section E item 7, provenance and audit
trails across the boundary
**Directive section J report:** section 9

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Every claim below was re-read from GitHub in this sandbox.

| Claim | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` | `git fetch`, `git log -1 origin/main` | `3716ef77bebfd3b60b75a3745cc0af6b1e96f634` (PR #862, pulse 46) — **confirmed** |
| Arkadia open drafts = 33 (#863–#895), pulse 80 §12.80 | `gh pr list --state open --limit 100` | **moved** — **34** (#863–**#896**) |
| Media OS `main` = `df3dd60d`, 10 open | `commits/main`, `gh pr list` | **confirmed** on both counts (#20–#29) |
| Farm OS `main` = `f8e10472`, 14 open | same | **confirmed** on both counts (#14–#27) |
| rank 1 (F-1 / F-1b security) closed | `pulls/852`, `pulls/856` | `merged: true` — **confirmed closed**, as pulses 66–80 recorded |
| rank 3 product pipelines | `commits/<sha>/check-runs` on both product `main`s | **still red**, repairs #20 / #14 still unmerged |

**A measurement error of mine, recorded rather than quietly fixed.** The first read of the queue in
this sandbox used `gh pr list --limit 40 | tail -20` and returned **20** drafts, which matches pulse
66 §30. That number was an artefact: `gh pr list --limit 40` returned 34 rows and my `tail -20`
truncated them. Pulses 67–80 exist as `prog/pulse-67…80` branches with PRs **#883–#896**. Anyone
reading "20 open drafts" from this pulse's first pass should read **34**. The lesson is the same one
the register already carries about abbreviated SHAs: a query whose output is post-processed can look
like a clean absence, and the count must come from the API's own `length`, not from a pipe.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security / data integrity (F-1, F-1b) | **No — closed.** Both merged (#852, #856). |
| 2 | Architectural dependencies — CONTRACT-01/02 unratified | **No.** Owner authority. |
| 3 | Broken pipelines — both product `main`s red | **No.** Repairs #20 (media) and #14 (farm) green and unmerged; and both queues are stacks, so a merge is a chain. |
| 4 | Missing universal capabilities | **No — occupied.** #863–#866 hold the router and entity modules. |
| 5 | Missing integration contracts — section E item 7, **provenance and audit trails across the boundary** | **Yes.** Pulse 66's handoff named exactly this, no open head claimed it, and it is the last unproven clause of section E. |
| 6–8 | Product workflows, acceptance suites, ops docs | Blocked by rank 3, or contended. |

Rank 5 was selected. Before writing a line, all **34** open heads were inventoried by path
(`pulls/<n>/files`, 769 rows): no head touches `solspire/platform_audit_chain.py`,
`tests/test_platform_audit_chain_*.py`, `tests/fixtures/audit_chain_vectors.json` or
`.github/workflows/platform-audit-chain.yml` — the last four do not exist on any branch.

## 3. The defect

CONTRACT-02 section 5.6 rule 2 fixes a tamper-evident chain: every audit write appends a `sha256`
over "the event fields plus its predecessor's digest", and two endpoints expose the trail and a
server-side verdict (`INTACT` / `BROKEN` / `EMPTY`). Section 12 requires an integrated product to
evidence "actor, action, resource, decision, timestamp and request correlation" across the boundary.

Measured on `main` `3716ef77`: **no client could verify anything.**

* the *material* was never specified — which fields, in what order, with which separators;
* `details` is stored as text and hashed as text, while the API returns it parsed, so a client that
  re-serialises it computes a different digest;
* the only available verdict is the store's own opinion about a store the product cannot read. An
  adapter could therefore report that the platform said its trail was intact, and nothing more;
* `grep -rln "audit_verification" tests/` matched only `test_arkadia_one_foundation_acceptance.py`,
  which tampers with a *stored row* and then asks the **server** — the client-side property was
  unmeasured, and a product reading a rewritten page would have had no way to notice.

So "provenance and audit trails across the boundary" was a documented contract and an executed
server-side check, not an operational cross-boundary integration. Directive §E item 7 is not
satisfied by a server grading its own store.

## 4. What this pulse implemented

**`solspire/platform_audit_chain.py`** — the rule, published. Stdlib only (`hashlib`, `json`,
`typing`); the guard asserts that import set by AST, so the module cannot acquire a store, database
or FastAPI dependency and stop being applicable to a product. It exposes
`CHAIN_ALGORITHM`, `CHAIN_MATERIAL_VERSION`, `CHAIN_MATERIAL_KEYS`, `canonical_details()`,
`entry_digest()`, `verify_page()` and `verify_trail_response()`.

**`tests/test_platform_audit_chain_verifiability.py`** — 17 nodes over the real router, reading the
trail **over HTTP from the response body alone**:

* *agreement*: the client reproduces every digest the store wrote on a live workspace, and the two
  functions agree across a matrix (unicode, `None` target, `None` request id, empty and nested
  details, negative and integer-valued timestamps) whose negative control is a `1e-3` nudge;
* *independence* — the load-bearing case: the returned page's `details` are edited in transit, the
  client reports `BROKEN` / `ENTRY_MISMATCH` **while the platform's own verdict stays `INTACT`**. A
  rewritten `actor_subject_ref`, a rewritten `prev_hash`, a dropped middle entry (`SEQUENCE_GAP`)
  and a page verified against the wrong workspace (`ENTRY_MISMATCH`, because the workspace id is in
  the digest) are each caught;
* *honesty*: a page that cannot be anchored is `PARTIAL`, never `INTACT`; a page whose oldest entry
  carries undecodable `details` is `PARTIAL` / `DETAILS_UNPARSABLE` rather than a fabricated break;
  a page rewritten consistently **from the genesis with every digest recomputed reads `INTACT`**,
  and only a `head` digest the client pinned earlier exposes it. That limit is asserted, not
  papered over, and is written into the contract amendment.

**`tests/fixtures/audit_chain_vectors.json`** — four chained vectors (inputs → expected digest), so a
client in another language, including the TypeScript adapters, can prove it implements the same
rule. `test_the_committed_vectors_reproduce_under_the_published_rule` re-derives them, and asserts
they are one chain rather than four independent rows.

**`.github/workflows/platform-audit-chain.yml`** — the gate that executes the guard, with
`pull_request` and `push` filters that name the module, the store whose digests the guard compares,
the router, the guard, its fixture and the workflow itself, plus `workflow_dispatch`.
**`tests/test_platform_audit_chain_ci_wiring.py`** (10 nodes) judges the gate: it executes both
suites, is not a mention (`echo pytest …` is rejected by tokenising the command and requiring
pytest to be the invoked word), selects every input for both events, keeps the two filters
identical, names itself, is dispatchable, and no job or step can exempt it.

**`docs/architecture/ARKADIA-PRODUCT-INTEGRATION-CONTRACTS-02.md` §5.7** — the amendment that makes
the rule normative, records the direction a trail must be verified in, scopes the verdict, and
states the tamper-*evident* / tamper-*proof* distinction as part of the contract. It carries the
same `Implementation authority: NONE / HUMAN REVIEW REQUIRED` line as §5.6: this records what was
implemented and is **not** ratification.

### 4.1 A repair measured and not taken

Delegating the store's private `_audit_entry_hash` to the published rule would be one implementation
instead of two. It was **measured** in a detached worktree against the four open heads that touch
`solspire/organisation_workspace_manager.py`: **four of four conflicts**, always on that file. A
deliberate one-line edit to the file every entity slice modifies would add a fifth conflict surface
to a 34-head queue, which is the cost this register already records for conflicts that no single
pulse can observe. The edit was therefore reverted, and the agreement is *executed* instead of
structural — the matrix comparison and the live reproduction of every stored digest both redden the
moment either side changes its material (proved by the store-drift control in §6). Promoting the
private rule onto the module is a bounded follow-on once the queue drains, and is recorded as such
rather than dropped.

## 5. Tests and measurements

| Command | Result |
| --- | --- |
| `pytest tests/test_platform_audit_chain_verifiability.py` | **17 passed** |
| `pytest tests/test_platform_audit_chain_ci_wiring.py` | **10 passed** |
| both together, branch head | **27 passed** |
| both together on the *composed* tree (#640e6e1d merged in, 0 conflicts) | **27 passed** |
| `pytest tests/ -k "platform or organisation or workspace or foundation_acceptance" --continue-on-collection-errors` on the composed tree | **652 passed, 8 skipped, 1 error** — the error is the sovereign-reserved CE-01 `weaver.autonomy` module/package collision |
| `python scripts/cp10_mutation_boundary_policy.py --judge` over the six new paths | **PASS** (exit 0) |
| `pytest tests/ -q -rEf --continue-on-collection-errors` (full suite, this branch) | **14 failed, 6488 passed, 33 skipped, 2 xfailed, 1 error** — failing/error **node set identical** to `main` `3716ef77` re-measured over the same files, `sha256 3659b0c6…` on both sides, `comm -3` empty |
| CI at head `e1f18515` | 21 check-runs: **`audit-chain` success** (the new gate executes the guard in CI), 17 further `success`; `router-composition` and `security-metadata` **failure — proven base-tree debt**, see §5.1 |

Files: `docs/programme/evidence/pulse-81/`.

### 5.1 The two red checks are `main`'s debt, not this branch's

This branch touches `solspire/**`, which selects two gates that **never ran on `main`** at
`3716ef77` — neither `router-composition` nor `security-metadata` appears among `main`'s 24
check-runs. Both fail on assertions that live in the **base tree**:

* `test_openapi_boundary_determinism::test_every_composed_operation_keeps_its_adjudicated_boundary`
  pins a **392**-operation inventory; the app composes **399**. This branch adds **zero** routes.
* `test_arkadia_one_foundation_acceptance::test_no_row_claims_progress_without_an_executable_assertion`
  demands a function, `test_a_documented_recovery_procedure_is_executed`, that does not exist.

Measured in a clean worktree at `main` `3716ef77`: **both fail identically** (`2 failed, 73 passed`;
`test_openapi_security_production_contract` fails on the same 399-vs-392 accounting). And measured on
the composed tree (this branch + #892 `640e6e1d`): the same two files are **94 passed** — the open
queue already repairs both. So this branch's red is (a) not caused by it, (b) already repaired by a
PR ahead of it in the queue, and (c) a fresh instance of the recorded class *"a path-filtered gate's
red can surface on an unrelated PR — the failing assertion can live in the base tree"*. The pins are
touched by #863–#892, so nothing was repaired here.


## 6. Negative controls (live, at the definition, restored byte-identically)

| Control | Change to the real tree | Result | Restored |
| --- | --- | --- | --- |
| store digest drift | `json.dumps(…, sort_keys=True, separators=(',',':'))` → `json.dumps(…, sort_keys=True)` in `organisation_workspace_manager._audit_entry_hash` | **8 failed, 9 passed** — every agreement node reddens, the message-form nodes stay green | `sha256 81030715…` verified |
| gate omits an input | `solspire/organisation_workspace_manager.py` removed from both `paths` filters | **3 failed, 7 passed** | `sha256 cc80db4a…` verified |

The second control is the input the wiring guard exists for: the guard's verdict is a function of the
store's digests, so a commit editing the store must run the gate even though the guard file itself
did not change.

## 7. What this pulse did not do

- **No merge, no deployment, no production data access, no credential change, no acceptance.**
- **No product capability was added to Media OS or Farm OS.** The rule is implemented, not consumed:
  neither adapter verifies a trail yet, and neither repository was touched — both `main`s are red and
  their queues are stacks, so a product-side change cannot be verified against a trustworthy base.
  G6's cross-boundary leg is therefore *advanced*, not closed.
- **The chain still has no signed head.** A client that pins `head` must store it somewhere it
  trusts; the platform offers no witness. Recorded as a contract question for the owner, not invented
  here.
- **`GET .../audit` still hashes `details` as text while returning it parsed.** The rule makes that
  workable, but a future material version could hash the parsed form. Not changed: that is a
  migration of every existing digest, and it is reserved.
- **G5 is unread at this head** until the checks are read; the gate that executes the guard selects
  the guard, the store, the router, the fixture and itself.

## 8. Queue state at the end of this pulse (measured)

| Repository | `main` | Open drafts | Note |
| --- | --- | --- | --- |
| Arkadia | `3716ef77` | **34** (#863–#896) + this branch | `main`'s check-runs **20 success / 2 skipped / 0 failure** |
| church-media-os | `df3dd60d` | **10** (#20–#29) | `main` red; #20 is its green repair, unmerged |
| rhema-farm-os | `f8e10472` | **14** (#14–#27) | `main` red; #14 is its green repair, unmerged |

This branch merges with **zero conflicts** into five measured heads — #864 (`a2e25f05`), #866
(`ab07a530`), #886 (`c96c3861`), the queue composition head #892 (`640e6e1d`) and the newest head
#896 (`84394f69`) — and its register append is end-of-file, so the section composes by union.

## 9. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
**PULSE:** 81
**SANDBOX:** fresh session; three repositories re-read before any mutation
**DELIVERABLE:** Arkadia One (Deliverable 1) — directive section E item 7, provenance and audit
trails across the boundary
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `3716ef77bebfd3b60b75a3745cc0af6b1e96f634`
**FINAL SHA:** this branch's head (recorded in the PR; the register cannot contain its own hash)
**BOUNDED MOVE:** publish the audit chain's digest rule so a product can verify a trail it did not
write, and prove over HTTP that an edited page is caught while the platform still reports the trail
intact.
**IMPLEMENTATION:** `solspire/platform_audit_chain.py` (stdlib-only rule, versioned material, scoped
verdicts); a 17-node guard reading the real router over HTTP from the response body alone; four
chained cross-language conformance vectors; `.github/workflows/platform-audit-chain.yml` plus a
10-node wiring guard; CONTRACT-02 §5.7 amendment (normative rule, unratified).
**TESTS:** 27 passed (guard + wiring); 27 passed on the composed tree; 652 passed / 8 skipped / 1
pre-existing collection error on the composed platform suites; two live negative controls (8 failed
/ 9 passed; 3 failed / 7 passed) restored byte-identically.
**CI:** read at head `e1f18515` (full 40-char SHA): 21 check-runs, **`audit-chain` success** — the new
gate executes the guard in CI — and 17 further success. `router-composition` and `security-metadata`
are **failure**, proven base-tree debt in a clean `main` worktree (§5.1) and already repaired by the
open queue, which composes the same two files at 94 passed. Nothing was repaired here.
**PR:** draft, this branch, base `main`.
**EVIDENCE:** `docs/programme/evidence/pulse-81/`.
**GATES CLOSED:** none.
**GATES OPEN:** G1/G2/G3/G4 advanced; G5 **advanced** — the executing gate is green at the exact head
(`audit-chain`), and the two red checks are base-tree debt the queue repairs; G6 advanced-not-closed (the rule is
implemented, no adapter consumes it); G7, G8, G9, G10 open; CONTRACT-01/02 unratified, so no
deliverable can be `ACCEPTED`.
**BLOCKERS:** rank 3 — both product `main`s are red and their repairs are green and unmerged, so no
product branch can produce a trustworthy verdict and the consumer half of §E item 7 is BLOCKED;
rank 2 — contract ratification is owner authority; rank 4 — every remaining capability row is
claimed by an open head.
**NEXT PULSE:** with §E item 7's platform half now verifiable, the remaining unproven §E clauses are
all *consumer*-side and therefore blocked on rank 3. The next eligible move is the one the register
has never been able to make for want of an unclaimed slice: a **Media OS adapter that verifies the
trail with these vectors** — but only after a human merges media #20, because a branch off a red
`main` cannot produce a trustworthy verdict. If #20 has not merged, take the fail-closed **signed
chain head** question instead: record the decision, not an implementation, since the witness
mechanism is a provider/credential decision the owner reserves.
**AUTHORITY REQUIRED:** human merges (#863–#896 or the queue, media #20–#29, farm #14–#27);
ratification of CONTRACT-01/02 and of §5.7; the entitlement-source, machine-identity and signed-head
decisions; any deployment or commissioning act.
**STATUS:** COMPLETE (the bounded move landed on a branch, tested, with two live controls). Not
merged, not deployed, not accepted.
