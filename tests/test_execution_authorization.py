"""D1 — a PassSpec references a human authorization; it never is one.

Every negative control here is asserted against the real boundary (K15
``execute_patch`` / K3 ``run_transaction``) or against the validator that both
of them call. The final test proves the enforcement is load-bearing: with the
validator stubbed out, a legacy spec stops being refused.
"""
from __future__ import annotations

import subprocess

import pytest

import weaver.authorization_revocation as revmod
import weaver.enterprise_orchestration as eo
from weaver.execution import execute_patch
from weaver.execution_authorization import (
    ExecutionAuthorizationError,
    ExecutionContext,
    build_engineering_scope,
    required_operations,
    validate_execution_authorization,
)
from weaver.pass_spec import PassSpec, spec_content_hash
from weaver.transaction import run_transaction


def _spec(**kw) -> PassSpec:
    base = dict(
        pass_id="D1-TEST",
        objective="governed execution",
        base_sha="abc1234",
        allowed_paths=["weaver/"],
        forbidden_paths=["api/"],
        required_tests=[],
        commit_required=False,
        push_allowed=False,
        publication_required=False,
    )
    base.update(kw)
    return PassSpec(**base)


def _repo(path):
    subprocess.run(["git", "init", "-q"], cwd=path, check=True)
    subprocess.run(["git", "config", "user.email", "t@t"], cwd=path, check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=path, check=True)
    (path / "weaver").mkdir()
    (path / "weaver" / "x.py").write_text("def z():\n    return 0\n")
    subprocess.run(["git", "add", "."], cwd=path, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=path, check=True)
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=path, text=True).strip()


def _code(excinfo) -> str:
    return excinfo.value.code


# ── positive controls ────────────────────────────────────────────────────────

def test_spec_references_an_independently_recorded_human_decision(human_authorization):
    store, grant = human_authorization
    spec = _spec()

    # Constructing the spec created no authority.
    assert spec.authorization_ref is None

    authorization = grant(spec)

    assert spec.authorization_ref == authorization.id
    assert spec.subject_ref == "subject-1"
    # The record exists independently of the spec, and predates it being used.
    assert store.authorization(subject="subject-1", authorization_id=authorization.id).id == authorization.id


def test_valid_authorization_passes_the_boundary(human_authorization, tmp_path):
    store, grant = human_authorization
    spec = _spec()
    grant(spec, checkout_ref=str(tmp_path))

    authorization = validate_execution_authorization(spec, store=store, repo_root=str(tmp_path))

    assert authorization.id == spec.authorization_ref


def test_project_repository_and_session_bindings_match(human_authorization, tmp_path):
    store, grant = human_authorization
    spec = _spec()
    grant(
        spec,
        project_ref="proj-1",
        repository="owner/name",
        session_ref="sess-1",
        checkout_ref=str(tmp_path),
    )

    validate_execution_authorization(
        spec,
        store=store,
        repo_root=str(tmp_path),
        execution_context=ExecutionContext(
            project_ref="proj-1", repository="owner/name", session_ref="sess-1"
        ),
    )


def test_operations_are_derived_from_the_spec_not_declared():
    assert required_operations(_spec()) == frozenset({"patch"})
    assert required_operations(_spec(commit_required=True)) == frozenset({"patch", "commit"})
    assert required_operations(
        _spec(commit_required=True, push_allowed=True, publication_required=True)
    ) == frozenset({"patch", "commit", "push"})


def test_scope_shape_binds_the_exact_spec_content(human_authorization):
    store, grant = human_authorization
    spec = _spec()
    scope = build_engineering_scope(spec, project_ref="p", repository="o/r", session_ref="s")

    assert scope["spec_hash"] == spec_content_hash(spec)
    assert set(scope) == {"project_ref", "repository", "session_ref", "operations", "spec_hash"}


# ── negative controls: the reference itself ──────────────────────────────────

def test_missing_authorization_reference_is_refused(human_authorization, tmp_path):
    store, _ = human_authorization
    spec = _spec()
    spec.subject_ref = "subject-1"  # a subject alone grants nothing

    with pytest.raises(ExecutionAuthorizationError) as excinfo:
        validate_execution_authorization(spec, store=store, repo_root=str(tmp_path))
    assert _code(excinfo) == "AUTHORIZATION_REQUIRED"


def test_missing_subject_is_refused(human_authorization, tmp_path):
    store, grant = human_authorization
    spec = _spec()
    grant(spec)
    spec.subject_ref = None

    with pytest.raises(ExecutionAuthorizationError) as excinfo:
        validate_execution_authorization(spec, store=store, repo_root=str(tmp_path))
    assert _code(excinfo) == "AUTHORIZATION_SUBJECT_REQUIRED"


def test_unknown_authorization_id_is_refused(human_authorization, tmp_path):
    store, _ = human_authorization
    spec = _spec()
    spec.authorization_ref = "auth-does-not-exist"
    spec.subject_ref = "subject-1"

    with pytest.raises(ExecutionAuthorizationError) as excinfo:
        validate_execution_authorization(spec, store=store, repo_root=str(tmp_path))
    assert _code(excinfo) == "AUTHORIZATION_NOT_FOUND"


def test_model_originated_authority_event_is_refused(human_authorization, tmp_path):
    """A model cannot mint an authorization by writing origin='model'."""
    store, grant = human_authorization
    spec = _spec()
    grant(spec, origin="model")

    with pytest.raises(ExecutionAuthorizationError) as excinfo:
        validate_execution_authorization(spec, store=store, repo_root=str(tmp_path))
    assert _code(excinfo) == "AUTHORIZATION_NOT_HUMAN_ORIGIN"


def test_a_rejected_decision_cannot_become_an_authorization(human_authorization):
    """The canonical store refuses to mint an authorization from a REJECT event."""
    store, _ = human_authorization
    proposal = store.proposal(
        subject="subject-1", enterprise_id="eng", objective="x", rationale="r",
        recommended_actions=[], required_authority="human", tool_selections=[],
    )
    reject = store.authority_event(
        subject="subject-1", actor="subject-1", authority_context="w",
        action="REJECT", previous_state="PROPOSED", new_state="REJECTED",
        origin="human", authentication_context="firebase",
        correlation_id=proposal.correlation_id,
    )
    with pytest.raises(ValueError):
        store.authorize(
            subject="subject-1", proposal_id=proposal.id, authority_event_id=reject.id,
            scope={"project_ref": "p"}, constraints={},
        )


def test_revoked_authorization_is_refused(human_authorization, tmp_path, monkeypatch):
    store, grant = human_authorization
    revocations = revmod.AuthorizationRevocationStore()
    monkeypatch.setattr(revmod, "_DB_PATH", str(tmp_path / "revocations.db"))
    spec = _spec()
    authorization = grant(spec)
    revocations.revoke(
        authorization_id=authorization.id, subject="subject-1",
        reason="test revocation", revoked_by="human-1",
    )

    with pytest.raises(ExecutionAuthorizationError) as excinfo:
        validate_execution_authorization(
            spec, store=store, revocations=revocations, repo_root=str(tmp_path)
        )
    assert _code(excinfo) == "AUTHORIZATION_NOT_DISPATCHABLE"
    assert "revoked" in str(excinfo.value)


def test_expired_authorization_is_refused(human_authorization, tmp_path):
    store, grant = human_authorization
    spec = _spec()
    grant(spec, expires_at=1.0)  # long past

    with pytest.raises(ExecutionAuthorizationError) as excinfo:
        validate_execution_authorization(spec, store=store, repo_root=str(tmp_path))
    assert _code(excinfo) == "AUTHORIZATION_NOT_DISPATCHABLE"
    assert "expired" in str(excinfo.value)


def test_store_failure_fails_closed(human_authorization, tmp_path):
    store, grant = human_authorization
    spec = _spec()
    grant(spec)

    class _Broken:
        def authorization(self, **_kw):
            raise RuntimeError("database is locked")

    with pytest.raises(ExecutionAuthorizationError) as excinfo:
        validate_execution_authorization(spec, store=_Broken(), repo_root=str(tmp_path))
    assert _code(excinfo) == "AUTHORIZATION_NOT_FOUND"


# ── negative controls: scope ────────────────────────────────────────────────

@pytest.mark.parametrize(
    "context",
    [
        ExecutionContext(project_ref="other-project"),
        ExecutionContext(repository="other/repo"),
        ExecutionContext(session_ref="other-session"),
    ],
    ids=["cross-project", "cross-repository", "cross-session"],
)
def test_cross_scope_reuse_is_refused(human_authorization, tmp_path, context):
    store, grant = human_authorization
    spec = _spec()
    grant(spec, project_ref="proj-1", repository="owner/name", session_ref="sess-1")

    with pytest.raises(ExecutionAuthorizationError) as excinfo:
        validate_execution_authorization(
            spec, store=store, repo_root=str(tmp_path), execution_context=context
        )
    assert _code(excinfo) == "AUTHORIZATION_CONTEXT_MISMATCH"


def test_operation_escalation_is_refused(human_authorization, tmp_path):
    store, grant = human_authorization
    spec = _spec(commit_required=True)  # needs patch + commit
    grant(spec, operations=["patch"])   # human granted patch only

    with pytest.raises(ExecutionAuthorizationError) as excinfo:
        validate_execution_authorization(spec, store=store, repo_root=str(tmp_path))
    assert _code(excinfo) == "AUTHORIZATION_OPERATION_ESCALATION"
    assert "commit" in str(excinfo.value)


def test_push_escalation_is_refused(human_authorization, tmp_path):
    store, grant = human_authorization
    spec = _spec(commit_required=True, push_allowed=True, publication_required=True)
    grant(spec, operations=["patch", "commit"])

    with pytest.raises(ExecutionAuthorizationError) as excinfo:
        validate_execution_authorization(spec, store=store, repo_root=str(tmp_path))
    assert _code(excinfo) == "AUTHORIZATION_OPERATION_ESCALATION"
    assert "push" in str(excinfo.value)


def test_spec_changed_after_authorization_is_refused(human_authorization, tmp_path):
    store, grant = human_authorization
    spec = _spec()
    grant(spec)
    spec.allowed_paths = ["weaver/", "api/"]  # broaden after the decision

    with pytest.raises(ExecutionAuthorizationError) as excinfo:
        validate_execution_authorization(spec, store=store, repo_root=str(tmp_path))
    assert _code(excinfo) == "AUTHORIZATION_SPEC_MISMATCH"


def test_incomplete_authorization_scope_is_refused(human_authorization, tmp_path):
    store, grant = human_authorization
    spec = _spec()
    grant(spec, scope_override={"operations": ["patch"]})  # no project/repo/session/hash

    with pytest.raises(ExecutionAuthorizationError) as excinfo:
        validate_execution_authorization(spec, store=store, repo_root=str(tmp_path))
    assert _code(excinfo) == "AUTHORIZATION_SCOPE_INCOMPLETE"


def test_checkout_repository_mismatch_is_refused(human_authorization, tmp_path):
    store, grant = human_authorization
    repo = tmp_path / "checkout"
    repo.mkdir()
    _repo(repo)
    subprocess.run(
        ["git", "remote", "add", "origin", "https://github.com/someone-else/other.git"],
        cwd=repo, check=True,
    )
    spec = _spec()
    grant(spec, repository="owner/name")

    with pytest.raises(ExecutionAuthorizationError) as excinfo:
        validate_execution_authorization(spec, store=store, repo_root=str(repo))
    assert _code(excinfo) == "AUTHORIZATION_REPOSITORY_MISMATCH"


# ── the real boundaries ─────────────────────────────────────────────────────

def test_k3_refuses_a_legacy_spec_at_the_mutation_boundary():
    spec = _spec()  # no authorization_ref: a legacy spec

    result = run_transaction(spec, require_plan_approval=False)

    assert result.status == "BLOCKED"
    assert result.stage == "authorization"
    assert "AUTHORIZATION_REQUIRED" in result.message


def test_k15_refuses_a_legacy_spec_at_the_orchestration_boundary(tmp_path):
    head = _repo(tmp_path)
    spec = _spec(base_sha=head)  # no authorization_ref

    result = execute_patch({}, spec, None, repo_root=str(tmp_path), run_k3=False)

    assert result.final_status == "BLOCKED"
    assert "AUTHORIZATION_REQUIRED" in result.message
    assert result.preflight["human_authorization"] is False


def test_calling_k3_directly_is_not_a_bypass(human_authorization):
    """Reaching the lower-level interface with a foreign subject is still refused."""
    store, grant = human_authorization
    spec = _spec()
    grant(spec)
    spec.subject_ref = "someone-else"  # the authorization is not theirs

    result = run_transaction(spec, require_plan_approval=False, authorization_store=store)

    assert result.status == "BLOCKED"
    assert result.stage == "authorization"
    assert "AUTHORIZATION_NOT_FOUND" in result.message


def test_removing_the_enforcement_changes_the_outcome(monkeypatch, tmp_path):
    """Negative control for the controls: the gate is load-bearing.

    With the validator stubbed permissive, a legacy spec is no longer stopped at
    the authorization stage. If this test ever fails, the enforcement has been
    disconnected and the refusal tests above are measuring nothing.
    """
    monkeypatch.setattr(
        "weaver.transaction.validate_execution_authorization", lambda *a, **k: None
    )
    monkeypatch.setattr("weaver.transaction.preflight", lambda *a, **k: "abc1234")

    result = run_transaction(_spec(), require_plan_approval=False, repo_root=str(tmp_path))

    assert result.stage != "authorization"
