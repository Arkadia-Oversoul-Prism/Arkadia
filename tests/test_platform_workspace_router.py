from __future__ import annotations

import asyncio

import pytest
from fastapi import HTTPException

from solspire.platform_workspace_router import _raise, router
from solspire.organisation_workspace_manager import WorkspaceForbidden, WorkspaceNotFound


def test_hidden_workspace_and_missing_membership_map_to_404():
    with pytest.raises(HTTPException) as exc:
        _raise(WorkspaceNotFound("Organisation workspace not found"))
    assert exc.value.status_code == 404


def test_active_member_without_required_role_maps_to_403():
    with pytest.raises(HTTPException) as exc:
        _raise(WorkspaceForbidden("Workspace administrator permission required"))
    assert exc.value.status_code == 403


def test_platform_schema_initialization_is_owned_by_platform_router(monkeypatch):
    import solspire.platform_workspace_router as platform_router

    calls = []

    class FakeManager:
        def ensure_schema(self):
            calls.append("workspaces-ready")

    class FakeRegistry:
        def ensure_schema(self):
            calls.append("installations-ready")

    class FakeProjects:
        def ensure_schema(self):
            calls.append("projects-ready")

    monkeypatch.setattr(
        platform_router, "get_organisation_workspace_manager", lambda: FakeManager()
    )
    monkeypatch.setattr(platform_router, "get_product_registry", lambda: FakeRegistry())
    monkeypatch.setattr(platform_router, "get_project_manager", lambda: FakeProjects())

    async def exercise_lifespan():
        async with router.lifespan_context(None):
            assert calls == ["workspaces-ready", "installations-ready", "projects-ready"]

    asyncio.run(exercise_lifespan())
    assert calls == ["workspaces-ready", "installations-ready", "projects-ready"]
