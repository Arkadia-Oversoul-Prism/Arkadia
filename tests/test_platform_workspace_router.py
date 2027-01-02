from __future__ import annotations

import asyncio
import inspect

import pytest
from fastapi import HTTPException

from solspire.platform_workspace_router import _raise, router
from solspire.organisation_workspace_manager import WorkspaceForbidden, WorkspaceNotFound


def _declares_body(route) -> bool:
    """Whether the endpoint asks FastAPI for a request body by name."""
    try:
        return "body" in inspect.signature(route.endpoint).parameters
    except (TypeError, ValueError):
        return False


def _degraded_bodies(routes) -> list[str]:
    """Routes that declare a ``body`` parameter FastAPI bound as something else.

    An annotation that cannot be resolved at router build time is not an error:
    FastAPI falls back to a query parameter named ``body``, so the route publishes,
    the module compiles, and every call fails ``422`` for a field the caller did
    send. Nothing else in the suite sees this -- ``compile()`` passes and the
    annotation is a string, so the global-reference guard does not either.
    """
    degraded = []
    for route in routes:
        if not _declares_body(route):
            continue
        dependant = getattr(route, "dependant", None)
        if dependant is None:
            continue
        if not any(param.name == "body" for param in dependant.body_params):
            degraded.append(f"{sorted(route.methods)} {route.path}")
    return degraded


def test_every_declared_request_body_is_bound_as_a_body():
    """The EVENT route shipped without this: its body silently became a query field."""
    assert _degraded_bodies(router.routes) == []


def test_the_body_binding_detector_flags_an_unresolvable_annotation():
    """Negative control: the pre-repair shape must be reported, not tolerated."""
    namespace: dict = {}
    exec(
        compile(
            "from __future__ import annotations\n"
            "from fastapi import APIRouter\n"
            "router = APIRouter()\n"
            "@router.post('/t')\n"
            "def handler(body: UndefinedModel):\n"
            "    return {}\n",
            "<control>",
            "exec",
        ),
        namespace,
    )
    synthetic = namespace["router"]
    assert _degraded_bodies(synthetic.routes) == ["['POST'] /t"]
    assert _degraded_bodies(router.routes) == []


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
