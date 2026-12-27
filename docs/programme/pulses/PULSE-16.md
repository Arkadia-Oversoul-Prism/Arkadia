# Pulse 16 — 2026-12-27 — Five Arkadia pull-request gates did not select stacked pull requests

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 16
**Sandbox:** fresh automation session; no pre-cloned state inherited, all three canonical repositories
re-read from GitHub before any work
**Deliverable:** Arkadia One (foundation verification surface)
**Directive section J report:** section 12 below

This record is append-only. It does not edit `ARK-ECOSYSTEM-001-REGISTER.md`; the reason is section 11,
and it is the same reason pulse 15 gave.

---

## 1. Re-verification of pulse 15, before any work

| Pulse 15 claim | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `a64b7a9c` | `git rev-parse origin/main` | **confirmed** `a64b7a9cb90819b3ddb56b9e69004da701a7aa30` |
| church-media-os `main` = `f53fe438` | GitHub commits API | **confirmed** `f53fe438f4294d2d4c30e54731b13b51b871413d` |
| rhema-farm-os `main` = `241ae03c` | GitHub commits API | **confirmed** `241ae03cbc255985d68080d44a46b13ed4f5f78a` |
| Arkadia has 11 open PRs | `GET /pulls?state=open` | **12** — the delta is #826 itself, opened by pulse 15 after its own count |
| Five Arkadia workflows filter `pull_request` by base branch | parsed every workflow with a YAML parser | **confirmed, all five** (section 3) |
| Media OS #16 repaired the same defect at source | read the diff and the check-runs | **not re-litigated**; no work below depends on it |

Nothing in pulse 15's record was contradicted. Its queue count is superseded by the measurement above,
in the same way pulse 15 superseded pulse 14's.

**A counting convention that pulse 15 and this pulse stated differently, and which is which.**
Pulse 15 recorded the Arkadia census as 62 workflows / **51** select every pull request / **5**
base-filtered / **6** with no `pull_request` trigger. This pulse's first classifier printed 62 / **50** /
**5** / **7**. The difference is a real convention, not drift: three workflows declare a bare
`pull_request:` with no mapping under it (`n-atlas-external-beta.yml`,
`n-atlas-provider-forensics.yml`, `security-secret-scan.yml`), which PyYAML parses as `None`. A
classifier that tests `pr is None` files them under "no trigger"; a classifier that tests
`"pull_request" in on` files them under "selects every pull request". **Pulse 15's convention is the
correct one** — a bare `pull_request:` does run on every pull request — so the pre-repair census is
56 declaring the trigger (51 unfiltered + 5 base-filtered) and 6 with none. Recorded because the two
numbers describe the same repository and a later pass will otherwise re-derive one and call it drift.

---

## 2. Move selection

Directive section F ranking, applied to the blockers as measured rather than as summarised.

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Non-human caller identity, entitlement source, rate-limit policy unratified | **No** — owner decision |
| 2 | CONTRACT-01/02 unratified; the Arkadia One foundation exists only on branches; 12 open PRs, none merged since pulse 03b | **No** — merge execution is human-only, and a thirteenth implementation lane is forbidden |
| 3 | Verification pipelines that do not run | **Yes** — and narrowed to a measured, bounded remainder |
| 4 | Universal entity projections (project / task / approval) | Yes, but needs a design decision |
| 5 | Product acceptance suites tied to the domain lists | Yes |
| 6 | Adapter runbook, platform recovery procedure | Yes |

Rank 3 was selected. Pulse 15 closed the Media OS half of it at source; the Arkadia half was measured
and left open by that pulse on the explicit ground that repairing five gates is not the same move as
repairing two, in a different repository. That remainder is exactly this pulse's move, and the detector
it needs already existed.

The reason this outranks product work: two of the five gates are security surfaces, and the defect's
failure mode is an **absence that reads as a pass**.

---

## 3. The defect, measured

GitHub selects a `pull_request` workflow on the pull request's **base** branch. All five gates
declared:

```yaml
on:
  pull_request:
    branches: [main]
```

so a pull request based on `main` ran the gate, a stacked pull request based on a feature branch ran
nothing, and GitHub reports nothing for a workflow it did not run. The stacked pull request shows no
failing check rather than an absent one.

| Workflow | What it gates | Path filter |
| --- | --- | --- |
| `executive-office-identity-governance.yml` | executive identity, delegation registry, dispatch revocation | 24 paths |
| `http-error-contract.yml` | the 5xx error contract (no exception text on the wire) | 4 paths |
| `openapi-security-metadata.yml` | OpenAPI security metadata contract | 10 paths |
| `n-atlas-external-beta.yml` | external provider beta validation | none |
| `n-atlas-provider-forensics.yml` | provider forensics capture | none |

These five were green on the open queue only because every Arkadia pull request happened to be based on
`main`. Three stacked pull requests exist in the programme today — Arkadia **#820** (base
`prog/pulse-08-composition-01`), Arkadia **#823** (base `prog/pulse-11-composition-01`) and
church-media-os **#15** (base `feat/arkadia-readonly-integration-adapter`) — so the first stacked pull
request touching the error or OpenAPI surfaces would have lost its own gate silently.

---

## 4. The repair

`pull_request.branches` removed from the five files. Nothing else about the triggers changed:

- `paths` filters are **untouched**. They select *which* pull requests run a gate and are correct;
  deleting them would run every gate on every pull request and is not the fix.
- `push` filters are **untouched**. `push` is a different trigger; the two n-atlas files still select
  their own feature branch on push, and the other three still select `main`.
- Each file carries a comment at the repaired site stating why the filter is absent, so the next reader
  does not restore it as an oversight.

Measured census after the repair: **56** workflows declare `pull_request`, **56** select every pull
request, **0** are base-filtered, **6** declare no `pull_request` trigger.

---

## 5. The guard, and its controls

`tests/test_workflow_pr_base_selection.py` — 66 nodes. The domain is derived from
`.github/workflows/*.yml` at test time, so a new workflow is judged by the same rule without editing
the guard.

The detector implements GitHub's semantics rather than a substring test: `branches` and
`branches-ignore`, `*` (no `/`), `**` (any), `?`, `+`, and ordered `!` negation. The invariant is
stated with a probe base branch no repository uses (`probe/stacked-pr-base`), so "selects a stacked
pull request" is decided by matching, not by a remembered list of branch names.

Controls, each proving a different property:

| Control | What it proves |
| --- | --- |
| `test_detector_flags_the_pre_fix_shape` | the exact pre-fix YAML is reported |
| `test_detector_still_reports_the_pre_fix_shape_selecting_main` | the defect is **narrow** — the shape does select `main`, so the detector is not "reports everything" |
| `test_detector_stays_silent_on_the_repaired_shape` | a bare `pull_request:` and a paths-only block are not reported |
| `test_detector_reads_a_narrowed_branch_list` | `branches: ["release/**"]` is reported |
| `test_excluding_main_is_a_different_defect_and_is_reported_as_such` | `branches-ignore: [main]` and `["**", "!main"]` stay **silent** here, because they select stacked bases and drop `main` — the opposite defect, caught by the paired `selects_main` invariant |
| `test_branch_pattern_semantics`, `test_negation_order_decides` | the matcher's glob and negation rules |
| `test_every_pull_request_gate_still_selects_main` | the paired direction, so the two invariants cannot absorb each other's job |
| `test_declared_exemptions_stay_honest` | `DECLARED_BASE_FILTERED` is empty by intent; a stale exemption fails rather than silently widening the rule |

**Wiring.** Added to `ci-gate-trigger-coverage.yml` — both `paths` filters and the executing step, which
are kept identical. That workflow already selects `.github/workflows/**`, so a workflow-only commit is
judged by the guard that reads workflows. A guard no gate executes is decoration; this repository has
recorded that class three times (`test_baseline_fingerprint.py`, `test_boot_syntax_boundary.py`,
`test_ci_gate_trigger_coverage.py` itself).

---

## 6. Verification, with a live negative control

| Command | Result |
| --- | --- |
| `pytest tests/test_workflow_pr_base_selection.py` **before** the repair | **7 failed / 58 passed** — the five real files plus two of my own controls that were wrong (see below) |
| same, after the repair | **66 passed** |
| defect reinstated in the **real** `http-error-contract.yml`, guard re-run | **1 failed / 65 passed** — exactly the one parametrized node for that file |
| fix restored byte-identically (`sha256 319bb082f73e…`), guard re-run | **66 passed** |
| `pytest tests/test_ci_gate_trigger_coverage.py tests/test_ci_gate_trigger_coverage_ci_wiring.py tests/test_gate_filter_selection.py` | **286 passed** |
| `pytest tests/test_http_error_contract_ci_wiring.py tests/test_natlas_beta_evidence_bundle_boundary.py tests/test_portfolio_state_ledger.py` (every other guard that reads these five files) | **79 passed** |
| `pytest tests/architecture tests/test_openapi_security_production_contract.py tests/test_openapi_security_metadata.py tests/test_http_error_contract.py tests/test_executive_identity_governance.py` | **89 passed** |
| `git diff --name-only main \| python scripts/cp10_mutation_boundary_policy.py --judge` | **PASS** |
| `python -m py_compile api/main.py` | clean |

**Two of my own controls were wrong on the first run, and the detector was right.** I asserted that
`branches-ignore: [main]` and `["**", "!main"]` would be reported as base restrictions. They are not:
both **select** a stacked base and exclude `main`. That is a different defect, and the base-selection
detector correctly stayed silent. The controls were rewritten to assert both facts — silence from this
detector, and failure of the paired `selects_main` invariant — so each detector keeps its own job. The
first version would have pushed a future repair toward "any `branches` key is a defect", which is false.

**Full-suite regression attribution by node identity, measured in this sandbox.**

| Tree | Outcome |
| --- | --- |
| branch | **14 failed / 5997 passed / 29 skipped / 2 xfailed / 1 error** in 363.81 s |
| pristine `a64b7a9c` worktree | **14 failed / 5930 passed / 30 skipped / 2 xfailed / 1 error** in 366.70 s |

Sorted `FAILED`/`ERROR` node sets: **15 nodes on both trees, identical**, sha256
`b52b1192685045631cce6185800d3132eb83455d6cb1792743bde3b731e62415`; `comm -3` on the two sets is
empty. The `+66` collected (5975 → 6041) is exactly the new guard's node count. Eleven of the fifteen
are the known `test_mission_lifecycle_adapter_contract.py` environment gap (it needs
`web/arkadia_console/node_modules/typescript`); the single error is the sovereign-reserved CE-01
`weaver.autonomy` module-vs-package collision.

**One unexplained delta, recorded rather than reconciled.** The passed/skipped split differs by one
node (main 5930/30, branch 5997/29). I could not attribute it: there is no order-randomising plugin in
this environment, and running all 48 modules that can skip on both trees gives **798 passed / 18
skipped on each**. The discriminating quantity — the failing/error node set — is identical. Treat the
skip shift as unattributed sandbox state until someone bisects it; do not cite it against this branch.

---

## 7. Effect on the stacked pull requests, stated precisely

`pull_request` runs the workflow definition from the pull request's **merge commit** (base + head), so
a stacked pull request does not gain these gates from this branch existing. It gains them once this
change is an ancestor of that pull request's **base** branch — after it lands on `main` and the stacked
base is rebased or merged forward.

Consequently, until this lands:

- Arkadia **#820** and **#823** still have no `executive-office-identity-governance`,
  `http-error-contract`, `openapi-security-metadata`, `n-atlas-external-beta` or
  `n-atlas-provider-forensics` execution, and their silence on those surfaces is **unproven, not
  passing**.
- church-media-os **#15** still has no gate evidence at all until **#16** is an ancestor of
  `feat/arkadia-readonly-integration-adapter`.

**A consequence the repair makes visible, stated because it will look like a new failure.** The two
n-atlas gates have no `paths` filter, so they now run on every pull request including stacked ones.
They drive a live external provider, and this repository already records that their result is a
property of the provider and never of the commit (the same workflow was green two commits apart on an
unchanged tree). Stacked pull requests will therefore start showing a check whose red is provider-
driven. That is the intended trade: a visible provider check is better than an invisible absence. Do
not read a new red `native-arkadia-golden-workflow` on a stacked pull request as branch-caused.

---

## 8. Gates

| Gate | Movement |
| --- | --- |
| G1 Architecture | none |
| G2 Implementation | none — no product behaviour changed |
| G3 Security | **advanced**: two security gates (error contract, OpenAPI metadata) plus the executive identity gate can no longer be silently unselected for a stacked pull request. No security defect was found in the repaired surface |
| G4 Testing | **advanced**: 66 new nodes, most of them controls; the live negative control proves the detector detects the defect it names, against the repository's real files |
| G5 CI | **pending** — measured on the branch head after push; see section 12 |
| G6 Integration | none — `BLOCKED` |
| G7 Operational acceptance | none |
| G8 Documentation | none |
| G9 Human acceptance | **OPEN** |
| G10 Commissioning | **OPEN** |

**Nothing is `DELIVERED`.** No merge occurred. This pull request is a draft.

---

## 9. Blockers, re-ranked

1. **GOVERNANCE (human).** CONTRACT-01/02 remain unratified. Every acceptance claim for Deliverables 1–3
   is gated on this. Unchanged.
2. **ARCHITECTURAL (human merge).** The Arkadia One foundation exists only on branches: 12 open Arkadia
   pull requests, zero merged since pulse 03b. **#822** is the composed candidate at 24/24 green and
   supersedes #813/#818/#819/#820/#821; #816/#817 are superseded docs audits; #823 is stacked on #822.
   Now the programme's dominant cost, and it grows with every pulse that cannot merge.
3. **PIPELINE — Media OS: repaired at source in #16, open until merged** (pulse 15).
4. **PIPELINE — Arkadia: repaired at source in this pulse, open until merged.** The defect is closed in
   the tree and unproven for the stacked pull requests until this is an ancestor of their base.
5. **ENVIRONMENT (human).** Vercel Preview has no `DATABASE_URL`; every Media OS pull request reports a
   red `Vercel` check for that reason. Pre-existing on `main`, not attributable to any pull request.
6. **MISSING UNIVERSAL CAPABILITY.** Platform-owned project / task / approval projection. Needs a design
   decision.
7. **MISSING ACCEPTANCE SUITES.** Neither product has an acceptance suite tied to the directive's domain
   lists. This is completion criteria 2 and 3 and the largest remaining technical gap.
8. **DOCUMENTATION / OPERATIONS.** No adapter runbook, no platform recovery procedure.

---

## 10. Next eligible bounded move

**Pulse 17 — a product acceptance suite tied to the directive's domain lists, on `rhema-farm-os`.**
Rank 7, fully eligible, and it is the only remaining item that advances Deliverables 2 and 3 without a
human decision or a merge. Farm OS is the better target of the two: its `main` is green, its pull
request #11 is `mergeable: clean`, and pulse 06 already produced a measured domain audit to build the
suite against, so the suite can encode the *measured* domain state rather than a hoped-for one.

The suite must encode the provenance distinctions the directive requires as executable assertions —
primary / normalized / photographic / derived / reconstructed / human-confirmed / unknown — and must
assert that unknown is not zero and that a reconstructed record cannot silently become confirmed
operational data. Those are properties, not documentation, and they are currently unpinned.

What must not happen is a thirteenth Arkadia implementation pull request while twelve remain unmerged,
and no pulse may re-run the workflow-repair move: it is closed in the tree.

---

## 11. Why this pulse does not edit the register, and what is owed

`docs/programme/pulses/` exists only on unmerged branches; `main` still carries the monolithic register
last updated at pulse 03b. Nine open drafts already rewrite or append to
`ARK-ECOSYSTEM-001-REGISTER.md` (#816, #817, #819, #820, #821, #822, #823, and this pulse's siblings).
A tenth editor would worsen the next composition, which is the failure pulse 08 was created to stop.

So this record is a new file, conflict-free against every open pull request, and the register pointer
remains **owed**:

- **§1 pointer** — "Newest: `pulses/PULSE-16.md`".
- **§5 index** — rows for pulses 12–16.
- **§9 queue** — the measured inventory in section 9 above.

**Register drift, restated plainly:** `main`'s register says "Last updated: pulse 03b" while thirteen
pulse records exist across branches. That is a governance gap, not a technical one, and repeating it
here does not close it. It closes when a human lands the composition and one follow-up edit repoints
the register.

---

## 12. Directive section J report

```
PROGRAMME: Arkadia Ecosystem Integration Programme
PULSE:     16
SANDBOX:   fresh session; three canonical repositories re-read from GitHub, no state inherited
DELIVERABLE: Arkadia One (foundation verification surface)
REPOSITORY: Arkadia-Oversoul-Prism/Arkadia
BASE SHA:  a64b7a9cb90819b3ddb56b9e69004da701a7aa30
FINAL SHA: the commit carrying this file on gate-hygiene/arkadia-pr-base-selection-01
BOUNDED MOVE: make the five Arkadia pull_request gates that filtered on the BASE branch
              select every pull request, with one corpus-parametrized guard and a
              negative control executed against the real workflow files
IMPLEMENTATION: .github/workflows/{executive-office-identity-governance,http-error-contract,
              openapi-security-metadata,n-atlas-external-beta,n-atlas-provider-forensics}.yml
              lose `pull_request.branches: [main]`; paths and push filters untouched;
              tests/test_workflow_pr_base_selection.py (66 nodes) wired into
              .github/workflows/ci-gate-trigger-coverage.yml (both path filters + step)
TESTS:        guard before repair 7 failed / 58 passed; after 66 passed
              live negative control (defect reinstated in real http-error-contract.yml)
                -> 1 failed / 65 passed; restored byte-identically -> 66 passed
              sibling selection guards 286 passed; other readers of the five files 79 passed
              architecture + four contract suites 89 passed; CP10 judge PASS; py_compile clean
              full suite: branch 14F/5997P/29S/2xf/1E, main 14F/5930P/30S/2xf/1E,
                failing/error node sets identical (15 nodes, sha256 b52b1192...)
CI:           measured on the pushed head; see the pull request check list. G5 is claimed
              only for the exact head it is measured on.
PR:           new draft, gate-hygiene/arkadia-pr-base-selection-01
EVIDENCE:     this file; the guard and its controls; the live negative-control transcript;
              the two full-suite logs and their node-set hashes
GATES CLOSED: none at programme level; blocker 4 closed in the tree pending merge
GATES OPEN:   G1, G2 (projections, entitlement source, idempotency, machine identity,
              both adapters), G3 (rate limiting, pen test, machine identity), G6, G7, G8,
              G9, G10
BLOCKERS:     contract ratification; twelve unmerged Arkadia pull requests; Media OS #16 and
              this repair unproven for stacked pull requests until merged; Vercel Preview
              environment; universal entity projections; product acceptance suites;
              adapter runbook
NEXT PULSE:   Farm OS acceptance suite tied to the directive's domain lists, encoding the
              provenance distinctions as assertions
AUTHORITY REQUIRED: merge of this draft and of Media OS #16; disposition of the twelve Arkadia
              pull requests and of #822 as the composed candidate; CONTRACT-01/02
              ratification and the §15 approvals; entitlement-source and unattended-credential
              decisions; Vercel Preview configuration; every deployment, production data
              access and commissioning act
STATUS:       COMPLETE for the bounded move. The programme is not complete and nothing is
              DELIVERED or ACCEPTED.
```
