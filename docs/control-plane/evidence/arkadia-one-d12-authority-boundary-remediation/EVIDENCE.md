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

---

## 7. D12.1 closure review — the six findings, exercised at their boundaries

A focused review was commissioned against the original six findings rather than a
new phase. Each row states the property, where it is enforced, the node that
proves it, and the mutation that reddens that node. Mutations were applied to the
working tree one at a time and restored **byte-identically** (`git diff --quiet`
after each restore).

| Finding | Property exercised | Enforced at | Closure node(s) | Mutation that reddens it |
| --- | --- | --- | --- | --- |
| **F1** | traversal, absolute, NUL, backslash, dot forms refused; a **symlinked file** and a **symlinked directory** cannot be written through; verification reports instead of reading | `pathguard.normalize` (bind), `resolve_within` (write), `verify_applied` (verify) | `test_binding_refuses_every_escaping_form` (8 forms), `test_writing_through_a_symlinked_file_cannot_reach_the_target`, `test_verification_reports_a_symlinked_file_instead_of_following_it` | `resolve_within` → plain join: 2 failed |
| **F2** | under 8 concurrent attempts exactly one executes; the rest are refused before applying bytes; the request ends terminal and spent | atomic `claim_approval_request(expect=APPROVED)` | `test_eight_concurrent_attempts_yield_exactly_one_execution`, `test_a_spent_authorization_cannot_be_replayed_after_success` | claim's `AND state=?` predicate dropped: 1 failed |
| **F3** | a token cannot be forged, replayed on another decision, or relabelled to another source | `ReviewerIdentity.__post_init__` HMAC over `(subject, request_id, source)` | `test_a_forged_review_token_is_refused`, `test_a_review_token_cannot_be_replayed_on_another_decision`, `test_a_review_token_cannot_be_relabelled_to_another_source` | `__post_init__` returns early: 3 failed |
| **F4** | a directory scope yields eligible files, never a sibling's content, bounded and deterministic | `agent._read_allowed` | `test_a_directory_scope_never_reaches_a_sibling_directory`, `test_a_directory_scope_is_bounded_and_deterministic` | expansion ignores the declared scope: 2 failed |
| **F5** | a malformed or escaping scope is refused at the **request**, leaving no approval row and no proposal | `request_approval` → `PassSpec.validate_structure()` before any write | `test_an_escaping_scope_is_refused_before_anything_is_persisted` (+ positive control `test_a_valid_scope_is_persisted_exactly_once`) | `spec.validate_structure()` removed: 1 failed |
| **F6** | one push site, gated above it; a refused push leaves the **remote** untouched; capability and grant are each independently sufficient | `git_ops.commit_and_push` (capability) + `finalize_session` (`push_allowed and publication_required`) | `test_the_only_push_call_site_is_gated_before_it_runs`, `test_a_refused_push_leaves_the_remote_untouched`, `test_publication_needs_the_capability_and_the_grant` | gate call removed: 2 failed — and the push **reached the bare remote** |

F6's remote is a local **bare repository**, so "the push did not happen" is an
observation of the destination, not of an exception: with the capability off the
remote ref is unchanged; with it on the same call moves it to the local HEAD.

### What the closure review found

Items 1 and 2 were corrected in this same change (see *Corrections applied after
the review* below); items 3 and 4 remain recorded observations.

1. **`finalize_session(repo_root=…)` does not reach `commit_and_push`.**
   `git_ops.commit_and_push` resolves the tree from the `REPO_ROOT` **environment
   variable** (`weaver/git_ops.py:37`), ignoring the kernel's `repo_root`
   argument, which both call sites (`weaver/agent.py:143`,
   `weaver/transaction.py:121`) pass. In today's single-checkout deployment the
   two agree, so nothing observable is wrong. Under per-project checkouts — the
   shape Arkadia One needs — the commit would target the process tree instead of
   the project's. Measured while writing the F2 control: with `REPO_ROOT` left at
   the default the winner's `git add -- session.py` ran in the wrong tree
   (`fatal: pathspec 'session.py' did not match any files`) and the request ended
   `EXECUTION_FAILED`. It fails closed (no cross-project write was observed), but
   the failure is misreported as an execution failure rather than as a
   configuration error. The closure controls therefore pin `REPO_ROOT` to the
   checkout under test and say so in a comment.
2. **`PassSpec`'s two publication flags have contradictory defaults**
   (`publication_required=True`, `push_allowed=False`). `finalize_session`
   refuses the pair *after* committing (`stage="publication"`,
   `publication_required but push_allowed=false`), so a default-constructed spec
   commits locally and then reports a block. Every production constructor sets
   both explicitly (`request_approval` sets them from one flag), so the
   contradiction is unreachable from the approval path — but a direct
   `PassSpec(...)` caller gets a confusing publication block on an operation that
   never asked to publish.
3. **An empty path is classified `APPLY_UNBOUND`, not `APPLY_PATH_INVALID`**, and
   it short-circuits the remaining entries (`["", "../x"]` → `APPLY_UNBOUND`).
   Nothing binds either way, so containment holds; the classification is stated
   in `test_an_empty_path_binds_nothing_and_never_masks_an_escape`, which also
   proves an escaping sibling is still refused (`APPLY_PATH_INVALID`).
4. **`execute_approved`'s terminal state reflects the governed run, not the
   claim.** A run whose commit lands but whose governed outcome is not
   `K15_READY` is recorded `EXECUTION_FAILED`. The F2 control therefore asserts
   the *single-use* property (terminal and spent) and the applied bytes, not K15
   readiness, which is a different pipeline.

### Corrections applied after the review

Two of the four observations above were corrected, each with a control that
reddens against the pre-fix shape (mutate → run → restore byte-identically).

1. **The commit now targets the declared checkout.** `commit_and_push` gained an
   explicit `repo_root` parameter (an explicit value wins; `REPO_ROOT` remains
   the fallback for callers with no checkout to name), and `finalize_session`
   passes its own `repo_root`. Control:
   `test_the_commit_targets_the_declared_checkout_not_the_process_root` builds a
   **decoy repository at `REPO_ROOT` carrying the same relative path**, finalizes
   against a different checkout, and asserts the declared tree advanced while the
   decoy's HEAD did not move. Mutation (drop `repo_root=repo_root` from the
   kernel call): 1 failed.
2. **Publication is neither required nor allowed by default.**
   `PassSpec.publication_required` now defaults to `False` alongside
   `push_allowed=False`, and the two `getattr(..., True)` fallbacks in
   `pass_spec.to_dict` / `execution.py` were aligned to `False`. Control:
   `test_publication_is_neither_required_nor_allowed_by_default` asserts both
   flags and that a default spec finalizes commit-only instead of committing and
   then reporting a publication block. Mutation (default back to `True`): 1 failed.

The empty-path classification and the `EXECUTION_FAILED`-vs-`K15_READY` note
remain recorded observations; neither reopens F1 or F2.

Affected-suite run after the corrections: **360 passed** across the 36 test files
that touch `PassSpec` / `commit_and_push` / `finalize_session` / publication,
plus `tests/architecture` 11 passed and CP10 `PASS`. `api/main.py` untouched
(2597 lines, compiles).

### Verification

```
tests/test_d12_authority_boundaries.py        48 passed   (23 D12 + 25 closure)
  mutation matrix                             8/8 redden exactly their nodes
  restores                                    byte-identical (git diff --quiet)
tests/test_authorization_capability.py        18 passed
tests/test_forge_governance.py                14 passed
affected suites (36 files)                   360 passed
prefix (subdirs + every file through the aggregator)   1759 passed, 58 s
```

### The full-suite run is blocked by a pre-existing lock, not by this change

Two full runs on this tree did not produce a comparable node set:

* **Run A** — `36:54`, `8 failed, 5772 passed, 24 skipped, 2 xfailed, 1 error`.
  The 3 baseline failures and the CE-01 error are unchanged; the 5 extra nodes are
  all `tests/test_echofeild_aggregator.py` with `sqlite3.OperationalError:
  database is locked` at `knowledge/db.py:106`.
* **Run B** — stalled at the same phase for over 15 minutes and was terminated
  (`exit=143`).

**Mechanism (measured while run B was stalled).** `tests/test_relational_lineage.py:9`
sets `ARKADIA_DB_PATH` at *import* time, and `knowledge.db` snapshots that value,
so for the whole session the knowledge DB is that module's `test.db` — not the
session sandbox. With the run stalled, probing every recently-written
`knowledge.db` found exactly one write-locked file:

```
LOCKED: /tmp/arkadia_lineage_qjir3oiv/test.db -> database is locked
free  : /tmp/arkadia_echofeild_*/solspire_projects.db   (all)
```

The aggregator's own connection was *blocked* by that lock, so the holder is a
different connection — therefore a different thread in the process (9 threads).
The fixture's 8 `DELETE`s then wait `busy_timeout=30000` each, which is the
36-minute runtime and the eventual failure.

**Attribution control.** A session-finish probe (`BEGIN IMMEDIATE` on the
knowledge DB, 1 s timeout) run immediately after the D12 suite reports it leaves
**no** leaked write transaction — with the default binding and again under the
full-run binding:

```
tests/test_relational_lineage.py tests/test_d12_authority_boundaries.py
  49 passed
  [probe] knowledge db: /tmp/arkadia_lineage_sw2ctv7x/test.db
  [probe] knowledge db: FREE (no leaked write transaction)
```

The same prefix run that includes the closure suite passes the aggregator in
58 s, so the lock is a race in another module's use of the shared DB, not a
regression from these controls. It is recorded here because it can flake the
CI full-suite job on any branch.


