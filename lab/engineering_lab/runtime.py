"""EL-01 / EL-02 / EL-10 — the Engineering Lab runtime core.

This is the native Arkadia control plane for agentic engineering work. It ties
together the pieces built in this package:

  * bounded sandbox execution   (``sandbox.py``)
  * agent/session/run models    (``models.py``)
  * live event stream           (``events.py``)
  * durable store               (``store.py``)
  * model gateway               (``gateway.py``)

The canonical loop (directive section 13, EL-10):

  DISCOVER -> PLAN -> EXECUTE -> OBSERVE -> EVIDENCE -> PROPOSE
  -> REVIEW -> AUTHORIZE -> VERIFY -> RECORD

A run stops at the human authorization boundary. The runtime can *prepare* a
change set; it can never merge, deploy, or self-authorize. Authorization is
recorded only when it is human-originated.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from .contracts import (
    BoundaryViolation,
    EvidenceRecord,
    assert_operation_allowed,
    utc_now,
)
from .events import get_event_stream
from .gateway import get_gateway
from .models import (
    AGENT_CAPABILITIES,
    AGENT_ROLES,
    ROLE_CAPABILITIES,
    Agent,
    AgentRun,
    AgentSession,
    AgentToolAccess,
)
from .sandbox import Sandbox, SandboxPolicy
from .store import get_store
from .bounded_test_execution import (
    TEST_OPERATION,
    configured_timeout_seconds,
    resolve_test_command,
)

#: The canonical C09 loop stages, surfaced by the operational view (EL-10).
CANONICAL_LOOP: tuple[str, ...] = (
    "DISCOVER",
    "PLAN",
    "EXECUTE",
    "OBSERVE",
    "EVIDENCE",
    "PROPOSE",
    "REVIEW",
    "AUTHORIZE",
    "VERIFY",
    "RECORD",
)

#: Concrete sandbox operation kinds a bounded task may request.
READ_OPERATIONS: frozenset[str] = frozenset({"read", "list", "run", "git_status"})
WRITE_OPERATIONS: frozenset[str] = frozenset({"write"})
#: P0.4 — containerized test execution. Its own set (not READ, not WRITE)
#: because it is neither: it runs code, but only inside the digest-pinned,
#: network-disabled container boundary and only when the linked human
#: authorization names ``test``. It never widens the L1 terminal grammar.
TEST_OPERATIONS: frozenset[str] = frozenset({TEST_OPERATION})

#: AO-006 — the retry policy the substrate actually applies, published on every
#: run so a surface can render "retryable" as a decision with a named rule
#: instead of a guess.
#:
#: Retryability is *computed from the state machine*, not asserted. A run is
#: retryable only when the session can legally reach a state that
#: ``execute_bounded_task`` accepts (``AUTHORIZED`` or ``QUEUED``). Measured on
#: this revision, ``REVISION_REQUIRED`` can reach ``RUNNING`` but never
#: ``AUTHORIZED``/``QUEUED``, so no run is currently retryable — and the policy
#: string says exactly that rather than promising a retry the API would refuse.
#: When a re-authorization edge is added to ``LEGAL_TRANSITIONS``, this function
#: starts reporting ``retryable: true`` with no change here.
RETRY_POLICY_REF: str = "AEAS-5/REVISION_REQUIRED"
RETRYABLE_RUN_STATES: frozenset[str] = frozenset({"BLOCKED", "FAILED"})
NON_RETRYABLE_RESULT_STATES: frozenset[str] = frozenset({"BOUNDARY_REFUSED"})
#: The session states ``execute_bounded_task`` accepts. Kept beside the policy so
#: the two cannot drift: the retry decision is derived from this set.
EXECUTABLE_SESSION_STATES: frozenset[str] = frozenset({"AUTHORIZED", "QUEUED"})


def authorization_is_usable(authorization: dict[str, Any]) -> bool:
    """A grant is usable only while unrevoked, unexpired and unconsumed.

    Module level so every consumer of ``el_authorizations`` — the Lab dispatch
    gate and the PR-review publish path — applies one expiry rule instead of
    two copies that can drift.
    """
    if authorization.get("revoked_at"):
        return False
    if authorization.get("consumed_at"):
        return False
    created_at = authorization.get("created_at")
    duration = authorization.get("duration_minutes")
    if created_at and duration is not None:
        try:
            created = datetime.fromisoformat(str(created_at).replace("Z", "+00:00"))
        except ValueError:
            return False
        if created.tzinfo is None:
            created = created.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) > created + timedelta(minutes=int(duration)):
            return False
    return True


def _reachable_states(start: str) -> set[str]:
    """Every session state reachable from *start* through legal transitions."""
    from .contracts import LEGAL_TRANSITIONS

    seen: set[str] = {start}
    frontier = [start]
    while frontier:
        current = frontier.pop()
        for nxt in LEGAL_TRANSITIONS.get(current, frozenset()):
            if nxt not in seen:
                seen.add(nxt)
                frontier.append(nxt)
    return seen


def _retry_decision(
    state: str, result_state: str | None, session_state: str | None = None
) -> tuple[bool, str]:
    """Whether the substrate's policy permits another attempt, and why.

    Returns ``(retryable, policy_ref)``. A boundary refusal is never retryable:
    the grant, not the work, is what failed, and a retry would be an attempt to
    widen authority rather than to redo the work.

    When *session_state* is supplied the decision is derived from the state
    machine: a retry is only possible if an executable state is reachable from
    where the session now stands. Without it the decision falls back to the
    run-state rule, which is the weaker claim and is labelled as such.
    """
    if (result_state or "") in NON_RETRYABLE_RESULT_STATES:
        return False, f"{RETRY_POLICY_REF}:boundary-refusal"
    if state not in RETRYABLE_RUN_STATES:
        return False, f"{RETRY_POLICY_REF}:terminal"
    if session_state is None:
        return True, f"{RETRY_POLICY_REF}:run-state-only"
    if _reachable_states(session_state) & EXECUTABLE_SESSION_STATES:
        return True, RETRY_POLICY_REF
    return False, f"{RETRY_POLICY_REF}:no-reauthorization-path"


def _subtask_records(
    operations: tuple["BoundedOperation", ...],
    observations: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], ...]:
    """The run's real decomposition: one subtask per bounded operation.

    The decomposition is the task's own operation set — the substrate never
    invents a plan. When observations are supplied (after execution) each
    subtask carries the state that operation actually reached; before execution
    every subtask is ``PENDING``, which is a distinct state from "succeeded".
    """
    observed = observations or []
    records: list[dict[str, Any]] = []
    for index, op in enumerate(operations):
        record: dict[str, Any] = {
            "id": f"SUB-{index + 1}",
            "index": index,
            "kind": op.kind,
            "target": op.target,
            "description": op.description,
            "state": "PENDING",
        }
        if index < len(observed):
            result = observed[index] or {}
            if result.get("error"):
                record["state"] = "FAILED"
            elif result.get("ok"):
                record["state"] = "SUCCEEDED"
            else:
                record["state"] = "UNKNOWN"
        records.append(record)
    return tuple(records)


@dataclass(frozen=True)
class BoundedOperation:
    """One inspectable operation inside a bounded task."""

    kind: str  # read | list | run | write | git_status | test
    target: str = ""
    argv: tuple[str, ...] = ()
    content: str = ""
    description: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "target": self.target,
            "argv": list(self.argv),
            "description": self.description,
            "has_content": bool(self.content),
        }


@dataclass(frozen=True)
class BoundedTask:
    """A bounded objective with an explicit operation set and evidence recipe.

    This is the AEAS "Move" made concrete and inspectable.
    """

    objective: str
    operations: tuple[BoundedOperation, ...] = ()
    acceptance: tuple[str, ...] = ()
    requires_write: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "objective": self.objective,
            "operations": [o.to_dict() for o in self.operations],
            "acceptance": list(self.acceptance),
            "requires_write": self.requires_write,
        }


#: The sandbox operation token(s) each agent capability reaches. A capability
#: that is absent (or not in the role ceiling) grants no operation of that kind.
CAPABILITY_OPERATIONS: dict[str, tuple[str, ...]] = {
    "READ": ("read", "list"),
    "EDIT": ("read", "list", "candidate_write"),
    "PROPOSE": ("candidate_write",),
    "RUN": ("run",),
    "OBSERVE": ("git_status",),
}

#: Operation token -> the loop tool(s) that expose it. Read-only git
#: observation (status and diff) share one authorization token.
OPERATION_TOOLS: dict[str, tuple[str, ...]] = {
    "list": ("filesystem.list",),
    "read": ("filesystem.read",),
    "candidate_write": ("filesystem.propose_edit",),
    "run": ("terminal.run",),
    "git_status": ("git.status", "git.diff"),
}

_ALL_LOOP_TOOLS: tuple[str, ...] = (
    "filesystem.list", "filesystem.read", "filesystem.propose_edit",
    "terminal.run", "git.status", "git.diff",
)


def _capability_operations(capabilities: tuple[str, ...]) -> set[str]:
    ops: set[str] = set()
    for capability in capabilities:
        ops.update(CAPABILITY_OPERATIONS.get(capability, ()))
    return ops


#: Inverse of OPERATION_TOOLS: which authorized operation a tool belongs to.
#: Built from the same mapping so the two directions cannot disagree — adding a
#: tool to OPERATION_TOOLS automatically gives the per-call dispatch guard the
#: operation to authorize.
TOOL_OPERATIONS: dict[str, str] = {
    tool: operation
    for operation, tools in OPERATION_TOOLS.items()
    for tool in tools
}


def _tool_operation_kind(tool_name: str) -> str | None:
    """The authorization operation a tool call requires, or None if unknown.

    ``None`` means the name is not a registered tool, so no execution can occur
    and there is nothing to authorize. Every *real* tool resolves to an
    operation, which is what makes the per-call guard total: there is no tool
    the loop can invoke that the guard has no opinion about.
    """
    return TOOL_OPERATIONS.get(tool_name)


def effective_tools(
    *,
    capabilities: tuple[str, ...],
    agent_tools: tuple[str, ...],
    authorization_operations: set[str] | None,
) -> tuple[str, ...]:
    """Derive the effective tool set as the intersection of three layers.

        capability ceiling ∩ agent tool envelope ∩ human authorization

    ``authorization_operations`` of ``None`` means no authorization was linked.
    Per this function's own contract that is the *empty* set, not "unrestricted":
    a consequential run with no linked authorization yields no tools. The
    intersection is therefore always applied, so a missing grant can never
    widen the envelope.
    """
    allowed = _capability_operations(capabilities) & set(agent_tools)
    allowed &= set(authorization_operations or ())
    return tuple(
        tool for op, tools in OPERATION_TOOLS.items() if op in allowed for tool in tools
    )


class EngineeringLabRuntime:
    """The native Arkadia Engineering Lab runtime.

    Agents are workers. This runtime orchestrates them inside bounded sandboxes
    and records evidence. It does not hold authority.
    """

    def __init__(self, *, store: Any | None = None, stream: Any | None = None) -> None:
        self._store = store or get_store()
        self._stream = stream or get_event_stream()
        self._sandboxes: dict[str, Sandbox] = {}

    # -- EL-09: agent deployment ---------------------------------------------

    def register_agent(
        self,
        *,
        subject_ref: str,
        role: str,
        display_name: str = "",
        capabilities: tuple[str, ...] | None = None,
        write_allowed: bool = False,
        model_ref: str | None = None,
    ) -> dict[str, Any]:
        """Deploy a bounded agent. No deployed agent receives implicit authority."""
        if role not in AGENT_ROLES:
            raise ValueError(f"unknown agent role '{role}'")
        caps = capabilities if capabilities is not None else ROLE_CAPABILITIES[role]
        for cap in caps:
            if cap not in AGENT_CAPABILITIES:
                raise ValueError(f"unknown capability '{cap}'")
            # A capability may not exceed the role's declared ceiling.
            if cap not in ROLE_CAPABILITIES[role]:
                raise BoundaryViolation(
                    f"capability '{cap}' exceeds the ceiling for role '{role}'"
                )
        agent = Agent(
            agent_id=f"AGT-{uuid.uuid4().hex[:12]}",
            role=role,
            display_name=display_name or f"{role.title()} agent",
            capabilities=tuple(caps),
            tool_access=AgentToolAccess(
                tools=("read", "list")
                + (("candidate_write",) if ("EDIT" in caps or "PROPOSE" in caps) else ())
                + (("run",) if "RUN" in caps else ())
                + (("git_status",) if "OBSERVE" in caps else ())
                + (("write",) if write_allowed else ()),
                write_allowed=write_allowed,
            ),
            model_ref=model_ref,
        )
        record = agent.to_dict()
        record["subject_ref"] = subject_ref
        self._store.save_agent(record)
        return record

    # -- EL-01: sessions ------------------------------------------------------

    def open_session(
        self,
        *,
        subject_ref: str,
        workspace_ref: str,
        agent_id: str,
        objective: str,
        repository_ref: str | None = None,
        project_ref: str | None = None,
        authorization_ref: str | None = None,
    ) -> dict[str, Any]:
        """Open a bounded session.

        The session is created ``PROPOSED``. If a human-originated
        authorization is supplied and valid for this scope it becomes
        ``AUTHORIZED`` — otherwise it stays ``PROPOSED`` and cannot execute.
        """
        if not subject_ref or not workspace_ref:
            raise ValueError("subject_ref and workspace_ref are required")
        state = "PROPOSED"
        resolved_auth = None
        if authorization_ref:
            auth = self._store.get_authorization(authorization_ref, subject_ref)
            if auth is None:
                raise BoundaryViolation(
                    f"authorization '{authorization_ref}' not found; cannot authorize session"
                )
            resolved_auth = authorization_ref
            state = "AUTHORIZED"
        session = AgentSession(
            session_id=f"SES-{uuid.uuid4().hex[:12]}",
            subject_ref=subject_ref,
            workspace_ref=workspace_ref,
            agent_id=agent_id,
            state=state,
            objective=objective,
            repository_ref=repository_ref,
            project_ref=project_ref,
            authorization_ref=resolved_auth,
        )
        self._store.create_session(session)
        self._emit(
            subject_ref,
            session.session_id,
            "SESSION_CREATED",
            {"objective": objective, "state": state},
        )
        return self.get_session(session.session_id, subject_ref)

    def record_authorization(
        self,
        *,
        subject_ref: str,
        scope_ref: str,
        operations_allowed: tuple[str, ...],
        duration_minutes: int = 60,
        merge: bool = False,
        production: bool = False,
        delegation_id: str | None = None,
        delegation_epoch: int | None = None,
    ) -> dict[str, Any]:
        """Record a human-originated authorization for a bounded scope.

        The substrate cannot originate authority; ``originated_by`` is fixed to
        ``human`` and the store rejects anything else. Merge and production are
        human-only and are recorded as prohibited.

        ``delegation_id`` / ``delegation_epoch`` link the grant to an executive
        delegation (Gate 2). When present, the dispatch gate re-reads that
        delegation and refuses if it is revoked, suspended, expired, missing or
        superseded — the same contract Weaver enforces. When absent the grant is
        a plain human authorization and the delegation check is a no-op.
        """
        record = {
            "authorization_id": f"AUTH-{uuid.uuid4().hex[:12]}",
            "originated_by": "human",
            "scope_ref": scope_ref,
            "operations_allowed": list(operations_allowed),
            "duration_minutes": duration_minutes,
            "merge": False if not merge else "PROHIBITED_TO_SUBSTRATE",
            "production": False if not production else "PROHIBITED_TO_SUBSTRATE",
            "merge_prohibited": True,
            "production_prohibited": True,
            "delegation_id": delegation_id,
            "delegation_epoch": delegation_epoch,
            "created_at": utc_now(),
        }
        return self._store.record_authorization(record, subject_ref)

    def get_authorization(self, authorization_ref: str, subject_ref: str) -> dict[str, Any] | None:
        """Resolve an authorization only for its subject; callers must verify its scope."""
        return self._store.get_authorization(authorization_ref, subject_ref)

    def get_session(self, session_id: str, subject_ref: str) -> dict[str, Any]:
        session = self._store.get_session(session_id, subject_ref)
        if session is None:
            raise KeyError(f"session '{session_id}' not found for subject")
        return session

    def transition(self, session_id: str, subject_ref: str, target: str) -> dict[str, Any]:
        """Transition a session, enforcing AEAS section 5 legality."""
        updated = self._store.transition_session(session_id, subject_ref, target)
        self._emit(
            subject_ref, session_id, "SESSION_TRANSITION", {"state": target}
        )
        return updated

    # -- EL-02 / EL-10: bounded execution ------------------------------------

    def execute_bounded_task(
        self,
        *,
        subject_ref: str,
        session_id: str,
        task: BoundedTask,
        sandbox_policy: SandboxPolicy | None = None,
        sandbox_factory: Callable[..., Any] | None = None,
    ) -> dict[str, Any]:
        """Execute one bounded Move and stop at the human review boundary.

        Stages implemented: PLAN -> EXECUTE -> OBSERVE -> EVIDENCE -> PROPOSE.
        The run ends ``READY_FOR_REVIEW``. It never merges, deploys, or
        self-authorizes.
        """
        session = self.get_session(session_id, subject_ref)
        if session["state"] not in ("AUTHORIZED", "QUEUED"):
            raise BoundaryViolation(
                f"session must be AUTHORIZED or QUEUED to execute "
                f"(currently {session['state']}); SESSION != AUTHORIZATION"
            )
        authorization_ops = self._authorization_operations(session, subject_ref)
        for op in task.operations:
            if op.kind in WRITE_OPERATIONS and not task.requires_write:
                raise BoundaryViolation(
                    "write operation present but task.requires_write is False"
                )
            if op.kind not in READ_OPERATIONS | WRITE_OPERATIONS | TEST_OPERATIONS:
                raise BoundaryViolation(f"unknown operation kind '{op.kind}'")
            # Dispatch-point scope enforcement. Every consequential operation
            # (write, run, test) must be named by a usable, session-scoped
            # human authorization. This runs for every operation on this path,
            # so a missing or empty grant refuses instead of widening.
            if op.kind in WRITE_OPERATIONS | TEST_OPERATIONS or op.kind in {"run", "git_status"}:
                self._require_authorization_for(session, subject_ref, op.kind)
            if op.kind in TEST_OPERATIONS:
                # P0.4 — refuse before a run record exists, so a refusal is a
                # refusal rather than a failed attempt in the evidence trail.
                # (1) container-only: there is no host fallback by design.
                if sandbox_policy is None or not sandbox_policy.containerized:
                    raise BoundaryViolation(
                        "test execution requires the containerized project "
                        "boundary; host execution is refused"
                    )
                # (2) bound approval: the linked human authorization must name
                # this operation. No authorization record -> fail closed.
                if authorization_ops is None or TEST_OPERATION not in authorization_ops:
                    raise BoundaryViolation(
                        "the linked human authorization does not permit 'test'; "
                        "record an authorization that names it"
                    )
                # (3) the command is server-pinned and the selector validated
                # now, before anything is planned or executed.
                resolve_test_command(op.target)

        agent = self._find_agent(subject_ref, session["agent_id"])
        run_id = f"RUN-{uuid.uuid4().hex[:12]}"

        # AO-006 — publish the run's real position in the session chain and its
        # real decomposition. A session is a sequential chain, so the dependency
        # edge is the previous run in this session, not an inferred timestamp
        # ordering. The attempt number counts prior runs of the same objective.
        prior_runs = self._store.list_runs(session_id, subject_ref)
        depends_on = (prior_runs[-1]["run_id"],) if prior_runs else ()
        attempt = 1 + sum(
            1 for r in prior_runs if r.get("objective") == task.objective
        )

        # --- PLAN ------------------------------------------------------------
        plan = {
            "task": task.to_dict(),
            "sandbox_policy": self._policy_view(sandbox_policy),
            "forbidden": ["merge", "production_deploy", "self_authorize"],
            "loop_stage": "PLAN",
        }
        run = AgentRun(
            run_id=run_id,
            session_id=session_id,
            agent_id=session["agent_id"],
            state="RUNNING",
            objective=task.objective,
            subject_ref=subject_ref,
            plan=plan,
            depends_on=depends_on,
            subtasks=_subtask_records(task.operations),
            attempt=attempt,
        )
        self._store.create_run(run)
        self._emit(subject_ref, session_id, "PLAN_PRODUCED", plan, run_id=run_id)

        # --- EXECUTE / OBSERVE ----------------------------------------------
        policy = sandbox_policy or SandboxPolicy(
            root=self._default_workspace_root(),
            write_allowed=task.requires_write and agent.get("tool_access", {}).get("write_allowed", False),
            command_allowlist=("git",),
            enforce_git_read_only=True,
            enforce_command_grammar=True,
        )
        if sandbox_policy is not None:
            policy = replace(policy, enforce_git_read_only=True,
                             enforce_command_grammar=True)
        try:
            sandbox = (
                sandbox_factory(run_id=run_id, session=session, policy=policy)
                if sandbox_factory is not None
                else Sandbox(policy)
            )
        except Exception as exc:
            failure_kind = str(getattr(exc, "failure_kind", "") or "sandbox_unavailable")
            failure_detail = (
                exc.to_detail()
                if callable(getattr(exc, "to_detail", None))
                else {"failure_kind": failure_kind, "message": str(exc)[:400]}
            )
            self._store.update_run(
                run_id, subject_ref, state="BLOCKED", result_state="BLOCKED"
            )
            self._emit(
                subject_ref, session_id, "BLOCKED",
                {"reason": f"sandbox unavailable: {exc}", "failure_kind": failure_kind},
                run_id=run_id,
            )
            blocked = EvidenceRecord(
                evidence_id=f"EVD-{uuid.uuid4().hex[:12]}",
                subject_ref=subject_ref,
                workspace_ref=session["workspace_ref"],
                run_ref=run_id,
                state="BLOCKED",
                summary=f"bounded task blocked before execution: {exc}",
                detail={
                    "observations": [],
                    "failure": failure_detail,
                    "loop_stages_completed": ["PLAN"],
                },
                timestamp_utc=utc_now(),
                provenance={
                    "session_id": session_id,
                    "project_ref": session.get("project_ref"),
                    "agent_id": session["agent_id"],
                    "authorization_ref": session.get("authorization_ref"),
                    "sandbox_root": str(getattr(policy, "root", "default")),
                    "failure_kind": failure_kind,
                },
            )
            self._store.save_evidence(blocked)
            self._emit(
                subject_ref, session_id, "EVIDENCE_RECORDED",
                {"evidence_id": blocked.evidence_id, "state": "BLOCKED"}, run_id=run_id,
            )
            return self._finish(
                subject_ref, session_id, run_id, state="BLOCKED",
                result_state="BLOCKED", observations=[],
                summary=f"sandbox unavailable: {exc}",
                evidence_refs=(blocked.evidence_id,),
                failure_kind=failure_kind,
                # A worker preflight failure is a failed attempt, not a
                # consumed authorization. Keep the session AUTHORIZED so the
                # same mission can be retried after the worker recovers.
                transition_session=not (
                    failure_kind.startswith("worker_") or failure_kind == "snapshot_invalid"
                ),
            )

        observations: list[dict[str, Any]] = []
        artifacts: list[dict[str, Any]] = []
        for op in task.operations:
            # Re-resolve the grant at each consequential dispatch. The pre-flight
            # loop above proved the grant was usable when the run started; a
            # grant revoked, expired, or consumed *during* the run must stop the
            # remaining operations, so authorization is never a start-only check.
            if op.kind in WRITE_OPERATIONS | TEST_OPERATIONS or op.kind in {"run", "git_status"}:
                self._recheck_authorization_for(session, subject_ref, op.kind)
            try:
                observed = self._run_operation(sandbox, op)
            except Exception as exc:
                observed = {"kind": op.kind, "ok": False, "error": str(exc)}
            observations.append(observed)
            self._emit(
                subject_ref, session_id, "SANDBOX_OPERATION",
                {"kind": op.kind, "ok": observed.get("ok", False)}, run_id=run_id,
            )

        # --- EVIDENCE / PROPOSE ---------------------------------------------
        evidence_state = "IMPLEMENTED" if observations and all(
            o.get("ok") for o in observations
        ) else ("BLOCKED" if any(o.get("error") for o in observations) else "NOT_ATTEMPTED")

        if task.requires_write:
            artifact = self._capture_artifact(
                subject_ref, session_id, run_id, "diff",
                f"Proposed change set — {task.objective}",
                {"observations": observations, "note": "prepared, not applied to repository"},
            )
            artifacts.append(artifact)

        evidence = EvidenceRecord(
            evidence_id=f"EVD-{uuid.uuid4().hex[:12]}",
            subject_ref=subject_ref,
            workspace_ref=session["workspace_ref"],
            run_ref=run_id,
            state=evidence_state,
            summary=f"bounded task executed: {task.objective}",
            detail={
                "observations": observations,
                "acceptance": list(task.acceptance),
                "artifact_refs": [a["artifact_id"] for a in artifacts],
                "loop_stages_completed": ["PLAN", "EXECUTE", "OBSERVE", "EVIDENCE", "PROPOSE"],
            },
            timestamp_utc=utc_now(),
            provenance={
                "session_id": session_id,
                "project_ref": session.get("project_ref"),
                "agent_id": session["agent_id"],
                "authorization_ref": session.get("authorization_ref"),
                "sandbox_root": str(sandbox.root),
                **(
                    {"isolated_runtime": sandbox.provenance()}
                    if callable(getattr(sandbox, "provenance", None))
                    else {}
                ),
            },
        )
        self._store.save_evidence(evidence)
        self._emit(
            subject_ref, session_id, "EVIDENCE_RECORDED",
            {"evidence_id": evidence.evidence_id, "state": evidence_state}, run_id=run_id,
        )
        self._emit(
            subject_ref, session_id, "PROPOSAL_PREPARED",
            {"artifact_refs": [a["artifact_id"] for a in artifacts]}, run_id=run_id,
        )
        self._emit(
            subject_ref, session_id, "AUTHORIZATION_REQUIRED",
            {"note": "human review required; the substrate does not merge or deploy"},
            run_id=run_id,
        )

        return self._finish(
            subject_ref, session_id, run_id,
            state="VERIFYING", result_state=evidence_state,
            observations=observations,
            summary=f"bounded task reached review boundary: {task.objective}",
            evidence_refs=(evidence.evidence_id,),
            artifact_refs=tuple(a["artifact_id"] for a in artifacts),
            subtasks=_subtask_records(task.operations, observations),
        )

    # -- EL-10: operational surface ------------------------------------------

    def execute_agent_loop(
        self,
        *,
        subject_ref: str,
        session_id: str,
        objective: str,
        provider: str = "ollama",
        model: str | None = None,
        sandbox_policy: SandboxPolicy | None = None,
        max_turns: int = 8,
        require_human_on_terminate: bool = True,
    ) -> dict[str, Any]:
        """GATE L1: run the native agent loop inside a governed Lab session.

        Read-only by construction: the granted tool set contains no mutation
        tool, so the loop cannot edit, commit, or push. On termination the run
        ends ``READY_FOR_REVIEW`` — never COMPLETED, never merged. Consequential
        repository mutation is GATE L2 and must cross PassSpec -> K15 -> K3.
        """
        from .agent_loop import AgentLoop
        from .gateway import get_gateway
        from .tools import ToolRegistry

        session = self.get_session(session_id, subject_ref)
        if session["state"] not in ("AUTHORIZED", "QUEUED"):
            raise BoundaryViolation(
                f"session must be AUTHORIZED or QUEUED to execute "
                f"(currently {session['state']}); SESSION != AUTHORIZATION"
            )
        agent = self._find_agent(subject_ref, session["agent_id"])
        tool_access = agent.get("tool_access", {}) or {}
        capabilities = tuple(agent.get("capabilities", ()))

        # Effective tools = capability ceiling ∩ agent tool envelope ∩ human
        # authorization. CAPABILITY is not AUTHORIZATION: the session must be
        # AUTHORIZED above, its authorization record bounds the operations, and
        # the sandbox policy is the final layer. A session with no linked
        # authorization yields no tools. A revoked, expired or consumed grant
        # resolves to no operations, so it also yields no tools.
        authorization_ops = self._authorization_operations(session, subject_ref)
        effective = effective_tools(
            capabilities=capabilities,
            agent_tools=tuple(tool_access.get("tools") or ()),
            authorization_operations=authorization_ops,
        )

        policy = sandbox_policy or SandboxPolicy(
            root=self._default_workspace_root(),
            write_allowed=False,
            command_allowlist=("git",),
            enforce_git_read_only=True,
            enforce_command_grammar=True,
        )
        if sandbox_policy is not None:
            policy = replace(policy, enforce_git_read_only=True,
                             enforce_command_grammar=True)
        try:
            sandbox = Sandbox(policy)
        except Exception as exc:
            run_id = f"RUN-{uuid.uuid4().hex[:12]}"
            run = AgentRun(run_id, session_id, session["agent_id"], "BLOCKED",
                           objective, subject_ref, plan={"loop_stage": "PLAN"})
            self._store.create_run(run)
            return self._finish(subject_ref, session_id, run_id, state="BLOCKED",
                                result_state="BLOCKED", observations=[],
                                summary=f"sandbox unavailable: {exc}")

        run_id = f"RUN-{uuid.uuid4().hex[:12]}"
        prior_runs = self._store.list_runs(session_id, subject_ref)
        run = AgentRun(
            run_id, session_id, session["agent_id"], "RUNNING", objective, subject_ref,
            plan={"loop_stage": "MODEL", "objective": objective,
                  "provider": provider, "model": model or "(selected)",
                  "effective_tools": list(effective)},
            depends_on=(prior_runs[-1]["run_id"],) if prior_runs else (),
            attempt=1 + sum(1 for r in prior_runs if r.get("objective") == objective),
        )
        self._store.create_run(run)
        self._emit(subject_ref, session_id, "RUN_STARTED",
                   {"objective": objective, "provider": provider,
                    "effective_tools": list(effective)}, run_id=run_id)

        # The loop's tool registry is bound to the delegation-aware dispatch
        # guard. `granted=effective` bounds *which* tools exist; the guard
        # decides, at the moment each one is invoked, whether the executive
        # delegation that authorizes the run still permits it. Both are needed:
        # the envelope is derived once, but authority can be withdrawn between
        # two turns of the same run.
        registry = ToolRegistry(
            sandbox, granted=effective,
            dispatch_guard=self._agent_loop_dispatch_guard(session, subject_ref),
        )
        gateway = get_gateway()
        descriptor = gateway.describe(provider)
        selection = gateway.select(preferred=provider)

        def on_event(event_type: str, payload: dict[str, Any]) -> None:
            self._emit(subject_ref, session_id, event_type, payload, run_id=run_id)

        loop = AgentLoop(gateway=gateway, tools=registry, provider=provider,
                         model=model or descriptor.model, max_turns=max_turns)
        result = loop.run(objective=objective, on_event=on_event)

        observations = [t.observation for t in result.turns if t.observation]
        result_state = {
            "DONE": "IMPLEMENTED",
            "BLOCKED": "BLOCKED",
            "ERROR": "BLOCKED",
            "HUMAN_AUTHORIZATION_REQUIRED": "BLOCKED",
        }.get(result.state, "BLOCKED")

        evidence = EvidenceRecord(
            evidence_id=f"EVD-{uuid.uuid4().hex[:12]}",
            subject_ref=subject_ref,
            workspace_ref=session["workspace_ref"],
            run_ref=run_id,
            state=result_state,
            summary=f"agent loop terminated {result.state}: {result.reason or 'model completed'}",
            detail={"loop": result.to_dict(), "model_selection": selection.to_dict(),
                    "descriptor": descriptor.to_dict()},
            timestamp_utc=utc_now(),
            provenance={"provider": provider, "model": descriptor.model,
                        "tool_count": len(registry.available()),
                        "effective_tools": list(effective),
                        "mutating_tools": [t["name"] for t in registry.available() if t["mutating"]]},
        )
        self._store.save_evidence(evidence)
        self._emit(subject_ref, session_id, "EVIDENCE_RECORDED",
                   {"evidence_id": evidence.evidence_id, "state": result_state}, run_id=run_id)

        terminal_state = "READY_FOR_REVIEW" if result.state == "DONE" else "BLOCKED"
        if require_human_on_terminate and result.state == "DONE":
            self._emit(subject_ref, session_id, "AUTHORIZATION_REQUIRED",
                       {"run_id": run_id, "reason": "loop terminated DONE"}, run_id=run_id)

        return self._finish(
            subject_ref, session_id, run_id,
            state="VERIFYING" if terminal_state != "BLOCKED" else "BLOCKED",
            result_state=result_state, observations=observations,
            summary=f"agent loop {result.state}",
            evidence_refs=(evidence.evidence_id,),
        ) | {
            "loop_state": result.state,
            # P0.5: the dispatch outcome must be legible to the caller without
            # digging through evidence — *why* a run stopped (e.g. no inference
            # adapter) is the difference between an honest UNAVAILABLE and an
            # opaque failure.
            "loop_reason": result.reason,
            # The tool envelope actually granted, so an authorization's effect
            # on this run is observable rather than assumed.
            "effective_tools": list(effective),
            "provider": provider,
            "model": descriptor.model,
            "turns": [t.to_dict() for t in result.turns],
        }

    def review_evidence(
        self,
        session_id: str,
        evidence_id: str,
        subject_ref: str,
        decision: str,
        rationale: str = "",
    ) -> dict[str, Any]:
        """Record an authenticated human review of evidence for this session.

        Evidence review is deliberately separate from session acceptance and
        grants no execution, repository, merge, or deployment authority.
        """
        if decision not in {"APPROVED", "REJECTED"}:
            raise ValueError("decision must be APPROVED or REJECTED")
        session = self.get_session(session_id, subject_ref)
        if session is None:
            raise KeyError(f"session '{session_id}' not found for subject")
        if session.get("state") != "READY_FOR_REVIEW":
            raise BoundaryViolation("evidence can only be reviewed at READY_FOR_REVIEW")
        runs = self._store.list_runs(session_id, subject_ref)
        run_ids = {run.get("run_id") for run in runs}
        evidence = next(
            (
                item for item in self._store.list_evidence(subject_ref)
                if item.get("evidence_id") == evidence_id
            ),
            None,
        )
        if evidence is None or evidence.get("run_ref") not in run_ids:
            raise KeyError(f"evidence '{evidence_id}' not found in this session")
        return self._store.record_evidence_review(
            evidence_id=evidence_id,
            subject_ref=subject_ref,
            session_id=session_id,
            decision=decision,
            rationale=rationale,
        )

    def session_view(self, session_id: str, subject_ref: str) -> dict[str, Any]:
        """Full inspectable state of one session (EL-10 'what is happening')."""
        session = self.get_session(session_id, subject_ref)
        agent = self._find_agent(subject_ref, session["agent_id"])
        runs = self._store.list_runs(session_id, subject_ref)
        events = self._store.list_events(session_id, subject_ref)
        evidence = self._store.list_evidence(subject_ref)
        evidence = [e for e in evidence if e.get("run_ref") in {r["run_id"] for r in runs}]
        artifacts = self._store.list_artifacts(subject_ref, session_id)
        return {
            "session": session,
            "agent": agent,
            "runs": runs,
            "events": events,
            "evidence": evidence,
            "artifacts": artifacts,
            "loop": list(CANONICAL_LOOP),
            "reached_review_boundary": session["state"] in (
                "READY_FOR_REVIEW", "VERIFYING", "REVISION_REQUIRED"
            ),
            "human_decision_required": session["state"] in (
                "READY_FOR_REVIEW", "VERIFYING"
            ),
        }

    def overview(self, subject_ref: str) -> dict[str, Any]:
        """Top-level Lab overview for the C09 operational surface (EL-10)."""
        sessions = self._store.list_sessions(subject_ref)
        return {
            "sessions": sessions,
            "agents": self._store.list_agents(subject_ref),
            "automations": self._store.list_automations(subject_ref),
            "loop": list(CANONICAL_LOOP),
            "gateway": get_gateway().to_dict(),
            "counts": {
                "sessions": len(sessions),
                "active": sum(
                    1
                    for s in sessions
                    if s["state"] in ("AUTHORIZED", "QUEUED", "RUNNING", "VERIFYING")
                ),
                "awaiting_human": sum(
                    1 for s in sessions if s["state"] in ("READY_FOR_REVIEW", "VERIFYING")
                ),
            },
            "authority": {
                "lab_authority_ceiling": 2,
                "autonomous_merge": False,
                "autonomous_deploy": False,
                "human_authorization_required": True,
            },
        }

    # -- internals ------------------------------------------------------------

    def _find_agent(self, subject_ref: str, agent_id: str) -> dict[str, Any]:
        for agent in self._store.list_agents(subject_ref):
            if agent["agent_id"] == agent_id:
                return agent
        raise KeyError(f"agent '{agent_id}' not found for subject")

    def _authorization_operations(
        self, session: dict[str, Any], subject_ref: str
    ) -> set[str] | None:
        """The operations the linked human authorization permits.

        ``None`` means there is no *usable* authorization record — callers must
        treat that as the empty set for a consequential operation, never as
        "unrestricted". A record that is revoked, expired, or already consumed
        is not usable and therefore also yields ``None``.
        """
        authorization_ref = session.get("authorization_ref")
        if not authorization_ref:
            return None
        authorization = self._store.get_authorization(authorization_ref, subject_ref)
        if not authorization:
            return None
        if not self._authorization_is_usable(authorization):
            return None
        operations = authorization.get("operations_allowed") or ()
        return set(operations) or None

    @staticmethod
    def _authorization_is_usable(authorization: dict[str, Any]) -> bool:
        """A grant is usable only while unrevoked, unexpired and unconsumed."""
        return authorization_is_usable(authorization)

    def _require_authorization_for(
        self,
        session: dict[str, Any],
        subject_ref: str,
        operation_kind: str,
    ) -> set[str]:
        """Fail closed unless a usable, session-scoped grant names *operation_kind*.

        This is the single dispatch-point gate. It is called for every
        consequential operation on every execution path, so a missing, empty,
        revoked, expired or consumed grant refuses rather than widens.
        """
        authorization_ref = session.get("authorization_ref")
        if not authorization_ref:
            raise BoundaryViolation(
                f"operation '{operation_kind}' requires a linked human "
                "authorization; this session has none"
            )
        authorization = self._store.get_authorization(authorization_ref, subject_ref)
        if not authorization:
            raise BoundaryViolation(
                f"authorization '{authorization_ref}' not found for subject; "
                f"operation '{operation_kind}' refused"
            )
        if not self._authorization_is_usable(authorization):
            raise BoundaryViolation(
                f"authorization '{authorization_ref}' is revoked, expired or "
                f"already consumed; operation '{operation_kind}' refused"
            )
        if authorization.get("scope_ref") != session.get("session_id"):
            raise BoundaryViolation(
                f"authorization '{authorization_ref}' is not scoped to this "
                f"session; operation '{operation_kind}' refused"
            )
        operations = set(authorization.get("operations_allowed") or ())
        if operation_kind not in operations:
            raise BoundaryViolation(
                f"the linked human authorization does not permit "
                f"'{operation_kind}'; record an authorization that names it"
            )
        # ── Gate 2: executive delegation contract ────────────────────────────
        # An authorization linked to an executive delegation is only usable
        # while that delegation is still serviceable. This is the SAME function
        # Weaver's dispatch guard calls, so the two routes cannot drift: a
        # delegation revoked, suspended, expired, missing or superseded refuses
        # here exactly as it does at the Weaver boundary. A grant with no
        # delegation_id is a plain human authorization and this is a no-op.
        #
        # Runs last, after the grant's own checks, so a refusal names the most
        # specific reason available.
        from weaver.authorization_revocation import (
            AuthorizationRevoked,
            assert_delegation_dispatchable,
        )

        try:
            assert_delegation_dispatchable(
                delegation_id=authorization.get("delegation_id"),
                delegation_epoch=authorization.get("delegation_epoch"),
            )
        except AuthorizationRevoked as exc:
            # Re-raised as the Lab's own boundary type so every caller on this
            # route already handles it (the API maps it to 400/409) and the
            # refusal is recorded as a refusal, not an unexpected error.
            raise BoundaryViolation(
                f"executive delegation no longer permits '{operation_kind}': {exc}"
            ) from exc
        return operations

    def require_operation(
        self, session_id: str, subject_ref: str, operation_kind: str
    ) -> set[str]:
        """Fail closed unless this session's human grant names *operation_kind*.

        Public form of the dispatch-point gate for read-only routes that are not
        a bounded task but still require an explicit grant — currently the
        repository observation used for GIT_STATUS. Resolving the session here
        means a missing or foreign session is a ``KeyError`` the caller maps to
        404; every authorization failure is a ``BoundaryViolation``.
        """
        session = self.get_session(session_id, subject_ref)
        return self._require_authorization_for(session, subject_ref, operation_kind)

    def _agent_loop_dispatch_guard(
        self, session: dict[str, Any], subject_ref: str
    ) -> Any:
        """A per-tool-call gate bound to the agent loop's tool boundary.

        ``_authorization_operations`` derives the tool *envelope* once, before
        the run starts. That is a start-of-run decision, and on its own it makes
        authority a snapshot: a delegation revoked after the envelope was
        computed would still let every remaining turn execute, because nothing
        re-reads it. Gate 2 closed that window for ``execute_bounded_task`` and
        the direct ``/n-atlas/run`` route; the native agent loop was the one
        execution surface still deciding authority exactly once.

        This returns a callable that ``ToolRegistry`` invokes immediately
        before every tool call. It re-reads the authorization from the store and
        re-applies the *delegation* contract — status, expiry, credential epoch,
        revocation — through ``assert_delegation_dispatchable``, the same
        function Weaver's dispatch guard calls. It also re-checks that the grant
        itself is still usable, since a grant revoked mid-run must stop the run
        for the same reason.

        Deliberately *not* re-checked here: the grant's ``scope_ref``. That is
        an envelope concern settled when the session was authorized, and
        ``attach_authorization`` refuses to rebind a session once it leaves
        PROPOSED, so the reference cannot be swapped mid-run. The grant's
        *operation naming* IS re-checked (Gate 2c): ``el_authorizations`` stores
        the record as a mutable JSON blob, so ``operations_allowed`` can be
        narrowed after the envelope was computed, and a withdrawal must take
        effect on the next tool call rather than the next run. That check only
        narrows — it can never widen authority.

        Failure is a ``ToolDenied``; the loop ends BLOCKED. Any unexpected
        error also denies, because an authority that cannot be verified is not
        an authority that can be used.
        """
        from .tools import ToolDenied
        from weaver.authorization_revocation import (
            AuthorizationRevoked,
            assert_delegation_dispatchable,
        )

        authorization_ref = session.get("authorization_ref")

        def _guard(tool_name: str) -> None:
            if _tool_operation_kind(tool_name) is None:
                # Not a known tool: nothing can execute, so there is nothing to
                # authorize. invoke() reports the unknown tool itself.
                return
            try:
                authorization = (
                    self._store.get_authorization(authorization_ref, subject_ref)
                    if authorization_ref
                    else None
                )
                if not authorization:
                    raise ToolDenied(
                        f"tool '{tool_name}' denied: no linked authorization",
                        tool_name=tool_name,
                    )
                if not self._authorization_is_usable(authorization):
                    raise ToolDenied(
                        f"tool '{tool_name}' denied: authorization is revoked, "
                        "expired or already consumed",
                        tool_name=tool_name,
                    )
                # ── Gate 2c: the grant's operation naming, re-read per call ──
                # The envelope derived at start is a *ceiling*, not a licence.
                # `el_authorizations` stores the record as a mutable JSON blob,
                # so `operations_allowed` can be narrowed after the envelope was
                # computed. Without this check a human who withdrew an operation
                # mid-run would still see the remaining turns execute it — the
                # withdrawal would only take effect on the *next* run.
                #
                # This only ever narrows: a tool already outside the envelope is
                # refused by `granted` in ToolRegistry, and this refuses a tool
                # the envelope still lists but the grant no longer names. It
                # cannot widen authority, so existing human-authorized execution
                # semantics are preserved, not loosened.
                operation_kind = _tool_operation_kind(tool_name)
                permitted = set(authorization.get("operations_allowed") or ())
                if operation_kind not in permitted:
                    raise ToolDenied(
                        f"tool '{tool_name}' denied: the linked human "
                        f"authorization no longer permits '{operation_kind}'",
                        tool_name=tool_name,
                    )
                assert_delegation_dispatchable(
                    delegation_id=authorization.get("delegation_id"),
                    delegation_epoch=authorization.get("delegation_epoch"),
                )
            except ToolDenied:
                raise
            except AuthorizationRevoked as exc:
                raise ToolDenied(
                    f"tool '{tool_name}' denied: executive delegation no longer "
                    f"permits it: {exc}",
                    tool_name=tool_name,
                ) from exc
            except Exception as exc:  # noqa: BLE001 - unreadable state must deny
                raise ToolDenied(
                    f"tool '{tool_name}' denied: authorization could not be "
                    f"verified ({type(exc).__name__})",
                    tool_name=tool_name,
                ) from exc

        return _guard

    def assert_session_dispatchable(
        self,
        session: dict[str, Any],
        subject_ref: str,
        operation_kind: str,
    ) -> set[str]:
        """Public dispatch gate for routes that execute outside ``execute_*``.

        ``/engineering/n-atlas/run`` drives a model call directly rather than
        going through ``execute_bounded_task``, so it never reached the private
        gate. This exposes the same check — grant usability, session scoping,
        operation naming, and the executive delegation contract — so that route
        is judged by the identical rules instead of a weaker session-state test.
        """
        return self._require_authorization_for(session, subject_ref, operation_kind)

    def _recheck_authorization_for(
        self,
        session: dict[str, Any],
        subject_ref: str,
        operation_kind: str,
    ) -> None:
        """Re-resolve the grant immediately before a consequential dispatch.

        The pre-flight gate deliberately runs before a run record exists, so a
        refusal is a refusal rather than a failed attempt in the evidence trail.
        That alone would make authorization a start-only check: a grant revoked
        mid-run would still let every remaining operation execute. This re-check
        closes that window — it reads the grant's *current* state at the moment
        of dispatch, so revocation, expiry, or consumption recognised after the
        run began refuses the next protected operation.
        """
        self._require_authorization_for(session, subject_ref, operation_kind)

    def _run_operation(self, sandbox: Sandbox, op: BoundedOperation) -> dict[str, Any]:
        if op.kind == "read":
            text = sandbox.read(op.target)
            return {"kind": "read", "target": op.target, "ok": True, "content": text}
        if op.kind == "list":
            entries = sandbox.list(op.target or ".")
            return {"kind": "list", "target": op.target, "ok": True, "entries": entries}
        if op.kind == "run":
            assert_operation_allowed(op.kind)
            result = sandbox.run(list(op.argv))
            return {"kind": "run", "argv": list(op.argv), **result}
        if op.kind == "git_status":
            from .repository import observe_repository

            observation = observe_repository(str(sandbox.root))
            ok = (
                observation.get("repository", {}).get("status") != "unavailable"
                and observation.get("changes", {}).get("status") != "unavailable"
            )
            return {
                "kind": "git_status",
                "target": "",
                "ok": ok,
                "content": json.dumps(observation, indent=2, sort_keys=True),
                "observation": observation,
                **(
                    {"error": observation.get("changes", {}).get("reason") or "git status unavailable"}
                    if not ok
                    else {}
                ),
            }
        if op.kind == "write":
            result = sandbox.write(op.target, op.content)
            return {"kind": "write", **result, "ok": True}
        if op.kind == TEST_OPERATION:
            assert_operation_allowed(op.kind)
            command = resolve_test_command(op.target)
            result = sandbox.run_test(
                command=command, timeout=configured_timeout_seconds()
            )
            if result.get("returncode") not in (None, 0) and not result.get("error"):
                # A test suite that ran and failed is evidence of a failing
                # test, not an unattempted task: carry the exit code so the
                # evidence state can say BLOCKED rather than NOT_ATTEMPTED.
                result = {
                    **result,
                    "error": (
                        f"test command exited with return code "
                        f"{result.get('returncode')}"
                    ),
                }
            return {**result, "target": op.target}
        raise BoundaryViolation(f"unknown operation kind '{op.kind}'")

    def _capture_artifact(
        self,
        subject_ref: str,
        session_id: str,
        run_id: str,
        kind: str,
        title: str,
        content: dict[str, Any],
    ) -> dict[str, Any]:
        artifact = {
            "artifact_id": f"ART-{uuid.uuid4().hex[:12]}",
            "session_id": session_id,
            "run_id": run_id,
            "kind": kind,
            "title": title,
            "content": content,
            "created_at": utc_now(),
        }
        self._store.save_artifact(artifact, subject_ref)
        self._emit(
            subject_ref, session_id, "ARTIFACT_CAPTURED",
            {"artifact_id": artifact["artifact_id"], "kind": kind}, run_id=run_id,
        )
        return artifact

    def _finish(
        self,
        subject_ref: str,
        session_id: str,
        run_id: str,
        *,
        state: str,
        result_state: str,
        observations: list[dict[str, Any]],
        summary: str,
        evidence_refs: tuple[str, ...] = (),
        artifact_refs: tuple[str, ...] = (),
        subtasks: tuple[dict[str, Any], ...] | None = None,
        failure_kind: str | None = None,
        transition_session: bool = True,
    ) -> dict[str, Any]:
        # Advance the session through the canonical AEAS state chain rather than
        # collapsing states. A successful run ends READY_FOR_REVIEW; a failed
        # run ends BLOCKED. Neither is COMPLETED — that is a human act.
        target = "READY_FOR_REVIEW" if state != "BLOCKED" else "BLOCKED"
        if transition_session:
            self._advance(session_id, subject_ref, target)
        # AO-006 / S1 — the retry decision is taken *after* the advance, from the
        # state the session actually reached, so the persisted `retryable` is a
        # fact about where the session now stands rather than a prediction made
        # before the transition. Reading it before `_advance` measured the
        # pre-advance state, which is the wrong side of the transition the
        # decision is about.
        session_after = self._store.get_session(session_id, subject_ref)
        retryable, retry_policy = _retry_decision(
            state, result_state, (session_after or {}).get("state")
        )
        update: dict[str, Any] = {
            "state": state,
            "result_state": result_state,
            "evidence_refs": list(evidence_refs),
            "artifact_refs": list(artifact_refs),
            "retryable": retryable,
            "retry_policy": retry_policy,
        }
        if subtasks is not None:
            update["subtasks"] = [dict(s) for s in subtasks]
        if failure_kind:
            update["failure_kind"] = failure_kind
        self._store.update_run(run_id, subject_ref, **update)
        self._emit(
            subject_ref, session_id, "RUN_FINISHED",
            {"run_id": run_id, "state": state, "result_state": result_state},
            run_id=run_id,
        )
        return {
            "run_id": run_id,
            "session_id": session_id,
            "state": state,
            "result_state": result_state,
            "summary": summary,
            "observations": observations,
            "evidence_refs": list(evidence_refs),
            "artifact_refs": list(artifact_refs),
            "human_decision_required": target == "READY_FOR_REVIEW",
            "merge": False,
            "deploy": False,
            "self_authorized": False,
            **({"failure_kind": failure_kind} if failure_kind else {}),
        }

    def _advance(self, session_id: str, subject_ref: str, target: str) -> dict[str, Any]:
        """Walk a session to *target* through legal intermediates (AEAS section 5).

        Never collapses states: e.g. RUNNING reaches READY_FOR_REVIEW only via
        CHECKPOINTED and VERIFYING.
        """
        from .contracts import LEGAL_TRANSITIONS

        session = self._store.get_session(session_id, subject_ref)
        if session is None:
            raise KeyError(f"session '{session_id}' not found for subject")
        start = session["state"]
        if start == target:
            return session

        # Breadth-first search for a legal path, preferring the shortest.
        queue: list[list[str]] = [[start]]
        seen: set[str] = {start}
        path: list[str] | None = None
        while queue:
            current = queue.pop(0)
            node = current[-1]
            for nxt in sorted(LEGAL_TRANSITIONS.get(node, frozenset())):
                if nxt in seen:
                    continue
                if nxt == target:
                    path = current + [nxt]
                    break
                seen.add(nxt)
                queue.append(current + [nxt])
            if path:
                break
        if path is None:
            raise BoundaryViolation(
                f"no legal transition path {start} -> {target}"
            )
        for nxt in path[1:]:
            self._store.transition_session(session_id, subject_ref, nxt)
            self._emit(subject_ref, session_id, "SESSION_TRANSITION", {"state": nxt})
        updated = self._store.get_session(session_id, subject_ref)
        assert updated is not None
        return updated

    def _emit(
        self,
        subject_ref: str,
        session_id: str,
        event_type: str,
        payload: dict[str, Any],
        run_id: str | None = None,
    ) -> None:
        record = self._stream.emit(
            session_id=session_id, event_type=event_type, payload=payload, run_id=run_id
        ).to_dict()
        try:
            self._store.append_event(record, subject_ref)
        except Exception:
            # The durable append is best-effort; the live event already fired.
            pass

    @staticmethod
    def _default_workspace_root() -> str:
        import os

        return os.environ.get("ENGINEERING_LAB_WORKSPACE_ROOT", ".")

    @staticmethod
    def _policy_view(policy: SandboxPolicy | None) -> dict[str, Any]:
        if policy is None:
            return {"root": "default", "write_allowed": False}
        return {
            "root": policy.root,
            "write_allowed": policy.write_allowed,
            "allow_network": policy.allow_network,
        }


def workspace_root() -> str:
    """The workspace bounded execution (and repository inspection) runs against.

    A single public accessor over the runtime's default so inspection and
    execution cannot drift onto two different roots: the reading an operator
    reviews must be the reading of the tree a run actually touched.
    """
    return EngineeringLabRuntime._default_workspace_root()


_GLOBAL_RUNTIME: EngineeringLabRuntime | None = None


def get_runtime() -> EngineeringLabRuntime:
    global _GLOBAL_RUNTIME
    if _GLOBAL_RUNTIME is None:
        _GLOBAL_RUNTIME = EngineeringLabRuntime()
    return _GLOBAL_RUNTIME
