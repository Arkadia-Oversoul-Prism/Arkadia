"""The universal Task entity and the approval checkpoint that governs completion.

Directive section D.1 items 12 and 13 require *governed task execution* and
*human approval checkpoints*. Both halves are asserted here against the live
application: a task has a platform identity and lifecycle, and ``COMPLETED`` is
unreachable without a recorded approval that the requester did not issue.

Every detector reads the live route table, durable schema or audit store, so a
row that silently stops being true reddens this module instead of being restated
in prose.
"""
from __future__ import annotations

import json
import os

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from api.auth import require_auth
from solspire import organisation_workspace_manager as workspaces_module
from solspire import platform_task_entity as tasks_module
from solspire import workspace_manager as personal_module
from solspire.organisation_workspace_manager import OrganisationWorkspaceManager
from solspire.platform_product_registry import get_product_registry
from solspire.platform_task_entity import (
    LIFECYCLES,
    PlatformTaskManager,
    get_task_manager,
)
from solspire.platform_workspace_router import router

PLATFORM = "/api/platform/v1"
WORKSPACES = f"{PLATFORM}/organisation-workspaces"
CONTRACT_VERSION = "1"

OWNER = "owner-task-1"
ADMIN = "admin-task-1"
SECOND_ADMIN = "admin-task-2"
MEMBER = "member-task-1"
GUEST = "guest-task-1"
FOREIGN = "foreign-task-1"


def _error_code(response) -> str | None:
    body = response.json()
    return (body.get("error") or {}).get("code")


class Lab:
    def __init__(self, client: TestClient, anonymous: TestClient,
                 workspaces: OrganisationWorkspaceManager, identities: dict):
        self.client = client
        self.anonymous = anonymous
        self.workspaces = workspaces
        self.identities = identities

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

    def workspace(self, name: str = "Acme") -> dict:
        return self.ok(
            self.client.post(WORKSPACES, json={"display_name": name}), 201
        )["workspace"]

    def admit(self, workspace_id: str, uid: str, role: str = "MEMBER") -> dict:
        invitation = self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/invitations",
                             json={"email": f"{uid}@example.com", "role": role}),
            201,
        )["invitation"]
        self.act_as(uid)
        return self.ok(self.client.post(
            f"{PLATFORM}/invitations/{invitation['id']}/accept",
            json={"token": invitation["acceptance_token"]},
        ))["membership"]

    def project(self, workspace_id: str, name: str = "Series") -> dict:
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/projects",
                             json={"display_name": name}),
            201,
        )["project"]

    def task(self, workspace_id: str, name: str = "Rough cut", **extra) -> dict:
        return self.ok(
            self.client.post(f"{WORKSPACES}/{workspace_id}/tasks",
                             json={"display_name": name, **extra}),
            201,
        )["task"]

    def in_review(self, workspace_id: str, name: str = "Rough cut") -> dict:
        task = self.task(workspace_id, name)
        self.ok(self.client.post(f"{WORKSPACES}/{workspace_id}/tasks/{task['id']}/start"))
        return self.ok(self.client.post(
            f"{WORKSPACES}/{workspace_id}/tasks/{task['id']}/submit-for-review"))["task"]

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

    def audit(self, workspace_id: str) -> list[dict]:
        with self.workspaces._db() as conn:
            rows = conn.execute(
                """SELECT event_type, actor_subject_ref, target_ref, request_id, details_json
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
                "details": json.loads(row["details_json"]),
            }
            for row in rows
        ]


def _bare_app() -> FastAPI:
    app = FastAPI()
    app.include_router(router)
    return app


@pytest.fixture
def lab(tmp_path, monkeypatch) -> Lab:
    if os.environ.get("ARKADIA_TEST_DATABASE_URL"):
        monkeypatch.setenv("DATABASE_URL", os.environ["ARKADIA_TEST_DATABASE_URL"])
    else:
        monkeypatch.delenv("DATABASE_URL", raising=False)
        monkeypatch.setattr(workspaces_module, "_DB_PATH", str(tmp_path / "platform.db"))
        monkeypatch.setattr(personal_module, "_DB_PATH", str(tmp_path / "platform.db"))

    workspaces = OrganisationWorkspaceManager()
    workspaces.ensure_schema()
    get_product_registry().ensure_schema()
    PlatformTaskManager().ensure_schema()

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
        yield Lab(client=client, anonymous=anonymous, workspaces=workspaces,
                  identities=identities)
        app.dependency_overrides.pop(require_auth, None)


# ---------------------------------------------------------------------------
# Identity, lifecycle and the published contract
# ---------------------------------------------------------------------------


def test_a_task_is_created_listed_and_read_with_the_contract_version(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    task = lab.task(workspace["id"], "Rough cut")

    assert task["entity_type"] == "TASK"
    assert task["workspace_id"] == workspace["id"]
    assert task["lifecycle"] == "OPEN"
    assert task["created_by"] == OWNER
    assert task["project_id"] is None
    assert task["assignee_ref"] is None
    assert task["review_submitted_at"] is None
    assert task["source_product"] is None and task["external_ref"] is None

    listed = lab.ok(lab.client.get(f"{WORKSPACES}/{workspace['id']}/tasks"))
    assert [item["id"] for item in listed["items"]] == [task["id"]]

    read = lab.ok(lab.client.get(
        f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}"))["task"]
    assert read == task


def test_the_published_lifecycle_set_is_the_entity_contract(lab):
    """The API accepts no lifecycle the entity does not declare."""
    assert LIFECYCLES == ("OPEN", "IN_PROGRESS", "READY_FOR_REVIEW",
                          "COMPLETED", "CANCELLED")
    lab.act_as(OWNER)
    workspace = lab.workspace()
    smuggled = lab.client.post(f"{WORKSPACES}/{workspace['id']}/tasks",
                               json={"display_name": "Sneaky",
                                     "lifecycle": "COMPLETED"})
    assert smuggled.status_code == 422, smuggled.text
    smuggled_workspace = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/tasks",
        json={"display_name": "Sneaky", "workspace_id": "elsewhere"})
    assert smuggled_workspace.status_code == 422, smuggled_workspace.text


@pytest.mark.parametrize("method,path,body", [
    ("get", f"{WORKSPACES}/w/tasks", None),
    ("post", f"{WORKSPACES}/w/tasks", {"display_name": "x"}),
    ("get", f"{WORKSPACES}/w/tasks/t", None),
    ("patch", f"{WORKSPACES}/w/tasks/t", {"display_name": "x"}),
    ("post", f"{WORKSPACES}/w/tasks/t/start", None),
    ("post", f"{WORKSPACES}/w/tasks/t/submit-for-review", None),
    ("post", f"{WORKSPACES}/w/tasks/t/cancel", None),
    ("post", f"{WORKSPACES}/w/tasks/t/complete", None),
    ("post", f"{WORKSPACES}/w/tasks/t/approvals", None),
    ("get", f"{WORKSPACES}/w/tasks/t/approvals", None),
    ("get", f"{WORKSPACES}/w/approvals/a", None),
    ("post", f"{WORKSPACES}/w/approvals/a/decision", {"decision": "APPROVED"}),
])
def test_every_task_route_refuses_an_anonymous_caller(lab, method, path, body):
    call = getattr(lab.anonymous, method)
    response = call(path, json=body) if body is not None else call(path)
    assert response.status_code == 401, response.text


def test_a_member_and_a_guest_read_but_cannot_mutate(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    task = lab.task(workspace["id"])
    for uid, role in ((MEMBER, "MEMBER"), (GUEST, "GUEST")):
        lab.act_as(OWNER)
        lab.admit(workspace["id"], uid, role)
        lab.act_as(uid)
        listed = lab.ok(lab.client.get(f"{WORKSPACES}/{workspace['id']}/tasks"))
        assert listed["items"][0]["id"] == task["id"]
        for path, payload in (
            (f"{WORKSPACES}/{workspace['id']}/tasks", {"display_name": "Nope"}),
            (f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}/start", None),
            (f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}/complete", None),
        ):
            refused = (lab.client.post(path, json=payload) if payload is not None
                       else lab.client.post(path))
            assert refused.status_code == 403, refused.text
            assert _error_code(refused) == "WORKSPACE_FORBIDDEN"

    # The role is the boundary, not the member/non-member split: an ADMIN may.
    lab.act_as(OWNER)
    lab.admit(workspace["id"], ADMIN, "ADMIN")
    lab.act_as(ADMIN)
    started = lab.ok(lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}/start"))["task"]
    assert started["lifecycle"] == "IN_PROGRESS"


# ---------------------------------------------------------------------------
# The governed lifecycle
# ---------------------------------------------------------------------------


def test_the_happy_path_is_open_start_review_approve_complete(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    lab.admit(workspace["id"], ADMIN, "ADMIN")

    lab.act_as(OWNER)
    task = lab.task(workspace["id"])
    assert task["lifecycle"] == "OPEN"

    started = lab.ok(lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}/start"))["task"]
    assert started["lifecycle"] == "IN_PROGRESS"

    reviewed = lab.ok(lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}/submit-for-review"))["task"]
    assert reviewed["lifecycle"] == "READY_FOR_REVIEW"
    assert reviewed["review_submitted_at"] is not None

    approval = lab.request_approval(workspace["id"], task["id"], note="please review")
    assert approval["state"] == "REQUESTED"
    assert approval["requested_by"] == OWNER

    lab.act_as(ADMIN)
    decided = lab.ok(lab.decide(workspace["id"], approval["id"], "APPROVED"))["approval"]
    assert decided["state"] == "APPROVED"
    assert decided["decided_by"] == ADMIN
    assert decided["decided_at"] >= decided["requested_at"]

    completed = lab.ok(lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}/complete"))["task"]
    assert completed["lifecycle"] == "COMPLETED"


def test_completion_is_refused_until_an_approval_has_been_recorded(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    task = lab.in_review(workspace["id"])

    refused = lab.client.post(f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}/complete")
    assert refused.status_code == 409, refused.text
    assert _error_code(refused) == "WORKSPACE_CONFLICT"
    assert "approval" in refused.text.lower()

    # An open request is not a decision either.
    lab.request_approval(workspace["id"], task["id"])
    still_refused = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}/complete")
    assert still_refused.status_code == 409, still_refused.text

    read = lab.ok(lab.client.get(
        f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}"))["task"]
    assert read["lifecycle"] == "READY_FOR_REVIEW"


def test_a_requester_cannot_decide_their_own_approval(lab):
    """Separation of duties, not a role check: an ADMIN cannot self-approve."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    lab.admit(workspace["id"], ADMIN, "ADMIN")

    lab.act_as(ADMIN)
    task = lab.in_review(workspace["id"], "Self-issued")
    approval = lab.request_approval(workspace["id"], task["id"])

    refused = lab.decide(workspace["id"], approval["id"], "APPROVED")
    assert refused.status_code == 403, refused.text
    assert _error_code(refused) == "WORKSPACE_FORBIDDEN"

    # The row is untouched and the task cannot be completed on a refused decision.
    pending = lab.ok(lab.client.get(
        f"{WORKSPACES}/{workspace['id']}/approvals/{approval['id']}"))["approval"]
    assert pending["state"] == "REQUESTED" and pending["decided_by"] is None
    blocked = lab.client.post(f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}/complete")
    assert blocked.status_code == 409, blocked.text


def test_a_rejection_returns_the_task_to_work_and_supersedes_the_request(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    lab.admit(workspace["id"], ADMIN, "ADMIN")
    lab.act_as(OWNER)
    task = lab.in_review(workspace["id"])
    approval = lab.request_approval(workspace["id"], task["id"])

    lab.act_as(ADMIN)
    decided = lab.ok(lab.decide(workspace["id"], approval["id"], "REJECTED",
                                "The colour grade is not the approved LUT"))["approval"]
    assert decided["state"] == "REJECTED"

    lab.act_as(OWNER)
    read = lab.ok(lab.client.get(
        f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}"))["task"]
    assert read["lifecycle"] == "IN_PROGRESS", "a refusal is a recoverable state"

    blocked = lab.client.post(f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}/complete")
    assert blocked.status_code == 409, blocked.text

    # Re-submitting and re-requesting yields a NEW decision; the rejection is not
    # inherited as an approval and the old verdict does not carry forward.
    lab.ok(lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}/submit-for-review"))
    second = lab.request_approval(workspace["id"], task["id"])
    assert second["id"] != approval["id"]
    lab.act_as(ADMIN)
    lab.ok(lab.decide(workspace["id"], second["id"], "APPROVED"))
    lab.act_as(OWNER)
    completed = lab.ok(lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}/complete"))["task"]
    assert completed["lifecycle"] == "COMPLETED"


def test_a_rejection_requires_a_rationale(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    lab.admit(workspace["id"], ADMIN, "ADMIN")
    task = lab.in_review(workspace["id"])
    approval = lab.request_approval(workspace["id"], task["id"])

    lab.act_as(ADMIN)
    refused = lab.decide(workspace["id"], approval["id"], "REJECTED", "no")
    assert refused.status_code == 422, refused.text
    assert _error_code(refused) == "WORKSPACE_INVALID"


def test_a_decided_approval_cannot_be_decided_again(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    lab.admit(workspace["id"], ADMIN, "ADMIN")
    lab.act_as(OWNER)
    lab.admit(workspace["id"], SECOND_ADMIN, "ADMIN")
    lab.act_as(OWNER)
    task = lab.in_review(workspace["id"])
    approval = lab.request_approval(workspace["id"], task["id"])

    lab.act_as(ADMIN)
    lab.ok(lab.decide(workspace["id"], approval["id"], "APPROVED"))
    lab.act_as(SECOND_ADMIN)
    refused = lab.decide(workspace["id"], approval["id"], "REJECTED",
                         "I want to reverse the earlier decision")
    assert refused.status_code == 409, refused.text
    assert _error_code(refused) == "WORKSPACE_CONFLICT"


def test_one_open_approval_request_per_task(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    task = lab.in_review(workspace["id"])
    lab.request_approval(workspace["id"], task["id"])
    refused = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}/approvals", json={})
    assert refused.status_code == 409, refused.text
    assert _error_code(refused) == "WORKSPACE_CONFLICT"


def test_an_approval_that_predates_the_reviewed_state_cannot_complete(lab):
    """A decision about an earlier draft is not a verdict on the current one."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    lab.admit(workspace["id"], ADMIN, "ADMIN")
    lab.act_as(OWNER)
    task = lab.in_review(workspace["id"])
    approval = lab.request_approval(workspace["id"], task["id"])
    lab.act_as(ADMIN)
    lab.ok(lab.decide(workspace["id"], approval["id"], "APPROVED"))

    # Move the review stamp past the decision: the work changed after the verdict.
    with lab.workspaces._db() as conn:
        conn.execute(
            "UPDATE platform_tasks SET review_submitted_at=? WHERE id=?",
            (float(approval["requested_at"]) + 10_000, task["id"]),
        )

    lab.act_as(OWNER)
    refused = lab.client.post(f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}/complete")
    assert refused.status_code == 409, refused.text
    assert "predates" in refused.text.lower()


def test_a_completed_task_is_terminal(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    lab.admit(workspace["id"], ADMIN, "ADMIN")
    lab.act_as(OWNER)
    task = lab.in_review(workspace["id"])
    approval = lab.request_approval(workspace["id"], task["id"])
    lab.act_as(ADMIN)
    lab.ok(lab.decide(workspace["id"], approval["id"], "APPROVED"))
    lab.act_as(OWNER)
    lab.ok(lab.client.post(f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}/complete"))

    for verb in ("start", "submit-for-review", "cancel", "complete"):
        refused = lab.client.post(
            f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}/{verb}")
        assert refused.status_code == 409, (verb, refused.text)

    version = lab.ok(lab.client.get(
        f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}"))["task"]["version"]
    edited = lab.client.patch(
        f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}",
        json={"display_name": "Renamed after completion"},
        headers={"If-Match": str(version)},
    )
    assert edited.status_code == 409, edited.text


def test_a_task_cannot_be_submitted_for_review_before_it_starts(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    task = lab.task(workspace["id"])
    refused = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}/submit-for-review")
    assert refused.status_code == 409, refused.text
    assert _error_code(refused) == "WORKSPACE_CONFLICT"


def test_cancel_is_reachable_from_every_non_terminal_state(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    for name, prepare in (
        ("open", lambda t: None),
        ("in-progress", lambda t: lab.ok(lab.client.post(
            f"{WORKSPACES}/{workspace['id']}/tasks/{t['id']}/start"))),
        ("review", lambda t: (
            lab.ok(lab.client.post(f"{WORKSPACES}/{workspace['id']}/tasks/{t['id']}/start")),
            lab.ok(lab.client.post(
                f"{WORKSPACES}/{workspace['id']}/tasks/{t['id']}/submit-for-review")))),
    ):
        task = lab.task(workspace["id"], f"Cancellable {name}")
        prepare(task)
        cancelled = lab.ok(lab.client.post(
            f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}/cancel"))["task"]
        assert cancelled["lifecycle"] == "CANCELLED"


# ---------------------------------------------------------------------------
# References, isolation and concurrency
# ---------------------------------------------------------------------------


def test_a_task_may_hang_off_a_project_in_its_own_workspace_only(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace("Home")
    other = lab.workspace("Other")
    project = lab.project(workspace["id"])

    task = lab.task(workspace["id"], "Bound", project_id=project["id"])
    assert task["project_id"] == project["id"]

    foreign_project = lab.project(other["id"])
    refused = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/tasks",
        json={"display_name": "Cross-bound", "project_id": foreign_project["id"]})
    assert refused.status_code == 422, refused.text
    assert _error_code(refused) == "WORKSPACE_INVALID"


def test_an_archived_project_accepts_no_new_tasks(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    project = lab.project(workspace["id"])
    lab.ok(lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/projects/{project['id']}/archive"))
    refused = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/tasks",
        json={"display_name": "Late", "project_id": project["id"]})
    assert refused.status_code == 409, refused.text


def test_an_assignee_must_be_an_active_member(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    lab.admit(workspace["id"], MEMBER, "MEMBER")
    lab.act_as(OWNER)

    assigned = lab.task(workspace["id"], "Assigned", assignee_ref=MEMBER)
    assert assigned["assignee_ref"] == MEMBER

    refused = lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/tasks",
        json={"display_name": "Ghost", "assignee_ref": "not-a-member"})
    assert refused.status_code == 422, refused.text
    assert _error_code(refused) == "WORKSPACE_INVALID"


def test_a_foreign_workspace_task_and_approval_are_indistinguishable_from_absent(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace("Home")
    lab.admit(workspace["id"], ADMIN, "ADMIN")
    task = lab.in_review(workspace["id"])
    approval = lab.request_approval(workspace["id"], task["id"])

    lab.act_as(OWNER)
    foreign = lab.workspace("Other")
    for path in (
        f"{WORKSPACES}/{foreign['id']}/tasks/{task['id']}",
        f"{WORKSPACES}/{foreign['id']}/tasks/{task['id']}/approvals",
        f"{WORKSPACES}/{foreign['id']}/approvals/{approval['id']}",
    ):
        concealed = lab.client.get(path)
        assert concealed.status_code == 404, (path, concealed.text)

    absent = lab.client.get(f"{WORKSPACES}/{foreign['id']}/tasks/does-not-exist")
    assert absent.status_code == 404
    assert _error_code(absent) == _error_code(
        lab.client.get(f"{WORKSPACES}/{foreign['id']}/tasks/{task['id']}"))

    refused = lab.client.post(
        f"{WORKSPACES}/{foreign['id']}/approvals/{approval['id']}/decision",
        json={"decision": "APPROVED"})
    assert refused.status_code == 404, refused.text


def test_a_stale_if_match_is_a_conflict_not_a_lost_write(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    task = lab.task(workspace["id"])
    renamed = lab.ok(lab.client.patch(
        f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}",
        json={"display_name": "Renamed"},
        headers={"If-Match": str(task["version"])},
    ))["task"]
    assert renamed["display_name"] == "Renamed"
    assert renamed["version"] == task["version"] + 1

    stale = lab.client.patch(
        f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}",
        json={"display_name": "Stale"},
        headers={"If-Match": str(task["version"])},
    )
    assert stale.status_code == 409, stale.text
    assert _error_code(stale) == "WORKSPACE_CONFLICT"


def test_an_empty_edit_is_not_a_mutation(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    task = lab.task(workspace["id"])
    refused = lab.client.patch(
        f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}", json={},
        headers={"If-Match": str(task["version"])})
    assert refused.status_code == 422, refused.text


# ---------------------------------------------------------------------------
# The entity boundary, audit and the checkpoint's own controls
# ---------------------------------------------------------------------------


def test_the_universal_row_carries_no_product_domain_data(lab):
    lab.act_as(OWNER)
    lab.workspace()
    with lab.workspaces._db() as conn:
        columns = {
            row[1] for row in conn.execute("PRAGMA table_info(platform_tasks)")
        }
    assert columns == set(tasks_module._TASK_COLUMNS)
    for forbidden in ("footage", "animal", "harvest", "cost", "budget",
                      "episode", "herd", "feed"):
        assert forbidden not in columns


def test_every_transition_and_decision_is_audited_with_its_request_id(lab):
    lab.act_as(OWNER)
    workspace = lab.workspace()
    lab.admit(workspace["id"], ADMIN, "ADMIN")

    lab.act_as(OWNER)
    task = lab.task(workspace["id"])
    lab.ok(lab.client.post(f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}/start",
                           headers={"x-request-id": "req-start"}))
    lab.ok(lab.client.post(
        f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}/submit-for-review"))
    approval = lab.request_approval(workspace["id"], task["id"])
    lab.act_as(ADMIN)
    lab.ok(lab.decide(workspace["id"], approval["id"], "APPROVED"))
    lab.act_as(OWNER)
    lab.ok(lab.client.post(f"{WORKSPACES}/{workspace['id']}/tasks/{task['id']}/complete"))

    events = [row for row in lab.audit(workspace["id"])
              if row["target"] == task["id"] or row["event_type"].startswith("TASK_APPROVAL")]
    types = [row["event_type"] for row in events]
    for expected in ("TASK_CREATED", "TASK_STARTED", "TASK_SUBMITTED_FOR_REVIEW",
                     "TASK_APPROVAL_REQUESTED", "TASK_APPROVAL_DECIDED",
                     "TASK_COMPLETED"):
        assert expected in types, types

    started = next(row for row in events if row["event_type"] == "TASK_STARTED")
    assert started["request_id"] == "req-start"
    decided = next(row for row in events if row["event_type"] == "TASK_APPROVAL_DECIDED")
    assert decided["actor"] == ADMIN
    assert decided["details"]["decision"] == "APPROVED"
    assert decided["details"]["requested_by"] == OWNER


def test_the_checkpoint_refuses_a_self_issued_approval_in_process(lab):
    """A control that does not depend on the HTTP layer: the gate itself refuses.

    Deleting the route would leave this node passing, but deleting the *rule*
    cannot: the helper is driven directly with a hand-built approval.
    """
    lab.act_as(OWNER)
    workspace = lab.workspace()
    task = lab.in_review(workspace["id"])
    approval = lab.request_approval(workspace["id"], task["id"])

    with lab.workspaces._db() as conn:
        row = conn.execute("SELECT * FROM platform_tasks WHERE id=?",
                           (task["id"],)).fetchone()
        issued = tasks_module.PlatformTaskApproval(
            id=approval["id"], workspace_id=workspace["id"], task_id=task["id"],
            state="APPROVED", requested_by=OWNER, requested_at=approval["requested_at"],
            decided_by=OWNER, decided_at=approval["requested_at"] + 1,
            rationale=None, request_id=None,
        )
        with pytest.raises(tasks_module.WorkspaceForbidden):
            PlatformTaskManager._require_approval_permits_completion(row, issued)


def test_the_checkpoint_is_not_vacuously_true(lab):
    """A task with no approval row at all is refused by the same helper."""
    lab.act_as(OWNER)
    workspace = lab.workspace()
    task = lab.in_review(workspace["id"])
    with lab.workspaces._db() as conn:
        row = conn.execute("SELECT * FROM platform_tasks WHERE id=?",
                           (task["id"],)).fetchone()
        with pytest.raises(tasks_module.WorkspaceConflict):
            PlatformTaskManager._require_approval_permits_completion(row, None)


def test_the_task_manager_singleton_is_the_one_the_router_uses(lab):
    assert get_task_manager() is tasks_module.get_task_manager()
    assert isinstance(get_task_manager(), PlatformTaskManager)
