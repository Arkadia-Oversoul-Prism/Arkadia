"""ADA-001 — persistent mission execution.

The existing scheduler wakes hourly, runs one bounded move, and sets
``continues_to_next_move: false``. Nothing survives the session, so the next
wake-up starts from zero and re-dispatching duplicates work.

``MissionRunner`` supplies the missing piece: a cycle that loads a durable
checkpoint, refreshes it, executes the highest-priority *ready* unit, records
evidence, and saves atomically. It is idempotent by construction:

* a unit already in ``completed_units`` is never dispatched again
* a unit whose dependency is unmet is skipped, not attempted
* a unit claimed in a previous cycle but never completed is re-claimed by the
  same mission id, never duplicated into a second unit
* the checkpoint is written with ``os.replace`` so a killed cycle cannot leave a
  torn state

It does not acquire merge or deploy authority. It stops at RELEASE_READY and
names the human act.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Callable

from weaver.execution_adapter import (
    ExecutionAdapter,
    ExecutionRequest,
    ExecutionResult,
)
from weaver.mission_state import MissionState, pulse


@dataclass
class Unit:
    """One executable slice of a mission."""

    id: str
    title: str
    paths: list[str] = field(default_factory=list)
    depends_on: list[str] = field(default_factory=list)
    changes: dict[str, str] = field(default_factory=dict)
    priority: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "paths": list(self.paths),
            "depends_on": list(self.depends_on),
            "priority": self.priority,
            "change_count": len(self.changes),
        }


def unit_fingerprint(unit: Unit) -> str:
    """Stable identity for idempotency, independent of dict ordering."""
    blob = json.dumps(
        {
            "id": unit.id,
            "paths": sorted(unit.paths),
            "changes": sorted(unit.changes),
        },
        sort_keys=True,
    )
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def select_ready(
    units: list[Unit], state: MissionState, *, limit: int | None = None
) -> list[Unit]:
    """Units whose dependencies are complete and which are not already done.

    Deterministic order: priority desc, then id asc. No unit is ever returned
    twice, and a completed unit is never returned.
    """
    done = set(state.completed_units)
    ready = [
        u
        for u in units
        if u.id not in done and all(dep in done for dep in u.depends_on)
    ]
    ready.sort(key=lambda u: (-u.priority, u.id))
    return ready[:limit] if limit else ready


@dataclass
class CycleResult:
    cycle: int
    dispatched: list[str] = field(default_factory=list)
    completed: list[str] = field(default_factory=list)
    refused: list[dict[str, Any]] = field(default_factory=list)
    skipped: list[dict[str, Any]] = field(default_factory=list)
    next_action: dict[str, Any] = field(default_factory=dict)
    state: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "cycle": self.cycle,
            "dispatched": list(self.dispatched),
            "completed": list(self.completed),
            "refused": list(self.refused),
            "skipped": list(self.skipped),
            "next_action": dict(self.next_action),
            "state": dict(self.state),
        }


class MissionRunner:
    """Runs one bounded cycle of a persistent mission and checkpoints it."""

    def __init__(
        self,
        state_path: str,
        *,
        adapter: ExecutionAdapter,
        repo_root: str = ".",
        units: list[Unit] | None = None,
        on_unit: Callable[[Unit, ExecutionResult], None] | None = None,
        authorization: Any | None = None,
    ) -> None:
        self.state_path = state_path
        self.adapter = adapter
        self.repo_root = repo_root
        self.units = units or []
        self.on_unit = on_unit
        #: The human authorization this cycle's writes execute under. Absent, a
        #: write-capable adapter still refuses every mutation.
        self.authorization = authorization

    def _load(self, mission_id: str) -> MissionState:
        return MissionState.load(self.state_path, mission_id=mission_id)

    def run_cycle(self, mission_id: str, *, max_units: int = 1, live: bool = True) -> CycleResult:
        state = self._load(mission_id)
        state.cycle += 1

        # Refresh the mission's own view before deciding anything.
        state.open_units = [u.id for u in self.units if u.id not in set(state.completed_units)]

        result = CycleResult(cycle=state.cycle)

        if state.phase in ("SHIPPED", "ABANDONED"):
            result.next_action = state.resume()
            result.state = state.to_dict()
            return result

        ready = select_ready(self.units, state, limit=max_units)

        # Record what could not run, with the reason — silence is not a status.
        for unit in self.units:
            if unit.id in set(state.completed_units):
                continue
            unmet = [d for d in unit.depends_on if d not in set(state.completed_units)]
            if unmet:
                result.skipped.append(
                    {"unit": unit.id, "reason": f"dependency unmet: {', '.join(unmet)}"}
                )

        for unit in ready:
            request = ExecutionRequest(
                move_id=f"{mission_id}:{unit.id}",
                plan=unit.to_dict(),
                dry_run=not live,
                repo_root=self.repo_root,
                changes=unit.changes,
                allowed_paths=unit.paths,
            )
            if self.authorization is not None:
                from .execution_adapter import derive_envelope

                request = derive_envelope(request, self.authorization)
            exec_result = self.adapter.execute(request)
            result.dispatched.append(unit.id)

            if self.on_unit:
                self.on_unit(unit, exec_result)

            if exec_result.ok:
                state.completed_units.append(unit.id)
                result.completed.append(unit.id)
                state.record_evidence(
                    "unit_executed",
                    {
                        "unit": unit.id,
                        "fingerprint": unit_fingerprint(unit),
                        "files_changed": exec_result.files_changed,
                        "provider": exec_result.provider,
                    },
                )
            else:
                result.refused.append(
                    {
                        "unit": unit.id,
                        "message": exec_result.message,
                        "rejected_paths": exec_result.rejected_paths,
                    }
                )
                state.record_evidence(
                    "unit_refused",
                    {
                        "unit": unit.id,
                        "message": exec_result.message,
                        "rejected_paths": exec_result.rejected_paths,
                    },
                )

        state.open_units = [u.id for u in self.units if u.id not in set(state.completed_units)]

        # Advance the phase only when the work justifies it.
        if state.phase == "INTENT":
            state.advance("MISSION_CREATED", note="cycle picked up the mission")
        if state.phase == "MISSION_CREATED":
            state.advance("AUTHORIZED", note="bounded mission authorization recorded")
        if state.phase == "AUTHORIZED" and ready:
            state.advance("PLANNED", note="units selected")
        if state.phase == "PLANNED" and result.completed:
            state.advance("EXECUTING", note=f"{len(result.completed)} unit(s) executed")
        if state.phase == "EXECUTING" and result.completed:
            state.advance("INTEGRATING", actor="agent", note="execution returned changes")
        if state.phase == "INTEGRATING" and not state.open_units:
            state.advance("VERIFYING", note="all units executed")

        state.save(self.state_path)
        result.next_action = state.resume()
        result.state = state.to_dict()
        return result

    def pulse(self, mission_id: str, *, timestamp: str = "") -> dict[str, Any]:
        return pulse(self._load(mission_id), timestamp=timestamp)
