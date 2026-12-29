"""Operation registry: the names a mutation boundary may require.

A boundary is covered only when its operation is declared here, it calls the
gate, the gate enforces it, and a test proves both acceptance and refusal.
`delegation_required` marks operations that must additionally reference a human
authorization record in the existing `ew_authorizations` spine.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Operation:
    name: str
    resource_type: str
    description: str
    delegation_required: bool = False


OPERATIONS: dict[str, Operation] = {
    "provider_key.write": Operation(
        name="provider_key.write",
        resource_type="provider_key",
        description="Create or replace a model-provider API key.",
    ),
    "provider_key.delete": Operation(
        name="provider_key.delete",
        resource_type="provider_key",
        description="Remove a model-provider API key.",
    ),
    "provider_key.quota_reset": Operation(
        name="provider_key.quota_reset",
        resource_type="provider_key",
        description="Reset a provider key's quota counters.",
    ),
    "tts_key.write": Operation(
        name="tts_key.write",
        resource_type="tts_key",
        description="Create, activate or remove a TTS provider key.",
    ),
    "knowledge.note.create": Operation(
        name="knowledge.note.create",
        resource_type="note",
        description="Create a knowledge note.",
    ),
    "engineering.patch": Operation(
        name="engineering.patch",
        resource_type="repository",
        description="Produce a patch in a governed engineering session.",
        delegation_required=True,
    ),
    "engineering.commit": Operation(
        name="engineering.commit",
        resource_type="repository",
        description="Commit in a governed engineering session.",
        delegation_required=True,
    ),
    "engineering.push": Operation(
        name="engineering.push",
        resource_type="repository",
        description="Push a branch in a governed engineering session.",
        delegation_required=True,
    ),
    "github.pull_request.create": Operation(
        name="github.pull_request.create",
        resource_type="repository",
        description="Open a pull request.",
        delegation_required=True,
    ),
    "deploy.production": Operation(
        name="deploy.production",
        resource_type="environment",
        description="Deploy to the production environment.",
        delegation_required=True,
    ),
}


def get(name: str) -> Operation | None:
    return OPERATIONS.get(name)
