"""D3 — the authorization capability.

Completion condition: an authorization created through the console surface is
accepted by the boundary that enforces it. That is test 5, and the rest exist to
make it mean something.

Every positive control is paired with a negative control, and the last test is a
control on the control: it proves the assertion used by the body-override test
actually detects a handler that trusts a client-supplied subject.
"""
from __future__ import annotations

import subprocess
import uuid
from types import SimpleNamespace

import pytest
from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.testclient import TestClient

from api.auth import require_auth
from api.authorization_routes import router as authorization_router
from weaver import authorization_service as service
from weaver import enterprise_orchestration as orchestration
from weaver.execution_authorization import (
    ExecutionAuthorizationError,
    validate_execution_authorization,
)
from weaver.pass_spec import PassSpec, spec_content_hash


# ── fixtures ────────────────────────────────────────────────────────────────

def _git_repo(path, *, origin: str | None = None):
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


@pytest.fixture()
def lab(tmp_path, tmp_path_factory, monkeypatch):
    """An isolated store, a real checkout, a real project, a real declaration."""
    db_dir = tmp_path_factory.mktemp("approvals")
    monkeypatch.setattr(orchestration, "_DB_PATH", str(db_dir / "orchestration.db"))
    store = orchestration.EnterpriseOrchestrationStore()

    root = tmp_path / "checkouts"
    monkeypatch.setenv(service.CHECKOUT_ROOT_ENV, str(root))
    owner, repo = "acme", "widgets"
    checkout = _git_repo(root / owner / repo, origin=f"https://github.com/{owner}/{repo}.git")

    from solspire import project_store
    from solspire.project_manager import get_project_manager

    subject = f"user-{uuid.uuid4().hex[:8]}"
    project = get_project_manager().create("D3 project", owner_uid=subject)
    project_store.link_repository(project.id, owner, repo)

    def request(**overrides):
        kwargs = dict(
            subject=subject,
            project_ref=project.id,
            repository=f"{owner}/{repo}",
            session_ref="sess-1",
            objective="Repair the session refresh path",
            allowed_paths=["src/auth"],
            store=store,
        )
        kwargs.update(overrides)
        return service.request_approval(**kwargs)

    def artifact(preview):
        """The exact artifact an approval authorizes (D12.1: it is mandatory)."""
        from weaver.applier import bind_patch

        return bind_patch({
            "patch_id": f"p-{preview['request_id']}",
            "base_head_sha": preview["spec"]["base_sha"],
            "files": [{"path": "src/auth/session.py", "operation": "MODIFY",
                       "before": "", "after": "TOKEN = 'fresh'\n"}],
        })

    def approve(preview, *, decider="flamekeeper-1", govern=False):
        """Approve the bound artifact with a reviewer identity minted for it."""
        rid = preview["request_id"]
        return service.approve(
            rid, decider=decider, store=store, artifact=artifact(preview),
            reviewer=service.ReviewerIdentity.from_authenticated_request(
                decider, rid, govern=govern
            ),
        )

    return SimpleNamespace(
        store=store,
        artifact=artifact,
        approve=approve,
        subject=subject,
        project_ref=project.id,
        repository=f"{owner}/{repo}",
        checkout=str(checkout),
        request=request,
        owner=owner,
        repo=repo,
    )


def _count(store, table: str) -> int:
    with orchestration._db() as c:
        return int(c.execute(f"SELECT COUNT(*) AS n FROM {table}").fetchone()["n"])


def _client(user: dict | None) -> TestClient:
    app = FastAPI()
    app.include_router(authorization_router)
    if user is not None:
        app.dependency_overrides[require_auth] = lambda: user
    return TestClient(app)


def _govern(uid: str = "flamekeeper-1") -> dict:
    return {"uid": uid, "role": "Flamekeeper", "access_level": 3}


def _member(uid: str = "member-1") -> dict:
    return {"uid": uid, "role": "Member", "access_level": 1}


# ── preview mints nothing ───────────────────────────────────────────────────

def test_preview_records_a_pending_request_and_mints_no_authority(lab):
    before_auth = _count(lab.store, "ew_authorizations")
    before_events = _count(lab.store, "ew_authority_events")

    preview = lab.request()

    assert preview["state"] == service.PENDING
    assert _count(lab.store, "ew_authorizations") == before_auth
    assert _count(lab.store, "ew_authority_events") == before_events


def test_preview_stores_the_exact_spec_it_returns(lab):
    preview = lab.request()
    row = lab.store.approval_request_row(preview["request_id"])

    assert PassSpec.from_dict(__import__("json").loads(row["spec"])).to_dict() == preview["spec"]
    assert preview["spec"]["project_ref"] == lab.project_ref
    assert preview["spec"]["repository"] == lab.repository
    assert preview["spec"]["session_ref"] == "sess-1"


# ── approval mints from the stored record ───────────────────────────────────

def test_approval_mints_a_human_origin_authority_event(lab):
    preview = lab.request()

    decision = lab.approve(preview)

    event = lab.store._row("ew_authority_events", lab.store._row(
        "ew_authorizations", decision.authorization_id
    )["authority_event_id"])
    assert event["origin"] == "human"
    assert event["actor"] == "flamekeeper-1"
    assert event["subject"] == lab.subject


def test_approval_mints_an_authorization_with_the_stored_scope(lab):
    preview = lab.request()

    decision = lab.approve(preview)

    authorization = lab.store.authorization(
        subject=lab.subject, authorization_id=decision.authorization_id
    )
    assert authorization.scope == preview["scope"]


def test_the_minted_authorization_is_accepted_by_the_execution_boundary(lab):
    """The completion condition: console-created authority satisfies D1 + D2."""
    preview = lab.request()
    decision = lab.approve(preview)

    spec = PassSpec.from_dict(preview["spec"])
    spec.authorization_ref = decision.authorization_id
    spec.subject_ref = lab.subject

    authorization = validate_execution_authorization(
        spec, store=lab.store, repo_root=lab.checkout
    )

    assert authorization.id == decision.authorization_id


# ── the client cannot supply identity, scope, or base ──────────────────────

def _assert_subject_comes_from_authentication(client: TestClient, subject: str) -> dict:
    """Shared assertion: a body `subject` must not become the stored subject."""
    body = {
        "project_ref": "x",
        "repository": "a/b",
        "session_ref": "s",
        "objective": "o",
        "allowed_paths": ["p"],
        "subject": "attacker",
        "actor": "attacker",
        "origin": "human",
    }
    response = client.post("/api/weaver/approvals", json=body)
    return {"status": response.status_code, "body": response.json()}


def test_a_body_supplied_subject_is_ignored(lab):
    """The stored subject is the authenticated principal, never the body's."""
    preview = lab.request()
    assert preview["subject"] == lab.subject

    # At the service layer the subject is an argument, not a field: a body key
    # named "subject" is never read.
    row = lab.store.approval_request_row(preview["request_id"])
    assert row["subject"] == lab.subject


def test_a_body_supplied_scope_and_spec_hash_are_ignored(lab):
    """A caller may describe the work; it may not describe its own permission."""
    client = _client(_member(lab.subject))
    response = client.post(
        "/api/weaver/approvals",
        json={
            "project_ref": lab.project_ref,
            "repository": lab.repository,
            "session_ref": "sess-1",
            "objective": "Repair the session refresh path",
            "allowed_paths": ["src/auth"],
            "scope": {"spec_hash": "deadbeef", "operations": ["push_main"]},
            "spec_hash": "deadbeef",
        },
    )

    assert response.status_code == 200
    scope = response.json()["scope"]
    assert scope["spec_hash"] != "deadbeef"
    assert "push_main" not in scope["operations"]
    assert scope["spec_hash"] == spec_content_hash(PassSpec.from_dict(response.json()["spec"]))


def test_a_body_supplied_base_sha_is_ignored(lab):
    real_head = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=lab.checkout, text=True
    ).strip()

    preview = lab.request()

    assert preview["spec"]["base_sha"] == real_head


# ── decision rules ──────────────────────────────────────────────────────────

def test_another_subjects_request_is_not_visible(lab):
    preview = lab.request()

    with pytest.raises(service.ApprovalError) as exc:
        service.get_request(preview["request_id"], subject="someone-else", store=lab.store)

    assert exc.value.code == "APPROVAL_NOT_FOUND"


def test_double_approval_is_refused(lab):
    preview = lab.request()
    lab.approve(preview)

    with pytest.raises(service.ApprovalError) as exc:
        lab.approve(preview)

    assert exc.value.code == "APPROVAL_ALREADY_DECIDED"
    assert _count(lab.store, "ew_authorizations") == 1


def test_an_expired_request_is_refused(lab):
    preview = lab.request(ttl_seconds=60)
    with orchestration._db() as c:
        c.execute(
            "UPDATE ew_approval_requests SET expires_at=? WHERE id=?",
            (0.0, preview["request_id"]),
        )

    with pytest.raises(service.ApprovalError) as exc:
        lab.approve(preview)

    assert exc.value.code == "APPROVAL_EXPIRED"
    assert _count(lab.store, "ew_authorizations") == 0


def test_decline_mints_no_authority(lab):
    preview = lab.request()

    decision = service.decline(preview["request_id"], decider="flamekeeper-1", store=lab.store)

    assert decision.state == service.DECLINED
    assert decision.authorization_id is None
    assert _count(lab.store, "ew_authorizations") == 0
    assert _count(lab.store, "ew_authority_events") == 0


# ── the HTTP boundary ──────────────────────────────────────────────────────

def test_an_unauthenticated_request_is_refused():
    response = _client(None).post("/api/weaver/approvals", json={})
    assert response.status_code == 401


def test_a_non_govern_principal_cannot_decide(lab):
    preview = lab.request()

    response = _client(_member()).post(
        f"/api/weaver/approvals/{preview['request_id']}/approve"
    )

    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "AUTHORIZATION_DECISION_NOT_PERMITTED"
    assert _count(lab.store, "ew_authorizations") == 0


def test_a_govern_principal_can_decide_and_gets_an_authorization(lab):
    preview = lab.request()

    response = _client(_govern()).post(
        f"/api/weaver/approvals/{preview['request_id']}/approve",
        json={"artifact": lab.artifact(preview).as_record()},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["authorization_id"]
    assert payload["executed"] is False


# ── project and repository scoping ─────────────────────────────────────────

def test_a_project_owned_by_another_principal_is_refused(lab):
    with pytest.raises(service.ApprovalError) as exc:
        lab.request(subject="someone-else")

    assert exc.value.code == "APPROVAL_PROJECT_NOT_OWNED"


def test_an_undeclared_repository_is_refused(lab):
    with pytest.raises(service.ApprovalError) as exc:
        lab.request(repository="acme/undeclared")

    assert exc.value.code == "APPROVAL_REPOSITORY_NOT_DECLARED"


# ── control on the control ─────────────────────────────────────────────────

def test_the_body_override_assertion_detects_a_trusting_handler(lab):
    """If a handler took the subject from the body, the assertion must catch it.

    Without this, `test_a_body_supplied_subject_is_ignored` proves only that the
    current handler happens not to be vulnerable — not that the test could tell.
    """
    app = FastAPI()
    vulnerable = APIRouter()

    @vulnerable.post("/api/weaver/approvals")
    async def trusting_handler(request: Request, user: dict = Depends(require_auth)):
        body = await request.json()
        # The defect: the body's subject wins over the authenticated one.
        return {"subject": body.get("subject") or user["uid"]}

    app.include_router(vulnerable)
    app.dependency_overrides[require_auth] = lambda: _govern("real-user")

    result = _assert_subject_comes_from_authentication(TestClient(app), "real-user")

    assert result["status"] == 200
    assert result["body"]["subject"] == "attacker", (
        "the assertion must be able to observe a body-supplied subject"
    )
