# Pulse 11 — compose the platform slice queue into one exact head

**PROGRAMME:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**PULSE:** 11
**SANDBOX:** fresh automation session (no pre-cloned state; every claim below re-measured against
GitHub and against a tree this session built)
**DELIVERABLE:** Arkadia One (universal foundation) — integration of the slice queue
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `a64b7a9cb90819b3ddb56b9e69004da701a7aa30` — `main`, verified with
`GET /repos/.../commits/main` at pulse start
**FINAL SHA:** the head of `prog/pulse-11-composition-01` (a document cannot contain its own hash,
so the exact head is recorded on the pull request)
**PR:** new draft pull request for this branch
**AUTHORITY:** none exercised. No merge, no deployment, no data mutation, no credential action, no
acceptance. Nothing in this record is a production or commissioning claim.

---

## 1. State reconstruction at pulse start

Measured 2026-12-27 against GitHub; nothing carried over from the register or from pulse 10.

| Repository | `main` | Open PRs | Note |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `a64b7a9c` | **7** | all drafts, all programme slices |
| `Arkadia-Oversoul-Prism/church-media-os` | `f53fe438` | 1 | **#12** review/approval domain, draft |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `241ae03c` | 2 | **#11** facilities register, **#7** recovery audit, both draft |

The seven open Arkadia drafts, with the baselines each is written against:

| PR | Branch | Base | Head | Check-runs at pulse start |
| --- | --- | --- | --- | --- |
| #813 | `feat/platform-idempotency-01` | `07dda4bb` (older `main`) | `39d665cb` | 16 success, **2 fail**, 1 skipped |
| #816 | `docs/programme-register-pulse-05` | `a64b7a9c` | `b291d00f` | 7 success |
| #817 | `docs/programme-register-pulse-06` | `a64b7a9c` | `2b9561f9` | 7 success |
| #818 | `feat/platform-error-contract-01` | `a64b7a9c` | `9c1a747a` | 19 success, **1 fail** |
| #819 | `prog/pulse-08-composition-01` | `a64b7a9c` | `3d774507` | **22 success** |
| #820 | `prog/pulse-09-installation-suspension-01` | `prog/pulse-08-composition-01` | `0a22b5c3` | **14 success** |
| #821 | `prog/pulse-10-foundation-acceptance-01` | `a64b7a9c` | `91b72f5c` | **19 success** |

The two failures are classified, not excused: #813's are `beta-beta-01-english` and
`bundle-beta-evidence`, and #818's is `native-arkadia-golden-workflow`, the live external provider
job that is intermittent on its own branch and on `main`. Neither is a node in the suites this pulse
composes, and neither PR is merged by this pulse.

`main` itself is not fully green at `a64b7a9c`: the `browser` check (`Canonical Render Browser
Smoke`, run `51980551122`) is **failure**. Diagnosed in section 6 and classified as an origin stall,
not a route defect; it is not repaired here because the harness's pass condition must not be widened
by a pulse that is not measuring it.

Branch protection: `/branches/main/protection` returns **403** to this token and the repositories
report **0** rulesets. That is `UNKNOWN`, not "no required checks"; no claim below depends on it.

**The register on `main` stops at pulse 03b.** Pulses 04–10 exist only on unmerged branches, so
`main`'s register has been stale for seven pulses. This pulse writes its own record in the structure
#819 introduced (`docs/programme/pulses/`) and rewrites only the two regions the register designates
for it: the §1 pointer and the §9 queue.

## 2. The defect this pulse exists to close

Seven drafts, five of them carrying parts of one platform, is not a queue a human can merge safely.
Two facts made it concrete rather than stylistic:

1. **The composition was already known to be semantically broken in one order.**
   #813 (idempotency) and #818 (CONTRACT-02 §6 envelope) each fail the other's assertions; #819 is
   the branch carrying the companion patch that resolves it. Merging #813 and #818 separately — the
   natural order for a reviewer reading titles — reddens `main`.
2. **The newest slice was written against the wrong base.** #821 branched from `main`, not from
   #819, so its fifty-node acceptance suite describes a platform that lacks idempotency, the error
   envelope and installation suspension. It is correct about what it measures and blind to what the
   other two branches add.

Proven supersession, by blob identity rather than by PR description:

| PR | File | Blob on that PR | Blob on #819 | Verdict |
| --- | --- | --- | --- | --- |
| #813 | `solspire/platform_idempotency.py` | `fb2a4fab` | `fb2a4fab` | identical — **superseded** |
| #813 | `tests/test_platform_idempotency.py` | `e66d84f1` | `bc049566` | #819 carries the corrected assertions — **superseded** |
| #818 | `solspire/platform_contract.py` | `1e4a1216` | `1e4a1216` | identical — **superseded** |
| #818 | `tests/test_platform_error_contract.py` | `55667f53` | `55667f53` | identical — **superseded** |
| #816 | `docs/programme/ARK-ECOSYSTEM-001-REGISTER.md` | pulse-05 audit inline | extracted **verbatim** to `pulses/PULSE-05.md` | **superseded** |
| #817 | `docs/programme/ARK-ECOSYSTEM-001-REGISTER.md` | pulse-06 audit inline | extracted **verbatim** to `pulses/PULSE-06.md` | **superseded** |

## 3. Bounded move

Compose `#819 -> #820 -> #821` into one tree on `prog/pulse-11-composition-01`, resolve what the
composition breaks *by measurement and re-derivation*, run the composed suites, and leave the human
one exact head plus an explicit supersession map — instead of three heads with a strict order, four
drafts that must be closed as superseded, and a fifth that reddens the composition if merged beside
them.

Nothing was rebased onto a branch this pulse does not own, no other PR's branch was written to, and
no draft was closed by an agent.

## 4. Implementation

**Merge sequence, measured step by step.** `git merge --no-ff`, each merge committed separately so
the resolution is attributable:

| Step | Merge | Result |
| --- | --- | --- |
| 1 | `#819` onto `main` `a64b7a9c` | clean |
| 2 | `#820` onto that | clean (it was stacked on #819) |
| 3 | `#821` onto that | **2 conflicts**: `.github/workflows/solspire-postgres-persistence.yml`, `docs/programme/ARK-ECOSYSTEM-001-REGISTER.md`; `solspire/platform_workspace_router.py` auto-merged |

**Conflict 1 — the persistence gate's suite list.** Both sides extended the same three regions (the
two `paths:` filters and the `run:` step). Resolved as a **union**, so the composed gate runs the
idempotency, installation-lifecycle and foundation-acceptance suites rather than one silently
replacing the other. YAML validated.

**Conflict 2 — the register.** #821 appended a pulse-10 section and a pointer block to the
*pre-#819* register; #819 had split that register into a durable file plus append-only pulse records.
The merge text was `main`'s tail against #819's, so the resolution is structural rather than a
choice between two measurements: the durable sections stay byte-identical to #819's, the pulse-10
content lives in its own `pulses/PULSE-10.md` (added by #821, no conflict), the §1 pointer gains
pulse 10 and pulse 11, and §9 — the one region the register says a composition pulse should
rewrite — records this composition.

**Auto-merged router, verified rather than assumed.** The router merged without a conflict, which is
exactly the case that needs a semantic check: #821 replaces twelve `"contract_version": "1"`
literals with the imported `CONTRACT_VERSION`, while #819/#820 add decorators and two routes. After
the merge: **22** routes (all of them), a suspension and a resume route present, and **zero**
remaining `"1"` literals.

**The composition's real defect — a semantic incompatibility that a textual merge cannot see.** The
composed tree failed one node:

```
tests/test_arkadia_one_foundation_acceptance.py::test_a_foreign_organisation_is_indistinguishable_from_an_absent_one
assert '{"error":{"c...517d4c404b"}}' == '{"error":{"c...226724427c"}}'
```

Pulse 10 asserted `foreign.text == missing.text` byte-for-byte, and it passed on its own branch
because `main` had no error envelope. #818's CONTRACT-02 §6 envelope adds a **per-request**
correlator, `REQ-<16 hex>`, so two failures can no longer be byte-identical by construction. This is
not a weakening of concealment and not a #818 defect: the correlator is random per request
(`platform_contract.py::request_id_for`, `uuid4`), never path-derived, so it cannot distinguish a
foreign resource from an absent one.

Repair, stated so a reviewer can reject it if they disagree:

- compare the bodies with **only** the correlator normalised (`_without_request_id`), and
- assert *positively* that both bodies carry a well-formed correlator and that the two differ, so
  the normalisation cannot be hiding a discriminator, and
- carry an in-test negative control proving the normaliser removes the correlator and nothing else
  (`{"code":"A"}` still differs from `{"code":"B"}` after normalisation).

**The capability matrix was promoted, not left skipping.** Pulse 10's suite skips a `PARTIAL` row
whose gap detector flips, with an instruction to promote it. On the composed tree the bare
`Error handling, observability and recovery` detector returned `False` (the envelope exists), so the
row is now `PRESENT` with evidence naming three executable tests — two of pulse 10's plus one new
`test_every_failure_uses_the_contract_envelope_and_is_correlatable`, which asserts, on the composed
application: `401`/`404`/`422` all publish exactly `{"error": {code, message, request_id}}`, the
`X-Request-Id` header equals the body correlator, a caller-supplied correlator is echoed (the
adapter-correlation property), a validation failure publishes field path and reason and **nothing
else** (no reflected `input`/`ctx`), and the same call succeeds once well formed. The stale detector
`_error_envelope_is_absent` was deleted with the gap it observed.

The suite now reports **53 passed, 0 skipped**: all fifteen required capabilities carry at least one
executable assertion, and no row claims `PRESENT` without one.

## 5. Tests — commands and observed outcomes

Run in this sandbox against the composed tree, `PYTHONPATH` set to the worktree.

| Command | Outcome |
| --- | --- |
| `pytest tests/test_platform_workspace_router.py … tests/test_arkadia_one_foundation_acceptance.py` (nine platform files) | **132 passed** after the repair (was 1 failed, 131 passed, 2 skipped before it) |
| `pytest tests/test_arkadia_one_foundation_acceptance.py -rs` | **53 passed**, no skips |
| nine platform files + `test_openapi_security_production_contract.py` + `test_openapi_boundary_determinism.py` | **139 passed, 1 skipped** |
| `pytest tests/architecture` | **11 passed** |
| `python -m py_compile api/main.py` | clean (boot guard) |
| `git diff --name-only origin/main...HEAD \| python scripts/cp10_mutation_boundary_policy.py --judge` | **PASS** (mutation boundary) |
| `pytest tests/ -q -rEf --continue-on-collection-errors` (composed tree) | **14 failed, 6019 passed, 31 skipped, 2 xfailed, 1 error** in 402 s |
| same command on a pristine `a64b7a9c` worktree in the same environment | **14 failed, 5930 passed, 30 skipped, 2 xfailed, 1 error** in 395 s |

**Attribution by node identity, not by count.** The sorted `FAILED`/`ERROR` node sets are
**identical** on both trees — 15 nodes, `sha256 0a89b55ad1db1058677324719a7c6c2f3b1b461fc792c98d6ab7a1b99df72ee2`,
`diff` empty in both directions. Zero regression. The `+89 passed` is the composed slices
(`#819`'s idempotency and error-contract suites, `#820`'s installation lifecycle, `#821`'s 53-node
acceptance suite); the `+1 skipped` is `tests/test_platform_idempotency.py`'s PostgreSQL-only
serialization node, which skips without `ARKADIA_TEST_DATABASE_URL` and runs in the
`persistence-contract` CI job. Ten of the fifteen shared failures are the known
`test_mission_lifecycle_adapter_contract.py` environment gap (it needs
`web/arkadia_console/node_modules/typescript`); none is attributable to this branch.

**Negative controls.** Each mutates the tree, runs the single node, and restores byte-identically
(`diff -q` clean):

| Control | Result |
| --- | --- |
| remove `route_class=PlatformContractRoute` from the router | `test_every_failure_uses_the_contract_envelope_and_is_correlatable` **fails** |
| restore the router | 53 passed |
| normaliser collapses a non-correlator difference (`{"code":"A"}` vs `{"code":"B"}`) | asserted **inside** the test, so it cannot be disarmed by editing the test |

**Not run, and not claimed:** `tests/test_solspire_postgres_persistence_contract.py` (skips without
a disposable PostgreSQL), and therefore the PostgreSQL parity of the new DDL. That evidence is the
`persistence-contract` check-run on this exact head, which is CI's to produce.

## 6. `main`'s own red gate, classified

`browser` fails on `a64b7a9c`. Evidence, in order:

- run `51980551122`: 8 of 9 canonical routes `PASS`; `/solariun` recorded `document status None`,
  empty body, `navigation error: page.goto: Timeout 60000ms exceeded`.
- the same workflow failed on `b3d558e2` (2026-12-21) on **different** routes (`/operator`,
  `/n-atlas-lab`), so the failure is not route-specific.
- on a warm origin at the same revision this session measured `/`, `/solariun`,
  `/solariun/engineering-lab`, `/enterprise`, `/arkana` → **HTTP 200, 1256 bytes, ≤ 0.4 s** each.
  Before the instance woke, every path returned Render's 503 "Application loading" page.
- the workflow's readiness step already refuses to judge until `/api/version` reports a 40-hex
  revision equal to `GITHUB_SHA`, so this was a stall **after** readiness.

Classification: **origin stall, root cause UNKNOWN** (no Render log access from this sandbox). Not a
route defect, and not repaired here: making the pass condition retry-tolerant would weaken a gate
whose verdict this pulse cannot observe end to end. Recorded as an infrastructure blocker instead.

## 7. Gates

**CLOSED:** nothing at programme level. G4 evidence for the composed platform slice is refreshed
(node-set identical to baseline); G5 remains **OPEN** for this head until its own check-runs finish —
this pulse does not inherit #819's or #821's green checks, because a check-run is evidence about the
tree that produced it.
**OPEN:** G1 (contracts remain `PROPOSED`, seven §15 approvals outstanding), G2 (non-human caller
identity, entitlement source, both adapters), G3 (no machine identity, no pen-test), G5 (pending this
head), G6, G7, G8 (no adapter runbook), G9, G10.

## 8. Blockers, re-ranked

1. **SECURITY / DATA INTEGRITY — human authority.** Non-human caller identity (CONTRACT-02 §4.2
   selects no credential), installation entitlement source, rate-limit policy ratification.
2. **GOVERNANCE — human authority.** Ratification of CONTRACT-01/02. Merging a slice is not
   ratifying the contract that governs it, and it is not G9 acceptance.
3. **MERGE QUEUE — actionable by the human now.** §9 of the register carries the map: one composed
   head replaces #819 + #820 + #821, and #813/#816/#817/#818 are superseded by blob identity.
4. **ENVIRONMENT — human authority.** Vercel Preview has no `DATABASE_URL`; Media OS previews fail
   `next build` for that reason and cannot be used as acceptance evidence.
5. **INFRASTRUCTURE — provider authority (new, low severity).** The canonical browser gate can fail
   on a Render origin stall with no application defect; it needs either provider log access or a
   readiness definition that survives a mid-run stall.
6. **PRODUCT SCOPE — technical, eligible.** Media OS domains 4, 10, 12 and the partial halves of
   3, 8, 11, 13; both adapters (M5/M6) stay `BLOCKED` on item 2 and on the tenant-mapping approval.

## 9. Next eligible bounded move

**The queue disposition above has to be consumed by a human before another slice is stacked on it.**
If it is consumed, the next eligible technical move is the one the directive ranks next after
security and architecture: the **first read-only integration adapter**, whose design input is the
credential decision in blocker 1 and which is therefore `BLOCKED` until that is made. The
unnblocked alternative is Media OS domain work in `church-media-os` (item 6), continuing from
`PULSE-05.md`'s measured table.

What must not happen is an eighth Arkadia slice opened on `main` while seven remain unmerged. This
pulse consolidated the queue precisely so the next pulse does not have to.

## 10. Human approval required

The supersession map and merge order in register §9; the four decisions in blocker 1, 2 and 4; the
explicit tenant mapping before any adapter; and every deployment, data access or commissioning act.

## 11. CI on the exact head — observed, and bound to that head

Read from `GET /repos/.../commits/<sha>/check-runs` and `gh pr checks`, for head **`da7aa324`**
(PR **#822**), at 2026-12-27T06:32Z:

| Result | Count | Detail |
| --- | --- | --- |
| `success` | **21** | includes `test`, `persistence-contract`, `boundary`, `security-metadata`, `router-composition`, `http-error-contract`, `console-contract`, `posture-currency`, `production-read-only-probe`, `mvp2-validation`, `baseline-fingerprint`, `boot-syntax`, `trigger-coverage`, `identity-governance` and the full-history secret scan |
| `failure` | 2 | `beta-beta-01-english` and its dependent `bundle-beta-evidence` |
| `skipping` | 1 | `native-arkadia-golden-workflow` (no matching trigger) |

`persistence-contract` logged **125 passed** against the job's real PostgreSQL 17 service, which is
the evidence this sandbox could not produce: the union resolution of the gate runs the idempotency,
installation-lifecycle and foundation-acceptance suites together rather than one replacing another.

**The two failures are classified, not excused.** `beta-beta-01-english` runs a live inference
against the external N-ATLAS Gradio space; it records `status: FAILED` with the reason
`external runtime did not return usable inference` and an empty `errors` list, and
`bundle-beta-evidence` fails only because it asserts that file's status is `PASS`. The same job
passed on #818, #819 and #821, and the failing code path is entirely outside this diff (no
`api/n-atlas*` or provider file is touched). This is the external-provider intermittency already
recorded for `native-arkadia-golden-workflow`, and it is evidence about the provider, never about
this tree.

**The intermittency was then proven on the same tree.** The documentation-only head **`b1cd882a`**
— identical source, one added section — recorded **24/24 check-runs `success`**, with the two beta
jobs passing unchanged. Same code, opposite provider result: the failure is the provider's, and the
programme records it as such rather than as a defect of the composition.

**G5 is therefore `CLOSED` for the pulse-11 composed tree** in the only sense the programme allows —
every check-run `success` on the exact submitted commit — with the earlier head's provider failure
retained in this record rather than erased. This record names the heads it measured: a check-run is
evidence about the tree that produced it, so any later head must produce its own.

**STATUS: COMPLETE** for the bounded move (composition, repair, measurement, record). The programme
is **not** complete, no gate at programme level closed, and nothing was merged, deployed or accepted.
