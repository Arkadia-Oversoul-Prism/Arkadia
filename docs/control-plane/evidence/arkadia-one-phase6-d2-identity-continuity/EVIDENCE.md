# Arkadia One — Phase 6 D2: identity continuity

**Scope:** one commit on `feat/arkadia-one-governed-campaign`.
**Predecessor:** D1 (`fa598941`) — a PassSpec references a human authorization; it never is one.

D1 closed the authority gap: K15 and K3 now refuse to execute without a
human-originated authorization the spec references. It left an *identity* gap.
An authorization naming a project, repository and session could be executed
against a spec that named none of them, and a checkout with no resolvable origin
was not compared at all.

An approval interface built on that ambiguity would make the ambiguity
authoritative. D2 closes it before any authorization UI exists.

---

## 1. The finding: the identity already existed and was dropped at the boundary

This is not a missing-model problem. The project layer already holds every
identity D2 needs:

| Identity | Source of truth | Evidence |
|---|---|---|
| project | `projects.id` | `solspire/project_db.py:45` |
| conversation -> project | `project_conversations.project_id` FK, `ON DELETE CASCADE` | `solspire/project_db.py:55` |
| repository -> project | `project_repositories.project_id` FK, `(owner, repo, branch)`, `verified_state`, `verified_at` | `solspire/project_db.py:66` |
| declared != authorized | `solspire/repository_access.py:1-14` — "Linking a repository to a project is a *declaration*… It grants nothing." | `summarize_authorization`, `AUTHORIZING_STATES` |

The identity was lost on the way to execution:

- `weaver/pass_spec.py` had no project, repository or session field at all.
- `solspire/project_execution.py::build_pass_spec_for_patch` wrote
  `data["project_id"] = project.get("id")` **after** `spec.to_dict()`.
  `PassSpec.from_dict` filters to known dataclass fields, so the key was
  discarded on the next reconstruction. Measured: no reader anywhere
  (`grep -rn '\["project_id"\]'` over `weaver/`, `solspire/`, `api/`,
  `web/arkadia_console/src` matched no consumer of a *spec*'s `project_id`).
  It was a write-only key.
- `weaver/session.py::WeaverSession` had no project or repository.
- `weaver/proposal.py::Proposal` had `repository_anchor`, which is a **commit
  SHA** (`session.py:124`: `session.repository_anchor = packet.get("head_sha")`),
  not a repository identity.

So the same identity existed on one side of the seam and not the other, and the
seam silently dropped it.

## 2. The D1 residual this closes

`_checkout_repository()` resolved `owner/name` from `remote.origin.url` and
returned `None` when there was no origin. The D1 comparison was
`if checkout and checkout != scope.repository: refuse` — so a **local-path
checkout was skipped, not refused**. A spec authorized for `owner/name` could be
executed in any local directory.

## 3. Decision: bind by explicit three-way comparison, not by the content hash

`spec_content_hash()` covers `pass_id`, `objective`, `base_sha`,
`allowed_paths`, `forbidden_paths`, `required_tests`, `publication_required`.
It deliberately does **not** cover identity. Two separate bindings:

- the **hash** binds the *work* (paths, tests, base);
- the **identity fields** are bound by explicit comparison against the
  authorization's scope and against the checkout.

Keeping them separate means identity is not silently changed by editing content,
and content is not silently changed by re-identifying. Consequence worth stating:
changing `project_ref` after authorization is refused as
`AUTHORIZATION_PROJECT_MISMATCH` (the direct comparison), **not** as a hash
mismatch. This document does not claim hash coverage of identity.

The identity is also *required*, not defaulted. A spec that names nothing cannot
be bound to anything, so it is refused rather than assumed to match.

## 4. What must agree at the boundary

| Identity | Named by the spec | Authorized in the scope | Claimed by the call site |
|---|---|---|---|
| project | `PassSpec.project_ref` | `scope.project_ref` | `ExecutionContext.project_ref` |
| repository | `PassSpec.repository` | `scope.repository` | `ExecutionContext.repository` + **the checkout's origin** |
| session | `PassSpec.session_ref` | `scope.session_ref` | `ExecutionContext.session_ref` |
| checkout | — | `scope.checkout_ref` (optional) | **the resolved `repo_root`** |

Refusal codes added: `AUTHORIZATION_PROJECT_REQUIRED`,
`AUTHORIZATION_REPOSITORY_REQUIRED`, `AUTHORIZATION_SESSION_REQUIRED`,
`AUTHORIZATION_PROJECT_MISMATCH`, `AUTHORIZATION_SESSION_MISMATCH`,
`AUTHORIZATION_CHECKOUT_UNBOUND`, `AUTHORIZATION_CHECKOUT_MISMATCH`.
(`AUTHORIZATION_REPOSITORY_MISMATCH` already existed and now also compares the
spec.)

### Checkout binding rule

```
resolved_path = realpath(git rev-parse --show-toplevel or repo_root)
origin_repo   = owner/name from remote.origin.url, if resolvable

if origin_repo:          require origin_repo == scope.repository
elif scope.checkout_ref: require realpath(scope.checkout_ref) == resolved_path
else:                    refuse AUTHORIZATION_CHECKOUT_UNBOUND
if scope.checkout_ref:   require realpath(scope.checkout_ref) == resolved_path
```

A nested path resolves to the repository root, so binding is on the checkout
rather than on whichever subdirectory work happens in. Repository slugs compare
case-insensitively (GitHub treats `Owner/Repo` and `owner/repo` as one
repository); project and session compare exactly.

**What path binding does and does not prove.** It proves the execution ran where
the human said. It does **not** prove the files at that path are the repository's
content — a checkout moved to the authorized path would satisfy it. The origin
check is the stronger reading and is used whenever an origin exists. This is
stated rather than papered over.

## 5. Enforcement points

| Seam | What it now refuses | File |
|---|---|---|
| K15 / K3 (shared) | missing / mismatched identity; unbound or wrong checkout | `weaver/execution_authorization.py` |
| project -> execution | spec naming another project (`IDENTITY_DISCONTINUITY`), checked *before* readiness | `solspire/project_execution.py::execute_project_patch` |
| K5 proposal -> spec | proposal naming another project or repository | `weaver/proposal.py::execute_approved_proposal` |
| session -> execution | session identity carried into `ExecutionContext`; a spec naming another session is refused | `weaver/session.py::execute` |
| spec construction | `project_ref`/`repository`/`session_ref` written **into** the contract | `solspire/project_execution.py::build_pass_spec_for_patch` |

`weaver/governance.py::build_pass_spec_for_patch` stays identity-free: it is
called with a patch and a repository, not a project, so it has no project to
name. Its docstring previously said "Project metadata stays outside the spec" —
corrected, because that is now false and was the assumption that produced the
defect.

## 6. Tests

New: `tests/test_identity_continuity.py` — **20 tests**.

Positive controls (5): origin-bearing checkout binds by repository identity;
local-path checkout binds by declared path; slug comparison is case-insensitive;
a fully named chain passes with a matching context; a nested path resolves to
the repository root.

Negative controls (10): each of the three required identities; reuse across
project / repository / session; unbound local checkout; different checkout;
checkout of another repository.

Seam continuity (5): the project identity survives `PassSpec.from_dict` (the
regression test for the dropped key); the adapter refuses a spec for another
project; K5 refuses another project; K5 refuses another repository; an
identity-free proposal still reaches the *authorization* boundary (so the
historical path is refused for authority, not reclassified as an identity
failure).

Mutation control (1): `test_disabling_the_checkout_binding_reopens_the_local_path_escape`.

Updated for the new contract: `conftest.py` (`human_authorization` gains
`checkout_ref=` and `stamp_identity=`), `test_execution_authorization.py`,
`test_weaver_k15.py`, `test_weaver_k3.py`, `test_weaver_mvp2_03.py`,
`test_phase5_governed_execution.py`, `test_solspire_r1_governance_convergence.py`.

Two of those updates are findings, not churn:

- `test_weaver_mvp2_03.py` and `test_phase5_governed_execution.py` granted an
  authorization for `proj-1` and then executed against a **real, differently
  identified project**. They passed under D1 because nothing compared the two.
  The identity check is what surfaced it.
- `test_phase5_governed_execution.py` created `exam_project` **twice**; the
  second creation shadowed the first, so the spec named one project and the call
  used another. Removed the duplicate.

### Live mutation controls (measured, then restored byte-identically)

| Control | Mutation | Result |
|---|---|---|
| 1 | `_validate_checkout` -> `return None` | 4 failed, 16 passed — the three checkout refusals plus the in-test control |
| 2 | `missing_identity = []` | 3 failed, 17 passed — exactly the three required-identity refusals |

A guard that reddens on all tests or on none is measuring the wrong thing; each
control reddens precisely its own nodes.

## 7. Measurements

Environment note: the sandbox's site-packages was empty at the start of this
pass (`import pytest` -> `ModuleNotFoundError`), so `pip install -r
requirements.txt pytest pytest-asyncio pyyaml` was re-run before any measurement.
No source change was made for it.

| Measurement | Result |
|---|---|
| `tests/test_identity_continuity.py` | **20 passed** |
| broad selection (`-k "weaver or solspire or proposal or authority or authorization or session or identity or continuity"`) | **1115 passed, 5 skipped, 2 xfailed, 1 error** |
| `tests/architecture` | **11 passed** |
| CP10 mutation boundary (`scripts/cp10_mutation_boundary_policy.py --judge` over the change set) | **PASS** |
| full suite | §7.1 |

The single error is the pre-existing CE-01 collection error (`tests/test_autonomy.py`,
the `weaver.autonomy` module-vs-package collision reserved to the sovereign). It
is not attributable to this change.

### 7.1 Full suite (measured, not restated)

Command: `PYTHONPATH=$PWD/archive/legacy_python python -m pytest tests/ -q -rEf
--continue-on-collection-errors` (`-rEf`, because `-rf` alone hides `ERROR`
summary lines).

| Tree | Result |
|---|---|
| branch @ D2 | **3 failed, 5603 passed, 24 skipped, 2 xfailed, 1 error** (355 s) |
| base `fa598941` (D1, this branch's parent), targeted re-run of the 3 failing files | **3 failed** — the identical nodes |

The failing/error node set is **4 nodes**, and it is the same set at the base:

```
ERROR   tests/test_autonomy.py
FAILED  tests/test_ais_w2_living_gate_grove_handoff.py::test_no_firebase_persistence_in_gate
FAILED  tests/test_canonical_browser_report.py::test_the_workflow_does_not_decide_the_verdict_itself
FAILED  tests/test_github_webhook_surface_inventory.py::test_live_webhook_surface_matches_the_recorded_inventory
```

The `ERROR` is the pre-existing CE-01 `weaver.autonomy` module-vs-package
collision reserved to the sovereign. The three failures were re-measured at the
base commit in a detached worktree and fail identically there, so D2 introduces
no failing node. Attribute by node identity, never by count: the passed count
moves with the installed dependency set (this pass re-installed dependencies
into an empty site-packages, see §7).

## 8. What this does not claim

1. **Human attestation is still a software assertion.** `origin="human"` on a
   `HumanAuthorityEvent` is recorded by software. Nothing here is cryptographic
   proof of a human action. (D1 carry-forward #1, unchanged.)
2. **The console cannot yet create an authorization.** The execution boundary
   now demands a real authorization *and* a coherent identity, but there is no
   user-facing workflow that produces either. That is D3 and it was deliberately
   not started. (D1 carry-forward #3.)
3. **No production deployment, merge or acceptance.** Nothing was pushed.
4. **Path binding is continuity, not tamper-proofing** (§4).
5. **The identity is not in the content hash** (§3) — by design, and stated.

## 9. Residuals (recorded, not repaired)

- `weaver/session.py::execute` takes an `authorization_store` argument that no
  production caller passes yet (`solspire/weaver_bridge.py::project_execute_governed`
  does not thread one). That path therefore fails closed rather than executing.
  Wiring it belongs to D5 (branch + PR publication), not D2.
- `spec_content_hash` covers a subset of the spec. Consequential deltas it does
  not cover (`commit_required`, `push_allowed`) are still caught, because
  `required_operations()` derives operations from those fields and the
  operation-escalation check refuses an ungranted operation. Non-consequential
  fields (`provider`, `pass_type`, `non_goals`) are not covered and are not
  consequential to mutation.
- A stolen authorization plus a checkout placed at the authorized local path
  satisfies path binding. Not repairable without an attestation of content
  provenance, which does not exist here.

## 10. Next authorized action

D3 — the authorization capability (ADA-001), *now* that the thing being
authorized is unambiguously the thing that will execute. Not started here.
