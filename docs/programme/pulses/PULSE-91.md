# Pulse 91 — capability 14 cited a recovery assertion nobody had written

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 91
**Sandbox:** fresh session; `main` and all open heads re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — required capability 14
**Directive §J report:** section 8

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Pulse 90's report describes a queue of 39 open drafts; that is
**stale by two orders of magnitude in the other direction** — a merge batch landed pulses 67–86 on
2026-12-31 between 21:31 and 21:54, and the queue is now **four**.

| Claim inherited | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `f604495d` (pulse 90's own base) | `gh api .../commits/main` | **unchanged** — `f604495dded5b6c295fe565dddfdf362e1130dde` |
| Arkadia open drafts = **39** (#863–#901) | `gh pr list --state open` | **stale** — **4** (#903–#906, pulses 87–90) |
| Media OS `main` = `df3dd60d`, open = 10 | `gh api`, `gh pr list` | unchanged |
| Farm OS `main` = `f8e10472`, open = 14 | same | unchanged |
| `main` carries 5 red gates | `commits/f604495d.../check-runs`, full 40-char SHA | **confirmed** — `adapter-conformance`, `security-metadata`, `persistence-contract`, `router-composition`, `register-integrity`, plus the deployment-drift check |

The four open heads are **independent** (`baseRefName == main` for all four), not a stack. Nothing
was merged by this pulse.

**One correction to the inherited record, stated rather than silently applied:** pulse 86's §8
reported 39 open drafts and pulse 90's report still reasoned from that queue. The merges were real
and are dated; the queue figures in both records describe a state that had already ended.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | **Security** — F-2 (dev-mode JWT verification) | **No.** Selecting the dev-mode path by the *absence* of `ENVIRONMENT=production` means making it fail closed changes when authentication is enforced. Reserved human decision (GOV-03). |
| 2 | CONTRACT-01/02 ratification | No — owner authority. |
| 3 | Broken pipelines — five red gates on `main` | **No, in part.** Four are claimed by open heads (#903 `adapter-conformance`+`security-metadata`, #904 `persistence-contract`, #905 the envelope node of `router-composition`, #906 `register-integrity`). The fifth is deployment drift. |
| 4 | Missing universal capabilities — directive §D.1 item 14 | **Yes.** One `router-composition` node was claimed by no head, and it is capability 14's. |
| 5–8 | Contracts, product workflows, acceptance tests, documentation | Blocked by rank 3 or owned elsewhere. |

Rank 4 was selected, on the exact node pulse 90 named and left unclaimed.

## 3. The defect

`tests/test_arkadia_one_foundation_acceptance.py` carries the capability matrix that judges
directive §D.1's fifteen required capabilities. Its own rule (`test_no_row_claims_progress_without_an_executable_assertion`)
is that a `PRESENT` or `PARTIAL` row may only name evidence **defined in that module**
(`globals().get(name)`).

Capability 14, *Error handling, observability and recovery* (`PARTIAL`), named four nodes. Three
existed. The fourth did not:

```
$ grep -rn "def test_a_suspended_member_is_recoverable_without_minting_a_new_membership" .
(no output)
$ grep -rn  "test_a_suspended_member_is_recoverable_without_minting_a_new_membership" .
./tests/test_arkadia_one_foundation_acceptance.py:524:         "test_a_suspended_member_is_recoverable_without_minting_a_new_membership"),
```

So the row claimed recovery evidence that no assertion produced, and `main` was red on
`router-composition` for it. The gate is `solspire-route-composition.yml`, which runs this file by
name (line 101) and is path-filtered to it (lines 17 and 48), so the red is real and selected.

**The capability itself was not missing.** `OrganisationWorkspaceManager.restore_membership`
exists, is mounted at `POST .../members/{membership_id}/restore`, and is thoroughly covered by
`tests/test_platform_membership_restore.py`. What was missing is *this suite's* reading of it —
which the matrix requires precisely so that a row cannot cite another module's node and drift from
it unnoticed.

## 4. The bounded move

One node, added to the file that must carry it:

| Change | Path |
| --- | --- |
| `test_a_suspended_member_is_recoverable_without_minting_a_new_membership` | `tests/test_arkadia_one_foundation_acceptance.py` (+68) |

No production code was changed. The node drives the real router through the file's existing `lab`
fixture (owner creates a workspace, admits a member, suspends, restores) and asserts **the property
the matrix names**, not that an endpoint exists:

1. **Identity is kept.** `restored["id"] == membership_id`. Re-invitation also restores access and
   is the wrong answer: it mints a second row, so one human's audit trail splits across two
   membership ids and the row the suspension was recorded against becomes unreachable.
2. **No row is minted.** The durable `workspace_memberships` table is read directly (not the
   listing, which is a view) and must hold exactly one row for that subject, with that id, after
   the restore.
3. **The suspension is a write.** `version` advanced, so the restore is not a no-op that leaves a
   stale row readable as recovered.
4. **A suspended membership stays nameable.** It leaves the default `ACTIVE` listing, and
   `?status=SUSPENDED` must return it — otherwise an administrator can suspend someone and then
   have no address to restore.
5. **The restore is attributable.** Exactly one `MEMBERSHIP_RESTORED` audit event, targeted at that
   membership id.

## 5. Proven, not asserted — four live negative controls

Each plants one defect in the **real** `solspire/organisation_workspace_manager.py`, runs the real
node, restores the file and re-verifies its sha256
(`d95015661705fbe2b41dfd8689833d25fb9114200730ec83401d4439fe393662` on every restore).

| Control | Planted defect | Result |
| --- | --- | --- |
| C1 | a second membership row is inserted on restore (the re-invitation shape) | `AssertionError: one subject now holds 2 membership rows` — **1 failed** |
| C2 | the returned row is a different membership (the workspace OWNER) | `AssertionError: recovery minted a different membership` — **1 failed** |
| C3 | `list_members` ignores its `status` filter | the `?status=SUSPENDED` listing omits the id — **1 failed** |
| C4 | the audit event's target is `None` | `the restore is not attributable to the membership it recovered` — **1 failed** |

Unmutated afterwards: **1 passed**. A guard that passes on both trees would not be a guard.

## 6. Regression, attributed by node identity

Full suite, both trees, same environment, `-q -rEf --continue-on-collection-errors`:

| Tree | Result |
| --- | --- |
| `main` @ `f604495d` | **47 failed, 6753 passed**, 48 skipped, 2 xfailed, **1 error** |
| this branch | **46 failed, 6755 passed**, 48 skipped, 2 xfailed, **1 error** |

```
node-set only on main  (repaired):   tests/test_arkadia_one_foundation_acceptance.py::test_no_row_claims_progress_without_an_executable_assertion
node-set only on branch (introduced): (none)
```

The `-1 failed / +2 passed` decomposes exactly: the repaired node moved failed → passed (+1 passed,
-1 failed) and the new node was added (+1 passed). **Zero nodes were introduced.**

| Suite | Result |
| --- | --- |
| `tests/test_arkadia_one_foundation_acceptance.py` + `tests/test_platform_membership_restore.py` | **1 failed, 106 passed** — the one failure is the envelope node claimed by #905 |
| `tests/architecture` | **1 failed, 10 passed** — `test_no_layer_inversions`, pre-existing (see §7) |
| CP10 mutation boundary (`--judge` on the changed paths) | **PASS** |

## 7. What this pulse found and did not repair

- **`test_a_documented_recovery_procedure_is_executed` is defined three times in one file** —
  lines 329, 547 and 1244. Python keeps only the last, so two definitions are dead code that no
  runner executes and no reader can tell is inert. It is the same capability-14 row, but it is a
  different defect from the one this pulse was scoped to, and repairing it would have meant
  choosing which of three bodies is canonical. Recorded as the next bounded candidate.
- **`tests/architecture/test_layer_boundaries.py::test_no_layer_inversions` fails on clean `main`**
  for a reason unrelated to any product code: `docs/programme/evidence/pulse-82/legacy-db-probe.py`
  — a throwaway evidence probe committed as an artifact — imports
  `solspire.organisation_workspace_manager`, and the scanner judges it as a layer-5 module. The
  architecture suite is therefore red on `main` and on every head. Whether the scanner should skip
  evidence directories or the probe should be a `.txt` is a real decision, not a mechanical fix.
- **Seventeen pulses wrote no register entry** (pulse 90's finding, re-confirmed): the newest
  current-state section before pulse 90's is pulse 69's. This pulse appends one; it does not
  reconstruct the missing seventeen.

## 8. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
**PULSE:** 91
**SANDBOX:** fresh session; `main` and all four open heads re-read from GitHub before any mutation
**DELIVERABLE:** Arkadia One (Deliverable 1) — required capability 14, *error handling,
observability and recovery*
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `f604495dded5b6c295fe565dddfdf362e1130dde`
**FINAL SHA:** this branch's head (recorded in the PR; a document cannot contain its own hash)
**BOUNDED MOVE:** define the recovery assertion capability 14's row had cited since pulse 45 and
nobody had written, so the row names an executable test instead of a claim — asserting the property
the matrix names (a suspended member is recovered *in place*, not re-invited) rather than the
existence of an endpoint.
**IMPLEMENTATION:** one node in `tests/test_arkadia_one_foundation_acceptance.py` (+68 lines). No
production code changed. Five assertions against the real router, the durable membership table and
the audit store.
**TESTS:** node **1 passed**; guard + membership-restore module **106 passed** with the one
pre-existing envelope failure; four live source controls each reddening exactly their intended
assertion with the source restored byte-identically; full suite node-set delta **-1 repaired, 0
introduced**; architecture 10 passed / 1 pre-existing failure; CP10 PASS.
**CI:** measured at `6c873c66`. **11 of 14 check-runs `completed/success`**; each of the three
failures was read from its own log rather than assumed:

| Check | Log | Attribution |
| --- | --- | --- |
| `router-composition` | `1 failed, 89 passed` | the gate this pulse repairs; its **only** remaining failure is the envelope node claimed by #905 (`main` reads `2 failed, 87 passed` — this node plus that one) |
| `register-integrity` | `3 failed, 25 passed` | pre-existing on `main`, repaired by #906; identical before and after this pulse's register append |
| `native-arkadia-golden-workflow` | `1 failed, 10 deselected` | live external provider (`N-ATLaS Gradio runtime error`), never evidence about the tree |

`router-composition` ran because the gate names this test file in its `paths` filter and runs it in
its executing step, so the repair is runtime-proven rather than source-asserted. `register-integrity`
ran because this branch touches `docs/programme/**`.
**PR:** draft, base `main`.
**EVIDENCE:** `docs/programme/evidence/pulse-91/` (`guard.txt`, `controls.txt`, `regression.txt`,
`architecture.txt`).
**GATES CLOSED:** none at programme level. `router-composition` is repaired **on this branch** for
this node; it stays red on `main` until a human merges, and a merge is not an acceptance.
**GATES OPEN:** G1/G2/G3/G4 advanced; G5 UNKNOWN at head until check-runs are read; G6 deployed leg
unmeasured; G7, G8, G9, G10 open; CONTRACT-01/02 unratified.
**BLOCKERS:** §F rank 1 (F-2 dev-mode JWT — reserved); rank 2 (contract ratification); rank 3
(four red gates claimed by #903–#906, all awaiting human merge, plus deployment drift); rank 4
(remaining universal entities `Person`, `Asset`, `Resource`, `Event`, `Deliverable`, and the
machine-identity contract).
**NEXT PULSE:** the duplicated definition — `test_a_documented_recovery_procedure_is_executed` is
defined three times in `tests/test_arkadia_one_foundation_acceptance.py` (329, 547, 1244) and only
the last executes. Establish which body is canonical from the artifacts each one reads, keep that
one, and remove the shadowed two. If that proves to be a merge artifact rather than a choice, the
alternative is the `Deliverable` entity pulse 86 named.
**AUTHORITY REQUIRED:** merge of #903–#906 and of this branch; merge of Media #20 and Farm #14;
ratification of CONTRACT-01/02; the F-2 dev-mode authorization decision; any deployment or
commissioning act.
**STATUS:** COMPLETE for the bounded move; no gate closed, nothing merged, nothing deployed.
