# PULSE-43 — the eight-open-head queue composes, measured rather than assumed

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Deliverable:** Arkadia One (universal operating foundation) — durable record and integration review
**Date:** 2026-12-29
**Base revision:** `Arkadia-Oversoul-Prism/Arkadia` `main` `accd44b8a0afc6b77dcfea59171c41251bb1ce29`
(re-read with `git fetch` + `git rev-parse origin/main` at pulse start)
**Branch:** `prog/pulse-43-queue-composition-01`
**Authority:** none exercised. No merge, no deployment, no production mutation, no credential
change, no acceptance.

---

## 0. Pulse-start re-verification

Every inherited claim was re-measured from GitHub before any work.

| Claim inherited from pulse 42 | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `accd44b8` | `git fetch`, `git rev-parse origin/main` | **confirmed** — unchanged |
| Arkadia holds 7 open drafts (#851–#857) | `gh pr list --state open` | **advanced** — **8** (#851–#858); #858 merged nothing, it was opened after pulse 42's record |
| `main` is green except one `cancelled` check | `commits/accd44b8…/check-runs` (full 40-char SHA) | **confirmed** — 14 `success`, 1 `skipped`, 1 **`cancelled`** (`production-read-only-probe`) |
| Media OS `main` = `df3dd60d`, 1 draft (#20) | `git ls-remote`, `gh pr list` | **confirmed** |
| Farm OS `main` = `f8e10472`, 1 draft (#14) | same | **confirmed** |
| Pulse 42's next move: "compose the seven-draft queue into one exact head" | re-read from its record | **taken**, with the count corrected to eight |

`main` had not moved since pulse 42, so nothing in that record was contradicted. The queue grew by
one because pulse 42's own branch is a member of it.

## 1. Move selection

Directive §F ranking applied to the measured blockers:

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Credential **write** (F-1) and **read** (F-1b) authorization | **No** — implemented and green on #852/#856; duplicating them is forbidden |
| 2 | Dependency/composition integrity of the open queue | **Yes — taken** |
| 3 | Both product `main`s red | **No** — repairs green and unmerged on `church-media-os` #20 and `rhema-farm-os` #14; not this pulse's lane |
| 3 | `main`'s `production-read-only-probe` check `cancelled` | **No** — repaired on #858, awaiting human merge |
| 4 | Eight of ten universal entities have no contract | Needs contract ratification (human) |
| 7 | Product acceptance suites tied to the domain lists | Larger than one pulse |
| 8 | Adapter runbook / platform recovery procedure (G8) | Eligible, but ranked below composition |

Rank 2 was selected. Eight consecutive pulses have recorded the same defect — *the programme record
lives on unmerged branches, so `main`'s register is not the programme's current state* (§0.7.2 of
the register says it, and pulses 31 and 32 said it before that) — and nobody had measured whether
the queue composes. Every one of the eight drafts is green **against the tree it was built on**;
none of them can be green against the other seven, because a pull request cannot observe a
composition. That is the class this repository has already paid for twice: pulses 37 and 38 each
found a hand-resolved merge that discarded files its own branch carried.

## 2. The bounded move

**Compose the eight open heads into one exact head, resolve only what genuinely conflicts, and
measure the composed tree.**

Order was derived from the stack relationships, not chosen: #856's base is #852's head
(`a4870a0a`) and #857's base is #855's head (`7f6f8195`), so those pairs are ordered by
construction. The remaining heads all share base `accd44b8`.

```text
1  8770f94c  #851 sec/execution-authority-gate                     clean
2  a4870a0a  #852 security/credential-route-authorization-01        clean
3  aded31ad  #856 security/credential-read-authorization-01         CONFLICT (test docstring)
4  7f6f8195  #855 feat/platform-audit-trail-read-01                CONFLICT (register, test docstring)
5  c8ce1c91  #857 feat/platform-project-entity-01                  clean
6  f16a686c  #853 prog/pulse-37-mediaos-merge-loss-restoration-01   CONFLICT (register)
7  eb9a1fdd  #854 prog/pulse-38-farmos-build-recovery-01            CONFLICT (register)
8  84df8e28  #858 fix/runtime-probe-verdict-budget-01               CONFLICT (register)
```

### 2.1 What conflicted, and what the conflict actually meant

Only two paths conflicted across the whole queue.

**`tests/test_openapi_boundary_determinism.py`** — two additive conflicts, both in the module
docstring's adjudication history (the paragraph that records *why* each operation-count step
exists). HEAD carried `389 -> 390` (Arkana thread deletion) and #856 carried the F-1b
reclassification paragraph; #855 then carried `390 -> 392` (audit-trail read surface). Both were
kept, in pulse order. #857 merged cleanly and supplied `392 -> 399` (universal Project entity) with
its own `len(live) == 399` assertion, so the composed history has no gap:
**390 → 392 → 399**.

**`tests/fixtures/openapi_auth_boundaries.json` did not conflict** even though four PRs (#852,
#855, #856, #857) modify it. #856 reclassifies four existing keys in place, #855 adds two
operations, #857 adds seven — disjoint regions. Textual clean-ness is not semantic correctness, so
the composed test was run: `drift == {}` over **399** operations, i.e. every reclassification and
every addition is consistent with the composed app.

**`docs/programme/ARK-ECOSYSTEM-001-REGISTER.md`** — 7 of 8 PRs append their own section to it, so
it conflicts at the same anchors every time. Resolution rule: **every author's section is carried
verbatim, in pulse order, and nothing is renumbered or rewritten.** The sections were extracted from
each branch's own blob by heading (`git show <sha>:docs/...` + heading match) and concatenated, so
no author's prose passed through a retyping step. The pre-existing file already carries colliding
section numbers (§0.4 twice, §10.5 twice); the collisions were preserved, because renumbering
another pulse's record rewrites provenance.

## 3. Observed results

| Measurement | Result |
| --- | --- |
| Full suite, composed head | **11 failed, 6419 passed, 34 skipped, 2 xfailed, 1 error** in 429.75s |
| Failing/error node set, composed head | **12 nodes**, `sha256 650b48ac…` |
| Same node set, `main` `accd44b8`, same environment | **12 nodes**, `sha256 650b48ac…` — `comm -3` **empty** |
| Contended platform + security suites, composed | **158 passed, 1 skipped** |
| Wiring/gate suites (11 files, incl. gate-filter selection) | **492 passed** |
| `tests/architecture` | **11 passed** |
| `python -m py_compile api/main.py` | OK (file unchanged by this composition, 2600 lines, budget test green) |
| OpenAPI boundary inventory, composed app | **399** operations pinned, assertion matches, no drift |
| CP10 boundary judge over all 65 changed paths | **PASS** |

**The `+73` is fully attributed.** `--collect-only` per file on both trees: new files contribute
24 (`test_credential_route_authorization`), 13 (`test_credential_read_authorization`),
15 (`test_platform_project_entity`), 6 (`test_production_runtime_probe_budget`), plus `+15` in
`test_arkadia_one_foundation_acceptance` = **73**. Nothing is unattributed.

**Zero regression, attributed by node identity.** The 12 nodes are pre-existing and
environment-scoped: ten `test_mission_lifecycle_adapter_contract` nodes (no
`web/arkadia_console/node_modules/typescript` here), one living-gate node, and the
sovereign-reserved CE-01 `weaver.autonomy` collection error. The `sha256` is identical to the value
pulse 42 independently recorded at the same `main` revision, which makes this a second reproduction
rather than a coincidence.

## 4. Controls

| Control | What was done | Outcome |
| --- | --- | --- |
| NC-1 (the pin is load-bearing) | composed tree, `openapi_auth_boundaries.json` reverted to `main`'s blob (390 ops) while the code served 399 | **1 failed, 3 passed** — exactly `test_every_composed_operation_keeps_its_adjudicated_boundary`; restored byte-identically (`sha256 8a4a21e3…`) → **4 passed** |
| NC-2 (the security lane survives composition) | composed `test_credential_read_authorization.py` dropped into `main`'s worktree | **10 failed, 3 passed** — the anonymous credential reads are still allowed there; the same 13 nodes pass on the composed head |

NC-2 is the merge-loss check this repository has needed after the fact twice before (pulses 37, 38),
performed here *before* the merge. A composition that merely *contains* #856's diff without its
behaviour would fail it; the composed head does not.

## 5. Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 Architecture | PARTIAL | PARTIAL — unchanged; no new layer edge, `api/main.py` untouched |
| G2 Implementation | PARTIAL | PARTIAL — unchanged (no capability added by this pulse) |
| G3 Security | PARTIAL, open | PARTIAL, **evidenced** — F-1/F-1b are proven to survive composition (NC-2), which was not previously measured |
| G4 Testing | PARTIAL | PARTIAL, **advanced** — the composed tree has a measured, attributed fingerprint |
| G5 CI | green at `main` except one `cancelled` | **UNKNOWN at this head** until its own checks are read (§7) |
| G6 Integration | PARTIAL | PARTIAL — unchanged; the deployed leg stays open |
| G7 / G8 / G9 / G10 | OPEN | OPEN — no authorised identity, no runbook, no acceptance, no deployment |

**No programme gate was closed.** A composition is integration *review*; it is not an integration
proof and it is not an acceptance.

## 6. What this pulse did NOT establish

- **It does not make `main` current.** The composed head is a branch. Until a human merges it,
  `main`'s register still stops at `PULSE-35.md` and its six pulse records remain unmerged.
- **It does not merge anything, and it does not replace the eight drafts.** Each remains an
  independent candidate with its own review; the composition is evidence for the reviewer, not a
  substitute for review. Merge order and merge execution are human-only.
- **It does not prove the eight PRs are individually correct.** It proves they do not contradict
  each other on the paths where they overlap, and that the union passes the guards that exist.
- **It does not exercise the deployed origin.** G6's deployed leg is unmeasured for both products;
  no authorised identity exercised a product workflow (G7).

## 7. CI

Pushed after this record is committed; the checks are read at the exact head afterwards and
recorded in the pull request. G5 is **UNKNOWN** until then — a local suite is not CI evidence.

## 8. Section J report

```text
PROGRAMME:  Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
PULSE:      43
SANDBOX:    fresh OpenHands sandbox, 2026-12-29
DELIVERABLE: Arkadia One — durable programme record and integration review
REPOSITORY: Arkadia-Oversoul-Prism/Arkadia
BASE SHA:   accd44b8a0afc6b77dcfea59171c41251bb1ce29
FINAL SHA:  this branch head (recorded in the pull request)
BOUNDED MOVE: compose the eight open heads (#851-#858) into one exact head, resolve only the
            genuine conflicts, and measure the composed tree
IMPLEMENTATION: no product code written; two conflicted paths resolved (the boundary test's
            adjudication docstring, union in pulse order; the programme register, every author's
            section carried verbatim in pulse order); docs/programme/pulses/PULSE-43.md;
            docs/programme/evidence/pulse-43/; register sections 0.8 and 10.7
TESTS:      composed full suite 11F/6419P/1E; node-set sha256 identical to main (comm -3 empty);
            contended suites 158P/1S; wiring suites 492P; architecture 11P; CP10 judge PASS;
            NC-1 1F/3P -> restored 4P; NC-2 10F/3P on main, 13P on the composed head
CI:         none at this head yet - pushed after recording (G5 UNKNOWN)
PR:         this branch opens a draft; merge is human-only
EVIDENCE:   docs/programme/evidence/pulse-43/
GATES CLOSED: none in the programme's vocabulary
GATES OPEN: G5 (no exact-head CI yet), G6 deployed leg, G7, G8, G9, G10;
            CONTRACT-01/02 unratified
BLOCKERS:   human merge of the queue (8 drafts) and of this composition; contract ratification;
            deployment authority for G6; an authorised identity for G7
NEXT PULSE: the adapter runbook and platform recovery procedure (G8) - rank 8, no owner, no
            dependency, and the last capability-shaped gate that repository work alone can close
AUTHORITY REQUIRED: merge decisions on #851-#858 and this branch; ratification of CONTRACT-01/02;
            deployment and acceptance; any decision on non-human caller identity or rate limits
STATUS:     COMPLETE (bounded move), programme not complete
```
