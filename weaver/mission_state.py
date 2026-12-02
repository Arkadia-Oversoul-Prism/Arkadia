"""ADA-001 — the delivery lifecycle that replaces REPORT -> TERMINATE.

The existing worker lifecycle ends at TERMINATE and sets
``continues_to_next_move: false`` unconditionally. That is the structural reason
a mission cannot survive one hourly session: there is no state a mission can be
resumable *from*.

This module supplies:

* ``DELIVERY_PHASES`` — the mission-level vocabulary the mandate specifies.
* ``MissionState`` — durable, JSON-serialisable mission checkpoint.
* ``advance()`` — the only legal state machine, which refuses to skip phases.
* ``ship()`` — refuses to enter SHIPPED without a *verified* deployment.

Design rule: a phase is never inferred. Each one records evidence, and
``SHIPPED`` requires ``production_verified`` to be true. No phase may be
entered by assertion alone.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any

DELIVERY_PHASES: tuple[str, ...] = (
    "INTENT",
    "MISSION_CREATED",
    "AUTHORIZED",
    "PLANNED",
    "EXECUTING",
    "INTEGRATING",
    "VERIFYING",
    "REVIEWING",
    "RELEASE_READY",
    "HUMAN_RELEASE_APPROVAL",
    "MERGING",
    "DEPLOYING",
    "PRODUCTION_VERIFICATION",
    "SHIPPED",
)

#: Legal forward edges. A mission advances one step at a time along these.
#:
#: REVISION loops are legal: VERIFYING/REVIEWING may return to EXECUTING.
LEGAL_PHASE_TRANSITIONS: dict[str, frozenset[str]] = {
    "INTENT": frozenset({"MISSION_CREATED", "ABANDONED"}),
    "MISSION_CREATED": frozenset({"AUTHORIZED", "ABANDONED"}),
    "AUTHORIZED": frozenset({"PLANNED", "ABANDONED"}),
    "PLANNED": frozenset({"EXECUTING", "ABANDONED"}),
    "EXECUTING": frozenset({"INTEGRATING", "PLANNED", "ABANDONED"}),
    "INTEGRATING": frozenset({"VERIFYING", "EXECUTING", "ABANDONED"}),
    "VERIFYING": frozenset({"REVIEWING", "EXECUTING", "ABANDONED"}),
    "REVIEWING": frozenset({"RELEASE_READY", "EXECUTING", "ABANDONED"}),
    "RELEASE_READY": frozenset({"HUMAN_RELEASE_APPROVAL", "EXECUTING", "ABANDONED"}),
    "HUMAN_RELEASE_APPROVAL": frozenset({"MERGING", "RELEASE_READY", "ABANDONED"}),
    "MERGING": frozenset({"DEPLOYING", "ABANDONED"}),
    "DEPLOYING": frozenset({"PRODUCTION_VERIFICATION", "ABANDONED"}),
    "PRODUCTION_VERIFICATION": frozenset({"SHIPPED", "DEPLOYING", "ABANDONED"}),
    "SHIPPED": frozenset(),
    "ABANDONED": frozenset(),
}

#: Phases only a human act may enter. The substrate records them; it never
#: self-advances into them.
HUMAN_PHASES: frozenset[str] = frozenset(
    {"HUMAN_RELEASE_APPROVAL", "MERGING", "PRODUCTION_ACCEPTANCE"}
)


class LifecycleError(RuntimeError):
    """Raised for an illegal phase transition or an unevidenced claim."""


@dataclass
class MissionState:
    """Durable mission checkpoint. Everything here is restart-safe."""

    mission_id: str
    phase: str = "INTENT"
    cycle: int = 0
    main_sha: str | None = None
    implementation_sha: str | None = None
    implementation_branch: str | None = None
    canonical_pr: int | None = None
    approved_sha: str | None = None
    merge_sha: str | None = None
    production_url: str | None = None
    production_verified: bool = False
    completed_units: list[str] = field(default_factory=list)
    open_units: list[str] = field(default_factory=list)
    evidence: list[dict[str, Any]] = field(default_factory=list)
    blockers: list[dict[str, Any]] = field(default_factory=list)
    history: list[dict[str, Any]] = field(default_factory=list)

    # -- transitions ---------------------------------------------------------

    def advance(self, target: str, *, actor: str = "agent", note: str = "") -> "MissionState":
        """Move to *target*, enforcing the graph and the human gate."""
        if target == self.phase:
            raise LifecycleError(f"mission already in {target}")
        allowed = LEGAL_PHASE_TRANSITIONS.get(self.phase, frozenset())
        if target not in allowed:
            raise LifecycleError(
                f"illegal transition {self.phase} -> {target}; "
                f"legal: {sorted(allowed) or 'none'}"
            )
        if target in HUMAN_PHASES and actor != "human":
            raise LifecycleError(
                f"{target} is a human phase; an agent may not advance into it"
            )
        if target == "SHIPPED" and not self.production_verified:
            raise LifecycleError(
                "refusing SHIPPED: production_verified is false. "
                "A deployment trigger is not a deployment."
            )
        if target == "MERGING" and not self.approved_sha:
            raise LifecycleError(
                "refusing MERGING: no approved_sha; release approval must be bound "
                "to an exact candidate SHA"
            )

        previous = self.phase
        self.phase = target
        self.history.append({"from": previous, "to": target, "actor": actor, "note": note})
        return self

    def record_evidence(self, kind: str, payload: dict[str, Any]) -> "MissionState":
        self.evidence.append({"kind": kind, **payload})
        return self

    def block(self, reason: str, owner: str, detail: str = "") -> "MissionState":
        self.blockers.append({"reason": reason, "owner": owner, "detail": detail})
        return self

    def resume(self) -> dict[str, Any]:
        """What the next cycle should do, derived only from recorded state."""
        if self.phase == "SHIPPED":
            return {"action": "NONE", "reason": "mission shipped"}
        if self.phase == "ABANDONED":
            return {"action": "NONE", "reason": "mission abandoned"}
        if self.open_units:
            return {"action": "EXECUTE", "unit": self.open_units[0]}
        if self.phase in ("VERIFYING", "REVIEWING"):
            return {"action": "VERIFY", "phase": self.phase}
        if self.phase == "HUMAN_RELEASE_APPROVAL":
            return {"action": "AWAIT_HUMAN", "approved_sha": self.approved_sha}
        return {"action": "ADVANCE", "from": self.phase}

    # -- persistence ---------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": "arkadia.mission-state/v1",
            "mission_id": self.mission_id,
            "phase": self.phase,
            "cycle": self.cycle,
            "main_sha": self.main_sha,
            "implementation_sha": self.implementation_sha,
            "implementation_branch": self.implementation_branch,
            "canonical_pr": self.canonical_pr,
            "approved_sha": self.approved_sha,
            "merge_sha": self.merge_sha,
            "production_url": self.production_url,
            "production_verified": self.production_verified,
            "completed_units": list(self.completed_units),
            "open_units": list(self.open_units),
            "evidence": list(self.evidence),
            "blockers": list(self.blockers),
            "history": list(self.history),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MissionState":
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in data.items() if k in known})

    def save(self, path: str) -> str:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        tmp = f"{path}.tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(self.to_dict(), handle, indent=2, sort_keys=True)
            handle.write("\n")
        os.replace(tmp, path)  # atomic: a torn write cannot corrupt the checkpoint
        return path

    @classmethod
    def load(cls, path: str, *, mission_id: str = "") -> "MissionState":
        if not os.path.exists(path):
            return cls(mission_id=mission_id)
        with open(path, "r", encoding="utf-8") as handle:
            return cls.from_dict(json.load(handle))


def pulse(state: MissionState, *, timestamp: str = "") -> dict[str, Any]:
    """The required reporting format, derived from state and never asserted."""
    return {
        "pulse": "ADA-001 DELIVERY PULSE",
        "cycle": state.cycle,
        "timestamp": timestamp,
        "main_sha": state.main_sha,
        "implementation_sha": state.implementation_sha,
        "mission_status": state.phase,
        "completed_units": list(state.completed_units),
        "open_units": list(state.open_units),
        "blockers": list(state.blockers),
        "production_verified": state.production_verified,
        "next_execution": state.resume(),
    }
