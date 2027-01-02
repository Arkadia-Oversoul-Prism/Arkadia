# QUEUE-COMPOSITION-01 — the queue is not a stack, and it does not compose as it stands

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Measured by:** pulse 69, 2026-12-31, at `main` `3716ef77bebfd3b60b75a3745cc0af6b1e96f634`
**Decision owner:** the repository owner. Nothing here is a merge, an acceptance or a deployment.

## 1. The question

The programme opens one pull request per pulse. At this pulse start, Arkadia carries **22 open drafts**
(#863–#884), `church-media-os` **6** (#20–#25) and `rhema-farm-os` **10** (#14–#23), and every one of
them is a draft that a human has not merged. Thirty-eight heads of unmerged work is not a queue; it is
a set of claims about a tree that has never existed.

The question the programme could not answer was the one that decides everything downstream:

> If these heads were merged, in some order, would the result be a tree that passes its own gates?

Pulse 46 and pulse 67 both recommended "composing the queue" as the next move. Pulse 68 discovered
that the composition had already happened and that the *measurement* had not. This record is that
measurement.

## 2. The instrument

`scripts/programme_queue_composition.py` merges an ordered sequence of refs onto a base in a
throw-away detached worktree and reports, per step, whether git merged it. It never pushes, never
touches the caller's working tree, and holds no credential.

It can resolve exactly one class of conflict: a path the caller **allowlists** whose incoming side is
the merge base *plus a tail*. That is the only shape where "apply the incoming change" is literally
"append the tail", so no guess is made about the tree it lands on. A mid-file edit, a deletion, or an
unlisted path is reported and the step is aborted, restoring the tree it was given.

The guards are `tests/test_programme_queue_composition.py` (**14 nodes**), built on real git
repositories rather than mocks. Two of them are the reason to trust the instrument: a conflict on an
unlisted path is never resolved, and an allowlisted path that was **edited rather than appended** is
also never resolved. A third pins the shape the resolver's own first design got wrong (§4).

## 3. What the queue looks like (measured, not assumed)

| Shape | Heads | Evidence |
| --- | --- | --- |
| a four-head stack | `#863` → `#864` → `#865` → `#866` | each one's `baseRefName` is its predecessor's branch |
| eighteen independent heads off `main` | `#867`–`#884` | `git merge-base main <head>` is `3716ef77` for every one |

File overlap across the 22 heads: the register is touched by **22**, the OpenAPI boundary tests by
**5**, the foundation capability matrix by **5**, `tests/fixtures/openapi_auth_boundaries.json` by **4**.

## 4. The result

### 4.1 A naive sequential merge fails, and one file is the whole reason

Merging all 22 heads in pulse order with no help: **18 of 22 conflict**. Every conflicted file in every
one of those 18 steps is `docs/programme/ARK-ECOSYSTEM-001-REGISTER.md`, and for 17 of them it is the
*only* conflicted file.

The cause is structural. Every pulse since 47 records its authoritative state by appending a block at
end-of-file — `@@ -1228,0 +1229,N @@` in all 22 heads. Two insertions at one position are mutually
exclusive, so each pair conflicts even though each branch is individually mergeable against `main`.
The programme's durable-memory file is the single paragraph that prevents the programme's work from
integrating.

### 4.2 With the append-union, 21 of 22 compose — and the tree is **not** green

| Measurement | Result |
| --- | --- |
| steps composing | **21 of 22**; only `#884` remains unresolved |
| the three gates `main` is red on, run on the composed tree | **95 passed** |
| full suite, composed tree | **16 failed, 6666 passed, 34 skipped, 2 xfailed, 1 error** |
| full suite, `main` `3716ef77` | **14 failed, 6451 passed, 33 skipped, 2 xfailed, 1 error** |

Node identity, not counts (`evidence/pulse-69/full-suite-node-sets.md`):

- **3 nodes fail on `main` and pass in the composition** — the two OpenAPI boundary nodes and the
  foundation-matrix node. The queue repairs `main`'s red gates on its own.
- **5 nodes pass on `main` and fail in the composition** — all five in
  `tests/test_programme_register_structure.py`, which **does not exist on `main`**.

So the honest answer to §1 is: **the queue does not compose as it stands.** It repairs three gates
and reddens five nodes, and the two facts have different owners.

### 4.3 Finding A — `#880` adds a guard and, in the same head, the content that violates it

`#880` (pulse 64) introduces `tests/test_programme_register_structure.py`, whose nodes include
`test_no_new_duplicate_heading_identifiers`, `test_each_pulse_is_reported_by_at_most_one_section` and
`test_known_duplicates_are_exactly_the_measured_set`. Its own 1,186-line register append also
reproduces pulses 47–63's authoritative-state blocks: `pr/880`'s register blob carries a `pulse 47`
heading while `main` and `pr/879` carry none, and `git log -S` on the composed tree attributes the
second copy to `c5eb6717` (pulse 64).

Measured consequence: on `main` + `#880` alone the guard passes — **12 passed**. Composed with
#863–#883 it fails on **5 nodes**, because at that point each of the 17 blocks exists twice
(`evidence/pulse-69/register-duplication.md`).

This is a composition-only defect in the strict sense: the head that would have to observe it cannot,
because the duplication it carries is only visible once its siblings are present. It is the same class
already recorded in this repository for content-derived gate domains — *a branch cannot validate a
change whose effect is a function of the other branches*.

### 4.4 Finding B — `#884` is stale, and merging it would move a pin backwards

`#884` raises the composed-operation inventory from `392` to `399` and restores
`test_a_documented_recovery_procedure_is_executed`. Both repairs are **already present in the queue**:
the composed tree pins **415** operations and defines that assertion at
`tests/test_arkadia_one_foundation_acceptance.py:329`, because pulses 47–67 added platform operations
after #884's base was measured. That is also why #884 conflicts on those two test files as well as on
the register: it is not a merge accident, it is a content divergence.

`#884`'s one remaining unique contribution is de-duplicating the count literal into a single file. That
is worth having, and it cannot be had by merging `#884` as it stands.

## 5. The measured merge order

Derived, not preferred:

1. **`#863` → `#866`, first, in stack order.** Each head in the stack carries a mid-file insertion
   (13 lines after §0.0) as well as its appended block, so an incoming stack head is *not* a pure
   end-of-file append and the resolver correctly refuses it. Measured by reversing the order: the
   eighteen siblings still union, the four stack heads do not
   (`evidence/pulse-69/reversed-order.md`). The stack must land before the siblings, because once a
   sibling is in, the stack head arrives as incoming and cannot be resolved.
2. **`#867`–`#883` afterwards, in any order** — all 17 union cleanly against the register.
3. **`#884` is not in this order.** It conflicts on three files and its two repairs are subsumed.

Steps 1 and 2 leave five failing nodes (§4.3). **The order is necessary, not sufficient:** the queue
needs `#880`'s register duplication removed before the composed tree is green, and that is a change
to `#880`'s own head, decided by the owner.

## 6. What this record does not claim

- **No merge, no deployment, no production data, no credential change, no acceptance.** The
  composition happened in `/tmp`, in a detached worktree, and was deleted.
- **A clean merge is not a green tree.** This record only makes the distinction usable; it does not
  collapse it. §4.2 is the green-tree measurement, and it is red.
- **The product repositories were not composed.** `church-media-os` (6 heads) and `rhema-farm-os`
  (10 heads) are single-repository queues of the same shape and are the obvious next application of
  this instrument; measuring them is a separate bounded move.
- **Which line supersedes which remains the owner's decision.** This record measures a tree; it does
  not choose a programme direction.
- **The durable fix is not in this pulse.** Making per-pulse register entries append-only (one file
  per pulse, or a generated index) removes the conflict class instead of resolving it. That changes
  what the register is, so it needs an owner decision and its own bounded move.

## 7. The next eligible bounded move

**Remove the duplication `#880` carries in the register, so the composed queue is green before it is
merged** — a change to `#880`'s head (or a composition repair of it), gated by
`tests/test_programme_register_structure.py`, measured with this instrument, and re-measured for the
five nodes in §4.3. Then `#884` is either closed as subsumed or re-cut as the de-duplication alone.

Both are human-gated in their execution (merge), but the engineering is available and is not blocked
on any credential or provider.

---

## 8. Re-measured by pulse 114, 2027-01-02 — a different queue, and a different defect

Sections 1–7 above were measured by pulse 69 at `main` `3716ef77` against the queue #863–#884. That
queue no longer exists: those heads were merged or closed by a human. This section supersedes them
where they disagree and is appended at end-of-file so it composes by union.

**Base:** `main` `c49f6e6dd1e72d6aa4fa59670efc06942353ed4e`. **Queue:** 12 open drafts (#924–#936).

### 8.1 The defect has changed shape

Pulse 69's defect was *composability*: two pulses appending at one anchor cannot both merge. That
class is still present and still resolved by `--resolve-append` — it is step D of the evidence file and
it still fails closed when the allowlist is withheld.

The current defect is upstream of it. `main` **has not imported since `059d01af`**: `record_event` in
`solspire/platform_workspace_router.py` (line 1554) lost its `except WorkspaceError` clause, so the
next decorator sits inside the `try` body. Twelve heads were then opened against that base, six of them
surrounding the same clause, and **none was proven landable**. A queue of unproven heads on a tree that
cannot parse is not a merge-order problem; it is an unadjudicated set.

The gate was not absent, and this is the part worth keeping: `boot-syntax.yml` ran on the push to
`main` and failed at `059d01af`, `52bbb2e7` and `3a44a6ed`. PR #917 merged anyway, with 13 of 19 checks
red, because `main` carries no required checks and no ruleset. **A red gate that does not block is a
report, not a gate** — the same distinction §2 makes about "a clean merge is not a green tree".

### 8.2 The adjudication (measured, not argued)

Only one head is fully green, and it is the composition of the repairs rather than any single one:

| PR | Head | `success` | `failure` | Disposition |
| --- | --- | --- | --- | --- |
| **#933** | `0d0610a3` | **24** | **0** | **LANDABLE — merge this** |
| #929 | `0a544730` | 20 | 3 | subsumed by #933 (revert of the EVENT break) |
| #932 | `a20ff8e3` | 18 | 2 | **follow-on, and mis-based** — see 8.3 |
| #928 | `fe0109a1` | 17 | 3 | subsumed by #933 |
| #930 | `86694c17` | 13 | 3 | follow-on capability (EVENT read) |
| #936 | `2bcc9560` | 11 | 5 | independent; **import-caused reds only** |
| #927 | `bcd40b6b` | 10 | 5 | subsumed by #933 |
| #931 | `bfaf2701` | 10 | 3 | **subsumed** — #933 succeeds both proof legs, #931 fails both |
| #934 / #935 | `3caa0298` / `591fff64` | 8 / 8 | 0 / 0 | independent, green |
| #924 | `1c8c236a` | 7 | 0 | diagnostic record; independent |
| #926 | `7b0193e1` | 4 | 2 | independent, **2 failures unexplained by the break** |

Classification of the reds is by the **reference set**: the 12 checks that fail on `main`'s own broken
tree at `059d01af`. #936's five (`test`, `boot-syntax`, `console-contract`, `stellar-contract`,
`posture-currency`) are all inside it; #927's five, #928/#929/#930's three and #932's
`adapter-conformance` likewise. #926's two are outside it — `bundle-beta-evidence` and
`beta-beta-02-hausa` — and are recorded as **unexplained**, not as #926 defects.

### 8.3 A merge is not a landing, and a stack is how that happens

`#932`'s base is `feat/event-read-surface-01` — a **pull-request head**, not `main`. With squash
merges and no protection, that is the shape that orphaned the #910/#911/#913 stack: each merged into
its parent *branch*, and none of the three merge commits was an ancestor of `main`. `#932` composes
cleanly onto the repair (§8.4, run C) — so it is recoverable — but it must be **re-targeted to `main`**
after the repair lands. Merging it as-is repeats a defect the programme has already paid for once.

### 8.4 Composition, re-measured with the §2 instrument

| Run | Sequence | Result |
| --- | --- | --- |
| A | `#933` | CLEAN |
| B | `#933, #931, #936, #935, #934, #926, #924` | all compose; 4 × `RESOLVED_APPEND_ONLY` on the register |
| C | `#933, #930, #932` | CLEAN — the stacked pair re-targets cleanly |
| D | `#933, #936` **without** `--resolve-append` | **UNRESOLVED** on the register |

D is the reason B is evidence rather than a permissive answer. As §2 requires: **a clean merge is not
a green tree.** Only run A's tree was test-executed (twice, §8.5); B and C were not, and this section
does not claim they were.

### 8.5 The landable unit, proven on its own tree

| Tree | Full suite | Distinct `FAILED`/`ERROR` nodes |
| --- | --- | --- |
| `main` `c49f6e6d` | 121 failed, 6136 passed, 190 errors | **306** |
| `#933` `0d0610a3` | 11 failed, 7056 passed, 1 error | **12** |

By node identity: **294 repaired, 0 introduced**. All 12 survivors are also in `main`'s set; their
causes are the CE-01 `weaver.autonomy` collision, the absent `web/arkadia_console/node_modules/typescript`,
and one pre-existing Firebase pin. A repaired import boundary is not a green suite and is not claimed
as one.

### 8.6 What §8 does not claim

- **No merge, no deployment, no data mutation, no credential change, no acceptance.**
- **No gate closed.** G5 for `main` remains FAIL until #933 merges.
- **No thirteenth repair.** The queue already carried the correct one; a competitor would have deepened
  the deadlock this section resolves.
- **No merge order imposed beyond step 1.** Runs B and C prove the remainder *composes*; they do not
  prove it is correct, and the ordering of the follow-ons stays the owner's decision.
- **The register on `main` remains seventeen pulses behind.** That is pulse 105's named next move and is
  deferred here by rank (directive §F), not dropped.
