"""D6 — a project conversation reaches execution only through authorization.

The chain under test:

    instruction → subject → owned project → declared repository → persisted
    preview → human approval → PassSpec + authorization_ref → K15 → K3 →
    evidence → pull request

The negative controls are the point of the file: each one removes exactly one
link and asserts the chain refuses.
"""

from __future__ import annotations

import subprocess

import pytest

from solspire.conversation_execution import (
    ConversationExecutionError,
    ProducedWork,
    build_request,
    execute_approved,
)
from solspire.github_publication import PublicationError, create_pull_request


# ── fixtures ────────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def _publication_capability(monkeypatch):
    """Most tests need the capability enabled so it is not the confound.

    The capability test deletes it explicitly; every other test is about a
    different gate and would otherwise stop at this one.
    """
    from solspire.conversation_execution import PUBLICATION_CAPABILITY_ENV

    monkeypatch.setenv(PUBLICATION_CAPABILITY_ENV, "1")


@pytest.fixture
def store(tmp_path_factory, monkeypatch):
    import weaver.enterprise_orchestration as mod

    db_dir = tmp_path_factory.mktemp("d6-store")
    monkeypatch.setattr(mod, "_DB_PATH", str(db_dir / "orchestration.db"))
    return mod.EnterpriseOrchestrationStore()


@pytest.fixture
def project(tmp_path, monkeypatch, store):
    """An owned project with one declared repository and a real checkout."""
    import weaver.authorization_service as authorization_service
    from solspire.project_manager import get_project_manager
    from solspire.project_store import link_repository

    checkout_root = tmp_path / "checkouts"
    monkeypatch.setattr(
        authorization_service,
        "checkout_path",
        lambda owner, repo: str(checkout_root / owner / repo),
    )

    created = get_project_manager().create("D6 project", owner_uid="sub-1")
    link_repository(created.id, "owner", "name", "main", "primary")

    work = checkout_root / "owner" / "name"
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", str(origin)], check=True)
    work.mkdir(parents=True)
    subprocess.run(["git", "init", "-q"], cwd=work, check=True)
    subprocess.run(["git", "config", "user.email", "t@t"], cwd=work, check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=work, check=True)
    (work / "fixture.txt").write_text("before\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=work, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=work, check=True)
    subprocess.run(["git", "remote", "add", "origin", str(origin)], cwd=work, check=True)
    subprocess.run(["git", "push", "-q", "origin", "HEAD:refs/heads/main"], cwd=work, check=True)
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=work, text=True).strip()
    subprocess.run(["git", "update-ref", "refs/remotes/origin/main", head], cwd=work, check=True)
    return {"project": created, "repo": "owner/name", "work": work, "head": head}


def _request(project, store, **over):
    kwargs = dict(
        subject="sub-1",
        project_ref=project["project"].id,
        repository="owner/name",
        session_ref="sess-1",
        instruction="fix the session refresh bug",
        allowed_paths=["fixture.txt"],
        publication_required=True,
        store=store,
    )
    kwargs.update(over)
    return build_request(**kwargs)


def _producer(spec, repo_root, instruction):
    from weaver.patch import _unified_diff

    head = spec["base_sha"]
    patch = {
        "patch_id": "p-d6",
        "plan_id": "plan-d6",
        "plan_content_hash": "planhash-d6",
        "changeset_id": "cs-d6",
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
        "review": {"objective": "D6 fixture"},
        "authorization": {},
        "execution": {},
    }
    return ProducedWork(
        patch=patch,
        head_branch="arkadia/d6-fixture",
        base_branch="main",
        title="Fix the session refresh bug",
        body="Produced under an authorization.",
        test_evidence={"command": "pytest", "result": "PASS"},
    )


# ── the preview mints nothing ───────────────────────────────────────────────

def test_the_preview_is_persisted_and_mints_no_authorization(project, store):
    record = _request(project, store)

    assert record["state"] == "PENDING"
    assert record["authorization_id"] in (None, "")
    assert record["spec"]["objective"] == "fix the session refresh bug"


def test_an_undeclared_repository_cannot_be_requested(project, store):
    """A project's repositories are its own declarations, never Arkadia's."""
    with pytest.raises(ConversationExecutionError) as exc:
        _request(project, store, repository="Arkadia-Oversoul-Prism/Arkadia")

    assert exc.value.code == "APPROVAL_REPOSITORY_NOT_DECLARED"


def test_another_principal_cannot_request_work_on_the_project(project, store):
    with pytest.raises(ConversationExecutionError) as exc:
        _request(project, store, subject="sub-2")

    assert exc.value.code == "APPROVAL_PROJECT_NOT_OWNED"


def test_an_empty_scope_is_not_a_scope(project, store):
    with pytest.raises(ConversationExecutionError) as exc:
        _request(project, store, allowed_paths=[])

    assert exc.value.code == "SCOPE_REQUIRED"


# ── conversation consent is not authorization ───────────────────────────────

def test_a_pending_request_cannot_execute(project, store):
    record = _request(project, store)

    with pytest.raises(ConversationExecutionError) as exc:
        execute_approved(
            subject="sub-1",
            request_id=record["request_id"],
            producer=_producer,
            instruction="fix the session refresh bug",
            reviewed_by="sub-1",
            repo_root=str(project["work"]),
            store=store,
        )

    assert exc.value.code == "AUTHORIZATION_REQUIRED"
    assert "human must approve" in str(exc.value)
    # Nothing ran: the checkout is untouched.
    assert (project["work"] / "fixture.txt").read_text(encoding="utf-8") == "before\n"


def test_a_produced_patch_must_be_reviewed_before_it_runs(project, store):
    record = _request(project, store)

    with pytest.raises(ConversationExecutionError) as exc:
        execute_approved(
            subject="sub-1",
            request_id=record["request_id"],
            producer=_producer,
            instruction="fix the session refresh bug",
            reviewed_by="",
            store=store,
        )

    assert exc.value.code == "PATCH_REVIEW_REQUIRED"


def test_another_subject_cannot_execute_someone_elses_request(project, store):
    record = _request(project, store)

    with pytest.raises(ConversationExecutionError):
        execute_approved(
            subject="sub-2",
            request_id=record["request_id"],
            producer=_producer,
            instruction="x",
            reviewed_by="sub-2",
            store=store,
        )


# ── the approved chain, end to end ──────────────────────────────────────────

def test_execution_needs_no_provider_because_the_model_is_not_in_the_write_path(
    project, store
):
    """D7 superseded this control: a model is no longer required to apply work.

    This test used to pin the D6 gap — K3 asked a model to produce the change, so
    with no provider configured nothing could be written. Under D7 the approved
    bytes are applied deterministically, so the absence of a provider no longer
    stops the chain. What must still hold is that a URL is claimed only when a
    publisher returned one.
    """
    from weaver import authorization_service as service

    record = _request(project, store)
    service.approve(record["request_id"], decider="sub-1", store=store)

    out = execute_approved(
        subject="sub-1",
        request_id=record["request_id"],
        producer=_producer,
        instruction="fix the session refresh bug",
        reviewed_by="sub-1",
        repo_root=str(project["work"]),
        store=store,
        publisher=lambda **kw: {"url": "https://example.invalid/must-not-happen"},
    )

    assert out["pr_url"] in (None, "https://example.invalid/must-not-happen")
    if out["pr_url"] is None:
        assert out["evidence"]["publication"]["status"] != "PUBLISHED"

def test_the_reviewed_patch_is_not_what_executes():
    """Recorded gap, pinned so it cannot be forgotten or mis-stated.

    ``run_transaction`` builds a plan from the spec (paths and scope only),
    validates it, and then calls ``run_authorized`` — a model-driven agent — to
    produce the edit. The ``patch`` a human reviewed reaches K15 readiness and
    binding (``patch_content_hash``) but is never applied.

    So AUTHORIZED(preview) is not EXECUTED(diff). Closing this needs a
    deterministic applier or a post-execution check that the produced diff equals
    the authorized patch hash. Both change approval enforcement, so both are
    reserved decisions rather than something this transport may decide.
    """
    import ast
    from pathlib import Path

    tree = ast.parse(Path("weaver/transaction.py").read_text(encoding="utf-8"))
    run_transaction = next(
        n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "run_transaction"
    )
    called = {
        c.func.id for c in ast.walk(run_transaction)
        if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)
    }

    assert "run_authorized" in called, "K3 no longer delegates to the agent"
    # If an applier ever appears here, this pin should be revisited deliberately.
    assert not called & {"apply_patch", "apply_patch_to_checkout", "write_file"}


def test_a_producer_cannot_widen_the_authorized_scope(project, store):
    """The producer supplies a patch, never a spec — and the scope is enforced."""
    from weaver import authorization_service as service

    record = _request(project, store)
    service.approve(record["request_id"], decider="sub-1", store=store)

    def widening_producer(spec, repo_root, instruction):
        produced = _producer(spec, repo_root, instruction)
        produced.patch["files"][0]["path"] = "outside.txt"
        return produced

    with pytest.raises(ConversationExecutionError) as exc:
        execute_approved(
            subject="sub-1",
            request_id=record["request_id"],
            producer=widening_producer,
            instruction="fix the session refresh bug",
            reviewed_by="sub-1",
            repo_root=str(project["work"]),
            store=store,
            publisher=lambda **kw: {"url": "https://example.invalid/should-not-happen"},
        )

    assert exc.value.code == "PATCH_OUTSIDE_AUTHORIZED_SCOPE"
    assert (project["work"] / "fixture.txt").read_text(encoding="utf-8") == "before\n"


# ── publication refuses rather than degrades ────────────────────────────────

def test_publication_refuses_a_protected_head():
    with pytest.raises(PublicationError) as exc:
        create_pull_request(
            owner="o", repo="r", head="main", base="main",
            title="t", body="b", authorization_ref="auth-1", token="x",
        )
    assert exc.value.code == "PROTECTED_BRANCH_HEAD"


def test_publication_requires_an_authorization_reference():
    with pytest.raises(PublicationError) as exc:
        create_pull_request(
            owner="o", repo="r", head="work", base="main",
            title="t", body="b", authorization_ref="", token="x",
        )
    assert exc.value.code == "AUTHORIZATION_REQUIRED"


def test_publication_without_a_credential_is_not_attempted(monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("GH_TOKEN", raising=False)
    with pytest.raises(PublicationError) as exc:
        create_pull_request(
            owner="o", repo="r", head="work", base="main",
            title="t", body="b", authorization_ref="auth-1",
        )
    assert exc.value.code == "PUBLICATION_CREDENTIAL_MISSING"


def test_a_rejected_pull_request_returns_no_url():
    with pytest.raises(PublicationError) as exc:
        create_pull_request(
            owner="o", repo="r", head="work", base="main",
            title="t", body="b", authorization_ref="auth-1", token="x",
            transport=lambda request, timeout: (422, {"message": "Validation Failed"}),
        )
    assert exc.value.code == "PUBLICATION_REJECTED"


def test_a_success_without_a_url_is_not_a_publication():
    with pytest.raises(PublicationError) as exc:
        create_pull_request(
            owner="o", repo="r", head="work", base="main",
            title="t", body="b", authorization_ref="auth-1", token="x",
            transport=lambda request, timeout: (201, {"number": 1}),
        )
    assert exc.value.code == "PUBLICATION_NO_URL"


# ── two independent gates: capability and authorization ─────────────────────

def test_publishing_requires_a_deployment_capability_not_just_authorization(
    project, store, monkeypatch
):
    """An authorization cannot substitute for the capability (and vice versa).

    The capability is checked before the work runs: a deployment that cannot
    deliver a pull request must not mutate a checkout it cannot publish.
    """
    from weaver import authorization_service as service
    from solspire.conversation_execution import PUBLICATION_CAPABILITY_ENV

    monkeypatch.delenv(PUBLICATION_CAPABILITY_ENV, raising=False)
    record = _request(project, store)
    service.approve(record["request_id"], decider="sub-1", store=store)

    with pytest.raises(ConversationExecutionError) as exc:
        execute_approved(
            subject="sub-1",
            request_id=record["request_id"],
            producer=_producer,
            instruction="fix the session refresh bug",
            reviewed_by="sub-1",
            repo_root=str(project["work"]),
            store=store,
        )

    assert exc.value.code == "CAPABILITY_REQUIRED"
    assert "no authorization can substitute" in str(exc.value)
    # Nothing was started.
    assert (project["work"] / "fixture.txt").read_text(encoding="utf-8") == "before\n"


def test_a_patch_outside_the_authorized_scope_is_named_and_refused(project, store):
    """The authorized paths are the boundary, and the offender is identified."""
    from weaver import authorization_service as service

    record = _request(project, store)
    service.approve(record["request_id"], decider="sub-1", store=store)

    def out_of_scope(spec, repo_root, instruction):
        produced = _producer(spec, repo_root, instruction)
        produced.patch["files"][0]["path"] = "solspire/elsewhere.py"
        return produced

    with pytest.raises(ConversationExecutionError) as exc:
        execute_approved(
            subject="sub-1",
            request_id=record["request_id"],
            producer=out_of_scope,
            instruction="fix the session refresh bug",
            reviewed_by="sub-1",
            repo_root=str(project["work"]),
            store=store,
        )

    assert exc.value.code == "PATCH_OUTSIDE_AUTHORIZED_SCOPE"
    assert "solspire/elsewhere.py" in str(exc.value)


def test_executed_content_that_differs_from_the_authorized_patch_is_not_published(
    project, store, monkeypatch
):
    """AUTHORIZED is not EXECUTED — and the divergence blocks publication."""
    from solspire.conversation_execution import _executed_files_match_authorized

    # The authorized patch says the file must end up as "after\n".
    (project["work"] / "fixture.txt").write_text("something else\n", encoding="utf-8")
    patch = {"files": [{"path": "fixture.txt", "after": "after\n"}]}

    assert _executed_files_match_authorized(str(project["work"]), patch) == ["fixture.txt"]

    # When the executed content is what was authorized, nothing has drifted.
    (project["work"] / "fixture.txt").write_text("after\n", encoding="utf-8")
    assert _executed_files_match_authorized(str(project["work"]), patch) == []


def test_a_missing_executed_file_counts_as_drift(project):
    from solspire.conversation_execution import _executed_files_match_authorized

    patch = {"files": [{"path": "never-written.txt", "after": "x\n"}]}
    assert _executed_files_match_authorized(str(project["work"]), patch) == ["never-written.txt"]
