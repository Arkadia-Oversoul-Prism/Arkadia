# Pulse 24 — 2026-12-28 — The canonical browser smoke decided two verdicts its gate never enforced

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 24
**Sandbox:** fresh automation session; no pre-cloned state inherited, all three canonical repositories
re-read from GitHub before any work
**Deliverable:** Arkadia One (truthfulness of the production verification surface)
**Directive section J report:** section 12 below

This record is append-only. It does not edit `ARK-ECOSYSTEM-001-REGISTER.md`; the reason is section 11,
and it is the reason pulses 16 to 23 gave.

---

## 1. Re-verification of pulse 23, before any work

| Pulse 23 claim | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `bbf6e67a` | `gh api repos/.../commits/main` + `git rev-parse origin/main` | **confirmed** `bbf6e67a480377734d691d0b437d393d975c590b` |
| church-media-os `main` = `f53fe438` | GitHub commits API | **confirmed** `f53fe438f4294d2d4c30e54731b13b51b871413d` |
| rhema-farm-os `main` = `241ae03c` | GitHub commits API | **confirmed** `241ae03cbc255985d68080d44a46b13ed4f5f78a` |
| Open Arkadia drafts `#828`–`#833` | `gh pr list --state open` | **six confirmed, and a seventh**: `#834` (pulse 23's own record branch) — seven open drafts, all `draft=true`, all `MERGEABLE` |
| `test_canonical_browser_report::test_the_workflow_does_not_decide_the_verdict_itself` is red on `main` | `python -m pytest tests/test_canonical_browser_report.py` at `bbf6e67a` | **confirmed** — `1 failed, 28 passed` |
| Pulse 23's own webhook-inventory node was red and repaired on its branch | full-suite node set on this branch (section 7) | **confirmed still red on `main`**, unchanged by this pulse; its repair is on its own branch and this pulse did not touch `tests/test_github_webhook_surface_inventory.py` |

Nothing in pulse 23's record was contradicted. The browser-report defect was the one node it named as
the next move, and it is this pulse's move.

## 2. Move selection

Directive section F ranking, applied to the blockers as measured in this sandbox.

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 — security | machine identity for unattended callers, entitlement source, rate-limit policy, anonymous key-write fallbacks | **No** — owner decision / authorization change |
| 1 — security | `test_no_firebase_persistence_in_gate` (Living Gate `sessionStorage`) | **No** — self-declared F-01 proxy awaiting a sovereign decision |
| 1 — verification truth | **the production smoke decides two verdicts its gate never enforces** | **Yes — selected** |
| 2 — architectural dependencies | platform-owned project / task / approval projections | **No** — CONTRACT-02 defines no such entity |
| 3 — broken build / migration pipeline | the PostgreSQL rowid render | **No** — pulse 22's open branch |
| 3 — pipeline truth | other unexecuted gates | eligible, but ranked below a gate that misreports production |
| 5–6 | product stacks, universal capability | **No** — human disposition of seven open drafts |
| 7 | Farm OS acceptance suite exists (#828) | blocked on merge |
| 8 | adapter runbook, platform recovery statement | eligible, rank 8 |

The selected move is the narrowest reading of rank 1's *verification-truth* half: the gate that is
supposed to observe the canonical production origin. It is deliberately **not** bundled with the
adapter runbook (rank 8) or with any product work.

**Why a false-passing production gate outranks product features.** Directive section L states the
boundary this pulse enforces: *a documented integration contract does not constitute an operational
integration, and a green CI run does not imply production readiness.* A smoke whose verdict cannot
fail for the two conditions it explicitly claims to detect is the mechanism by which that boundary
gets crossed. It is the same family as pulse 19 ("a verdict decided in the wrong place") and pulse 23
("a guard no gate selected"), applied to the surface that is the programme's only automated
observation of the deployed system.

## 3. The defect, measured

`scripts/canonical_browser_report.py` was introduced so the pass condition "is testable and cannot
drift inside a heredoc", and the gate does exit on that module's code. But the workflow continued to
compute two verdicts and publish them into the retained artifact, and the module read neither:

| Inline verdict | Location | Read by the deciding authority? |
| --- | --- | --- |
| `record.ok = … && !record.fell_back && …` | capture step | **no** |
| `report.result = 'FAIL'`; `report.revision_mismatch = true` | capture step | **no** |

Two fixtures — both shapes the workflow itself produces — were fed to the untouched decider and both
returned `RESULT: PASS`, `exit 0`:

- a route with `fell_back: true`, i.e. the SPA rewrite answering an unresolvable path with
  `index.html`, a `200` and a full body;
- a report carrying `result: "FAIL"`, `revision_mismatch: true`, `require_revision: "1"` and
  `deployed_revision != repository_sha`, with clean route records.

The second is the more serious of the two, and it is not the shape the failing test names: **the
artifact could publish `"result": "FAIL"` beside a green check.** A retained record contradicting the
gate that produced it is worse than a missing record, because the next reader has to decide which
half to believe.

The first is the smoke's own reason for existing. `fell_back` exists because "a 200 with a full body
can still be the fallback"; its comment claimed "Scored below via `ok`", and `ok` was never read by
the process whose exit code is the gate.

## 4. The repair

`scripts/canonical_browser_report.py` is the sole deciding authority; the workflow captures facts.

- `judge_route` fails a route whose `fell_back` is truthy. The capture keeps the fact, because only
  the capture holds the alias table (`resolvesTo`) that makes resolution decidable.
- `judge_revision` is new: vacuous unless `require_revision == "1"`, and then a mismatch fails, and
  **missing or non-commit-id evidence also fails**. `COMMIT_ID_RE` is load-bearing — the Render
  hibernation wake page answers `200` with no revision, so a non-empty string is not evidence.
- `judge` folds the revision reasons into `result` and returns a `revision` sub-verdict; `render`
  prints it.
- The workflow keeps `fell_back`, `require_revision`, `deployed_revision`, `repository_sha` and the
  401 count (as `anonymous_auth_errors`, provenance rather than an excuse) and drops `record.ok`,
  `unexpected`, `report.result`, `report.revision_mismatch`.

`tests/test_aeas05_canonical_frontend_acceptance.py` pinned `"!record.fell_back" in SMOKE` as "the
fallback is recorded but not scored". That pin was a **false witness** — it demanded a literal inside
the field the gate never read — so it is replaced by the property with a negative control, per this
repository's recorded convention for test-side literal pins.

## 5. Verification, with three live negative controls

Every control was applied to the **real** file at its definition, then restored byte-identically and
confirmed with `sha256sum -c`.

| Control | Disabled how | Observed | Restored |
| --- | --- | --- | --- |
| fallback scoring | `if record.get("fell_back"):` → `if False and …` | `2 failed, 53 passed` — exactly the two fallback nodes | `55 passed` |
| revision judgement | vacuity guard → `if True: return []` | `5 failed, 34 passed` — every revision node; matching-revision and not-required controls stayed green | `55 passed` |
| workflow wiring guard | real workflow mutated to reinstate `report.result = 'FAIL'` | `test_the_workflow_does_not_decide_the_verdict_itself` reddens | `55 passed` |

Each control reddens only its own nodes and leaves the specificity controls green. The repaired
decider refuses both measured fixtures with the right reason and `exit 1`.

Static checks: `node --check` on the extracted capture heredoc, `yaml.safe_load` on the workflow,
`py_compile` on the module.

## 6. Measurements

- `tests/test_canonical_browser_report.py` + `tests/test_aeas05…`: branch **55 passed**; the same two
  files on `main` are **1 failed, 44 passed**. `--collect-only` attributes the 10: 29 → 39 in the
  report suite, 16 → 16 in aeas05 (a pin re-pointed, not added).
- canonical + routing + architecture: **74 passed**, `tests/architecture` **11 passed**.
- six workflow-scanning guards: **566 passed**.
- CP10 judge over the four changed paths and two new document paths: **PASS**.
- Full suite, both trees, same command and environment: `main` **18 failed / 6079 passed / 32 skipped
  / 2 xfailed / 1 error** (19 nodes, `211296302d…`); branch **17 failed / 6091 passed / 31 skipped /
  2 xfailed / 1 error** (18 nodes, `4c22321e…`). `comm -23` is exactly the repaired node;
  `comm -13` is **empty**.
- The one suite-level skip delta (32 → 31) is **not** attributable to this change: both touched files
  contribute 0 skips on both sides and the failing/error node set does not move. Recorded as
  unexplained, not reconciled. Attribution here is the node set, never the counts.

## 7. State of the deliverables after this pulse

Unchanged in substance, and stated so that a green guard is not read as delivery:

- **Arkadia One** — the canonical production smoke can now fail for the two conditions it claimed to
  detect. That is a verification surface that tells the truth; it is not a capability, and the gate
  itself was not run against the canonical origin by this pulse.
- **Media OS** / **Farm OS** — untouched. `adapter_state` does not move. G6 is unmoved.
- CONTRACT-01 / CONTRACT-02 remain **unratified**. Nothing here is `ACCEPTED`.

## 8. Gates

| Gate | State after this pulse |
| --- | --- |
| G1 Architecture | PASS — no new dependency, no layer change, `tests/architecture` 11 passed |
| G2 Implementation | PASS for the decider and the capture contract; no product behaviour changed |
| G3 Security | **Advanced in disclosure/verification truth, no authorization change.** A production gate could previously publish `FAIL` beside a green check and could not detect the SPA fallback; it can now do neither. Machine identity, entitlement source, rate-limit policy and the anonymous key-write surface remain **OPEN** |
| G4 Testing | PASS — 10 new nodes, 4 of them controls, 3 live negative controls on the real files |
| G5 CI | **PENDING on the pushed head.** Not claimed until the check-runs are read at the exact SHA |
| G6 Integration | no movement — no adapter was exercised |
| G7 Operational acceptance | **OPEN** |
| G8 Documentation | this record and the evidence file; the platform recovery procedure is still owed |
| G9 Human acceptance | **OPEN** |
| G10 Commissioning | **OPEN** |

Nothing is `DELIVERED`.

## 9. Blockers, re-ranked

1. **GOVERNANCE (human).** CONTRACT-01/02 unratified. Unchanged.
2. **ARCHITECTURAL (human merge).** Sixteen open drafts across the three repositories: Arkadia 7
   (#828–#834), church-media-os 5 (#12–#16), rhema-farm-os 4 (#7, #11–#13). The dominant cost, unchanged by this pulse, and it grows
   with every pulse that cannot merge.
3. **PIPELINE — this repair is open until merged.** Closed in the tree; unproven for the canonical
   origin until the workflow runs on a merged revision.
4. **MISSING UNIVERSAL CAPABILITY.** Platform-owned project / task / approval projection — a design
   decision.
5. **MISSING ACCEPTANCE SUITES.** Both products' suites exist as open drafts and are blocked on merge.
6. **DOCUMENTATION / OPERATIONS.** Adapter runbook and platform recovery procedure — no owner.

## 10. Next eligible bounded move

Directive section F ordering, applied to what remains eligible:

1. **The platform recovery procedure and data-retention statement** (rank 8). It is the only remaining
   item that advances a gate (G8, a precondition for commissioning) with no human decision and no
   merge, and it has no owner. It is bounded: recovery steps, retention per store, and the audit
   provenance of each, stated as executable checks where possible.
2. **A second product domain** once the open product stacks are dispositioned.
3. **Re-run the smoke** against the canonical origin — this is a *dispatch*, not an implementation
   move, and it needs the workflow to exist on a revision the runner can select.

What must not happen: an eighth Arkadia implementation draft while seven remain unmerged, and no pulse
may re-run this move — the two inline verdicts are gone and the guards that would restore them are
live.

## 11. Register reconciliation owed

`docs/programme/ARK-ECOSYSTEM-001-REGISTER.md` is edited by three open drafts (#828, #829, #830) and
#831–#834 carry pending revisions of their own. An eighth copy would contend on the same file for the
same rows, so this record states them instead:

| Register row | Value after this pulse |
| --- | --- |
| §0 verification table | Arkadia `main` `bbf6e67a`; church-media-os `f53fe438`; rhema-farm-os `241ae03c`; open Arkadia drafts **#828**–**#834** |
| §2 capability table | add: *canonical production smoke verdict authority* → **IMPLEMENTED + TESTED** (`scripts/canonical_browser_report.py`, 39 nodes), gate `canonical-render-browser-smoke.yml` |
| §6 blocker 1 | add: the production smoke's verdicts are now all derived by the module the gate exits on; the **deployed** observation is still unrun and unclaimed |
| §7 next eligible move | platform recovery procedure and data-retention statement (section 10, item 1) |
| §10 pulse pointer | pulse 24 → `docs/programme/pulses/PULSE-24.md`, PR opened by this branch |

## 12. Directive section J report

```
PROGRAMME: Arkadia Ecosystem Integration Programme
PULSE:     24
SANDBOX:   fresh session; three canonical repositories re-read from GitHub, no state inherited
DELIVERABLE: Arkadia One (truthfulness of the production verification surface)
REPOSITORY: Arkadia-Oversoul-Prism/Arkadia
BASE SHA:  bbf6e67a480377734d691d0b437d393d975c590b
FINAL SHA: the commit carrying this file on prog/pulse-24-browser-verdict-authority-01
BOUNDED MOVE: make scripts/canonical_browser_report.py the only deciding authority for the
              canonical browser smoke, by scoring the two facts the capture already records
              (the SPA fallback and the declared revision requirement) and deleting the
              inline verdicts the gate never enforced
IMPLEMENTATION: scripts/canonical_browser_report.py scores `fell_back` in judge_route and adds
              judge_revision (mismatch and missing evidence both fail, COMMIT_ID_RE so a
              wake-page 200 is not a revision); judge returns a `revision` sub-verdict;
              .github/workflows/canonical-render-browser-smoke.yml drops record.ok,
              unexpected, report.result, report.revision_mismatch and keeps only captured
              facts plus anonymous_auth_errors; tests/test_aeas05... replaces a false-witness
              string pin with the property and a negative control
TESTS:        touched files: branch 55 passed, main 1 failed/44 passed; +10 collected nodes
              (29 -> 39 and 16 -> 16), 44 + 10 + 1 = 55
              three live negative controls on the real files (2F/53P, 5F/34P, 1F)
                each restored byte-identically via sha256sum -c
              repaired decider refuses both measured fixtures: RESULT FAIL, exit 1
              node --check on the capture heredoc; YAML parse; py_compile
              canonical + routing + architecture 74 passed; six workflow guards 566 passed
              CP10 judge PASS on all six paths
              full suite: main 18F/6079P/32S/2xf/1E (19 nodes, 211296302d...),
                branch 17F/6091P/31S/2xf/1E (18 nodes, 4c22321e...); comm -23 = the repaired
                node only, comm -13 empty
CI:           measured on the pushed head; see the pull request check list. G5 is claimed
              only for the exact head it is measured on.
PR:           new draft, prog/pulse-24-browser-verdict-authority-01
EVIDENCE:     docs/control-plane/evidence/prog-pulse-24-browser-verdict-authority-01/EVIDENCE.md;
              this file; the before/after fixture transcripts; the three negative-control
              transcripts; the two full-suite logs and their node-set hashes
GATES CLOSED: none at programme level; the verification-truth defect is closed in the tree
              pending merge
GATES OPEN:   G1, G2 (projections, entitlement source, idempotency, machine identity, both
              adapters), G3 (rate limiting, pen test, machine identity, anonymous key-write
              fallbacks), G5, G6, G7, G8, G9, G10
BLOCKERS:     contract ratification; sixteen open product/programme drafts across three
              repositories (Arkadia 7, Media 5, Farm 4); this repair unproven against the
              canonical origin until merged
              and dispatched; universal entity projections; adapter runbook and recovery
              procedure; Vercel Preview environment for Media OS
NEXT PULSE:   the platform recovery procedure and data-retention statement (G8, no owner,
              no human decision required)
AUTHORITY REQUIRED: merge of this draft and of the seven sibling drafts; disposition of the
              Media OS (#12-#16) and Farm OS (#11-#13) stacks; CONTRACT-01/02 ratification and
              the §15 approvals; entitlement-source and unattended-credential decisions;
              every deployment, production data access and commissioning act
STATUS:       COMPLETE for the bounded move. The programme is not complete and nothing is
              DELIVERED or ACCEPTED.
```

---

## 13. Addendum — G5 measured, and the repaired gate's first real production observation

Section 8 recorded G5 as `PENDING` because the head had not been pushed. This section is appended
rather than spliced into section 8, so the pending claim stays visible as the state it was written in.

**Head:** `10d8315c8c3b99131ee29d3a811dc2d79eefca68`. **Twelve** workflow runs exist for that exact
SHA (queried by the **full** 40-character SHA — an abbreviated SHA returns a silent `total_count: 0`
here) and **all twelve are `success`**, including `security-secret-scan`, `Boot Syntax Boundary`,
`CI Gate Trigger Coverage`, `economic-seam-engine` and `Canonical Render Browser Smoke`.

**The smoke was not merely green — it ran against the canonical origin.** This PR touches the
smoke's own trigger paths, so the repaired decider executed on real production data. Verbatim from the
job log (`run 52231710197`, job `161520822213`, terminal escape sequences stripped):

```
CANONICAL BROWSER SMOKE VERDICT
==================================
routes 9  passed 9  failed 0  origin https://arkadia-qzu4.onrender.com
source revision: bbf6e67a480377734d691d0b437d393d975c590b
  PASS  /
  PASS  /arkana
  PASS  /oracle
  PASS  /solariun
  PASS  /solariun/engineering-lab
  PASS  /operator
  PASS  /n-atlas-lab
  PASS  /n-atlas-tester
  PASS  /enterprise
RESULT: PASS
```

Three things this observation does and does not establish, stated separately:

1. **No route fell back.** `fell_back` was scored for the first time; nine routes resolved to their
   expected paths. This is the specificity half of the repair proven on production rather than on a
   fixture — a fallback detector that fired on healthy routes would have failed here.
2. **The canonical runtime served `bbf6e67a…`, which is current `main`.** That is an *observation*
   read from `/api/version`, **not** the revision *requirement* firing: on a `pull_request` event the
   capture sets `require_revision=0`, so `judge_revision` was correctly vacuous. The requirement is
   only claimed on a push to `main`. Recording the observed revision as if the check had passed would
   be exactly the unearned claim this module exists to prevent.
3. **This is not production acceptance.** One smoke of nine routes from the workflow runner is not
   operational acceptance (G7), human acceptance (G9) or commissioning (G10), and a green gate is not
   a delivered capability. It is a verification surface that now reports what it observes.

**Corrected gate state:** G5 for the head above is **success (measured)**, not `PENDING`. G6 is still
unmoved — no adapter was exercised.
