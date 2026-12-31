"""The universal Organisation entity for ``/api/platform/v1``.

Directive section D.1 names ``Organisation`` first in its universal entity list,
and until now it had no entity of its own: an organisation was a *workspace* of
class ``ORGANISATION`` (CONTRACT-02 section 5.2), so it published a ``WORKSPACE``
envelope and discriminated itself with ``workspace_type``. A consumer that wanted
"the organisations I belong to" had to read ``/me/workspaces`` and filter on a
discriminator, and ``ORGANISATION`` sat in ``unbound_universal_types()``.

This module promotes it to a first-class entity **without a second store**. The
organisation *is* the workspace row; this is a projection over the payload
``OrganisationWorkspaceManager`` already returns, so there is exactly one source
of truth for an organisation's identity, name, lifecycle and revision. The
projection refuses a payload that is not an organisation workspace rather than
relabelling one, so a personal workspace can never be published as an
organisation.

Two properties are deliberate and are asserted in
``tests/test_platform_organisation_entity.py``:

* **``workspace_id`` is the organisation's own id.** An organisation is its own
  tenancy scope, so the envelope's ``workspace_id`` equals its ``id`` - the same
  shape a ``WORKSPACE`` entity has. A consumer therefore never has to special
  case which entity it holds to find the tenant.
* **The membership is the caller's, not the organisation's.** ``membership``
  describes the reading subject's role and status in this organisation. It is
  not a member roster, and its presence here does not grant anything: authority
  is still resolved server-side on every operation.

The entity grants no authority. A conformant organisation entity is not an
accepted organisation, and this module does not ratify CONTRACT-02.
"""
from __future__ import annotations

from typing import Any, Mapping

from solspire.platform_entity_envelope import attach

#: The workspace class an organisation is stored as. Kept as a named constant so
#: the projection and its guard cannot drift from the discriminator the workspace
#: manager emits.
ORGANISATION_CLASS = "ORGANISATION"

#: The envelope type this module binds in ``BOUND_TYPES``.
ORGANISATION_ENTITY_TYPE = "ORGANISATION"


class NotAnOrganisation(Exception):
    """A payload that is not an organisation workspace was offered for projection."""


def organisation_from_workspace(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Project one organisation-workspace payload into the Organisation entity.

    ``payload`` is what ``OrganisationWorkspace.to_dict()`` produces, optionally
    with the caller's ``membership`` attached by ``list_for_subject`` or
    ``get_for_subject``. Every key is read from it; nothing is re-fetched, so the
    entity cannot disagree with the workspace surface about the same row.
    """
    workspace_type = payload.get("workspace_type")
    if workspace_type != ORGANISATION_CLASS:
        raise NotAnOrganisation(
            f"workspace_type {workspace_type!r} is not {ORGANISATION_CLASS!r}"
        )

    organisation_id = payload.get("id")
    if not organisation_id:
        raise NotAnOrganisation("organisation payload carries no id")

    lifecycle = payload.get("lifecycle")
    membership = payload.get("membership") or {}

    return attach(
        {
            "id": organisation_id,
            "organisation_id": organisation_id,
            # An organisation is its own tenancy scope.
            "workspace_id": organisation_id,
            "display_name": payload.get("display_name"),
            "lifecycle": lifecycle,
            "created_by": payload.get("created_by"),
            "created_at": payload.get("created_at"),
            "updated_at": payload.get("updated_at"),
            "version": payload.get("version"),
            "membership": {
                "role": membership.get("role"),
                "status": membership.get("status"),
            },
            "entity_type": ORGANISATION_ENTITY_TYPE,
        },
        ORGANISATION_ENTITY_TYPE,
        entity_id=organisation_id,
        workspace_id=organisation_id,
        lifecycle=lifecycle,
        revision=payload.get("version"),
        created_by=payload.get("created_by"),
        source="PLATFORM",
    )


__all__ = [
    "NotAnOrganisation",
    "ORGANISATION_CLASS",
    "ORGANISATION_ENTITY_TYPE",
    "organisation_from_workspace",
]
