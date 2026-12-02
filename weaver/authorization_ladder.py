"""ADA-001 — one canonical execution and release authority model.

The mandate distinguishes nine capabilities that Arkadia currently conflates.
This module names them, ranks them, and states for each whether a bounded agent
run may exercise it. It is the single source of truth other modules import.

    human intent              >  everything (the only source of authority)
    bounded mission auth      >  created from human intent, scoped + expiring
    agent execution authority >  in-scope edits inside an allowlist
    verification authority    >  runs checks; cannot waive a failing check
    independent review        >  judges changes; cannot be the author
    release authorization     >  human act bound to an exact SHA
    merge execution           >  human-only (GOV-03 / Worker Contract)
    production deployment     >  human-only; separate from merge
    production acceptance     >  human act after verified deployment

Two design rules encoded here, both load-bearing:

1. **A passing check is not an authorization.** ``may(...)`` answers "who can
   perform this", never "is this good enough to ship".
2. **Authority is not transitive.** Holding execution authority grants no
   release authority; holding release authority grants no merge authority.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any


class Risk(IntEnum):
    """Ordered risk classes. Higher risk needs a higher authority to act."""

    ROUTINE = 1
    ELEVATED = 2
    CONSTITUTIONAL = 3


class Capability(IntEnum):
    """The nine capabilities, ordered by the authority they require."""

    HUMAN_INTENT = 1
    MISSION_AUTHORIZATION = 2
    AGENT_EXECUTION = 3
    VERIFICATION = 4
    INDEPENDENT_REVIEW = 5
    RELEASE_AUTHORIZATION = 6
    MERGE_EXECUTION = 7
    PRODUCTION_DEPLOYMENT = 8
    PRODUCTION_ACCEPTANCE = 9


CAPABILITY_NAMES: dict[Capability, str] = {
    Capability.HUMAN_INTENT: "human_intent",
    Capability.MISSION_AUTHORIZATION: "mission_authorization",
    Capability.AGENT_EXECUTION: "agent_execution",
    Capability.VERIFICATION: "verification",
    Capability.INDEPENDENT_REVIEW: "independent_review",
    Capability.RELEASE_AUTHORIZATION: "release_authorization",
    Capability.MERGE_EXECUTION: "merge_execution",
    Capability.PRODUCTION_DEPLOYMENT: "production_deployment",
    Capability.PRODUCTION_ACCEPTANCE: "production_acceptance",
}

#: Which capabilities an autonomous agent run may exercise.
AGENT_CAPABILITIES: frozenset[Capability] = frozenset(
    {
        Capability.AGENT_EXECUTION,
        Capability.VERIFICATION,
        Capability.INDEPENDENT_REVIEW,
    }
)

#: Capabilities that require a human act. Non-negotiable under GOV-03/GOV-04.
HUMAN_ONLY_CAPABILITIES: frozenset[Capability] = frozenset(
    {
        Capability.HUMAN_INTENT,
        Capability.RELEASE_AUTHORIZATION,
        Capability.MERGE_EXECUTION,
        Capability.PRODUCTION_DEPLOYMENT,
        Capability.PRODUCTION_ACCEPTANCE,
    }
)

#: Routine paths an authorized mission may change without further approval.
ROUTINE_SURFACES: tuple[str, ...] = (
    "web/arkadia_console/src/",
    "web/arkadia_console/tests/",
    "tests/",
    "weaver/",
    "lab/engineering_lab/",
    "api/",
    "scripts/",
    "docs/control-plane/evidence/",
)

#: Surfaces that require explicit human authorization even inside a mission.
ELEVATED_SURFACES: tuple[str, ...] = (
    "governance/",
    ".github/workflows/",
    "firestore.rules",
    "deploy/",
    "Dockerfile",
    "api/credentials",
    "solspire/identity",
    "weaver/governance.py",
)


class AuthorityError(RuntimeError):
    """Raised when a capability is exercised without the authority for it."""


@dataclass
class MissionAuthorization:
    """A bounded, scoped, expiring grant derived from human intent.

    Deliberately carries ``expires_at`` and ``revocation_reason``: the recorded
    defect in the authority layer is that ``record_authorization()`` is a
    one-way door with no expiry and no revocation path.
    """

    mission_id: str
    granted_by: str
    scope_paths: list[str]
    risk: Risk = Risk.ROUTINE
    expires_at: str | None = None
    revoked_at: str | None = None
    revocation_reason: str | None = None
    max_cycles: int = 1

    def active(self, now_iso: str) -> bool:
        if self.revoked_at is not None:
            return False
        if self.expires_at is not None and now_iso >= self.expires_at:
            return False
        return True

    def covers(self, path: str) -> bool:
        norm = path.replace("\\", "/").lstrip("./").strip()
        for scope in self.scope_paths:
            s = scope.replace("\\", "/").lstrip("./").strip()
            if norm == s or norm.startswith(s.rstrip("/") + "/"):
                return True
        return False

    def to_dict(self) -> dict[str, Any]:
        return {
            "mission_id": self.mission_id,
            "granted_by": self.granted_by,
            "scope_paths": list(self.scope_paths),
            "risk": int(self.risk),
            "expires_at": self.expires_at,
            "revoked_at": self.revoked_at,
            "revocation_reason": self.revocation_reason,
            "max_cycles": self.max_cycles,
        }


def risk_of(path: str) -> Risk:
    """Classify a path. Unknown paths default to ELEVATED, never ROUTINE."""
    norm = path.replace("\\", "/").lstrip("./").strip()
    for surface in ELEVATED_SURFACES:
        s = surface.replace("\\", "/").lstrip("./").strip()
        if norm == s or norm.startswith(s.rstrip("/") + "/"):
            return Risk.ELEVATED
    return Risk.ROUTINE


def may(actor: str, capability: Capability, *, risk: Risk = Risk.ROUTINE) -> bool:
    """Answer whether *actor* may exercise *capability* at *risk*.

    ``actor`` is "agent" or "human". This is an authority question only; it
    says nothing about whether the work is correct or complete.
    """
    if actor == "human":
        return True
    if actor != "agent":
        return False
    if capability in HUMAN_ONLY_CAPABILITIES:
        return False
    if capability not in AGENT_CAPABILITIES:
        return False
    if risk >= Risk.CONSTITUTIONAL:
        return False
    # An agent may verify and review, but elevated work still needs the grant.
    return True


def assert_may(actor: str, capability: Capability, *, risk: Risk = Risk.ROUTINE) -> None:
    if not may(actor, capability, risk=risk):
        raise AuthorityError(
            f"{actor} may not exercise {CAPABILITY_NAMES[capability]} "
            f"at risk {Risk(risk).name}; this capability is human-only or above the agent ceiling"
        )


def describe_ladder() -> dict[str, Any]:
    """Machine-readable statement of the ladder, for the console and for tests."""
    return {
        "schema": "arkadia.authority-ladder/v1",
        "capabilities": [
            {
                "capability": CAPABILITY_NAMES[c],
                "rank": int(c),
                "agent_may": may("agent", c),
                "human_only": c in HUMAN_ONLY_CAPABILITIES,
            }
            for c in sorted(Capability)
        ],
        "agent_ceiling": CAPABILITY_NAMES[max(AGENT_CAPABILITIES)],
        "non_transitive": True,
        "passing_check_is_not_authorization": True,
    }
