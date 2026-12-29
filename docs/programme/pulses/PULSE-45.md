# PULSE-45 — the composition carried a dormant guard, and the naive merge resolution reddens `main`

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Deliverable:** Arkadia One (Deliverable 1) — verification integrity and durable programme record
**Date:** 2026-12-29
**Base revision:** `Arkadia-Oversoul-Prism/Arkadia` `main`
`accd44b8a0afc6b77dcfea59171c41251bb1ce29` (re-read with `git ls-remote` at pulse start)
**Branch:** `prog/pulse-45-composition-reconciles-capability-audit`
**Authority:** none exercised. No merge, no deployment, no production mutation, no credential
change, no acceptance.

---

## 0. Pulse-start re-verification

Every inherited claim was re-measured from GitHub before any work.

| Claim inherited from pulse 44 | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `accd44b8` | `git ls-remote` | **confirmed** — unchanged |
| Arkadia holds 9 open drafts (#851–#859) | `gh pr list --state open` | **advanced** — **10** (#851–#860); #860 is pulse 44's own branch |
| Media OS `main` = `df3dd60d`, 1 draft (#20) | `git ls-remote`, `gh pr list` | **confirmed** |
| Farm OS `main` = `f8e10472`, 1 draft (#14) | `git ls-remote`, `gh pr list` | **confirmed** |
| Both product `main`s red | `gh run list --branch main` | **confirmed** — `CI` failure at `df3dd60d`, `Rhema Farm OS CI` + `validate` failure at `f8e10472` |
| Pulse 44's next move: "product acceptance suites tied to the domain lists, sliced to one product domain" | re-read from its record | **not taken** — see §1 |

Nothing in pulse 44's record was contradicted.

## 1. Move selection

Directive §F ranking applied to the measured blockers:

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Credential write (F-1) / read (F-1b) authorization | **No** — implemented and green on #852/#856; duplicating them is forbidden |
| 2 | **Composition integrity of the ten-head queue** | **Yes — taken** |
| 3 | Both product `main`s red | **No** — repairs green and unmerged on `church-media-os` #20 / `rhema-farm-os` #14; not this pulse's lane |
| 3 | `main`'s `production-read-only-probe` check `cancelled` | **No** — repaired on #858, awaiting human merge |
| 4 | Platform-owned task / approval projection | **Reserved** — CONTRACT-02 §2.6 keeps product tasks and business approvals in their owning domain; changing that is an explicit future contract, not a pulse decision |
| 5 | Integration contracts — the deployed leg | Blocked on deployment authority |
| 6 | Product acceptance suites tied to the domain lists | **Not reachable this pulse** — see below |
| 7 | Adapter runbook / platform recovery procedure | Taken by pulse 44 (#860); no duplicate |
| 8 | G8 backup / disaster recovery for the platform store | Recorded, ranked below composition |

**Why pulse 44's recommended move was not taken.** It proposed slicing a product acceptance suite.
Both product `main`s are **red** (measured above), their two repairs are unmerged drafts in other
lanes, and a suite written against a red product `main` cannot distinguish its own defect from the
product's. Directive §H says to stop when a sandbox cannot establish a trustworthy baseline; that is
the state of both product repositories until a human merges #20 and #14. Building the suite on top
of an unmerged repair would be a stacked lane, which this programme does not run.

**Why rank 2 is the top eligible blocker.** Ten drafts now exist and the last two were never
composed: pulse 43 composed eight heads (#851–#858) and pulse 44 opened its own branch (#860)
without composing it. So the newest tree in the programme — the one a human would merge — has never
been measured, and the two heads share **exactly two paths** (§2.1).

## 2. The bounded move

**Compose the ten open heads into one exact head, resolve only the genuine conflicts, and prove the
guards in the composed tree are alive rather than dormant.**

### 2.1 The conflicts are the whole surface

`git diff --name-only` against `main` for each head, intersected:

```text
docs/programme/ARK-ECOSYSTEM-001-REGISTER.md
tests/test_arkadia_one_foundation_acceptance.py
```

Ninety-six paths are changed by the composition and **two** are touched by both heads. The register
change is additive at the end of the file in both (pulse 43: +398/−1, pulse 44: +53/−0), and the
test change is additive in both. A merge was attempted before anything was written:
`git merge --no-commit --no-ff origin/prog/pulse-43-…` from pulse 44's head produced exactly those
two conflicts, and no others, in either order.

### 2.2 Defect A — the composition would carry a *dormant* guard

Pulse 43's composed tree promotes two capability rows (project lifecycle, audit trail) and keeps the
**old** audit, which collects every closed gap and then `pytest.skip`s the whole test. On that tree
the only gap whose detector is closed is the error envelope, so the audit **abstains** and nothing is
judged:

| Tree | Foundation acceptance suite |
| --- | --- |
| `main` `accd44b8` | **51 passed, 1 skipped** (abstains) |
| pulse 43 `1c91a5b2` (eight heads) | **66 passed, 1 skipped** (still abstains) |
| pulse 44 `0023902c` | **59 passed** (fail-closed, but on a tree where no row is promoted) |
| this composition | **72 passed, 0 skipped** |

A merge of #859 alone would therefore land a tree whose capability matrix has never judged a single
gap row — the exact defect pulse 44 repaired, hidden inside the composition that was supposed to
demonstrate the queue was ready.

### 2.3 Defect B — the naive resolution reddens `main`

The same two rows are the collision. Pulse 44's branch carries `main`'s `PARTIAL` rows 6 and 11 with
live `/projects` and `/audit` gap detectors; pulse 43's branch carries them promoted to `PRESENT`
because #857 and #855 publish those routes. Git auto-merged the `CAPABILITIES` block — it did not
conflict — which is the dangerous case: **a resolution that takes pulse 44's block wholesale** (the
obvious "ours" choice for the file that owns the audit) leaves two gap claims whose detectors now
observe nothing, and pulse 44's fail-closed audit reports them. Measured on the composed tree with
both rows restored to `main`'s shape:

```text
FAILED …test_declared_gaps_are_still_real[Workspace and project lifecycle]
FAILED …test_declared_gaps_are_still_real[Audit trails and provenance]
2 failed, 72 passed
```

`main` would go red on the merge, and the failure would name rows the merger never edited.

### 2.4 The resolution

Both conflict resolutions are mechanical and re-derivable, not judgement calls:

1. **`tests/test_arkadia_one_foundation_acceptance.py`** — a union of the two appended blocks. Pulse
   43 appended four audit-trail evidence tests; pulse 44 appended the recovery-evidence test. The
   `CAPABILITIES` block needs **no** manual edit at all: git's automatic merge already keeps pulse
   43's promotions (rows 6 and 11 `PRESENT`, universal entities `PARTIAL`) together with pulse 44's
   per-row audit and capability 14's recovery evidence and gap. The union carries pulse 43's block
   before pulse 44's, so the file reads in pulse order.
2. **`docs/programme/ARK-ECOSYSTEM-001-REGISTER.md`** — pulse 43's blob is the base and pulse 44's
   purely-additive lines are appended verbatim. No author's prose passes through a retyping step,
   and the result provably contains pulse 43's blob as a prefix.

No product code was written. `api/main.py` is untouched.

## 3. Observed results

| Measurement | Tree | Result |
| --- | --- | --- |
| Foundation acceptance suite | `main` `accd44b8` | 51 passed, 1 skipped — 52 collected |
| Foundation acceptance suite | pulse 43 `1c91a5b2` | 66 passed, 1 skipped — 67 collected |
| Foundation acceptance suite | pulse 44 `0023902c` | 59 passed, 0 skipped — 59 collected |
| Foundation acceptance suite | **this composition** | **72 passed, 0 skipped** — 72 collected |
| Composed platform + security suites (9 files) | this composition | **148 passed** |
| Recovery drill | this composition | **7/7 PASS**, exit `0` |
| Gate-selection + architecture suites | this composition | **80 passed** |
| CP10 boundary judge over 96 changed paths | this composition | **PASS** |

**The node count is fully attributed, and the `−2` is the composition's own effect.**
`52 + 15` (pulse 43's evidence nodes) `+ 7` (pulse 44's six per-row nodes and one recovery node)
`= 74`; the composition collects **72** because rows 6 and 11 are now `PRESENT`, so they leave
pulse 44's gap parametrization. Nothing is unattributed, and the shortfall is evidence that the
promotions took effect.

**The five gap rows that remain are each judged and each real:**

```text
test_declared_gaps_are_still_real[Universal entity contracts]
test_declared_gaps_are_still_real[Integration authentication and revocation]
test_declared_gaps_are_still_real[Governed task execution]
test_declared_gaps_are_still_real[Human approval checkpoints]
test_declared_gaps_are_still_real[Error handling, observability and recovery]
```

That is the first tree in the programme where the capability matrix both **runs** and **is
satisfied**. Rows 12 and 13 (governed task execution, human approval checkpoints) are `ABSENT` and
stay `ABSENT`: CONTRACT-02 §2.6 keeps product tasks and business approvals in their owning domain,
so this pulse records the gap rather than inventing a platform entity for it.

## 4. Controls

| Control | What was done | Outcome |
| --- | --- | --- |
| NC-1 (the promotions are load-bearing) | rows 6 and 11 restored to `main`'s `PARTIAL` shape **on this branch** | **2 failed, 72 passed** — exactly the two named rows |
| NC-1 restore | file restored from the pre-edit copy | byte-identical (`sha256 39c6a3e3…`), **72 passed** |
| NC-2 (the guard is alive, not dormant) | the same promoted rows measured on pulse 43's head | **66 passed, 1 skipped** — the old audit *abstains*, which is why a merge of #859 alone would land an unjudged matrix |
| PC-1 (the composition is reproducible) | the conflict resolved a second time, from the opposite merge direction (pulse 44 as HEAD, pulse 43 merged in) | same 38 test functions, same 72 nodes, differing only in the order of two appended functions |

NC-1 is the control that matters: the defect it plants is precisely the resolution a merger would
reach by taking one side of the file, and it bites on the real branch rather than a synthetic
fixture. NC-2 is the reason the composition exists at all.

## 5. Tests

| Command | Result |
| --- | --- |
| `pytest tests/test_arkadia_one_foundation_acceptance.py -q -rEf` | **72 passed** (was 51 passed/1 skipped at `accd44b8`) |
| `pytest tests/test_arkadia_one_foundation_acceptance.py tests/test_platform_recovery_drill.py tests/test_platform_project_entity.py tests/test_platform_workspace_router.py tests/test_credential_route_authorization.py tests/test_credential_read_authorization.py tests/test_openapi_boundary_determinism.py tests/test_openapi_security_production_contract.py tests/test_production_runtime_probe_budget.py -q -rEf` | **148 passed** |
| `python scripts/platform_recovery_drill.py` | **7/7 PASS**, exit `0` |
| `pytest tests/test_gate_filter_selection.py tests/architecture -q` | **80 passed** |
| `git diff --name-only origin/main \| python scripts/cp10_mutation_boundary_policy.py --judge` | `PASS` — 96 changed paths admitted |
| full suite, `-rEf --continue-on-collection-errors` | see §6 |

## 6. Regression

Measured by failing/error **node identity**, never by count, with both trees run in this same
sandbox, same interpreter, same dependency set, `-q -rEf --continue-on-collection-errors`.

| Tree | Result |
| --- | --- |
| `main` `accd44b8` (detached worktree) | `11 failed, 6345 passed, 35 skipped, 2 xfailed, 1 error in 399.37s` |
| this composition | `11 failed, 6434 passed, 34 skipped, 2 xfailed, 1 error in 420.98s` |

**Failing/error node set — identical:**

```text
main       : 12 nodes  sha256 650b48ac3baa340eca56a181937fde64d1ca33112eb06a7d6f0d7bdc41557d3c
composed   : 12 nodes  sha256 650b48ac3baa340eca56a181937fde64d1ca33112eb06a7d6f0d7bdc41557d3c
comm -3 on the two sets: EMPTY
```

The twelve are pre-existing and none is in a file this composition changes: the CE-01
`weaver.autonomy` collection error (reserved to the sovereign), one living-gate node, and ten
`test_mission_lifecycle_adapter_contract` nodes that need
`web/arkadia_console/node_modules/typescript` (environment-only). The `main` measurement reproduces
pulse 44's independent `11 failed, 6345 passed, 35 skipped, 2 xfailed, 1 error` exactly — a second
reproduction rather than a coincidence — and the `sha256` is the value pulse 43 recorded at this
same base.

**The `+89 passed` is enumerated, not inferred.** `--collect-only` over `tests/` gives **6392** on
`main` and **6480** on the composition: **+88** nodes, and the executed delta is `+89 passed − 1
skipped`, i.e. the same 88. The decomposition: five files the queue adds contribute **68**
(`test_credential_route_authorization` 24, `test_credential_read_authorization` 13,
`test_platform_project_entity` 15, `test_production_runtime_probe_budget` 6,
`test_platform_recovery_drill` 10), and `test_arkadia_one_foundation_acceptance` grows **52 → 72**
(**+20**). Nothing is unattributed.

## 7. Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 Architecture | PARTIAL | PARTIAL — unchanged; no layer edge, `api/main.py` untouched |
| G2 Implementation | PARTIAL | PARTIAL — unchanged; no capability added by this pulse |
| G3 Security | PARTIAL, open | PARTIAL — F-1/F-1b are proven to survive this composition by their own suites, but no new security control was written |
| G4 Testing | PARTIAL | PARTIAL, **advanced** — the composed tree is the first in the programme whose capability matrix judges every gap row and passes |
| G5 CI | green at `main` except one `cancelled` | **UNKNOWN at this head** until its own checks are read (§9) |
| G6 Integration | PARTIAL | PARTIAL — the deployed leg stays open |
| G7 | OPEN | OPEN — no authorised identity exercised a product workflow |
| G8 Documentation / operations | advanced by pulse 44, open | unchanged — advanced, not closed |
| G9 / G10 | OPEN | OPEN — no acceptance, no deployment |

**No programme gate was closed.** A composition is integration review; it is not an integration
proof, an acceptance or a commissioning.

## 8. What this pulse did NOT establish

- **It does not merge anything, and it does not replace the ten drafts.** Each remains an independent
  candidate with its own review; the composition is evidence for the reviewer.
- **It does not prove the ten PRs are individually correct.** It proves they do not contradict each
  other on the two paths where they overlap, and that the union passes the guards that exist.
- **It does not close G6's deployed leg, G7, G8, G9 or G10.**
- **It does not promote the task or approval rows.** Those stay `ABSENT` by contract, not by neglect.

## 9. CI

Pushed after this record is committed; the checks are read at the exact head afterwards and recorded
in the pull request. G5 is **UNKNOWN** until then — a local suite is not CI evidence.

## 10. Section J report

```text
PROGRAMME:  Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
PULSE:      45
SANDBOX:    fresh OpenHands sandbox, 2026-12-29
DELIVERABLE: Arkadia One — verification integrity and durable programme record
REPOSITORY: Arkadia-Oversoul-Prism/Arkadia
BASE SHA:   accd44b8a0afc6b77dcfea59171c41251bb1ce29
FINAL SHA:  this branch head (recorded in the pull request)
BOUNDED MOVE: compose the ten open heads (#851-#860) into one exact head, resolve only the two
            genuine conflicts, and prove the composed tree's capability audit is alive
IMPLEMENTATION: no product code; two conflicted paths resolved mechanically (the capability test:
            union of the two appended blocks, CAPABILITIES auto-merged with pulse 43's promotions
            and pulse 44's per-row audit intact; the register: pulse 43's blob + pulse 44's
            additive lines verbatim); docs/programme/pulses/PULSE-45.md;
            docs/programme/evidence/pulse-45/; register sections 0.7 and 10.9
TESTS:      foundation acceptance 72P/0S (main 51P/1S, #859 66P/1S, #860 59P/0S — all four
            measured); composed platform+security 148P; drill 7/7 PASS; gate-selection +
            architecture 80P; CP10 judge PASS over 96 paths; regression by node set (§6)
CI:         none at this head yet - pushed after recording (G5 UNKNOWN)
PR:         this branch opens a draft; merge is human-only
EVIDENCE:   docs/programme/evidence/pulse-45/
GATES CLOSED: none in the programme's vocabulary
GATES OPEN: G5 (no exact-head CI yet), G6 deployed leg, G7, G8 (advanced, not closed), G9, G10;
            CONTRACT-01/02 unratified
BLOCKERS:   human merge of the ten-draft queue and of this composition; the two product repairs
            (church-media-os #20, rhema-farm-os #14) without which no product acceptance suite has
            a trustworthy baseline; contract ratification; deployment authority for G6; an
            authorised identity for G7; an owner for G8
NEXT PULSE: rank section F again against the tree that exists after the queue merges. If the
            product repairs have merged, take the product acceptance suite (rank 6) sliced to one
            domain. If they have not, take G8's backup/disaster-recovery procedure (rank 8), which
            the runbook's own section 10 names and no owner has claimed.
AUTHORITY REQUIRED: merge decisions on #851-#860 and this composition; merge of the two product
            repairs; ratification of CONTRACT-01/02; deployment and acceptance; any decision on
            non-member restore, non-human caller identity or rate-limit policy; ownership of G8
STATUS:     COMPLETE (bounded move), programme not complete
```
