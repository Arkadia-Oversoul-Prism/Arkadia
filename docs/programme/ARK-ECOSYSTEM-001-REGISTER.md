# Arkadia Ecosystem Integration Programme — Canonical Register

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Directive form:** OpenHands × Hourly Weaver × Fresh-Sandbox Closure
**Register owner:** Arkadia (`Arkadia-Oversoul-Prism/Arkadia`), canonical location `docs/programme/`
**Register structure:** pulse 08 (2026-12-27) — state moved to append-only pulse records
**Authority:** this register records state. It grants nothing. Merge, deployment, data mutation,
credential rotation and commissioning remain human decisions.

State vocabulary (never collapsed): `DESIGNED -> IMPLEMENTED -> TESTED -> ACCEPTED -> DELIVERED ->
COMMISSIONED`. A contract is not an endpoint; an endpoint is not acceptance; green CI is not
commissioning.

---

## 0. How this register is maintained

Until pulse 07, every pulse rewrote the **whole** state narrative of this file. Four pulses ran
concurrently (04–07, PRs #813/#816/#817/#818) and therefore conflicted over the entire document:
`#813` vs `#818` produced **six** conflict regions, one spanning roughly 400 lines. Resolving that
by hand would have been prose arbitration over which pulse's measurement of `main` was "true".

The register is therefore split:

| Kind of content | Where it lives | Mutability |
| --- | --- | --- |
| Durable programme identity, deliverables, milestones, gate definitions, authority rules | this file | changes rarely, needs review |
| **Measurement** of repository state, gate status, blockers and next move | `docs/programme/pulses/PULSE-NN.md` | **append-only**; a pulse never edits another pulse's record |
| Merge-queue composition state | this file, section 9 | rewritten when the queue changes |
| Pointer to the newest pulse record | this file, section 1 | **one line per pulse** |

Consequence: a future pulse appends one new file and touches one pointer line, so concurrent pulses
no longer collide. Do not re-inline a pulse record into this file, and do not edit a published pulse
record. If a pulse record is wrong, append a correction file that names it.

Measurement discipline that binds every pulse, because this programme has paid for it repeatedly:
attribute test results by **node identity**, never by counts; a green job is evidence about the tree
that produced it and nothing else; `UNKNOWN`, `BLOCKED` and `STALE` are never converted into
`VERIFIED` by repetition; and a **composed** tree is measured, never inferred from two green branches.

---

## 1. Current state

**State is measured by the newest pulse record.** Read it, do not read a summary here:

- Newest: [`pulses/PULSE-09.md`](pulses/PULSE-09.md) — 2026-12-27 — installation suspension lifecycle.
- Prior: [`pulses/PULSE-08.md`](pulses/PULSE-08.md), [`pulses/PULSE-07.md`](pulses/PULSE-07.md),
  [`pulses/PULSE-06.md`](pulses/PULSE-06.md), [`pulses/PULSE-05.md`](pulses/PULSE-05.md),
  [`pulses/PULSE-04.md`](pulses/PULSE-04.md), [`pulses/PULSE-03.md`](pulses/PULSE-03.md).

At the time of writing, the newest measurement is pulse 09:

| Repository | `main` | Note |
| --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `a64b7a9c` | #810 register, #811 registry, #812 `/me`, #814 engineering maturity, mobile fix |
| `Arkadia-Oversoul-Prism/church-media-os` | `f53fe438` | Media OS `CI` and validation green on `main` |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `241ae03c` | advanced from `aa422a4b`; `validate` green |

Branch protection and rulesets are **UNKNOWN**: `/branches/main/protection` returns 403 to the
automation token on all three repositories and each reports 0 rulesets. That is unmeasured, not
"none".

---

## 2. Deliverables

The programme has exactly three deliverables. A deliverable is `DELIVERED` only when it is merged,
and `ACCEPTED` or `COMMISSIONED` only by an explicit human act.

### DELIVERABLE 1 — Arkadia One (universal operating foundation)

Required capabilities and the state the evidence supports. Per-slice detail is in the pulse records;
this table records only what the evidence establishes.

| Capability (directive section D) | State | Evidence |
| --- | --- | --- |
| Personal and organisational workspaces | IMPLEMENTED + TESTED | `solspire/workspace_manager.py`, `solspire/organisation_workspace_manager.py` |
| Organisations and memberships | IMPLEMENTED + TESTED | same, `workspace_memberships` |
| Owner / administrator / member / guest roles | IMPLEMENTED + TESTED | role policy in the manager; an ADMIN cannot act on an ADMIN or the OWNER |
| Server-enforced authorization | IMPLEMENTED + TESTED | every `/api/platform/v1` route derives actor and scope from the verified token |
| Tenant isolation | IMPLEMENTED + TESTED (platform-internal) | cross-workspace read, write and revoke return the same 404 as a nonexistent workspace |
| Workspace and project lifecycle | IMPLEMENTED + TESTED | create / rename / suspend / restore with monotonic version and `If-Match` |
| Product installation and registration | IMPLEMENTED + TESTED, one gap | `solspire/platform_product_registry.py`; install / read / revoke (merged) plus the `SUSPENDED` lifecycle and the fail-closed `active_installation` predicate (unmerged, pulse 09). Entitlement source and non-human identity remain open |
| Universal entity contracts | PARTIAL | organisations, workspaces, products and installations are platform-owned; person / project / task / asset / resource / production / approval / event / deliverable are not yet platform contracts |
| Versioned platform API `/api/platform/v1` | IMPLEMENTED + TESTED | 23 operations with pulse 09's two transitions (21 merged), contract version `1` |
| Integration authentication and revocation | PARTIAL | revocation yes; **no non-human caller identity** (CONTRACT-02 §4.2 deliberately selects none) |
| Audit trails and provenance | IMPLEMENTED + TESTED | `workspace_audit_events` with actor, event and request id |
| Governed task execution | PARTIAL | Engineering Lab / AOS-05 orchestration state machine (#814), not a platform contract |
| Human approval checkpoints | PARTIAL | AOS-05 approvals (#814), not exposed through `/api/platform/v1` |
| Error handling, observability and recovery | IMPLEMENTED on an unmerged PR | CONTRACT-02 §6 envelope and per-operation rate limit (#818) |
| Backward-compatible migrations | PARTIAL | SQLite and PostgreSQL dual dialect proven in CI for the platform tables; no versioned migration ledger for the platform store |

Both contracts (`ARKADIA-ORGANISATIONAL-WORKSPACE-CONTRACT-01`,
`ARKADIA-PRODUCT-INTEGRATION-CONTRACTS-02`) still declare **Implementation authority: NONE** and
**HUMAN REVIEW REQUIRED**, and CONTRACT-02 §15 requires seven approvals before *any* implementation
PR. Code has outrun the contracts: five slices are merged or in review against an unratified design.
Nothing here can be `ACCEPTED` until the owner ratifies, or records the divergence.

### DELIVERABLE 2 — Media OS

`church-media-os`: Next.js 15, Prisma 6, PostgreSQL, Firebase identity, institution-scoped
authorization, independently deployable. The thirteen required domains were audited against routes,
Prisma models and tests in [`pulses/PULSE-05.md`](pulses/PULSE-05.md); review, revision and approval
(domain 9) is implemented on PR **#12** (unmerged). Church-specific workflows are retained as the
vertical configuration. **Integration adapter to Arkadia One: NOT IMPLEMENTED — BLOCKED** (section 6).

### DELIVERABLE 3 — Farm OS

`rhema-farm-os`: Next.js 15, Prisma 6, PostgreSQL, NextAuth v5 credentials with Argon2id,
division-scoped capabilities, provenance-aware records, executive and operations authority model
preserved. The fifteen required domains were audited in
[`pulses/PULSE-06.md`](pulses/PULSE-06.md); the land and facilities register is on PR **#11**
(unmerged). Unknown is not zero, and derived or reconstructed records do not become confirmed
operational data. **Integration adapter to Arkadia One: NOT IMPLEMENTED — BLOCKED** (section 6).

### Cross-product integration

No adapter, no authenticated service call by a product, no tenant mapping, no cross-product
visibility. Directive section E's ten proofs are all open. The platform half they will consume
(identity, memberships, installations, revocation, audit) exists; the product half is blocked by
CONTRACT-02 §15.

---

## 3. Milestones

| ID | Milestone | State |
| --- | --- | --- |
| M1 | Canonical contracts for organisational workspace and product integration | DESIGNED (merged) — human ratification outstanding |
| M2 | Organisation workspace, membership, invitation and audit | IMPLEMENTED + TESTED (merged) |
| M3 | Versioned `/api/platform/v1` read surface including identity introspection | IMPLEMENTED + TESTED (merged) |
| M4 | Product registry, installation and revocation | IMPLEMENTED + TESTED, read-only slice (merged) — `SUSPENDED` lifecycle added in pulse 09 (unmerged); entitlement source and non-human identity open |
| M4b | Platform mutation hardening: idempotency, uniform error envelope, rate limit | IMPLEMENTED + TESTED, unmerged (#813 with #818; composition reconciled by pulse 08) |
| M4c | Installation suspension and resumption, with a fail-closed resolution predicate | IMPLEMENTED + TESTED, unmerged (pulse 09, PR #820, stacked on #819) |
| M5 | Media OS read-only integration proof | NOT STARTED — BLOCKED on §15 |
| M6 | Farm OS read-only integration proof | NOT STARTED — BLOCKED on §15 |
| M7 | Governed cross-product visibility and orchestration | NOT STARTED |

Dependencies: `M1 ratification -> any acceptance claim for M2/M3/M4`; `M4 -> M4b -> M5`;
`M4 -> M4c`; `M4 -> M6`; `M5 and M6 -> M7`. M5 and M6 additionally require the explicit tenant mapping of
CONTRACT-02 §5.5, which is a controlled write and therefore a human decision.

**The credential question is narrower than earlier pulses recorded.** CONTRACT-02 §4.2 *prefers* a
user-delegated call that forwards the user's short-lived Firebase ID token for the first slice; a
machine credential is required only for background jobs that have no human context. M5 and M6 are
therefore not blocked by the absence of a machine credential. They are blocked by ratification and
by the explicit-scope authorization in §15 item 7.

---

## 4. Gate definitions and status

| Gate | Definition | Status | Basis |
| --- | --- | --- | --- |
| G1 Architecture | contracts, boundaries, dependencies and ownership correct | PARTIAL | contracts merged but self-declare PROPOSED; universal-entity surface incomplete |
| G2 Implementation | functionality exists in the relevant application | PARTIAL | platform slices real, including the installation `SUSPENDED` lifecycle (pulse 09, unmerged); both adapters and the universal-entity projections absent |
| G3 Security | authentication, authorization, tenant isolation and data integrity verified | PARTIAL | extensive negative tests; no machine identity, no pen-test, per-operation rate-limit policy unratified |
| G4 Testing | unit, integration, migration and end-to-end tests pass | PARTIAL | composed platform suites green (pulse 08) and the lifecycle suite added to the PostgreSQL persistence gate (pulse 09); no universal-foundation acceptance suite; product suites audited per domain only |
| G5 CI | required checks green on the exact submitted commit | CLOSED for `57ab1e05` | 22/22 check-runs `success` on that head (pulse 08), including `test`, `persistence-contract` and `http-error-contract`. `main` itself is not re-measured every pulse |
| G6 Integration | the real product adapter talks to the actual platform API | OPEN — BLOCKED | no adapter may be opened before §15 approval |
| G7 Operational acceptance | real workflows with authorised identities and representative data | OPEN | no authorised identity has exercised an integrated workflow |
| G8 Documentation | deployment, recovery, permissions, operations and support | PARTIAL | contracts and pulse records; no adapter runbook, no platform recovery procedure |
| G9 Human acceptance | the owner has reviewed and explicitly accepted | OPEN | no acceptance recorded for any deliverable |
| G10 Commissioning | deployment and production commissioning authorised and verified | OPEN | none requested |

---

## 5. Pulse index

Newest first. Each file is that pulse's own record, append-only, and is the authority for its
measurements.

| Pulse | Date | Deliverable | Repository | Record | Disposition |
| --- | --- | --- | --- | --- | --- |
| 09 | 2026-12-27 | Arkadia One | Arkadia | [`PULSE-09.md`](pulses/PULSE-09.md) | installation `SUSPENDED` lifecycle; PR #820 draft, stacked on #819 |
| 08 | 2026-12-27 | Programme (composition) | Arkadia | [`PULSE-08.md`](pulses/PULSE-08.md) | merge-queue reconciliation; companion patch required |
| 07 | 2026-12-27 | Arkadia One | Arkadia | [`PULSE-07.md`](pulses/PULSE-07.md) | PR #818 draft |
| 06 | 2026-12-27 | Farm OS | rhema-farm-os | [`PULSE-06.md`](pulses/PULSE-06.md) | audit plus PR #11 draft |
| 05 | 2026-12-27 | Media OS | church-media-os | [`PULSE-05.md`](pulses/PULSE-05.md) | audit plus PR #12 draft |
| 04 | 2026-12-26 | Arkadia One | Arkadia | [`PULSE-04.md`](pulses/PULSE-04.md) | PR #813 draft |
| 03b | 2026-12-26 | Merge execution (authorised) | Arkadia, Media OS | [`PULSE-03.md`](pulses/PULSE-03.md) | #811, #812, #810 and #11 merged |
| 03 | 2026-12-26 | Arkadia One | Arkadia | [`PULSE-03.md`](pulses/PULSE-03.md) | #812 |
| 02 | 2026-12-26 | Arkadia One | Arkadia | [`PULSE-03.md`](pulses/PULSE-03.md) | #811 |
| 01 | 2026-12-26 | Media OS (pipeline integrity) | church-media-os | [`PULSE-03.md`](pulses/PULSE-03.md) | #11 |

Pulses 01 to 03b were published inline in this register before the split; their records were moved
verbatim into `pulses/PULSE-03.md`, and pulses 04 to 07 into their own files, extracted from the
branch that owned each. No content was rewritten during the split.

---

## 6. Blockers, ranked by directive section F

1. **GOVERNANCE (human authority).** CONTRACT-01 and CONTRACT-02 declare `Implementation authority:
   NONE`, and CONTRACT-02 §15 requires seven approvals: ratification, resolution of the ten
   engineering choices, approval of the v1 route surface, selection of one first slice, a migration
   and rollback plan, tenant-mapping and revocation tests, and explicit authorization of the exact
   scope. Five slices are merged or in review without it. Authorising a *merge* is not ratifying a
   contract and is not G9 acceptance. This gates every acceptance claim for Deliverables 1 to 3 and
   hard-blocks M5, M6 and M7.
2. **SECURITY / DATA INTEGRITY (policy is human authority; partly buildable).** Non-human caller
   identity is deliberately unselected (§4.2) and matters only for unattended jobs. The entitlement
   source (§13 item 3) is the owner's decision, and the catalogue is the entitlement source today.
   Per-operation rate-limit policy is unratified. No pen-test has been run.
3. **COMPOSITION (technical, resolved by pulse 08 pending the human merge).** Four concurrent pulses
   produced four PRs that cannot all merge as they stand: #813 and #818 are green individually and
   turn `main` red together, and all four rewrote the register. Pulse 08 reconciles both problems;
   section 9 records the order.
4. **ENVIRONMENT (human authority).** Media OS Vercel **Preview** deployments fail because the
   Preview environment has no `DATABASE_URL`; it reproduces on `main` without the variable, so it is
   not attributable to a PR. Previews cannot serve as acceptance evidence until it is closed.
5. **MISSING UNIVERSAL CAPABILITY (technical, eligible).** The installation `SUSPENDED` lifecycle
   is implemented and tested on PR #820 (pulse 09), pending merge. What still does not exist is a
   platform-owned project / task / approval projection — the architectural half of this blocker.
6. **MISSING ACCEPTANCE SUITE (technical, eligible).** No suite measures Arkadia One's fifteen
   required capabilities end to end through the composed application. Completion criterion 1 cannot
   be claimed without it, and it is the artifact G9 review needs.
7. **UNAUDITED PRODUCT SCOPE (narrowed).** Both products are audited as of pulses 05 and 06. What
   remains is that neither audit is an acceptance suite tied to the directive's domain lists, and no
   product-side negative test proves cross-tenant isolation across products.
8. **DOCUMENTATION / OPERATIONS (technical, eligible).** No adapter runbook, no platform recovery
   procedure, no data-retention statement for the platform store.

---

## 7. Next eligible bounded move

Blockers 1 and 2 require the owner, and blocker 5's remaining half is architectural. Blockers 3 and
5 (suspension) now await human merges rather than more code. Under section F the highest-ranked
*eligible* item is therefore blocker 6:

- **Pulse 10 — universal foundation acceptance suite.** One suite that exercises Arkadia One's
  fifteen required capabilities end to end through the composed application, capability by
  capability, with per-capability evidence rather than a count. Completion criterion 1 cannot be
  claimed without it and it is the artifact G9 review needs. It must state which capabilities it
  cannot exercise (both adapters, machine identity) instead of asserting them.
- **Pulse 11 — the platform-owned project / task / approval projection** (the architectural half of
  blocker 5), which needs a design decision and is larger than one bounded move.

A note carried forward from pulse 08 and still true: a pulse must not open a fourth concurrent
implementation lane. Pulses 10 and 11 should begin only once the #819 → #820 stack has a human
disposition, or on a lane that touches neither.

---

## 8. Human approval requirements

- Ratification or rejection of CONTRACT-01 and CONTRACT-02 as governing design (blocker 1). Until
  then every merged slice is `DELIVERED` at most, never `ACCEPTED`.
- Decision on the installation entitlement source (§13 item 3) and on the credential model for
  unattended callers (§4.2) — the latter blocks background jobs only, not M5 or M6.
- Approval of CONTRACT-02 §15 items 4 to 7 in full, including the explicit tenant mapping, which is a
  controlled write.
- Vercel Preview environment configuration (blocker 4), which needs project settings access.
- Every merge (GOV-04 bounded delegation applies only to the designated operator within its
  authorization record), every deployment, every production data access, and any commissioning act
  (G9, G10).

---

## 9. Merge-queue composition state — measured by pulse 09

Arkadia open PRs at pulse 09: **#813** (idempotency, draft), **#816** (pulse 05 record, draft),
**#817** (pulse 06 record, draft), **#818** (error contract and rate limit, draft), **#819**
(composition of those four plus the companion patch and the register split, draft) and **#820**
(this pulse's installation lifecycle, draft, base `prog/pulse-08-composition-01`). Media OS **#12**
draft. Farm OS **#11** draft, and **#7** open outside this programme.

`#820` is deliberately **stacked** on `#819` rather than branched from `main`, and the reason is
measured: its two new mutating routes must carry `@idempotent`, and the guard that requires that
ships on `#819`, not on `main`. A `main`-based version of this change is green alone and reddens
`main` the moment `#819` merges. Measured on this branch: without the decorator **2 failed, 20
passed, 1 skipped**; with it **22 passed, 1 skipped**. If `#819` is closed instead of merged, `#820`
must be rebased onto `main` and the two decorators plus the envelope-shaped assertions adjusted —
recorded here so that rebase is a known, bounded step rather than a discovery.

**Measured, not inferred.** Composing the four Arkadia branches in a worktree
(`#818 -> #813 -> #816 -> #817`, each merge recorded) gave:

| Pair | Textual result |
| --- | --- |
| #818 onto `main` `a64b7a9c` | clean |
| plus #813 | `solspire/platform_workspace_router.py` **auto-merges**; the register conflicts in six regions |
| plus #816 and #817 | register conflicts only; no code path conflicts |

So the code slices are textually independent, and the contention was the register's design
(section 0). Textual independence is not semantic compatibility:

| Tree | Platform suites (nine files) | Result |
| --- | --- | --- |
| #813 alone | idempotency and peers | green as recorded by pulse 04 |
| #818 alone | error contract and peers | green as recorded by pulse 07 |
| **#813 with #818** | same nine files | **3 failed, 68 passed, 1 skipped** — `test_same_key_different_digest_is_a_conflict`, `test_in_progress_claim_is_rejected_then_retryable`, `test_key_without_resolvable_subject_is_rejected` |
| **#813 with #818 and the companion patch** | same nine files | **76 passed, 1 skipped** |

Cause: CONTRACT-02 §6 fixes one error envelope, `{"error": {code, message, request_id}}`, and #818
implements it. #813's three assertions still read the pre-#818 shape `detail.code`, so they pass on
their own branch and fail the moment the envelope exists. **Neither merge order is green without the
companion patch**, which rides on PR #819 (branch `prog/pulse-08-composition-01`): the three
assertions now read `error.code`, the contract-correct target. The patch is test-side only, and
changes no production behaviour.

Recommended order for the human, with what each step needs:

1. **#819** — composed from #818 and #813, the companion patch, the register split and pulse 08's
   record. It supersedes #813 and #818 for merge purposes; both may then be closed as superseded
   rather than merged, which is the only way to avoid a red `main`.
2. **#820** — this pulse's installation lifecycle, rebased or retargeted automatically onto `main`
   once #819 merges. It carries pulse 09's record and the register edits that depend on #819.
3. **#816 and #817** become redundant once #819 carries pulses 04 to 07 as append-only records. Close
   them, or merge them first and rebase #819, but not both, and never merge #813 and #818 separately.
4. Media OS **#12** and Farm OS **#11** are unaffected by this composition and merge on their own
   repositories' gates.

This section is the only part of the register a composition pulse should rewrite. It records a
queue, not an authority: the order above is a recommendation, and every merge remains a human act.

## 10. Pulse records after this register's snapshot (append-only pointer)

The register above is the reconciled snapshot; individual pulses live as append-only files under
`docs/programme/pulses/`, introduced by PR **#819**. A pulse does not rewrite another pulse's record.

| Pulse | Record | Carrier |
| --- | --- | --- |
| 03–08 | `docs/programme/pulses/PULSE-03.md` … `PULSE-08.md` | PR **#819** |
| 09 | `docs/programme/pulses/PULSE-09.md` | PR **#820** (stacked on #819) |
| 10 | `docs/programme/pulses/PULSE-10.md` | PR **#821** (branched from `main`, not from #819) |
| 11 | `docs/programme/pulses/PULSE-11.md` | PR this branch opens — composition of 08 + 09 + 10 |

Pulse 10 result in one line: the fifteen required deliverable-1 capabilities now have one executable
acceptance suite (`tests/test_arkadia_one_foundation_acceptance.py`, 50 nodes) stating five of them as
measured gaps with live detectors, plus one drift repair (the contract version had twelve literal
sources) and one workflow wiring change. `main` `a64b7a9c` and the pulse-10 branch carried an
**identical** failing/error node set (15 nodes, `sha256 b52b1192…`). No programme gate closed, and no
merge, deployment, data mutation or acceptance occurred.

Pulse 11 result in one line: #819, #820 and #821 are composed into a single tree — the two conflicts
the composition produced were resolved as a union of the workflow's suites and a register tail
rewritten around the append-only structure — and the composed tree is measured in
`docs/programme/pulses/PULSE-11.md`. Seven open drafts become one mergeable exact head with an
explicit supersession map; nothing was merged, deployed or accepted by this pulse.
