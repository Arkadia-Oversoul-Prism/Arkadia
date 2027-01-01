# Pulse 90 — the register's own gate has been red since the pull request that added it

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 90
**Sandbox:** fresh session; `main` and the open queue re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — durable programme memory (§B) and its gate
**Directive §J report:** section 9

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. `main`'s register (`docs/programme/ARK-ECOSYSTEM-001-REGISTER.md`
§13) records **pulse 47**; the live queue is at pulse 89. Every row below was re-read from GitHub.

| Claim inherited from `main`'s register | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `3716ef77` (§13, pulse 47) | `git fetch`, `git rev-parse origin/main` | **advanced 39 commits** to `f604495d` (#902, pulse 86) |
| Arkadia open PRs = 0 (§13) | `gh pr list --state open` | **stale** — **3** drafts (#903, #904, #905 = pulses 87/88/89) |
| `main` is fully green (§13) | `commits/f604495d.../check-runs` (full 40-char SHA) | **contradicted** — **6** failures, 13 success, 1 skipped |
| The register is updated at every pulse (§B) | `git log --format=%h -20 -- docs/programme/ARK-ECOSYSTEM-001-REGISTER.md` | **contradicted** — the last update is pulse 69 (`df43a5cb`); pulses 70–86 appended nothing |

The three open heads and their red checks, read from `commits/<head>/check-runs`:

| PR | Head | Failing checks |
| --- | --- | --- |
| #903 (pulse 87) | `63df4de5` | `beta-beta-01-english`, `bundle-beta-evidence` (live external provider), `persistence-contract`, `register-integrity`, `router-composition` |
| #904 (pulse 88) | `876a06ea` | `register-integrity` **only** |
| #905 (pulse 89) | `e040c31e` | `persistence-contract`, `register-integrity`, `router-composition`, `security-metadata` |

`register-integrity` is red on `main` **and on all three heads**, so it is the one red gate no open
pull request repairs, and it is what keeps #904 — otherwise fully green — from being merge-eligible.
That is why it ranked above every other eligible blocker this pulse.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | **Security / data integrity** — F-2 dev-mode JWT verification; `persistence-contract` red | **No.** F-2 changes when authentication is enforced (reserved, GOV-03). `persistence-contract` is owned by #904. |
| 2 | Architectural — CONTRACT-01/02 ratification | No — owner authority. |
| 3 | **Broken pipelines** — six red checks on `main` | **Yes, in part.** Four are owned by #903/#904/#905; `Deployed revision` is BLOCKED on deployment authority; `register-integrity` is **unclaimed**. |
| 4 | Missing universal capabilities | Not before rank 3 — the gate that judges durable memory is itself red. |
| 5–8 | Contracts, product workflows, acceptance tests, documentation | No — contracts and G7/G8 are owner/product boundaries. |

Rank 3, the unclaimed gate, was selected.

## 3. The bounded move

`register-integrity` (`.github/workflows/programme-register-integrity.yml`) executes
`tests/test_programme_register_structure.py` and `tests/test_programme_register_ci_wiring.py`. The
wiring guard passes (**16 passed**). The structure guard failed on **three** nodes, and only one of
them was a register defect:

| Node | Pre-repair failure | Cause |
| --- | --- | --- |
| `test_current_state_sections_are_chronological` | `[69, 32, 33, 34, 35, 36, 37, 46, 47]` | pulse 69 inserted `§0.2.1` at a mid-file anchor to dodge append conflicts, which broke the order the log is meant to read in |
| `test_the_reconciled_headings_are_the_only_ones_reassigned` | `'13.1' not in index` | the guard demands `§13.1`/`§16.1`, which **no revision of the file has ever carried** |
| `test_the_reconciliation_names_what_it_changed` | `ValueError: substring not found` (`## 28.`) | the guard demands a `## 28.` section that **no revision has ever carried** |

Replaying the guard in a detached worktree dates the defect to the pull request that introduced it:

```
$ git worktree add --detach /tmp/wt ed394b9c     # the merge of #880, which added the guard
$ python -m pytest tests/test_programme_register_structure.py -q
2 failed, 10 passed          # register unchanged by that merge: 1,292 lines on both sides
```

So pulse 64's record that the guard "passes on `main` + `#880` alone (**12 passed**)" is contradicted
by the merged commit: the reconciled register it was written against was never merged. Pulse 69 added
the third failure. **This gate has been red on `main` since the day it landed**, and nothing noticed
because it is path-filtered to `docs/programme/**` and the two guard files — the class this repository
has already recorded twice ("a guard no workflow executes is decoration").

### The change

1. **The guard asserts the property, not a document shape.** `REASSIGNED = {"13.1": 48, "16.1": 52}`
   and `COLLIDED = "13"` are declared once; `misassigned_reassignments()` reports a reassignment that
   names the wrong pulse; `reconciliation_state()` classifies the register as
   `applied-and-named` / `applied-unnamed` / `recorded-outstanding` / `silently-dropped`. Three nodes
   replace two, so a register that reconciles **without saying why** is still red, and a register that
   drops the collision silently is still red. Four new controls, including a positive control that
   proves the guard is satisfiable.
2. **`§0.2.1` is relocated, not rewritten.** The pulse-69 block is moved to end-of-file so the
   measured-state log reads in pulse order. Its body is **byte-identical** (3,341 bytes moved; the
   script asserts `block in out` and that `## 0.2.1` occurs exactly once).
3. **The register records that the reconciliation is outstanding**, because it is: no revision has
   ever reassigned `§13`, so the honest statement is that the collision was never reconciled on
   `main`, not that it was.

The register is not rewritten to manufacture a green gate. What changed in it is position, one new
section, and one true sentence about an unreconciled collision.

## 4. What the measurement found

Beyond the gate itself, three facts about durable memory that no earlier pulse had measured:

1. **Seventeen pulses wrote no register entry.** Pulses 70–86 each added
   `docs/programme/pulses/PULSE-nn.md` and none appended a current-state section; the newest before
   this one is pulse 69's. §10's pointer table stops at pulse 39.
2. **Four pulse records do not exist.** `PULSE-77.md`, `PULSE-78.md`, `PULSE-83.md`, `PULSE-84.md`
   are absent from `main`, although commits named "Pulse 77/78/83/84" exist.
3. **The deployment check is drift, not divergence.** `Deployed revision is the pushed revision`
   reports production at `3abbafbe` while `main` is `f604495d`; `git merge-base --is-ancestor`
   confirms `3abbafbe` **is** an ancestor of `main`. Production is behind `main`, not running
   unknown code. Commissioning it is a human decision and was not attempted.

## 5. Tests and evidence

| Command | Result |
| --- | --- |
| `pytest tests/test_programme_register_structure.py -q` (pre-repair, `main`) | **3 failed, 9 passed** |
| the same at `ed394b9c` (merge of #880) | **2 failed, 10 passed** |
| `pytest tests/test_programme_register_structure.py tests/test_programme_register_ci_wiring.py -q` (post-repair) | **34 passed** |
| live control 1: a second bare `## 13.` heading | 4 nodes redden, incl. `test_a_collided_identifier_is_claimed_by_exactly_one_pulse` |
| live control 2: a `13.1` naming pulse 47 instead of 48 | 4 nodes redden, incl. `test_a_reassigned_identifier_names_its_own_pulse` |
| live control 3: the outstanding-collision sentence deleted | `test_the_register_never_silently_drops_the_collision` — **alone** |
| live control 4: the pulse-69 block moved back mid-file | `test_current_state_sections_are_chronological` — **alone** |
| after all four controls, the real guard | **34 passed**; register restored byte-identically each time (`3e910c97…`) |
| full suite `-q -rEf --continue-on-collection-errors`, `main` `f604495d` | 47 failed / 6752 passed / 49 skipped / 1 error — **48** nodes, `3b8752b4…` |
| the same on this branch | 44 failed / 6762 passed / 48 skipped / 1 error — **45** nodes, `8611d9f4…` |
| node-set delta | **only on `main`: exactly the three repaired nodes. Only on branch: none.** |

The `+10 passed` is not a signal: the structure guard gains six nodes (12 → 18). Attribution is by
node identity.

**CI on the submitted head `d9da1b5e` (full 40-char SHA): 13/13 check-runs `completed/success`,
0 non-success — including `register-integrity` itself**, which ran because the branch touches
`docs/programme/**` and `tests/test_programme_register_structure.py`, both in its `pull_request`
`paths` filter. 13 is fewer than `main`'s 20 because this branch touches no `web/`, `lab/`,
`solspire/` router or `api/` surface, so the gates that judge those are not selected: absence of a
run is not a pass. Evidence: `evidence/pulse-90/ci.txt`.

Evidence: [`docs/programme/evidence/pulse-90/`](../evidence/pulse-90/).

## 6. Gates closed

None at programme level. `register-integrity` is repaired **on this branch**; it is not closed on
`main` until a human merges it (GOV-03/GOV-04), and a merge is not an acceptance.

## 7. Gates open

G1–G10 for all three deliverables. CONTRACT-01/02 unratified, so no deliverable can be `ACCEPTED`.
G6's deployed leg unmeasured. G7 has no authorised identity exercising a product workflow.

## 8. Blockers

1. **Human merge** — this repair, and the four red gates owned by #903/#904/#905.
2. **`Deployed revision`** — production at `3abbafbe`, `main` at `f604495d`. Deployment authority.
3. **Unclaimed** — the capability matrix names `test_a_suspended_member_is_recoverable_without_minting_a_new_membership`,
   which is not defined in its module; that is the second node keeping `router-composition` red.
4. **Durable memory** — pulses 70–86 have no register entry, and four pulse records are absent.

## 9. Directive §J report

| Field | Value |
| --- | --- |
| PROGRAMME | Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`) |
| PULSE | 90 |
| SANDBOX | fresh session; all state re-read from GitHub at start |
| DELIVERABLE | Arkadia One — durable programme memory and its gate |
| REPOSITORY | `Arkadia-Oversoul-Prism/Arkadia` |
| BASE SHA | `f604495dded5b6c295fe565dddfdf362e1130dde` (`main`) |
| FINAL SHA | the head of `prog/pulse-90-register-integrity-01` (recorded in the PR) |
| BOUNDED MOVE | make `register-integrity` judge the property it exists to protect, and restore the register's chronological log |
| IMPLEMENTATION | `tests/test_programme_register_structure.py` (2 phantom nodes → 3 property nodes + 4 controls); register §0.2.1 relocated byte-identically; §14 appended; this record |
| TESTS | 34 passed across both register gates; four live negative controls each redden the intended node; full-suite node set 48 -> 45, no node introduced |
| CI | head `d9da1b5e`: 13/13 `completed/success`, 0 non-success, including `register-integrity` |
| PR | `prog/pulse-90-register-integrity-01` — **draft**, merge human-only |
| EVIDENCE | `docs/programme/evidence/pulse-90/` |
| GATES CLOSED | none at programme level |
| GATES OPEN | G1–G10 (as §7) |
| BLOCKERS | as §8 |
| NEXT PULSE | the unclaimed second node keeping `router-composition` red — the capability matrix cites an assertion that does not exist |
| AUTHORITY REQUIRED | human merge; deployment authority for `Deployed revision` |
| STATUS | **PARTIAL** — gate repaired on branch, not closed on `main` |
