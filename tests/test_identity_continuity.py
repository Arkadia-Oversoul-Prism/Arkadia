"""D2 — identity continuity: the thing authorized is the thing that executes.

D1 established that a PassSpec *references* a human authorization and never is
one. That left an ambiguity: an authorization naming a project, repository and
session could be executed against a spec that named none of them, because a
checkout with no resolvable origin was simply not compared. An approval UI built
on that ambiguity would make the ambiguity authoritative.

These tests hold the three identities that must agree at the boundary:

  * ``project_ref`` — the project (``projects.id``)
  * ``repository``  — ``owner/name``
  * ``session_ref`` — the session

and the checkout the execution will actually run in. A local-path checkout
cannot be identified by origin, so it is bound by the canonical path the
authorization declares; an undeclared one is refused rather than assumed.
"""
from __future__ import annotations

import subprocess

import pytest

from solspire.project_execution import build_pass_spec_for_patch, execute_project_patch
from weaver.execution_authorization import (
    ExecutionAuthorizationError,
    ExecutionContext,
    validate_execution_authorization,
)
from weaver.pass_spec import PassSpec
from weaver.proposal import (
    ProposalError,
    ProposalStatus,
    build_deterministic_proposal,
    execute_approved_proposal,
)


def _spec(**kw) -> PassSpec:
    base = dict(
        pass_id="D2",
        objective="identity continuity",
        base_sha="0" * 40,
        allowed_paths=["weaver/"],
        required_tests=[],
        publication_required=False,
    )
    base.update(kw)
    return PassSpec(**base)


def _repo(path, *, origin: str | None = None):
    """A checkout. ``origin=None`` is a local path: no remote, so no identity."""
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q"], cwd=path, check=True)
    subprocess.run(["git", "config", "user.email", "t@t"], cwd=path, check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=path, check=True)
    (path / "README.md").write_text("checkout\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=path, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=path, check=True)
    if origin:
        subprocess.run(["git", "remote", "add", "origin", origin], cwd=path, check=True)
    return path


def _code(excinfo) -> str:
    return excinfo.value.code


# ── positive controls ────────────────────────────────────────────────────────

def test_origin_bearing_checkout_binds_by_repository_identity(human_authorization, tmp_path):
    store, grant = human_authorization
    repo = _repo(tmp_path / "checkout", origin="https://github.com/owner/name.git")
    spec = _spec()
    grant(spec)

    authorization = validate_execution_authorization(spec, store=store, repo_root=str(repo))

    assert authorization.id == spec.authorization_ref


def test_local_path_checkout_binds_by_the_declared_path(human_authorization, tmp_path):
    """The D1 escape: a checkout with no origin. It is now bound, not skipped."""
    store, grant = human_authorization
    repo = _repo(tmp_path / "local-only")
    spec = _spec()
    grant(spec, checkout_ref=str(repo))

    authorization = validate_execution_authorization(spec, store=store, repo_root=str(repo))

    assert authorization.id == spec.authorization_ref


def test_repository_slug_comparison_is_case_insensitive(human_authorization, tmp_path):
    """GitHub treats Owner/Repo and owner/repo as one repository."""
    store, grant = human_authorization
    repo = _repo(tmp_path / "cased", origin="https://github.com/Owner/Name.git")
    spec = _spec()
    grant(spec, repository="owner/name")

    validate_execution_authorization(spec, store=store, repo_root=str(repo))


def test_a_fully_named_chain_passes_with_a_matching_context(human_authorization, tmp_path):
    store, grant = human_authorization
    repo = _repo(tmp_path / "named", origin="https://github.com/owner/name.git")
    spec = _spec()
    grant(spec, project_ref="proj-A", repository="owner/name", session_ref="sess-A")

    validate_execution_authorization(
        spec,
        store=store,
        repo_root=str(repo),
        execution_context=ExecutionContext(
            project_ref="proj-A", repository="owner/name", session_ref="sess-A"
        ),
    )


# ── the spec must name what it will execute ──────────────────────────────────

@pytest.mark.parametrize(
    "field,expected",
    [
        ("project_ref", "AUTHORIZATION_PROJECT_REQUIRED"),
        ("repository", "AUTHORIZATION_REPOSITORY_REQUIRED"),
        ("session_ref", "AUTHORIZATION_SESSION_REQUIRED"),
    ],
)
def test_a_spec_that_names_nothing_is_refused(
    human_authorization, tmp_path, field, expected
):
    store, grant = human_authorization
    repo = _repo(tmp_path / "unnamed")
    spec = _spec()
    spec.project_ref, spec.repository, spec.session_ref = "proj-1", "owner/name", "sess-1"
    setattr(spec, field, None)
    grant(spec, checkout_ref=str(repo), stamp_identity=False)
    assert getattr(spec, field) is None

    with pytest.raises(ExecutionAuthorizationError) as exc:
        validate_execution_authorization(spec, store=store, repo_root=str(repo))

    assert _code(exc) == expected


# ── no cross-project / cross-repository / cross-session reuse ────────────────

def test_an_authorization_is_not_reusable_for_another_project(human_authorization, tmp_path):
    store, grant = human_authorization
    repo = _repo(tmp_path / "reuse")
    spec = _spec()
    spec.project_ref, spec.repository, spec.session_ref = "proj-B", "owner/name", "sess-A"
    grant(
        spec,
        project_ref="proj-A",
        repository="owner/name",
        session_ref="sess-A",
        checkout_ref=str(repo),
        stamp_identity=False,
    )

    with pytest.raises(ExecutionAuthorizationError) as exc:
        validate_execution_authorization(spec, store=store, repo_root=str(repo))

    assert _code(exc) == "AUTHORIZATION_PROJECT_MISMATCH"


def test_an_authorization_is_not_reusable_for_another_repository(human_authorization, tmp_path):
    store, grant = human_authorization
    repo = _repo(tmp_path / "reuse-repo")
    spec = _spec()
    spec.project_ref, spec.repository, spec.session_ref = "proj-A", "other/repo", "sess-A"
    grant(
        spec,
        project_ref="proj-A",
        repository="owner/name",
        session_ref="sess-A",
        checkout_ref=str(repo),
        stamp_identity=False,
    )

    with pytest.raises(ExecutionAuthorizationError) as exc:
        validate_execution_authorization(spec, store=store, repo_root=str(repo))

    assert _code(exc) == "AUTHORIZATION_REPOSITORY_MISMATCH"


def test_an_authorization_is_not_reusable_for_another_session(human_authorization, tmp_path):
    store, grant = human_authorization
    repo = _repo(tmp_path / "reuse-session")
    spec = _spec()
    spec.project_ref, spec.repository, spec.session_ref = "proj-A", "owner/name", "sess-B"
    grant(
        spec,
        project_ref="proj-A",
        repository="owner/name",
        session_ref="sess-A",
        checkout_ref=str(repo),
        stamp_identity=False,
    )

    with pytest.raises(ExecutionAuthorizationError) as exc:
        validate_execution_authorization(spec, store=store, repo_root=str(repo))

    assert _code(exc) == "AUTHORIZATION_SESSION_MISMATCH"


# ── checkout binding ────────────────────────────────────────────────────────

def test_an_unbound_local_checkout_is_refused_not_assumed(human_authorization, tmp_path):
    """The D1 residual, closed. No origin and no declared path means no binding."""
    store, grant = human_authorization
    repo = _repo(tmp_path / "unbound")
    spec = _spec()
    grant(spec)  # no checkout_ref

    with pytest.raises(ExecutionAuthorizationError) as exc:
        validate_execution_authorization(spec, store=store, repo_root=str(repo))

    assert _code(exc) == "AUTHORIZATION_CHECKOUT_UNBOUND"


def test_a_different_checkout_than_the_authorized_one_is_refused(human_authorization, tmp_path):
    store, grant = human_authorization
    authorized = _repo(tmp_path / "authorized")
    elsewhere = _repo(tmp_path / "elsewhere")
    spec = _spec()
    grant(spec, checkout_ref=str(authorized))

    with pytest.raises(ExecutionAuthorizationError) as exc:
        validate_execution_authorization(spec, store=store, repo_root=str(elsewhere))

    assert _code(exc) == "AUTHORIZATION_CHECKOUT_MISMATCH"


def test_a_checkout_of_another_repository_is_refused(human_authorization, tmp_path):
    store, grant = human_authorization
    repo = _repo(tmp_path / "wrong-origin", origin="https://github.com/other/repo.git")
    spec = _spec()
    grant(spec, repository="owner/name")

    with pytest.raises(ExecutionAuthorizationError) as exc:
        validate_execution_authorization(spec, store=store, repo_root=str(repo))

    assert _code(exc) == "AUTHORIZATION_REPOSITORY_MISMATCH"


def test_a_nested_checkout_path_resolves_to_the_repository_root(human_authorization, tmp_path):
    """Binding is on the checkout, not on whichever subdirectory work happens in."""
    store, grant = human_authorization
    repo = _repo(tmp_path / "nested")
    nested = repo / "weaver"
    nested.mkdir()
    spec = _spec()
    grant(spec, checkout_ref=str(repo))

    validate_execution_authorization(spec, store=store, repo_root=str(nested))


# ── mutation control: the binding is what closes the escape ─────────────────

def test_disabling_the_checkout_binding_reopens_the_local_path_escape(
    human_authorization, tmp_path, monkeypatch
):
    """A negative control on the control itself.

    If ``_validate_checkout`` is stubbed out, the unbound local checkout is
    accepted again. That proves the refusal above comes from this binding rather
    than from some other check that happens to fire first.
    """
    import weaver.execution_authorization as mod

    store, grant = human_authorization
    repo = _repo(tmp_path / "unbound-control")
    spec = _spec()
    grant(spec)

    with pytest.raises(ExecutionAuthorizationError):
        validate_execution_authorization(spec, store=store, repo_root=str(repo))

    monkeypatch.setattr(mod, "_validate_checkout", lambda **_: None)
    validate_execution_authorization(spec, store=store, repo_root=str(repo))


# ── the identity survives the boundary that used to drop it ─────────────────

def test_the_project_identity_survives_the_spec_contract(tmp_path):
    """The defect: ``project_id`` was added after ``to_dict()`` and discarded.

    ``PassSpec.from_dict`` filters to known fields, so a key written beside the
    contract never reached the authorization or the execution.
    """
    repo = _repo(tmp_path / "contract")
    patch = {
        "patch_id": "p1",
        "review": {"objective": "o"},
        "files": [{"path": "weaver/x.py", "content": "def x():\n    return 1\n"}],
    }
    project = {"id": "proj-contract", "name": "Contract"}

    data = build_pass_spec_for_patch(project, patch, repo_root=str(repo))

    assert data["project_ref"] == "proj-contract"
    assert PassSpec.from_dict(data).project_ref == "proj-contract"


def test_the_project_adapter_refuses_a_spec_for_another_project(tmp_path):
    repo = _repo(tmp_path / "adapter")
    spec = _spec(project_ref="proj-B", repository="owner/name", session_ref="sess-1")

    out = execute_project_patch(
        {"id": "proj-A"}, {}, spec, {}, repo_root=str(repo)
    )

    assert out["state"] == "BLOCKED"
    assert "IDENTITY_DISCONTINUITY" in out["execution"]["message"]
    assert out["mutation_path"].startswith("NONE")


# ── K5: a proposal is about one project and one repository ──────────────────

def test_k5_refuses_a_proposal_executed_against_another_project(tmp_path):
    repo = _repo(tmp_path / "k5")
    head = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repo, text=True
    ).strip()
    proposal = build_deterministic_proposal(
        "objective", anchor=head, project_ref="proj-A", repository="owner/name"
    )
    proposal.authorization_status = ProposalStatus.APPROVED.value
    spec = _spec(project_ref="proj-B", repository="owner/name", session_ref="sess-1")

    with pytest.raises(ProposalError, match="identity discontinuity"):
        execute_approved_proposal(proposal, spec, repo_root=str(repo))


def test_k5_refuses_a_proposal_executed_against_another_repository(tmp_path):
    repo = _repo(tmp_path / "k5-repo")
    proposal = build_deterministic_proposal(
        "objective", anchor="0" * 40, project_ref="proj-A", repository="owner/name"
    )
    proposal.authorization_status = ProposalStatus.APPROVED.value
    spec = _spec(project_ref="proj-A", repository="other/repo", session_ref="sess-1")

    with pytest.raises(ProposalError, match="identity discontinuity"):
        execute_approved_proposal(proposal, spec, repo_root=str(repo))


def test_an_identity_free_proposal_still_reaches_the_authorization_boundary(tmp_path):
    """Legacy proposals keep their behaviour: they are refused for authority,
    not for identity, so the historical path is not silently reclassified."""
    repo = _repo(tmp_path / "legacy")
    proposal = build_deterministic_proposal("objective", anchor="0" * 40)
    proposal.authorization_status = ProposalStatus.APPROVED.value
    spec = _spec(project_ref="proj-A", repository="owner/name", session_ref="sess-1")

    result = execute_approved_proposal(proposal, spec, repo_root=str(repo))

    assert result.status == "BLOCKED"
    assert "AUTHORIZATION_REQUIRED" in result.message
    assert "identity discontinuity" not in result.message


# ── the same refusals, through the production entry point ────────────────────
#
# D2's identity evidence used to be reachable only through the K5 proposal
# adapter. These prove the refusals on the path production actually uses
# (project_execute_governed → execute_project_patch → execute_patch → K15), so
# the evidence does not depend on that adapter being kept. The case is built to
# be *ready*, so the refusal comes from identity and not from readiness.

def _ready_case(root, *, spec_repository, spec_session, grant, **grant_kwargs):
    """A ready patch whose authorization names a *different* repository/session.

    The grant is recorded before the spec is serialised, so the PassSpec carries
    the authorization reference the adapter resolves at K15.
    """
    from solspire.project_execution import (
        build_patch_approval,
        pass_spec_hash,
        patch_content_hash,
    )
    from weaver.patch import _unified_diff

    repo = _repo(root, origin="https://github.com/owner/name.git")
    (repo / "fixture.txt").write_text("before\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "fixture"], cwd=repo, check=True)
    head = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repo, text=True
    ).strip()
    subprocess.run(
        ["git", "update-ref", "refs/remotes/origin/main", head], cwd=repo, check=True
    )

    spec = _spec(
        base_sha=head,
        allowed_paths=["fixture.txt"],
        project_ref="proj-A",
        repository=spec_repository,
        session_ref=spec_session,
    )
    spec.validate_structure()

    # The authorization names the *other* identity; stamp_identity=False keeps
    # the spec's own (mismatched) fields intact.
    grant(spec, stamp_identity=False, **grant_kwargs)

    patch = {
        "patch_id": "p-identity",
        "plan_id": "plan-identity",
        "plan_content_hash": "planhash-identity",
        "changeset_id": "cs-identity",
        "status": "VALID",
        "base_head_sha": head,
        "base_origin_sha": head,
        "files": [{
            "path": "fixture.txt",
            "operation": "MODIFY",
            "symbols_or_regions": [],
            "before": "before\n",
            "after": "after\n",
            "patch_text": _unified_diff("fixture.txt", "before\n", "after\n", "MODIFY"),
        }],
        "tests": {},
        "impact": {},
        "validation": {},
        "review": {"objective": "identity continuity fixture"},
        "authorization": {},
        "execution": {},
    }
    ps = spec.to_dict()
    ps["pass_spec_hash"] = pass_spec_hash(spec)
    ps["bound_patch_id"] = "p-identity"
    ps["bound_patch_hash"] = patch_content_hash(patch)
    approval = build_patch_approval(patch, ps, readiness_acknowledged=True)
    return repo, patch, ps, approval


def test_the_canonical_entry_refuses_a_spec_for_another_repository(
    human_authorization, tmp_path
):
    store, grant = human_authorization
    repo, patch, ps, approval = _ready_case(
        tmp_path / "canon-repo",
        spec_repository="other/repo",
        spec_session="sess-A",
        grant=grant,
        operations=["patch", "commit"],
        project_ref="proj-A",
        repository="owner/name",
        session_ref="sess-A",
    )

    out = execute_project_patch(
        {"id": "proj-A"},
        patch,
        ps,
        approval,
        repo_root=str(repo),
        run_k3=True,
        authorization_store=store,
    )

    assert out["state"] == "BLOCKED"
    assert "REPOSITORY_MISMATCH" in out["execution"]["message"]
    # Stronger than a path label: the checkout is byte-identical.
    assert (repo / "fixture.txt").read_text(encoding="utf-8") == "before\n"


def test_the_canonical_entry_refuses_a_spec_for_another_session(
    human_authorization, tmp_path
):
    store, grant = human_authorization
    repo, patch, ps, approval = _ready_case(
        tmp_path / "canon-session",
        spec_repository="owner/name",
        spec_session="sess-B",
        grant=grant,
        operations=["patch", "commit"],
        project_ref="proj-A",
        repository="owner/name",
        session_ref="sess-A",
    )

    out = execute_project_patch(
        {"id": "proj-A"},
        patch,
        ps,
        approval,
        repo_root=str(repo),
        run_k3=True,
        authorization_store=store,
    )

    assert out["state"] == "BLOCKED"
    assert "SESSION_MISMATCH" in out["execution"]["message"]
    assert (repo / "fixture.txt").read_text(encoding="utf-8") == "before\n"
