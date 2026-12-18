"""Builders shared by the governed-execution tests."""
from __future__ import annotations

from typing import Any

from lab.engineering_lab.dispatch import GovernedExecutionDispatch
from lab.engineering_lab.openhands_provider import OpenHandsExecutionProvider
from lab.engineering_lab.runtime import EngineeringLabRuntime

DEFAULT_OPERATIONS: tuple[dict[str, Any], ...] = ({"kind": "test", "target": "pytest"},)


def authorized_session(
    runtime: EngineeringLabRuntime,
    *,
    subject_ref: str,
    operations: tuple[str, ...] = ("read", "test", "write"),
    repository_ref: str | None = "repo-A",
    duration_minutes: int = 60,
    objective: str = "ship the feature",
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """A BUILDER agent, an AUTHORIZED session and its human grant.

    The grant is recorded against the session id and attached afterwards, which
    is the only way to produce a session-scoped grant: the scope needs the id.
    """
    agent = runtime.register_agent(subject_ref=subject_ref, role="BUILDER")
    session = runtime.open_session(
        subject_ref=subject_ref,
        workspace_ref="/tmp/governed-ws",
        agent_id=agent["agent_id"],
        objective=objective,
        repository_ref=repository_ref,
    )
    grant = runtime.record_authorization(
        subject_ref=subject_ref,
        scope_ref=session["session_id"],
        operations_allowed=operations,
        duration_minutes=duration_minutes,
    )
    runtime._store.attach_authorization(
        session["session_id"], subject_ref, grant["authorization_id"]
    )
    runtime.transition(session["session_id"], subject_ref, "AUTHORIZED")
    return agent, runtime.get_session(session["session_id"], subject_ref), grant


def service(
    runtime: EngineeringLabRuntime, fake: Any, **provider_kwargs: Any
) -> GovernedExecutionDispatch:
    provider = OpenHandsExecutionProvider(
        base_url=fake.base_url, token=fake.token, **provider_kwargs
    )
    return GovernedExecutionDispatch(runtime=runtime, provider=provider)


def dispatch_and_settle(
    dispatch: GovernedExecutionDispatch,
    *,
    subject_ref: str,
    session_id: str,
    idempotency_key: str = "mission-1",
    operations: tuple[dict[str, Any], ...] = DEFAULT_OPERATIONS,
    objective: str = "ship the feature",
    max_polls: int = 6,
) -> dict[str, Any]:
    """Dispatch, then poll until the provider reports a terminal state."""
    out = dispatch.dispatch(
        subject_ref=subject_ref,
        session_id=session_id,
        objective=objective,
        operations=operations,
        idempotency_key=idempotency_key,
    )
    run_id = out["run"]["run_id"]
    for _ in range(max_polls):
        state = dispatch.poll(subject_ref=subject_ref, run_id=run_id)["status"]["state"]
        if state in ("COMPLETED", "FAILED", "CANCELLED"):
            break
    out["run_id"] = run_id
    return out
