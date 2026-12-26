"""AOS-05 — governed engineering orchestration.

A durable, auditable state machine that composes the preceding stages:

  * GEO-01 (``lab.engineering_lab.github_observability``) for repository reads;
  * KOR-02 (``knowledge.reliability``) for knowledge context;
  * EXE-04 (``lab.execution.governed_sandbox``) for authorized execution.

It does not grant authority. Every transition is recorded, every approval is
bound to a specific transition and cannot be reused, and the terminal states
are explicit. The system never infers approval from an unrelated action.

Boundary rules:

    PLAN        != AUTHORIZATION
    AUTHORIZED  != EXECUTED
    EXECUTED    != ACCEPTED
    MERGE / DEPLOY REQUIRE HUMAN APPROVAL
"""

from __future__ import annotations

import json
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Mapping

SCHEMA = "arkadia.execution.orchestration/1"

#: The lifecycle state machine. Transitions are the only legal edges.
STATES: tuple[str, ...] = (
    "REQUEST_RECEIVED",
    "CONTEXT_RESOLUTION",
    "AUTHORITY_CHECK",
    "TASK_DECOMPOSITION",
    "PLAN_GENERATION",
    "HUMAN_APPROVAL_REQUIRED",
    "EXECUTION",
    "TESTING",
    "EVIDENCE_COLLECTION",
    "REVIEW",
    "DELIVERABLE_PREPARATION",
    "COMPLETED",
    "BLOCKED",
    "FAILED",
    "CANCELLED",
)

TERMINAL_STATES: frozenset[str] = frozenset({"COMPLETED", "BLOCKED", "FAILED", "CANCELLED"})

TRANSITIONS: dict[str, tuple[str, ...]] = {
    "REQUEST_RECEIVED": ("CONTEXT_RESOLUTION", "CANCELLED", "BLOCKED"),
    "CONTEXT_RESOLUTION": ("AUTHORITY_CHECK", "BLOCKED", "FAILED", "CANCELLED"),
    "AUTHORITY_CHECK": ("TASK_DECOMPOSITION", "HUMAN_APPROVAL_REQUIRED", "BLOCKED", "CANCELLED"),
    "TASK_DECOMPOSITION": ("PLAN_GENERATION", "BLOCKED", "FAILED", "CANCELLED"),
    "PLAN_GENERATION": ("HUMAN_APPROVAL_REQUIRED", "EXECUTION", "BLOCKED", "CANCELLED"),
    "HUMAN_APPROVAL_REQUIRED": ("EXECUTION", "BLOCKED", "CANCELLED"),
    "EXECUTION": ("TESTING", "FAILED", "BLOCKED", "CANCELLED"),
    "TESTING": ("EVIDENCE_COLLECTION", "FAILED", "BLOCKED", "CANCELLED"),
    "EVIDENCE_COLLECTION": ("REVIEW", "FAILED", "BLOCKED", "CANCELLED"),
    "REVIEW": ("DELIVERABLE_PREPARATION", "FAILED", "BLOCKED", "CANCELLED"),
    "DELIVERABLE_PREPARATION": ("COMPLETED", "FAILED", "BLOCKED", "CANCELLED"),
    "COMPLETED": (),
    "BLOCKED": (),
    "FAILED": (),
    "CANCELLED": (),
}

#: Authority required for each action. ``human`` means a human approval is
#: mandatory and cannot be inferred.
AUTHORITY: dict[str, str] = {
    "read_project": "project_access",
    "read_repository": "repository_access",
    "read_ci": "github_read",
    "generate_plan": "allowed",
    "modify_workspace": "explicit_authorization",
    "execute_tests": "sandbox_execution",
    "commit_changes": "git_authorization",
    "push_branch": "git_authorization",
    "open_pull_request": "github_authorization",
    "merge_pull_request": "human",
    "deploy_production": "human",
    "modify_production_data": "human",
    "delete_resources": "human",
}

#: Actions that always require a fresh human approval.
HUMAN_ONLY: frozenset[str] = frozenset({
    "merge_pull_request", "deploy_production", "modify_production_data", "delete_resources",
})


class OrchestrationError(RuntimeError):
    """An illegal transition or an unauthorized action. Fails closed."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class Approval:
    approval_id: str
    action: str
    granted_by: str
    granted_at: str
    expires_at: str | None = None
    consumed: bool = False
    workflow_id: str = ""
    project_id: str = ""
    target: str | None = None
    manifest_hash: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "approval_id": self.approval_id,
            "action": self.action,
            "granted_by": self.granted_by,
            "granted_at": self.granted_at,
            "expires_at": self.expires_at,
            "consumed": self.consumed,
            "workflow_id": self.workflow_id,
            "project_id": self.project_id,
            "target": self.target,
            "manifest_hash": self.manifest_hash,
        }


@dataclass
class Workflow:
    workflow_id: str
    objective: str
    project_id: str
    user_id: str
    state: str = "REQUEST_RECEIVED"
    history: list[dict[str, Any]] = field(default_factory=list)
    approvals: dict[str, Approval] = field(default_factory=dict)
    plan: list[dict[str, Any]] = field(default_factory=list)
    evidence: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=_now)
    updated_at: str = field(default_factory=_now)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": SCHEMA,
            "workflow_id": self.workflow_id,
            "objective": self.objective,
            "project_id": self.project_id,
            "user_id": self.user_id,
            "state": self.state,
            "history": list(self.history),
            "approvals": {k: v.to_dict() for k, v in self.approvals.items()},
            "plan": list(self.plan),
            "evidence": dict(self.evidence),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


class Orchestrator:
    """Durable workflow state machine.

    ``store`` is an optional ``(key, dict) -> None`` persistence callable and
    ``loader`` a ``(key) -> dict | None`` reader. When omitted the workflow is
    held in memory; the state machine and authority rules are identical.
    """

    def __init__(
        self,
        *,
        store: Callable[[str, dict[str, Any]], None] | None = None,
        loader: Callable[[str], dict[str, Any] | None] | None = None,
        identity_verifier: Callable[[str, str, str], bool] | None = None,
    ) -> None:
        self._store = store
        self._loader = loader
        self._identity_verifier = identity_verifier
        self._workflows: dict[str, Workflow] = {}
        # Serializes approval consumption within this process. A durable store
        # must additionally provide an atomic compare-and-set across workers.
        self._lock = threading.RLock()

    # -- persistence -------------------------------------------------------

    def _persist(self, wf: Workflow) -> None:
        wf.updated_at = _now()
        self._workflows[wf.workflow_id] = wf
        if self._store is not None:
            self._store(wf.workflow_id, wf.to_dict())

    def get(self, workflow_id: str) -> Workflow | None:
        if workflow_id in self._workflows:
            return self._workflows[workflow_id]
        if self._loader is not None:
            data = self._loader(workflow_id)
            if data:
                wf = Workflow(
                    workflow_id=data["workflow_id"],
                    objective=data["objective"],
                    project_id=data["project_id"],
                    user_id=data["user_id"],
                    state=data["state"],
                    history=list(data.get("history") or []),
                    approvals={
                        key: Approval(
                            approval_id=value["approval_id"],
                            action=value["action"],
                            granted_by=value["granted_by"],
                            granted_at=value["granted_at"],
                            expires_at=value.get("expires_at"),
                            consumed=bool(value.get("consumed", False)),
                            workflow_id=value.get("workflow_id", data["workflow_id"]),
                            project_id=value.get("project_id", data["project_id"]),
                            target=value.get("target"),
                            manifest_hash=value.get("manifest_hash"),
                        )
                        for key, value in (data.get("approvals") or {}).items()
                    },
                    plan=list(data.get("plan") or []),
                    evidence=dict(data.get("evidence") or {}),
                )
                self._workflows[workflow_id] = wf
                return wf
        return None

    # -- lifecycle ---------------------------------------------------------

    def start(self, *, objective: str, project_id: str, user_id: str) -> Workflow:
        if not objective.strip():
            raise OrchestrationError("objective is required")
        if not project_id or not user_id:
            raise OrchestrationError("project_id and user_id are required")
        wf = Workflow(
            workflow_id=f"WF-{uuid.uuid4().hex[:12]}",
            objective=objective.strip(),
            project_id=project_id,
            user_id=user_id,
        )
        wf.history.append({"event": "created", "state": wf.state, "at": _now()})
        self._persist(wf)
        return wf

    def transition(self, workflow_id: str, target: str, *, reason: str = "") -> Workflow:
        wf = self.get(workflow_id)
        if wf is None:
            raise OrchestrationError(f"workflow {workflow_id} not found")
        if target not in STATES:
            raise OrchestrationError(f"unknown state '{target}'")
        if target not in TRANSITIONS.get(wf.state, ()):
            raise OrchestrationError(
                f"illegal transition {wf.state} -> {target}"
            )
        previous = wf.state
        wf.state = target
        wf.history.append({
            "event": "transition",
            "from": previous,
            "to": target,
            "reason": reason,
            "at": _now(),
        })
        self._persist(wf)
        return wf

    # -- authority ---------------------------------------------------------

    def grant_approval(
        self,
        workflow_id: str,
        *,
        action: str,
        granted_by: str,
        expires_at: str | None = None,
        target: str | None = None,
        manifest_hash: str | None = None,
    ) -> Approval:
        wf = self.get(workflow_id)
        if wf is None:
            raise OrchestrationError(f"workflow {workflow_id} not found")
        if wf.state in {"BLOCKED", "FAILED", "CANCELLED"}:
            raise OrchestrationError(f"workflow is already {wf.state}")
        if action not in AUTHORITY:
            raise OrchestrationError(f"unknown action '{action}'")
        if not granted_by:
            raise OrchestrationError("granted_by is required")
        if self._identity_verifier is None:
            raise OrchestrationError("server-side identity verifier is not configured")
        try:
            verified = self._identity_verifier(granted_by, wf.project_id, action)
        except Exception as exc:
            raise OrchestrationError("approval identity verification failed") from exc
        if verified is not True:
            raise OrchestrationError("approval identity is not authorized for this project and action")
        approval = Approval(
            approval_id=f"APR-{uuid.uuid4().hex[:10]}",
            action=action,
            granted_by=granted_by,
            granted_at=_now(),
            expires_at=expires_at,
            workflow_id=wf.workflow_id,
            project_id=wf.project_id,
            target=target,
            manifest_hash=manifest_hash,
        )
        wf.approvals[approval.approval_id] = approval
        wf.history.append({
            "event": "approval_granted",
            "approval_id": approval.approval_id,
            "action": action,
            "granted_by": granted_by,
            "at": approval.granted_at,
        })
        self._persist(wf)
        return approval

    def check_authority(
        self, workflow_id: str, action: str, *, approval_id: str | None = None,
        target: str | None = None, manifest_hash: str | None = None,
    ) -> dict[str, Any]:
        """Decide whether *action* may proceed. Never infers approval."""
        with self._lock:
            return self._check_authority_locked(
                workflow_id, action, approval_id=approval_id,
                target=target, manifest_hash=manifest_hash,
            )

    def _check_authority_locked(
        self, workflow_id: str, action: str, *, approval_id: str | None = None,
        target: str | None = None, manifest_hash: str | None = None,
    ) -> dict[str, Any]:
        wf = self.get(workflow_id)
        if wf is None:
            raise OrchestrationError(f"workflow {workflow_id} not found")
        if wf.state in {"CANCELLED", "BLOCKED", "FAILED"}:
            return {"action": action, "decision": "DENIED", "reason": "workflow_terminal"}
        if action not in AUTHORITY:
            raise OrchestrationError(f"unknown action '{action}'")
        requirement = AUTHORITY[action]

        if requirement == "allowed":
            return {"action": action, "decision": "ALLOWED", "requirement": requirement}

        if requirement == "human":
            if not approval_id:
                return {"action": action, "decision": "HUMAN_APPROVAL_REQUIRED", "requirement": requirement}
            approval = wf.approvals.get(approval_id)
            if approval is None or approval.action != action or approval.workflow_id != wf.workflow_id or approval.project_id != wf.project_id:
                return {"action": action, "decision": "DENIED", "reason": "approval_not_found_or_scope_mismatch"}
            if approval.target != target or approval.manifest_hash != manifest_hash:
                return {"action": action, "decision": "DENIED", "reason": "approval_scope_mismatch"}
            if approval.consumed:
                return {"action": action, "decision": "DENIED", "reason": "approval_already_used"}
            if approval.expires_at:
                try:
                    expiry = datetime.fromisoformat(approval.expires_at.replace("Z", "+00:00"))
                    if expiry.tzinfo is None:
                        expiry = expiry.replace(tzinfo=timezone.utc)
                except ValueError:
                    return {"action": action, "decision": "DENIED", "reason": "approval_expiry_invalid"}
                if expiry <= datetime.now(timezone.utc):
                    return {"action": action, "decision": "DENIED", "reason": "approval_expired"}
            approval.consumed = True
            wf.history.append({
                "event": "approval_consumed",
                "approval_id": approval_id,
                "action": action,
                "at": _now(),
            })
            self._persist(wf)
            return {"action": action, "decision": "ALLOWED", "requirement": requirement,
                    "approval_id": approval_id}

        # Non-human explicit authorizations still require a recorded approval.
        if not approval_id:
            return {"action": action, "decision": "AUTHORIZATION_REQUIRED", "requirement": requirement}
        approval = wf.approvals.get(approval_id)
        if approval is None or approval.action != action or approval.workflow_id != wf.workflow_id or approval.project_id != wf.project_id:
            return {"action": action, "decision": "DENIED", "reason": "approval_not_found_or_scope_mismatch"}
        if approval.target != target or approval.manifest_hash != manifest_hash:
            return {"action": action, "decision": "DENIED", "reason": "approval_scope_mismatch"}
        if approval.consumed:
            return {"action": action, "decision": "DENIED", "reason": "approval_already_used"}
        if approval.expires_at:
            try:
                expiry = datetime.fromisoformat(approval.expires_at.replace("Z", "+00:00"))
                if expiry.tzinfo is None:
                    expiry = expiry.replace(tzinfo=timezone.utc)
            except ValueError:
                return {"action": action, "decision": "DENIED", "reason": "approval_expiry_invalid"}
            if expiry <= datetime.now(timezone.utc):
                return {"action": action, "decision": "DENIED", "reason": "approval_expired"}
        approval.consumed = True
        wf.history.append({
            "event": "authorization_consumed",
            "approval_id": approval_id,
            "action": action,
            "at": _now(),
        })
        self._persist(wf)
        return {"action": action, "decision": "ALLOWED", "requirement": requirement,
                "approval_id": approval_id}

    # -- plan / evidence ---------------------------------------------------

    def set_plan(self, workflow_id: str, tasks: list[dict[str, Any]]) -> Workflow:
        wf = self.get(workflow_id)
        if wf is None:
            raise OrchestrationError(f"workflow {workflow_id} not found")
        if wf.state not in ("TASK_DECOMPOSITION", "PLAN_GENERATION"):
            raise OrchestrationError(
                f"a plan may only be set during decomposition/planning, not {wf.state}"
            )
        wf.plan = list(tasks)
        wf.history.append({"event": "plan_set", "tasks": len(tasks), "at": _now()})
        self._persist(wf)
        return wf

    def record_evidence(self, workflow_id: str, key: str, value: Any) -> Workflow:
        wf = self.get(workflow_id)
        if wf is None:
            raise OrchestrationError(f"workflow {workflow_id} not found")
        wf.evidence[key] = value
        wf.history.append({"event": "evidence_recorded", "key": key, "at": _now()})
        self._persist(wf)
        return wf

    def cancel(self, workflow_id: str, *, reason: str = "cancelled by user") -> Workflow:
        wf = self.get(workflow_id)
        if wf is None:
            raise OrchestrationError(f"workflow {workflow_id} not found")
        if wf.state in TERMINAL_STATES:
            raise OrchestrationError(f"workflow is already {wf.state}")
        wf.state = "CANCELLED"
        wf.history.append({"event": "cancelled", "reason": reason, "at": _now()})
        self._persist(wf)
        return wf


__all__ = [
    "AUTHORITY",
    "Approval",
    "HUMAN_ONLY",
    "OrchestrationError",
    "Orchestrator",
    "SCHEMA",
    "STATES",
    "TERMINAL_STATES",
    "TRANSITIONS",
    "Workflow",
]
