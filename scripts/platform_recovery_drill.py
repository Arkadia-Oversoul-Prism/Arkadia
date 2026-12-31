#!/usr/bin/env python
"""Execute the platform recovery procedures the runbook documents.

``docs/operations/PLATFORM-ADAPTER-RUNBOOK.md`` states one recovery procedure
per documented failure mode. A runbook nobody executes is a claim, so every
procedure here is bound to a procedure identifier in that document and is
*run*, not described: the script composes the real ``/api/platform/v1`` router
over a disposable SQLite store and drives it over HTTP with real identities.

    python scripts/platform_recovery_drill.py
    python scripts/platform_recovery_drill.py --json --out evidence/drill.json

Exit status is the verdict: ``0`` only when every procedure PASSed, ``1`` when a
procedure FAILed, ``2`` when a procedure could not be attempted (reported
``BLOCKED`` — unproven is never a pass).

Boundaries this drill does not cross, by construction:

* **No deployed origin is contacted.** The application is composed in-process
  and the store is a fresh temporary directory, so no production row is read or
  written and no production credential is used.
* **Identity is injected through the same dependency the platform publishes.**
  The drill overrides ``api.auth.require_auth`` for the *driven* application
  only, which is the documented dev-mode path; token-signature verification is
  therefore **not** what this proves. Server-side authorization, concealment,
  idempotent replay and state recovery are.
* **It restores only what the platform restores.** ``R-7`` drives the membership
  restore and then proves the limit of it: a *revoked* membership refuses the
  restore, so revocation cannot be undone through this procedure.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

PLATFORM = "/api/platform/v1"
WORKSPACES = f"{PLATFORM}/organisation-workspaces"

PASS, FAIL, BLOCKED = "PASS", "FAIL", "BLOCKED"

#: The runbook this drill is bound to. ``tests/test_platform_recovery_drill.py``
#: reads both sides and fails when a procedure exists on only one of them.
RUNBOOK = REPO_ROOT / "docs" / "operations" / "PLATFORM-ADAPTER-RUNBOOK.md"


class ProcedureError(AssertionError):
    """A procedure observed something other than what it documents."""


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ProcedureError(message)


# ---------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------


class Drill:
    """A composed platform application plus the identities driving it."""

    def __init__(self, client: Any, identities: dict[str, dict | None]) -> None:
        self.client = client
        self.identities = identities
        self.detail: dict[str, Any] = {}

    def act_as(self, uid: str, email: str | None = None) -> None:
        self.identities["current"] = {
            "uid": uid,
            "email": email if email is not None else f"{uid}@example.com",
            "email_verified": True,
        }

    def actor(self) -> str:
        identity = self.identities["current"]
        return identity["email"] if identity else "anonymous"

    def body(self, response: Any) -> dict[str, Any]:
        try:
            return response.json()
        except Exception:  # pragma: no cover - a non-JSON body is itself a failure
            return {"_raw": getattr(response, "text", "")}

    def error_code(self, response: Any) -> str | None:
        error = self.body(response).get("error")
        return error.get("code") if isinstance(error, dict) else None

    def expect(self, response: Any, status: int, what: str) -> dict[str, Any]:
        _require(
            response.status_code == status,
            f"{what}: expected HTTP {status}, observed {response.status_code} "
            f"{self.body(response)}",
        )
        return self.body(response)

    def create_workspace(self, name: str = "Recovery Drill") -> dict[str, Any]:
        return self.expect(
            self.client.post(WORKSPACES, json={"display_name": name}), 201, "create workspace"
        )["workspace"]

    def read_workspace(self, workspace_id: str) -> Any:
        return self.client.get(f"{WORKSPACES}/{workspace_id}")

    def invite(self, workspace_id: str, email: str, role: str = "MEMBER") -> dict[str, Any]:
        return self.expect(
            self.client.post(
                f"{WORKSPACES}/{workspace_id}/invitations", json={"email": email, "role": role}
            ),
            201,
            "invite",
        )["invitation"]

    def accept(self, invitation: dict[str, Any]) -> dict[str, Any]:
        return self.expect(
            self.client.post(
                f"{PLATFORM}/invitations/{invitation['id']}/accept",
                json={"token": invitation["acceptance_token"]},
            ),
            200,
            "accept invitation",
        )["membership"]

    def install(self, workspace_id: str, product_id: str = "church-media-os") -> dict[str, Any]:
        return self.expect(
            self.client.post(
                f"{WORKSPACES}/{workspace_id}/product-installations",
                json={"product_id": product_id},
            ),
            201,
            "install product",
        )["installation"]

    def discovery(self, workspace_id: str, product_id: str = "church-media-os") -> Any:
        return self.client.get(
            f"{WORKSPACES}/{workspace_id}/product-installations/{product_id}"
        )


def _compose(drill_root: Path) -> tuple[Any, dict[str, dict | None]]:
    """Compose the published platform router over a disposable store."""
    import solspire.organisation_workspace_manager as workspaces_module
    import solspire.workspace_manager as personal_module

    os.environ.pop("DATABASE_URL", None)
    os.environ.pop("TEST_DATABASE_URL", None)
    store = drill_root / "platform.db"
    workspaces_module._DB_PATH = str(store)
    personal_module._DB_PATH = str(store)

    from fastapi import FastAPI, HTTPException
    from fastapi.testclient import TestClient

    from api.auth import require_auth
    from solspire.organisation_workspace_manager import OrganisationWorkspaceManager
    from solspire.platform_product_registry import get_product_registry
    from solspire.platform_workspace_router import router

    OrganisationWorkspaceManager().ensure_schema()
    get_product_registry().ensure_schema()

    app = FastAPI()
    app.include_router(router)
    identities: dict[str, dict | None] = {"current": None}

    def _identity() -> dict:
        identity = identities["current"]
        if identity is None:
            raise HTTPException(status_code=401, detail="Authentication required")
        return identity

    app.dependency_overrides[require_auth] = _identity
    client = TestClient(app)
    client.__enter__()
    return client, identities


# ---------------------------------------------------------------------------
# Procedures — one per documented failure mode
# ---------------------------------------------------------------------------


def r1_workspace_suspension_restore(drill: Drill) -> str:
    """A suspended workspace is concealed, then restored by its still-active owner."""
    owner = f"owner-{uuid.uuid4().hex[:8]}"
    member = f"member-{uuid.uuid4().hex[:8]}"
    drill.act_as(owner)
    workspace = drill.create_workspace()
    invitation = drill.invite(workspace["id"], f"{member}@example.com")
    drill.act_as(member, f"{member}@example.com")
    drill.accept(invitation)

    drill.act_as(owner)
    drill.expect(drill.client.post(f"{WORKSPACES}/{workspace['id']}/suspend"), 200, "suspend")
    concealed_owner = drill.read_workspace(workspace["id"]).status_code

    drill.act_as(member, f"{member}@example.com")
    concealed_member = drill.read_workspace(workspace["id"]).status_code
    refused_restore = drill.client.post(f"{WORKSPACES}/{workspace['id']}/restore").status_code

    drill.act_as(owner)
    drill.expect(drill.client.post(f"{WORKSPACES}/{workspace['id']}/restore"), 200, "restore")
    restored = drill.expect(drill.read_workspace(workspace["id"]), 200, "read after restore")

    _require(concealed_owner == 404, f"a suspended workspace must be concealed, got {concealed_owner}")
    _require(concealed_member == 404, f"a suspended workspace must be concealed, got {concealed_member}")
    _require(
        refused_restore in {403, 404},
        f"a non-owner must not restore a workspace, got {refused_restore}",
    )
    _require(
        restored["workspace"]["lifecycle"] == "ACTIVE",
        f"restored lifecycle was {restored['workspace']['lifecycle']}",
    )
    drill.detail["R-1"] = {"concealed": 404, "non_owner_restore": refused_restore,
                           "restored_lifecycle": restored["workspace"]["lifecycle"]}
    return "suspend conceals the workspace from every member; the owner restores it to ACTIVE"


def r2_installation_suspension_resume(drill: Drill) -> str:
    """A suspended installation stays discoverable, reports SUSPENDED, and resumes."""
    drill.act_as(f"owner-{uuid.uuid4().hex[:8]}")
    workspace = drill.create_workspace()
    installation = drill.install(workspace["id"])

    suspended = drill.expect(
        drill.client.post(
            f"{WORKSPACES}/{workspace['id']}/product-installations/{installation['id']}/suspend"
        ),
        200,
        "suspend installation",
    )
    during = drill.expect(drill.discovery(workspace["id"]), 200, "discovery while suspended")
    resumed = drill.expect(
        drill.client.post(
            f"{WORKSPACES}/{workspace['id']}/product-installations/{installation['id']}/resume"
        ),
        200,
        "resume installation",
    )

    _require(suspended.get("state") == "SUSPENDED", f"suspend reported {suspended.get('state')}")
    _require(
        during["installation"]["state"] == "SUSPENDED",
        "a suspended installation must stay discoverable so an operator can see why it stopped",
    )
    _require(resumed.get("state") == "ENABLED", f"resume reported {resumed.get('state')}")
    _require(
        drill.expect(drill.discovery(workspace["id"]), 200, "discovery after resume")[
            "installation"
        ]["id"] == installation["id"],
        "resume must return the same installation, not a new one",
    )
    drill.detail["R-2"] = {"installation": installation["id"], "during": "SUSPENDED",
                           "after": "ENABLED"}
    return "suspend keeps the row discoverable as SUSPENDED; resume returns the same installation"


def r3_installation_revocation_reinstall(drill: Drill) -> str:
    """Revocation is terminal; recovery is a new audited installation."""
    drill.act_as(f"owner-{uuid.uuid4().hex[:8]}")
    workspace = drill.create_workspace()
    first = drill.install(workspace["id"])
    drill.expect(
        drill.client.post(
            f"{WORKSPACES}/{workspace['id']}/product-installations/{first['id']}/revoke"
        ),
        200,
        "revoke installation",
    )

    gone = drill.discovery(workspace["id"])
    _require(gone.status_code == 404, f"a revoked installation must be concealed, got {gone.status_code}")
    _require(
        drill.error_code(gone) == "PRODUCT_INSTALLATION_NOT_FOUND",
        f"revocation must fail closed with a machine code, got {drill.error_code(gone)}",
    )
    second = drill.install(workspace["id"])
    _require(second["id"] != first["id"], "re-installation must be a new row, not a resurrection")
    _require(second["state"] == "ENABLED", f"re-installed state was {second['state']}")
    drill.detail["R-3"] = {"revoked": first["id"], "reinstalled": second["id"]}
    return "revocation conceals with PRODUCT_INSTALLATION_NOT_FOUND; re-installation is a new row"


def r4_idempotent_replay(drill: Drill) -> str:
    """A retried mutation with the same key and digest replays the original result."""
    drill.act_as(f"owner-{uuid.uuid4().hex[:8]}")
    key = f"drill-{uuid.uuid4().hex}"
    first = drill.client.post(
        WORKSPACES, json={"display_name": "Idempotent"}, headers={"Idempotency-Key": key}
    )
    second = drill.client.post(
        WORKSPACES, json={"display_name": "Idempotent"}, headers={"Idempotency-Key": key}
    )

    _require(first.status_code == 201, f"first attempt returned {first.status_code}")
    _require(second.status_code == 201, f"replay returned {second.status_code}")
    _require(
        second.headers.get("x-idempotency-replay") == "true",
        "a replay must be identified as a replay, or a caller cannot tell it apart from a second write",
    )
    _require(
        drill.body(first)["workspace"]["id"] == drill.body(second)["workspace"]["id"],
        "a replay must return the original resource, not a second one",
    )
    workspaces = drill.expect(drill.client.get(f"{PLATFORM}/me/workspaces"), 200, "list")
    matching = [w for w in workspaces["items"] if w["display_name"] == "Idempotent"]
    _require(len(matching) == 1, f"the replay created {len(matching)} workspaces, not one")
    drill.detail["R-4"] = {"workspace": drill.body(first)["workspace"]["id"], "copies": len(matching)}
    return "replay returns the original resource with X-Idempotency-Replay and creates nothing"


def r5_failed_attempt_releases_the_key(drill: Drill) -> str:
    """A failed attempt must not poison its key: the caller can retry it."""
    drill.act_as(f"owner-{uuid.uuid4().hex[:8]}")
    key = f"drill-{uuid.uuid4().hex}"
    failed = drill.client.post(
        WORKSPACES, json={"display_name": ""}, headers={"Idempotency-Key": key}
    )
    retried = drill.client.post(
        WORKSPACES, json={"display_name": "Recovered"}, headers={"Idempotency-Key": key}
    )

    _require(failed.status_code in {400, 422}, f"the invalid attempt returned {failed.status_code}")
    _require(
        retried.status_code == 201,
        f"retrying the released key returned {retried.status_code}: the key stayed poisoned",
    )
    drill.detail["R-5"] = {"failed": failed.status_code, "retried": retried.status_code}
    return "an invalid attempt releases its key, so the corrected retry is accepted"


def r6_stale_version_reread_then_retry(drill: Drill) -> str:
    """A version conflict is recoverable by re-reading the version, not by retrying blindly."""
    drill.act_as(f"owner-{uuid.uuid4().hex[:8]}")
    workspace = drill.create_workspace()
    stale = drill.client.patch(
        f"{WORKSPACES}/{workspace['id']}",
        json={"display_name": "Stale"},
        headers={"If-Match": "999"},
    )
    _require(stale.status_code == 409, f"a stale If-Match must conflict, got {stale.status_code}")
    code = drill.error_code(stale)
    _require(code == "WORKSPACE_CONFLICT", f"stale conflict carried code {code}")
    _require(
        bool(drill.body(stale).get("error", {}).get("request_id")),
        "a conflict must carry a request id, or the operator cannot correlate it with the audit trail",
    )
    blind = drill.client.patch(
        f"{WORKSPACES}/{workspace['id']}",
        json={"display_name": "Blind retry"},
        headers={"If-Match": "999"},
    )
    _require(
        blind.status_code == 409,
        "retrying the same stale version must keep failing; a blind retry is not a recovery",
    )
    current = drill.expect(drill.read_workspace(workspace["id"]), 200, "re-read")["workspace"]
    retried = drill.client.patch(
        f"{WORKSPACES}/{workspace['id']}",
        json={"display_name": "Recovered"},
        headers={"If-Match": str(current["version"])},
    )
    _require(retried.status_code == 200, f"the re-read retry returned {retried.status_code}")
    drill.detail["R-6"] = {"stale": 409, "code": code, "reread_version": current["version"],
                           "retry": 200}
    return "a stale If-Match conflicts with a request id; re-reading the version makes the retry succeed"


def r7_suspended_membership_restore(drill: Drill) -> str:
    """A suspended membership is restored in place; a revoked one is not."""
    owner = f"owner-{uuid.uuid4().hex[:8]}"
    member = f"member-{uuid.uuid4().hex[:8]}"
    email = f"{member}@example.com"
    drill.act_as(owner)
    workspace = drill.create_workspace()
    invitation = drill.invite(workspace["id"], email)
    drill.act_as(member, email)
    membership = drill.accept(invitation)

    drill.act_as(owner)
    drill.expect(
        drill.client.post(f"{WORKSPACES}/{workspace['id']}/members/{membership['id']}/suspend"),
        200,
        "suspend membership",
    )
    drill.act_as(member, email)
    concealed = drill.read_workspace(workspace["id"]).status_code

    drill.act_as(owner)
    restored = drill.client.post(
        f"{WORKSPACES}/{workspace['id']}/members/{membership['id']}/restore")
    _require(restored.status_code == 200, f"the membership restore failed: {restored.text}")
    restored_body = restored.json()["membership"]
    _require(
        restored_body["id"] == membership["id"],
        "the restore minted a new membership; recovery must preserve the identity",
    )
    drill.act_as(member, email)
    visible = drill.read_workspace(workspace["id"]).status_code

    drill.act_as(owner)
    drill.expect(
        drill.client.post(f"{WORKSPACES}/{workspace['id']}/members/{membership['id']}/revoke"),
        200,
        "revoke membership",
    )
    terminal = drill.client.post(
        f"{WORKSPACES}/{workspace['id']}/members/{membership['id']}/restore")
    _require(
        terminal.status_code == 409,
        "a revoked membership must stay terminal; reviving it would void the revocation "
        f"(observed {terminal.status_code})",
    )
    reinvitation = drill.invite(workspace["id"], email)
    drill.act_as(member, email)
    readmitted = drill.accept(reinvitation)

    _require(concealed == 404, f"a suspended member must be concealed, got {concealed}")
    _require(visible == 200, f"the restored member cannot read the workspace: {visible}")
    _require(
        readmitted["id"] != membership["id"],
        "re-admission after revocation must be a new membership; a revoked one is not resurrected",
    )
    drill.detail["R-7"] = {"suspended": membership["id"], "restored": restored_body["id"],
                           "restore_route": 200, "revoked_restore_route": 409,
                           "readmitted": readmitted["id"]}
    return ("a suspended member is concealed and then restored in place with the same "
            "membership id, while a revoked membership refuses the restore and recovers "
            "only by re-invitation")


@dataclass(frozen=True)
class Procedure:
    identifier: str
    title: str
    run: Callable[[Drill], str] = field(repr=False)


PROCEDURES: tuple[Procedure, ...] = (
    Procedure("R-1", "Workspace suspended by mistake", r1_workspace_suspension_restore),
    Procedure("R-2", "Product integration taken out of service", r2_installation_suspension_resume),
    Procedure("R-3", "Product integration revoked", r3_installation_revocation_reinstall),
    Procedure("R-4", "Mutation retried after a timeout", r4_idempotent_replay),
    Procedure("R-5", "Mutation rejected, then corrected", r5_failed_attempt_releases_the_key),
    Procedure("R-6", "Write refused because the version moved", r6_stale_version_reread_then_retry),
    Procedure("R-7", "Member suspended by mistake", r7_suspended_membership_restore),
)


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------


def drill(only: tuple[str, ...] = ()) -> dict[str, Any]:
    """Run every procedure and return one result record per procedure."""
    selected = [p for p in PROCEDURES if not only or p.identifier in only]
    root = Path(tempfile.mkdtemp(prefix="arkadia-recovery-drill-"))
    results: list[dict[str, Any]] = []
    client = None
    try:
        try:
            client, identities = _compose(root)
        except Exception as exc:  # pragma: no cover - environment failure
            return {
                "verdict": BLOCKED,
                "reason": f"the platform could not be composed: {type(exc).__name__}: {exc}",
                "procedures": [
                    {"identifier": p.identifier, "title": p.title, "verdict": BLOCKED,
                     "assertion": "the platform could not be composed", "detail": {}}
                    for p in selected
                ],
            }
        for procedure in selected:
            context = Drill(client, identities)
            try:
                assertion = procedure.run(context)
                verdict = PASS
            except ProcedureError as exc:
                assertion, verdict = str(exc), FAIL
            except Exception as exc:  # an unexpected exception is a failure, not a skip
                assertion, verdict = f"{type(exc).__name__}: {exc}", FAIL
            results.append({
                "identifier": procedure.identifier,
                "title": procedure.title,
                "verdict": verdict,
                "assertion": assertion,
                "detail": context.detail.get(procedure.identifier, {}),
            })
    finally:
        if client is not None:
            client.__exit__(None, None, None)
        shutil.rmtree(root, ignore_errors=True)

    verdicts = {result["verdict"] for result in results}
    overall = FAIL if FAIL in verdicts else (BLOCKED if BLOCKED in verdicts else PASS)
    return {"verdict": overall, "procedures": results}


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only", action="append", default=[], metavar="R-n",
                        help="run one procedure (repeatable)")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    parser.add_argument("--out", type=Path, default=None, help="write the JSON report here")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    report = drill(tuple(args.only))
    payload = json.dumps(report, indent=2, sort_keys=True)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(payload + "\n", encoding="utf-8")
    if args.json:
        print(payload)
    else:
        print(f"platform recovery drill — {report['verdict']}")
        if report.get("reason"):
            print(f"  {report['reason']}")
        for result in report["procedures"]:
            print(f"  {result['verdict']:8} {result['identifier']}  {result['title']}")
            print(f"           {result['assertion']}")
    return {PASS: 0, FAIL: 1, BLOCKED: 2}[report["verdict"]]


if __name__ == "__main__":
    raise SystemExit(main())
