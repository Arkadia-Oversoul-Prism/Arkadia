# Pulse 71 — `main` was red on its own gate pins, and the recovery claim named a test that never existed

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 71
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — default-branch gate recovery
**Directive section J report:** section 8

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. The register on `main` says pulse 46; the open queue reaches
pulse 70. That gap is itself a recorded programme defect (§5), and it is why every claim below was
re-read from GitHub or re-measured on a checkout of the tree it describes.

| Claim inherited | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `3716ef77` | `gh api .../commits/main` | **confirmed** |
| Arkadia open drafts = 23 | `gh pr list --state open` | **stale** — **24** open (#863–#886) |
| Arkadia `main` CI green | `commits/3716ef77…/check-runs` (full 40-char SHA) | **true and misleading** — 18 success / 2 skipped, but the gates that are red did not run at this revision |
| Media OS `main` = `df3dd60d`, red | `commits/<sha>/check-runs` | **confirmed** — `Typecheck, lint, tests, build` + `validate` failure; repair **#20** unmerged |
| Farm OS `main` = `f8e10472`, red | same | **confirmed** — `validate` + `validate-and-test` failure; repair **#14** unmerged |
| Pulse 70 (#886) composes the queue green | PR body + `docs/programme/pulses/PULSE-70.md` on that branch | **confirmed as a claim**, unmerged, 22 heads |

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security / data integrity | No — no open security defect found this pulse. |
| 2 | Architectural dependencies | No — CONTRACT-01/02 ratification is owner authority. |
| 3 | **Broken pipelines** — `main` is red on two path-filtered gates plus the foundation acceptance gate, since `3f117dff` / `f02eda54` | **Yes.** All three nodes are test-side and mechanically determined. |
| 3 | Broken pipelines — Media OS and Farm OS `main` | **BLOCKED** — repairs #20 and #14 exist, are green on their own heads, and need a human merge. |
| 4–8 | Capabilities, integration, workflows, acceptance, docs | Blocked by rank 3 or by the queue-structure decision (#884/#885 owner question). |

Rank 3, Arkadia, was selected. The decisive fact is the same one pulse 68 recorded: **nobody knew**.
Both OpenAPI gates are path-filtered, `3716ef77` selected neither, and an absent run reads exactly
like a pass.

## 3. What was actually wrong (evidence in `evidence/pulse-71/`)

**D1 — a duplicated count literal, in two files, disagreeing with its own fixture.** `main` composes
**399** operations; the adjudicated fixture `tests/fixtures/openapi_auth_boundaries.json` holds
**399** entries and matches the live app exactly (0 added, 0 removed, 0 reclassified). Both gates
nevertheless asserted `392`. The fixture was right; the literals were stale. Pulse 43 (`3f117dff`)
regenerated the fixture 392 → 399 — seven `firebase_bearer` project operations plus four
**tightenings** (`/api/keys`, `/api/keys/pool`, `/api/provider-keys`, `/api/tts/keys` moved off
anonymous access) — and left both literals behind. No boundary was loosened, so the fixture is a
valid adjudication and the repair belongs in the tests.

**D2 — capability row 14 claimed evidence that never existed.** The row listed
`test_a_documented_recovery_procedure_is_executed`. `git log -S` over the file returns exactly one
commit (`f02eda54`, pulse 44), and `git grep` at that commit shows the name only as a **reference**;
no `def` for it has ever existed in any tree. The matrix's honesty guard caught it — the guard
worked, the claim was wrong. The detector pulse 44 described *does* exist
(`scripts/platform_recovery_drill.py`, `tests/test_platform_recovery_drill.py`, the runbook; 10
passed), so the row's evidence was **misnamed, not missing**: it had no executable home in the
module the matrix checks.

## 4. The bounded move

Three edits, one objective: **make `main`'s own gates judge reality instead of a restated copy of
it.** No assertion was weakened and no fixture was edited.

| File | Change |
| --- | --- |
| `tests/test_openapi_boundary_determinism.py` | inventory size derived from the fixture (`len(live) == len(pinned)`) instead of a literal; docstring states the 392 → 399 step and why the literal is gone |
| `tests/test_openapi_security_production_contract.py` | same derivation against the single adjudicated inventory, imported as `ADJUDICATED_INVENTORY` |
| `tests/test_arkadia_one_foundation_acceptance.py` | added `test_a_documented_recovery_procedure_is_executed`, which executes the drill and asserts `PASS` plus `declared == executed` |

The set-equality and drift assertions in both OpenAPI gates are untouched. They were always the
stronger pin — `set(live) == set(pinned)` plus a per-operation boundary comparison already implies
equal length — so the literal added nothing but a second thing to forget.

## 5. The register cannot receive a pulse (recorded, not repaired)

`main`'s register stops at pulse 46. Records 47–70 exist **only** on unmerged branches
(`prog/pulse-70-…` #886 carries the newest copy). Directive §B asks for durable programme memory in
the canonical repository; a register updated on a branch that never merges is volatile memory with
extra steps. This pulse therefore writes `PULSE-71.md` and a register section that cannot collide
with the queue's §13–§32 — and states the defect here rather than opening a competing copy.

## 6. Negative controls

Four, each restored byte-identically and hash-verified (`evidence/pulse-71/`):

1. stale literal restored in the boundary-determinism gate → that node reddens;
2. stale literal restored in the production-contract gate → that node reddens;
3. the new recovery assertion deleted → `test_no_row_claims_progress_without_an_executable_assertion`
   reddens, proving the row's evidence binding is live rather than decorative;
4. a **failing procedure planted** in the drill's `PROCEDURES` → the recovery assertion reddens with
   `PASS` vs `FAIL`, proving it detects a broken drill and not merely a missing name.

Control 4 is the one that matters: control 3 alone would have proved only that the matrix notices a
deleted name.

## 7. Measured results

```
three gate suites       77 passed            (was 3 failed, 73 passed)
tests/architecture      11 passed
python -m py_compile api/main.py            compiles
CP10 mutation boundary  PASS (exit 0)
```

Full suite, same command and dependency set, one pass each tree:

| Tree | Result | Failing/error nodes |
| --- | --- | --- |
| `main` `3716ef77` | 14 failed, **6450** passed, 34 skipped, 1 error | **15**, `sha256 eca4bf9f…` |
| this branch | 11 failed, **6455** passed, 33 skipped, 1 error | **12**, `sha256 ecabb0fd…` |

```
only on main (3, all repaired)   only on branch (0)
```

Zero regressions by node identity. The `+5 passed` is the 3 repaired nodes + 1 new assertion, with
the residual `+1` being 34 → 33 skipped variance between two runs at different instants — the same
residual the register records for pulse 44, and it is **not** claimed as a repair.

**Corroboration, not a replacement.** The branch's 12-node set hashes to
`ecabb0fd2952b81a6ccc60bb96fcbd60fa0bcd713a4adb2d111de36273170c8d` — byte-identical to the
fingerprint pulse 70 recorded for its 22-head composed tree. A three-file branch off `main` reaches
the same failing-node set as that composition, independently. Both measurements are cross-checked;
neither is superseded.

The remaining 12 nodes are pre-existing and were not touched. Classified, not assumed:

* **10** in `tests/test_mission_lifecycle_adapter_contract.py` — **environment-only**: the fixture
  asserts `web/arkadia_console/node_modules/typescript/lib/typescript.js` exists, and `node_modules`
  is not installed in this sandbox. Not a tree defect.
* **1** `tests/test_autonomy.py` — the **CE-01** `weaver.autonomy` module-vs-package collision,
  reserved to the sovereign.
* **1** `tests/test_ais_w2_living_gate_grove_handoff.py::test_no_firebase_persistence_in_gate` —
  genuine pre-existing tree debt, unowned, not repaired here.

## 8. Directive section J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme
**PULSE:** 71
**SANDBOX:** fresh session; three repositories re-read from GitHub at pulse start
**DELIVERABLE:** Arkadia One (Deliverable 1)
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `3716ef77bebfd3b60b75a3745cc0af6b1e96f634`
**FINAL SHA:** this branch's head (recorded on the PR; a branch cannot contain its own hash)
**BOUNDED MOVE:** restore the three red nodes on `main` by deriving the operation inventory from its
single adjudicated fixture and by binding capability row 14 to an executed recovery assertion
**IMPLEMENTATION:** three test files; no product code, no fixture, no workflow touched
**TESTS:** 77 passed on the three gate suites; 11 passed architecture; full suite 11F/6455P/1E with
a 12-node set that is a strict subset of `main`'s 15
**CI:** **15/15 `success`** on head `f3a8ecd6` — read, not inferred. Includes `security-metadata`
and `router-composition`, the two gates that were red on `main`, now green on the exact submitted
commit. Detail in §10.
**PR:** [#887](https://github.com/Arkadia-Oversoul-Prism/Arkadia/pull/887), draft, `MERGEABLE` /
`CLEAN`, 0 reviews. Merge is human-only.
**EVIDENCE:** `docs/programme/evidence/pulse-71/` · this record
**GATES CLOSED:** none at programme level. Two default-branch gates and the foundation acceptance
gate are repaired **in source**; they are not green in CI until this branch merges.
**GATES OPEN:** G1–G10 as recorded in register §12. G5 is **met** for this branch (15/15 on
`f3a8ecd6`); G6's deployed leg, G7, G8, G9 and G10 are untouched.
**BLOCKERS:** CONTRACT-01/02 ratification (owner); Media #20 and Farm #14 need human merges; the
#884/#885 queue-structure decision (owner); the register cannot receive a pulse while 24 drafts are
open.
**NEXT PULSE:** repair `test_no_firebase_persistence_in_gate`, the one genuine unowned tree-debt node
on `main` — it is the only remaining failure that is neither environmental nor sovereign-reserved.
**AUTHORITY REQUIRED:** every merge; ratification; the queue-structure decision; any deployment or
commissioning act.
**STATUS:** COMPLETE (the bounded move landed on a branch, tested, with four controls). Not merged,
not deployed, not accepted.

## 9. What this does not claim

- **No merge was executed.** 24 Arkadia drafts remain; every one is a human decision.
- **`main` is still red** until something merges. A green branch is not a repaired pipeline.
- **Both product `main`s are still broken.** #20 and #14 are unmerged; nothing here touches them.
- **No gate was closed.** Repairing a pin is not delivering a capability.
- **No deployment, no production data, no credential change, no acceptance.**

## 10. CI read at this head

Read at `f3a8ecd67b5acfb9fe9c039bf55313046d4ae9b8` (full 40-char SHA — an abbreviated SHA
silently returns zero runs and reads as "no runs"), not inferred: **15 `success`, 0 failure, 0
pending.**

```
success  test                              success  posture-currency
success  stellar-contract                  success  identity-governance
success  security-metadata                 success  bundle-beta-evidence
success  router-composition                success  boot-syntax
success  root-doc-deployment-host          success  beta-beta-02-hausa
success  provider-forensics                success  beta-beta-01-english
success  console-contract                  success  Full-history secret scan
success  native-arkadia-golden-workflow
```

**`security-metadata` and `router-composition` are the two gates that were red on `main`.** They now
pass on the exact submitted commit, so the repair is proven at the CI boundary rather than only
locally.

**The one failure seen in this pulse was the external provider, and that was verified rather than
assumed.** On the first read `native-arkadia-golden-workflow` was `failure`. The failing node was
`tests/test_natlas_developer_lab.py::test_native_natlas_route_live_external_gradio`, and the terminal
error was:

```
ModelUnavailable: N-ATLaS Gradio runtime error: provider emitted error event with null/empty data
  (event_id=ae7f4be84d03432e96fc58a4c6d25720, raw_data='null', events=['error'])
1 failed, 10 deselected in 1.16s
```

That is the live external Gradio runtime returning `null`, in a test whose own name says
`live_external_gradio`, and it has no relationship to the three test files this branch edits. It was
**not** classified from precedent: the failed job was re-run (`gh run rerun 52894165716 --failed`)
and **passed**, so the check is intermittent and provider-bound — `NOT ATTRIBUTABLE` to this tree.
This is the same classification the register has carried since pulse 05, now re-measured on this
head instead of inherited.

G5 therefore reads **`success` on all 15 checks** for this branch. That is a statement about
`f3a8ecd6`, not about `main`: **`main` stays red until this branch is merged**, and a merge is a
human act.
