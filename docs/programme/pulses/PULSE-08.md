## Pulse 08 — merge-queue reconciliation and register composability — 2026-12-27

**PROGRAMME:** Arkadia Ecosystem Integration Programme
**PULSE:** 08
**SANDBOX:** fresh automation session; no pre-cloned state carried over — all three repositories,
the six open PRs and every check-run were re-read from GitHub in this session
**DELIVERABLE:** programme-level (Arkadia One integration substrate); no product possesses this work
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `a64b7a9cb90819b3ddb56b9e69004da701a7aa30` (`origin/main`, verified with `git ls-remote`)
**FINAL SHA:** code head `57ab1e05d47c3c40690dce3f51c3c9331eb16698` on
`prog/pulse-08-composition-01`, **22/22 check-runs `success`** (see *CI* below). The commit that
carries this record is the one after it and is docs-only; a record cannot contain its own hash.
**PR:** #819 (draft)

### Pulse-start re-verification (previous pulse checked before any work)

| Claim from pulses 04 to 07 | Verified how | Result |
| --- | --- | --- |
| Arkadia `main` = `a64b7a9c` | `git ls-remote` | confirmed |
| church-media-os `main` = `f53fe438` | `git ls-remote` | confirmed; `CI` and validation green on `main` |
| rhema-farm-os `main` = `aa422a4b` | `git ls-remote` | **contradicted** — `main` is `241ae03c`; the register was stale, corrected here |
| Four Arkadia PRs open and draft | `gh pr list` | confirmed: **#813**, **#816**, **#817**, **#818** |
| Media OS #12 and Farm OS #11 open | `gh pr list` per repository | confirmed, both draft |
| #813 / #818 CI | `gh pr checks` | both green except the live external-provider flake (`beta-beta-01-english` + `bundle-beta-evidence` on #813; `native-arkadia-golden-workflow` on #818) — the documented `N-ATLAS` intermittency, which is a property of the provider, not of a tree |
| #810/#811/#812/#11 merged as recorded by pulse 03b | `git log` on `main` | confirmed |

Nothing else in the prior records was contradicted. The rhema-farm-os row is the only stale value,
and it was stale because a pulse recorded a `main` it had not re-read.

### Why this bounded move, and why not an adapter

Directive section F ranks security and architectural dependencies first, and this programme's
remaining work is dominated by them. Before choosing work, both product adapters were re-examined
against the governing contract rather than against the register's summary:

- CONTRACT-02 **§15** requires seven approvals before *any* implementation PR is opened, including
  ratification, resolution of the ten engineering choices in §13, approval of the v1 route surface,
  selection of one first slice, a migration and rollback plan, tenant-mapping and revocation tests,
  and explicit authorization of the exact scope. None is recorded. **M5 and M6 are therefore
  genuinely BLOCKED on human authority**, not merely deferred.
- CONTRACT-02 **§4.2** *prefers* a user-delegated call that forwards the user's short-lived Firebase
  ID token for the first slice, and selects no machine credential. Earlier records framed the
  blocker as "no credential model", which is narrower than the truth: the first slice needs no
  machine identity at all. Only unattended background jobs do. The register's milestone note is
  corrected accordingly.
- The three product lanes (Media OS #12, Farm OS #11, and this repository) were already occupied by
  open PRs. Opening a fourth concurrent implementation lane is prohibited by the execution contract,
  and would have compounded the very defect this pulse exists to repair.

What remained, and what this pulse measured, is blocker 3 of the register: **four concurrent pulses
produced four PRs that cannot all be merged as they stand.** A queue that cannot be merged is an
architectural dependency in the directive's sense — every later pulse stacks on it — so it is the
highest-ranked eligible move.

### Implementation

**1. The register's design was the conflict.** Measured `#813` against `#818` in a worktree: six
conflict regions, one spanning roughly 400 lines, because each pulse rewrote the *entire* state
narrative (repository table, gate ledger, blockers, next move) and appended its own record inline.
Any two concurrent pulses therefore conflict, and the resolution would be prose arbitration over
whose measurement of `main` was "true". Fixed structurally:

- `docs/programme/ARK-ECOSYSTEM-001-REGISTER.md` is now durable content only — programme identity,
  deliverables, milestones with dependencies, gate definitions, ranked blockers, approval
  requirements, and the merge-queue section — plus a one-line pointer to the newest pulse record.
- `docs/programme/pulses/PULSE-NN.md` holds each pulse's measurement, **append-only**. A future pulse
  appends a file and edits one pointer line, so concurrent pulses no longer collide.
- Section 0 states the maintenance rule, including that a wrong record is corrected by appending a
  correction file rather than by editing history.

**2. Pulse records were extracted, not rewritten.** `PULSE-04` (from `p813`), `PULSE-05` (from
`p816`), `PULSE-06` (from `p817`) and `PULSE-07` (from `p818`) were each taken verbatim from the
branch that owned them, by heading boundary, and `PULSE-03.md` was taken verbatim from
`origin/main`'s inline record for pulses 01, 02, 03 and 03b. No prose was reworded; each file carries
a comment naming its source. This is why #816 and #817 become redundant rather than lost: their
content is preserved byte-for-byte and is referenced from the index.

**3. The code slices compose, and one companion patch is required.** `#818 -> #813` merges with
`solspire/platform_workspace_router.py` auto-merging cleanly, so the two slices are textually
independent. They are **not** semantically compatible: with both present, three nodes of #813's own
suite fail because CONTRACT-02 §6 fixes the error envelope as
`{"error": {code, message, request_id}}` while #813's assertions still read the pre-#818 shape
`detail.code`. The companion patch is three assertions in `tests/test_platform_idempotency.py`
(`idempotency_key_conflict`, `idempotency_in_progress`, `subject_unresolved`) re-pointed at
`error.code`, the contract-correct target. It changes no production behaviour.

**4. Composition evidence.** The branch is `#818`, then `#813`, then `#816`, then `#817` merged onto
`main` (each merge its own commit, so the composition is auditable), with the register resolved by
reconstruction rather than by conflict-marker surgery.

### Tests — commands and observed outcomes

All runs in this sandbox, SQLite, dependencies installed from `requirements.txt`.

| Command | Outcome |
| --- | --- |
| `pytest tests/test_platform_idempotency.py tests/test_platform_error_contract.py tests/test_platform_identity_introspection.py tests/test_platform_product_registry_router.py tests/test_platform_workspace_router.py tests/test_platform_product_registry.py tests/test_organisation_workspace_manager.py` on the composed tree **before** the companion patch | **3 failed, 68 passed, 1 skipped** |
| the same command **after** the companion patch | **76 passed, 1 skipped** |
| the same nine files including `tests/test_openapi_boundary_determinism.py` and `tests/test_openapi_security_production_contract.py` | **76 passed, 1 skipped** |
| `git diff --name-only main \| python scripts/cp10_mutation_boundary_policy.py --judge` | **PASS** |

The three failures are the **negative control** for the companion patch: they are produced by the
composition itself, not by a change to either slice, and they disappear only when the assertions
match the envelope the contract fixes. A patch that made them pass without the envelope present
would be indistinguishable from one that weakened them, so the envelope's own suite
(`tests/test_platform_error_contract.py`, 14 nodes) is run alongside and stays green.

**Not claimed:** a full-suite node-set comparison against `main` in this sandbox. The suites above
are the composed surface this pulse changed; a whole-suite pass is left to CI rather than asserted
from a partial local run, and no count comparison is offered as a regression argument.

### CI

**Measured, not asserted.** On the exact head `57ab1e05d47c3c40690dce3f51c3c9331eb16698` (read with
`commits/<full sha>/check-runs`, never the abbreviated form), **22 of 22 check-runs concluded
`success`**:

`test`, `persistence-contract`, `http-error-contract`, `boundary`, `security-metadata`,
`router-composition`, `architecture-budget`, `boot-syntax`, `trigger-coverage`, `posture-currency`,
`production-read-only-probe`, `provider-forensics`, `stellar-contract`, `mvp2-validation`,
`verdict-step-integrity`, `root-doc-deployment-host`, `beta-beta-01-english`, `beta-beta-02-hausa`,
`bundle-beta-evidence`, `native-arkadia-golden-workflow`, `console-contract` and the full-history
secret scan.

Three of those are load-bearing for this pulse specifically: **`persistence-contract`** ran the
composed platform suites against real PostgreSQL, so the idempotency DDL and the error envelope are
proven on both dialects, which this sandbox could not do; **`test`** ran the whole suite on the
composed tree; and **`http-error-contract`** is the envelope's own gate. `native-arkadia-golden-workflow`
and `console-contract` are the two the register documents as intermittent — both were green here,
which is not evidence that they are stable, only that they were green on this tree.

`G5` is therefore **CLOSED for `57ab1e05` only**. The commit that adds this paragraph is docs-only and
carries no code, so it does not inherit that evidence; it is recorded by its own check-run list if
needed.

### Gates

**CLOSED:** none at programme level. Blocker 3 has a measured resolution awaiting a human merge.
**G4** evidence improved: the composed platform surface is measured (76 passed, 1 skipped) rather
than inferred from two separately green branches.
**OPEN:** G1 (ratification), G2 (`SUSPENDED` installation state, universal-entity projections, both
adapters), G3 (machine identity for unattended jobs, per-operation rate-limit policy, pen-test),
G5 (to be read on the head), G6, G7, G8, G9, G10.

### BLOCKERS

1. Human governance decision: ratification or rejection of CONTRACT-01 and CONTRACT-02, and the
   seven §15 approvals. This hard-blocks M5, M6 and M7 and every acceptance claim.
2. Human security decisions: entitlement source (§13 item 3), credential model for unattended
   callers (§4.2), per-operation rate-limit policy.
3. Human merge decisions on the queue in section 9 of the register — and specifically **not** merging
   #813 and #818 separately, which would redden `main` with three nodes.
4. Media OS Vercel Preview environment lack of `DATABASE_URL` (needs project settings access).

### AUTHORITY REQUIRED

Merge of #819 (and the disposition of #813, #816, #817, #818), plus everything in register
section 8. This pulse executed no merge, no deployment, no data mutation and no credential action.

### NEXT PULSE

**Pulse 09 — installation `SUSPENDED` lifecycle** in `solspire/platform_product_registry.py`: add the
state with an audited transition, make `active` resolution fail closed, and prove with negative
tests that a suspended installation never resolves as usable, that only a workspace administrator
can revive it, and that it is not conflated with `REVOKED`. It closes the last named M4 capability
gap, needs no new authority, and touches no file this branch contends. The universal-foundation
acceptance suite follows in pulse 10, so it measures a settled surface.

### STATUS: COMPLETE for the bounded move — the programme is **not** complete, and no gate was
recorded as closed without evidence.
