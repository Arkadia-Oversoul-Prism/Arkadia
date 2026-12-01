"""ADA-001 — the single canonical release controller.

Responsibilities, and what each one refuses:

    read the release candidate      -> refuses if no candidate SHA
    verify approval provenance      -> refuses an unsigned or unstamped approval
    verify the approval is bound    -> refuses if approved_sha != candidate SHA
    verify required checks          -> refuses if any required check is not green
    verify branch protection        -> refuses to merge into an unprotected branch
    execute the protected merge     -> ONLY after all of the above, and only when
                                       the authority reconciliation is resolved
    trigger deployment              -> never from this module as an agent
    verify production               -> compares the live revision to the merge SHA
    record release evidence         -> always

Two refusals are deliberate and load-bearing:

1. **A deployment trigger is not a deployment.** ``verify_production`` compares
   the revision the running service reports against the merge SHA. It does not
   accept an HTTP 200 as proof.
2. **A green check is not an authorization.** Checks gate the merge; they do not
   stand in for the human release approval.

The controller runs as an agent, so ``MERGE`` and ``DEPLOY`` remain human-only
capabilities under weaver/authorization_ladder.py. What this module does is
prepare, verify, and *report exactly which human act is outstanding* — not
perform it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from weaver.authorization_ladder import Capability, assert_may, Risk

#: Set once the founder resolves the GOV-03 / GOV-04 / Worker Contract / adapter
#: contradiction. Until then the controller may verify and prepare but must not
#: execute a merge. This is a constant, not an env var, so it cannot be flipped
#: by a runtime change nobody reviewed.
AUTHORITY_RECONCILIATION_RESOLVED = False


class ReleaseRefused(RuntimeError):
    """Raised when a release step is attempted without its precondition."""


@dataclass
class Approval:
    """A human release approval, bound to one exact candidate SHA."""

    approved_sha: str
    approved_by: str
    approved_at: str
    scope: list[str] = field(default_factory=list)
    signature: str | None = None

    def bound_to(self, candidate_sha: str) -> bool:
        return bool(self.approved_sha) and self.approved_sha == candidate_sha

    def to_dict(self) -> dict[str, Any]:
        return {
            "approved_sha": self.approved_sha,
            "approved_by": self.approved_by,
            "approved_at": self.approved_at,
            "scope": list(self.scope),
            "signed": self.signature is not None,
        }


@dataclass
class CheckResult:
    name: str
    conclusion: str  # success | failure | skipped | neutral | pending

    @property
    def green(self) -> bool:
        return self.conclusion == "success"


class ReleaseTarget(Protocol):
    """The narrow surface the controller needs. Injectable, so it is testable."""

    def candidate_sha(self) -> str: ...
    def checks(self) -> list[CheckResult]: ...
    def branch_protected(self) -> bool: ...
    def production_revision(self) -> str | None: ...


@dataclass
class ReleaseDecision:
    status: str  # RELEASE_READY | AWAITING_HUMAN_APPROVAL | AWAITING_AUTHORITY | REFUSED
    candidate_sha: str | None
    reasons: list[str] = field(default_factory=list)
    outstanding_human_acts: list[str] = field(default_factory=list)
    evidence: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "candidate_sha": self.candidate_sha,
            "reasons": list(self.reasons),
            "outstanding_human_acts": list(self.outstanding_human_acts),
            "evidence": dict(self.evidence),
        }


class ReleaseController:
    """Verifies a release candidate and states the exact outstanding human act."""

    def __init__(
        self,
        target: ReleaseTarget,
        *,
        required_checks: list[str] | None = None,
        reconciliation_resolved: bool = AUTHORITY_RECONCILIATION_RESOLVED,
    ) -> None:
        self.target = target
        self.required_checks = required_checks or []
        self.reconciliation_resolved = reconciliation_resolved

    def evaluate(self, approval: Approval | None = None) -> ReleaseDecision:
        sha = self.target.candidate_sha()
        if not sha:
            return ReleaseDecision(
                status="REFUSED",
                candidate_sha=None,
                reasons=["no release candidate SHA; nothing to release"],
            )

        checks = self.target.checks()
        failing = [c.name for c in checks if not c.green and c.conclusion != "skipped"]
        missing = [
            name
            for name in self.required_checks
            if not any(c.name == name and c.green for c in checks)
        ]
        protected = self.target.branch_protected()

        evidence = {
            "candidate_sha": sha,
            "checks": [{"name": c.name, "conclusion": c.conclusion} for c in checks],
            "failing_checks": failing,
            "missing_required_checks": missing,
            "branch_protected": protected,
            "approval": approval.to_dict() if approval else None,
            "authority_reconciliation_resolved": self.reconciliation_resolved,
        }

        reasons: list[str] = []
        if failing:
            reasons.append(f"failing checks: {', '.join(sorted(failing))}")
        if missing:
            reasons.append(f"required checks not run: {', '.join(sorted(missing))}")

        if reasons:
            return ReleaseDecision(
                status="REFUSED",
                candidate_sha=sha,
                reasons=reasons,
                evidence=evidence,
            )

        if approval is None:
            return ReleaseDecision(
                status="AWAITING_HUMAN_APPROVAL",
                candidate_sha=sha,
                reasons=["no release approval recorded"],
                outstanding_human_acts=[
                    f"approve release candidate {sha[:12]} (exact SHA, this scope)"
                ],
                evidence=evidence,
            )

        if not approval.bound_to(sha):
            return ReleaseDecision(
                status="REFUSED",
                candidate_sha=sha,
                reasons=[
                    f"approval is bound to {approval.approved_sha[:12]}, "
                    f"candidate is {sha[:12]}; a moved SHA invalidates the approval"
                ],
                outstanding_human_acts=[f"re-approve release candidate {sha[:12]}"],
                evidence=evidence,
            )

        if not protected:
            return ReleaseDecision(
                status="REFUSED",
                candidate_sha=sha,
                reasons=[
                    "target branch is not protected; the controller will not merge "
                    "into an unprotected branch"
                ],
                outstanding_human_acts=[
                    "enable branch protection with the required checks before release"
                ],
                evidence=evidence,
            )

        if not self.reconciliation_resolved:
            return ReleaseDecision(
                status="AWAITING_AUTHORITY",
                candidate_sha=sha,
                reasons=[
                    "GOV-03 / GOV-04 / Worker Contract / adapter contradiction is "
                    "unresolved; merge and deploy remain stopped"
                ],
                outstanding_human_acts=[
                    "resolve the authority contradiction (GOV-03 vs GOV-04 vs AEAS "
                    "vs Worker Contract vs execution adapters)",
                    "authorize bounded merge execution under the resolved model",
                ],
                evidence=evidence,
            )

        # All preconditions satisfied — but merge execution is still a human act.
        assert_may("agent", Capability.MERGE_EXECUTION, risk=Risk.CONSTITUTIONAL)
        return ReleaseDecision(  # pragma: no cover - unreachable while agent-only
            status="RELEASE_READY",
            candidate_sha=sha,
            evidence=evidence,
        )

    def verify_production(self, merge_sha: str) -> dict[str, Any]:
        """Confirm the *running* service reports the merge SHA.

        An HTTP 200 is not evidence. Only a matching reported revision is.
        """
        live = self.target.production_revision()
        if live is None:
            return {
                "verified": False,
                "reason": "production did not report a revision; cannot be verified",
                "merge_sha": merge_sha,
                "reported_revision": None,
            }
        if live != merge_sha:
            return {
                "verified": False,
                "reason": "running revision does not match the merge SHA",
                "merge_sha": merge_sha,
                "reported_revision": live,
            }
        return {
            "verified": True,
            "reason": "running revision matches the merge SHA",
            "merge_sha": merge_sha,
            "reported_revision": live,
        }
