"""EL-11 — governed dispatch of an authorized mission to an execution provider.

This is the connective tissue between a human grant and a runtime that can act.
It is deliberately thin: it decides *nothing* about authority. Every check it
performs is a call into the runtime's existing dispatch gate
(``assert_session_dispatchable``), so a mission dispatched here is judged by the
same rules as ``execute_bounded_task`` and the N-ATLAS route.

Lifecycle
---------
``dispatch``  authority + capability checks -> run record -> provider call
``poll``      provider state -> run record (owner-scoped)
``finalize``  provider outcome -> artifacts + evidence, ending READY_FOR_REVIEW
``cancel``    provider cancel -> run record
``reconcile`` runs left RUNNING by a crash or restart -> polled or marked BLOCKED

Two invariants are worth stating because they are easy to break:

* **A refusal is not a failed attempt.** Authority and capability refusals are
  raised before a run record exists, so the evidence trail never contains a
  "failed run" that was actually an unauthorized request.
* **The provider cannot approve.** ``finalize`` writes evidence ending
  ``READY_FOR_REVIEW``; approval requires ``runtime.review_evidence`` with an
  authenticated human. Any approval-shaped field the provider returned is
  stripped and the attempt is recorded.
"""
from __future__ import annotations

import json
import uuid
from dataclasses import replace
from typing import Any

from .contracts import BoundaryViolation, EvidenceRecord, utc_now
from .execution_provider import (
    CONTRACT_ID,
    ExecutionHandle,
    ExecutionOutcome,
    ExecutionProvider,
    ExecutionRefused,
    ExecutionRequest,
    ProviderUnavailable,
    TERMINAL_EXECUTION_STATES,
    sanitize_outcome,
)
from .store import get_store

#: Session states that may dispatch, mirroring ``execute_bounded_task``.
DISPATCHABLE_SESSION_STATES: frozenset[str] = frozenset({"AUTHORIZED", "QUEUED"})

#: Run state used while the provider owns the execution.
RUN_ACTIVE = "RUNNING"
RUN_BLOCKED = "BLOCKED"
RUN_REVIEW = "READY_FOR_REVIEW"
RUN_CANCELLED = "CANCELLED"

#: ``result_state`` values, drawn from the Lab's RESULT_STATES vocabulary.
RESULT_IMPLEMENTED = "IMPLEMENTED"
RESULT_BLOCKED = "BLOCKED"
RESULT_UNAVAILABLE = "UNAVAILABLE"
RESULT_UNRESOLVED = "UNRESOLVED"


def _handle_from_run(run: dict[str, Any]) -> ExecutionHandle:
    return ExecutionHandle(
        provider=str(run.get("provider") or ""),
        execution_ref=str(run.get("execution_ref") or ""),
        state=str(run.get("execution_state") or "UNKNOWN"),
        idempotency_key=str(run.get("idempotency_key") or ""),
        dispatched_at=str(run.get("dispatched_at") or run.get("created_at") or ""),
    )


class GovernedExecutionDispatch:
    """Dispatch authorized missions to an execution provider and record them."""

    def __init__(
        self,
        *,
        runtime: Any,
        provider: ExecutionProvider,
        store: Any | None = None,
        stream: Any | None = None,
    ) -> None:
        self._runtime = runtime
        self._provider = provider
        self._store = store or getattr(runtime, "_store", None) or get_store()
        self._stream = stream or getattr(runtime, "_stream", None)

    # -- observability -------------------------------------------------------

    def describe(self) -> dict[str, Any]:
        """Provider status and capabilities. The two are reported separately."""
        return {
            "contract": CONTRACT_ID,
            "provider": self._provider.status().to_dict(),
            "capabilities": self._provider.capabilities().to_dict(),
        }

    # -- dispatch ------------------------------------------------------------

    def dispatch(
        self,
        *,
        subject_ref: str,
        session_id: str,
        objective: str,
        operations: tuple[dict[str, Any], ...],
        idempotency_key: str,
        mission_ref: str | None = None,
        repository_ref: str | None = None,
    ) -> dict[str, Any]:
        """Validate authority, then hand the mission to the provider exactly once.

        ``idempotency_key`` is the caller's stable mission identifier. Replaying
        it returns the existing run instead of dispatching a second execution.
        """
        if not idempotency_key:
            raise ExecutionRefused("dispatch requires an idempotency key before it is recorded", reason="missing_idempotency")
        if not operations:
            raise ExecutionRefused("dispatch requires at least one operation", reason="operations_empty")

        session = self._runtime.get_session(session_id, subject_ref)

        # ── idempotency ──────────────────────────────────────────────────────
        # Checked before the lifecycle and authority gates because a replay is a
        # *read of an existing record*, not a new dispatch. A client retrying a
        # mission that has since been finalized must converge on its run rather
        # than be refused by the session state the mission itself advanced.
        # Ownership is still enforced: the lookup is subject-scoped.
        existing = self._store.find_run_by_idempotency_key(idempotency_key, subject_ref)
        if existing is not None and not existing.get("dispatch_interrupted"):
            return {
                "run": existing,
                "handle": _handle_from_run(existing).to_dict(),
                "idempotent": True,
            }

        if session.get("state") not in DISPATCHABLE_SESSION_STATES:
            raise ExecutionRefused(
                f"session must be AUTHORIZED or QUEUED to dispatch "
                f"(currently {session.get('state')}); SESSION != AUTHORIZATION",
                reason="session_not_dispatchable",
            )

        # Repository boundary: a mission may not silently retarget the session's
        # repository. Absent on either side means "unscoped", which the grant
        # already governs.
        session_repository = session.get("repository_ref")
        if repository_ref and session_repository and repository_ref != session_repository:
            raise ExecutionRefused(
                f"mission targets repository '{repository_ref}' but the session is "
                f"scoped to '{session_repository}'",
                reason="repository_scope",
            )
        effective_repository = repository_ref or session_repository

        # ── authority ────────────────────────────────────────────────────────
        # One call per requested operation kind, through the runtime's existing
        # gate: grant usable, session-scoped, operation named, delegation live.
        # A BoundaryViolation propagates untouched — the caller maps it, and no
        # run record is created for it.
        requested_kinds: list[str] = []
        for operation in operations:
            kind = str(operation.get("kind") or "")
            if not kind:
                raise ExecutionRefused("every operation needs a kind", reason="operation_kind_missing")
            requested_kinds.append(kind)
        for kind in requested_kinds:
            self._runtime.assert_session_dispatchable(session, subject_ref, kind)

        # ── capability ───────────────────────────────────────────────────────
        unsupported = self._provider.capabilities().unsupported(tuple(requested_kinds))
        if unsupported:
            raise ExecutionRefused(
                f"provider '{self._provider.provider_id}' cannot perform: "
                f"{', '.join(sorted(set(unsupported)))}",
                reason="capability",
            )

        # ── availability ─────────────────────────────────────────────────────
        # Checked before a run exists: an unconfigured provider is an operator
        # problem, not a failed mission, and must not appear as one.
        status = self._provider.status()
        if not status.configured:
            raise ProviderUnavailable(
                "execution provider is not configured: " + "; ".join(status.problems),
                failure_kind="provider_misconfigured",
            )
        if status.ready is False:
            raise ProviderUnavailable(
                f"execution provider '{self._provider.provider_id}' is not ready",
                failure_kind="provider_not_ready",
            )

        # ── interrupted-dispatch recovery ────────────────────────────────────
        # A run whose dispatch was interrupted before the provider answered is
        # safe to re-attempt on the SAME run: nothing was ever handed out, so no
        # second execution can exist.
        if existing is not None and existing.get("dispatch_interrupted"):
            return self._dispatch_onto_run(
                run=existing,
                session=session,
                subject_ref=subject_ref,
                objective=objective,
                operations=operations,
                repository_ref=effective_repository,
                mission_ref=mission_ref,
                idempotent=True,
            )

        run_id = f"RUN-{uuid.uuid4().hex[:12]}"
        prior_runs = self._store.list_runs(session_id, subject_ref)
        depends_on = (prior_runs[-1]["run_id"],) if prior_runs else ()
        attempt = 1 + sum(1 for r in prior_runs if r.get("objective") == objective)

        from .models import AgentRun

        run = AgentRun(
            run_id=run_id,
            session_id=session_id,
            agent_id=session["agent_id"],
            state=RUN_ACTIVE,
            objective=objective,
            subject_ref=subject_ref,
            plan={
                "contract": CONTRACT_ID,
                "provider": self._provider.provider_id,
                "provider_contract": self._provider.contract,
                "operations": [dict(op) for op in operations],
                "repository_ref": effective_repository,
                "project_ref": session.get("project_ref"),
                "mission_ref": mission_ref or idempotency_key,
                "authorization_ref": session.get("authorization_ref"),
                "forbidden": ["merge", "production_deploy", "self_authorize", "self_review"],
                "loop_stage": "DISPATCH",
            },
            depends_on=depends_on,
            subtasks=tuple(
                {"kind": op.get("kind"), "target": op.get("target", ""), "state": "PENDING"}
                for op in operations
            ),
            attempt=attempt,
            idempotency_key=idempotency_key,
        )
        record = self._store.create_run(run)
        # `dispatch_interrupted` marks "a run exists but the provider was never
        # called". A crash here leaves exactly this state, and `reconcile` turns
        # it into a BLOCKED run that is safe to re-dispatch under the same key.
        record = self._store.update_run(
            run_id,
            subject_ref,
            mission_ref=mission_ref or idempotency_key,
            repository_ref=effective_repository,
            project_ref=session.get("project_ref"),
            authorization_ref=session.get("authorization_ref"),
            dispatch_interrupted=True,
        )
        return self._dispatch_onto_run(
            run=record,
            session=session,
            subject_ref=subject_ref,
            objective=objective,
            operations=operations,
            repository_ref=effective_repository,
            mission_ref=mission_ref,
            idempotent=False,
        )

    def _dispatch_onto_run(
        self,
        *,
        run: dict[str, Any],
        session: dict[str, Any],
        subject_ref: str,
        objective: str,
        operations: tuple[dict[str, Any], ...],
        repository_ref: str | None,
        mission_ref: str | None,
        idempotent: bool,
    ) -> dict[str, Any]:
        run_id = run["run_id"]
        request = ExecutionRequest(
            mission_ref=mission_ref or run.get("mission_ref") or run["run_id"],
            subject_ref=subject_ref,
            session_id=session["session_id"],
            authorization_ref=str(session.get("authorization_ref") or ""),
            objective=objective,
            operations=tuple(dict(op) for op in operations),
            idempotency_key=str(run.get("idempotency_key") or ""),
            workspace_ref=str(session.get("workspace_ref") or ""),
            repository_ref=repository_ref,
            project_ref=session.get("project_ref"),
        )
        self._emit(
            subject_ref,
            session["session_id"],
            "EXECUTION_DISPATCHING",
            {"provider": self._provider.provider_id, "operations": list(request.operation_kinds)},
            run_id=run_id,
        )
        try:
            handle = self._provider.dispatch(request)
        except ProviderUnavailable as exc:
            updated = self._store.update_run(
                run_id,
                subject_ref,
                state=RUN_BLOCKED,
                result_state=RESULT_UNAVAILABLE,
                dispatch_interrupted=False,
                failure_kind=exc.failure_kind,
                failure_detail=exc.to_detail(),
            )
            self._emit(
                subject_ref,
                session["session_id"],
                "EXECUTION_UNAVAILABLE",
                exc.to_detail(),
                run_id=run_id,
            )
            return {"run": updated, "handle": None, "idempotent": idempotent, "error": exc.to_detail()}

        updated = self._store.update_run(
            run_id,
            subject_ref,
            state=RUN_ACTIVE,
            execution_ref=handle.execution_ref,
            provider=handle.provider,
            execution_state=handle.state,
            dispatched_at=handle.dispatched_at,
            dispatch_interrupted=False,
        )
        self._emit(
            subject_ref,
            session["session_id"],
            "EXECUTION_DISPATCHED",
            handle.to_dict(),
            run_id=run_id,
        )
        return {"run": updated, "handle": handle.to_dict(), "idempotent": idempotent}

    # -- observation ---------------------------------------------------------

    def poll(self, *, subject_ref: str, run_id: str) -> dict[str, Any]:
        run = self._require_run(run_id, subject_ref)
        handle = self._require_handle(run)
        status = self._provider.poll(handle)
        updated = self._store.update_run(
            run_id,
            subject_ref,
            execution_state=status.state,
            last_polled_at=status.observed_at,
        )
        self._emit(
            subject_ref,
            run["session_id"],
            "EXECUTION_STATE",
            status.to_dict(),
            run_id=run_id,
        )
        return {"run": updated, "status": status.to_dict()}

    def cancel(self, *, subject_ref: str, run_id: str) -> dict[str, Any]:
        run = self._require_run(run_id, subject_ref)
        handle = self._require_handle(run)
        status = self._provider.cancel(handle)
        updated = self._store.update_run(
            run_id,
            subject_ref,
            state=RUN_CANCELLED,
            result_state=RESULT_UNRESOLVED,
            execution_state=status.state,
            cancelled_at=utc_now(),
        )
        self._emit(
            subject_ref,
            run["session_id"],
            "EXECUTION_CANCELLED",
            status.to_dict(),
            run_id=run_id,
        )
        return {"run": updated, "status": status.to_dict()}

    def finalize(self, *, subject_ref: str, run_id: str) -> dict[str, Any]:
        """Turn a provider outcome into artifacts and evidence, ending at review."""
        run = self._require_run(run_id, subject_ref)
        handle = self._require_handle(run)
        outcome = self._provider.collect(handle)

        artifact_refs = self._persist_artifacts(run, outcome, subject_ref)
        evidence = self._record_evidence(run, outcome, subject_ref, artifact_refs)
        # Evidence review is gated on the session being READY_FOR_REVIEW, so the
        # session is walked there through legal transitions only. A failed run is
        # reviewable too: the human decides on the failure, not the substrate.
        self._advance_session_to_review(run["session_id"], subject_ref)

        succeeded = outcome.state == "COMPLETED" and (outcome.exit_code in (None, 0))
        updated = self._store.update_run(
            run_id,
            subject_ref,
            state=RUN_REVIEW if succeeded else RUN_BLOCKED,
            result_state=RESULT_IMPLEMENTED if succeeded else RESULT_BLOCKED,
            execution_state=outcome.state,
            exit_code=outcome.exit_code,
            evidence_refs=(evidence["evidence_id"],),
            artifact_refs=tuple(artifact_refs),
            finalized_at=utc_now(),
        )
        self._emit(
            subject_ref,
            run["session_id"],
            "EVIDENCE_RECORDED",
            {
                "evidence_id": evidence["evidence_id"],
                "state": evidence["state"],
                # Stated on the event so no reader can mistake recording for review.
                "review_required": True,
                "reviewed": False,
            },
            run_id=run_id,
        )
        return {"run": updated, "outcome": outcome.to_dict(), "evidence": evidence}

    # -- recovery ------------------------------------------------------------

    def reconcile(
        self, *, subject_ref: str, session_id: str | None = None, stale_after_seconds: float = 0.0
    ) -> dict[str, Any]:
        """Repair runs left RUNNING by a crash, restart or lost response.

        A run with no ``execution_ref`` never reached the provider: it is marked
        BLOCKED as an interrupted dispatch and is safe to re-dispatch under the
        same idempotency key. A run with a reference is polled; a terminal
        provider state is finalized, and a non-terminal one is left RUNNING
        rather than guessed at.
        """
        sessions = (
            [self._runtime.get_session(session_id, subject_ref)]
            if session_id
            else self._store.list_sessions(subject_ref)
        )
        report: dict[str, Any] = {
            "examined": 0,
            "interrupted": [],
            "finalized": [],
            "still_running": [],
            "terminal": [],
            "errors": [],
        }
        now_epoch = _epoch(utc_now())
        for session in sessions:
            for run in self._store.list_runs(session["session_id"], subject_ref):
                if run.get("state") != RUN_ACTIVE:
                    continue
                report["examined"] += 1
                age = now_epoch - _epoch(str(run.get("created_at") or ""))
                if age < stale_after_seconds:
                    continue
                if not run.get("execution_ref"):
                    updated = self._store.update_run(
                        run["run_id"],
                        subject_ref,
                        state=RUN_BLOCKED,
                        result_state=RESULT_UNRESOLVED,
                        failure_kind="dispatch_interrupted",
                        dispatch_interrupted=True,
                    )
                    report["interrupted"].append(updated["run_id"])
                    self._emit(
                        subject_ref,
                        session["session_id"],
                        "EXECUTION_INTERRUPTED",
                        {"run_id": run["run_id"], "recoverable": True},
                        run_id=run["run_id"],
                    )
                    continue
                try:
                    status = self._provider.poll(_handle_from_run(run))
                except ProviderUnavailable as exc:
                    report["errors"].append({"run_id": run["run_id"], **exc.to_detail()})
                    continue
                if status.state in TERMINAL_EXECUTION_STATES:
                    result = self.finalize(subject_ref=subject_ref, run_id=run["run_id"])
                    report["finalized"].append(
                        {"run_id": run["run_id"], "evidence_id": result["evidence"]["evidence_id"]}
                    )
                else:
                    report["still_running"].append(run["run_id"])
        return report

    # -- internals -----------------------------------------------------------

    def _require_run(self, run_id: str, subject_ref: str) -> dict[str, Any]:
        for session in self._store.list_sessions(subject_ref):
            for run in self._store.list_runs(session["session_id"], subject_ref):
                if run.get("run_id") == run_id:
                    return run
        raise KeyError(f"run '{run_id}' not found for subject")

    def _advance_session_to_review(self, session_id: str, subject_ref: str) -> dict[str, Any]:
        """Walk a session to READY_FOR_REVIEW through legal transitions only.

        The review gate keys off the session state, so an execution that produced
        evidence but left its session AUTHORIZED would be unreviewable. Every
        step goes through ``runtime.transition``, which enforces AEAS legality;
        an illegal step stops the walk rather than forcing a state.
        """
        for target in ("QUEUED", "RUNNING", "CHECKPOINTED", "VERIFYING", "READY_FOR_REVIEW"):
            session = self._runtime.get_session(session_id, subject_ref)
            if session["state"] == "READY_FOR_REVIEW":
                return session
            if session["state"] == target:
                continue
            try:
                self._runtime.transition(session_id, subject_ref, target)
            except BoundaryViolation:
                break
        return self._runtime.get_session(session_id, subject_ref)

    def _require_handle(self, run: dict[str, Any]) -> ExecutionHandle:
        handle = _handle_from_run(run)
        if not handle.execution_ref:
            raise ExecutionRefused(
                f"run '{run['run_id']}' has no provider execution to observe",
                reason="no_execution_ref",
            )
        return handle

    def _persist_artifacts(
        self, run: dict[str, Any], outcome: ExecutionOutcome, subject_ref: str
    ) -> list[str]:
        refs: list[str] = []
        for artifact in outcome.artifacts:
            artifact_id = str(artifact.get("artifact_id") or f"ART-{uuid.uuid4().hex[:12]}")
            record = {
                "artifact_id": artifact_id,
                "subject_ref": subject_ref,
                "session_id": run["session_id"],
                "run_id": run["run_id"],
                "kind": str(artifact.get("kind") or "execution_output"),
                "title": str(artifact.get("title") or "Execution output"),
                "payload": json.dumps(artifact.get("payload") or {}),
                "created_at": utc_now(),
            }
            self._store.save_artifact(record, subject_ref)
            refs.append(artifact_id)
        return refs

    def _record_evidence(
        self,
        run: dict[str, Any],
        outcome: ExecutionOutcome,
        subject_ref: str,
        artifact_refs: list[str],
    ) -> dict[str, Any]:
        raw = outcome.to_dict()
        cleaned, stripped = sanitize_outcome(raw)
        # A provider that returned approval-shaped fields had them stripped at
        # the adapter boundary; the names travel on the outcome so the attempt is
        # recorded rather than silently dropped. A provider that does not strip
        # is caught by the second pass here — defence in depth, not duplication.
        asserted = tuple(outcome.provider_asserted_forbidden_fields) or stripped
        if asserted:
            cleaned["provider_asserted_forbidden_fields"] = list(asserted)
        state = (
            RESULT_IMPLEMENTED
            if cleaned.get("state") == "COMPLETED" and cleaned.get("exit_code") in (None, 0)
            else RESULT_BLOCKED
        )
        evidence = EvidenceRecord(
            evidence_id=f"EVD-{uuid.uuid4().hex[:12]}",
            subject_ref=subject_ref,
            workspace_ref=str(run.get("workspace_ref") or run["session_id"]),
            run_ref=run["run_id"],
            state=state,
            summary=_summary(outcome),
            detail=cleaned,
            timestamp_utc=utc_now(),
            provenance={
                "contract": CONTRACT_ID,
                "provider": run.get("provider") or self._provider.provider_id,
                "execution_ref": outcome.execution_ref,
                "mission_ref": run.get("mission_ref"),
                "repository_ref": run.get("repository_ref"),
                "project_ref": run.get("project_ref"),
                "authorization_ref": run.get("authorization_ref"),
                "idempotency_key": run.get("idempotency_key"),
                "artifact_refs": list(artifact_refs),
                # Review is a human act; nothing here can produce it.
                "review_state": "AWAITING_HUMAN_REVIEW",
            },
        )
        return self._store.save_evidence(evidence)

    def _emit(
        self,
        subject_ref: str,
        session_id: str,
        event_type: str,
        payload: dict[str, Any],
        *,
        run_id: str | None = None,
    ) -> None:
        if self._stream is None:
            return
        record = self._stream.emit(
            session_id=session_id, event_type=event_type, payload=payload, run_id=run_id
        ).to_dict()
        try:
            self._store.append_event(record, subject_ref)
        except Exception:  # noqa: BLE001 - durable append is best-effort
            pass


def _summary(outcome: ExecutionOutcome) -> str:
    if outcome.state == "COMPLETED":
        code = "no exit code" if outcome.exit_code is None else f"exit {outcome.exit_code}"
        files = len(outcome.changed_files)
        return f"provider completed ({code}); {files} changed file(s); awaiting human review"
    return f"provider reported {outcome.state}" + (
        f" ({outcome.failure_kind})" if outcome.failure_kind else ""
    ) + "; awaiting human review"


def _epoch(value: str) -> float:
    from datetime import datetime, timezone

    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return 0.0
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.timestamp()
