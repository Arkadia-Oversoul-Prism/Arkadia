"""The universal Task entity and the approval checkpoint that governs its completion.

Directive section D names ten universal entities and section D.1 requires two
capabilities the foundation did not have: *governed task execution* and *human
approval checkpoints*. Neither existed on ``/api/platform/v1`` - a workspace
could own a project but not a unit of work, and no platform mutation consulted a
recorded human decision.

The boundary mirrors the Project entity and is the reason this is two tables:

* the platform owns **identity, lifecycle and the checkpoint** - which workspace
  a task belongs to, what state it is in, who may move it, and which recorded
  approval allowed it to finish;
* the product owns **the work** - footage, animals, harvests, costs. None of that
  is stored here and ``_TASK_COLUMNS`` is asserted against the live table so a
  later change cannot quietly start storing it.

``COMPLETED`` is reachable only through ``READY_FOR_REVIEW`` **and** a recorded
``APPROVED`` decision that

1. was requested for this task,
2. was decided by a subject other than the one who requested it, and
3. was decided no earlier than the moment the task entered review.

Rule 2 is separation of duties, not a role check: an ADMIN who requests an
approval cannot be the ADMIN who decides it. Rule 3 stops a decision about an
earlier draft from being reused as the verdict on a later one. A rejection moves
the task back to ``IN_PROGRESS`` rather than ending it, so a refusal is a
recoverable state and not a dead row.

Nothing here grants authority. A task row is a unit of work, an approval row is a
recorded decision, and neither is an entitlement, a delivery or an acceptance.
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass
from typing import Any

from persistence import durable
from solspire.platform_entity_envelope import attach
from solspire.organisation_workspace_manager import (
    WorkspaceConflict,
    WorkspaceForbidden,
    WorkspaceInvalid,
    WorkspaceNotFound,
    active_workspace_role,
    canonical_subject_ref,
    lock_workspace,
    record_audit_event,
    require_workspace_admin,
    workspace_membership_role,
)

#: Task lifecycle. ``COMPLETED`` and ``CANCELLED`` are terminal; a completed task
#: is the record of finished work and is never reopened by a later transition.
LIFECYCLES = ("OPEN", "IN_PROGRESS", "READY_FOR_REVIEW", "COMPLETED", "CANCELLED")

#: Approval states. ``REQUESTED`` is the only non-terminal one.
APPROVAL_STATES = ("REQUESTED", "APPROVED", "REJECTED")

#: The universal task columns, in one place so the guard can assert that no
#: product domain data has been added to the entity.
_TASK_COLUMNS = (
    "id", "workspace_id", "project_id", "display_name", "lifecycle",
    "assignee_ref", "created_by", "created_at", "updated_at",
    "review_submitted_at", "version", "source_product", "external_ref",
)

_SCHEMA: tuple[str, ...] = (
    """CREATE TABLE IF NOT EXISTS platform_tasks (
        id TEXT PRIMARY KEY,
        workspace_id TEXT NOT NULL,
        project_id TEXT,
        display_name TEXT NOT NULL,
        lifecycle TEXT NOT NULL DEFAULT 'OPEN'
            CHECK(lifecycle IN ('OPEN','IN_PROGRESS','READY_FOR_REVIEW','COMPLETED','CANCELLED')),
        assignee_ref TEXT,
        created_by TEXT NOT NULL,
        created_at REAL NOT NULL,
        updated_at REAL NOT NULL,
        review_submitted_at REAL,
        version INTEGER NOT NULL DEFAULT 1,
        source_product TEXT,
        external_ref TEXT
    )""",
    """CREATE INDEX IF NOT EXISTS idx_platform_tasks_workspace
        ON platform_tasks(workspace_id, lifecycle, created_at)""",
    """CREATE UNIQUE INDEX IF NOT EXISTS uq_platform_tasks_external_ref
        ON platform_tasks(workspace_id, source_product, external_ref)
        WHERE source_product IS NOT NULL AND external_ref IS NOT NULL""",
    """CREATE TABLE IF NOT EXISTS platform_task_approvals (
        id TEXT PRIMARY KEY,
        workspace_id TEXT NOT NULL,
        task_id TEXT NOT NULL,
        state TEXT NOT NULL CHECK(state IN ('REQUESTED','APPROVED','REJECTED')),
        requested_by TEXT NOT NULL,
        requested_at REAL NOT NULL,
        decided_by TEXT,
        decided_at REAL,
        rationale TEXT,
        request_id TEXT
    )""",
    """CREATE INDEX IF NOT EXISTS idx_platform_task_approvals_task
        ON platform_task_approvals(workspace_id, task_id, requested_at)""",
    # One open request per task. Two pending requests would let a decision name
    # one row while an operator reads the other, and the completion gate would
    # have to guess which of them is authoritative.
    """CREATE UNIQUE INDEX IF NOT EXISTS uq_platform_task_approvals_pending
        ON platform_task_approvals(workspace_id, task_id)
        WHERE state='REQUESTED'""",
)


@dataclass(frozen=True)
class PlatformTask:
    id: str
    workspace_id: str
    project_id: str | None
    display_name: str
    lifecycle: str
    assignee_ref: str | None
    created_by: str
    created_at: float
    updated_at: float
    review_submitted_at: float | None
    version: int
    source_product: str | None
    external_ref: str | None

    def to_dict(self) -> dict[str, Any]:
        return attach(
            {
                "id": self.id,
                "workspace_id": self.workspace_id,
                "project_id": self.project_id,
                "display_name": self.display_name,
                "lifecycle": self.lifecycle,
                "assignee_ref": self.assignee_ref,
                "created_by": self.created_by,
                "created_at": self.created_at,
                "updated_at": self.updated_at,
                "review_submitted_at": self.review_submitted_at,
                "version": self.version,
                "source_product": self.source_product,
                "external_ref": self.external_ref,
                "entity_type": "TASK",
            },
            "TASK",
            entity_id=self.id, workspace_id=self.workspace_id,
            lifecycle=self.lifecycle, revision=self.version,
            created_by=self.created_by,
            source="PRODUCT" if self.source_product else "PLATFORM",
            external_ref=self.external_ref,
        )


@dataclass(frozen=True)
class PlatformTaskApproval:
    id: str
    workspace_id: str
    task_id: str
    state: str
    requested_by: str
    requested_at: float
    decided_by: str | None
    decided_at: float | None
    rationale: str | None
    request_id: str | None

    def to_dict(self) -> dict[str, Any]:
        return attach(
            {
                "id": self.id,
                "workspace_id": self.workspace_id,
                "task_id": self.task_id,
                "state": self.state,
                "requested_by": self.requested_by,
                "requested_at": self.requested_at,
                "decided_by": self.decided_by,
                "decided_at": self.decided_at,
                "rationale": self.rationale,
                "request_id": self.request_id,
                "entity_type": "APPROVAL",
            },
            "APPROVAL",
            entity_id=self.id, workspace_id=self.workspace_id,
            lifecycle=self.state,
            # A decision is immutable once recorded and carries no counter, so the
            # envelope states an untracked revision instead of inventing one.
            revision=None,
            created_by=self.requested_by, source="PLATFORM",
        )


def _task(row: Any) -> PlatformTask:
    return PlatformTask(
        id=row["id"], workspace_id=row["workspace_id"], project_id=row["project_id"],
        display_name=row["display_name"], lifecycle=row["lifecycle"],
        assignee_ref=row["assignee_ref"], created_by=row["created_by"],
        created_at=row["created_at"], updated_at=row["updated_at"],
        review_submitted_at=row["review_submitted_at"], version=row["version"],
        source_product=row["source_product"], external_ref=row["external_ref"],
    )


def _approval(row: Any) -> PlatformTaskApproval:
    return PlatformTaskApproval(
        id=row["id"], workspace_id=row["workspace_id"], task_id=row["task_id"],
        state=row["state"], requested_by=row["requested_by"],
        requested_at=row["requested_at"], decided_by=row["decided_by"],
        decided_at=row["decided_at"], rationale=row["rationale"],
        request_id=row["request_id"],
    )


def _name(display_name: str) -> str:
    name = (display_name or "").strip()
    if not name or len(name) > 160:
        raise WorkspaceInvalid("Task name must contain 1-160 characters")
    return name


class PlatformTaskManager:
    """Tasks and their approvals are rows in the canonical platform store."""

    def _db(self):
        # Resolved from the workspace store at call time so the membership
        # authority and the task authority can never drift onto two databases.
        from solspire import organisation_workspace_manager as workspaces

        return durable.connect(
            workspaces._DB_PATH, _SCHEMA, key="platform_tasks_v1"
        )

    def ensure_schema(self) -> None:
        with self._db() as conn:
            conn.execute("SELECT 1")

    # -- creation and reads -------------------------------------------------

    def create(self, workspace_id: str, actor: str, display_name: str,
               project_id: str | None = None, assignee_ref: str | None = None,
               source_product: str | None = None, external_ref: str | None = None,
               request_id: str | None = None) -> PlatformTask:
        creator = canonical_subject_ref(actor)
        if not creator:
            raise WorkspaceInvalid("Authenticated subject is required")
        name = _name(display_name)
        product = (source_product or "").strip() or None
        reference = (external_ref or "").strip() or None
        if reference is not None and product is None:
            raise WorkspaceInvalid(
                "external_ref requires source_product: the platform does not "
                "invent the owner of a product record"
            )
        now = _now()
        task_id = str(uuid.uuid4())
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, creator)
            require_workspace_admin(role)
            if project_id is not None:
                self._require_project(conn, workspace_id, project_id)
            assignee = self._require_assignee(conn, workspace_id, assignee_ref)
            if product is not None:
                self._require_registered_product(product)
                self._require_enabled_installation(workspace_id, product, creator)
            try:
                conn.execute(
                    """INSERT INTO platform_tasks
                       (id,workspace_id,project_id,display_name,lifecycle,
                        assignee_ref,created_by,created_at,updated_at,
                        review_submitted_at,version,source_product,external_ref)
                       VALUES (?,?,?,?,'OPEN',?,?,?,?,NULL,1,?,?)""",
                    (task_id, workspace_id, project_id, name, assignee, creator,
                     now, now, product, reference),
                )
            except Exception as exc:  # noqa: BLE001 - unique projection collision
                if "UNIQUE" in str(exc).upper() or "duplicate key" in str(exc).lower():
                    raise WorkspaceConflict(
                        "That product record is already projected into this workspace"
                    ) from exc
                raise
            record_audit_event(
                conn, workspace_id, creator, "TASK_CREATED", task_id,
                {"display_name": name, "project_id": project_id,
                 "assignee_ref": assignee, "source_product": product,
                 "external_ref": reference},
                request_id,
            )
            row = conn.execute(
                "SELECT * FROM platform_tasks WHERE id=?", (task_id,)
            ).fetchone()
        return _task(row)

    @staticmethod
    def _require_project(conn: Any, workspace_id: str, project_id: str) -> None:
        """A task may only hang off a project in its own workspace."""
        row = conn.execute(
            "SELECT lifecycle FROM platform_projects WHERE id=? AND workspace_id=?",
            (project_id, workspace_id),
        ).fetchone()
        if not row:
            raise WorkspaceInvalid(
                "project_id must name a project in this workspace"
            )
        if row["lifecycle"] == "ARCHIVED":
            raise WorkspaceConflict("An archived project cannot accept new tasks")

    @staticmethod
    def _require_assignee(conn: Any, workspace_id: str,
                          assignee_ref: str | None) -> str | None:
        """An assignee must be an active member; the platform does not invent people."""
        candidate = canonical_subject_ref(assignee_ref)
        if not candidate:
            return None
        try:
            workspace_membership_role(conn, workspace_id, candidate)
        except WorkspaceNotFound as exc:
            # Deliberately an invalid request rather than a 404: the workspace is
            # visible to the caller, it is the assignee that is not a member.
            raise WorkspaceInvalid(
                "assignee_ref must name an active member of this workspace"
            ) from exc
        return candidate

    @staticmethod
    def _require_registered_product(product_id: str) -> None:
        from solspire.platform_product_registry import get_product_registry

        registered = {
            item["product_id"].strip().casefold()
            for item in get_product_registry().catalogue()
        }
        if product_id.strip().casefold() not in registered:
            raise WorkspaceInvalid(f"Unknown product: {product_id}")

    def _require_enabled_installation(self, workspace_id: str, product_id: str,
                                      actor: str) -> None:
        from solspire.platform_product_registry import get_product_registry

        try:
            installation = get_product_registry().get_installation(
                workspace_id, product_id, actor
            )
        except WorkspaceNotFound as exc:
            raise WorkspaceConflict(
                f"Product {product_id} is not installed in this workspace"
            ) from exc
        if installation.get("state") != "ENABLED":
            raise WorkspaceConflict(
                f"Product {product_id} is not enabled in this workspace"
            )

    def list_for_workspace(self, workspace_id: str, actor: str) -> list[dict[str, Any]]:
        with self._db() as conn:
            active_workspace_role(conn, workspace_id, canonical_subject_ref(actor))
            rows = conn.execute(
                """SELECT * FROM platform_tasks WHERE workspace_id=?
                   ORDER BY created_at ASC""",
                (workspace_id,),
            ).fetchall()
        return [_task(row).to_dict() for row in rows]

    def get(self, workspace_id: str, task_id: str, actor: str) -> dict[str, Any]:
        with self._db() as conn:
            active_workspace_role(conn, workspace_id, canonical_subject_ref(actor))
            row = self._row(conn, workspace_id, task_id)
        return _task(row).to_dict()

    @staticmethod
    def _row(conn: Any, workspace_id: str, task_id: str) -> Any:
        row = conn.execute(
            "SELECT * FROM platform_tasks WHERE id=? AND workspace_id=?",
            (task_id, workspace_id),
        ).fetchone()
        if not row:
            # A task in another workspace is indistinguishable from an absent one,
            # the same concealment the project and workspace reads apply.
            raise WorkspaceNotFound("Task not found")
        return row

    # -- lifecycle ---------------------------------------------------------

    def rename(self, workspace_id: str, task_id: str, actor: str,
               display_name: str | None, assignee_ref: str | None,
               expected_version: int, request_id: str | None = None) -> PlatformTask:
        subject = canonical_subject_ref(actor)
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, subject)
            require_workspace_admin(role)
            row = self._row(conn, workspace_id, task_id)
            if row["lifecycle"] in ("COMPLETED", "CANCELLED"):
                raise WorkspaceConflict(
                    f"A {row['lifecycle'].lower()} task cannot be edited"
                )
            changes: dict[str, Any] = {}
            if display_name is not None:
                changes["display_name"] = _name(display_name)
            if assignee_ref is not None:
                changes["assignee_ref"] = self._require_assignee(
                    conn, workspace_id, assignee_ref
                )
            if not changes:
                raise WorkspaceInvalid(
                    "Supply display_name or assignee_ref: an empty edit is not a mutation"
                )
            self._apply_version(conn, workspace_id, task_id, row, expected_version,
                                changes)
            record_audit_event(
                conn, workspace_id, subject, "TASK_UPDATED", task_id,
                {"changes": {k: changes[k] for k in changes}}, request_id,
            )
            updated = self._row(conn, workspace_id, task_id)
        return _task(updated)

    def start(self, workspace_id: str, task_id: str, actor: str,
              request_id: str | None = None) -> PlatformTask:
        return self._transition(workspace_id, task_id, actor, "IN_PROGRESS",
                                {"OPEN"}, "TASK_STARTED", request_id)

    def submit_for_review(self, workspace_id: str, task_id: str, actor: str,
                          request_id: str | None = None) -> PlatformTask:
        """Enter review. Stamps the moment an approval must not predate."""
        subject = canonical_subject_ref(actor)
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, subject)
            require_workspace_admin(role)
            row = self._row(conn, workspace_id, task_id)
            current = row["lifecycle"]
            if current != "IN_PROGRESS":
                raise WorkspaceConflict(
                    f"A {current.lower()} task cannot be submitted for review"
                )
            now = _now()
            self._apply_version(conn, workspace_id, task_id, row, row["version"],
                                {"lifecycle": "READY_FOR_REVIEW",
                                 "review_submitted_at": now})
            record_audit_event(
                conn, workspace_id, subject, "TASK_SUBMITTED_FOR_REVIEW", task_id,
                {"from": current, "to": "READY_FOR_REVIEW"}, request_id,
            )
            updated = self._row(conn, workspace_id, task_id)
        return _task(updated)

    def cancel(self, workspace_id: str, task_id: str, actor: str,
               request_id: str | None = None) -> PlatformTask:
        return self._transition(workspace_id, task_id, actor, "CANCELLED",
                                {"OPEN", "IN_PROGRESS", "READY_FOR_REVIEW"},
                                "TASK_CANCELLED", request_id)

    def complete(self, workspace_id: str, task_id: str, actor: str,
                 request_id: str | None = None) -> PlatformTask:
        """Finish a task. The only path to ``COMPLETED`` is through the checkpoint."""
        subject = canonical_subject_ref(actor)
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, subject)
            require_workspace_admin(role)
            row = self._row(conn, workspace_id, task_id)
            current = row["lifecycle"]
            if current != "READY_FOR_REVIEW":
                raise WorkspaceConflict(
                    f"A {current.lower()} task cannot be completed; "
                    "submit it for review first"
                )
            approval = self._governing_approval(conn, workspace_id, task_id)
            self._require_approval_permits_completion(row, approval)
            self._apply_version(conn, workspace_id, task_id, row, row["version"],
                                {"lifecycle": "COMPLETED"})
            record_audit_event(
                conn, workspace_id, subject, "TASK_COMPLETED", task_id,
                {"from": current, "to": "COMPLETED",
                 "approval_id": approval.id, "approved_by": approval.decided_by},
                request_id,
            )
            updated = self._row(conn, workspace_id, task_id)
        return _task(updated)

    @staticmethod
    def _governing_approval(conn: Any, workspace_id: str,
                            task_id: str) -> PlatformTaskApproval | None:
        """The decision that governs this task right now, if any has been made.

        The *latest* decided row wins, so a rejection supersedes an earlier
        approval and a re-request after a rejection cannot inherit the old
        verdict.
        """
        row = conn.execute(
            """SELECT * FROM platform_task_approvals
               WHERE workspace_id=? AND task_id=? AND state<>'REQUESTED'
               ORDER BY decided_at DESC, requested_at DESC, id DESC
               LIMIT 1""",
            (workspace_id, task_id),
        ).fetchone()
        return _approval(row) if row else None

    @staticmethod
    def _require_approval_permits_completion(row: Any,
                                             approval: PlatformTaskApproval | None) -> None:
        if approval is None:
            raise WorkspaceConflict(
                "Completion requires a recorded approval decision for this task"
            )
        if approval.state != "APPROVED":
            raise WorkspaceConflict(
                "The governing approval was rejected; request a new approval"
            )
        if approval.decided_by == approval.requested_by:
            raise WorkspaceForbidden(
                "An approval must be decided by someone other than its requester"
            )
        submitted = row["review_submitted_at"]
        if submitted is None or (approval.decided_at or 0) < float(submitted):
            raise WorkspaceConflict(
                "The approval predates the reviewed state; request a new approval"
            )

    def _transition(self, workspace_id: str, task_id: str, actor: str,
                    target: str, permitted_from: set[str], event: str,
                    request_id: str | None) -> PlatformTask:
        subject = canonical_subject_ref(actor)
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, subject)
            require_workspace_admin(role)
            row = self._row(conn, workspace_id, task_id)
            current = row["lifecycle"]
            if current not in permitted_from:
                raise WorkspaceConflict(
                    f"A {current.lower()} task cannot be moved to {target.lower()}"
                )
            self._apply_version(conn, workspace_id, task_id, row, row["version"],
                                {"lifecycle": target})
            record_audit_event(
                conn, workspace_id, subject, event, task_id,
                {"from": current, "to": target}, request_id,
            )
            updated = self._row(conn, workspace_id, task_id)
        return _task(updated)

    # -- approvals ---------------------------------------------------------

    def request_approval(self, workspace_id: str, task_id: str, actor: str,
                         note: str | None = None,
                         request_id: str | None = None) -> PlatformTaskApproval:
        requester = canonical_subject_ref(actor)
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, requester)
            require_workspace_admin(role)
            row = self._row(conn, workspace_id, task_id)
            if row["lifecycle"] != "READY_FOR_REVIEW":
                raise WorkspaceConflict(
                    f"A {row['lifecycle'].lower()} task cannot be sent for approval"
                )
            pending = conn.execute(
                """SELECT id FROM platform_task_approvals
                   WHERE workspace_id=? AND task_id=? AND state='REQUESTED'""",
                (workspace_id, task_id),
            ).fetchone()
            if pending:
                raise WorkspaceConflict(
                    "This task already has an open approval request"
                )
            approval_id = str(uuid.uuid4())
            now = _now()
            conn.execute(
                """INSERT INTO platform_task_approvals
                   (id,workspace_id,task_id,state,requested_by,requested_at,
                    decided_by,decided_at,rationale,request_id)
                   VALUES (?,?,?,'REQUESTED',?,?,NULL,NULL,?,?)""",
                (approval_id, workspace_id, task_id, requester, now,
                 (note or "").strip() or None, request_id),
            )
            record_audit_event(
                conn, workspace_id, requester, "TASK_APPROVAL_REQUESTED",
                task_id, {"approval_id": approval_id}, request_id,
            )
            inserted = conn.execute(
                "SELECT * FROM platform_task_approvals WHERE id=?", (approval_id,)
            ).fetchone()
        return _approval(inserted)

    def list_approvals(self, workspace_id: str, task_id: str,
                       actor: str) -> list[dict[str, Any]]:
        with self._db() as conn:
            active_workspace_role(conn, workspace_id, canonical_subject_ref(actor))
            self._row(conn, workspace_id, task_id)
            rows = conn.execute(
                """SELECT * FROM platform_task_approvals
                   WHERE workspace_id=? AND task_id=?
                   ORDER BY requested_at ASC, id ASC""",
                (workspace_id, task_id),
            ).fetchall()
        return [_approval(row).to_dict() for row in rows]

    def get_approval(self, workspace_id: str, approval_id: str,
                     actor: str) -> dict[str, Any]:
        with self._db() as conn:
            active_workspace_role(conn, workspace_id, canonical_subject_ref(actor))
            return _approval(self._approval_row(conn, workspace_id, approval_id)).to_dict()

    @staticmethod
    def _approval_row(conn: Any, workspace_id: str, approval_id: str) -> Any:
        row = conn.execute(
            "SELECT * FROM platform_task_approvals WHERE id=? AND workspace_id=?",
            (approval_id, workspace_id),
        ).fetchone()
        if not row:
            raise WorkspaceNotFound("Approval not found")
        return row

    def decide(self, workspace_id: str, approval_id: str, actor: str,
               decision: str, rationale: str | None = None,
               request_id: str | None = None) -> PlatformTaskApproval:
        """Record the decision. The decider may not be the requester."""
        decider = canonical_subject_ref(actor)
        state = (decision or "").strip().upper()
        if state not in ("APPROVED", "REJECTED"):
            raise WorkspaceInvalid("decision must be APPROVED or REJECTED")
        reason = (rationale or "").strip()
        if state == "REJECTED" and len(reason) < 10:
            raise WorkspaceInvalid(
                "A rejection requires a rationale of at least 10 characters"
            )
        with self._db() as conn:
            lock_workspace(conn, workspace_id)
            role = active_workspace_role(conn, workspace_id, decider)
            require_workspace_admin(role)
            row = self._approval_row(conn, workspace_id, approval_id)
            if row["state"] != "REQUESTED":
                raise WorkspaceConflict(
                    f"This approval was already decided ({row['state'].lower()})"
                )
            if row["requested_by"] == decider:
                raise WorkspaceForbidden(
                    "An approval must be decided by someone other than its requester"
                )
            now = _now()
            conn.execute(
                """UPDATE platform_task_approvals
                   SET state=?, decided_by=?, decided_at=?, rationale=?
                   WHERE id=? AND workspace_id=? AND state='REQUESTED'""",
                (state, decider, now, reason or None, approval_id, workspace_id),
            )
            task = self._row(conn, workspace_id, row["task_id"])
            # A refusal returns the work to the operator instead of stranding the
            # task in review with no open request to replace.
            if state == "REJECTED" and task["lifecycle"] == "READY_FOR_REVIEW":
                self._apply_version(conn, workspace_id, task["id"], task,
                                    task["version"], {"lifecycle": "IN_PROGRESS"})
            record_audit_event(
                conn, workspace_id, decider, "TASK_APPROVAL_DECIDED",
                row["task_id"],
                {"approval_id": approval_id, "decision": state,
                 "requested_by": row["requested_by"]},
                request_id,
            )
            updated = self._approval_row(conn, workspace_id, approval_id)
        return _approval(updated)

    def _apply_version(self, conn: Any, workspace_id: str, task_id: str,
                       row: Any, expected_version: int,
                       changes: dict[str, Any]) -> None:
        """Optimistic concurrency: a stale ``If-Match`` is a 409, not a lost write."""
        if int(row["version"]) != int(expected_version):
            raise WorkspaceConflict(
                f"Task version conflict: expected {row['version']}, "
                f"caller supplied {expected_version}"
            )
        assignments = ", ".join(f"{column}=?" for column in changes)
        cur = conn.execute(
            f"""UPDATE platform_tasks
                SET {assignments}, version=version+1, updated_at=?
                WHERE id=? AND workspace_id=? AND version=?""",
            (*changes.values(), _now(), task_id, workspace_id, expected_version),
        )
        if cur.rowcount != 1:
            raise WorkspaceConflict("Task was modified concurrently; re-read and retry")


def _now() -> float:
    return time.time()


_MANAGER = PlatformTaskManager()


def get_task_manager() -> PlatformTaskManager:
    return _MANAGER


__all__ = [
    "APPROVAL_STATES", "LIFECYCLES", "PlatformTask", "PlatformTaskApproval",
    "PlatformTaskManager", "get_task_manager",
]
