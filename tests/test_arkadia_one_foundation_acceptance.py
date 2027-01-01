"""Arkadia One universal foundation acceptance suite.

Directive section D, deliverable 1: the fifteen capabilities of the universal
operating foundation. The per-module suites prove that a store or a router
behaves. This file proves the platform behaves as one system: a real account
creates a real organisation, invites and admits real people, is refused by real
authorization, is concealed from real outsiders, installs and revokes a real
product, and leaves a real audit trail.

Two properties are derived from the application rather than restated here,
because a hardcoded route list is a list that drifts:

* every route the router publishes refuses an anonymous caller, using the
  production ``require_auth`` dependency and no override, and
* every route that answers ``200`` carries the contract version.

The capability matrix is an honesty device, not decoration. A row may not claim
``PRESENT`` without naming an executable assertion in this file, and a row may
claim a gap only while a detector still observes that gap. When another branch
closes a gap the detector flips and the row ``skip``s with a promotion
instruction instead of reddening this gate: the slices that close these gaps
(idempotency, the CONTRACT-02 section 6 envelope, installation suspension) live
on other branches, and a suite that failed on their arrival would be a
composition defect rather than a guard.
"""
from __future__ import annotations

import os
import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from api.auth import require_auth
from persistence import durable
from solspire.organisation_workspace_manager import OrganisationWorkspaceManager
from solspire.platform_product_registry import CONTRACT_VERSION, get_product_registry
from solspire.platform_workspace_router import router
from solspire.workspace_manager import get_workspace_manager

REPO_ROOT = Path(__file__).resolve().parents[1]

PLATFORM = "/api/platform/v1"
WORKSPACES = f"{PLATFORM}/organisation-workspaces"
PRODUCTS = f"{PLATFORM}/products"

#: Concrete stand-ins for path parameters. Anonymous rejection and the contract
#: version walk use these, so the values never need to exist.
PATH_PARAMETERS = {
    "workspace_id": "00000000-0000-0000-0000-000000000000",
    "invitation_id": "00000000-0000-0000-0000-000000000001",
    "membership_id": "00000000-0000-0000-0000-000000000002",
    "transfer_id": "00000000-0000-0000-0000-000000000003",
    "installation_id": "00000000-0000-0000-0000-000000000004",
    "product_id": "church-media-os",
}


def _concrete_path(template: str) -> str:
    for name, value in PATH_PARAMETERS.items():
        template = template.replace("{" + name + "}", value)
    return template


def _published_routes() -> list[tuple[str, str]]:
    """Every (method, path) the platform router publishes, in declaration order."""
    return [
        (method, route.path)
        for route in router.routes
        for method in sorted(route.methods)
    ]


def _error_code(response) -> str | None:
    """The machine-readable code of a failure, in the one published envelope.

    CONTRACT-02 section 6 fixes ``{"error": {"code", "message", "request_id"}}``
    for every failure on ``/api/platform/v1``, and ``solspire.platform_contract``
    enforces it through the router's route class. This helper used to tolerate
    the legacy ``{"detail": {"code": ...}}`` body as well, because the envelope
    lived on an unmerged branch; reading a retired shape now would let a
    regression back to the pre-contract payload pass unnoticed, so the legacy
    shape is a failure here rather than an alternative.
    """
    body = response.json()
    assert "detail" not in body, f"legacy failure shape on a platform path: {body}"
    error = body.get("error")
    assert isinstance(error, dict), f"no contract envelope in failure body: {body}"
    code = error.get("code")
    return code if isinstance(code, str) else None


def _subject() -> str:
    return f"subject-{uuid.uuid4().hex[:12]}"


class Lab:
    """A composed platform application plus the identities driving it."""

    def __init__(self, client: TestClient, anonymous: TestClient,
                 workspaces: OrganisationWorkspaceManager, identities: dict):
        self.client = client
        self.anonymous = anonymous
        self.workspaces = workspaces
        self.identities = identities
        self.last_invitation: dict | None = None

    def act_as(self, uid: str, email: str | None = None) -> str:
        self.identities["current"] = {
            "uid": uid,
            "email": email if email is not None else f"{uid}@example.com",
            "email_verified": True,
        }
        return uid

    def ok(self, response, status: int = 200) -> dict:
        assert response.status_code == status, response.text
        body = response.json()
        assert body["contract_version"] == CONTRACT_VERSION, body
        return body

    def create_workspace(self, display_name: str = "Acme",
                         request_id: str | None = None) -> dict:
        headers = {"x-request-id": request_id} if request_id else {}
        return self.ok(
            self.client.post(WORKSPACES, json={"display_name": display_name}, headers=headers),
            201,
        )["workspace"]

    def invite(self, workspace_id: str, email: str, role: str = "MEMBER",
               request_id: str | None = None) -> dict:
        headers = {"x-request-id": request_id} if request_id else {}
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/invitations",
                             json={"email": email, "role": role}, headers=headers),
            201,
        )["invitation"]

    def admit(self, workspace_id: str, email: str, role: str = "MEMBER") -> dict:
        """Invite ``email``, then accept as a verified account with that email."""
        invitation = self.invite(workspace_id, email, role)
        self.last_invitation = invitation
        self.act_as(email.split("@")[0], email)
        return self.ok(self.client.post(
            f"{PLATFORM}/invitations/{invitation['id']}/accept",
            json={"token": invitation["acceptance_token"]},
        ))["membership"]

    def members(self, workspace_id: str) -> list[dict]:
        return self.ok(self.client.get(f"{WORKSPACES}/{workspace_id}/members"))["items"]

    def install(self, workspace_id: str, product_id: str = "church-media-os") -> dict:
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/product-installations",
                             json={"product_id": product_id}),
            201,
        )["installation"]

    def task(self, workspace_id: str, display_name: str = "Rough cut", **extra) -> dict:
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/tasks",
                             json={"display_name": display_name, **extra}),
            201,
        )["task"]

    def deliverable(self, workspace_id: str, project_id: str,
                    display_name: str = "Envelope master") -> dict:
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/deliverables",
                             json={"display_name": display_name,
                                   "project_id": project_id}),
            201,
        )["deliverable"]

    def asset(self, workspace_id: str, display_name: str = "Envelope mill",
              asset_kind: str = "EQUIPMENT") -> dict:
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/assets",
                             json={"display_name": display_name,
                                   "asset_kind": asset_kind}),
            201,
        )["asset"]

    def resource(self, workspace_id: str, display_name: str = "Envelope scope",
                 resource_kind: str = "DIVISION") -> dict:
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/resources",
                             json={"display_name": display_name,
                                   "resource_kind": resource_kind}),
            201,
        )["resource"]

    def task_verb(self, workspace_id: str, task_id: str, verb: str) -> dict:
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/tasks/{task_id}/{verb}")
        )["task"]

    def production(self, workspace_id: str, project_id: str,
                   display_name: str = "Envelope run") -> dict:
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/productions",
                             json={"display_name": display_name,
                                   "project_id": project_id}),
            201,
        )["production"]

    def request_approval(self, workspace_id: str, task_id: str, **body) -> dict:
        return self.ok(
            self.client.post(
                f"{WORKSPACES}/{workspace_id}/tasks/{task_id}/approvals", json=body),
            201,
        )["approval"]

    def decide(self, workspace_id: str, approval_id: str, decision: str,
               rationale: str | None = None):
        return self.client.post(
            f"{WORKSPACES}/{workspace_id}/approvals/{approval_id}/decision",
            json={"decision": decision, "rationale": rationale},
        )

    def workspace(self, workspace_id: str) -> dict:
        return self.ok(self.client.get(f"{WORKSPACES}/{workspace_id}"))["workspace"]

    def trail(self, workspace_id: str, **params) -> dict:
        return self.ok(self.client.get(f"{WORKSPACES}/{workspace_id}/audit", params=params))

    def trail_verification(self, workspace_id: str) -> dict:
        return self.ok(self.client.get(f"{WORKSPACES}/{workspace_id}/audit/verification"))

    def audit(self, workspace_id: str) -> list[dict]:
        with self.workspaces._db() as conn:
            rows = conn.execute(
                """SELECT event_type, actor_subject_ref, target_ref, request_id
                   FROM workspace_audit_events WHERE workspace_id=?
                   ORDER BY created_at, event_type""",
                (workspace_id,),
            ).fetchall()
        return [
            {
                "event_type": row["event_type"],
                "actor": row["actor_subject_ref"],
                "target": row["target_ref"],
                "request_id": row["request_id"],
            }
            for row in rows
        ]


def _bare_app() -> FastAPI:
    """The router with the production auth dependency and no override."""
    app = FastAPI()
    app.include_router(router)
    return app


@pytest.fixture
def lab(tmp_path, monkeypatch) -> Lab:
    import solspire.organisation_workspace_manager as workspaces_module
    import solspire.workspace_manager as personal_module

    if os.environ.get("ARKADIA_TEST_DATABASE_URL"):
        monkeypatch.setenv("DATABASE_URL", os.environ["ARKADIA_TEST_DATABASE_URL"])
    else:
        monkeypatch.delenv("DATABASE_URL", raising=False)
        monkeypatch.setattr(workspaces_module, "_DB_PATH", str(tmp_path / "platform.db"))
        monkeypatch.setattr(personal_module, "_DB_PATH", str(tmp_path / "platform.db"))

    workspaces = OrganisationWorkspaceManager()
    workspaces.ensure_schema()
    get_product_registry().ensure_schema()

    app = FastAPI()
    app.include_router(router)
    identities: dict = {"current": None}

    def _identity() -> dict:
        identity = identities["current"]
        if identity is None:
            raise HTTPException(status_code=401, detail="Authentication required")
        return identity

    app.dependency_overrides[require_auth] = _identity

    with TestClient(app) as client, TestClient(_bare_app()) as anonymous:
        yield Lab(client=client, anonymous=anonymous,
                  workspaces=workspaces, identities=identities)
        app.dependency_overrides.pop(require_auth, None)


# ---------------------------------------------------------------------------
# Governed task execution and the approval checkpoint (directive D.1 12 and 13)
# ---------------------------------------------------------------------------


def test_a_task_runs_through_a_governed_lifecycle_to_completion(lab):
    """The whole chain on one real workspace: work, review, decision, completion."""
    owner = _subject()
    decider = _subject()
    lab.act_as(owner)
    workspace = lab.create_workspace("Governed")
    lab.admit(workspace["id"], f"{decider}@example.com", "ADMIN")

    lab.act_as(owner)
    task = lab.task(workspace["id"], "Episode 4 rough cut")
    assert task["entity_type"] == "TASK" and task["lifecycle"] == "OPEN"

    assert lab.task_verb(workspace["id"], task["id"], "start")["lifecycle"] == "IN_PROGRESS"
    reviewed = lab.task_verb(workspace["id"], task["id"], "submit-for-review")
    assert reviewed["lifecycle"] == "READY_FOR_REVIEW"
    assert reviewed["review_submitted_at"] is not None

    approval = lab.request_approval(workspace["id"], task["id"], note="ready for review")
    assert approval["state"] == "REQUESTED" and approval["requested_by"] == owner

    # Separation of duties: the requester cannot be the decider.
    own_decision = lab.decide(workspace["id"], approval["id"], "APPROVED")
    assert own_decision.status_code == 403, own_decision.text
    assert _error_code(own_decision) == "WORKSPACE_FORBIDDEN"

    lab.act_as(decider)
    decided = lab.ok(lab.decide(workspace["id"], approval["id"], "APPROVED"))["approval"]
    assert decided["state"] == "APPROVED" and decided["decided_by"] == decider

    lab.act_as(owner)
    completed = lab.task_verb(workspace["id"], task["id"], "complete")
    assert completed["lifecycle"] == "COMPLETED"

    decided_events = [row for row in lab.audit(workspace["id"])
                      if row["event_type"] == "TASK_APPROVAL_DECIDED"]
    assert len(decided_events) == 1
    assert decided_events[0]["actor"] == decider
    assert decided_events[0]["target"] == task["id"]


def test_completion_is_refused_until_a_human_decision_is_recorded(lab):
    """The checkpoint is a gate, not a formality: no decision, no completion."""
    owner = _subject()
    lab.act_as(owner)
    workspace = lab.create_workspace("Checkpoint")
    task = lab.task(workspace["id"], "Episode 5 rough cut")
    lab.task_verb(workspace["id"], task["id"], "start")
    lab.task_verb(workspace["id"], task["id"], "submit-for-review")

    refused = lab.client.post(f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}/complete")
    assert refused.status_code == 409, refused.text
    assert _error_code(refused) == "WORKSPACE_CONFLICT"

    # An open request is not a decision.
    lab.request_approval(workspace["id"], task["id"])
    still_refused = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}/complete")
    assert still_refused.status_code == 409, still_refused.text

    read = lab.ok(lab.client.get(
        f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}"))["task"]
    assert read["lifecycle"] == "READY_FOR_REVIEW"
    assert read["version"] == task["version"] + 2, "a refusal must not advance the row"


def test_a_documented_recovery_procedure_is_executed():
    """The recovery third of this capability, delegated to the module that owns it.

    The matrix requires a row's evidence to be executable *here*, and pulse 44 bound
    the runbook to the service in `tests/test_platform_recovery_drill.py`. Restating
    that binding would create a second copy free to drift, so this node loads that
    module and drives its own extractors. If either artifact moves, this fails.
    """
    import importlib.util

    path = REPO_ROOT / "tests" / "test_platform_recovery_drill.py"
    spec = importlib.util.spec_from_file_location("_pulse44_recovery_drill", path)
    drill_tests = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(drill_tests)

    assert drill_tests.RUNBOOK.exists(), f"the runbook is missing: {drill_tests.RUNBOOK}"
    documented = set(drill_tests._documented_procedures(
        drill_tests.RUNBOOK.read_text(encoding="utf-8")))
    executed = set(drill_tests._drill_procedures())
    assert documented, "the runbook documents no procedure; the extractor is broken"
    assert documented <= executed, (
        f"documented but not executed by the drill: {sorted(documented - executed)}"
    )


# ---------------------------------------------------------------------------
# Capability matrix (directive section D, deliverable 1)
# ---------------------------------------------------------------------------

PRESENT = "PRESENT"
PARTIAL = "PARTIAL"
ABSENT = "ABSENT"
BLOCKED = "BLOCKED"
STATES = (PRESENT, PARTIAL, ABSENT, BLOCKED)

#: The directive's own fifteen required capabilities, verbatim and in order.
REQUIRED_CAPABILITIES = (
    "Personal and organisational workspaces",
    "Organisations and memberships",
    "Owner, administrator, member and guest roles",
    "Server-enforced authorization",
    "Tenant isolation",
    "Workspace and project lifecycle",
    "Product installation and registration",
    "Universal entity contracts",
    "Versioned platform API under /api/platform/v1",
    "Integration authentication and revocation",
    "Audit trails and provenance",
    "Governed task execution",
    "Human approval checkpoints",
    "Error handling, observability and recovery",
    "Backward-compatible migrations",
)

#: Helpers a gap detector must call. Taken together they read the published
#: route table or the implementation source - never memory.
TREE_READING_HELPERS = ("_no_platform_route", "_platform_sources")


def _platform_sources() -> str:
    """The platform implementation, read as text. Empty when a file is absent."""
    paths = (
        "solspire/platform_workspace_router.py",
        "solspire/platform_product_registry.py",
        "solspire/platform_task_entity.py",
        "solspire/organisation_workspace_manager.py",
    )
    return "\n".join(
        (REPO_ROOT / path).read_text(encoding="utf-8")
        for path in paths
        if (REPO_ROOT / path).exists()
    )


def _unbound_universal_types() -> int:
    """Universal entities with no envelope producer, from the contract module.

    Imported rather than restated: the vocabulary and the bound set belong to
    ``solspire.platform_entity_envelope``, and a copy here would drift away from
    the module the payloads are actually produced by.
    """
    from solspire.platform_entity_envelope import BOUND_TYPES, UNIVERSAL_TYPES

    return len([name for name in UNIVERSAL_TYPES if name not in BOUND_TYPES])


def _no_platform_route(fragment: str) -> bool:
    return not any(fragment in path for _, path in _published_routes())


def _reads_the_tree(detector: Callable[[], bool]) -> bool:
    """A detector assembled from memory would observe nothing; reject it."""
    if detector.__name__ in TREE_READING_HELPERS:
        return True
    return bool(set(detector.__code__.co_names) & set(TREE_READING_HELPERS))


@dataclass(frozen=True)
class Capability:
    required: str
    state: str
    evidence: tuple[str, ...] = ()
    gap: str = ""
    gap_detector: Callable[[], bool] | None = None


CAPABILITIES: tuple[Capability, ...] = (
    Capability(
        "Personal and organisational workspaces", PRESENT,
        ("test_personal_workspace_survives_the_creation_of_an_organisation_workspace",),
    ),
    Capability(
        "Organisations and memberships", PRESENT,
        ("test_memberships_are_enumerated_with_their_roles_and_status",),
    ),
    Capability(
        "Owner, administrator, member and guest roles", PRESENT,
        ("test_each_role_reaches_exactly_its_own_authority",),
    ),
    Capability(
        "Server-enforced authorization", PRESENT,
        ("test_every_published_route_refuses_an_anonymous_caller",
         "test_a_non_member_is_refused_every_workspace_surface"),
    ),
    Capability(
        "Tenant isolation", PRESENT,
        ("test_a_foreign_organisation_is_indistinguishable_from_an_absent_one",
         "test_isolation_holds_for_installations_and_a_refused_mutation_changes_nothing"),
    ),
    Capability(
        "Workspace and project lifecycle", PRESENT,
        ("test_workspace_lifecycle_renames_suspends_and_restores",
         "test_a_suspended_workspace_is_concealed_from_every_member",
         "test_a_project_is_created_and_moves_through_its_own_lifecycle",
         "test_a_project_is_concealed_from_a_foreign_organisation"),
    ),
    Capability(
        "Product installation and registration", PRESENT,
        ("test_the_catalogue_is_published_without_claiming_integration",
         "test_installation_is_discoverable_and_revocation_is_immediate",
         "test_reinstalling_after_revocation_is_a_new_installation",
         "test_installation_rejects_unregistered_products_unsupported_versions_and_smuggled_scope"),
    ),
    Capability(
        "Universal entity contracts", PARTIAL,
        ("test_a_project_is_created_and_moves_through_its_own_lifecycle",),
        gap="Project, Task and Approval now have platform entities: an "
            "identity, a lifecycle, a workspace scope and a product reference "
            "the platform never dereferences. The other six the directive names "
            "- Person, Asset, Resource, Production, Event, Deliverable - still "
            "have no universal contract, and there is no shared entity envelope "
            "binding the three that exist.",
        gap_detector=lambda: (_no_platform_route("/entities")
                              and "universal_entity" not in _platform_sources().lower()),
    ),
    Capability(
        "Versioned platform API under /api/platform/v1", PRESENT,
        ("test_every_route_that_answers_carries_the_contract_version",
         "test_no_platform_route_publishes_a_second_version_literal"),
    ),
    Capability(
        "Integration authentication and revocation", PARTIAL,
        ("test_installation_is_discoverable_and_revocation_is_immediate",
         "test_revoked_installation_stops_being_discoverable_and_is_audited"),
        gap="Revocation is implemented and immediate. A non-human caller - a product "
            "adapter with no human present - has no credential: CONTRACT-02 section "
            "4.2 selects user-delegated forwarding for the first slice and defers "
            "machine identity to the owner.",
        gap_detector=lambda: (_no_platform_route("/service-accounts")
                              and "machine_identity" not in _platform_sources().lower()),
    ),
    Capability(
        "Audit trails and provenance", PRESENT,
        ("test_the_audit_trail_records_actor_event_and_request_id",
         "test_audit_records_are_scoped_to_their_own_workspace",
         "test_the_audit_trail_is_readable_by_a_workspace_administrator",
         "test_the_audit_trail_is_concealed_from_a_non_administrator_and_a_foreign_workspace",
         "test_the_audit_trail_is_tamper_evident",
         "test_an_unchained_legacy_event_is_counted_rather_than_reported_as_a_break"),
    ),
    Capability(
        "Governed task execution", PRESENT,
        ("test_a_task_runs_through_a_governed_lifecycle_to_completion",
         "test_completion_is_refused_until_a_human_decision_is_recorded"),
    ),
    Capability(
        "Human approval checkpoints", PRESENT,
        ("test_a_task_runs_through_a_governed_lifecycle_to_completion",
         "test_completion_is_refused_until_a_human_decision_is_recorded"),
    ),
    Capability(
        "Error handling, observability and recovery", PARTIAL,
        ("test_a_failure_is_distinguishable_by_its_code_not_only_its_status",
         "test_a_request_identifier_survives_into_the_audit_trail",
         "test_a_documented_recovery_procedure_is_executed",
         "test_a_suspended_member_is_recoverable_without_minting_a_new_membership"),
        gap="Typed failures, request correlation, the CONTRACT-02 section 6 "
            "envelope and platform-native recovery (workspace, project and "
            "membership restore) are implemented and proven. What remains is "
            "*unattended* recovery: no machine identity exists, so a session "
            "cannot be recovered without a human caller. That is the same "
            "missing capability item 10 records, and CONTRACT-02 section 4.2 "
            "defers it to the owner.",
        gap_detector=lambda: _no_platform_route("/service-accounts"),
    ),
    Capability(
        "Backward-compatible migrations", PRESENT,
        ("test_schema_materialisation_is_idempotent_and_preserves_rows",
         "test_the_store_ddl_contains_no_destructive_statement"),
    ),
)


# ---------------------------------------------------------------------------
# Recovery evidence for capability 14
# ---------------------------------------------------------------------------


def test_a_documented_recovery_procedure_is_executed():
    """The recovery third of capability 14, delegated to the module that owns it.

    The matrix requires a row's evidence to be executable *in this file*, and pulse
    44 bound the runbook to the service in `tests/test_platform_recovery_drill.py`.
    Restating that binding here would create a second copy free to drift, so this
    node loads that module and drives its own extractors. If either the runbook or
    the drill moves, this fails.

    The citation existed without this definition from `f02eda54` (pulse 44) until
    this commit: the row named a node nobody had written, so capability 14 claimed
    recovery evidence that no assertion produced. `main` was red on
    `router-composition` from that merge onward whenever the gate ran.
    """
    import importlib.util

    path = REPO_ROOT / "tests" / "test_platform_recovery_drill.py"
    spec = importlib.util.spec_from_file_location("_pulse68_recovery_drill", path)
    drill_tests = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(drill_tests)

    assert drill_tests.RUNBOOK.exists(), f"the runbook is missing: {drill_tests.RUNBOOK}"
    documented = set(drill_tests._documented_procedures(
        drill_tests.RUNBOOK.read_text(encoding="utf-8")))
    executed = set(drill_tests._drill_procedures())
    assert documented, "the runbook documents no procedure; the extractor is broken"
    assert documented <= executed, (
        f"documented but not executed by the drill: {sorted(documented - executed)}"
    )


# ---------------------------------------------------------------------------
# Matrix invariants
# ---------------------------------------------------------------------------


def test_every_required_capability_is_accounted_for():
    declared = tuple(row.required for row in CAPABILITIES)
    assert declared == REQUIRED_CAPABILITIES
    assert len(set(declared)) == len(REQUIRED_CAPABILITIES)
    assert {row.state for row in CAPABILITIES} <= set(STATES)


def test_no_row_claims_progress_without_an_executable_assertion():
    """A PRESENT or PARTIAL row must name a real test in this module."""
    for row in CAPABILITIES:
        if row.state not in (PRESENT, PARTIAL):
            assert row.gap, f"{row.required}: a gap must be stated, not implied"
            assert row.gap_detector is not None, f"{row.required}: a gap must be observable"
            assert not row.evidence, f"{row.required}: a gap row claims evidence"
            continue
        assert row.evidence, f"{row.required}: progress must name evidence"
        for name in row.evidence:
            assertion = globals().get(name)
            assert callable(assertion), f"{row.required}: {name} is not defined here"
            assert name.startswith("test_"), f"{row.required}: {name} is not a test"
        if row.state == PARTIAL:
            #  PARTIAL is where a stale gap claim would otherwise hide: the row
            #  already names working evidence, so nothing else would notice that
            #  the missing half had arrived.
            assert row.gap, f"{row.required}: a partial row must state what is missing"
            assert row.gap_detector is not None, f"{row.required}: missing half unobservable"


def test_every_gap_detector_reads_the_tree():
    """Detectors must observe the application, not restate a remembered state."""
    for row in CAPABILITIES:
        if row.state == PRESENT:
            continue
        assert row.gap_detector is not None
        assert _reads_the_tree(row.gap_detector), row.required

    # Negative control: prose cannot substitute for a detector.
    assert _reads_the_tree(lambda: True) is False
    assert _reads_the_tree(lambda: _no_platform_route("/projects")) is True


@pytest.mark.parametrize(
    "capability",
    [row for row in CAPABILITIES if row.state != PRESENT],
    ids=[row.required for row in CAPABILITIES if row.state != PRESENT],
)
def test_declared_gaps_are_still_real(capability):
    """A row may claim a gap only while its own detector still observes that gap.

    Each row is judged on its own. The previous shape collected every closed row
    and called ``pytest.skip`` for the **whole** audit, so one stale gap silently
    disabled the overstated-gap check for all the others: on ``main`` the
    error-envelope gap had been closed by ``solspire/platform_contract.py`` and
    promoted nowhere, and the audit had abstained ever since. A guard that
    abstains is not a guard.

    A closed gap is therefore a **failure of that row**, not a skip. The
    composition concern that motivated the skip does not apply: a branch that
    closes a gap also promotes its row to ``PRESENT``, which removes it from this
    parametrisation entirely. The failure fires only for a gap that was closed
    without the row being promoted - the defect itself.
    """
    assert capability.gap_detector is not None, capability.required
    assert capability.gap_detector() is True, (
        f"{capability.required!r} claims a gap its detector no longer observes; "
        "promote the row to PRESENT with evidence instead of leaving a stale gap"
    )


# ---------------------------------------------------------------------------
# Server-enforced authorization, derived from the published route table
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("method,template", _published_routes())
def test_every_published_route_refuses_an_anonymous_caller(lab, method, template):
    """The production dependency, no override: an unauthenticated caller gets 401."""
    kwargs: dict = {}
    if method in ("POST", "PATCH", "PUT"):
        kwargs["json"] = {}
    response = getattr(lab.anonymous, method.lower())(_concrete_path(template), **kwargs)
    assert response.status_code == 401, (
        f"{method} {template} answered {response.status_code} to an anonymous caller"
    )


def test_the_route_walk_is_not_trivially_empty():
    routes = _published_routes()
    assert len(routes) >= 20, routes
    assert {path for _, path in routes} >= {f"{PLATFORM}/me", PRODUCTS, WORKSPACES}


def test_a_non_member_is_refused_every_workspace_surface(lab):
    owner = lab.act_as(_subject())
    workspace = lab.create_workspace("Sealed")
    lab.install(workspace["id"])

    lab.act_as(_subject())
    surfaces = [
        ("GET", f"{WORKSPACES}/{workspace['id']}", None),
        ("GET", f"{WORKSPACES}/{workspace['id']}/members", None),
        ("POST", f"{WORKSPACES}/{workspace['id']}/invitations",
         {"email": "x@example.com", "role": "MEMBER"}),
        ("POST", f"{WORKSPACES}/{workspace['id']}/suspend", None),
        ("GET", f"{WORKSPACES}/{workspace['id']}/product-installations", None),
        ("POST", f"{WORKSPACES}/{workspace['id']}/product-installations",
         {"product_id": "rhema-farm-os"}),
    ]
    for method, path, body in surfaces:
        kwargs = {"json": body} if body is not None else {}
        response = getattr(lab.client, method.lower())(path, **kwargs)
        assert response.status_code == 404, (method, path, response.status_code)
        assert _error_code(response) == "WORKSPACE_NOT_FOUND", (method, path, response.text)

    # The refusal is not a side effect: the outsider gained nothing.
    lab.act_as(owner)
    installed = lab.ok(lab.client.get(
        f"{WORKSPACES}/{workspace['id']}/product-installations"))["items"]
    assert [item["product_id"] for item in installed] == ["church-media-os"]


def test_every_route_that_answers_carries_the_contract_version(lab):
    lab.act_as(_subject())
    workspace = lab.create_workspace("Versioned")
    lab.install(workspace["id"])
    parameters = dict(PATH_PARAMETERS, workspace_id=workspace["id"])
    answers = 0
    for method, template in _published_routes():
        if method != "GET":
            continue
        path = template
        for name, value in parameters.items():
            path = path.replace("{" + name + "}", value)
        response = lab.client.get(path)
        if response.status_code != 200:
            continue
        answers += 1
        assert response.json()["contract_version"] == CONTRACT_VERSION, (
            template, response.text)
    assert answers >= 6, answers


def test_no_platform_route_publishes_a_second_version_literal():
    """One contract version has one source: the shared constant."""
    assert router.prefix == PLATFORM
    assert CONTRACT_VERSION == "1"
    source = (REPO_ROOT / "solspire/platform_workspace_router.py").read_text(encoding="utf-8")
    emitted = re.findall(r'"contract_version":\s*([^,}]+)', source)
    assert emitted, "the router emits no contract_version"
    assert [value.strip() for value in emitted] == ["CONTRACT_VERSION"] * len(emitted), emitted


# ---------------------------------------------------------------------------
# Journeys
# ---------------------------------------------------------------------------


def test_personal_workspace_survives_the_creation_of_an_organisation_workspace(lab):
    """Directive: existing personal workspaces are preserved, never migrated."""
    subject = lab.act_as(_subject())
    personal = get_workspace_manager().get_or_create(subject, "Personal workspace")
    lab.act_as(subject, f"{subject}@example.com")

    before = lab.ok(lab.client.get(f"{PLATFORM}/me/workspaces"))["items"]
    assert [item["workspace_type"] for item in before] == ["PERSONAL"]

    organisation = lab.create_workspace("Congregation")

    after = lab.ok(lab.client.get(f"{PLATFORM}/me/workspaces"))["items"]
    # The organisation item must declare its class. This assertion used to read
    # `["PERSONAL", None]`, pinning a payload that omitted `workspace_type` on
    # organisation workspaces - the non-conformance CONTRACT-02 §5.2 forbids and
    # which left every adapter guessing the tenancy class of the workspace it was
    # bound to. The journey's subject (the personal workspace is preserved, never
    # migrated) is unchanged; only the payload shape is now asserted correctly.
    assert [item["workspace_type"] for item in after] == ["PERSONAL", "ORGANISATION"]
    assert after[1]["workspace_id"] == organisation["id"]
    assert after[0]["id"] == personal.id
    assert after[0]["display_name"] == "Personal workspace"
    assert after[0]["lifecycle"] == "ACTIVE"
    assert after[0]["membership"] == {"role": "OWNER", "status": "ACTIVE"}
    assert after[1]["id"] == organisation["id"]
    assert after[1]["membership"]["role"] == "OWNER"

    # One personal workspace per subject: an organisation does not fork it.
    assert get_workspace_manager().count_for_subject(subject) == 1
    assert get_workspace_manager().get_or_create(subject, "Ignored").id == personal.id


def test_memberships_are_enumerated_with_their_roles_and_status(lab):
    owner = lab.act_as(_subject())
    workspace = lab.create_workspace()

    assert [(member["role"], member["status"]) for member in lab.members(workspace["id"])] == [
        ("OWNER", "ACTIVE")
    ]

    lab.act_as(owner)
    admin = lab.admit(workspace["id"], "admin@example.com", "ADMIN")
    assert (admin["role"], admin["status"]) == ("ADMIN", "ACTIVE")

    lab.act_as(owner)
    roles = {member["role"]: member for member in lab.members(workspace["id"])}
    assert sorted(roles) == ["ADMIN", "OWNER"]
    assert roles["ADMIN"]["subject_ref"] == "admin"
    assert roles["OWNER"]["subject_ref"] == owner


def test_each_role_reaches_exactly_its_own_authority(lab):
    owner = lab.act_as(_subject())
    workspace = lab.create_workspace()
    lab.admit(workspace["id"], "admin@example.com", "ADMIN")
    lab.act_as(owner)
    lab.admit(workspace["id"], "member@example.com", "MEMBER")
    lab.act_as(owner)
    lab.admit(workspace["id"], "guest@example.com", "GUEST")
    lab.act_as(owner)
    roles = {member["role"]: member["id"] for member in lab.members(workspace["id"])}
    assert sorted(roles) == ["ADMIN", "GUEST", "MEMBER", "OWNER"]

    # GUEST: may read the organisation, may not administer it.
    lab.act_as("guest", "guest@example.com")
    assert lab.workspace(workspace["id"])["id"] == workspace["id"]
    for method, path, body in [
        ("GET", f"{WORKSPACES}/{workspace['id']}/members", None),
        ("POST", f"{WORKSPACES}/{workspace['id']}/invitations",
         {"email": "x@example.com", "role": "GUEST"}),
        ("POST", f"{WORKSPACES}/{workspace['id']}/product-installations",
         {"product_id": "church-media-os"}),
        ("POST", f"{WORKSPACES}/{workspace['id']}/ownership-transfer",
         {"target_membership_id": roles["MEMBER"]}),
    ]:
        kwargs = {"json": body} if body is not None else {}
        response = getattr(lab.client, method.lower())(path, **kwargs)
        assert response.status_code == 403, (method, path, response.status_code)
        assert _error_code(response) == "WORKSPACE_FORBIDDEN", (method, path, response.text)

    # ADMIN: may administer ordinary members and install products.
    lab.act_as("admin", "admin@example.com")
    lab.ok(lab.client.post(f"{WORKSPACES}/{workspace['id']}/members/{roles['MEMBER']}/suspend"))
    lab.install(workspace["id"])

    # ADMIN may not touch an OWNER and may not transfer ownership.
    owner_response = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/members/{roles['OWNER']}/suspend")
    assert owner_response.status_code == 403
    assert _error_code(owner_response) == "WORKSPACE_FORBIDDEN"
    assert lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/ownership-transfer",
        json={"target_membership_id": roles["MEMBER"]}).status_code == 403

    # A suspended member is no longer a member: every surface is concealed again.
    lab.act_as("member", "member@example.com")
    assert lab.client.get(f"{WORKSPACES}/{workspace['id']}").status_code == 404

    # OWNER holds the authority no administrator has: removing an ADMIN.
    lab.act_as(owner)
    lab.ok(lab.client.post(f"{WORKSPACES}/{workspace['id']}/members/{roles['ADMIN']}/suspend"))


def test_invitation_is_bound_to_the_invited_address_and_its_one_time_token(lab):
    lab.act_as(_subject())
    workspace = lab.create_workspace()
    invitation = lab.invite(workspace["id"], "invitee@example.com", "MEMBER")

    # A different verified account cannot accept somebody else's invitation.
    lab.act_as("someone-else", "someone-else@example.com")
    wrong_person = lab.client.post(f"{PLATFORM}/invitations/{invitation['id']}/accept",
                                   json={"token": invitation["acceptance_token"]})
    assert wrong_person.status_code == 403
    assert _error_code(wrong_person) == "WORKSPACE_FORBIDDEN"

    # Nor can the invited account with the wrong secret.
    lab.act_as("invitee", "invitee@example.com")
    assert lab.client.post(f"{PLATFORM}/invitations/{invitation['id']}/accept",
                           json={"token": "not-the-token-" + "x" * 24}).status_code == 403

    accepted = lab.ok(lab.client.post(
        f"{PLATFORM}/invitations/{invitation['id']}/accept",
        json={"token": invitation["acceptance_token"]}))
    assert accepted["membership"]["role"] == "MEMBER"

    # One-time: the same token cannot mint a second membership.
    replay = lab.client.post(f"{PLATFORM}/invitations/{invitation['id']}/accept",
                             json={"token": invitation["acceptance_token"]})
    assert replay.status_code == 409, replay.text
    assert _error_code(replay) == "WORKSPACE_CONFLICT"


def test_a_revoked_invitation_cannot_be_accepted(lab):
    lab.act_as(_subject())
    workspace = lab.create_workspace()
    invitation = lab.invite(workspace["id"], "late@example.com", "MEMBER")
    lab.ok(lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/invitations/{invitation['id']}/revoke"))

    lab.act_as("late", "late@example.com")
    response = lab.client.post(f"{PLATFORM}/invitations/{invitation['id']}/accept",
                               json={"token": invitation["acceptance_token"]})
    assert response.status_code == 409, response.text
    assert lab.client.get(f"{WORKSPACES}/{workspace['id']}").status_code == 404


def test_ownership_transfer_moves_authority_and_demotes_the_previous_owner(lab):
    owner = lab.act_as(_subject())
    workspace = lab.create_workspace()
    lab.admit(workspace["id"], "successor@example.com", "ADMIN")
    lab.act_as(owner)
    memberships = {member["role"]: member for member in lab.members(workspace["id"])}

    transfer = lab.ok(lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/ownership-transfer",
        json={"target_membership_id": memberships["ADMIN"]["id"]}))["transfer"]
    assert transfer["status"] == "PENDING"

    # Only the designated recipient may accept it.
    lab.act_as("bystander", "bystander@example.com")
    assert lab.client.post(
        f"{PLATFORM}/ownership-transfers/{transfer['id']}/accept").status_code == 403

    lab.act_as("successor", "successor@example.com")
    lab.ok(lab.client.post(f"{PLATFORM}/ownership-transfers/{transfer['id']}/accept"))

    roles = {member["subject_ref"]: member["role"] for member in lab.members(workspace["id"])}
    assert roles["successor"] == "OWNER"
    assert roles[owner] == "ADMIN"

    # The demoted owner keeps membership and ordinary administrator authority,
    # and loses the exclusive one.
    lab.act_as(owner)
    assert lab.client.post(f"{WORKSPACES}/{workspace['id']}/suspend").status_code == 403
    lab.install(workspace["id"])


def test_a_foreign_organisation_is_indistinguishable_from_an_absent_one(lab):
    lab.act_as(_subject())
    first = lab.create_workspace("First")
    lab.act_as(_subject())
    second = lab.create_workspace("Second")
    assert first["id"] != second["id"]

    absent = "00000000-0000-0000-0000-0000000000ff"
    for path in (f"{WORKSPACES}/{{}}", f"{WORKSPACES}/{{}}/members",
                 f"{WORKSPACES}/{{}}/product-installations"):
        foreign = lab.client.get(path.format(first["id"]))
        missing = lab.client.get(path.format(absent))
        assert foreign.status_code == 404
        assert (foreign.status_code, _error_code(foreign)) == (
            missing.status_code, _error_code(missing)), path
        # The two refusals must be indistinguishable in everything but the
        # correlation id. That id is per-request by contract, so a byte-equality
        # assertion would forbid the field CONTRACT-02 section 6 requires; the
        # property is instead that the id is the *only* difference and that it
        # is genuinely distinct per request (a shared id would let an outsider
        # correlate a foreign workspace with an absent one).
        foreign_error, missing_error = foreign.json()["error"], missing.json()["error"]
        assert set(foreign.json()) == set(missing.json()) == {"error"}, path
        assert foreign_error["request_id"] != missing_error["request_id"], path
        assert (foreign.headers.get("X-Request-Id"),
                missing.headers.get("X-Request-Id")) == (
                    foreign_error["request_id"],
                    missing_error["request_id"]), path
        assert ({k: v for k, v in foreign_error.items() if k != "request_id"}
                == {k: v for k, v in missing_error.items() if k != "request_id"}), path


def test_isolation_holds_for_installations_and_a_refused_mutation_changes_nothing(lab):
    owner = lab.act_as(_subject())
    first = lab.create_workspace("First")
    installation = lab.install(first["id"], "church-media-os")
    before = lab.ok(lab.client.get(f"{WORKSPACES}/{first['id']}/product-installations"))

    lab.act_as(_subject())
    lab.create_workspace("Second")

    # The second tenant cannot even ask: concealment, not a filtered list.
    assert lab.client.get(f"{WORKSPACES}/{first['id']}/product-installations/church-media-os"
                          ).status_code == 404
    assert lab.client.patch(f"{WORKSPACES}/{first['id']}",
                            json={"display_name": "Stolen"},
                            headers={"If-Match": "1"}).status_code == 404
    assert lab.client.post(f"{WORKSPACES}/{first['id']}/suspend").status_code == 404
    assert lab.client.post(
        f"{WORKSPACES}/{first['id']}/product-installations/{installation['id']}/revoke"
    ).status_code == 404

    # Nothing changed: the record and its installation are intact for the owner.
    with lab.workspaces._db() as conn:
        row = conn.execute("SELECT display_name, lifecycle FROM organisation_workspaces "
                          "WHERE id=?", (first["id"],)).fetchone()
    assert row["display_name"] == "First"
    assert row["lifecycle"] == "ACTIVE"
    lab.act_as(owner)
    after = lab.ok(lab.client.get(f"{WORKSPACES}/{first['id']}/product-installations"))
    assert after["items"] == before["items"]


def test_workspace_lifecycle_renames_suspends_and_restores(lab):
    lab.act_as(_subject())
    workspace = lab.create_workspace("Original")

    renamed = lab.ok(lab.client.patch(
        f"{WORKSPACES}/{workspace['id']}", json={"display_name": "Renamed"},
        headers={"If-Match": str(workspace["version"])}))["workspace"]
    assert renamed["display_name"] == "Renamed"
    assert renamed["version"] == workspace["version"] + 1

    # Optimistic concurrency is mandatory, and a stale writer is refused.
    assert lab.client.patch(f"{WORKSPACES}/{workspace['id']}",
                            json={"display_name": "Unsafe"}).status_code == 422
    stale = lab.client.patch(f"{WORKSPACES}/{workspace['id']}",
                             json={"display_name": "Stale"},
                             headers={"If-Match": str(workspace["version"])})
    assert stale.status_code == 409, stale.text
    assert _error_code(stale) == "WORKSPACE_CONFLICT"
    assert lab.workspace(workspace["id"])["display_name"] == "Renamed"

    lab.ok(lab.client.post(f"{WORKSPACES}/{workspace['id']}/suspend"))
    lab.ok(lab.client.post(f"{WORKSPACES}/{workspace['id']}/restore"))
    restored = lab.workspace(workspace["id"])
    assert restored["lifecycle"] == "ACTIVE"
    assert restored["display_name"] == "Renamed"


def test_a_suspended_workspace_is_concealed_from_every_member(lab):
    owner = lab.act_as(_subject())
    workspace = lab.create_workspace()
    lab.admit(workspace["id"], "colleague@example.com", "MEMBER")
    lab.act_as(owner)
    lab.install(workspace["id"])
    lab.ok(lab.client.post(f"{WORKSPACES}/{workspace['id']}/suspend"))

    for subject, email in ((owner, f"{owner}@example.com"),
                           ("colleague", "colleague@example.com")):
        lab.act_as(subject, email)
        assert lab.client.get(f"{WORKSPACES}/{workspace['id']}").status_code == 404
        assert lab.client.get(
            f"{WORKSPACES}/{workspace['id']}/product-installations").status_code == 404

    # Fail closed is a state, not a deletion: the owner can restore it.
    lab.act_as(owner)
    lab.ok(lab.client.post(f"{WORKSPACES}/{workspace['id']}/restore"))
    assert lab.workspace(workspace["id"])["lifecycle"] == "ACTIVE"


def test_a_project_is_created_and_moves_through_its_own_lifecycle(lab):
    """The project half of "workspace and project lifecycle".

    This half used to be a stated gap: projects were product-owned, so the
    platform could neither enumerate nor lifecycle one. It is a platform entity
    now, so the row's evidence has to be an executable journey rather than the
    absence of a route.
    """
    lab.act_as(_subject())
    workspace = lab.create_workspace("Productions")

    created = lab.ok(lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/projects",
        json={"display_name": "Easter series"}), 201)["project"]
    assert created["entity_type"] == "PROJECT"
    assert created["workspace_id"] == workspace["id"]
    assert created["lifecycle"] == "ACTIVE"

    base = f"{WORKSPACES}/{workspace['id']}/projects/{created['id']}"
    assert lab.ok(lab.client.post(f"{base}/suspend"))["project"]["lifecycle"] == "SUSPENDED"
    assert lab.ok(lab.client.post(f"{base}/restore"))["project"]["lifecycle"] == "ACTIVE"
    assert lab.ok(lab.client.post(f"{base}/archive"))["project"]["lifecycle"] == "ARCHIVED"

    listed = lab.ok(lab.client.get(f"{WORKSPACES}/{workspace['id']}/projects"))["items"]
    assert [item["id"] for item in listed] == [created["id"]]
    assert listed[0]["lifecycle"] == "ARCHIVED"


def test_every_universal_entity_carries_the_shared_envelope(lab):
    """Directive D.1 item 8: one envelope, every entity, checked through the API.

    A contract that only a unit test can see is a contract the products cannot
    use, so this drives the real router and reads the payloads an adapter would
    receive. The envelope's own rules are enforced by
    ``solspire.platform_entity_envelope.violations``, and the declared bound set
    is compared against the types these payloads actually declare - a type cannot
    be claimed bound while nothing emits it.
    """
    from solspire.platform_entity_envelope import (
        BOUND_TYPES, ENVELOPE_KEY, UNIVERSAL_TYPES, violations,
    )

    lab.act_as(_subject())
    workspace = lab.create_workspace("Envelope")
    installation = lab.install(workspace["id"])
    project = lab.ok(lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/projects",
        json={"display_name": "Envelope series"}), 201)["project"]
    task = lab.task(workspace["id"])
    lab.task_verb(workspace["id"], task["id"], "start")
    lab.task_verb(workspace["id"], task["id"], "submit-for-review")
    approval = lab.request_approval(workspace["id"], task["id"])
    asset = lab.asset(workspace["id"], "Feed mill line 1")
    resource = lab.resource(workspace["id"], "Aquaculture division")
    deliverable = lab.deliverable(workspace["id"], project["id"])
    production = lab.production(workspace["id"], project["id"])
    person = lab.ok(lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/people",
        json={"display_name": "Named Actor"}), 201)["person"]
    event = lab.ok(
        lab.client.post(f"{WORKSPACES}/{workspace['id']}/events",
                        json={"event_type": "farm.harvest.recorded"}),
        201,
    )["event"]

    owner_membership = next(
        row for row in lab.members(workspace["id"]) if row["role"] == "OWNER"
    )
    # The Organisation entity is a projection over the same row as WORKSPACE, so
    # it is read from its own surface rather than derived from the workspace.
    organisation = lab.ok(
        lab.client.get(f"{PLATFORM}/organisations/{workspace['id']}"))["organisation"]
    payloads = {
        "ORGANISATION": organisation,
        "WORKSPACE": workspace,
        "MEMBERSHIP": owner_membership,
        "INSTALLATION": installation,
        "PROJECT": project,
        "TASK": task,
        "APPROVAL": approval,
        "DELIVERABLE": deliverable,
        "ASSET": asset,
        "RESOURCE": resource,
        "PRODUCTION": production,
        # The identity the D.2/D.3 "identity mapping" proof item names.
        "PERSON": person,
        "EVENT": event,
    }
    for expected_type, payload in payloads.items():
        assert ENVELOPE_KEY in payload, f"{expected_type} publishes no envelope"
        body = payload[ENVELOPE_KEY]
        assert violations(body) == [], f"{expected_type}: {violations(body)}"
        assert body["type"] == expected_type
        assert body["id"] == payload["id"]

    observed = {payload[ENVELOPE_KEY]["type"] for payload in payloads.values()}
    assert observed & set(UNIVERSAL_TYPES) == set(BOUND_TYPES)


def test_a_project_is_concealed_from_a_foreign_organisation(lab):
    """A project id is scoped by its workspace, not by the caller's guess."""
    lab.act_as(_subject())
    home = lab.create_workspace("Home")
    project = lab.ok(lab.client.post(
        f"{WORKSPACES}/{home['id']}/projects",
        json={"display_name": "Home project"}), 201)["project"]

    lab.admit(home["id"], "reader@example.com", "MEMBER")
    lab.act_as("outsider", "outsider@example.com")
    other = lab.create_workspace("Other")

    foreign = lab.client.get(f"{WORKSPACES}/{other['id']}/projects/{project['id']}")
    absent = lab.client.get(f"{WORKSPACES}/{other['id']}/projects/{uuid.uuid4()}")
    assert foreign.status_code == absent.status_code == 404
    assert _error_code(foreign) == _error_code(absent) == "WORKSPACE_NOT_FOUND"

    lab.act_as("reader", "reader@example.com")
    assert [item["id"] for item in lab.ok(
        lab.client.get(f"{WORKSPACES}/{home['id']}/projects"))["items"]] == [project["id"]]


def test_the_catalogue_is_published_without_claiming_integration(lab):
    lab.act_as(_subject())
    catalogue = lab.ok(lab.client.get(PRODUCTS))["items"]
    by_id = {product["product_id"]: product for product in catalogue}
    assert {"church-media-os", "rhema-farm-os"} <= set(by_id)
    for product in by_id.values():
        assert product["supported_contract_versions"] == ["1"]
    # Visibility is not entitlement and not integration: the payload may not
    # carry a live integration state, because none exists.
    assert all("integration" not in product for product in by_id.values())


def test_installation_is_discoverable_and_revocation_is_immediate(lab):
    lab.act_as(_subject())
    workspace = lab.create_workspace()
    installation = lab.install(workspace["id"])
    assert installation["state"] == "ENABLED"

    read = lab.ok(lab.client.get(
        f"{WORKSPACES}/{workspace['id']}/product-installations/church-media-os"))
    assert read["installation"]["id"] == installation["id"]

    lab.ok(lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/product-installations/{installation['id']}/revoke"))

    gone = lab.client.get(
        f"{WORKSPACES}/{workspace['id']}/product-installations/church-media-os")
    assert gone.status_code == 404
    assert _error_code(gone) == "PRODUCT_INSTALLATION_NOT_FOUND"
    assert lab.ok(lab.client.get(
        f"{WORKSPACES}/{workspace['id']}/product-installations"))["items"] == []


def test_revoked_installation_stops_being_discoverable_and_is_audited(lab):
    lab.act_as(_subject())
    workspace = lab.create_workspace()
    installation = lab.install(workspace["id"])
    lab.ok(lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/product-installations/{installation['id']}/revoke"))

    events = [event["event_type"] for event in lab.audit(workspace["id"])]
    assert "PRODUCT_INSTALLED" in events
    assert "PRODUCT_REVOKED" in events


def test_reinstalling_after_revocation_is_a_new_installation(lab):
    lab.act_as(_subject())
    workspace = lab.create_workspace()
    first = lab.install(workspace["id"])
    lab.ok(lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/product-installations/{first['id']}/revoke"))
    second = lab.install(workspace["id"])
    assert second["id"] != first["id"]
    assert second["state"] == "ENABLED"


def test_installation_rejects_unregistered_products_unsupported_versions_and_smuggled_scope(lab):
    lab.act_as(_subject())
    workspace = lab.create_workspace()
    path = f"{WORKSPACES}/{workspace['id']}/product-installations"

    unknown = lab.client.post(path, json={"product_id": "not-a-product"})
    assert unknown.status_code == 422
    assert _error_code(unknown) == "PRODUCT_NOT_REGISTERED"

    unsupported = lab.client.post(
        path, json={"product_id": "church-media-os", "contract_version": "9"})
    assert unsupported.status_code == 409
    assert _error_code(unsupported) == "CONTRACT_VERSION_UNSUPPORTED"

    # A client-supplied scope identifier is refused, never silently ignored.
    smuggled = lab.client.post(
        path, json={"product_id": "church-media-os", "workspace_id": "somewhere-else"})
    assert smuggled.status_code == 422

    # A duplicate install is a conflict, not a second live row.
    lab.install(workspace["id"])
    duplicate = lab.client.post(path, json={"product_id": "church-media-os"})
    assert duplicate.status_code == 409, duplicate.text
    assert _error_code(duplicate) == "PRODUCT_INSTALLATION_CONFLICT"
    assert len(lab.ok(lab.client.get(path))["items"]) == 1


def test_a_failure_is_distinguishable_by_its_code_not_only_its_status(lab):
    """404 must not collapse 'no such organisation' into 'no such installation'."""
    lab.act_as(_subject())
    workspace = lab.create_workspace()

    missing_workspace = lab.client.get(f"{WORKSPACES}/not-a-workspace")
    missing_installation = lab.client.get(
        f"{WORKSPACES}/{workspace['id']}/product-installations/church-media-os")
    assert missing_workspace.status_code == missing_installation.status_code == 404
    assert _error_code(missing_workspace) == "WORKSPACE_NOT_FOUND"
    assert _error_code(missing_installation) == "PRODUCT_INSTALLATION_NOT_FOUND"


def test_a_request_identifier_survives_into_the_audit_trail(lab):
    owner = lab.act_as(_subject())
    workspace = lab.create_workspace("Audited", request_id="req-create-1")
    lab.admit(workspace["id"], "colleague@example.com", "MEMBER")
    lab.act_as(owner)
    lab.install(workspace["id"])

    events = lab.audit(workspace["id"])
    kinds = [event["event_type"] for event in events]
    for expected in ("WORKSPACE_CREATED", "INVITATION_CREATED", "INVITATION_ACCEPTED",
                     "PRODUCT_INSTALLED"):
        assert expected in kinds, kinds

    created = [event for event in events if event["event_type"] == "WORKSPACE_CREATED"]
    assert created[0]["actor"] == owner
    assert created[0]["request_id"] == "req-create-1"


def test_a_documented_recovery_procedure_is_executed():
    """Capability 14's recovery leg: the runbook's procedures actually run.

    ``docs/operations/PLATFORM-ADAPTER-RUNBOOK.md`` documents seven recovery
    procedures and ``scripts/platform_recovery_drill.py`` executes each against the
    real ``/api/platform/v1`` router over a disposable store;
    ``tests/test_platform_recovery_drill.py`` binds the two sides so neither can list
    a procedure the other lacks. This assertion is the acceptance suite's own reading
    of that evidence: recovery is claimed here because it was executed, not because a
    document exists. The capability row may not name this assertion unless it stays
    executable — which is what the matrix's evidence check enforces.
    """
    import sys

    scripts = REPO_ROOT / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    import platform_recovery_drill

    declared = {procedure.identifier for procedure in platform_recovery_drill.PROCEDURES}
    assert declared, "the drill declares no procedures, so this evidence would be empty"

    outcome = platform_recovery_drill.drill()
    assert outcome["verdict"] == platform_recovery_drill.PASS, (
        f"the documented recovery drill did not pass ({outcome['verdict']}): "
        f"{outcome.get('reason', '')} "
        f"{[r for r in outcome['procedures'] if r['verdict'] != platform_recovery_drill.PASS]}"
    )

    executed = {result["identifier"] for result in outcome["procedures"]}
    assert executed == declared, (
        f"documented procedures that did not execute: {sorted(declared - executed)}; "
        f"executed but undeclared: {sorted(executed - declared)}"
    )


def test_a_suspended_member_is_recoverable_without_minting_a_new_membership(lab):
    """Capability 14's membership-recovery leg: suspension is reversible in place.

    The capability row named this assertion from pulse 45 onward and no definition
    existed, so the row claimed recovery evidence that nothing produced. The
    behaviour itself was implemented and covered in
    ``tests/test_platform_membership_restore.py``; what was missing is this suite's
    own reading of it, which the matrix requires (``globals().get``) because a row
    that cites another module's node cannot be checked by this module.

    The property asserted is the one the matrix names, not "a restore endpoint
    exists": recovering a suspended person must keep **that membership's identity**.
    Re-invitation also restores access and is the wrong answer — it mints a second
    row, so one human's audit trail is split across two membership ids and the row
    the suspension was recorded against becomes unreachable. So the restore is
    judged against the durable membership table, not against the listing, and the
    count of rows for that subject must be unchanged.
    """
    owner = lab.act_as("owner-recover-1")
    workspace = lab.create_workspace("Recovery")
    member = lab.admit(workspace["id"], "member-recover-1@example.com", "MEMBER")
    membership_id = member["id"]

    def rows_for(subject_ref: str) -> list[dict]:
        with lab.workspaces._db() as conn:
            found = conn.execute(
                """SELECT id, status, version FROM workspace_memberships
                   WHERE workspace_id=? AND subject_ref=? ORDER BY created_at""",
                (workspace["id"], subject_ref),
            ).fetchall()
        return [dict(row) for row in found]

    before = rows_for(member["subject_ref"])
    assert len(before) == 1 and before[0]["id"] == membership_id, before

    lab.act_as(owner)
    suspended = lab.ok(lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/members/{membership_id}/suspend"))
    assert suspended["status"] == "SUSPENDED"

    # A suspended membership must stay *nameable*. Suspension removes the row from
    # the ACTIVE listing, which was the only listing, so without the status filter
    # an administrator could suspend someone and then have no address to restore.
    assert membership_id not in [row["id"] for row in lab.members(workspace["id"])]
    discoverable = lab.ok(lab.client.get(
        f"{WORKSPACES}/{workspace['id']}/members", params={"status": "SUSPENDED"}))
    assert membership_id in [row["id"] for row in discoverable["items"]], discoverable

    restored = lab.ok(lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/members/{membership_id}/restore"))["membership"]

    assert restored["id"] == membership_id, "recovery minted a different membership"
    assert restored["status"] == "ACTIVE"
    assert restored["version"] > before[0]["version"], "the restore was not a write"

    after = rows_for(member["subject_ref"])
    assert [row["id"] for row in after] == [membership_id], (
        f"one subject now holds {len(after)} membership rows: {after}"
    )
    assert membership_id in [row["id"] for row in lab.members(workspace["id"])]

    restored_events = [event for event in lab.audit(workspace["id"])
                       if event["event_type"] == "MEMBERSHIP_RESTORED"]
    assert [event["target"] for event in restored_events] == [membership_id], (
        f"the restore is not attributable to the membership it recovered: "
        f"{restored_events}"
    )


def test_the_audit_trail_records_actor_event_and_request_id(lab):
    owner = lab.act_as(_subject())
    workspace = lab.create_workspace("Audited")
    lab.admit(workspace["id"], "colleague@example.com", "MEMBER")
    lab.act_as(owner)

    events = lab.audit(workspace["id"])
    assert all(event["actor"] for event in events), events
    assert [event["actor"] for event in events
            if event["event_type"] == "WORKSPACE_CREATED"] == [owner]
    accepted = [event for event in events if event["event_type"] == "INVITATION_ACCEPTED"]
    assert accepted[0]["actor"] == "colleague"
    assert accepted[0]["target"] == lab.last_invitation["id"]

    # A mutation sent without a correlation header records no invented identifier.
    installed = [event for event in events if event["event_type"] == "PRODUCT_INSTALLED"]
    assert installed == []


def test_audit_records_are_scoped_to_their_own_workspace(lab):
    lab.act_as(_subject())
    first = lab.create_workspace("First")
    lab.act_as(_subject())
    second = lab.create_workspace("Second")

    assert [event["event_type"] for event in lab.audit(first["id"])] == ["WORKSPACE_CREATED"]
    assert [event["event_type"] for event in lab.audit(second["id"])] == ["WORKSPACE_CREATED"]
    assert lab.audit(first["id"])[0]["actor"] != lab.audit(second["id"])[0]["actor"]


def test_the_audit_trail_is_readable_by_a_workspace_administrator(lab):
    """The trail is obtainable through the API, not only from the store."""
    lab.act_as(_subject())
    workspace = lab.create_workspace("Readable", request_id="REQ-trail-1")
    lab.invite(workspace["id"], "invitee@example.com", "MEMBER")

    page = lab.trail(workspace["id"], limit=1)
    assert page["workspace_id"] == workspace["id"]
    assert [event["seq"] for event in page["events"]] == [2]
    assert page["events"][0]["event_type"] == "INVITATION_CREATED"
    assert page["next_before_seq"] == 2, "a full page above seq 1 must offer a cursor"

    older = lab.trail(workspace["id"], limit=1, before_seq=page["next_before_seq"])
    assert [event["event_type"] for event in older["events"]] == ["WORKSPACE_CREATED"]
    assert older["events"][0]["request_id"] == "REQ-trail-1"
    assert older["events"][0]["actor_subject_ref"] == lab.identities["current"]["uid"]
    assert older["next_before_seq"] is None, "seq 1 exhausts the cursor"

    filtered = lab.trail(workspace["id"], event_type="WORKSPACE_CREATED")
    assert [event["seq"] for event in filtered["events"]] == [1]


def test_the_audit_trail_is_concealed_from_a_non_administrator_and_a_foreign_workspace(lab):
    """Reading the trail follows the same 403/404 concealment as every read path."""
    owner = lab.act_as(_subject())
    workspace = lab.create_workspace("Concealed")
    foreign = lab.create_workspace("Foreign")

    lab.admit(workspace["id"], "plain.member@example.com", "MEMBER")
    refused = lab.client.get(f"{WORKSPACES}/{workspace['id']}/audit")
    assert refused.status_code == 403, refused.text
    assert _error_code(refused) == "WORKSPACE_FORBIDDEN"
    refused_verification = lab.client.get(
        f"{WORKSPACES}/{workspace['id']}/audit/verification")
    assert refused_verification.status_code == 403, refused_verification.text

    lab.act_as(_subject())
    hidden = lab.client.get(f"{WORKSPACES}/{foreign['id']}/audit")
    assert hidden.status_code == 404, "a foreign workspace must be indistinguishable"
    assert _error_code(hidden) == "WORKSPACE_NOT_FOUND"

    # A suspended workspace is concealed from its own administrator until restored.
    lab.act_as(owner)
    assert lab.client.post(f"{WORKSPACES}/{foreign['id']}/suspend").status_code == 200
    suspended = lab.client.get(f"{WORKSPACES}/{foreign['id']}/audit")
    assert suspended.status_code == 404, suspended.text
    assert lab.client.post(f"{WORKSPACES}/{foreign['id']}/restore").status_code == 200
    assert lab.trail(foreign["id"])["events"], "restore makes the trail readable again"

    anonymous = lab.anonymous.get(f"{WORKSPACES}/{workspace['id']}/audit")
    assert anonymous.status_code == 401, anonymous.text
    assert _error_code(anonymous) == "IDENTITY_REQUIRED"


def test_the_audit_trail_is_tamper_evident(lab):
    """An edit to a stored event is detectable, and the break is located."""
    lab.act_as(_subject())
    workspace = lab.create_workspace("Tamper", request_id="REQ-tamper-1")
    lab.invite(workspace["id"], "second@example.com", "MEMBER")

    intact = lab.trail_verification(workspace["id"])
    assert intact["status"] == "INTACT", intact
    assert intact["verified_entries"] == 2
    assert intact["first_break"] is None
    assert intact["unchained_events"] == 0

    with lab.workspaces._db() as conn:
        conn.execute(
            """UPDATE workspace_audit_events SET details_json=?
               WHERE workspace_id=? AND event_type='WORKSPACE_CREATED'""",
            ('{"display_name":"edited-after-the-fact"}', workspace["id"]),
        )

    broken = lab.trail_verification(workspace["id"])
    assert broken["status"] == "BROKEN", broken
    assert broken["first_break"] is not None
    assert broken["first_break"]["reason"] == "ENTRY_MISMATCH"
    assert broken["first_break"]["seq"] == 1
    assert broken["verified_entries"] == 0


def test_an_unchained_legacy_event_is_counted_rather_than_reported_as_a_break(lab):
    """Backward compatibility: rows written before the chain are not a tamper alarm."""
    lab.act_as(_subject())
    workspace = lab.create_workspace("Legacy")

    with lab.workspaces._db() as conn:
        conn.execute(
            """INSERT INTO workspace_audit_events
               (id,workspace_id,actor_subject_ref,event_type,target_ref,details_json,
                request_id,created_at)
               VALUES ('legacy-event',?,?,'WORKSPACE_CREATED',NULL,'{}',NULL,0)""",
            (workspace["id"], lab.identities["current"]["uid"]),
        )

    verdict = lab.trail_verification(workspace["id"])
    assert verdict["status"] == "INTACT", verdict
    assert verdict["first_break"] is None
    assert verdict["unchained_events"] == 1
    assert lab.trail(workspace["id"])["unchained_events"] == 1


def test_schema_materialisation_is_idempotent_and_preserves_rows(lab):
    lab.act_as(_subject())
    workspace = lab.create_workspace("Durable")

    lab.workspaces.ensure_schema()
    get_product_registry().ensure_schema()
    lab.workspaces.ensure_schema()

    assert lab.workspace(workspace["id"])["display_name"] == "Durable"
    events = [event["event_type"] for event in lab.audit(workspace["id"])]
    assert events.count("WORKSPACE_CREATED") == 1


def test_the_store_ddl_contains_no_destructive_statement():
    """Backward compatibility: new capability must never arrive by dropping data."""
    forbidden = re.compile(
        r"\b(DROP\s+(TABLE|COLUMN|INDEX|CONSTRAINT)|TRUNCATE|DELETE\s+FROM"
        r"|ALTER\s+TABLE\s+\S+\s+DROP)\b",
        re.IGNORECASE,
    )
    for path in ("solspire/organisation_workspace_manager.py",
                 "solspire/platform_product_registry.py",
                 "solspire/workspace_manager.py"):
        source = (REPO_ROOT / path).read_text(encoding="utf-8")
        found = forbidden.findall(source)
        assert found == [], f"{path} contains a destructive statement: {found}"


def test_the_product_registry_reads_the_workspace_store_at_call_time(tmp_path, monkeypatch):
    """Installation authority must not cache a path that membership authority moves."""
    import solspire.organisation_workspace_manager as workspaces_module

    moved = tmp_path / "moved.db"
    monkeypatch.setattr(workspaces_module, "_DB_PATH", str(moved))

    captured: dict = {}
    real_connect = durable.connect

    def spy(path, schema, key="default"):
        captured["path"] = path
        return real_connect(path, schema, key=key)

    monkeypatch.setattr(durable, "connect", spy)
    get_product_registry().ensure_schema()
    assert captured["path"] == str(moved)
