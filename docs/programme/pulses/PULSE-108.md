# Pulse 108 — the conformance gate's proof job was discarded by a merge, and no gate said so

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 108
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — directive §F rank 3, broken build and gate pipelines
**Directive §J report:** section 7

---

## 1. Why this pulse is numbered 108

`main` carries pulse records to `PULSE-105.md`. Open drafts **#928** and **#930** each add a
record (`PULSE-106.md`, `PULSE-107.md`) and a register section. This pulse does not renumber,
reuse or contest either: it appends `PULSE-108.md` and register §20. If those drafts merge after
this one, the sequence reads 105, 108, 106, 107 — out of order but never overwritten, which is the
lesser defect. A record that silently rewrites another pulse's number destroys provenance.

## 2. Pulse-start re-verification (nothing inherited)

| Claim | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `c49f6e6d`, unimportable | `git log -1`, `python -m py_compile solspire/platform_workspace_router.py` | **confirmed** — `SyntaxError` at `:1554` |
| Open Arkadia drafts = 6 | `pulls?state=open` | **confirmed** — #924, #926, #927, #928, #929, #930, all drafts |
| Arkadia `main` CI | `commits/<sha>/check-runs` | 2 `success`, 2 `skipped`, **1 `failure`** |
| Media OS `main` = `93acb10f`, #30 open | `git/ref`, check-runs | **confirmed** — 2 `success`, #30 draft |
| Farm OS `main` = `8c6c6ac8`, #28/#29 open | `git/ref`, check-runs | **confirmed** — 2 `failure`, 1 `success`; both drafts |

The import defect is the programme's rank-3 blocker and is **claimed**: #927, #928 and #929 each
repair or withdraw it. Creating a fourth repair would be a competing branch with no justification,
so this pulse did not touch `solspire/platform_workspace_router.py`.

## 3. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security — F-2 dev-mode JWT verification, credential-write authorization | **No.** Authorization-model change; owner-reserved. Its proving suite cannot import either. |
| 2 | Architectural — CONTRACT-01/02 ratification | **No.** Owner authority. |
| 3 | Broken build and gate pipelines — `main` does not import | **Partly.** Claimed by #927/#928/#929, human merge. The *gate* half of rank 3 was unclaimed: see §4. |
| 4 | Missing universal capabilities — EVENT | No — claimed by #928/#930/#929. |
| 5 | Missing integration contracts | No — Farm proven by execution in pulse 105 (#921); Media is a separate move. |
| 6 | Incomplete product workflows | No — media #30, farm #28/#29 are open and green. |

Rank 3 was taken on its unclaimed half. The measurement below is why it was unclaimed: the defect
is invisible to every surface that would normally report it.

## 4. The bounded move

**Restore the `integration-proof` job that PR #921's merge discarded from
`.github/workflows/platform-adapter-conformance.yml`, and prove the guard reddens without it.**

### 4.1 The measurement

`main` at `c49f6e6d`:

```
$ python -m pytest tests/test_platform_adapter_conformance_ci_wiring.py -q -rEf
FAILED ...::test_the_gate_executes_the_operational_proof_itself
FAILED ...::test_control_a_floating_revision_is_reported
FAILED ...::test_control_a_mis_pointed_matrix_entry_is_reported
FAILED ...::test_control_a_job_that_never_verifies_the_manifest_is_reported
4 failed, 24 passed
```

Three of the four failures are the file's own **negative controls**, and they do not fail an
assertion — they raise `KeyError: 'integration-proof'` because the job they mutate does not exist.
So on `main` the detector is not merely reporting a defect; it is **unproven**, because the
controls that exist to prove it reacts cannot run.

`platform-adapter-conformance.yml` declares one job, `adapter-conformance`. The `integration-proof`
job — the proof itself, executed rather than described — is absent.

### 4.2 Why it is absent: a merge discarded it

| Revision | What it is | `grep -c integration-proof` |
| --- | --- | --- |
| `3a32e9a2` | the branch commit that authored the job (+69 lines) | **4** |
| `9fdd8e8c` | the branch head before merging `main` in | **4** |
| `ba0998c7` | `main`, the merge's second parent | 0 |
| `6053113a` | `Merge branch 'main' into feat/platform-farm-integration-proof-01` | **0** |
| `3a44a6ed` | the squash of #921 onto `main` | **0** |
| `c49f6e6d` | `main` now | **0** |

Both parents modified the file — the branch added the job, `main` had added #917's EVENT path
filters and EVENT guard step — so the merge conflicted, and the resolution took `main`'s side
wholesale. The job exists in **no** tree on `main`, and the squash was faithful to the branch it
was given: 11 files on the branch, the same 11 in the squash.

This is the merge-loss class the repository already records: a hand-resolved merge can produce a
state present in neither parent. The distinguishing evidence here is that the branch's own
authored hunk is gone while `main`'s is intact — a one-sided resolution, not a re-compilation.

**The same merge discarded the register section.** `9fdd8e8c`'s
`docs/programme/ARK-ECOSYSTEM-001-REGISTER.md` carries `## 16. Current authoritative state —
measured by pulse 105`; `main`'s does not. Pulse 105's headline — "the gate that now runs it" —
therefore never landed in either the gate or the register. It is recorded here as lost, readable
at `git show 9fdd8e8c:docs/programme/ARK-ECOSYSTEM-001-REGISTER.md`, and not re-created: the
section's numbers and currency are pulse 105's to state, and re-stamping them as current would
assert measurements this pulse did not take.

### 4.3 The change

`.github/workflows/platform-adapter-conformance.yml`, **+69 / −0**, one file. The job block is
restored byte-for-byte from `9fdd8e8c` — the discarded parent — because a real loss has a
mechanically determined repair.

It is **not** a whole-blob restore. `main` advanced past `9fdd8e8c` by #917's EVENT path filters
and EVENT guard step; those are kept. Restoring the parent's blob would have reverted a merged
feature inside a repair authorised to restore a lost one.

The job drives both products at pinned 40-character revisions, re-derives each committed manifest
with `--verify`, runs `scripts/platform_integration_proof.py --product-repo`, and keeps the report
as an artifact. Both pins are the products' live default-branch heads, measured this pulse:

| product | pin in the job | live `main` |
| --- | --- | --- |
| `church-media-os` | `93acb10fec9466e01aef5335882129c1b4e31717` | `93acb10f…` — equal |
| `rhema-farm-os` | `8c6c6ac8bdc12fde404cd7c346ca11f01934f3ef` | `8c6c6ac8…` — equal |

## 5. Tests

| Selection | `main` `c49f6e6d` | branch `bf278e60` |
| --- | --- | --- |
| `tests/test_platform_adapter_conformance_ci_wiring.py` | **4 failed**, 24 passed | **28 passed** |
| the six workflow/conformance files, `-rEf` | 10 failed, 364 passed, 25 errors — **35 nodes** | 6 failed, 368 passed, 25 errors — **31 nodes** |
| node-set `comm` | only-on-base: the **4** wiring nodes | only-on-branch: **none** |

The remaining 31 nodes are not this change's: they are `ModuleNotFoundError`/`SyntaxError` from
`solspire/platform_workspace_router.py:1554`, i.e. #917's defect, claimed by #927/#928/#929. The
same selection on the tree that carries #929's withdrawal is **108 passed, 1 skipped**.

The negative control is **live on the real file**, not synthetic: `git show
main:.github/workflows/platform-adapter-conformance.yml` written over the working file returns the
4 nodes; restoring the branch file returns 28 passed. Evidence:
`docs/programme/evidence/pulse-108/guard-before.txt`, `guard-after.txt`.

## 5.1 The job's first execution, in CI

Run **`53234235343`** on head `94426a0c` is the first time this repository has executed the
operational proof. Both matrix entries behave identically: **8 of 9 steps succeed**, and the one
that fails does so for #917's reason, not this branch's.

| step | conclusion |
| --- | --- |
| checkout · setup-python · setup-node · pip upgrade · `pip install -r requirements.txt` | success |
| check out the product at the pinned revision | success |
| install the product's own dependencies | success |
| **prove the committed manifest is this checkout's own declaration (`--verify`)** | **success** |
| drive the product's own adapter against a running platform | **failure** |
| keep the report as durable evidence | success |

The failing step's log ends `SyntaxError: expected 'except' or 'finally' block` — the platform
router cannot be imported, so the proof cannot start a platform. `adapter-conformance` in the same
run is red for the same line. Both are pre-existing on `main` and attributable to `059d01af`.

Final check-run tally on head `2efea452`: **10 success, 3 failure**, and all three failures are
the same line — `adapter-conformance` (pre-existing on `main`) and both `integration-proof` matrix
entries (blocked by it). `register-integrity` is among the ten that pass, so register §20 is accepted
by the gate that judges it.

## 5.2 The decisive experiment — the same invocation on a tree that imports

A red job is not evidence that the job is sound, so the claim was measured rather than inferred. In
a detached worktree at this branch's head with **#929's** import repair merged, with each product
checked out at the exact revision the job pins and `node` 24 / `npx` 12:

| product | summary | verdict | exit |
| --- | --- | --- | --- |
| `church-media-os` `93acb10f` | 12 passed, 0 failed, 0 unproven | **PASS** | 0 |
| `rhema-farm-os` `8c6c6ac8` | 14 passed, 0 failed, 0 unproven | **PASS** | 0 |

So the restored job is not a permanently-red gate. It fails today for exactly one reason — `main`
does not import — and on a tree where that is repaired, both products pass the proof the job exists
to run. Reports: `proof-media-os-composed-tree.json`, `proof-farm-os-composed-tree.json`; log
transcript `ci-run-53234235343.txt`.

Each report carries its own `not_claimed` list and this pulse does not widen it: Firebase token
signature verification needs a project credential, each product's entry point declares a stand-in
for its own data resolution, and none of this is a deployed environment, production data or an
acceptance.

## 6. Composition — #929 edits the same file

This branch and #929 are the only two open changes touching
`platform-adapter-conformance.yml`, so their composition is the one a human merge order must
satisfy. Measured in a detached worktree, not assumed:

- `git merge --no-edit` of #929's head `0a544730` onto this branch → **one** conflicted path.
- The conflict is **adjacency, not semantics**: #929 deletes the EVENT guard step, this branch
  appends the job immediately after that step.
- Resolution keeps both intents — EVENT step absent, `integration-proof` present, no hunk dropped
  — and the composed tree measures **108 passed, 1 skipped** across the wiring, proof,
  conformance, derive-manifest and router suites.

`git apply --3way --check` would have reported nothing useful here; it proves hunks land, not that
the tree works. Evidence: `docs/programme/evidence/pulse-108/composition-929.txt`.

## 7. Directive §J report

| | |
| --- | --- |
| **PROGRAMME** | Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`) |
| **PULSE** | 108 |
| **SANDBOX** | fresh session, 2027-01-02 |
| **DELIVERABLE** | Arkadia One (Deliverable 1) |
| **REPOSITORY** | `Arkadia-Oversoul-Prism/Arkadia` |
| **BASE SHA** | `c49f6e6dd1e72d6aa4fa59670efc06942353ed4e` (`main`, verified live) |
| **FINAL SHA** | `bf278e60` (implementation) plus this record's commit, on `fix/platform-conformance-proof-job-restore-01` |
| **BOUNDED MOVE** | restore the merge-discarded `integration-proof` job and prove the guard reddens without it |
| **IMPLEMENTATION** | `.github/workflows/platform-adapter-conformance.yml`, +69/−0 |
| **TESTS** | wiring guard 4F/24P → 28P; six-file selection 35 → 31 nodes, 0 introduced; composed with #929 108P/1S |
| **CI** | run `53234235343` on `94426a0c`: `integration-proof` 8/9 steps success, the ninth red on #917's `SyntaxError`; `adapter-conformance` red for the same line; both pre-existing on `main` |
| **PR** | #931, opened as a draft against `main`; no merge requested |
| **EVIDENCE** | `docs/programme/evidence/pulse-108/` |
| **STATUS** | **COMPLETE** for the bounded move; the programme blocker it sits under is **BLOCKED** on human merge |

### 7.1 Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 architecture | PASS | PASS — one workflow file, no module or import change |
| G2 implementation | the gate does not execute the proof it exists for | the job is present, pinned, and **executed in CI** |
| G4 testing | 4 nodes red, 3 of them unproven controls | 28 passed; controls execute |
| G5 CI | no proof job existed | the job runs; its single red step is #917's defect, which is a different PR's to repair. **Not green, and not this branch's red.** |
| G6 integration | unmeasured | **PASS on a tree that imports** — media 12/12, farm 14/14, against the real products at the pinned revisions |
| G7, G8, G9, G10 | open | open |

**What is still not claimed.** G5 is not green and this pulse does not call it green: the job's one
red step will stay red until `main` imports. G6's **deployed** leg remains unmeasured, and neither
product is `ACCEPTED` — an executed read-only proof against loopback is not acceptance, not a
deployment, and not production data.

## 8. Blockers, ranked (directive §F)

1. **Security — credential-write authorization and F-2 dev-mode JWT verification.** Repaired in
   code by a previous pulse; **unverifiable** because the proving suite cannot import. Owner-reserved
   authorization change. **BLOCKED.**
2. **Architectural — CONTRACT-01 / CONTRACT-02 ratification.** Owner authority. **BLOCKED.**
3. **`main` does not import** (`solspire/platform_workspace_router.py:1554`). Three candidate
   repairs open (#927 minimal, #928 completing, #929 withdrawing); the choice between completing
   and withdrawing EVENT is a human act. **BLOCKED on human merge.**
4. **Nothing on `main` is required to be green.** No branch protection and no ruleset in any of
   the three repositories, which is why #917 merged with 12–13 red checks. **BLOCKED on repository
   settings — human.**
5. **The product pins in this job are static.** Nothing re-derives them when a product `main`
   advances, so the gate can prove an old revision while the product has moved. Recorded, not
   repaired: correcting it changes what the gate judges and is a separate bounded move.
6. **Neither product's §E read-only leg has ever run under a gate.** Both have *passed* — Farm
   14/14 in pulse 105 and again in §5.2 here, Media 12/12 as pulse 105's control and again in §5.2
   — but until this pulse no workflow executed either, so nothing would have reported if they had
   stopped. **This corrects an earlier draft of this section, which called Media's leg unproven:**
   pulse 105's own text records Media at `93acb10f` "exits 0 as the control", so the leg was
   executed; what was missing was an executor, not a measurement. §5.2 re-measures both.

## 9. Next eligible bounded move

**Re-derive the product pins in the conformance gate from the products' default branches, or fail
the gate when a pin no longer names one.** The job restored here pins two exact revisions and
nothing compares them to the products' heads; a stale pin silently converts "the integration is
proven" into "the integration was proven at some revision nobody names any more". That is the same
defect the `--verify` step was added to close one layer down, so it is the natural continuation —
and it is measurable without a human merge.

## 10. Authority required

- Merge of any of #927, #928, #929, #930, and of this PR. Human-only under GOV-03/GOV-04.
- The complete-vs-withdraw decision for the EVENT entity (it decides whether universal type 11 is
  bound or the capability row is demoted).
- Branch protection and required checks on `main` in all three repositories.
- CONTRACT-01/02 ratification; the F-2 authorization decision; every commissioning act.

## 11. Deterministic next-action block

- **Current state:** `main` `c49f6e6d` does not import; 6 Arkadia drafts open; this pulse adds a
  7th (#931). The conformance gate's proof job is restored on
  `fix/platform-conformance-proof-job-restore-01` at `bf278e60`; the gate has executed it once in
  CI (run `53234235343`) and it passes for both products on a tree that imports.
- **Evidence:** `docs/programme/evidence/pulse-108/` — `merge-loss-proof.txt`, `guard-before.txt`,
  `guard-after.txt`, `composition-929.txt`, `ci-run-53234235343.txt`, and the two
  `proof-*-composed-tree.json` reports.
- **Blockers:** human merge for #927/#928/#929/#930 and this PR; repository settings for branch
  protection; owner decisions listed in §10.
- **Authorised action for the next pulse:** re-derive or validate the product pins (§9). Do not
  merge, deploy, or renumber another pulse's record.
- **Forbidden:** merging, deploying, force-pushing, editing another pulse's record, adding a fourth
  repair branch for the import defect, weakening a guard to manufacture green.
- **Completion condition:** `python -m pytest tests/test_platform_adapter_conformance_ci_wiring.py -q`
  reports 28 passed, the workflow declares both `adapter-conformance` and `integration-proof`, and
  the branch composes with #929 into a tree whose five conformance suites pass.
