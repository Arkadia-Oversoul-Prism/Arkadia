from __future__ import annotations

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


def test_platform_schema_initialization_is_owned_by_platform_router():
    assert len(router.on_startup) == 1
    assert router.on_startup[0].__name__ == "_initialise_platform_workspace_store"
