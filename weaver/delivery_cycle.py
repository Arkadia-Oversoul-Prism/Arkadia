"""ADA-001 — the scheduler's persistent delivery cycle.

Why this exists
---------------
``engineering_worker.run()`` wakes, routes one move, executes, and sets
``continues_to_next_move: false``. Nothing durable survives the session, so every
hourly wake starts from zero. ``MissionRunner`` already knows how to resume a
checkpoint and dispatch only *ready* units — but nothing called it from the
scheduler cycle, so it existed without being on the live path.

This module is that bridge and nothing more. It does not add authority: it
cannot merge, cannot deploy, and stops at RELEASE_READY naming the human act.

Two rules that the wiring must not break
----------------------------------------
1. **A dry-run is not a completion.** The trajectory yields *spec references*,
   not a write set. Under a dry-run the adapter mutates nothing, so a unit
   counted complete would record work that never happened. ``MissionRunner``
   marks a unit complete whenever ``exec_result.ok`` is true, and the dry-run
   path returns ``ok=True`` by design. The ``on_unit`` callback therefore records
   completion only when the adapter actually wrote files; a dry-run reports
   ``would_execute`` and leaves the unit open.
2. **Idempotency outranks throughput.** Units carry a content fingerprint. A
   unit is only re-executed if its fingerprint changed; identical work is never
   dispatched twice merely because a session timed out.

The unresolved boundary, stated rather than papered over
-------------------------------------------------------
The trajectory's ``G12-A`` is ``merged_acceptance_pending`` and ``G12-B`` is
``in_progress``. Neither carries a change set, and synthesising one from a spec
path would be fabrication. So in this cycle the runner is wired and *observable*
— it resumes, selects, and refuses to invent work — but it will legitimately
discover that no unit is executable. That is a truthful ``NO_DISPATCH``, not a
silent success, and it is reported as such.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from weaver.execution_adapter import ExecutionAdapter, ExecutionResult, default_adapter
from weaver.engineering_worker import live_adapter_enabled
from weaver.mission_runner import MissionRunner, Unit, unit_fingerprint
from weaver.mission_state import MissionState

#: Mission this cycle belongs to.
MISSION_ID = "ARK-ADA-001"

#: Default durable checkpoint, relative to the repo root.
DEFAULT_STATE_PATH = "docs/control-plane/evidence/ada-001/mission-state.json"


def units_from_trajectory(trajectory: dict[str, Any]) -> list[Unit]:
    """Map trajectory moves onto runner units.

    A move becomes a Unit only for its *identity* and *dependencies*. It carries
    no ``changes``: the trajectory is a governance document, not a patch, so a
    move with no implementation diff produces an empty write set and the adapter
    correctly refuses it (``"no changes supplied; this adapter executes a bounded
    change set and will not fabricate one"``).

    Status mapping is deliberately conservative:

    * ``merged_acceptance_pending`` → complete. The work landed; only human
      acceptance is outstanding, and acceptance is not the runner's to grant.
    * ``complete`` / ``merged`` → complete.
    * everything else → open, ineligible until its dependencies clear.
    """
    moves = (trajectory.get("trajectory") or {}).get("moves") or trajectory.get("moves") or []
    settled = {"complete", "completed", "merged", "merged_acceptance_pending", "shipped"}

    units: list[Unit] = []
    for index, move in enumerate(moves):
        move_id = str(move.get("id") or f"move-{index}")
        moves_status = str(move.get("status") or "").strip().lower()
        units.append(
            Unit(
                id=move_id,
                title=str(move.get("name") or move_id),
                paths=[],
                depends_on=[str(d) for d in (move.get("depends_on") or [])],
                changes={},
                # Already-settled moves sort last so open work is attempted first.
                priority=0 if moves_status in settled else 10,
            )
        )
    return units


def settled_unit_ids(trajectory: dict[str, Any]) -> set[str]:
    """Move ids whose trajectory status already records the work as landed."""
    moves = (trajectory.get("trajectory") or {}).get("moves") or trajectory.get("moves") or []
    settled = {"complete", "completed", "merged", "merged_acceptance_pending", "shipped"}
    out: set[str] = set()
    for index, move in enumerate(moves):
        move_id = str(move.get("id") or f"move-{index}")
        if str(move.get("status") or "").strip().lower() in settled:
            out.add(move_id)
    return out


def load_trajectory(repo_root: str | os.PathLike[str], rel_path: str) -> dict[str, Any]:
    import yaml  # local import: the scheduler installs pyyaml, the test env may not

    path = Path(repo_root) / rel_path
    if not path.is_file():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def run_delivery_cycle(
    *,
    repo_root: str = ".",
    state_path: str = DEFAULT_STATE_PATH,
    trajectory_path: str = "docs/control-plane/TRAJECTORY-CONSOLE-COMPLETION-01.yaml",
    live: bool | None = None,
    max_units: int = 1,
    adapter: ExecutionAdapter | None = None,
) -> dict[str, Any]:
    """Run one persistent cycle and return a JSON-serialisable summary.

    ``live`` defaults to the same explicit opt-in the worker uses, so a cycle
    mutates nothing unless ``ARKADIA_ENGINEERING_LIVE_ADAPTER`` says so.
    """
    if live is None:
        live = live_adapter_enabled()

    chosen: ExecutionAdapter = adapter or default_adapter(live=live)

    trajectory = load_trajectory(repo_root, trajectory_path)
    units = units_from_trajectory(trajectory)
    already_settled = settled_unit_ids(trajectory)

    # Seed BEFORE the runner loads, so the runner's own atomic save persists the
    # seeded completion rather than being overwritten by a stale copy afterwards.
    state = MissionState.load(state_path, mission_id=MISSION_ID)
    seeded: list[str] = []
    for unit_id in sorted(already_settled):
        if unit_id not in state.completed_units:
            state.completed_units.append(unit_id)
            seeded.append(unit_id)
    if seeded:
        state.save(state_path)

    # Retention: a dry-run or refusal must not record a completion. The runner
    # cannot tell the difference from ExecutionResult alone — a dry-run result is
    # ok=True with no files — so the callback records why it did not count.
    def on_unit(unit: Unit, result: ExecutionResult) -> None:
        if result.ok and not result.files_changed:
            state.record_evidence(
                "unit_not_completed",
                {
                    "unit": unit.id,
                    "reason": "dry-run or empty change set; nothing was written",
                    "provider": result.provider,
                },
            )

    runner = MissionRunner(
        state_path,
        adapter=chosen,
        repo_root=repo_root,
        units=units,
        on_unit=on_unit,
    )

    cycle = runner.run_cycle(MISSION_ID, max_units=max_units, live=live)

    # Re-load: runner saved its own view; demote any unit it marked complete
    # without a real write.
    final = MissionState.load(state_path, mission_id=MISSION_ID)
    demoted: list[str] = []
    for unit_id in list(final.completed_units):
        if unit_id in already_settled:
            continue
        # record_evidence flattens its payload: the keys are top-level, not nested.
        wrote = any(
            ev.get("kind") == "unit_executed"
            and ev.get("unit") == unit_id
            and ev.get("files_changed")
            for ev in final.evidence
        )
        if not wrote:
            final.completed_units.remove(unit_id)
            demoted.append(unit_id)
    if demoted:
        final.save(state_path)

    # "dispatched" means the adapter actually wrote files. An attempt that was
    # refused, or that ran in dry-run and touched nothing, is not dispatch.
    dispatched = [
        u
        for u in cycle.completed
        if u not in demoted and u not in already_settled
    ]
    attempted = list(cycle.dispatched)

    if dispatched:
        outcome = "DISPATCHED"
    elif cycle.refused:
        outcome = "NO_EXECUTABLE_CHANGE_SET"
    elif attempted:
        outcome = "DRY_RUN_ONLY"
    else:
        outcome = "NO_DISPATCH"

    return {
        "mission_id": MISSION_ID,
        "cycle": cycle.cycle,
        "live": live,
        "adapter": chosen.name,
        "trajectory": trajectory_path,
        "units_total": len(units),
        "units_open": len(final.open_units),
        "seeded_from_governance": seeded,
        "demoted_without_write": demoted,
        "dispatched": dispatched,
        "attempted": attempted,
        "completed": [u for u in cycle.completed if u not in demoted],
        "refused": cycle.refused,
        "skipped": cycle.skipped,
        "phase": final.phase,
        "next_action": cycle.next_action,
        "outcome": outcome,
        "merge": False,
        "deploy": False,
    }
