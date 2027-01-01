"""The universal entity envelope for ``/api/platform/v1``.

Directive section D.1 names ten universal entities and requires *universal entity
contracts*. Before this module every platform entity published its own shape and
nothing bound them together:

    entity              type discriminator     state field    actor exposed
    workspace           ``workspace_type``     ``lifecycle``  ``created_by``
    membership          none                   ``status``     ``created_by``
    installation        none                   ``state``      none (withheld)
    project             ``entity_type``        ``lifecycle``  ``created_by``
    task                ``entity_type``        ``lifecycle``  ``created_by``
    approval            ``entity_type``        ``state``      ``requested_by``

A consumer therefore had to know which entity it held before it could read it,
which is the definition of not having a contract.

The contract is added **additively**. Every entity keeps its published keys byte
for byte, because both product adapters parse them and a renamed key is a broken
adapter, not a contract. One namespaced key - ``entity_envelope`` - carries the
part that must be identical across entities::

    "entity_envelope": {
      "version": "1.0",
      "type": "PROJECT",
      "id": "...",
      "workspace_id": "...",
      "lifecycle": "ACTIVE",
      "revision": 3,
      "revision_tracked": true,
      "provenance": {"created_by": "...", "source": "PRODUCT",
                     "external_ref": "mrc-1234", "visibility": "VISIBLE"}
    }

Three properties are deliberate:

* **The lifecycle vocabulary stays entity-owned.** A project is ``ACTIVE``, an
  installation is ``ENABLED``, a task is ``READY_FOR_REVIEW``. Inventing one
  universal state machine would force products to misname their own states, so
  the envelope constrains the *shape* of the value and nothing else.
* **An untracked revision is stated, not guessed.** An entity with no revision
  counter publishes ``revision: null`` with ``revision_tracked: false``, so a
  consumer knows optimistic concurrency is unavailable instead of being told
  every row is revision 1.
* **Withheld provenance cannot leak.** An entity that deliberately does not
  project its actor (a product installation does not tell ordinary members who
  installed it) publishes ``visibility: "WITHHELD"`` and ``created_by: null``.
  ``violations`` rejects the combination of ``WITHHELD`` and an actor, so the
  withholding is a rule rather than a convention.

The envelope is a view, not a second store: ``attach`` is the only producer and
it copies the payload it is given. Nothing here grants authority, and a
conformant envelope is not an accepted entity.
"""
from __future__ import annotations

import re
from typing import Any, Mapping

#: Bumped only when the envelope's own shape changes. A consumer that does not
#: recognise the version must refuse the entity rather than parse it hopefully.
ENVELOPE_VERSION = "1.0"

#: The single key the envelope is published under. Namespaced so it cannot
#: collide with an entity's own published keys.
ENVELOPE_KEY = "entity_envelope"

#: The directive's ten universal entities, plus the two containers they live in.
#: ``ORGANISATION`` is stored as a *workspace* of class ``ORGANISATION``
#: (CONTRACT-02 section 5.2), so the workspace surface keeps carrying the
#: ``WORKSPACE`` envelope and discriminating itself with ``workspace_type``. The
#: distinct Organisation entity is a projection over that same row
#: (``solspire/platform_organisation_entity.py``) and publishes its own
#: ``ORGANISATION`` envelope, which is why both names are bound.
UNIVERSAL_TYPES: tuple[str, ...] = (
    "ORGANISATION",
    "WORKSPACE",
    "PERSON",
    "PROJECT",
    "TASK",
    "ASSET",
    "RESOURCE",
    "PRODUCTION",
    "APPROVAL",
    "EVENT",
    "DELIVERABLE",
)

#: Platform records that are not universal entities but are carried by the same
#: envelope, so one parser reads every platform payload.
PLATFORM_RECORD_TYPES: tuple[str, ...] = ("MEMBERSHIP", "INSTALLATION")

ENTITY_TYPES: tuple[str, ...] = UNIVERSAL_TYPES + PLATFORM_RECORD_TYPES

#: Universal types a live serializer emits an envelope for today. This is a
#: claim, and ``tests/test_platform_entity_envelope.py`` proves it in both
#: directions: every type named here has a producer that emits a conformant
#: envelope, and every producer that emits one is named here.
#:
#: ``PERSON`` is bound to the identity record ``/people`` serves, not to the
#: ``PERSONAL`` workspace class - a personal workspace is a ``WORKSPACE`` and is
#: already bound as one, and relabelling it would give one row two types.
BOUND_TYPES: tuple[str, ...] = (
    "ORGANISATION", "WORKSPACE", "PERSON", "PROJECT", "TASK", "ASSET",
    "RESOURCE", "PRODUCTION", "APPROVAL", "EVENT", "DELIVERABLE",
)

#: Where an entity's record originated. ``UNKNOWN`` is a first-class value: a
#: record whose origin is not recorded must say so rather than claim the platform.
SOURCES: tuple[str, ...] = ("PLATFORM", "PRODUCT", "UNKNOWN")

#: Whether the actor is projected to the reader.
VISIBILITIES: tuple[str, ...] = ("VISIBLE", "WITHHELD")

ENVELOPE_FIELDS: tuple[str, ...] = (
    "version", "type", "id", "workspace_id", "lifecycle",
    "revision", "revision_tracked", "provenance",
)

PROVENANCE_FIELDS: tuple[str, ...] = (
    "created_by", "source", "external_ref", "visibility",
)

_LIFECYCLE = re.compile(r"^[A-Z][A-Z0-9_]*$")


def unbound_universal_types() -> tuple[str, ...]:
    """Universal entities with no envelope producer yet, in vocabulary order."""
    return tuple(name for name in UNIVERSAL_TYPES if name not in BOUND_TYPES)


def envelope(entity_type: str, *, entity_id: str, workspace_id: str,
             lifecycle: str, revision: int | None,
             created_by: str | None = None, source: str = "PLATFORM",
             external_ref: str | None = None,
             visibility: str = "VISIBLE") -> dict[str, Any]:
    """Build one envelope. ``attach`` is the caller-facing entry point."""
    return {
        "version": ENVELOPE_VERSION,
        "type": entity_type,
        "id": entity_id,
        "workspace_id": workspace_id,
        "lifecycle": lifecycle,
        "revision": revision,
        "revision_tracked": revision is not None,
        "provenance": {
            "created_by": created_by,
            "source": source,
            "external_ref": external_ref,
            "visibility": visibility,
        },
    }


def attach(payload: Mapping[str, Any], entity_type: str, **fields: Any) -> dict[str, Any]:
    """Return ``payload`` plus its envelope, leaving every published key intact.

    A copy, not a mutation: the dataclasses that call this are frozen and their
    ``to_dict`` output is handed straight to a response model.
    """
    return {**payload, ENVELOPE_KEY: envelope(entity_type, **fields)}


def _non_empty_str(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def violations(value: object) -> list[str]:
    """Every way ``value`` fails the envelope contract. Empty means conformant.

    Reasons are returned rather than raised so a caller can report all of them:
    a conformance report that stops at the first defect hides the rest.
    """
    if not isinstance(value, Mapping):
        return [f"envelope is {type(value).__name__}, not a mapping"]
    reasons: list[str] = []
    if set(value) != set(ENVELOPE_FIELDS):
        missing = sorted(set(ENVELOPE_FIELDS) - set(value))
        extra = sorted(set(value) - set(ENVELOPE_FIELDS))
        reasons.append(f"fields differ: missing={missing} extra={extra}")
        # The remaining checks read these keys; report the shape defect only.
        return reasons

    if value["version"] != ENVELOPE_VERSION:
        reasons.append(
            f"version {value['version']!r} is not the supported {ENVELOPE_VERSION!r}"
        )
    if value["type"] not in ENTITY_TYPES:
        reasons.append(f"type {value['type']!r} is not in the entity vocabulary")
    for field in ("id", "workspace_id"):
        if not _non_empty_str(value[field]):
            reasons.append(f"{field} must be a non-empty string")
    if not _non_empty_str(value["lifecycle"]) or not _LIFECYCLE.match(str(value["lifecycle"])):
        reasons.append("lifecycle must be an upper-case token such as ACTIVE")

    revision = value["revision"]
    tracked = value["revision_tracked"]
    if not isinstance(tracked, bool):
        reasons.append("revision_tracked must be a boolean")
    elif tracked:
        if isinstance(revision, bool) or not isinstance(revision, int) or revision < 1:
            reasons.append("a tracked revision must be an integer >= 1")
    elif revision is not None:
        reasons.append("an untracked revision must be null, not a claimed number")

    reasons.extend(_provenance_violations(value["provenance"]))
    return reasons


def _provenance_violations(provenance: object) -> list[str]:
    if not isinstance(provenance, Mapping):
        return [f"provenance is {type(provenance).__name__}, not a mapping"]
    reasons: list[str] = []
    if set(provenance) != set(PROVENANCE_FIELDS):
        missing = sorted(set(PROVENANCE_FIELDS) - set(provenance))
        extra = sorted(set(provenance) - set(PROVENANCE_FIELDS))
        return [f"provenance fields differ: missing={missing} extra={extra}"]

    if provenance["source"] not in SOURCES:
        reasons.append(f"provenance.source {provenance['source']!r} is not a known source")
    visibility = provenance["visibility"]
    if visibility not in VISIBILITIES:
        reasons.append(f"provenance.visibility {visibility!r} is not a known visibility")
    actor = provenance["created_by"]
    if visibility == "VISIBLE":
        if not _non_empty_str(actor):
            reasons.append("a VISIBLE provenance must name the actor that created the entity")
    elif visibility == "WITHHELD" and actor is not None:
        reasons.append("a WITHHELD provenance must not carry an actor")
    reference = provenance["external_ref"]
    if reference is not None and not _non_empty_str(reference):
        reasons.append("external_ref must be null or a non-empty string")
    return reasons


__all__ = [
    "BOUND_TYPES",
    "ENVELOPE_FIELDS",
    "ENVELOPE_KEY",
    "ENVELOPE_VERSION",
    "ENTITY_TYPES",
    "PLATFORM_RECORD_TYPES",
    "PROVENANCE_FIELDS",
    "SOURCES",
    "UNIVERSAL_TYPES",
    "VISIBILITIES",
    "attach",
    "envelope",
    "unbound_universal_types",
    "violations",
]
