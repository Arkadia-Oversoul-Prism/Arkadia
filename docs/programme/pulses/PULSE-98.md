# Pulse 98 — the architecture gate was red, and nothing executed it at the revision that made it red

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 98
**Sandbox:** fresh session; live `main`, the open queue and all three canonical repositories re-read before any mutation
**Deliverable:** Arkadia One (Deliverable 1) — broken architecture gate (directive §F rank 3)
**Directive §J report:** section 9

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Every row below was re-read from GitHub and from the live
repository.

| Claim inherited | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = the pulse-92 merge | `git ls-remote origin refs/heads/main`, `git rev-list --left-right --count HEAD...origin/main` | **`b2ad91ef`**, local tree identical to live `main` (`0 0`) |
| Arkadia open drafts = 5 | `gh pr list --state open` | **5** — #909, #910, #911, #912, #913; **all draft** |
| The queue is a stack | `gh pr view <n> --json baseRefName` | **it is**: #909 on `main`, #910 on #909's head, #911 on #910's, #913 on #911's; #912 is docs-only on `main` |
| The five heads are green | `commits/<head>/check-runs` (full 40-char SHAs) | **all five 0 failures** (24 / 23 / 23 / 8 / 19 check-runs) |
| Arkadia `main` is red on four checks | `commits/b2ad91ef…/check-runs` | **confirmed**: 4 `failure`, 12 `success`, 2 `skipped` = 18 |
| Media OS `main` = `93acb10f`, green | `git/ref/heads/main` + check-runs | **confirmed** `93acb10f`, `validate` and `Typecheck, lint, tests, build` both **success**, **0** open PRs |
| Farm OS `main` = `8c6c6ac`, red | `git/ref/heads/main` + check-runs | **confirmed** `8c6c6ac`; `validate` and `validate-and-test` **failure** |

**Correction to the pulse-97 record, stated rather than silently applied.** Pulse 97 recorded
"4 failure, 13 success, 2 skipped" at `b2ad91ef`. The live tally at the same SHA is **12** success,
not 13. The four engineering reds and the two skips are identical. This section supersedes that count.

### 1.1 `main` moved twice while this pulse was open, and three "merged" PRs are not on it

Re-measured after this branch was pushed, because a base recorded at pulse start is a **historical**
statement and not a description of the tree a reader will find:

| `main` | Event |
| --- | --- |
| `b2ad91ef` | pulse-start base (pulse 92) |
| `8411f664` | **#909 merged** — pulse 93, the Deliverable routes restored |
| `08898620` | **#912 merged** — pulse 96 forensics; **live `main`** |

Two consequences, both measured rather than assumed.

**`main` is now green.** `commits/08898620…/check-runs` reports **4 `success`, 1 `skipped`, 0
`failure`** — including `Deployed revision is the pushed revision`, so the deployment drift that
pulses 92 and 97 recorded as `MISMATCH` is closed. **By a human act, not by this pulse.** §F rank 3 is
now empty for Arkadia.

**#910, #911 and #913 report `MERGED`, and none of their content is on `main`.** They were stacked
PRs, so each merged into its **parent branch**, not into `main`:

| PR | base | merge commit | ancestor of `main` |
| --- | --- | --- | --- |
| #910 (Asset entity) | `fix/platform-deliverable-routes-restore-01` | `07cbbed1` | **NO** |
| #911 (Resource entity) | `feat/platform-asset-entity-01` | `b0398de4` | **NO** |
| #913 (PRODUCTION envelope) | `feat/platform-resource-entity-01` | `b4fb3f00` | **NO** |

Because #909 was **squash**-merged (`8411f664`), its branch is no longer an ancestor of `main`, and
the three merges stack on top of a branch that will never reach it. The content is absent, not merely
lagging: `platform_asset_entity.py` and `platform_resource_entity.py` do not exist on `main`, and
`main`'s `BOUND_TYPES` is
`("ORGANISATION", "WORKSPACE", "PROJECT", "TASK", "APPROVAL", "DELIVERABLE")` — six of nine.

`MERGED` is a property of the pull request, not of the deployment tree. This is the same class as the
register's existing "a merge API success alone is not integration verification", and it is recorded
here as the programme's highest-ranked open engineering item (see §9, next pulse) rather than repaired
inside this pulse, because re-landing three entities is a different bounded move.


### 1.2 The fact that decided the move selection at pulse start (superseded by §1.1)

**Measured at pulse start; §1.1 supersedes the current state.** `main` was red on four checks.
Three were repaired on #909 and the fourth was deployment drift, so directive §F rank 3 for Arkadia
was **BLOCKED on human merges and on deployment authority** — not on engineering. That is why the
move was selected in the *other* rank-3 site. Pulse 96 had already taken rank 3 in Farm OS, where the repair is **green on #28**
(`validate` and `validate-and-test` both `success`, `MERGEABLE`/`CLEAN`), which is also BLOCKED on a
merge.

There is, however, one **rank-3 failure that belongs to nobody and needs no merge**, and it is not in
that check-run list at all:

```
tests/architecture/test_layer_boundaries.py::test_no_layer_inversions
  • docs/programme/evidence/pulse-82/legacy-db-probe.py:
    Layer 5 imports from Layer 2: 'solspire.organisation_workspace_manager' (violation of ADR-015)
```

`pytest tests/architecture -q` on `main` is **1 failed, 10 passed**. And **no architecture gate ran at
`b2ad91ef`**: `architecture-budget.yml` is path-filtered to `api/**` and `tests/architecture/**`, and
the pulse-92 merge touched neither, so `commits/b2ad91ef…/check-runs` names **no** architecture job.
The gate was red and unexecuted at the same revision — the repository's recurring "a guard no
workflow executes is decoration" class, here in the *selector* rather than in the guard.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | **Security** — F-2 (dev-mode JWT signatures unverified) | **No.** `tests/test_auth_deployment_posture.py` pins the dev-mode fallback as intended contract, so changing it changes when authentication is enforced — an authority-model change reserved to the owner. |
| 2 | Architectural dependencies — CONTRACT-01/02 ratification | No — owner authority. |
| 3 | **Broken pipelines** — Arkadia's four red checks | **No.** Three are repaired on #909; the fourth is deployment drift (ADR-016, human). |
| 3 | **Broken pipelines** — Farm OS `main` | **No.** Repaired and green on #28; needs a human merge. |
| 3 | **Broken pipelines** — **the architecture suite on `main`** | **Yes.** Attributable to engineering, unclaimed by any open head, needs no merge, and is the only red gate in the programme in that position. |
| 4 | Missing universal capabilities — `PERSON`, `EVENT` | Eligible but lower-ranked, and neither has a surface or a consumer (§D.1 item 8 is complete for every entity that exists). |
| 5–8 | Contracts, product workflows, acceptance, docs | Blocked by rank 3 / owner authority. |

Rank 3 was selected, in the only repository and the only gate where rank 3 was actually free.

Pulse 97 recommended exactly this move and framed the question correctly: *decide whether evidence
scripts belong in the scanner's domain or in an exclusion.* This pulse decides it, and the reason is
section 3.

## 3. The bounded move

Pulse 97's phrasing offered a choice. The measurement removes it: **the artifact cannot be fixed.**

`legacy-db-probe.py` is a record of the pulse-82 measurement — it materialises a pre-migration
database, calls `OrganisationWorkspaceManager` against it, and prints what happens. Editing it to
satisfy a later gate would rewrite a measurement in order to make a check green, which is the one
thing an evidence artifact must never do. Deleting it is worse. So the defect is the **domain**:
ADR-015 governs the direction of dependencies inside the product's *import graph*, and a probe is not
a node in that graph. It exists to depend on the implementation; the implementation never imports it.
A file under `docs/` (layer 5, Constitution — "nothing depends on it") that must depend on layer 2 can
never be compliant, because depending on the implementation is its entire purpose.

| Change | Path |
| --- | --- |
| The domain boundary, declared once with its reasoning | `tests/architecture/LAYER_MAP.py` (`NON_ARCHITECTURAL_PREFIXES`) |
| The predicate, applied at the collection point | `tests/architecture/test_layer_boundaries.py` (`_in_architectural_domain`) |
| Four guards, including a live control that proves the exclusion is load-bearing | `tests/architecture/test_layer_boundaries.py` |

The exclusion is **two explicit `docs/…/evidence` prefixes**, not `docs`, and not a per-file
exemption. It is declared in `LAYER_MAP.py` rather than worked around at a call site, because the
allowlist must be written once — the register's CP10 lesson — and because a second copy drifts.

**Four guards, each answering a different way this exemption could be wrong:**

1. **`test_every_evidence_probe_is_outside_the_architectural_domain`** — every `.py` under a declared
   prefix is outside the domain, exists, and is reported by no violation. The corpus is derived from
   the filesystem the scanner itself walks, so a probe added later is judged rather than escaping by
   being left out of a literal. It refuses to pass on an empty corpus: an exemption that covers
   nothing proves nothing.
2. **`test_the_exclusion_covers_no_product_code`** — every prefix is under `docs/`, names an
   `evidence` directory, and is at least three segments deep; named product modules
   (`api/main.py`, `kernel/tts.py`, `solspire/platform_workspace_router.py`, `knowledge/db.py`,
   `providers/base.py`) stay in-domain; and `docs/programme/probe.py` — a sibling of the evidence
   directory — stays in-domain, so the exemption cannot be widened by adding a neighbour.
3. **`test_an_excluded_directory_cannot_host_importable_architecture`** — no `__init__.py` under an
   exempt prefix. This is the one way the exemption could hide a genuine inversion rather than a
   record: importable product code sitting outside the scanner's view.
4. **`test_the_exclusion_is_load_bearing`** — with the predicate disabled **at its definition**, the
   pulse-82 inversion must be reported again. Without it the repair is indistinguishable from a
   detector that never saw the probe, and a later editor could delete the declaration believing the
   tree had always been clean. It also fails if the probe stops importing the implementation, which
   is the signal that the exemption has become unnecessary and should be removed.

## 4. What the measurement found

`tests/architecture -q -rEf`: **1 failed / 10 passed** on `main` → **15 passed** on this branch
(11 previous nodes + 4 guards).

A green guard is not evidence that it can fail, so **three live controls** were run against the real
source. Each mutated a real file, ran the suite, and restored it **byte-identically**
(`sha256sum -c` against digests recorded before the first control):

| Control | Mutation to the real source | Result |
| --- | --- | --- |
| C1 | remove the domain filter from `collect_violations()` | **3 failed / 12 passed** — the original `test_no_layer_inversions`, the probe-domain guard and the load-bearing control |
| C2 | broaden the declaration from `docs/programme/evidence` to `docs` | **1 failed / 14 passed** — `test_the_exclusion_covers_no_product_code` |
| C3 | point the declaration at a directory holding no record | **4 failed / 11 passed** — the vacuous exemption is refused |

Digests verified `OK` after every restore.

## 5. Regression, measured by node identity

Both trees were measured in **this** environment, sequentially, with the same dependency set and the
same command:

| Tree | Result |
| --- | --- |
| `main` `b2ad91ef` | 40 failed, 6804 passed, 44 skipped, 2 xfailed, 25 errors — **65** failing/error nodes, `sha256 f2166e78…` |
| this branch | 39 failed, 6810 passed, 43 skipped, 2 xfailed, 25 errors — **64** nodes, `sha256 8452f9df…` |

`comm -23` (only on `main`) names exactly **one** node —
`tests/architecture/test_layer_boundaries.py::test_no_layer_inversions` — and `comm -13` (only on this
branch) is **empty**: zero new failing or error nodes. The `+6 passed` decomposes as the 4 new guards,
the 1 repaired node, and 1 node that is no longer skipped. Counts alone would not have said that; the
node set does.

The five domain-deriving guard suites were run separately and pass: **396 passed, 10 skipped**
(`test_architecture_budget_ci_wiring`, `test_gate_filter_selection`, `test_ci_gate_trigger_coverage`,
`test_whole_suite_tree_selection`, `test_workflow_injection_boundary`).

## 6. Gate selection — the repair is executed by the gate it is about

`tests/architecture/**` is selected by **two** workflows and both execute the suite:
`architecture-budget.yml` (`pull_request` + `push` filters on `tests/architecture/**`, step
`pytest tests/architecture -q -rEf`, and `workflow_dispatch` so it can be run against an exact
revision on demand) and `provider-routing.yml` (filter line 50, step line 128). This branch changes
`tests/architecture/LAYER_MAP.py` and `tests/architecture/test_layer_boundaries.py`, so both fire.
The gate is judged by itself, which is the strongest available signal at the repository level.

CP10 mutation boundary: **PASS** on the changed paths.

## 7. Composition hazard, stated rather than avoided

| Path | Open heads that touch it | Nature |
| --- | --- | --- |
| `docs/programme/ARK-ECOSYSTEM-001-REGISTER.md` | #909–#913 | end-of-file appends |
| `tests/architecture/*` | **none** — no open head touches the architecture suite | this branch is the sole owner |

**The composition actually happened, and it was resolved by union.** `main` advanced to `08898620`
while this branch was pushed, and the two register appends conflicted at end-of-file. It was resolved
by **merging `origin/main` into this branch** (not rebasing, and never force-pushing), keeping both
sections: `main`'s §15 (pulse 93) and this pulse's §19. **No line of either side was dropped**, and the
register's own gate was re-run afterwards.

This branch appends register **§19**. On the composed tree `main` carries §14–§15; §§16–§18 remain
claimed by open heads, so §19 collides with none of them. §18 was briefly claimed by two heads; #912
has since merged without landing a register section, leaving one claimant.

The branch is based on `main`'s pulse-92 commit and then composed with `main`'s current tip, and
deliberately not on the stack: the architecture suite has no dependency on the
Deliverable/Asset/Resource/Production routes, so this repair stays independently mergeable and
independently reversible.

## 8. What this does not do

- **No gate was closed.** `test_no_layer_inversions` goes green, which is a **G1/G5** advance on
  `main`'s architecture surface — not an acceptance. CONTRACT-01/02 remain unratified, so nothing is
  `ACCEPTED`.
- **The asset/resource/production envelope work is NOT re-landed.** #910, #911 and #913 are `MERGED`
  into their parent branches and absent from `main` (§1.1). Re-landing three entities is a different
  bounded move; it is recorded as the next one, with the recovery path in
  `docs/programme/evidence/pulse-98/drift-and-orphaned-stack.txt`.
- **No evidence artifact was edited or deleted.** `legacy-db-probe.py` is byte-identical; what changed
  is whether the scanner asks it a question it cannot answer.
- **No product capability and no product was touched.** Media OS and Farm OS are unchanged.
- **No deployed environment was contacted.** G6's deployed leg stays unmeasured.
- **No merge, no deployment, no data mutation, no credential change, no acceptance.** `main` being
  green at `08898620` and the deployment check being `success` are observations of a human's work,
  not of this pulse's.

## 9. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
**PULSE:** 98
**SANDBOX:** fresh session; live `main`, the five open heads and all three repositories re-read before any mutation
**DELIVERABLE:** Arkadia One (Deliverable 1) — broken architecture gate
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `b2ad91ef9370c5725337c160f785c8bfacbc10c8` — composed mid-pulse with `main`
`08898620a964f561410e5e600a8e48ca3dc6fc47` (#909 `8411f664`, #912 `08898620`) by merging, never by
force-push; the register conflict was resolved as a union of both sections.
**FINAL SHA:** this branch's head (recorded in the PR; a document cannot contain its own hash)
**BOUNDED MOVE:** declare that a committed evidence probe is outside the architectural domain, because
ADR-015 governs the import graph and a probe is not a node in it — narrowly (two `docs/…/evidence`
prefixes), once (in `LAYER_MAP.py`), and with four guards that refuse a vacuous, over-broad, or
unfalsifiable exemption.
**IMPLEMENTATION:** `NON_ARCHITECTURAL_PREFIXES` in `tests/architecture/LAYER_MAP.py`;
`_in_architectural_domain` applied in `collect_violations()`;
`tests/architecture/test_layer_boundaries.py` +4 guards. Two files changed, no workflow change, no
evidence artifact touched.
**TESTS:** architecture suites **15 passed** (was 1 failed / 10 passed); 396 passed / 10 skipped across
the five domain-deriving guard suites; 3 live source controls, each reddening exactly its nodes, every
file restored byte-identically; full suite on the pre-merge head **39F / 6810P / 43S / 25E**, node set
**64** vs `main`'s **65**, `comm -13` **empty**; the same suite re-run on the composed tree records its
own result in `docs/programme/evidence/pulse-98/regression-composed.txt`; CP10 **PASS**.
**CI:** the branch's own check-runs are read after the push and recorded in the PR body. G5 is
**UNKNOWN** until then, not claimed.
**PR:** draft, base `main` — #914.
**EVIDENCE:** `docs/programme/evidence/pulse-98/` (`architecture.txt`, `controls.txt`,
`control-c1.txt`, `control-c2.txt`, `control-c3.txt`, `gate-wiring.txt`, `regression.txt`,
`regression-node-set-main.txt`, `regression-node-set-branch.txt`, `drift-and-orphaned-stack.txt`).
**GATES CLOSED:** none.
**GATES OPEN:** G1/G5 advanced (architecture); G2/G3/G4 unaffected this pulse; G6 deployed leg
unmeasured; G7, G8, G9, G10 open; CONTRACT-01/02 unratified.
**BLOCKERS:** §F rank 1 (F-2, reserved to the owner); rank 2 (contract ratification); rank 3 **empty
for Arkadia** — `main` is green at `08898620` — and Farm OS still awaits a human merge of green #28;
rank 4 is now the real constraint, and it is a **loss rather than an absence**: ASSET and RESOURCE do
not exist on `main` and PRODUCTION is unbound, because #910/#911/#913 merged into their parent branches
(§1.1).
**NEXT PULSE:** **re-land the orphaned stack.** Branch from `main`, merge `b4fb3f00` (the stack tip as
merged into #911's branch), re-derive rather than re-apply the `BOUND_TYPES`, producer and
`LEGACY_KEYS` lists, re-derive the OpenAPI boundary fixture from the composed schema, run the entity,
envelope and foundation suites plus the full suite, and open one PR. This outranks the Media OS adapter
proof because it recovers capability the programme already believes it has: a merged PR whose content
is not on `main` is worse than an unmerged one, since the register counts it as done. The Media OS
adapter proof (§D.2 items 1–9, G6's undemonstrated leg) remains the next move after it, and Media OS
is the only deliverable with a green `main` and no queue contention.
**AUTHORITY REQUIRED:** merge of this branch and of Farm OS #28 (human-only under GOV-03/GOV-04); a
decision on re-landing the orphaned stack, since re-opening or re-targeting already-merged PRs is a
human act; ratification of CONTRACT-01/02; the F-2 dev-mode authorization decision; branch protection
/ required checks for `main`, since a green `main` today is a human's diligence and not an enforced
gate; any commissioning act.
**STATUS:** COMPLETE for the bounded move; no gate closed, nothing merged, nothing deployed.
