"""D4-1 — the forge publication cannot bypass project authorization.

The forge writes with the **deployment token**, so the token must not be able to
authorize anything. These tests pin each binding the resolver enforces, and each
one is paired with a control showing the *same* call succeeds when the binding is
present — a resolver that always refuses would pass the negative cases alone.
"""

from __future__ import annotations

import os
import tempfile
import uuid

import pytest
from types import SimpleNamespace

from api.forge_governance import (
    ForgePublicationError,
    forge_path,
    record_publication,
    resolve_forge_authorization,
)


@pytest.fixture()
def store(monkeypatch, tmp_path):
    monkeypatch.setenv("SOLSPIRE_PROJECTS_DB", str(tmp_path / "orch.db"))
    import weaver.enterprise_orchestration as orch

    monkeypatch.setattr(orch, "_DB_PATH", str(tmp_path / "orch.db"), raising=False)
    return orch.EnterpriseOrchestrationStore()


@pytest.fixture()
def approved(store, tmp_path, monkeypatch):
    """A real D3 authorization, minted the way the product mints one."""
    from weaver.authorization_service import approve, request_approval

    import solspire.project_manager as pm

    project = pm.get_project_manager().create(name="Forge project", owner_uid="sub-forge")
    project_id = project.id

    path = "forge/auralis.png"
    monkeypatch.setattr(
        "weaver.authorization_service._require_declared_repository", lambda *a, **k: None
    )
    record = request_approval(
        subject="sub-forge",
        project_ref=project_id,
        repository="acme/widgets",
        session_ref=f"forge:{uuid.uuid4().hex[:8]}",
        objective="publish one forge image",
        allowed_paths=[path],
        publication_required=True,
        requires_checkout=False,
        binding_ref="branch:main",
        store=store,
    )
    # D12: a publication approval binds the exact artifact being published.
    import hashlib

    image = b"\x89PNG\r\n\x1a\n-forge-fixture"
    digest = hashlib.sha256(image).hexdigest()
    artifact = {
        "digest": digest,
        "files": [{"path": path, "content_hash": digest}],
    }
    decided = approve(
        record["request_id"], decider="flame", store=store, artifact=artifact
    )
    assert decided.authorization_id
    return {"project_id": project_id, "path": path, "record": record, "decided": decided}


def test_a_publication_without_an_approval_is_refused(store):
    with pytest.raises(ForgePublicationError) as exc:
        resolve_forge_authorization(
            subject="sub-forge", project_ref="p", approval_request_id="req-missing",
            filename="a.png", repository="acme/widgets", store=store,
        )
    assert "APPROVAL" in str(exc.value).upper()


def test_the_authorization_resolves_when_every_binding_matches(store, approved):
    """The positive control: the same call succeeds with a real authorization."""
    resolved = resolve_forge_authorization(
        subject="sub-forge", project_ref=approved["project_id"],
        approval_request_id=approved["record"]["request_id"], filename="auralis.png",
        repository="acme/widgets", store=store,
    )
    assert resolved["path"] == approved["path"]
    assert resolved["authorization_id"]


def test_an_unauthenticated_principal_cannot_publish(store, approved):
    with pytest.raises(ForgePublicationError) as exc:
        resolve_forge_authorization(
            subject="", project_ref=approved["project_id"],
            approval_request_id=approved["record"]["request_id"], filename="auralis.png",
            repository="acme/widgets", store=store,
        )
    assert "subject-scoped" in str(exc.value)


def test_another_subjects_authorization_is_refused(store, approved):
    with pytest.raises(ForgePublicationError) as exc:
        resolve_forge_authorization(
            subject="sub-other", project_ref=approved["project_id"],
            approval_request_id=approved["record"]["request_id"], filename="auralis.png",
            repository="acme/widgets", store=store,
        )
    # The lookup is subject-scoped, so a foreign subject cannot even read the row.
    assert "not found" in str(exc.value).lower()


def test_a_different_project_is_refused(store, approved):
    with pytest.raises(ForgePublicationError) as exc:
        resolve_forge_authorization(
            subject="sub-forge", project_ref="some-other-project",
            approval_request_id=approved["record"]["request_id"], filename="auralis.png",
            repository="acme/widgets", store=store,
        )
    assert "PROJECT_MISMATCH" in str(exc.value)


def test_a_different_repository_is_refused(store, approved):
    with pytest.raises(ForgePublicationError) as exc:
        resolve_forge_authorization(
            subject="sub-forge", project_ref=approved["project_id"],
            approval_request_id=approved["record"]["request_id"], filename="auralis.png",
            repository="someone/else", store=store,
        )
    assert "REPOSITORY_MISMATCH" in str(exc.value)


def test_a_file_outside_the_authorized_path_is_refused(store, approved):
    with pytest.raises(ForgePublicationError) as exc:
        resolve_forge_authorization(
            subject="sub-forge", project_ref=approved["project_id"],
            approval_request_id=approved["record"]["request_id"], filename="other.png",
            repository="acme/widgets", store=store,
        )
    assert "PATH_NOT_GRANTED" in str(exc.value)


def test_an_operation_outside_the_scope_is_refused(store, approved, monkeypatch):
    """A grant that does not include the publication operation cannot publish."""
    import api.forge_governance as fg

    narrowed = SimpleNamespace(
        id=approved["decided"].authorization_id,
        subject="sub-forge",
        scope={
            "project_ref": approved["project_id"],
            "repository": "acme/widgets",
            "operations": ["patch"],
            "allowed_paths": [approved["path"]],
        },
    )
    monkeypatch.setattr(
        "weaver.authorization_service.get_request",
        lambda request_id, *, subject=None, store=None: {
            "request_id": approved["record"]["request_id"],
            "state": "APPROVED",
            "subject": "sub-forge",
            "project_ref": approved["project_id"],
            "repository": "acme/widgets",
            "operations": ["patch"],
            "spec": {"allowed_paths": [approved["path"]]},
            "authorization_id": approved["decided"].authorization_id,
        },
    )
    monkeypatch.setattr(store, "authorization", lambda **kw: narrowed)
    with pytest.raises(ForgePublicationError) as exc:
        fg.resolve_forge_authorization(
            subject="sub-forge", project_ref=approved["project_id"],
            approval_request_id=approved["record"]["request_id"],
            filename="auralis.png", repository="acme/widgets", store=store,
        )
    assert "OPERATION_NOT_GRANTED" in str(exc.value)


@pytest.mark.parametrize("name", ["", "../escape.png", "a/b.png", ".."])
def test_a_publication_names_one_file_not_a_path(name):
    with pytest.raises(ForgePublicationError):
        forge_path(name)


def test_the_mutation_is_recorded_as_evidence(store, approved):
    resolved = resolve_forge_authorization(
        subject="sub-forge", project_ref=approved["project_id"],
        approval_request_id=approved["record"]["request_id"], filename="auralis.png",
        repository="acme/widgets", store=store,
    )
    evidence_id = record_publication(
        subject="sub-forge", authorization_id=resolved["authorization_id"],
        path=resolved["path"], url="https://example.invalid/forge/auralis.png",
        repository="acme/widgets", store=store,
    )
    assert evidence_id.startswith("ev")


def test_the_route_does_not_push_without_an_authorization():
    """The handler must resolve the publication before generating or pushing."""
    source = (
        __import__("pathlib").Path(__file__).resolve().parent.parent
        / "api" / "main.py"
    ).read_text(encoding="utf-8")
    forge = source[source.index('@app.post("/api/forge")') :]
    forge = forge[: forge.index("\n@app.")]
    assert "resolve_forge_authorization" in forge
    assert forge.index("resolve_forge_authorization") < forge.index("_push_image_to_github")
