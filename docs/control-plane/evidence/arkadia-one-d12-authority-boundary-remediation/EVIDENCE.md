# D12 — authority-boundary remediation

**Scope:** the six findings from the independent review of PR #796 (branch
`feat/arkadia-one-governed-campaign`). **Not** a new phase, not a refactor, and the
D11 evidence is not rewritten.

**Authorization:** D12 remediation — implement the six findings, add negative
controls, run the complete regression suite, produce a finding-by-finding report.
PR #796 remains a **draft**. Push/publication **not** authorized for this pass;
merge and deployment are human-only.

---

## 1. The invariant this pass had to establish

> Authorization binds an exact artifact. Filesystem containment is enforced at the
> writer. Execution consumes authorization exactly once.

The review's two critical findings were that none of those three held:

| Promise | State before D12 |
| --- | --- |
| A project operation cannot escape its declared repository | **Broken** — `src/../../x` passed every guard and was written outside the checkout |
| Human authorization applies to one exact artifact, once | **Broken** — the request stayed `APPROVED` after execution; content was never bound to the decision |

---

## 2. Finding-by-finding

### F1 — Filesystem containment (HIGH)

**Before.** `weaver/applier.py::apply_bound` wrote `os.path.join(repo_root, entry.path)`.
Every upstream guard was string-prefix matching after `lstrip("./")`, which does not
normalise. Measured escape: `src/../../OUTSIDE.txt` returned `True` from
`path_in_allowlist`, passed `assert_paths_authorized`, passed
`_assert_patch_within_authorized_scope`, was accepted by `bind_patch`, was written
**outside** the checkout, and `verify_applied` returned `[]` — clean.

**After.** New `weaver/pathguard.py`:

* `normalize()` refuses empty paths, NUL, backslashes, drive letters, absolute paths
  and any `..` segment — so an escaping path cannot become an approvable artifact.
* `resolve_within()` resolves `realpath` and refuses anything that lands outside the
  real checkout root — so symlinks and `..` cannot reach the writer.
* `is_within()` is the read-side predicate.

Enforced at three points: `bind_patch` (`APPLY_PATH_INVALID`), `apply_bound`
(`APPLY_PATH_ESCAPE`, immediately before `open()`), and `verify_applied`, which now
reports `outside checkout: <path>` instead of reading the file the escape points at.

**Controls.** `test_a_traversing_path_cannot_be_bound`,
`test_the_writer_refuses_an_escaping_artifact_even_if_one_exists`,
`test_a_symlink_out_of_the_checkout_is_not_a_route_out`,
`test_verification_reports_an_escaping_artifact_instead_of_reading_it`,
`test_an_absolute_path_is_refused_rather_than_joined`.

### F2 — Single-use, artifact-bound authorization (HIGH)

**Before.** `execute_approved` checked `state == "APPROVED"` and never transitioned
the request. Measured: after an execution that applied bytes, `get_request(...)`
still reported `APPROVED`; the only thing that stopped a second attempt was a
dirty-tree check. Nothing linked the authorization to the reviewed content —
`bound_patch_hash` was computed at execution time, after the human decided.

**After.** Lifecycle `PENDING → APPROVED → EXECUTING → EXECUTED | EXECUTION_FAILED`.

* `approve(..., artifact=...)` persists the exact artifact (digest, per-file
  content hashes, paths, base SHA) on the approval request; a base-SHA mismatch with
  the authorized scope is refused (`ARTIFACT_BASE_MISMATCH`).
* `execute_approved` refuses an approval that binds no artifact
  (`ARTIFACT_REQUIRED`), and refuses a produced artifact whose digest differs from
  the approved one (`ARTIFACT_MISMATCH`).
* Consumption is an atomic claim `APPROVED → EXECUTING` (`claim_approval_request`
  gained an `expect` predicate). A second or concurrent attempt gets
  `AUTHORIZATION_ALREADY_CONSUMED`.
* Terminal states are recorded; a failed execution still spends the authorization.

**Controls.** `test_an_approval_that_binds_no_artifact_authorizes_no_execution`,
`test_an_artifact_that_differs_from_the_approved_one_is_refused`,
`test_one_authorization_is_one_execution`,
`test_two_concurrent_executions_cannot_both_claim` (two threads, one barrier).

### F3 — Reviewer identity (MEDIUM)

**Before.** `reviewed_by` was a non-empty string; `approve()` minted
`origin="human"` from the caller's claim.

**After.** `weaver.authorization_service.ReviewerIdentity` requires a subject and a
source from a closed set (`authenticated_route`, `govern_route`, `test_seam`).
`execute_approved` refuses a bare name (`REVIEWER_IDENTITY_REQUIRED`) and records
`reviewed_by` + `review_source` on the request and in the result. The approve route
constructs the identity from the verified principal (`require_auth` + Govern) and
accepts the artifact in the body.

**Controls.** `test_a_bare_name_is_not_a_reviewer_identity`,
`test_a_reviewer_identity_must_name_a_known_source`.

**Honest limitation.** In-process forgery of a `ReviewerIdentity` is not preventable
without a capability token; the boundary that matters is the HTTP surface, where no
execution route exists (`grep` over `api/` for `execute_approved|run_authorized|
run_transaction|execute_patch` → empty). The D11 demonstration now records
`review_source: test_seam` — a seam, never independent human review.

### F4 — Directory scopes (MEDIUM)

**Before.** `_read_allowed` accepted only file paths, so `allowed_paths=["src"]`
sent the model `{}` — a directory scope produced an empty prompt.

**After.** Deterministic (sorted) bounded expansion (`WEAVER_PROPOSAL_MAX_FILES`,
`WEAVER_PROPOSAL_MAX_BYTES`), excluding generated/dependency trees
(`node_modules`, `dist`, `build`, `__pycache__`, …), excluding symlinks, and
excluding anything that resolves outside the checkout. An empty result fails
explicitly (`PROPOSAL_NO_ELIGIBLE_FILES`); an invalid scope is refused
(`PROPOSAL_SCOPE_INVALID`).

**Controls.** `test_a_directory_scope_gives_the_model_the_authorized_files`,
`test_a_directory_scope_with_nothing_eligible_fails_explicitly`.

### F5 — Scope validation at the boundary (LOW)

**Before.** `allowed_paths` was only `_text()`-filtered, so `..` and absolute paths
entered the authorized scope and then *became* the containment oracle.

**After.** `PassSpec.validate_structure()` normalises every allowed path and refuses
an invalid one; `path_in_allowlist` returns `False` for an invalid form instead of
prefix-matching it.

**Controls.** `test_the_authorized_scope_is_validated_where_it_is_declared`,
`test_the_allowlist_predicate_refuses_traversal`.

### F6 — Publication defaults (LOW)

**Before.** `PassSpec.push_allowed` defaulted to `True`, and the capability was
checked in one caller (`execute_approved`) rather than at the push.

**After.** Default is `False`. The canonical rule moved to `weaver/publication.py`
(one definition, no layer inversion), and `finalize_session` — the operation that
actually pushes — refuses with `publication_status="refused"` when the capability is
off. `request_approval(publication_required=True)` grants push **explicitly**, so the
grant is visible in the spec a human reviews rather than implied by a default.

**Controls.** `test_publishing_is_not_the_default`,
`test_the_push_operation_itself_refuses_without_capability`.

---

## 3. The controls bite

All 17 D12 tests were run against the pre-repair source (source files stashed, tests
unchanged):

```
17 failed in 0.89s
```

and against the repair:

```
17 passed in 0.92s
```

The tree was restored byte-identically (working-diff sha256 compared before and
after: identical).

Two of the controls originally passed against the pre-repair tree because they
exercised only the new `pathguard` module, which has no pre-repair counterpart. They
were rewritten to go through `bind_patch` / `apply_bound`, so every control now
fails on the defect and passes on the repair.

---

## 4. Regression

| Suite | Result |
| --- | --- |
| `tests/architecture` | 11 passed |
| CP10 mutation boundary judge | PASS |
| D9 offline demonstration | PASS (assertions preserved) |
| D11 model generation (real model) | PASS — 15/15 assertions |
| Full suite | see §5 |

D9's step order changed: the artifact is now bound **before** the decision, because
D12 requires it. Its assertions were preserved, not relaxed.

## 5. Full-suite result

Command: `PYTHONPATH=$PWD/archive/legacy_python python -m pytest tests/ -q -rEf
--continue-on-collection-errors`

```
3 failed, 5748 passed, 24 skipped, 2 xfailed, 7 warnings, 1 error in 381.32s
```

Baseline (measured at `48ebee69`, pre-D12): **3 failed, 5731 passed, 1 error**.

**Failing/error node set — identical on both trees:**

```
ERROR   tests/test_autonomy.py                                    (sovereign-reserved CE-01)
FAILED  tests/test_ais_w2_living_gate_grove_handoff.py::test_no_firebase_persistence_in_gate
FAILED  tests/test_canonical_browser_report.py::test_the_workflow_does_not_decide_the_verdict_itself
FAILED  tests/test_github_webhook_surface_inventory.py::test_live_webhook_surface_matches_the_recorded_inventory
```

All three failures were re-measured on the **pre-repair** tree (source stashed) and
failed identically, so they are pre-existing and not attributable to D12.

`+17 passed` = exactly the new `tests/test_d12_authority_boundaries.py` nodes
(attributed by `--collect-only`, not by the count delta).

### Two regressions the first full run caught (and the fix)

The first post-change run reported **9 failed**. Six were mine, and both causes are
worth recording because neither was visible in the D12 controls:

1. **`path_in_allowlist` normalised the path but not the allowlist entry**, so a
   trailing-slash scope (`allowed_paths=["weaver/"]`, used by `tests/test_weaver_k3.py`)
   stopped matching itself. Fixed by normalising both sides. `k3`, `k5`, `k6`, `k7`
   returned to passing.
2. **`_read_allowed`'s directory expansion made a previously-silent empty scope
   explicit**, so `tests/test_weaver_k2.py::test_agent_provider_failure_never_reaches_a_write`
   stopped reaching the provider it exists to test (a directory scope used to expand
   to nothing — the F4 defect — so the provider was reached trivially). Fixed by
   giving that fixture a real file; the assertion is unchanged.

Both are examples of the same rule: a scope normaliser must be symmetric, and a
test that passes *because* of a defect must be re-pointed at the behaviour, not
relaxed.

## 6. Known limitations and non-goals

1. **Approval without an artifact is still recorded.** `approve()` without an
   `artifact` succeeds and marks the request approved-but-unbound; *execution* then
   refuses (`ARTIFACT_REQUIRED`). This is fail-closed at the gate that matters, but
   it is not the letter of "bind before approval". Making the artifact mandatory at
   `approve()` would break the console approve button
   (`ExecutionAuthorization.tsx` posts no body) and ~6 unrelated approval sites; the
   required UI change is a follow-on, not performed here.
2. **In-process `ReviewerIdentity` forgery** is not preventable without a capability
   token (see F3).
3. **Pre-existing latent defect observed, not repaired:** `weaver/session_kernel.py`
   passes `failure_reason=` to `SessionResult`, which has no such field, so a
   `finalize_session` call that fails preflight raises `TypeError`. Out of D12
   scope; recorded.
4. **No push, no publication, no deployment** was performed or attempted in this
   pass.

---

## 6. D12.1 — the three rows the acceptance contract had not yet met

The D12 commit met F1–F6, but measured against the review's acceptance table three
rows were still short. They are closed here, each with a control that fails on the
D12 tree.

| Acceptance row | Was | Now |
| --- | --- | --- |
| Authorization — exact artifact bound **before approval** | `approve(artifact=…)` optional; an unbound approval was recorded and only refused at execution | `APPROVAL_ARTIFACT_REQUIRED` at approval; nothing is minted, the request stays `PENDING` |
| Identity — reviewer derived from authenticated context | `ReviewerIdentity(subject, source)` constructible from two strings | identity carries an HMAC token bound to `(subject, request_id)`; a label alone is refused, and the token cannot be reused across decisions |
| Publication — capability enforced **at the push** | enforced in `session_kernel` | enforced in `weaver/git_ops.commit_and_push`, immediately before `git push`, so a direct transaction or CLI path is covered |

### Origin is derived, not asserted

`approve()` wrote `origin="human"` for every decision. It now derives the authority
event's origin from the reviewer identity: `human` only for a minted
`authenticated_route`/`govern_route` identity, `seam` for `test_seam`, and
`caller_asserted` for a bare `decider` string. `weaver/execution_authorization.py`
permits a non-human origin to execute **only** when the event itself declares
`authentication_context="labelled_seam"`, which only a seam identity writes.

### Ordering fixed inside `approve()`

The artifact check previously ran *after* the authorization was minted and the
request finalized `APPROVED` — a refusal there would have stranded an approved
request holding a live authorization. The artifact is now validated before anything
is claimed.

### Controls

`tests/test_d12_authority_boundaries.py`: **23** nodes, all passing. Six are new for
D12.1 and all six fail against `b0b2e959` (source stashed, tests unchanged):

```
6 failed, 17 passed   # on the D12 tree
23 passed             # on this tree
```

Two polarity checks make the allowances narrow rather than permissive: a seam origin
whose context is flipped back to `authenticated_subject` is refused *and* passes again
when restored; and with the capability enabled the push primitive is reached (returning
`False` for want of a remote) rather than raising `PublicationRefused`.

### Console

`ExecutionAuthorization.tsx` now displays the artifact under decision (digest and
files), sends it with the decision, and does not offer "Authorize" when nothing is
bound (`data-testid="weaver-authorization-no-artifact"`). Console build: `✓ built in
2.50s`.

### Demonstrations

D9 passes: `AUTHORIZATION_NOT_HUMAN_ORIGIN` had correctly blocked its seam approval,
and the labelled-seam allowance restores the seam execution *as a seam*. D11 passes
(1 skipped without a model credential, as before). Neither demonstration claims
independent human review; both record `review_source: test_seam`.

### Known limitations after D12.1

1. `ReviewerIdentity.from_authenticated_request` is callable in-process. The
   enforceable boundary is that a *client* cannot influence the reviewer: the route
   reads `user["uid"]` only, and no body field is consulted. A body carrying
   `reviewer`/`reviewed_by` is ignored (guarded by the route test).
2. A seam execution is still an execution. It is recorded as a seam everywhere, and
   no path promotes it to `human`.
3. `weaver/session_kernel.py`'s `SessionResult(failure_reason=…)` latent `TypeError`
   remains unrepaired (out of scope, recorded in §5).
