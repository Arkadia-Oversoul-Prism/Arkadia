# Pulse 114 — the repair queue is deadlocked, and it was adjudicated by execution

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 114
**Sandbox:** fresh session; all three canonical repositories and the whole open queue re-read from
GitHub before any mutation
**Deliverable:** Arkadia One (Deliverable 1) — restoring the foundation's import boundary
**Directive §J report:** section 7

---

## 1. Pulse-start re-verification (nothing inherited)

| Claim inherited from pulse 113 | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `c49f6e6d` | `git/ref/heads/main` + the local checkout | **unchanged** |
| Arkadia open queue = 12 drafts (#924–#936) | `pulls?state=open` | **unchanged** — 12, every one a draft |
| `main` does not import | executed: `python -m pytest tests/test_boot_syntax_boundary.py` | **confirmed** — 1 failed, 12 passed |
| The repair is claimed by #928/#933 | per-head check-runs | **confirmed, and superseded**: #933 alone is fully green (§4) |
| Media OS `main` = `93acb10f` | `git/ref/heads/main` | **unchanged**; #30, #31 open and draft |
| Farm OS `main` = `8c6c6ac` | `git/ref/heads/main` | **unchanged**; #28, #29, #30 open and draft |

The register on `main` still ends at §15.1 while pulses 97–113 append on their own branches, so
reading `main` alone reads a register seventeen pulses behind. That was pulse 105's recommended next
move and it is still open; it is **not** this pulse's move because rank 3 outranks rank 8 (§2).

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security — F-2 dev-mode JWT verification | **No.** Authorization-model change, reserved to the owner. Re-confirmed live: the auth module still prints `token signatures are NOT verified`. |
| 2 | Architectural — CONTRACT-01/02 ratification | No — owner authority. |
| 3 | **Broken pipeline — `main` has not imported since `059d01af`, and twelve heads each claim to repair it** | **Yes.** The *repair* is claimed; the deadlock is not. Nothing established which head is landable. |
| 4 | Missing universal capabilities | No — claimed by #930 and #932. |
| 5 | Missing integration contracts | No — pulse 105 executed the Farm half; #934/#935 carry the identity half. |
| 6 | Incomplete product workflows | No — Media by #30/#31, Farm by #28/#29/#30. |
| 8 | Register seventeen pulses behind | Deferred, not skipped — see §6. |

Rank 3 was taken because `main` cannot import, which makes **every** measurement in the programme
untrustworthy: no capability, contract or acceptance claim can be verified on a tree whose own
modules do not parse. It also outranks the register reconciliation, because a register written from a
broken tree records broken measurements.

## 3. What the deadlock actually is

`main` at `c49f6e6d` raises, when the boot guard is executed:

```
tests/test_boot_syntax_boundary.py::test_every_tracked_python_file_parses
  solspire/platform_workspace_router.py: SyntaxError: expected 'except' or 'finally' block (line 1554)
```

`record_event` — introduced by `059d01af` (PR #917) — lost its `except WorkspaceError` clause, and the
next route decorator sits inside the `try` body. Measured consequence: the three suites that import
the platform raise **3 collection errors and execute zero tests**.

The gate that exists for exactly this did not fail silently. It ran, on the push to `main`, and it
failed — at `059d01af`, again at `52bbb2e7`, and again at `3a44a6ed`:

```
$ gh api .../actions/workflows/boot-syntax.yml/runs?event=push
2027-01-01T21:31:57Z failure 3a44a6ed
2027-01-01T21:29:05Z failure 52bbb2e7
2027-01-01T21:26:55Z failure 059d01af
2027-01-01T21:25:16Z success 5727edfe     <- the commit before the break
```

PR #917 merged with **13 of 19 checks failing**, including `boot-syntax` and `test`, and `main` has
carried the break since. This is not a selector defect: the gate was selected and it bit. Turning a
red gate into a blocking one is a repository-settings act (required checks / rulesets), which pulse 98
and #924's R-03 both record as **human-only**.

Twelve heads were then opened against that broken `main`. Six of them repair or surround the same
`except` clause, and **none was proven landable** — so no human could choose one without re-deriving
the whole queue. That is the blocker this pulse removes.

## 4. The bounded move — adjudicate the queue by execution

Not a thirteenth repair. The queue already contains the correct one; what it lacked was measurement.

### 4.1 One head is fully green, and it is the only one

| PR | Head | Checks `success` | Checks `failure` |
| --- | --- | --- | --- |
| **#933** | `0d0610a3` | **24** | **0** |
| #929 | `0a544730` | 20 | 3 |
| #932 | `a20ff8e3` | 18 | 2 |
| #928 | `fe0109a1` | 17 | 3 |
| #930 | `86694c17` | 13 | 3 |
| #936 | `2bcc9560` | 11 | 5 |
| #927 | `bcd40b6b` | 10 | 5 |
| #931 | `bfaf2701` | 10 | 3 |
| #934 / #935 | `3caa0298` / `591fff64` | 8 / 8 | 0 / 0 |
| #924 | `1c8c236a` | 7 | 0 |
| #926 | `7b0193e1` | 4 | 2 |

`#933` is `MERGEABLE` / `CLEAN` and its 24 successes include **both** `integration-proof` matrix legs
(media and farm), `router-composition`, `security-metadata`, `console-contract`, `stellar-contract`,
`posture-currency`, `persistence-contract`, `audit-chain`, `adapter-conformance`, `boot-syntax` and
`test`. It also binds all eleven universal types:

```diff
 BOUND_TYPES: tuple[str, ...] = (
     "ORGANISATION", "WORKSPACE", "PROJECT", "TASK", "APPROVAL", "DELIVERABLE",
-    "ASSET", "RESOURCE", "PRODUCTION",
+    "ASSET", "RESOURCE", "PRODUCTION", "EVENT", "PERSON",
 )
```

### 4.2 Every other head's red checks are downstream of the break

The reference set is the 12 checks that fail on `main`'s own broken tree at `059d01af`. Classified
against it (evidence: `evidence/pulse-114/per-head-failing-checks.txt`):

| Head | Failing checks | Class |
| --- | --- | --- |
| #936 | test, boot-syntax, console-contract, stellar-contract, posture-currency | **all 5 in the reference set** — import-caused |
| #927 | mvp2-validation, boot-syntax, router-composition, security-metadata, adapter-conformance | all 5 in the reference set |
| #928, #929, #930 | adapter-conformance, router-composition, security-metadata | all 3 in the reference set |
| #931 | adapter-conformance + **both** integration-proof legs | mixed — see below |
| #932 | native-arkadia-golden-workflow, adapter-conformance | 1 import-caused, 1 live external provider |
| #926 | bundle-beta-evidence, beta-beta-02-hausa | **both outside the reference set — unexplained by the break** |

**#931 is not merely downstream.** Its stated purpose is to restore the integration-proof job, and on
its own head **both** proof legs fail while `#933` succeeds both. `#933` therefore carries a working
restore of the same job; `#931` is **subsumed**, not a competing repair.

**#932 is stacked on a PR head.** Its base is `feat/event-read-surface-01`, not `main`. In a repository
with no branch protection and squash merges, that is the exact shape that stranded the #910/#911/#913
stack (pulse 98: merged into a parent *branch*, never reachable from `main`). It must be re-targeted
**after** the repair lands, not merged as-is.

### 4.3 The landable unit is green by construction, and it was verified twice

CI on the exact head:

```
$ gh api .../commits/0d0610a3/check-runs   ->  24 total, 24 success, 0 failure
```

Full suite, executed this pulse in this sandbox on both trees with one command each:

| Tree | Result | Distinct `FAILED`/`ERROR` nodes |
| --- | --- | --- |
| `main` `c49f6e6d` | 121 failed, 6136 passed, 190 errors | **306** |
| `#933` `0d0610a3` | 11 failed, 7056 passed, 1 error | **12** |

Node-set delta by identity (`comm`, not counts): **294 repaired, 0 introduced**. This independently
reproduces #924's 294-node figure from a different sandbox and a different measurement path.

The 12 survivors are **all 12 also in `main`'s set** — no regression — and each has a known cause: the
CE-01 `weaver.autonomy` module-vs-package collision (sovereign-reserved), the ten
`test_mission_lifecycle_adapter_contract.py` nodes that need `web/arkadia_console/node_modules/typescript`
(absent here), and one pre-existing Firebase-persistence pin. A green repair is not a green suite, and
this record does not claim one.

### 4.4 The queue composes, and the append resolver is load-bearing

Driven through the repository's own instrument (`scripts/programme_queue_composition.py`), which merges
in a throw-away detached worktree and holds no credential:

- **A** `#933` alone onto `main`: **CLEAN**.
- **B** `#933, #931, #936, #935, #934, #926, #924`: **all compose**; four steps resolve as
  `RESOLVED_APPEND_ONLY` on the register, the rest are `CLEAN`.
- **C** `#933, #930, #932`: **CLEAN** — the stacked pair re-targets cleanly onto the repair.
- **D** negative control — `#933, #936` with `--resolve-append` withheld: **UNRESOLVED** on
  `docs/programme/ARK-ECOSYSTEM-001-REGISTER.md`.

D is why B is worth anything: the instrument was not made permissive to obtain a green answer. A clean
merge is still not a green tree, and this pulse does not claim the composed tree of B or C was
test-executed; only A was, twice (§4.3).

## 5. The order a human can act on

1. **Merge #933.** One merge restores `main`'s import boundary, binds `EVENT` and `PERSON` (11/11
   universal types), restores the integration-proof job, and turns twelve red gates green.
2. **Re-measure, do not repair, the rest.** #936, #927, #928, #929, #930, #931 and #932 were all
   measured against a broken base. After step 1 each must be re-read at its own head; several are
   subsumed by #933 (#927, #928, #929, #931).
3. **Re-target #932 onto `main`** before it is merged. It currently targets a PR head.
4. **Investigate #926's two failures** — `bundle-beta-evidence` and `beta-beta-02-hausa` are outside the
   import-break reference set and nothing in this pulse explains them.
5. **Close the gate hole** — require `boot-syntax`, `test` and `router-composition` on `main` and give
   the full suite a `push` trigger (pulse 113 wired the trigger on #936; required checks are settings).

Steps 1, 3 and 5 are human acts. Steps 2 and 4 are measurements this pulse made possible.

## 6. What this does not do

- **No merge, no deployment, no production data, no credential change, no acceptance.** The
  composition happened in `/tmp` worktrees; the full-suite runs wrote only to their own worktrees.
- **No thirteenth repair.** The queue already carried the correct one; adding a competitor would have
  deepened the deadlock this pulse exists to resolve.
- **No gate closed.** G5 for `main` stays **FAIL** until #933 merges; G2/G4 for Arkadia One stay
  **BLOCKED** on the same act.
- **No claim that #933 is a design I would have chosen.** It is measured as *sufficient and
  non-regressive*; whether its composition is the right review boundary is the owner's judgement.
- **The register on `main` is still seventeen pulses behind.** §38 below is one section, not the
  reconciliation; that remains pulse 105's named next move and is deferred by rank, not dropped.

## 7. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**PULSE:** 114
**SANDBOX:** fresh session; `main`, all twelve open heads and their check-runs re-read from GitHub
before any mutation
**DELIVERABLE:** Arkadia One (Deliverable 1) — import boundary and universal entity binding
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `c49f6e6dd1e72d6aa4fa59670efc06942353ed4e`
**FINAL SHA:** the head of `programme/pulse-114-queue-adjudication` (this record's branch)
**BOUNDED MOVE:** adjudicate the twelve-head repair queue by execution — establish which single head
restores `main`, prove it on its own tree, classify every other head's red checks against the
import-break reference set, and measure whether the queue composes and in what order.
**IMPLEMENTATION:** no source change. This pulse is measurement and record: five captured evidence
files, this pulse record, a §8 append to `QUEUE-COMPOSITION-01.md`, and register §38.
**TESTS:** boot guard both trees (`1 failed, 12 passed` → `13 passed`); platform suites both trees
(`3 collection errors, 0 tests` → `198 passed`); `import api.main` fails → succeeds; full suite both
trees (306 → 12 failing/error nodes, 0 introduced); four composition runs, one a negative control.
**CI:** read on the exact heads, never inferred. `#933` `0d0610a3` = 24/24 success. This branch's own
CI is **UNKNOWN** until it is pushed.
**PR:** `Arkadia-Oversoul-Prism/Arkadia` — draft, base `main`.
**EVIDENCE:** `docs/programme/evidence/pulse-114/`.
**GATES CLOSED:** none.
**GATES OPEN:** G5 for `main` (FAIL until #933 merges); G2/G4 for Arkadia One (BLOCKED on the same
act); G6 deployed leg; G7, G8, G9, G10; CONTRACT-01/02 unratified.
**BLOCKERS:** human merge of #933; required-check/branch-protection settings; merge of Media #30/#31
and Farm #28/#29/#30; Firebase credential for signature verification; CONTRACT-01/02 ratification;
#926's two unexplained failures.
**NEXT PULSE:** re-measure every remaining head **after** #933 lands and record which of them are
subsumed, so the queue returns to one open PR per lane; if #933 has not merged, take the register
reconciliation (rank 8) since no rank 3–7 work can be verified on an un-importable `main`.
**AUTHORITY REQUIRED:** merge of #933 (human-only under GOV-03/GOV-04); required checks and branch
protection; re-targeting #932; CONTRACT-01/02 ratification; any deployment or commissioning act.
**STATUS:** COMPLETE for the bounded move; no gate closed, nothing merged, nothing deployed.
