# Pulse 29 — the queue could not land, and `main` carried seven broken guards because of it

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 29
**Sandbox:** fresh session; no state inherited, all three canonical repositories re-read from GitHub
before any work
**Deliverable:** Arkadia One (foundation integrity) + programme queue
**Directive section J report:** section 12 below

This record is append-only and is committed on the composition branch, which is the branch that owns
the whole open queue. Unlike pulses 15–16 this pulse *can* update the register in the same commit,
because every PR that contended for it is inside this branch (section 11).

---

## 1. Re-verification of pulse 28, before any work

| Claim inherited from the queue | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `bbf6e67a` | `git fetch` + `git rev-parse origin/main` | **confirmed** `bbf6e67a480377734d691d0b437d393d975c590b` |
| Nothing merged since pulse 03b | `gh pr list --state merged` | **contradicted** — #813, #816–#823, #824–#827 are merged; the last is #827 = `bbf6e67a`. The register's "Last updated: pulse 03b" prose is stale; §0.0 already records the merge |
| Arkadia has 12 open PRs | `gh api .../pulls?state=open` | **confirmed** — #828–#839, **all 12 drafts**, none merged |
| Media OS has 5 open drafts | same | **stale** — **7** open (#12–#18); #17 and #18 were opened after the register's §0.0 was written |
| Farm OS has 2 open drafts | same | **stale** — **4** open (#7, #11, #12, #13) |

The register's §0.0 header says "measured by pulse 17" and its per-repository counts were true when
written. They are now wrong in the direction that matters least (it under-counts the queue). §0.0a
records the correction rather than rewriting §0.0.

**A merged list is not a merged queue.** Eleven Arkadia PRs merged in one human burst on 2026-12-27.
Twelve drafts then accumulated on top of that burst across pulses 17–28, and none of them has landed.
The programme is not short of work; it is short of landings.

---

## 2. Move selection

Directive §F ranking, applied to blockers as measured.

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Non-human caller identity, entitlement source, rate-limit policy unratified | **No** — owner decision |
| 2 | CONTRACT-01/02 unratified; **the programme's foundation exists only on unmerged branches** | **Partly** — the ratification is human; the *composition* is technical |
| 3 | Broken verification pipelines | Yes, and mostly already repaired inside the queue |
| 4 | Universal entity projections (project / task / approval) | Yes, but needs a design decision |
| 5 | Product acceptance suites tied to the domain lists | Yes |
| 6 | Adapter runbook, platform recovery procedure | Yes |

Rank 2 was selected, and **not** by opening another feature lane. Reading rank 2 literally — "the
foundation exists only on branches" — the highest-value eligible action is not a thirteenth
implementation PR. It is to determine whether the twelve existing drafts compose into one exact head
that a human can actually merge.

Two things made that the right move rather than a tidy-up:

1. There is a **measured textual conflict** inside the queue (section 3.2). Merging the queue in the
   wrong order currently fails, and the failure is in a *gate* file, so the merge conflict is also a
   verification-selection hazard.
2. Seven of `main`'s failing/error nodes are **guards that are green in the queue and red on `main`**
   (section 3.1). Those guards are already written, already reviewed, and already not landed. Fixing
   them again from `main` would be duplicate work and is exactly what directive §H forbids.

Composition is not a duplicate: it authors one conflict resolution and changes no design. It is the
move that converts twelve human merges into one.

---

## 3. The defect, measured

### 3.1 `main` carries seven guards that are red, and the repairs are already written

Full suite, same sandbox, same dependency set, both trees, `-rEf --continue-on-collection-errors`:

| Tree | Result |
| --- | --- |
| `main` `bbf6e67a` (pristine worktree) | **18 failed / 6079 passed / 32 skipped / 2 xfailed / 1 error** in 410.14 s |
| composed head (section 4) | **11 failed / 6252 passed / 32 skipped / 2 xfailed / 1 error** in 418.25 s |

Sorted failing/error node sets:

| Tree | Nodes | sha256 |
| --- | --- | --- |
| `main` `bbf6e67a` | **19** | `211296302d77305d6e27098c2fd181ea6ecf479e419ea427219c19abee6e9a95` |
| composed | **12** | `ecabb0fd2952b81a6ccc60bb96fcbd60fa0bcd713a4adb2d111de36273170c8d` |

`comm -13` (nodes only on the composed tree) is **empty**: zero new failures. `comm -23` (nodes only on
`main`) is the seven below, each attributed to the unmerged PR that already repairs it.

| Node red on `main` | Repaired by |
| --- | --- |
| `tests/test_platform_idempotency.py::test_same_key_different_digest_is_a_conflict` | **#830** |
| `tests/test_platform_idempotency.py::test_in_progress_claim_is_rejected_then_retryable` | **#830** |
| `tests/test_platform_idempotency.py::test_key_without_resolvable_subject_is_rejected` | **#830** |
| `tests/test_arkadia_one_foundation_acceptance.py::test_a_foreign_organisation_is_indistinguishable_from_an_absent_one` | **#830** |
| `tests/test_durable_substrate.py::test_leading_comments_are_preserved_for_postgres_ddl` | **#833** |
| `tests/test_github_webhook_surface_inventory.py::test_live_webhook_surface_matches_the_recorded_inventory` | **#834** |
| `tests/test_canonical_browser_report.py::test_the_workflow_does_not_decide_the_verdict_itself` | **#835** |

The three idempotency nodes are worth naming precisely, because the *implementation* is correct and the
assertion was not. CONTRACT-02 §6 fixes one failure shape:

```json
{"error": {"code": "...", "message": "...", "request_id": "..."}}
```

The tests asserted `response.json()["detail"]["code"]` — FastAPI's raw `HTTPException` wrapper. The
platform serialises into the §6 envelope, so `["detail"]` raises `KeyError` **before any refusal code is
checked**. A node that raises `KeyError` is not evidence that the property holds or fails; it is
evidence that the property is not being tested at all. #830's repair reads the refusal code through a
helper that asserts the envelope, a present `request_id`, and that it matches `X-Request-Id`.

### 3.2 Two drafts add a guard to the same hand-maintained list

Merging the twelve in programme order stops at **#838**:

```
CONFLICT (content): Merge conflict in .github/workflows/solspire-route-composition.yml
```

Both #830 (pulse 19) and #838 (pulse 27) add a guard to the `paths` filters of the same gate — #830
adds `tests/test_arkadia_one_foundation_acceptance.py` + its wiring guard, #838 adds
`tests/test_platform_workspace_payload_contract.py`. The conflict reproduces in **both** filters
(`pull_request.paths` and `push.paths`). Their *steps* merged cleanly; only the lists collided.

This is the same defect class the programme has now recorded three times (console-contract domain,
economic-seam domain, and the `test_baseline_fingerprint` wiring): a gate names its guards explicitly in
several places, so adding a guard is a multi-site edit that two branches can make independently.

---

## 4. The repair

Branch `prog/pulse-29-queue-composition-01`, based on `main` `bbf6e67a`. The twelve open heads are
merged in programme order; the only hand-authored change is the conflict resolution.

| Change | Detail |
| --- | --- |
| `prog/pulse-17…` → `prog/pulse-28…` | 12 merges onto `bbf6e67a`; #829 fast-forwards on #828's branch, as stacked |
| `.github/workflows/solspire-route-composition.yml` | **1 file, conflict resolution only.** Both guard sets kept in both filters. Neither PR's intent was dropped and no guard was removed |

Resolution, in both filters:

```yaml
      - "tests/test_platform_workspace_router.py"
      - "tests/test_platform_workspace_payload_contract.py"   # #838 (pulse 27)
      # … foundation comment retained verbatim from #830 …
      - "tests/test_arkadia_one_foundation_acceptance.py"     # #830 (pulse 19)
      - "tests/test_arkadia_one_foundation_ci_wiring.py"      # #830 (pulse 19)
```

**No product code, no contract and no test assertion was authored by this pulse.** The composition is a
carrier: it lands other pulses' reviewed work in one exact head. What this pulse contributes is the
conflict resolution, the measurement that the composition is strictly better than `main`, and this
record.

---

## 5. Verification

Run in `/tmp/compose` with `env -u DATABASE_URL -u TEST_DATABASE_URL` (the sandbox injects an unrelated
`DATABASE_URL`; the store would otherwise target it), `PYTHONPATH=<tree>:<tree>/archive/legacy_python`.

| Command | Result |
| --- | --- |
| `pytest tests/test_solspire_route_composition_ci_wiring.py tests/test_arkadia_one_foundation_ci_wiring.py` | **38 passed** — both wiring guards accept the composed filters |
| platform persistence set (the 7 files `solspire-postgres-persistence.yml` runs) | **60 passed, 2 skipped** (main: **3 failed, 59 passed**; the 2 skips are the PostgreSQL-parity nodes, which skip without a database) |
| `pytest tests/architecture` | **11 passed** |
| `git diff --name-only bbf6e67a..HEAD \| python scripts/cp10_mutation_boundary_policy.py --judge` | **PASS** |
| `python -m py_compile api/main.py` | clean |
| full suite, both trees | table in §3.1 — 19 → 12 nodes, zero new |

`api/main.py` measures **2600** lines on the composed tree, which is exactly the documented budget.
Nothing in this pulse adds to it, but the next Arkadia One slice that needs a route cannot go there;
it must use a composed router, as `api/lab_routes.py` and `api/nodes.py` already do.

**The twelve nodes that remain red on both trees**, so no one reads the composed number as green:

| Nodes | Cause | Attributable to this branch? |
| --- | --- | --- |
| 10 × `tests/test_mission_lifecycle_adapter_contract.py` | **environment** — the suite requires `web/arkadia_console/node_modules/typescript`, which is absent in this sandbox (`AssertionError: the repository TypeScript compiler is missing`) | No — identical on `main`; not installed here |
| 1 × `tests/test_autonomy.py` | the sovereign-reserved CE-01 `weaver.autonomy` module-vs-package collision | No — pre-existing, reserved |
| 1 × `test_ais_w2_living_gate_grove_handoff.py::test_no_firebase_persistence_in_gate` | the F-01 persistence proxy awaiting a sovereign decision (recorded by #830, which deliberately left it alone) | No — pre-existing, reserved |

---

## 6. A measurement I got wrong first, and the control that corrected it

Recorded because it is the kind of error that would have produced a confident and completely false
security finding.

While probing the conflict path by hand I sent two requests with the same `Idempotency-Key` and
different bodies, and the second returned **201 with a second workspace created**. That reads as an
idempotency **fail-open** on a data-integrity guarantee — rank 1 under directive §F. It is not.

The probe installed `app.dependency_overrides[require_auth] = lambda: {"uid": "idem-" + str(uuid.uuid4())}`,
so **every request was a different subject**. The store's unique scope is
`(subject_ref, operation, idem_key)`; a new subject is a new scope, so `begin()` correctly returned
`new` twice. The trace made it visible:

```
BEGIN idem-830 | POST /api/platform/v1/organisation-workspaces | k1 | digest 62f07bea26d5 -> new
BEGIN idem-a9e | POST /api/platform/v1/organisation-workspaces | k1 | digest d6016cfc64ab -> new
```

The discriminating control is the subject, and it was the one thing I had accidentally varied. With a
fixed identity (as the real fixture provides) the store returns `conflict_digest`, and the composed tree
exercises it: `tests/test_platform_idempotency.py` **passes** all 12 nodes.

**The lesson is specific and reusable:** when a probe contradicts a test that passes in CI, suspect the
probe's fixtures before writing a defect report. In this case a hand-rolled `dependency_overrides`
lambda silently re-randomised the security principal that the property under test depends on.

---

## 7. Effect on the queue, stated precisely

- The composed head is a **candidate**, not a delivery. Nothing is `DELIVERED`; no merge occurred.
- `#828` and `#829` both edit `docs/programme/ARK-ECOSYSTEM-001-REGISTER.md` and are stacked, so they
  carry their updates unchanged; this pulse appends §0.0a to the same file, which is conflict-free
  because those two PRs are ancestors of this branch.
- **The eleven Arkadia implementation PRs are superseded by this head once it lands**
  (#830–#839 and #828/#829). They are not withdrawn by this pulse — only a human can close them, and
  closing them before this lands would delete the only copies of the work.
- The Media OS and Farm OS queues are **untouched** by this pulse. They remain 7 and 4 drafts, and
  their own composition problem is a separate bounded move (§10).

---

## 8. Gates

| Gate | Movement |
| --- | --- |
| G1 Architecture | none — no design changed |
| G2 Implementation | none authored; the composition carries others' implementations |
| G3 Security | **advanced**: the compiled tree repairs the tenant-concealment assertion and the three idempotency refusal-code assertions (#830), plus the browser-verdict authority guard (#835). No security defect was introduced; the false fail-open in §6 was a probe artifact and is recorded as such |
| G4 Testing | **advanced**: `main`'s failing/error node set improves 19 → 12 with zero additions, measured on both trees in this sandbox |
| G5 CI | **pending** — the composed head is measured after push (section 12). Two of the queue's red checks are provider-driven (`beta-*`, `native-arkadia-golden-workflow`) and one was the `persistence-contract` defect repaired in §3.1 |
| G6 Integration | none — unchanged, `BLOCKED` on contract ratification |
| G7 Operational acceptance | none |
| G8 Documentation | none |
| G9 Human acceptance | **OPEN** |
| G10 Commissioning | **OPEN** |

---

## 9. Blockers, re-ranked

1. **GOVERNANCE (human).** CONTRACT-01/02 remain unratified. Every acceptance claim for Deliverables 1–3
   is gated on this. Unchanged by 16 pulses.
2. **ARCHITECTURAL (human merge) — reduced to one decision.** The foundation now exists as **one exact
   head** instead of twelve. This pulse converts the programme's dominant cost from a twelve-way merge
   ordering problem into a single review of one composed tree.
3. **PIPELINE — `main` verification, partly closed by the queue.** Seven of `main`'s nineteen red nodes
   are repaired inside the queue and land with it. The remaining twelve are environment, CE-01, and
   F-01 — none of them this programme's to repair.
4. **ENVIRONMENT (human).** Media OS Vercel Preview has no `DATABASE_URL`; every Media OS PR shows a red
   `Vercel` check for that reason. Needs project settings access.
5. **SECURITY (human).** Non-human caller identity is unselected (CONTRACT-02 §4.2); the entitlement
   source is unselected (§13 item 3); per-operation rate-limit policy is unratified.
6. **MISSING UNIVERSAL CAPABILITY.** Platform-owned project / task / approval projection. Needs a design
   decision, and `api/main.py` is at its 2600-line budget, so it must be a composed router.
7. **MISSING ACCEPTANCE SUITES.** Both products now have directive-shaped acceptance suites in their own
   repositories (#12 Farm OS, and Media OS's domain tests), but neither is merged, and no product-side
   negative test proves cross-tenant isolation across products.
8. **DOCUMENTATION / OPERATIONS.** No adapter runbook, no platform recovery procedure, no platform
   data-retention statement.

---

## 10. Next eligible bounded move

**Compose the Media OS queue (7 drafts) and the Farm OS queue (4 drafts) the same way, one repository
per pulse.** Both products now have the same shape this pulse found in Arkadia: a chain of drafts, at
least one stacked pair (`feat/arkadia-readonly-integration-adapter` → #15), and a CI gate that only
recently stopped filtering by base branch (#16). Composing them is rank 2 again — it converts each
product's queue into one landable head — and it authors no product behaviour, which keeps it inside one
bounded move.

It must be done **after** this head lands, not concurrently: composing a product queue onto a platform
whose composed head is still unmerged would produce integration evidence tied to a branch, which is the
condition §7 of the previous pulses spent effort removing.

**Not eligible:** a thirteenth Arkadia implementation PR. The queue is the deliverable now.

---

## 11. Why this pulse edits the register, unlike pulses 15–16

Pulses 15 and 16 declined to touch `ARK-ECOSYSTEM-001-REGISTER.md` because eight to eleven open drafts
were rewriting it and a ninth editor would have worsened the next composition. That reasoning does not
hold here: **every PR that contended for the register is an ancestor of this branch.** Its copy is the
pulse-18 one, and appending §0.0a cannot conflict with anything still open.

The edit is an append that corrects the per-repository queue counts in §0.0 (0 / 5 / 2 → 12 / 7 / 4) and
adds the composed-head verdict. §0.0's text is not rewritten: a register that silently rewrites an
earlier pulse's measurement destroys provenance.

---

## 12. Directive section J report

```
PROGRAMME: Arkadia Ecosystem Integration Programme
PULSE:     29
SANDBOX:   fresh session; three canonical repositories re-read from GitHub before any work
DELIVERABLE: Arkadia One (foundation integrity) + programme queue
REPOSITORY: Arkadia-Oversoul-Prism/Arkadia
BASE SHA:  bbf6e67a480377734d691d0b437d393d975c590b
FINAL SHA: <the commit carrying this record, on prog/pulse-29-queue-composition-01>
BOUNDED MOVE: determine whether the twelve open Arkadia drafts compose into one exact head, and
              repair the composition so a human has one merge instead of twelve
IMPLEMENTATION: 12 merges onto bbf6e67a; one conflict resolved in
              .github/workflows/solspire-route-composition.yml keeping both #830's and #838's
              guard sets in both event filters. No product code, contract or assertion authored.
              Register §0.0a appended.
TESTS:        full suite, both trees, same sandbox:
                main bbf6e67a -> 18 failed / 6079 passed / 32 skipped / 2 xfailed / 1 error
                composed      -> 11 failed / 6252 passed / 32 skipped / 2 xfailed / 1 error
              failing/error node set 19 (211296302d…) -> 12 (ecabb0fd29…); comm -13 empty
              platform persistence set: main 3 failed/59 passed -> composed 60 passed/2 skipped
              wiring guards 38 passed; architecture 11 passed; CP10 PASS; py_compile clean
CI:        measured on the pushed head; see the PR check-runs. No gate is claimed green here.
PR:        prog/pulse-29-queue-composition-01 -> main (draft). Supersedes #828–#839 once it lands.
EVIDENCE:  this file; §0.0a of the register; the two full-suite logs and node-set hashes in §3.1
GATES CLOSED: none
GATES OPEN:   G1–G10 all open; G3, G4, G5 advanced, not closed
BLOCKERS:     contract ratification (human); one composed-head merge decision (human); Vercel Preview
              environment (human); non-human credential, entitlement source, rate-limit policy
              (human); universal project/task/approval projection (design, and api/main.py is at its
              2600-line budget); product cross-tenant isolation tests; adapter runbook and platform
              recovery procedure
NEXT PULSE:   compose the Media OS queue (7 drafts) into one exact head, after this head lands
AUTHORITY REQUIRED: merge of this composed head; closing #828–#839 as superseded once it lands;
              CONTRACT-01/02 ratification and the CONTRACT-02 §15 approvals; the entitlement-source
              and unattended-credential decisions; Vercel Preview configuration; every deployment,
              production data access and commissioning act
STATUS:       COMPLETE for the bounded move. The programme is not complete, and nothing is
              DELIVERED, ACCEPTED or COMMISSIONED.
```
