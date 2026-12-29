# PULSE-44 — the gap audit abstained on `main`, and recovery had no detector

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Deliverable:** Arkadia One (Deliverable 1) — capability honesty and operational readiness (G8)
**Date:** 2026-12-29
**Base revision:** `Arkadia-Oversoul-Prism/Arkadia` `main`
`accd44b8a0afc6b77dcfea59171c41251bb1ce29` (re-read with `git fetch` + `git rev-parse
origin/main` at pulse start)
**Branch:** `prog/pulse-44-recovery-procedure-executed-01`
**Authority:** none exercised. No merge, no deployment, no production mutation, no credential
change, no acceptance.

---

## 0. Pulse-start re-verification

Every inherited claim was re-measured from GitHub before any work.

| Claim inherited from pulse 43 | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `accd44b8` | `git fetch`, `git rev-parse origin/main`, `git ls-remote` | **confirmed** — unchanged |
| Arkadia holds 8 open drafts (#851–#858) | `gh pr list --state open` | **advanced** — **9** (#851–#859); #859 is pulse 43's own composition PR |
| `main` is green except one `cancelled` check | `commits/accd44b8…/check-runs` (full 40-char SHA) | **confirmed** — 14 `success`, 2 `skipped`, 1 **`cancelled`** (`production-read-only-probe`) |
| Media OS `main` = `df3dd60d`, 1 draft (#20) | `git ls-remote`, `gh pr list` | **confirmed** |
| Farm OS `main` = `f8e10472`, 1 draft (#14) | same | **confirmed** |
| Pulse 43's next move: "the adapter runbook and platform recovery procedure (G8)" | re-read from its record | **taken**, and sharpened — see §1 |

Nothing in pulse 43's record was contradicted.

## 1. Move selection

Directive §F ranking applied to the measured blockers:

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Credential write (F-1) / read (F-1b) authorization | **No** — implemented and green on #852/#856; duplicating them is forbidden |
| 2 | Dependency/composition integrity of the open queue | **No** — measured on #859 last pulse; nothing new to compose |
| 3 | `main`'s `production-read-only-probe` check `cancelled` | **No** — repaired on #858, awaiting human merge |
| 3 | Both product `main`s red | **No** — repairs green and unmerged on `church-media-os` #20 and `rhema-farm-os` #14; not this pulse's lane |
| 4 | Eight of ten universal entities have no contract | Needs contract ratification (human) |
| 5 | Integration contracts — the **deployed** leg | Blocked on deployment authority |
| 6 | Product acceptance suites tied to the domain lists | Larger than one pulse |
| 7 | Adapter runbook / platform recovery procedure (G8) | **Yes — taken** |

Pulse 43 handed forward rank 7. It was taken, but the move was **sharpened by measurement** rather
than executed as written: the runbook alone would be a document, and this repository has paid
repeatedly for documents that no gate executes. §2 states the two defects that made the runbook
have to be *executable*.

## 2. The bounded move

**Make recovery observable, and stop the capability matrix's gap audit from abstaining.**

### 2.1 Defect A — the audit abstains, so one stale gap hides six real ones

`tests/test_arkadia_one_foundation_acceptance.py` carries the fifteen required capabilities and a
gap detector per non-`PRESENT` row. Its audit collected *every* closed gap and then called
`pytest.skip` for the **whole** test:

```python
closed = [row.required for row in gap_rows if row.gap_detector() is False]
if closed:
    pytest.skip("gap closed on this tree; promote to PRESENT with evidence: " + "; ".join(closed))
overstated = [row.required for row in gap_rows if row.gap_detector() is not True]
assert overstated == [], ...
```

On `main` that is not hypothetical — it is the live state:

```text
SKIPPED [1] tests/test_arkadia_one_foundation_acceptance.py:469: gap closed on this tree;
promote to PRESENT with evidence: Error handling, observability and recovery
51 passed, 1 skipped
```

The `overstated` assertion therefore has **not run for any row** since the CONTRACT-02 §6 error
envelope landed in `solspire/platform_contract.py`. The capability row still claimed the envelope
was "specified and unimplemented on this tree" while the test helper in the same file asserts the
envelope shape strictly and treats the legacy body as a failure. A stale claim in one row disabled
the honesty check on the other six.

### 2.2 Defect B — "recovery" had no evidence, no gap and no detector

The capability is named **"Error handling, observability and recovery"**. Its evidence named two
tests — typed failure codes and request correlation. Its gap named only the error envelope. The
recovery third of the capability was unmeasured in both directions: nothing observed it working, and
nothing recorded that it was missing. A row may not claim `PARTIAL` without stating what is
missing (the matrix's own invariant), and it did.

### 2.3 The repair

1. **Per-row, fail-closed audit.** `test_declared_gaps_are_still_real` is parametrized over the
   gap rows, so each is judged independently and a closed gap fails *that* row with a promotion
   instruction. The composition concern that motivated the old skip does not apply: a branch that
   closes a gap also promotes its row to `PRESENT`, which removes it from the parametrization. The
   failure fires only for a gap closed *without* promotion — the defect itself.
2. **The stale gap is promoted, and the recovery gap is stated.** Capability 14 keeps `PARTIAL`
   with evidence covering all three of its words (typed failure, correlation, and a new executable
   recovery assertion), and a gap that is true today: there is no platform-native restore for a
   `SUSPENDED` membership, and no unattended caller can recover a session because no machine
   identity exists. Its detector reads the live route table
   (`_no_platform_route("/members/{membership_id}/restore")`), so it flips the day a restore
   operation is published.
3. **The retired detector is removed, not left dead.** `_error_envelope_is_absent` observed a gap
   that no longer exists; the envelope is now covered as *evidence* by the existing tests, so the
   detector and its entry in `TREE_READING_HELPERS` are deleted rather than kept as decoration.
4. **The runbook is executed.** `docs/operations/PLATFORM-ADAPTER-RUNBOOK.md` documents seven
   recovery procedures (`R-1`…`R-7`), and `scripts/platform_recovery_drill.py` **runs** each one
   against the real `/api/platform/v1` router over a disposable store, reporting
   `PASS`/`FAIL`/`BLOCKED` per procedure with exit `0`/`1`/`2`.
5. **Both sides are bound.** `tests/test_platform_recovery_drill.py` fails when the runbook names a
   path the service does not publish, when a documented procedure is not executed, when an executed
   procedure is not documented, or when the drill does not pass.

No product code changed. `api/main.py` is untouched.

## 3. The seven procedures, as measured

Each was probed against the real router **before** the runbook was written, so the document records
observed behaviour rather than intended behaviour.

| ID | Failure mode | Documented recovery | Verdict |
| --- | --- | --- | --- |
| R-1 | Workspace suspended by mistake | owner `restore`; owner membership stays `ACTIVE` while suspended | PASS |
| R-2 | Installation taken out of service | suspended installation stays discoverable as `SUSPENDED`; `resume` returns the same row | PASS |
| R-3 | Installation revoked | revocation is terminal; recovery is a **new** installation row | PASS |
| R-4 | Mutation retried after a timeout | replay with the same `Idempotency-Key`; `X-Idempotency-Replay: true`, nothing written twice | PASS |
| R-5 | Mutation rejected, then corrected | a failed attempt releases its key, so the corrected retry is accepted | PASS |
| R-6 | Write refused because the version moved | `409 WORKSPACE_CONFLICT` with a `request_id`; re-read `version`, then retry | PASS |
| R-7 | Member suspended by mistake | **no restore operation exists**; recovery is re-invitation, yielding a **new** membership | PASS |

```text
$ python scripts/platform_recovery_drill.py
platform recovery drill — PASS
  PASS     R-1  Workspace suspended by mistake
  PASS     R-2  Product integration taken out of service
  PASS     R-3  Product integration revoked
  PASS     R-4  Mutation retried after a timeout
  PASS     R-5  Mutation rejected, then corrected
  PASS     R-6  Write refused because the version moved
  PASS     R-7  Member suspended by mistake
```

R-6 and R-7 are the two procedures whose *documented* content was not obvious and would have been
wrong if guessed:

* R-6: retrying the **same** stale `If-Match` keeps failing (`409` again). The drill asserts that
  second conflict explicitly, so "retry blindly" cannot be mistaken for a recovery.
* R-7: the drill asserts the **absence** of a membership restore (`404`) rather than assuming one,
  so the runbook's central claim about this failure mode cannot silently rot.

## 4. Observed results

| Measurement | Tree | Result |
| --- | --- | --- |
| Foundation acceptance suite | `main` `accd44b8` | **51 passed, 1 skipped** — the audit abstains (§2.1) |
| Foundation acceptance suite | this branch | **59 passed, 0 skipped** |
| New binding suite | this branch | **10 passed** |
| Recovery drill | this branch | **7/7 PASS**, exit `0` |
| `python -m py_compile` on both touched Python files | this branch | OK |
| CP10 boundary judge over the touched paths | this branch | `PASS` |

**The `+7` in the foundation suite is fully attributed.** `52` nodes on `main` (51 passed + 1
skipped) become `59`: the single all-or-nothing audit node becomes **7** per-row nodes (`+6`) and
`test_a_documented_recovery_procedure_is_executed` adds **1**. Nothing is unattributed.

## 5. Negative and positive controls

| Control | What was done | Outcome |
| --- | --- | --- |
| NC-1 (per-row isolation) | the error row's detector replaced with one that observes a *closed* gap, on this branch | **1 failed, 58 passed** — exactly `test_declared_gaps_are_still_real[Error handling, observability and recovery]`; the other six gap rows still pass |
| NC-1′ (the old shape abstains) | the **same** planted defect applied to `main`'s file in a detached worktree | **51 passed, 1 skipped** — the pre-repair shape *abstains* instead of reporting the defect |
| NC-1 restore | file restored from the pre-edit copy | byte-identical (`sha256 63fcb73e…`), **59 passed** |
| NC-2 (the drill can fail) | `R-3` mutated to assert that re-installation resurrects the old row | `FAIL R-3`, exit **1** |
| NC-2 restore | drill restored | byte-identical (`sha256 bf3f1340…`), **7/7 PASS**, exit **0** |
| NC-3 (the runbook is bound) | the `restore` route in the runbook renamed to `reinstate` | **1 failed, 9 passed** — exactly `test_the_runbook_names_only_published_routes` |
| NC-3 restore | runbook restored | byte-identical (`sha256 4b0b372a…`), both suites **69 passed** |
| PC-1 (parameter names are not contract) | `{id}` and `{workspace_id}` both resolve to the same published route | passes |
| PC-2 (a prefix strip cannot manufacture a match) | `/api/platform/v1/solspire/projects` is not a route, normalised or not | passes |

NC-1′ is the control that matters most: it proves the repair changes the *verdict*, not merely the
wording. The same defect that produced a silent `skip` now produces a named failure.

## 6. Tests

| Command | Result |
| --- | --- |
| `pytest tests/test_arkadia_one_foundation_acceptance.py -q -rEf` | **59 passed** (was 51 passed / 1 skipped at `accd44b8`) |
| `pytest tests/test_platform_recovery_drill.py -q -rEf` | **10 passed** |
| `pytest tests/test_platform_recovery_drill.py tests/test_arkadia_one_foundation_acceptance.py -q` | **69 passed** |
| `python scripts/platform_recovery_drill.py` | **7/7 PASS**, exit `0` |
| full suite, `-rEf --continue-on-collection-errors` | **11F / 6364P / 33S / 1E**, node set identical to `main` (§7) |
| `printf … \| python scripts/cp10_mutation_boundary_policy.py --judge` | `PASS` — every touched path admitted |

## 7. Regression

Measured by failing/error **node identity**, never by count, with both trees run in this same
sandbox, same interpreter, same dependency set, `-q -rEf --continue-on-collection-errors`.

| Tree | Result |
| --- | --- |
| `main` `accd44b8` (detached worktree) | `11 failed, 6345 passed, 35 skipped, 2 xfailed, 1 error in 388.70s` |
| this branch `523816a7` | `11 failed, 6364 passed, 33 skipped, 2 xfailed, 1 error in 385.02s` |

**Failing/error node set — identical:**

```text
main   : 12 nodes  sha256 267d99339409c8cef6a98fc0b2e7f70df253ffe664e80379c7729ed68744c37d
branch : 12 nodes  sha256 267d99339409c8cef6a98fc0b2e7f70df253ffe664e80379c7729ed68744c37d
comm -3 on the two sets: EMPTY
```

The twelve are pre-existing on `main` and none is in a file this branch touches: the CE-01
`weaver.autonomy` collection error (reserved to the sovereign), one living-gate node, and ten
`test_mission_lifecycle_adapter_contract` nodes that need `web/arkadia_console/node_modules/typescript`
(environment-only).

**The `+17` collected nodes are enumerated, not inferred** (`--collect-only` on both trees):
18 added — the 7 per-row audit nodes, `test_a_documented_recovery_procedure_is_executed`, and the
10 binding-suite nodes — and 1 removed, the single all-or-nothing audit node. The executed delta is
`+19 passed / −2 skipped`; the residual `+2` executed rather than skipped between the two runs, and
the suite skips on environment-dependent conditions at two different instants, so that residual is
skip-condition variance and is **not** attributed to this change. The node-set identity above is
the claim that carries the regression verdict.

Convention note: the hash above is over the sorted `FAILED`/`ERROR` node list. It is not comparable
with the `650b48ac…` value pulse 43 recorded at this same base, which was derived from an
outcomes/ids pair — both describe the same twelve nodes.

Evidence: `docs/programme/evidence/pulse-44/regression.txt`, `full-suite-main.txt`,
`full-suite-branch.txt`.

## 8. Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 Architecture | PARTIAL | PARTIAL — unchanged; no layer edge, `api/main.py` untouched |
| G2 Implementation | PARTIAL | PARTIAL — unchanged (no platform capability added) |
| G3 Security | PARTIAL, open | PARTIAL — unchanged; no authorization surface touched |
| G4 Testing | PARTIAL | PARTIAL, **advanced** — the capability matrix now judges every gap row and recovery is executed |
| G5 CI | green at `main` except one `cancelled` | **UNKNOWN at this head** until its own checks are read (§10) |
| G6 Integration | PARTIAL | PARTIAL — the deployed leg stays open |
| G7 | OPEN | OPEN — no authorised identity exercised a product workflow |
| G8 Documentation / operations | **OPEN, no owner** | **ADVANCED, not closed** — the runbook exists and every procedure in it is executed; §10 of the runbook lists what is still missing (deployed-origin exercise, on-call ownership, backup/restore) |
| G9 / G10 | OPEN | OPEN — no acceptance, no deployment |

**No programme gate was closed.** A runbook whose procedures pass in-process is not an exercised
deployed origin, and this record does not claim otherwise.

## 9. What this pulse did NOT establish

* **G8 is not closed.** The drill composes the real router in-process; no procedure has been run
  against a deployed origin, and the runbook has no owner, no on-call rotation and no backup /
  disaster-recovery section. All three are stated in the runbook's own §10.
* **It does not repair any platform capability.** R-7 documents a real limitation (no membership
  restore) rather than fixing it. Adding a restore operation is a capability change and a
  CONTRACT-02 question.
* **It does not promote the capability to `PRESENT`.** Recovery remains procedural, and the row now
  says so with a detector that will notice the day that changes.
* **It does not merge anything.** The queue (#851–#859) and this branch are human merge decisions.

## 10. CI

Pushed after this record is committed; the checks are read at the exact head afterwards and
recorded in the pull request. G5 is **UNKNOWN** until then — a local suite is not CI evidence.

## 11. Section J report

```text
PROGRAMME:  Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
PULSE:      44
SANDBOX:    fresh OpenHands sandbox, 2026-12-29
DELIVERABLE: Arkadia One — capability honesty and operational readiness (G8)
REPOSITORY: Arkadia-Oversoul-Prism/Arkadia
BASE SHA:   accd44b8a0afc6b77dcfea59171c41251bb1ce29
FINAL SHA:  this branch head (recorded in the pull request)
BOUNDED MOVE: make the capability matrix's gap audit fail-closed per row, promote its one stale
            gap, state and detect the recovery gap, and give recovery an executed procedure
            bound to an operational runbook
IMPLEMENTATION: tests/test_arkadia_one_foundation_acceptance.py (per-row parametrized audit;
            capability 14 promoted in evidence and re-stated as a recovery gap with a route-table
            detector; retired _error_envelope_is_absent); scripts/platform_recovery_drill.py
            (new, 7 procedures, exit 0/1/2); docs/operations/PLATFORM-ADAPTER-RUNBOOK.md (new,
            G8 runbook); tests/test_platform_recovery_drill.py (new, 10 nodes, 3 negative +
            2 positive controls); docs/programme/pulses/PULSE-44.md; register §0.6 / §10.8;
            docs/programme/evidence/pulse-44/
TESTS:      foundation 51P/1S -> 59P/0S (+7, attributed); binding suite 10P; drill 7/7 PASS;
            both suites 69P; py_compile OK; CP10 judge PASS; regression by node set (§7)
CI:         none at this head yet - pushed after recording (G5 UNKNOWN)
PR:         this branch opens a draft; merge is human-only
EVIDENCE:   docs/programme/evidence/pulse-44/
GATES CLOSED: none in the programme's vocabulary
GATES OPEN: G3 (partially), G6 deployed leg, G7, G8 (advanced, not closed), G9, G10;
            CONTRACT-01/02 unratified
BLOCKERS:   human merge of the nine-draft queue (#851-#859) and of this branch; contract
            ratification; deployment authority for G6 and for exercising the runbook against a
            deployed origin; an authorised identity for G7; an owner for G8
NEXT PULSE: rank §F again against the tree that exists after the queue merges. The two standing
            technical candidates are (a) the platform-owned task / approval projection (rank 4,
            needs a contract decision) and (b) the product acceptance suites tied to the Media and
            Farm domain lists (rank 6, larger than one pulse). Prefer (b) sliced to one product
            domain, because (a) is reserved and (b) is the only remaining gate that repository
            work alone can advance.
AUTHORITY REQUIRED: merge decisions on #851-#859 and this branch; ratification of CONTRACT-01/02;
            deployment and acceptance; any decision on non-member restore, non-human caller
            identity or rate-limit policy; ownership of G8
STATUS:     COMPLETE (bounded move), programme not complete
```
