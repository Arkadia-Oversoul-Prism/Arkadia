# Pulse 70 — the queue could be measured but not integrated, and the reconciled register was not content-preserving

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 70
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — integration candidate for the whole queue
**Directive section J report:** section 8

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Each claim was re-read from GitHub and from the repositories.

| Claim inherited from the register / pulse 69 | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` | `git log`, `gh api .../commits/main` | **`3716ef77`**, unchanged since pulse 46 (#862) |
| Arkadia open drafts = **0** (register §0.0) | `gh pr list --state open` | **stale** — **23** open drafts (#863–#885) |
| Media OS `main` = `f53fe438` | `gh api .../commits/main` | **advanced** to `df3dd60d`; `validate` and `Typecheck, lint, tests, build` both **failure** |
| Farm OS `main` = `241ae03c` | same | **advanced** to `f8e10472`; `validate` and `validate-and-test` both **failure** |
| Pulse 69: the register duplication in #880 blocks the queue | `git show pr/880:...REGISTER.md` vs `pr/879` | **confirmed** — #880 carries pulses 47–64 (2,414 lines) where #879 carries pulse 63 alone (1,343) |
| Pulse 69: 18 of 22 heads conflict on the register | `git merge-tree --write-tree` over all 231 pairs | **confirmed and sharpened** — see §3 |

`main` is **23 pulses behind** the programme. Every pulse from 47 to 69 exists only as an unmerged
draft. The register's own §0.2 warning ("a register updated on a branch that never merges is
volatile memory with extra steps") has now been true for twenty-three consecutive pulses.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security / data integrity | **No.** F-1 and F-1b are merged (#852, #856). The remaining rank-1 rows are Farm OS tenancy and write guards (#876–#878), which are green and **unmerged** — blocked on human merge. |
| 2 | Architectural dependencies | No — CONTRACT-01/02 ratification is owner authority. |
| 3 | Broken pipelines | **No.** Both product `main`s are red and both repairs (#20, #14) are green and unmerged. Blocked on human merge. |
| 4 | Missing universal capabilities | **No — saturated.** Pulses 47–67 added the Task, Project, Organisation and envelope entities; every remaining row is claimed by an open head. |
| 5 | **Integration** — the programme cannot deliver anything while 23 heads are mutually unmergeable | **Yes.** This is the gate every other deliverable sits behind, and no open head owns it. |

Rank 5 was selected. The decisive fact is not that the queue was believed to compose — pulse 69
measured that it does not — it is that **no tree existed** on which the programme's own gates could
be read against the whole queue, and a green composition is the only artefact a human can merge.

## 3. The bounded move

One property, measured: **does the Arkadia queue compose into a tree that passes its own gates?**

| Change | Path |
| --- | --- |
| Section-identity resolution: a resolution class that is not "append the tail" | `scripts/programme_queue_composition.py` |
| Seven controls for it, including two negative ones | `tests/test_programme_queue_composition.py` |
| The composed tree itself, with the register serialized | this branch |
| This record, the register section, and the captured evidence | `docs/programme/` |

`api/`, `solspire/` and `.github/workflows/` are untouched.

### Why "append" is not enough

Pulse 69's `append_only_union` is sound for a head that carries only its own block. It is wrong for a
**reconciled** head: pulse 64 (#880) rewrote the register so that it *contains* its siblings'
sections. Appending a sibling's tail onto that tree reproduces a section the tree already has, and
pulse 64's own guard then reports one pulse documented twice — five failing nodes, measured by pulse
69.

The added class is keyed on **section identity**, not on position: a `## <id>` block travels with its
`###` sub-blocks, an incoming block is appended only when its identifier is absent, and a shared
identifier whose bodies differ is **refused** unless the caller states the supersede policy
(`--accept-existing-sections`), in which case the override is listed in the report rather than buried
in a merge commit.

## 4. What the measurement found

**The queue composes, and the composed tree is green on every gate `main` is red on.** Measured:

| Measurement | Result |
| --- | --- |
| pairwise composition over the 22 heads (`git merge-tree`) | **204 of 231 pairs conflict**, every one of them on `docs/programme/ARK-ECOSYSTEM-001-REGISTER.md` |
| sequential composition, section-identity resolution, 22 heads | **22/22 compose, 0 unresolved** (`evidence/pulse-70/composition.json`) |
| the two gates red on `main` (`security-metadata` ×2, `router-composition`) | **95 passed** on the composed tree |
| register structure guard (the 5 nodes pulse 69 measured as introduced) | **12 passed** |
| composition guard + new controls | **21 passed** |

### Full-suite regression, attributed by node identity

Both trees were run in this sandbox with the same command and the same dependency set, one full-suite
pass each (`evidence/pulse-70/`).

| Tree | Result | Failing/error nodes |
| --- | --- | --- |
| `main` `3716ef77` (detached worktree) | 15 failed, **6449** passed, 34 skipped, 2 xfailed, 1 error | **16**, `sha256 7e5a3a93…` |
| this branch | 11 failed, **6686** passed, 33 skipped, 2 xfailed, 1 error | **12**, `sha256 ecabb0fd…` |

`comm -3` between the sorted node lists:

```
only on main      (4)   only on composed  (0)
```

**Nothing fails on the composed tree that passed on `main`.** Of the four nodes `main` fails:

* three are **genuine repairs** and are the gates `main` is red on — the two OpenAPI inventory pins
  (`test_openapi_boundary_determinism`, `test_openapi_security_production_contract`) and capability
  row 14's missing evidence assertion (`test_no_row_claims_progress_without_an_executable_assertion`);
* one is **not a repair and is not claimed as one**:
  `test_forge_openapi_security_boundary::test_forge_uses_the_declared_sovereign_header_not_a_body_secret`
  fails on `main`'s full run with `assert 429 == 403` — a rate limiter exhausted by an earlier test —
  and **passes in isolation on both trees**. It is a test-isolation artifact whose ordering changed
  when ~200 modules were added, not a security property the queue repaired. Calling it a repair
  would be the exact overclaim this programme exists to avoid.

## 5. Two composition-only defects, and what happened to each

### D1 — pulse 69's finding heading read as a current-state section (repaired)

Pulse 69 inserted `## 0.2.1 The queue does not compose by append — measured by pulse 69` at a
deliberately mid-file anchor. Pulse 64's guard treats **any** `##` heading matching
`measured by pulse <n>` as a current-authoritative-state section and requires those to be
chronological, so in composition this section read as a pulse-69 state section sitting above pulse
32 and the guard failed.

It failed **only in composition**: #880 alone has no such section, and #885 alone has no such guard.
Neither branch could observe it.

Repaired by moving the attribution out of the heading into the section's first line, keeping the
superseded literal verbatim in the body. The measurement is unchanged; only its classification is.

### D2 — pulse 64's reconciliation is not content-preserving (recorded, content restored)

Line-level comparison of every head's register against the composed register: **53 lines** are
absent. Decomposed:

| Head | Lines | Nature |
| --- | --- | --- |
| #863–#866 (stack) | 12–13 each, the **same** paragraph | pulse 47's §0 account of the OpenAPI inventory repair. **Genuinely dropped** by pulse 64's §0 rewrite. |
| #868 | 1 | the `## 13.` heading of pulse 52, renumbered to §16.1 — structural, no content |
| #885 | 1 | the pulse-69 heading normalized in D1 — deliberate, literal preserved |

So the only real loss is **12 lines of pulse 47's §0 summary**, and it is a *register-summary* loss,
not a loss of programme evidence: the same account is carried in full by
`docs/programme/pulses/PULSE-47.md` on the same head (`grep -c 392` → 2).

Restored verbatim in the register's §32 below, additively. Pulse 64's authored §0 is **not** rewritten:
choosing which account of §0 is canonical is an owner decision, and this pulse does not make it.

The committed resolver now **fails closed** on exactly this shape, so no future composition can drop
such a section silently; the composition that produced this branch is reproducible only with the
supersede policy stated explicitly, and the report lists every identifier it overrode.

## 6. Merge order — necessary, and measured

The order is not a preference; it is forced by the numbering.

1. **`#885`** first — its insertion is mid-file, so it composes with anything.
2. **`#880`** next — it supplies the single reconciled copy of pulses 47–64 (§13–§28).
3. **`#863`–`#879`** after it. Their own §13/§16 blocks are then already present and are superseded
   rather than duplicated.
4. **`#881`–`#883`** last — they append §29–§31, which must land after §28 to stay chronological.
5. **`#884` is not in this order.** It is stale: it pins the 392-operation inventory and restores an
   assertion the queue already defines at 415 operations, so merging it would move a pin backwards.

Merging the stack before `#880` instead produces duplicate identifiers and reddens the register guard.
That was measured, not assumed: it is why this branch's first merge step is `#885`, not `#863`.

## 7. What this does not claim

- **No merge was executed.** All 23 Arkadia drafts, 6 Media OS drafts and 10 Farm OS drafts remain
  drafts. Every one is a human decision (GOV-03/GOV-04).
- **This branch supersedes the queue only if a human merges it.** If it merges, #863–#884 become
  obsolete and closing them is a human act; if the individual PRs merge instead, this branch should
  be closed. Both are owner decisions and this pulse does not make either.
- **No deployed environment was contacted.** No deployment, no production data, no credential change,
  no acceptance.
- **`main` is still red** on the two path-filtered gates until something merges. A green composition
  head is a candidate, not a repaired default branch.
- **The product pipelines are still broken** (#20, #14 unmerged). Nothing here touches them.
- **`#884`'s one unique contribution** — de-duplicating the composed-operation count literal into one
  file — is **not** carried by this branch. It is worth having and is a separate bounded slice.

## 8. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
**PULSE:** 70
**SANDBOX:** fresh session; three repositories re-read before any mutation
**DELIVERABLE:** Arkadia One (Deliverable 1) — integration candidate for the whole queue
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `3716ef77bebfd3b60b75a3745cc0af6b1e96f634`
**FINAL SHA:** this branch's head (recorded in the PR; the register cannot contain its own hash)
**BOUNDED MOVE:** compose the 22-head queue into one tree with a resolution class that is keyed on
section identity, and measure whether the result passes the programme's own gates.
**IMPLEMENTATION:** `section_union` / `resolve_section_conflicts` in
`scripts/programme_queue_composition.py` with a fail-closed default and a stated supersede policy;
seven new controls; the composed tree with the register serialized to one section per pulse.
**TESTS:** composition guard **21 passed**; register guard **12 passed**; the two previously-red gates
**95 passed**; full suite composed **12 nodes** vs `main` **16 nodes**, zero introduced.
**CI:** read at `fdbab494` — 14 `success`, 6 `pending`, 1 `skipped`, 2 `failure`, both
`N-ATLAS external beta validation` (`beta-beta-01-english`, `bundle-beta-evidence`). See §9.
**PR:** draft, this branch, base `main`.
**EVIDENCE:** `docs/programme/evidence/pulse-70/` — `composition.json`, `composition.md`,
`merge-steps.txt`, `pairwise-conflicts.txt`, `main-failing-nodes.txt`, `composed-failing-nodes.txt`.
**GATES CLOSED:** none.
**GATES OPEN:** G5 UNKNOWN at head; G6 advanced (the queue is now a single mergeable candidate);
G7/G8/G9/G10 open; CONTRACT-01/02 unratified.
**BLOCKERS:** human merges (23 Arkadia drafts, media #20, farm #14, and this branch or the queue);
contract ratification; the §0 canonical-account decision (D2); `#884`'s re-slice.
**NEXT PULSE:** re-slice `#884`'s unique contribution — one pinned count literal instead of two —
onto this branch, and read this branch's CI. Do not open a competing composition.
**AUTHORITY REQUIRED:** every merge; the D2 owner decision; ratification; any deployment or
commissioning act.
**STATUS:** COMPLETE (the bounded move landed on a branch, tested, with controls). Not merged, not
deployed, not accepted.

## 9. CI read at this head

Read at `fdbab494`, not inferred: **14 `success`, 6 `pending`, 1 `skipped`, 2 `failure`**.

Both failures are the `N-ATLAS external beta validation` workflow (`beta-beta-01-english`,
`bundle-beta-evidence`), and the failing step reports `RUN_FAILED` with
`reason: external runtime did not return usable inference`. That is the live external provider, which
this register has classified since pulse 05 as a property of the provider and never evidence about the
tree. Two independent observations support that classification rather than assuming it:

* the sibling head `#884` (`3350e2b0`) carried `native-arkadia-golden-workflow: failure` at the same
time while its `beta-*` checks passed — the same external dependency failing on a different head;
* `#883` (`6782ef5a`) passed all four of those checks, so the workflow is not broken by content.

**G5 therefore reads `NOT ATTRIBUTABLE` for those two checks and `success` for the fourteen that judge
the tree.** This pulse does not claim the branch is green.
