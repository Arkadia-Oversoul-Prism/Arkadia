"""EL-11 — provider-neutral execution contract (``arkadia.execution-provider/1``).

The Model Gateway selects and records *models*. This contract governs
*executions*: an authorized mission is handed to a runtime that can act, and the
runtime's progress and outputs are recorded as evidence.

Two rules shape everything here.

**Status is four separate facts, never one.** ``configured`` (the settings are
complete), ``reachable`` (the host answered), ``ready`` (the runtime says it can
take work) and ``verified`` (a real execution was observed to complete) are
reported side by side. Collapsing them is how a probe response becomes a
compatibility claim. A fake runtime can make the first three true; only a live
runtime can make the fourth true, so nothing in this module ever sets
``verified``.

**A provider is a witness, not a judge.** It reports what it did. It cannot
approve its own work, so any approval-shaped field it returns is dropped before
the record is written, and the drop is recorded rather than silent — see
``sanitize_outcome``.

This module defines shapes only. It performs no I/O and holds no authority.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .contracts import utc_now

CONTRACT_ID = "arkadia.execution-provider/1"

#: Operation kinds a provider may declare. These mirror the Lab's bounded
#: operation vocabulary so a mission's operations can be matched against a
#: provider's capabilities before anything is dispatched.
CAP_READ = "read"
CAP_LIST = "list"
CAP_WRITE = "write"
CAP_RUN = "run"
CAP_TEST = "test"
CAP_GIT_STATUS = "git_status"

ALL_CAPABILITIES: tuple[str, ...] = (
    CAP_READ, CAP_LIST, CAP_WRITE, CAP_RUN, CAP_TEST, CAP_GIT_STATUS,
)

#: An execution's lifecycle as the *provider* reports it.
EXECUTION_STATES: tuple[str, ...] = (
    "PENDING", "RUNNING", "COMPLETED", "FAILED", "CANCELLED", "UNKNOWN",
)
TERMINAL_EXECUTION_STATES: frozenset[str] = frozenset({"COMPLETED", "FAILED", "CANCELLED"})

#: Fields a provider must never be able to set on a governed record. A provider
#: that returns ``{"reviewed": true}`` is asserting a human decision it has no
#: authority to make; the dispatch service strips these and reports the strip.
FORBIDDEN_OUTCOME_FIELDS: frozenset[str] = frozenset({
    "approved", "approval", "approved_by",
    "reviewed", "review", "reviewer", "reviewed_by", "review_decision",
    "decision", "accepted", "acceptance",
    "authorized", "authorization", "authorization_ref_override",
    "merge", "merged", "merge_commit", "deploy", "deployed", "deployment",
    "production", "production_deployed",
    "state_override", "result_state_override",
})


class ProviderUnavailable(RuntimeError):
    """The provider cannot serve this call. Never substituted with a fake result."""

    def __init__(self, message: str, *, failure_kind: str = "provider_unavailable") -> None:
        super().__init__(message)
        self.failure_kind = failure_kind

    def to_detail(self) -> dict[str, Any]:
        return {"failure_kind": self.failure_kind, "message": str(self)}


class ExecutionRefused(RuntimeError):
    """The dispatch was refused before any provider call was made.

    Distinct from ``ProviderUnavailable`` because a refusal is a *decision about
    authority or capability*, while unavailability is a fact about a runtime. A
    refusal must never be recorded as a failed attempt.
    """

    def __init__(self, message: str, *, reason: str = "refused") -> None:
        super().__init__(message)
        self.reason = reason


@dataclass(frozen=True)
class ProviderStatus:
    """Four independent facts about a provider, plus the problems behind them."""

    provider: str
    contract: str
    configured: bool
    reachable: bool | None = None
    ready: bool | None = None
    verified: bool = False
    detail: str = ""
    problems: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "contract": self.contract,
            "configured": self.configured,
            "reachable": self.reachable,
            "ready": self.ready,
            "verified": self.verified,
            "detail": self.detail,
            "problems": list(self.problems),
            #: Stated explicitly so no reader has to infer it from four booleans.
            "dispatchable": bool(self.configured and self.ready is not False),
        }


@dataclass(frozen=True)
class ExecutionCapabilities:
    """What a provider can actually do. Enforced before dispatch, not after."""

    operations: frozenset[str]

    def unsupported(self, requested: tuple[str, ...]) -> tuple[str, ...]:
        return tuple(kind for kind in requested if kind not in self.operations)

    def to_dict(self) -> dict[str, Any]:
        return {"operations": sorted(self.operations)}


@dataclass(frozen=True)
class ExecutionRequest:
    """One authorized mission handed to a provider.

    The identifiers are carried so the ledger record can bind an execution to
    the project, session, mission, repository and grant that produced it.
    """

    mission_ref: str
    subject_ref: str
    session_id: str
    authorization_ref: str
    objective: str
    operations: tuple[dict[str, Any], ...]
    idempotency_key: str
    workspace_ref: str = ""
    repository_ref: str | None = None
    project_ref: str | None = None
    timeout_seconds: int = 120

    @property
    def operation_kinds(self) -> tuple[str, ...]:
        return tuple(str(op.get("kind", "")) for op in self.operations)

    def to_dict(self) -> dict[str, Any]:
        return {
            "contract": CONTRACT_ID,
            "mission_ref": self.mission_ref,
            "subject_ref": self.subject_ref,
            "session_id": self.session_id,
            "authorization_ref": self.authorization_ref,
            "objective": self.objective,
            "operations": [dict(op) for op in self.operations],
            "idempotency_key": self.idempotency_key,
            "workspace_ref": self.workspace_ref,
            "repository_ref": self.repository_ref,
            "project_ref": self.project_ref,
            "timeout_seconds": self.timeout_seconds,
        }


@dataclass(frozen=True)
class ExecutionHandle:
    provider: str
    execution_ref: str
    state: str
    idempotency_key: str
    dispatched_at: str = field(default_factory=utc_now)
    detail: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "execution_ref": self.execution_ref,
            "state": self.state,
            "idempotency_key": self.idempotency_key,
            "dispatched_at": self.dispatched_at,
            "detail": self.detail,
        }


@dataclass(frozen=True)
class ExecutionStatus:
    execution_ref: str
    state: str
    detail: str = ""
    observed_at: str = field(default_factory=utc_now)

    def to_dict(self) -> dict[str, Any]:
        return {
            "execution_ref": self.execution_ref,
            "state": self.state,
            "detail": self.detail,
            "observed_at": self.observed_at,
        }


@dataclass(frozen=True)
class ExecutionOutcome:
    """What the provider observed. Data only — never a verdict on the work."""

    execution_ref: str
    state: str
    exit_code: int | None = None
    stdout: str = ""
    stderr: str = ""
    diff: str = ""
    changed_files: tuple[str, ...] = ()
    test_results: dict[str, Any] = field(default_factory=dict)
    artifacts: tuple[dict[str, Any], ...] = ()
    failure_kind: str = ""
    duration_seconds: float | None = None
    #: Approval-shaped fields the provider returned and the boundary stripped.
    #: Carried forward so the ledger can record that a provider tried to assert
    #: a human decision — a silent strip would hide the attempt.
    provider_asserted_forbidden_fields: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "execution_ref": self.execution_ref,
            "state": self.state,
            "exit_code": self.exit_code,
            "stdout": self.stdout,
            "stderr": self.stderr,
            "diff": self.diff,
            "changed_files": list(self.changed_files),
            "test_results": dict(self.test_results),
            "artifacts": [dict(a) for a in self.artifacts],
            "failure_kind": self.failure_kind,
            "duration_seconds": self.duration_seconds,
            "provider_asserted_forbidden_fields": list(self.provider_asserted_forbidden_fields),
        }


def sanitize_outcome(payload: dict[str, Any]) -> tuple[dict[str, Any], tuple[str, ...]]:
    """Drop approval-shaped fields a provider is not entitled to assert.

    Returns the cleaned payload and the names that were removed. The names are
    returned rather than discarded so the ledger can record that a provider
    tried to approve its own work — a silent strip would hide the attempt.
    """
    removed = tuple(sorted(k for k in payload if k in FORBIDDEN_OUTCOME_FIELDS))
    cleaned = {k: v for k, v in payload.items() if k not in FORBIDDEN_OUTCOME_FIELDS}
    return cleaned, removed


class ExecutionProvider:
    """Contract every execution runtime must satisfy.

    Implementations report; they do not decide. ``dispatch`` must raise
    ``ProviderUnavailable`` rather than return a fabricated handle, and no
    method may return anything that reads as approval.
    """

    provider_id: str = ""
    contract: str = CONTRACT_ID

    def status(self) -> ProviderStatus:  # pragma: no cover - interface
        raise NotImplementedError

    def capabilities(self) -> ExecutionCapabilities:  # pragma: no cover - interface
        raise NotImplementedError

    def dispatch(self, request: ExecutionRequest) -> ExecutionHandle:  # pragma: no cover
        raise NotImplementedError

    def poll(self, handle: ExecutionHandle) -> ExecutionStatus:  # pragma: no cover
        raise NotImplementedError

    def cancel(self, handle: ExecutionHandle) -> ExecutionStatus:  # pragma: no cover
        raise NotImplementedError

    def collect(self, handle: ExecutionHandle) -> ExecutionOutcome:  # pragma: no cover
        raise NotImplementedError
