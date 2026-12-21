"""D12 — the authority boundaries resist adversarial input and repeat execution.

Each test is a negative control for one finding from the PR #796 review. The
pre-repair shape is stated in the docstring so the control stays meaningful: a
test that would pass against the defect proves nothing.
"""

from __future__ import annotations

import os
import subprocess
import threading

import pytest

from weaver.applier import ApplyError, apply_bound, bind_patch, verify_applied
from weaver.pass_spec import PassSpec, PassSpecError, path_in_allowlist
from weaver.pathguard import PathEscape, normalize, resolve_within


# ── F1: filesystem containment ──────────────────────────────────────────────

def test_a_traversing_path_cannot_be_bound(tmp_path):
    """Pre-repair: ``src/../../x`` passed every prefix guard and was written.

    The escape is refused where the artifact is created, so it can never become
    something a human is asked to approve.
    """
    for escaping in ("src/../../OUT.txt", "../OUT.txt", "/etc/passwd", "a/./../../b"):
        with pytest.raises(ApplyError) as exc:
            bind_patch({"patch_id": "p", "base_head_sha": "0" * 40,
                        "files": [{"path": escaping, "after": "x"}]})
        assert exc.value.code == "APPLY_PATH_INVALID", escaping


def test_the_writer_refuses_an_escaping_artifact_even_if_one_exists(tmp_path):
    """Defence in depth: a hand-built BoundPatch cannot get past the writer."""
    from weaver.applier import BoundFile, BoundPatch

    repo = tmp_path / "repo"
    (repo / "src").mkdir(parents=True)
    bound = BoundPatch(
        patch_id="p", base_sha="0" * 40, digest="d",
        files=[BoundFile(path="src/../../ESCAPED.txt", before="", after="ESCAPED\n")],
    )
    with pytest.raises(ApplyError) as exc:
        apply_bound(bound, str(repo))
    assert exc.value.code == "APPLY_PATH_ESCAPE"
    assert not (tmp_path / "ESCAPED.txt").exists()


def test_a_symlink_out_of_the_checkout_is_not_a_route_out(tmp_path):
    """A symlink is an escape with a friendly name; realpath decides, not the string.

    Pre-repair: the writer joined the path and followed the link out of the tree.
    """
    from weaver.applier import BoundFile, BoundPatch

    repo = tmp_path / "repo"
    (repo / "src").mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    os.symlink(outside, repo / "src" / "link")

    bound = BoundPatch(
        patch_id="p", base_sha="0" * 40, digest="d",
        files=[BoundFile(path="src/link/escaped.txt", before="", after="ESCAPED\n")],
    )
    with pytest.raises(ApplyError) as exc:
        apply_bound(bound, str(repo))
    assert exc.value.code == "APPLY_PATH_ESCAPE"
    assert not (outside / "escaped.txt").exists()


def test_verification_reports_an_escaping_artifact_instead_of_reading_it(tmp_path):
    """Pre-repair: verify_applied joined the escaping path and reported 'clean'."""
    from weaver.applier import BoundFile, BoundPatch

    repo = tmp_path / "repo"
    (repo / "src").mkdir(parents=True)
    bound = BoundPatch(
        patch_id="p", base_sha="0" * 40, digest="d",
        files=[BoundFile(path="src/../../OUT.txt", before="", after="x")],
    )
    assert any("outside checkout" in f for f in verify_applied(bound, str(repo)))


def test_an_absolute_path_is_refused_rather_than_joined(tmp_path):
    """``os.path.join(root, '/etc/x')`` is ``/etc/x``; the form is refused first."""
    with pytest.raises(PathEscape):
        normalize("/etc/passwd")
    with pytest.raises(ApplyError) as exc:
        bind_patch({"patch_id": "p", "base_head_sha": "0" * 40,
                    "files": [{"path": "/etc/passwd", "after": "x"}]})
    assert exc.value.code == "APPLY_PATH_INVALID"


# ── F2: single-use, artifact-bound authorization ────────────────────────────

@pytest.fixture(autouse=True)
def _publication_capability(monkeypatch):
    monkeypatch.setenv("ARKADIA_GITHUB_PUBLICATION_ENABLED", "1")


@pytest.fixture
def governed(tmp_path, tmp_path_factory, monkeypatch):
    """A real project, store and git checkout — the production composition."""
    import weaver.enterprise_orchestration as orch
    import weaver.authorization_service as authz
    import solspire.project_manager as pm
    import solspire.project_store as pstore

    db = tmp_path_factory.mktemp("d12")
    monkeypatch.setattr(orch, "_DB_PATH", str(db / "orch.db"))
    monkeypatch.setattr(pm, "_DB_PATH", str(db / "projects.db"))
    monkeypatch.setattr(pstore, "_DB_PATH", str(db / "projects.db"))

    checkout_root = tmp_path / "checkouts"
    monkeypatch.setattr(authz, "checkout_path",
                        lambda owner, repo: str(checkout_root / owner / repo))
    work = checkout_root / "owner" / "name"
    work.mkdir(parents=True)
    for cmd in (["git", "init", "-q"], ["git", "config", "user.email", "t@t"],
                ["git", "config", "user.name", "t"]):
        subprocess.run(cmd, cwd=work, check=True)
    (work / "session.py").write_text("TOKEN = 'stale'\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=work, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=work, check=True)
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=work, text=True).strip()

    store = orch.EnterpriseOrchestrationStore()
    project = pm.get_project_manager().create("D12", owner_uid="sub")
    pstore.link_repository(project.id, "owner", "name", "main", "primary")
    return {"work": work, "head": head, "store": store, "project": project}


def _patch(after, head):
    from weaver.patch import _unified_diff

    return {"patch_id": "p", "plan_id": "pl", "plan_content_hash": "h",
            "changeset_id": "cs", "status": "VALID", "base_head_sha": head,
            "base_origin_sha": head,
            "files": [{"path": "session.py", "operation": "MODIFY",
                       "symbols_or_regions": [], "before": "TOKEN = 'stale'\n",
                       "after": after,
                       "patch_text": _unified_diff("session.py", "TOKEN = 'stale'\n",
                                                   after, "MODIFY")}],
            "tests": {}, "impact": {}, "validation": {},
            "review": {"objective": "o"}, "authorization": {}, "execution": {}}


def _produce(after, head):
    from solspire.conversation_execution import ProducedWork

    return lambda spec, repo_root, instruction: ProducedWork(
        patch=_patch(after, head), head_branch="b", base_branch="main", title="t")


def test_an_approval_that_binds_no_artifact_is_refused_outright(governed):
    """D12: an approval authorizes an artifact, not a scope.

    The first cut recorded an unbound approval and refused it at execution. The
    decision is refused here instead, so a scope-only approval never becomes a
    record that looks like permission.
    """
    from weaver import authorization_service as service
    from solspire.conversation_execution import build_request

    rec = build_request(subject="sub", project_ref=governed["project"].id,
                        repository="owner/name", session_ref="s", instruction="x",
                        allowed_paths=["session.py"], publication_required=False,
                        store=governed["store"])

    with pytest.raises(service.ApprovalError) as exc:
        service.approve(rec["request_id"], decider="sub", store=governed["store"])

    assert exc.value.code == "APPROVAL_ARTIFACT_REQUIRED"
    # Nothing was minted and the request is still decidable.
    assert service.get_request(rec["request_id"], subject="sub",
                               store=governed["store"])["state"] == "PENDING"
    assert service.get_request(rec["request_id"], subject="sub",
                               store=governed["store"])["authorization_id"] in (None, "")
    assert (governed["work"] / "session.py").read_text() == "TOKEN = 'stale'\n"


def test_a_legacy_unbound_approval_still_cannot_execute(governed):
    """Defence in depth for a row approved before D12 existed."""
    from weaver import authorization_service as service
    from solspire.conversation_execution import (
        ConversationExecutionError, build_request, execute_approved,
    )

    rec = build_request(subject="sub", project_ref=governed["project"].id,
                        repository="owner/name", session_ref="s", instruction="x",
                        allowed_paths=["session.py"], publication_required=False,
                        store=governed["store"])
    approved = bind_patch(_patch("TOKEN = 'x'\n", governed["head"]))
    service.approve(rec["request_id"], decider="sub", store=governed["store"],
                    artifact=approved, review_source="test_seam")
    # Simulate a legacy row: approved, but no artifact recorded.
    governed["store"].bind_approval_artifact(
        rec["request_id"], artifact=None, reviewed_by="sub", review_source="test_seam"
    )

    with pytest.raises(ConversationExecutionError) as exc:
        execute_approved(
            subject="sub", request_id=rec["request_id"],
            producer=_produce("TOKEN = 'x'\n", governed["head"]), instruction="x",
            reviewer=service.ReviewerIdentity.test_seam("sub"),
            repo_root=str(governed["work"]), store=governed["store"],
        )
    assert exc.value.code == "ARTIFACT_REQUIRED"


def test_an_artifact_that_differs_from_the_approved_one_is_refused(governed):
    """The approved bytes are the ones that run, or nothing runs."""
    from weaver import authorization_service as service
    from solspire.conversation_execution import (
        ConversationExecutionError, build_request, execute_approved,
    )

    rec = build_request(subject="sub", project_ref=governed["project"].id,
                        repository="owner/name", session_ref="s", instruction="x",
                        allowed_paths=["session.py"], publication_required=False,
                        store=governed["store"])
    approved = bind_patch(_patch("TOKEN = 'reviewed'\n", governed["head"]))
    service.approve(rec["request_id"], decider="sub", store=governed["store"],
                    artifact=approved, review_source="test_seam")

    with pytest.raises(ConversationExecutionError) as exc:
        execute_approved(
            subject="sub", request_id=rec["request_id"],
            producer=_produce("TOKEN = 'unreviewed'\n", governed["head"]),
            instruction="x",
            reviewer=service.ReviewerIdentity.test_seam("sub"),
            repo_root=str(governed["work"]), store=governed["store"],
        )
    assert exc.value.code == "ARTIFACT_MISMATCH"
    assert (governed["work"] / "session.py").read_text() == "TOKEN = 'stale'\n"


def test_one_authorization_is_one_execution(governed):
    """Pre-repair: the request stayed APPROVED, so it could run again."""
    from weaver import authorization_service as service
    from solspire.conversation_execution import (
        ConversationExecutionError, build_request, execute_approved,
    )

    rec = build_request(subject="sub", project_ref=governed["project"].id,
                        repository="owner/name", session_ref="s", instruction="x",
                        allowed_paths=["session.py"], publication_required=False,
                        store=governed["store"])
    approved = bind_patch(_patch("TOKEN = 'once'\n", governed["head"]))
    service.approve(rec["request_id"], decider="sub", store=governed["store"],
                    artifact=approved, review_source="test_seam")

    execute_approved(
        subject="sub", request_id=rec["request_id"],
        producer=_produce("TOKEN = 'once'\n", governed["head"]), instruction="x",
        reviewer=service.ReviewerIdentity.test_seam("sub"),
        repo_root=str(governed["work"]), store=governed["store"],
    )
    state = service.get_request(rec["request_id"], subject="sub",
                                store=governed["store"])["state"]
    assert state in {"EXECUTED", "EXECUTION_FAILED"}, state

    with pytest.raises(ConversationExecutionError) as exc:
        execute_approved(
            subject="sub", request_id=rec["request_id"],
            producer=_produce("TOKEN = 'twice'\n", governed["head"]), instruction="x",
            reviewer=service.ReviewerIdentity.test_seam("sub"),
            repo_root=str(governed["work"]), store=governed["store"],
        )
    assert exc.value.code == "AUTHORIZATION_ALREADY_CONSUMED"


def test_two_concurrent_executions_cannot_both_claim(governed):
    """The claim is atomic: one winner, one refusal, regardless of timing."""
    from weaver import authorization_service as service
    from solspire.conversation_execution import (
        ConversationExecutionError, build_request, execute_approved,
    )

    rec = build_request(subject="sub", project_ref=governed["project"].id,
                        repository="owner/name", session_ref="s", instruction="x",
                        allowed_paths=["session.py"], publication_required=False,
                        store=governed["store"])
    approved = bind_patch(_patch("TOKEN = 'race'\n", governed["head"]))
    service.approve(rec["request_id"], decider="sub", store=governed["store"],
                    artifact=approved, review_source="test_seam")

    results: list[str] = []
    lock = threading.Lock()
    start = threading.Barrier(2)

    def attempt() -> None:
        start.wait()
        try:
            execute_approved(
                subject="sub", request_id=rec["request_id"],
                producer=_produce("TOKEN = 'race'\n", governed["head"]),
                instruction="x",
                reviewer=service.ReviewerIdentity.test_seam("sub"),
                repo_root=str(governed["work"]), store=governed["store"],
            )
            outcome = "ran"
        except ConversationExecutionError as exc:
            outcome = exc.code
        with lock:
            results.append(outcome)

    threads = [threading.Thread(target=attempt) for _ in range(2)]
    for th in threads:
        th.start()
    for th in threads:
        th.join(timeout=60)

    assert "AUTHORIZATION_ALREADY_CONSUMED" in results, results


# ── F3: reviewer identity ───────────────────────────────────────────────────

def test_a_bare_name_is_not_a_reviewer_identity(governed):
    from solspire.conversation_execution import (
        ConversationExecutionError, build_request, execute_approved,
    )

    rec = build_request(subject="sub", project_ref=governed["project"].id,
                        repository="owner/name", session_ref="s", instruction="x",
                        allowed_paths=["session.py"], publication_required=False,
                        store=governed["store"])
    with pytest.raises(ConversationExecutionError) as exc:
        execute_approved(
            subject="sub", request_id=rec["request_id"],
            producer=_produce("TOKEN = 'x'\n", governed["head"]), instruction="x",
            reviewed_by="some-human", repo_root=str(governed["work"]),
            store=governed["store"],
        )
    assert exc.value.code == "REVIEWER_IDENTITY_REQUIRED"


def test_a_reviewer_identity_must_name_a_known_source():
    from weaver.authorization_service import ReviewerIdentity

    with pytest.raises(ValueError):
        ReviewerIdentity(subject="u", source="trust_me")


# ── F4: directory scopes ────────────────────────────────────────────────────

def test_a_directory_scope_gives_the_model_the_authorized_files(tmp_path):
    """Pre-repair: a directory scope produced an empty prompt."""
    from weaver.agent import _read_allowed

    repo = tmp_path / "repo"
    (repo / "src" / "sub").mkdir(parents=True)
    (repo / "src" / "a.py").write_text("A\n")
    (repo / "src" / "sub" / "b.py").write_text("B\n")
    (repo / "src" / "node_modules").mkdir()
    (repo / "src" / "node_modules" / "x.js").write_text("X\n")
    os.symlink("/etc/passwd", repo / "src" / "link.py")

    files = _read_allowed(["src"], str(repo))
    assert sorted(files) == ["src/a.py", "src/sub/b.py"]


def test_a_directory_scope_with_nothing_eligible_fails_explicitly(tmp_path):
    from weaver.agent import _read_allowed

    repo = tmp_path / "repo"
    (repo / "empty").mkdir(parents=True)
    with pytest.raises(ApplyError) as exc:
        _read_allowed(["empty"], str(repo))
    assert exc.value.code == "PROPOSAL_NO_ELIGIBLE_FILES"


# ── F5/F6: policy defaults ──────────────────────────────────────────────────

def test_the_authorized_scope_is_validated_where_it_is_declared():
    for bad in ("../x", "/etc", "src/../../x", ""):
        with pytest.raises(PassSpecError):
            PassSpec("p", "o", "0" * 40, [bad]).validate_structure()


def test_the_allowlist_predicate_refuses_traversal():
    assert path_in_allowlist("src/../../x", ["src"]) is False
    assert path_in_allowlist("src/app.py", ["src"]) is True


def test_publishing_is_not_the_default():
    assert PassSpec("p", "o", "0" * 40, ["x"]).push_allowed is False


def test_the_push_operation_itself_refuses_without_capability(tmp_path, monkeypatch):
    """Pre-repair: only one caller checked the capability; the push did not."""
    from weaver.session_kernel import finalize_session

    # Explicitly off (the module's autouse fixture enables it for the others).
    monkeypatch.setenv("ARKADIA_GITHUB_PUBLICATION_ENABLED", "0")
    repo = tmp_path / "repo"
    repo.mkdir()
    for cmd in (["git", "init", "-q"], ["git", "config", "user.email", "t@t"],
                ["git", "config", "user.name", "t"]):
        subprocess.run(cmd, cwd=repo, check=True)
    (repo / "f.txt").write_text("x\n")
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=repo, check=True)

    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    spec = PassSpec("p", "o", head, ["f.txt"],
                    push_allowed=True, publication_required=True)
    result = finalize_session(spec, ["f.txt"], repo_root=str(repo))
    assert result.publication_status == "refused"
    assert "not configured to publish" in result.message


# ── D12.1: identity provenance and the push primitive ───────────────────────

def test_a_reviewer_identity_cannot_be_assembled_from_strings():
    """A source *label* is not evidence; the identity must be minted for a decision."""
    from weaver.authorization_service import ReviewerIdentity

    for source in (ReviewerIdentity.GOVERN, ReviewerIdentity.AUTHENTICATED):
        with pytest.raises(ValueError):
            ReviewerIdentity(subject="someone", source=source)
        with pytest.raises(ValueError):
            ReviewerIdentity(subject="someone", source=source, request_id="apr-1",
                             token="0" * 64)

    minted = ReviewerIdentity.from_authenticated_request("someone", "apr-1", govern=True)
    assert minted.is_human_review is True
    # The token is bound to the decision and to the principal.
    with pytest.raises(ValueError):
        ReviewerIdentity(subject="someone", source=ReviewerIdentity.GOVERN,
                         request_id="apr-2", token=minted.token)
    with pytest.raises(ValueError):
        ReviewerIdentity(subject="another", source=ReviewerIdentity.GOVERN,
                         request_id="apr-1", token=minted.token)


def test_the_authority_event_origin_is_derived_from_the_identity(governed):
    """`origin="human"` must follow from an identity, never from a caller's claim."""
    from weaver import authorization_service as service
    from solspire.conversation_execution import build_request

    def origin_for(**kwargs):
        rec = build_request(subject="sub", project_ref=governed["project"].id,
                            repository="owner/name", session_ref="s", instruction="x",
                            allowed_paths=["session.py"], publication_required=False,
                            store=governed["store"])
        artifact = bind_patch(_patch("TOKEN = 'x'\n", governed["head"]))
        service.approve(rec["request_id"], decider="sub",
                        store=governed["store"], artifact=artifact, **kwargs)
        row = governed["store"].approval_request_row(rec["request_id"])
        import weaver.enterprise_orchestration as orch

        with orch._db() as c:
            origin = c.execute(
                "SELECT origin FROM ew_authority_events ORDER BY rowid DESC LIMIT 1"
            ).fetchone()[0]
        return dict(row)["review_source"], origin

    assert origin_for(review_source="test_seam") == ("test_seam", "seam")
    assert origin_for() == ("caller_asserted", "caller_asserted")


def test_a_mismatched_reviewer_identity_is_refused(governed):
    from weaver import authorization_service as service
    from solspire.conversation_execution import build_request

    rec = build_request(subject="sub", project_ref=governed["project"].id,
                        repository="owner/name", session_ref="s", instruction="x",
                        allowed_paths=["session.py"], publication_required=False,
                        store=governed["store"])
    identity = service.ReviewerIdentity.from_authenticated_request(
        "somebody-else", rec["request_id"], govern=True)
    with pytest.raises(service.ApprovalError) as exc:
        service.approve(rec["request_id"], decider="sub", store=governed["store"],
                        artifact=bind_patch(_patch("TOKEN = 'x'\n", governed["head"])),
                        reviewer=identity)
    assert exc.value.code == "REVIEWER_SUBJECT_MISMATCH"


def test_the_push_primitive_itself_refuses_without_capability(tmp_path, monkeypatch):
    """A direct caller of `git push` cannot bypass the capability."""
    from weaver import git_ops
    from weaver.publication import PublicationRefused

    # Explicitly off (the module's autouse fixture enables it for the others).
    monkeypatch.setenv("ARKADIA_GITHUB_PUBLICATION_ENABLED", "0")
    repo = tmp_path / "repo"
    repo.mkdir()
    for cmd in (["git", "init", "-q"], ["git", "config", "user.email", "t@t"],
                ["git", "config", "user.name", "t"]):
        subprocess.run(cmd, cwd=repo, check=True)
    (repo / "f.txt").write_text("x\n")
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=repo, check=True)
    (repo / "f.txt").write_text("changed\n")  # something staged to commit
    monkeypatch.setenv("REPO_ROOT", str(repo))

    with pytest.raises(PublicationRefused):
        git_ops.commit_and_push("d12", paths=["f.txt"], push=True)

    # Polarity: with the capability on the gate lets it through and the push is
    # attempted for real — there is no remote, so it fails *after* the gate rather
    # than raising PublicationRefused.
    (repo / "f.txt").write_text("changed-again\n")
    monkeypatch.setenv("ARKADIA_GITHUB_PUBLICATION_ENABLED", "1")
    assert git_ops.commit_and_push("d12b", paths=["f.txt"], push=True) is False


def test_a_seam_origin_that_does_not_declare_the_seam_is_refused(governed):
    """The seam allowance is narrow: origin 'seam' alone is not enough.

    Only an event whose authentication context says `labelled_seam` — which only a
    test identity writes — may execute. Flipping that one field back must refuse,
    and restoring it must pass, so the allowance is proven from both sides.
    """
    import weaver.enterprise_orchestration as orch
    from weaver import authorization_service as service
    from weaver import execution_authorization as ea
    from weaver.pass_spec import PassSpec
    from solspire.conversation_execution import build_request

    rec = build_request(subject="sub", project_ref=governed["project"].id,
                        repository="owner/name", session_ref="s", instruction="x",
                        allowed_paths=["session.py"], publication_required=False,
                        store=governed["store"])
    service.approve(rec["request_id"], decider="sub", store=governed["store"],
                    artifact=bind_patch(_patch("TOKEN = 'x'\n", governed["head"])),
                    review_source="test_seam")
    row = governed["store"].approval_request_row(rec["request_id"])
    import json as _json

    spec = PassSpec.from_dict(_json.loads(dict(row)["spec"]))
    spec.authorization_ref = dict(row)["authorization_id"]
    spec.subject_ref = spec.subject_ref or "sub"

    def context(value: str) -> None:
        conn = orch._db()
        try:
            conn.execute(
                "UPDATE ew_authority_events SET authentication_context=? WHERE origin='seam'",
                (value,),
            )
            conn.commit()
        finally:
            conn.close()

    context("authenticated_subject")
    with pytest.raises(ea.ExecutionAuthorizationError) as exc:
        ea.validate_execution_authorization(
            spec, store=governed["store"], repo_root=str(governed["work"]),
        )
    assert exc.value.code == "AUTHORIZATION_NOT_HUMAN_ORIGIN"

    # Polarity: with the seam declared, the same authorization resolves.
    context("labelled_seam")
    ea.validate_execution_authorization(
        spec, store=governed["store"], repo_root=str(governed["work"]),
    )
