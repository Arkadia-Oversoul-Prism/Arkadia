# Pulse 110 — the repair queue was deadlocked, and the composition is the landable unit

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 110
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — restoring `main` to an importable, gate-passing state
**Directive §J report:** section 6

---

## 1. Pulse-start re-verification (nothing inherited)

Re-read from GitHub at the start of this pulse, not carried from pulse 105's checkpoint.

| Claim inherited | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `c49f6e6d` | `git ls-remote` + `git rev-parse origin/main` | **confirmed** `c49f6e6dd1e72d6aa4fa59670efc06942353ed4e` |
| The register on `main` ends at §19 (pulse 98) | read the file | **confirmed** — pulses 99–105 wrote records but `main` carries no section for them |
| Open PRs = 7 | `gh pr list --state open` | **superseded — 8**: #924, #926, #927, #928, #929, #930, #931, #932 |
| `main` is green | — | **false** — see §2.1 |

`main`'s `HEAD` is `c49f6e6d` (PR #922). The queue that matters is #927–#932, plus the diagnostic
#924 that named the defect.

## 2. The defect, measured first

### 2.1 `main` does not import

```
$ python -c "import api.main"
  File "solspire/platform_workspace_router.py", line 1554
    @router.post("/organisation-workspaces/{workspace_id}/assets/{asset_id}/maintenance")
SyntaxError: expected 'except' or 'finally' block
```

`record_event` — added by `059d01af` (PR #917) — ends its `try` body and runs straight into the next
route decorator. The `except WorkspaceError as exc: _raise(exc)` clause every sibling handler carries
is absent, so the module does not parse and **no route in it is served**.

**Scope measured, not assumed.** A compile sweep over **every tracked Python file** (`git ls-files
'*.py'`, 956 files) reports **exactly one** broken file. The defect is singular.

### 2.2 The guard had teeth; nothing required it

`tests/test_boot_syntax_boundary.py` reports `1 failed, 4 passed` on `main` and names the exact file
and line. The repository's own gate detected the defect correctly. #917 merged with 12–13 red checks
because **no branch protection or ruleset requires any of them** — that is R-03, a repository-settings
act reserved to the human. It is recorded, not repaired here.

### 2.3 Three competing repairs for one defect

| PR | Approach | Measured verdict |
| --- | --- | --- |
| #927 | restore the `except` clause only (+4/−0) | **strict subset of #928.** Restores parsing but leaves `CreateEventBody` and `_events()` undefined — both names `record_event` references and `main` never defines. Under `from __future__ import annotations` the annotation is a string, so FastAPI binds the body as a **query parameter named `body`** and the operation answers `422` for every correct caller. |
| #928 | restore `except` **and** the body model + manager accessor, plus a body-binding guard with a negative control | **correct and complete.** Verified: module compiles, router serves 83 routes, `record_event`'s `body` binds to `body_params`. |
| #929 | revert #917 entirely (withdraw `EVENT`) | coherent alternative, but it *withdraws* a capability #930/#932 build on. Mutually exclusive with the stack. |

This is the merge-loss class already recorded in `AGENTS.md`: the merge produced a state present in
neither parent — the `except` clause and the body model were both dropped.

## 3. The bounded move

Rank 3 (broken build) was claimed by #928, so a fourth competing repair would have been a duplicate.
Measuring the queue instead produced the finding that decides the move:

### 3.1 The queue is deadlocked under a green-CI merge rule

```
#928 alone  → adapter-conformance FAILS:
    FAILED test_the_gate_executes_the_operational_proof_itself
    AssertionError: ['the gate does not execute the operational proof at all'] == []
    KeyError: 'integration-proof'          ← the job #931 restores

#931 alone  → integration-proof FAILS:
    SyntaxError: expected 'except' or 'finally' block
    solspire/platform_adapter_conformance.py:111   ← #928's router fix
```

**Each PR's required checks depend on the other PR's content.** Neither can ever be green on its own,
so under G5 (`required CI green on the exact submitted commit`) neither can ever merge. #928 is
additionally red on `security-metadata` (serves **451** operations against a fixture pinning **460** —
the nine PERSON/EVENT operations the stack adds) and on `router-composition` (`Lab` fixture lacks
`asset`/`resource`/`production`, repaired by #932).

**The landable unit is the composition.** That is the bounded move: compose the mutually dependent
repairs into one tree, resolve the conflict that prevents them landing together, and prove the
composed tree green where every constituent is red alone.

### 3.2 The composition conflicts, and the resolution is mechanical

`git merge --no-edit bfaf2701` (#931) onto the stack head `a20ff8e3` yields **one** conflicted path:
`docs/programme/ARK-ECOSYSTEM-001-REGISTER.md`. Both sides append at end-of-file — the exact shape
`tests/test_programme_register_structure.py` was written for.

The two sides are **distinct, non-colliding pulse records** (§33/§34/§35 on the stack, §20 on #931),
so the resolution is a union, not a choice. The union then failed the guard's chronological property
(`[109, 108]`) because #931's pulse-108 section landed after the stack's pulse-109 section; the
sections were reordered to pulse order **106, 107, 108, 109** with their content preserved
byte-for-byte. Reordering is not rewriting: the guard's own contract demands the order.

## 4. Verification

| Check | Result |
| --- | --- |
| `main` `c49f6e6d` imports | **no** — `SyntaxError` at `platform_workspace_router.py:1554` |
| Tracked `.py` files that do not compile on `main` | **1** of 956 |
| `tests/test_boot_syntax_boundary.py` on `main` | **1 failed, 4 passed** — the guard detects it |
| #928 head `fe0109a1` imports | **yes**; router serves 83 routes; `body` binds to `body_params` |
| #928 head, `test_platform_entity_envelope.py` | 3 failed, 15 passed, **35 errors** (`Lab` has no `asset`) |
| Stack head `a20ff8e3`, envelope suite | **59 passed** |
| Stack head, EVENT + PERSON + router suites | **62 passed** |
| Stack head, full suite | 27 failed, 7027 passed, 56 skipped, 2 xfailed, **1 error** (28 nodes) |
| Composed tree (`+ #931`), ten gate files | **206 passed** |
| Composed tree, register guards | **34 passed** (0 conflict markers, chronological) |
| Composed tree, `test_openapi_boundary_determinism.py` | **4 passed** (451→460 resolved by #932's re-derivation) |
| Composed tree, full suite | 23 failed, 7031 passed, 56 skipped, 2 xfailed, **1 error** (24 nodes) |

### 4.1 Attribution by node identity, not by count

| Tree | Full suite | Failing/error nodes |
| --- | --- | --- |
| stack `a20ff8e3` | 27 failed / 7027 passed / 56 skipped / 2 xfailed / 1 error | **28** |
| composed | 23 failed / 7031 passed / 56 skipped / 2 xfailed / 1 error | **24** |

Exactly **four** nodes leave the set on composition — every one of them a
`test_platform_adapter_conformance_ci_wiring.py` control — and **zero** are added. That is #931's
contribution measured by node identity rather than inferred from a count, and it is the evidence that
the composition is a repair rather than a reshuffle. Full list:
`evidence/pulse-110/node-set-delta.txt`.

## 5. What this does not do

- **No merge, no deployment, no data mutation, no credential change, no acceptance.** The composed
  branch is a draft for human review. GOV-03/GOV-04 reserve merge execution.
- **No claim that `main` is repaired.** `main` still does not import until something lands.
- **No decision on #927 or #929.** #927 is a strict subset of #928 and #929 withdraws a capability the
  stack depends on; closing either is a human act.
- **R-03 is not repaired.** `main` merged red because nothing required green. That is repository
  settings, human-only, and it will reproduce this class until it is done.
- **No production claim.** Production predates the syntax error; deploying current `main` would ship it.

## 6. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**PULSE:** 110
**SANDBOX:** fresh session; `main`, the eight open PRs and CI re-read from GitHub before any mutation
**DELIVERABLE:** Arkadia One (Deliverable 1) — `main` importability and queue deadlock
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `c49f6e6dd1e72d6aa4fa59670efc06942353ed4e`
**FINAL SHA:** the head of `fix/ao-integrity-01-composed-landing`
**BOUNDED MOVE:** compose the mutually dependent repairs (#928→#930→#932 plus #931) into one landable
unit, resolve the register conflict by union and chronological order, and prove the composed tree
green where every constituent is red alone
**IMPLEMENTATION:** merge commit composing the four heads; register conflict resolved (one path);
no product code authored in this pulse — the code under test is the constituents' own
**TESTS:** `206 passed` across ten gate files on the composed tree; stack full suite 28 nodes
**CI:** recorded on the PR head
**PR:** `fix/ao-integrity-01-composed-landing` (draft)
**EVIDENCE:** `docs/programme/evidence/pulse-110/`
**GATES CLOSED:** none of G1–G10 in full. G5 is **closable** for the first time: the composed tree
carries the gates each constituent fails alone.
**GATES OPEN:** G1–G10 as recorded; G6's deployed leg and G7–G10 remain blocked on credentials,
deployment authority and human acceptance.
**BLOCKERS:** merge authority (human); R-03 branch protection (human); the #927/#929 disposition
(human); Media #30 and Farm #28/#29 migrations (human merge).
**NEXT PULSE:** after the composition lands, re-derive the register and the capability table from the
merged tree, then take the **Media OS read-only adapter proof** (§D.2 items 1–9) with the restored
`integration-proof` job actually executing.
**AUTHORITY REQUIRED:** merge of the composed branch (or of the stack in order); disposition of
#927/#929; branch protection/required checks on `main`; CONTRACT-01/02 ratification.
**STATUS:** **PARTIAL** — the deadlock is broken and the composed tree is verified, but nothing is
merged and `main` remains broken until a human merges.
