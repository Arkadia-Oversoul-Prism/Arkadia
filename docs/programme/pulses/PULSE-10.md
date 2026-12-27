# Pulse 10 — Arkadia One universal foundation acceptance suite

**PROGRAMME:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**PULSE:** 10
**SANDBOX:** fresh automation session (state re-read from GitHub; nothing carried from pulse 09)
**DELIVERABLE:** Arkadia One (universal foundation)
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `a64b7a9c` — `main`, verified with `git rev-parse HEAD` and
`GET /repos/.../commits/main` at pulse start
**FINAL SHA:** the head of `prog/pulse-10-foundation-acceptance-01` (a document cannot contain its
own hash, so the exact head is recorded on the pull request)
**PR:** new draft pull request for this branch
**AUTHORITY:** none exercised. No merge, no deployment, no data mutation, no credential action,
no acceptance.

State vocabulary is unchanged and not collapsed: `DESIGNED -> IMPLEMENTED -> TESTED -> ACCEPTED ->
DELIVERED -> COMMISSIONED`. An acceptance *suite* is not acceptance.

---

## 1. State reconstruction at pulse start

Measured 2026-12-27 against GitHub, not carried over from the register.

| Repository | Branch | Commit | How verified |
| --- | --- | --- | --- |
| `Arkadia` | `main` | `a64b7a9c` | `commits/main` |
| `church-media-os` | `main` | `f53fe438` | `commits/main` |
| `rhema-farm-os` | `main` | `241ae03c` | `commits/main` — **advanced** from `aa422a4b`, the value the register still records |

Open pull requests, all drafts, all untouched by this pulse:

| PR | Repository | Head | Base | Check-runs at pulse start |
| --- | --- | --- | --- | --- |
| #813 | Arkadia | `39d665cb` | `main` | 16 success, 2 failure, 1 skipped |
| #816 | Arkadia | `b291d00f` | `main` | 7 success |
| #817 | Arkadia | `2b9561f9` | `main` | 7 success |
| #818 | Arkadia | `9c1a747a` | `main` | 19 success, 1 failure |
| #819 | Arkadia | `3d774507` | `main` | 22 success |
| #820 | Arkadia | `0a22b5c3` | `prog/pulse-08-composition-01` | 14 success — **stacked on #819** |
| #12 | church-media-os | `d69c13b3` | `main` | — |
| #11 | rhema-farm-os | `3371508a` | `main` | — |
| #7 | rhema-farm-os | `ecad5647` | `main` | — |

Branch protection: `GET /branches/main/protection` returns **403** to this token on Arkadia. That
is unknown, not "no required checks". No claim in this record depends on it.

**The register on `main` is stale by seven pulses.** It stops at pulse 03b; pulses 04–08 exist only
on #819's branch, and pulse 09 only on #820's branch. Reconciling the register is #819's job (it
splits the durable register from append-only `docs/programme/pulses/PULSE-NN.md` records). This
pulse therefore writes its record into that *target* structure —
`docs/programme/pulses/PULSE-10.md` — and appends only a pointer block to `main`'s register, so the
two do not fight over the same region on merge.

**Queue composition, measured not assumed.** `#813` (idempotency) and `#818` (CONTRACT-02 §6 error
envelope) each fail the other's assertions when composed; #819 is the composition that resolves
that; #816/#817 become redundant once #819 carries pulses 04–07; #820 is stacked on #819 and must be
retargeted after it. This pulse adds **no** new member to that stack: it branches from `main` and
adds one new test file, one mechanical edit, and one workflow wiring change.

---

## 2. Blocker ranking at pulse start (directive section F)

| Rank | Blocker | State | Eligible without human authority? |
| --- | --- | --- | --- |
| 1 | Machine identity / credential model for non-human callers | open (CONTRACT-02 §4.2 defers to the owner) | **no** |
| 2 | Contract ratification (CONTRACT-01/02 say `Implementation authority: NONE`) | open | **no** |
| 3 | Vercel Preview environment (`DATABASE_URL` absent) | open — provider settings | **no** |
| 4 | Entitlement source for product installation | open (CONTRACT-02 §13 item 3) | **no** |
| 5 | Unaudited product domains (Media 13 / Farm 15) | partly closed on open branches (pulses 05–06) | yes, but owned there |
| 6 | **No acceptance suite for the fifteen D1 capabilities** | open | **yes — taken** |

Section F ranks a missing universal capability above an incomplete product workflow, and section I.1
makes "Arkadia One passes its universal foundation acceptance tests" a completion criterion. Ranks
1–4 each require a human decision, so the highest-ranked *eligible* move is rank 6 — which is also
what pulse 09 recommended. Taken.

---

## 3. Bounded move

**Implement one acceptance suite for the fifteen required capabilities of deliverable 1 at the HTTP
boundary, with the capability matrix expressed as a machine-checked honesty device.**

The point is not more tests of the same functions. It is that no single artifact stated what Arkadia
One *is*, end to end, and no artifact recorded which of the fifteen capabilities are absent. Both
now exist, and both are executable.

### 3.1 The suite — `tests/test_arkadia_one_foundation_acceptance.py` (new, 50 nodes)

- **Journeys (real behaviour, no mocks).** A real account creates an organisation, invites and
  admits real people, is refused by real authorization, is concealed from real outsiders, installs
  and revokes a real product, and leaves a real audit trail. The only substitution is the Firebase
  token-verification seam (`require_auth`), the same seam every existing platform suite uses; the
  anonymous-rejection invariants deliberately use the **production dependency and no override**.
- **Derived invariants.** Every published route is enumerated from `router.routes` and must answer
  **401** to an unauthenticated caller (20 routes, one node each). Every route answering `200` must
  carry `contract_version`. Neither list is restated by hand.
- **Capability matrix.** Fifteen rows, the directive's own wording and order. A `PRESENT`/`PARTIAL`
  row must name an executable test in the file; a gap row must state its gap *and* carry a detector
  that reads the route table, the source, or a live error body.
  `test_every_gap_detector_reads_the_tree` rejects a detector assembled from memory, with a negative
  control (`lambda: True`) that must fail the check.

### 3.2 The measured state of the fifteen capabilities on `main` `a64b7a9c`

| # | Capability (directive wording) | State | Evidence or gap |
| --- | --- | --- | --- |
| 1 | Personal and organisational workspaces | PRESENT | personal workspace preserved alongside a new organisation; provisioning is idempotent; no migration |
| 2 | Organisations and memberships | PRESENT | roles and statuses enumerated through the API |
| 3 | Owner, administrator, member and guest roles | PRESENT | guest read-only; admin cannot touch an owner or transfer ownership; only the owner removes an admin |
| 4 | Server-enforced authorization | PRESENT | 20/20 routes answer 401 anonymously; a non-member gets 404 `WORKSPACE_NOT_FOUND` |
| 5 | Tenant isolation | PRESENT | a foreign workspace is indistinguishable from an absent one (identical status, code and body); a refused mutation changes nothing |
| 6 | Workspace and project lifecycle | **PARTIAL** | workspace rename/suspend/restore proven; **no platform project entity** |
| 7 | Product installation and registration | PRESENT | catalogue, install, discover, revoke, reinstall, conflict, unsupported version, smuggled scope |
| 8 | Universal entity contracts | **ABSENT** | only Organisation, Workspace and Membership exist; Person/Project/Task/Asset/Resource/Production/Approval/Event/Deliverable do not |
| 9 | Versioned platform API | PRESENT | one constant now backs every response (§4) |
| 10 | Integration authentication and revocation | **PARTIAL** | revocation immediate and audited; **no non-human credential** |
| 11 | Audit trails and provenance | **PARTIAL** | actor/event/target/request-id written and proven; **no read/export/tamper-evidence surface** |
| 12 | Governed task execution | **ABSENT** | no platform task entity or execution surface |
| 13 | Human approval checkpoints | **ABSENT** | no platform Approval entity; human authority is enforced by repository governance, not by this API |
| 14 | Error handling, observability and recovery | **PARTIAL** | typed failures and correlation work; the §6 envelope is unimplemented on this tree |
| 15 | Backward-compatible migrations | PRESENT | additive DDL only (scanned), idempotent materialisation preserves rows, personal model untouched |

Five gaps are structural, and each carries a detector that flips when the missing thing arrives.

---

## 4. A defect the new invariant found, and repaired

`test_no_platform_route_publishes_a_second_version_literal` was written to assert one source of
truth for the contract version. It failed on its first run: the router emitted `contract_version`
from **two** places — `CONTRACT_VERSION` in four responses and the bare string literal `"1"` in
**twelve**. Pulse 03b had already corrected exactly this for `/me` and the registry, so the
remaining twelve were drift, not a decision.

Repair: `"contract_version": "1"` → `"contract_version": CONTRACT_VERSION`, twelve occurrences, one
file. The served values were already equal; the *source* was forked. The invariant now pins it.

---

## 5. Tests — commands and observed outcomes

All in this sandbox: Python 3.13, SQLite dialect, dependencies from `requirements.txt`.

| Command | Outcome |
| --- | --- |
| `pytest tests/test_arkadia_one_foundation_acceptance.py -q` | **50 passed** |
| `pytest tests/test_openapi_security_production_contract.py tests/test_openapi_boundary_determinism.py tests/test_platform_workspace_router.py tests/test_platform_product_registry.py tests/test_platform_product_registry_router.py tests/test_platform_identity_introspection.py tests/test_organisation_workspace_manager.py tests/architecture tests/test_m02a_ci_gate_integrity.py -q` | **141 passed** |
| `pytest tests/ --collect-only -q` (main, same environment) | 5975 collected |
| `pytest tests/ --collect-only -q` (this branch) | **6025** collected — +50, exactly this file |
| `git diff --name-only main \| python scripts/cp10_mutation_boundary_policy.py --judge` | **PASS** |

### 5.1 Full suite, node identity, same environment

| Tree | Result |
| --- | --- |
| `main` `a64b7a9c` | 14 failed, **5930** passed, 30 skipped, 2 xfailed, 1 error |
| this branch | 14 failed, **5980** passed, 30 skipped, 2 xfailed, 1 error |

Sorted `FAILED`/`ERROR` node lists: **15 nodes each**,
`sha256 b52b1192685045631cce6185800d3132eb83455d6cb1792743bde3b731e62415` on both, `diff` empty.
The `+50 passed` is exactly the new file. The single error is the sovereign-reserved CE-01
`weaver.autonomy` collision; ten of the fourteen failures are the known
`test_mission_lifecycle_adapter_contract.py` dependency gap. **Zero regression, attributed by node
identity and not by count.**

### 5.2 Negative controls — applied to the real files, restored byte-identically

Each mutation was applied to the implementation (not to a fixture or a copy), the suite was run,
then the file was restored and its `sha256` compared. Baseline and restored runs are both
**50 passed**.

| Mutation to the real implementation | Nodes that reddened |
| --- | --- |
| publish a route with no auth dependency | `test_every_published_route_refuses_an_anonymous_caller[GET-…/__unauthenticated_probe]` + the contract-version walk |
| reintroduce a `"1"` contract-version literal | `test_no_platform_route_publishes_a_second_version_literal` |
| drop `require_workspace_admin` from installation | `test_each_role_reaches_exactly_its_own_authority` |
| drop the membership check from installation listing | `test_a_non_member_is_refused_every_workspace_surface`, `test_a_foreign_organisation_is_indistinguishable_from_an_absent_one`, `test_a_suspended_workspace_is_concealed_from_every_member` |
| let the ownership transfer accept any caller | `test_ownership_transfer_moves_authority_and_demotes_the_previous_owner` |
| stop recording the correlation id in the audit writer | `test_a_request_id_survives_into_the_audit_trail` |
| add a `/projects` route, closing a declared gap | **skips** one node with a promotion instruction; no failure |

The last row is the load-bearing one for composition: a gap another branch closes must promote a
row, never redden a gate this pulse does not own. The suite survives the arrival of §6 for the same
reason — `_error_code` reads either `detail.code` or `error.code`, so **#818 landing does not redden
this suite**; the §6 detector then flips and the row skips for promotion instead.

---

## 6. What was wired, so the suite is executed rather than merely present

`.github/workflows/solspire-postgres-persistence.yml` runs the platform suites against **real
PostgreSQL**, which is the only dual-dialect evidence available for this slice (this sandbox has no
container runtime). The new file is added to **both** `paths` filters and to the executing step.
Hand-maintained filter lists are a known drift class; adding the suite to all three places in one
change is the discipline pulse 09 used for its own suite. The file is also reached by every
whole-suite step, because it lives under `tests/`, and its fixture honours
`ARKADIA_TEST_DATABASE_URL`, so it is the same suite in both dialects.

---

## 7. Gates

- **G4 (testing)** — strengthened: the fifteen capabilities now have one executable acceptance
  statement, five gaps are recorded with live detectors, and the evidence is proven by seven
  negative controls.
- **G2 (implementation)** — unchanged in capability. One drift defect (the forked contract-version
  source) was repaired.
- **G5 (CI)** — **not claimed in this file.** It is claimed only when the check-runs on the exact
  head are read and green; that is a separate measurement made after the push and recorded on the
  pull request.
- **G1, G3, G6, G7, G8, G9, G10** — unchanged and open. In particular:
  - **G9 (human acceptance) is open.** A suite asserting what the platform does is evidence, not
    acceptance. The owner has accepted nothing here.
  - **G6/G7** stay blocked on contract ratification and on the tenant mapping an adapter requires,
    both reserved to human authority.

---

## 8. Findings recorded but not repaired (out of scope for this pulse)

1. **The `main` register is seven pulses stale** (03b → 10). Repaired by #819 if it merges; this
   pulse adds its record in #819's target structure and a pointer block to `main`'s register.
2. **`rhema-farm-os` `main` has advanced** to `241ae03c` while the register still records
   `aa422a4b`. Farm #11 and #7 are unaffected.
3. **`#820` is stacked** on `#819`; its own record states the retarget step. This pulse did not
   deepen the stack.
4. **Branch protection is unreadable** (403). Required-check configuration remains unknown, not
   "none".
5. **No platform-level project, task, asset, approval or audit-read surface exists.** These are
   recorded as `ABSENT`/`PARTIAL` rows with detectors rather than as prose. Implementing any of them
   is a separate bounded move with its own authority question — an approval entity is an authority
   surface.

---

## 9. Next eligible bounded move

**Pulse 11.** The `SUSPENDED` installation state is already implemented on `#820`; do not duplicate
it. Two moves remain eligible and neither collides with the open queue:

- **A (preferred): a platform-level `Project` entity contract** — the universal entity the directive
  names that is closest to the existing substrate, and the gap that makes capability 6 `PARTIAL`
  rather than `PRESENT`. It must be additive, org-scoped and authorized by the same
  `active_workspace_role` primitive, with the same concealment property, and it must not force
  product domain data into a universal table.
- **B: an audit read surface**
  (`GET /api/platform/v1/organisation-workspaces/{id}/audit`), which turns capability 11 from
  `PARTIAL` to `PRESENT` and gives an operator provenance without database access. Read-only,
  admin-scoped, no new authority.

Whichever is taken, the pulse must not open a third competing PR on the register, and must not edit
`solspire/platform_workspace_router.py` in a region `#820` already touches without measuring the
composition first.

## 10. Authority required

- Merge decisions on all nine open pull requests — human only.
- Ratification or rejection of CONTRACT-01/02 (blocker 2).
- The non-human credential model (blocker 1) and the entitlement source (blocker 4).
- The Vercel Preview environment (blocker 3).
- Any deployment, production data access, or commissioning act (G9, G10).
