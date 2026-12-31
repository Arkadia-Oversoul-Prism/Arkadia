# Pulse 64 — the register could not receive a pulse, and three pulses claimed §13

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 64
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — programme record substrate
**Directive section J report:** section 9

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Each claim was re-read from GitHub.

| Claim inherited from pulse 63 / the register | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `3716ef77` | `git log`, `git ls-remote origin refs/heads/main` | **confirmed**, unchanged |
| Arkadia open drafts = **16** (#863–#878) | `gh pr list --state open` | **stale** — **17** (#863–#879) |
| Media OS `main` = `df3dd60d`, red | `gh api .../commits/main` | **confirmed**; **6** open drafts (#20–#25) |
| Farm OS `main` = `f8e10472`, red | same | **confirmed**; **9** open drafts (#14–#22) |
| Rank 1 security repairs (#852, #856) unmerged | `gh pr view` | **stale** — both **MERGED** 2026-12-29T15:25Z/15:28Z, with #855, #857, #858, #860 |
| Register on `main` stops at pulse 46 | `grep '^## '` | **confirmed** — 18 headings, last is §12 (pulse 46) |

**The register's staleness is not an oversight; it is a property of the file.** Section 3 measures why.
Pulses 47–63 each recorded their state on a branch, and every one of those branches edits this one
file, so `main`'s copy could not advance.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | **Security** — Arkadia F-1/F-1b credential routes | **No — closed.** #852 and #856 are merged; `main` carries both repairs. |
| 1 | Security — Farm OS ownerless records | **No — occupied.** Farm #22 carries the repair (pulse 63). |
| 2 | Architectural dependencies | No — CONTRACT-01/02 ratification is owner authority. |
| 3 | **Broken pipelines** — both product `main`s red | **No.** The green repairs exist (media #20, farm #14) and are **unmerged**. BLOCKED on a human merge. |
| 4 | Missing universal capabilities | **No — occupied.** Rows 12/13 (governed task execution, human approval checkpoints) are held by #863, green and mergeable. |
| 5–7 | Integration proofs, product workflows, acceptance | Blocked by rank 3 (a suite sliced off a red `main` produces no trustworthy verdict). |
| 8 | **Documentation / operational readiness** — the canonical register cannot be updated | **Yes**, and it is the reason every other rank stays blocked at the *landing* boundary. |

Rank 8 was selected. The decisive fact is not that the register is stale — pulses 47–63 all recorded
it — but that **no ordering of the open queue can land it**: the 17 open heads conflict with each
other on one path, so each landing costs a human hand-resolution of the same file. That converts a
documentation debt into a delivery blocker, which is what this pulse repairs.

## 3. The bounded move

| Change | Path |
| --- | --- |
| The reconciled register: pulses 47–63 in one append, bodies byte-identical | `docs/programme/ARK-ECOSYSTEM-001-REGISTER.md` |
| The pulse records those sections cite (17 files) | `docs/programme/pulses/PULSE-47.md` … `PULSE-63.md` |
| The evidence they captured (68 files) | `docs/programme/evidence/pulse-47/` … `pulse-63/` |
| The guard: uniqueness, one-section-per-pulse, record existence, chronology, with negative controls | `tests/test_programme_register_structure.py` (new) |
| The gate that selects and executes it | `.github/workflows/programme-register-integrity.yml` (new) |
| The guard on the gate: executes, selects, self-selects, dispatchable, can fail | `tests/test_programme_register_ci_wiring.py` (new) |
| This record and the pulse-64 evidence | `docs/programme/` |

The gate is part of the move, not an extra: `grep -rn "docs/programme" .github/workflows/`
matched **nothing** at `3716ef77`, so before this pulse a change to the canonical register ran no
gate at all. That is how both defects survived 17 pulses. A structural guard no workflow executes
would have been decoration.

## 4. What the measurement found

### 4.1 The queue does not compose

Every head merges cleanly against `main` **alone**. Sequential composition is where it breaks.

| Step | Result |
| --- | --- |
| #863, #864, #865, #866 | merge clean (they are a stack: 47 → 48 → 49 → 50) |
| **#867 … #879** (13 heads) | **each conflicts** — `docs/programme/ARK-ECOSYSTEM-001-REGISTER.md` |
| Every one of the 17, measured individually against `3716ef77` | clean, no conflicted path |

The conflict is not textual noise: each pulse appended a section at end-of-file, and end-of-file is a
single anchor, so two appends cannot both apply. This is why `main`'s register stopped at pulse 46
while 17 pulses recorded elsewhere — the defect is structural, and **no single pulse could observe
it**, because a branch always measures against a `main` that does not yet contain its siblings.

### 4.2 Three pulses claimed §13

| Pulse | PR | Authored heading |
| --- | --- | --- |
| 47 | #863 | `## 13.` |
| 48 | #864 | `## 13.` |
| 49 | #865 | `## 14.` |
| 50 | #866 | `## 15.` |
| 51 | #867 | `## 16.` |
| **52** | **#868** | **`## 13.`** |
| 53–63 | #869–#879 | `## 17.` … `## 27.` |

Pulse 52 read a `main` that still stopped at §12, saw §13 free, and took it — unaware that pulses 47
and 48 had already claimed it on their own branches. §14 and §15 then followed from the stack.

The numbers are load-bearing: #875's title says "register §23" and #877's says "register §25". So the
repair cannot renumber the sequence wholesale; it changes only what is genuinely ambiguous.

### 4.3 The reconciliation, and how it was verified

Each pulse's authored section was extracted from **its own PR head** (the last `## ` section to EOF),
asserted to name the expected pulse, then concatenated in pulse order. Each extracted section's
`sha256` is recorded in `evidence/pulse-64/section-hashes.txt`.

Only two headings changed, both as sub-numbers of the section immediately preceding them in pulse
order, so the sequence remains monotonic — `13 < 13.1 < 14 < 15 < 16 < 16.1 < 17 < … < 27`:

| Pulse | Authored | Reconciled | Reason |
| --- | --- | --- | --- |
| 48 | §13 | **§13.1** | collided with pulse 47 |
| 52 | §13 | **§16.1** | collided with pulses 47 and 48 |

Everything else keeps the number its pulse chose. **Verification:** for all 17 sections, the body
(after the heading line) is **byte-identical** to the authored source; the only differing bytes in
the whole append are the two heading numbers.
See `evidence/pulse-64/reconciliation-verification.txt`.

One absorbed record cites the section this reconciliation moved: `pulses/PULSE-48.md:234` refers to
`REGISTER.md §13`, which is now **§13.1**. The record is left byte-identical — rewriting another
pulse's text is not this pulse's authority — and the citation is recorded here so a reader is not
left with a dangling reference.

### 4.3a The resolution was already written down twice, and never executed

This is not a forecast. `pulses/PULSE-53.md` §3 measures the same conflict — "Three open PRs now
append a section to the same register … each pair collides on that single hunk" — and names the
resolution: "keep §11, §12, §13, §16 and §17 in that order. Nothing is superseded by another pulse's
section … so no merge resolution needs a judgement call beyond 'keep all of them'." `PULSE-54.md`
extends the same list to §18.

That union is exactly what this pulse applies. What their list could not resolve is the collision
their own note records in passing — `#868` is §13 while pulses 47 and 48 are also §13 — because a
pulse can describe the conflict but cannot edit a sibling's branch. **Diagnosis is not repair**, and
the programme has now absorbed that lesson three times (pulses 53, 54 and 63 each recorded a
composition fact that the next pulse had to act on).

### 4.4 What was deliberately not repaired

`main`'s register already carries duplicate headings from earlier parallel appends — **§0.4** (pulses
33 and 34), **§7** and **§8** (two each) — and §1 and §9 were never used. Renumbering those would
rewrite section numbers other pulses chose and may be referenced elsewhere, which this pulse is not
authorised to do. The guard pins them to their measured counts so the set can neither grow silently
nor be claimed repaired.

## 5. Tests, controls and CI

| Measurement | Command | Result |
| --- | --- | --- |
| The structural guard | `python -m pytest tests/test_programme_register_structure.py -q` | **12 passed** |
| The gate guard | `python -m pytest tests/test_programme_register_ci_wiring.py -q` | **16 passed** |
| Both, as the gate runs them | `python -m pytest tests/test_programme_register_structure.py tests/test_programme_register_ci_wiring.py -q` | **28 passed** |
| Guard against the pre-reconciliation shape | `duplicate_identifiers(PRE_RECONCILIATION)` | `{'13': 3}` — fails, as it must |
| Section-body preservation | `evidence/pulse-64/reconciliation-verification.txt` | 17/17 byte-identical |
| **Live** control A: both `paths` filters lose `docs/programme/**` | real workflow mutated, guard re-run | **3 failed**, 13 passed |
| **Live** control B: the step becomes `echo pytest …` | real workflow mutated, guard re-run | **3 failed**, 13 passed |
| Restore | `sha256sum` before/after | `432c59bb…` both sides, `git diff` empty, **16 passed** |

**The structural guard caught this pulse's own omission.** On first run it failed with
`assert [64] == []` — `test_every_named_pulse_has_a_record_file`, because the §28 section named pulse
64 before `pulses/PULSE-64.md` existed. The record was written, and the node passed. That is the
detector working before it was ever asked to judge another pulse.

**The wiring guard caught a defect in itself first.** Its per-event filter check was initially
written over the **union** of the two events' filters, so a `pull_request` filter that omitted the
domain was masked by a `push` filter that had it — and two of its own negative controls reddened.
The check now judges each declared event separately, because the pull request is where the gate
matters most. Recorded rather than quietly fixed: a detector whose controls pass on a weaker
property than it claims is the failure mode this repository has recorded before.

**Full-suite regression, attributed by node identity** (`evidence/pulse-64/regression.txt`). Both
trees were run in this sandbox with the same command and dependency set:

| Tree | Result | Failing/error nodes |
| --- | --- | --- |
| `main` `3716ef77` (detached worktree) | 14 failed, **6450** passed, 34 skipped, 2 xfailed, 1 error | **15**, `sha256 551609b6…` |
| this branch `c5eb6717` | 14 failed, **6489** passed, 33 skipped, 2 xfailed, 1 error | **15**, `sha256 551609b6…` |

`comm -3` is **empty**: no node failed on the branch that passed on `main`, and no pre-existing
failure was masked. The `+38` collected nodes (6499 → 6537) are attributed per file by
`--collect-only`, not inferred from the delta: **28** are the two new guards, and **10** are gained
by construction because four generic suites parametrise over `.github/workflows/*.yml` and over
tracked test files — one new workflow and two new test modules add nodes those suites never wrote.
They are not new coverage. Detail in `evidence/pulse-64/regression.txt`.

## 6. Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 Architecture | the register could not receive a pulse | **one append, monotonic, unique identifiers** |
| G2 Implementation | unchanged | unchanged — no product code touched |
| G3 Security | unchanged | unchanged |
| G4 Testing | no test anywhere judged the register structure, and no gate selected it | **+28 nodes** (12 structure, 16 wiring) with fourteen negative controls and two live controls |
| G5 CI | — | **UNKNOWN at this head** until its checks are read |
| G6 Integration | unchanged | unchanged |
| G7 Operational acceptance | OPEN | **OPEN** |
| G8 Documentation | the canonical register was 17 pulses stale and unlandable | **current through pulse 63, and landable in one merge** |
| G9 / G10 | OPEN | OPEN |

**No programme gate was closed.** G8 is advanced, not closed: a current register is not operational
readiness, and nothing here is accepted.

## 7. What this does not claim

- **No product capability was added.** No domain row moved; no adapter changed.
- **No merge, no deployment, no data mutation, no credential change, no acceptance.**
- **The queue is not merged.** Closing the 13 redundant record-only heads (#867–#879) and dropping
  the register hunk from #863–#866 are **human** actions. This branch makes that possible; it does
  not perform it.
- **CI green is not claimed** at this head.
- **Both product `main`s remain red** until a human merges media #20 and farm #14. A green repair is
  not a repaired pipeline.

## 8. Queue state at the end of this pulse (measured)

| Repository | `main` | Open drafts | Note |
| --- | --- | --- | --- |
| Arkadia | `3716ef77` | **17** (#863–#879) + this branch | #863–#866 are a code stack; #867–#879 are record-only and become redundant once this lands |
| church-media-os | `df3dd60d` | **6** (#20–#25) | `main` red; #20 green, unmerged |
| rhema-farm-os | `f8e10472` | **9** (#14–#22) | `main` red; #14 green, unmerged |

## 9. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
**PULSE:** 64
**SANDBOX:** fresh session; three repositories re-read before any mutation
**DELIVERABLE:** Arkadia One (Deliverable 1) — programme record substrate
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `3716ef77bebfd3b60b75a3745cc0af6b1e96f634`
**FINAL SHA:** this branch's head (recorded in the PR; the register cannot contain its own hash)
**BOUNDED MOVE:** make the canonical programme register able to receive pulses 47–63 in one append —
reconciling the 13-way composition conflict and the three-way §13 collision — so the durable record
can land in one human merge instead of thirteen hand-resolutions.
**IMPLEMENTATION:** the register reconciled to carry pulses 47–63 with bodies byte-identical and two
headings renumbered; 17 pulse records and 68 evidence files absorbed from their own heads; a 12-node
structural guard and a 16-node gate guard, the gate itself, with fourteen negative controls and two
live controls on the real workflow.
**TESTS:** structure guard 12 passed; gate guard 16 passed; 28 passed together as the gate runs them;
17/17 section bodies byte-identical; pre-reconciliation control reddens; both live workflow controls
redden 3 nodes each and the workflow restores byte-identically (`sha256 432c59bb…`).
**CI:** **NOT CLAIMED** at the time of writing.
**PR:** draft, this branch, base `main`.
**EVIDENCE:** `docs/programme/evidence/pulse-64/`.
**GATES CLOSED:** none.
**GATES OPEN:** G8 advanced-not-closed; G5 UNKNOWN at head; G7, G9, G10 open; CONTRACT-01/02
unratified.
**BLOCKERS:** rank 3 both product pipelines red with green repairs unmerged (media #20, farm #14);
rank 2 contract ratification is owner authority; the Arkadia queue is 17 deep and only a human may
merge.
**NEXT PULSE:** verify this branch's CI at its exact head and re-measure the composition with the
register reconciled — i.e. confirm that #863–#866 plus this append now compose in either order once
their register hunks are dropped. If media #20 has merged, take the first Media OS domain acceptance
suite; if not, the next eligible technical move is farm's nullable-`divisionId` model, which pulse 63
stopped short of (one model, refusing to guess an owner).
**AUTHORITY REQUIRED:** human merges (Arkadia #863–#879 or this reconciliation; media #20–#25; farm
#14–#22); closing the 13 redundant record heads; ratification of CONTRACT-01/02; the
entitlement-source and machine-identity decisions; any deployment or commissioning act.
**STATUS:** COMPLETE (the bounded move landed on a branch, tested, with controls). Not merged, not
deployed, not accepted.

---

## 10. CI at the exact head, measured after the report was written

Appended rather than folded into §5, because §5 said "CI is NOT CLAIMED" and this is what makes that
statement precise.

**Head:** `c25ef2b9e0ba501e53e15a2ab739f8fefe548e5d` (branch
`prog/pulse-64-register-reconciliation-01`, PR **#880**).

| Check | Result |
| --- | --- |
| **`register-integrity`** (the gate this pulse adds) | **success** — its first execution |
| `test`, `trigger-coverage`, `verdict-step-integrity`, `boot-syntax`, `posture-currency`, `stellar-contract`, `provider-forensics`, `root-doc-deployment-host`, `Full-history secret scan` | success |
| `console-contract` | in progress at the reading |
| `native-arkadia-golden-workflow` (N-ATLAS golden) | skipped |
| `beta-beta-02-hausa`, `bundle-beta-evidence` | **failure** |

**The new gate is runtime-proven, not source-asserted.** `register-integrity` ran and passed on the
head that introduces it, so the executes-to-selects pair is demonstrated end to end rather than
described.

**The two failures are the live external provider, and are not attributable to this diff.** The run
log shows `statuses: {'beta-01-english.json': 'PASS', 'beta-02-hausa.json': 'FAILED'}` — the Hausa
inference returned FAILED from the N-ATLAS endpoint, and `bundle-beta-evidence` then fails because it
requires both evidence files to be `PASS`. A correction to a claim made earlier in this pulse: these
runs are **not** "pre-existing on `main`" at `3716ef77`, because that revision carries **no** beta run
at all (`18 success, 2 skipped`). What is measured instead is that the outcome varies per head on the
same base — #879 (green), #874 and #865 (English failed), #878 and #876 (Hausa failed) — which is the
signature of a provider-side flake, not of a tree. It is the classification register §5.2 has carried
since pulse 32.

**G5 is therefore CLOSED for this head on the gates that judge it**, with the provider-dependent
workflow recorded as failing for reasons outside the tree. That is not a production claim.
