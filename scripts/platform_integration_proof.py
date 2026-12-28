#!/usr/bin/env python
"""Prove a product adapter against a *running* platform, not against a manifest.

``scripts/arkadia_adapter_conformance.py`` is a static oracle: it compares what an
adapter *declares* with what the platform *serves*. It cannot see an adapter make a
request, and it cannot see the platform answer one. This script is the operational
counterpart:

  1. it boots the real ``/api/platform/v1`` router on a loopback port with a
     disposable SQLite store, then
  2. drives the product's own adapter entry point against it over HTTP, then
  3. asserts the integration properties CONTRACT-02 sections 4, 5 and 9 describe,
     with a refusal control for each one that can be refused.

Usage:

    python scripts/platform_integration_proof.py --product-repo ../church-media-os
    python scripts/platform_integration_proof.py --product-repo ../church-media-os \
        --json --out evidence/integration-proof.json

Exit status is the verdict: ``0`` only when every scenario passed. ``2`` means a
scenario could not be attempted (missing product checkout, no ``node``/``tsx``) and
is *unproven*, never a pass.

Boundaries this script does not cross, by construction:

* **No real deployment is contacted.** The base URL is generated on ``127.0.0.1`` and
  the store is a fresh temporary directory, so no production row is read or written.
* **No production credential is used.** The platform runs in its documented dev-mode
  (no ``FIREBASE_SERVICE_ACCOUNT_JSON``), which does not verify token signatures, and
  the adapter is passed ``ARKADIA_PROOF_ACCEPT_UNVERIFIED=1``. Token *signature*
  verification is therefore **not** what this proves; server-side authorization,
  tenant isolation, discovery, provenance and revocation are. The signature leg needs
  a Firebase project credential and is reported as ``BLOCKED`` rather than assumed.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

PRODUCT_ID = "church-media-os"
ADAPTER_ENTRYPOINT = "scripts/arkadia-integration-proof.ts"

PASS, FAIL, BLOCKED, SKIPPED = "PASS", "FAIL", "BLOCKED", "SKIPPED"


# ── environment ──────────────────────────────────────────────────────────────


def _isolate_environment(data_dir: str) -> None:
    """Point the platform at a disposable store before its modules are imported.

    ``DATABASE_URL`` is removed rather than overridden: ``persistence.durable``
    treats any value as "PostgreSQL is the canonical backend", and automation
    sandboxes inject one that names an unrelated database. Running this proof
    against that value would write to a database it has no business touching.
    """
    for name in ("DATABASE_URL", "TEST_DATABASE_URL", "FIREBASE_SERVICE_ACCOUNT_JSON",
                 "GOOGLE_APPLICATION_CREDENTIALS"):
        os.environ.pop(name, None)
    os.environ["SOLSPIRE_DATA_DIR"] = data_dir
    os.environ.pop("SOLSPIRE_PROJECTS_DB", None)


def _mint_token(subject: str, email: str) -> str:
    """An unsigned JWT-shaped bearer token for dev-mode identification only.

    Dev-mode decodes the payload without verifying the signature; that is the
    documented local-development behaviour of ``api/auth.py`` and the reason the
    signature leg is reported BLOCKED rather than PASS.
    """
    def segment(payload: dict[str, Any]) -> str:
        raw = json.dumps(payload, separators=(",", ":")).encode()
        return base64.urlsafe_b64encode(raw).decode().rstrip("=")

    header = segment({"alg": "none", "typ": "JWT"})
    claims = segment({"sub": subject, "user_id": subject, "email": email,
                      "email_verified": True, "aud": "arkadia-proof"})
    return f"{header}.{claims}.proof"


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


# ── platform process ─────────────────────────────────────────────────────────


class Platform:
    """The real platform router, served on loopback with a disposable store."""

    def __init__(self, data_dir: str) -> None:
        from fastapi import FastAPI
        # Imported inside the constructor so ``_isolate_environment`` has already run.
        from solspire.organisation_workspace_manager import get_organisation_workspace_manager
        from solspire.platform_workspace_router import router

        get_organisation_workspace_manager().ensure_schema()
        self.app = FastAPI(title="Arkadia One platform — integration proof", lifespan=None)
        self.app.include_router(router)
        self.port = _free_port()
        self.base_url = f"http://127.0.0.1:{self.port}"
        self._server = None
        self._thread: threading.Thread | None = None

    def __enter__(self) -> "Platform":
        import uvicorn

        config = uvicorn.Config(self.app, host="127.0.0.1", port=self.port,
                                log_level="warning", access_log=False)
        self._server = uvicorn.Server(config)
        self._thread = threading.Thread(target=self._server.run, daemon=True)
        self._thread.start()
        deadline = time.time() + 20
        while time.time() < deadline:
            if getattr(self._server, "started", False):
                return self
            time.sleep(0.05)
        raise RuntimeError("platform did not start within 20s")

    def __exit__(self, *exc: object) -> None:
        if self._server is not None:
            self._server.should_exit = True
        if self._thread is not None:
            self._thread.join(timeout=10)


# ── adapter ──────────────────────────────────────────────────────────────────


def _node_available() -> bool:
    return shutil.which("node") is not None and (shutil.which("npx") is not None
                                                 or shutil.which("tsx") is not None)


def run_adapter(product_repo: Path, base_url: str, token: str, *, verify: bool = False,
                project_id: str | None = None) -> dict[str, Any]:
    """Invoke the product's own adapter entry point and capture its verdict."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("ARKADIA_")}
    env.update({"ARKADIA_PLATFORM_BASE_URL": base_url, "ARKADIA_ID_TOKEN": token,
                "NO_COLOR": "1", "npm_config_update_notifier": "false"})
    if verify:
        env["FIREBASE_PROJECT_ID"] = project_id or "arkadia-proof-project"
    else:
        env["ARKADIA_PROOF_ACCEPT_UNVERIFIED"] = "1"

    command = (["npx", "--yes", "tsx", ADAPTER_ENTRYPOINT, "--json"]
               if shutil.which("npx") else ["tsx", ADAPTER_ENTRYPOINT, "--json"])
    completed = subprocess.run(command, cwd=str(product_repo), env=env, capture_output=True,
                               text=True, timeout=180, check=False)
    payload: Any = None
    if completed.returncode == 0 and completed.stdout.strip():
        try:
            payload = json.loads(completed.stdout)
        except json.JSONDecodeError:
            payload = None
    return {"exit_code": completed.returncode,
            "stdout_tail": completed.stdout.strip().splitlines()[-3:],
            "stderr_tail": [line for line in completed.stderr.strip().splitlines()
                            if line.strip()][-3:],
            "payload": payload}


# ── HTTP helpers ─────────────────────────────────────────────────────────────


def get_json(client: Any, path: str, token: str | None) -> dict[str, Any]:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    response = client.get(path, headers=headers)
    body: Any
    try:
        body = response.json()
    except Exception:
        body = None
    return {"status": response.status_code, "body": body,
            "request_id_header": response.headers.get("x-request-id")}


def post_json(client: Any, path: str, token: str, payload: dict[str, Any]) -> dict[str, Any]:
    response = client.post(path, headers={"Authorization": f"Bearer {token}"}, json=payload)
    try:
        body = response.json()
    except Exception:
        body = None
    return {"status": response.status_code, "body": body,
            "request_id_header": response.headers.get("x-request-id")}


# ── scenarios ────────────────────────────────────────────────────────────────


def _record(results: list[dict[str, Any]], scenario: str, verdict: str, assertion: str,
            observed: Any, *, detail: str = "") -> None:
    results.append({"scenario": scenario, "verdict": verdict, "assertion": assertion,
                    "observed": observed, "detail": detail})


def _envelope_ok(response: dict[str, Any]) -> bool:
    body = response.get("body")
    if not isinstance(body, dict):
        return False
    error = body.get("error")
    if not isinstance(error, dict):
        return False
    return (isinstance(error.get("code"), str) and bool(error["code"])
            and isinstance(error.get("message"), str) and bool(error["message"])
            and isinstance(error.get("request_id"), str) and bool(error["request_id"]))


def prove(product_repo: Path) -> dict[str, Any]:
    import httpx

    results: list[dict[str, Any]] = []
    data_dir = tempfile.mkdtemp(prefix="arkadia-platform-proof-")
    subject_a = f"proof-owner-{uuid.uuid4().hex[:8]}"
    subject_b = f"proof-other-{uuid.uuid4().hex[:8]}"
    token_a = _mint_token(subject_a, f"{subject_a}@proof.invalid")
    token_b = _mint_token(subject_b, f"{subject_b}@proof.invalid")

    _isolate_environment(data_dir)
    with Platform(data_dir) as platform, httpx.Client(base_url=platform.base_url,
                                                      timeout=30.0) as client:
        workspace = post_json(client, "/api/platform/v1/organisation-workspaces", token_a,
                              {"display_name": "Proof Congregation"})
        if workspace["status"] != 201:
            _record(results, "platform.setup", FAIL,
                    "a workspace owner can create an organisation workspace",
                    workspace)
            return _package(results, platform, product_repo, data_dir)
        workspace_id = workspace["body"]["workspace"]["id"]
        _record(results, "platform.setup", PASS,
                "a workspace owner can create an organisation workspace",
                {"status": workspace["status"], "workspace_id": workspace_id,
                 "contract_version": workspace["body"].get("contract_version")})

        installation = post_json(
            client, f"/api/platform/v1/organisation-workspaces/{workspace_id}"
                    f"/product-installations", token_a,
            {"product_id": PRODUCT_ID})
        installation_id = ((installation.get("body") or {}).get("installation") or {}).get("id")
        _record(results, "platform.install", PASS if installation["status"] == 201 else FAIL,
                "the workspace owner can install the product",
                {"status": installation["status"], "installation_id": installation_id})

        if not _node_available():
            for name in ("adapter.discovery", "adapter.cross_tenant", "adapter.revoked",
                         "adapter.suspended", "adapter.fail_closed"):
                _record(results, name, SKIPPED,
                        "product adapter invoked against the running platform",
                        {"reason": "node/npx/tsx unavailable in this environment"})
            return _package(results, platform, product_repo, data_dir)

        first = run_adapter(product_repo, platform.base_url, token_a)
        payload = first.get("payload") or {}
        workspaces = payload.get("workspaces") or []
        org = next((w for w in workspaces
                    if w.get("workspace_type") == "ORGANISATION"
                    and w.get("workspace_id") == workspace_id), None)
        personal = next((w for w in workspaces if w.get("workspace_type") == "PERSONAL"), None)
        discovery_ok = bool(
            first["exit_code"] == 0
            and payload.get("contract_version") == "1"
            and (payload.get("identity") or {}).get("provider") == "firebase"
            and (payload.get("identity") or {}).get("subject_ref")
            and org is not None
            and org.get("lifecycle") == "ACTIVE"
            and org.get("caller_role") in ("OWNER", "ADMIN", "MEMBER", "GUEST")
            and (org.get("installation") or {}).get("state") == "ENABLED"
            and org.get("integrated") is True
        )
        _record(results, "adapter.discovery", PASS if discovery_ok else FAIL,
                "the adapter resolves identity, the workspace and an ENABLED installation",
                {"exit_code": first["exit_code"],
                 "identity": payload.get("identity"),
                 "organisation_workspace": org,
                 "personal_workspace": personal,
                 "request_id": payload.get("request_id"),
                 "truncated": payload.get("truncated"),
                 "stderr_tail": first["stderr_tail"]})

        second = run_adapter(product_repo, platform.base_url, token_b)
        second_payload = second.get("payload") or {}
        visible = [w for w in (second_payload.get("workspaces") or [])
                   if w.get("workspace_type") == "ORGANISATION"]
        _record(results, "adapter.cross_tenant",
                PASS if (second["exit_code"] == 0 and not visible) else FAIL,
                "a different subject cannot see another tenant's workspace",
                {"exit_code": second["exit_code"], "visible_organisation_workspaces": visible,
                 "subject": (second_payload.get("identity") or {}).get("subject_ref")})

        outsider = get_json(client, f"/api/platform/v1/organisation-workspaces/"
                                    f"{workspace_id}/product-installations/{PRODUCT_ID}", token_b)
        _record(results, "platform.foreign_workspace",
                PASS if (outsider["status"] == 404 and _envelope_ok(outsider)) else FAIL,
                "a non-member's workspace read is an enveloped 404, not a 403 oracle",
                outsider)

        anonymous = get_json(client, "/api/platform/v1/me", None)
        _record(results, "platform.unauthenticated",
                PASS if (anonymous["status"] == 401 and _envelope_ok(anonymous)
                         and anonymous["body"]["error"]["request_id"]
                         == anonymous["request_id_header"]) else FAIL,
                "an unauthenticated read is a 401 in the CONTRACT-02 section 6 envelope",
                anonymous)

        revoke = post_json(client, f"/api/platform/v1/organisation-workspaces/{workspace_id}"
                                    f"/product-installations/{installation_id}/revoke",
                           token_a, {})
        after_revoke = run_adapter(product_repo, platform.base_url, token_a)
        revoked_payload = after_revoke.get("payload") or {}
        revoked_org = next((w for w in (revoked_payload.get("workspaces") or [])
                            if w.get("workspace_id") == workspace_id), None)
        _record(results, "adapter.revoked",
                PASS if (revoke["status"] == 200 and after_revoke["exit_code"] == 0
                         and revoked_org is not None
                         and revoked_org.get("installation") is None
                         and revoked_org.get("integrated") is False) else FAIL,
                "revocation removes the installation from discovery immediately",
                {"revoke_status": revoke["status"],
                 "revoke_body": (revoke.get("body") or {}).get("revocation"),
                 "workspace_after_revoke": revoked_org})

        reinstall = post_json(client, f"/api/platform/v1/organisation-workspaces/"
                                       f"{workspace_id}/product-installations", token_a,
                              {"product_id": PRODUCT_ID})
        reinstall_id = ((reinstall.get("body") or {}).get("installation") or {}).get("id")
        suspend = post_json(client, f"/api/platform/v1/organisation-workspaces/{workspace_id}"
                                     f"/product-installations/{reinstall_id}/suspend", token_a, {})
        after_suspend = run_adapter(product_repo, platform.base_url, token_a)
        suspended_org = next((w for w in ((after_suspend.get("payload") or {}).get("workspaces") or [])
                              if w.get("workspace_id") == workspace_id), None)
        resume = post_json(client, f"/api/platform/v1/organisation-workspaces/{workspace_id}"
                                    f"/product-installations/{reinstall_id}/resume", token_a, {})
        after_resume = run_adapter(product_repo, platform.base_url, token_a)
        resumed_org = next((w for w in ((after_resume.get("payload") or {}).get("workspaces") or [])
                            if w.get("workspace_id") == workspace_id), None)
        _record(results, "adapter.suspended",
                PASS if (suspend["status"] == 200
                         and (suspended_org or {}).get("installation", {}).get("state") == "SUSPENDED"
                         and (suspended_org or {}).get("integrated") is False
                         and resume["status"] == 200
                         and (resumed_org or {}).get("integrated") is True) else FAIL,
                "a suspended installation reads SUSPENDED and not integrated, and resumes",
                {"suspend_status": suspend["status"], "workspace_while_suspended": suspended_org,
                 "resume_status": resume["status"], "workspace_after_resume": resumed_org})

        closed = run_adapter(product_repo, platform.base_url, token_a, verify=True)
        _record(results, "adapter.fail_closed",
                PASS if closed["exit_code"] != 0 else FAIL,
                "the adapter refuses to run without an explicitly accepted unverified mode",
                {"exit_code": closed["exit_code"], "stdout_tail": closed["stdout_tail"],
                 "stderr_tail": closed["stderr_tail"]})

    return _package(results, platform, product_repo, data_dir)


def _package(results: list[dict[str, Any]], platform: Platform, product_repo: Path,
             data_dir: str) -> dict[str, Any]:
    failures = [r for r in results if r["verdict"] == FAIL]
    skipped = [r for r in results if r["verdict"] in (SKIPPED, BLOCKED)]
    return {
        "programme": "ARK-ECOSYSTEM-001",
        "platform": {
            "surface": "/api/platform/v1",
            "base_url": platform.base_url,
            "auth_mode": "dev-mode (token signature NOT verified)",
            "store": f"disposable SQLite at {data_dir}",
            "revision": _git_revision(REPO_ROOT),
        },
        "product": {
            "repository": product_repo.name,
            "adapter_entrypoint": ADAPTER_ENTRYPOINT,
            "revision": _git_revision(product_repo),
        },
        "scenarios": results,
        "summary": {"passed": sum(1 for r in results if r["verdict"] == PASS),
                    "failed": len(failures), "unproven": len(skipped),
                    "total": len(results)},
        "verdict": FAIL if failures else (SKIPPED if skipped else PASS),
        "not_claimed": [
            "Firebase token signature verification (needs a Firebase project credential).",
            "Product-side membership resolution: the proof entry point declares a "
            "stand-in membership and states so.",
            "Any deployed environment, any production data, any acceptance.",
        ],
    }


def _git_revision(path: Path) -> str:
    try:
        completed = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(path),
                                   capture_output=True, text=True, timeout=20, check=False)
        return completed.stdout.strip() if completed.returncode == 0 else "unknown"
    except Exception:
        return "unknown"


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--product-repo", required=True, type=Path,
                        help="checkout of the product repository that owns the adapter")
    parser.add_argument("--json", action="store_true", help="machine-readable report")
    parser.add_argument("--out", type=Path, help="also write the JSON report to this path")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    product_repo = args.product_repo.resolve()
    if not (product_repo / ADAPTER_ENTRYPOINT).is_file():
        print(f"[proof] UNPROVEN: {product_repo / ADAPTER_ENTRYPOINT} does not exist.",
              file=sys.stderr)
        return 2

    report = prove(product_repo)

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2, sort_keys=False) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(report, indent=2, sort_keys=False))
    else:
        print(f"[proof] platform {report['platform']['revision'][:12]} "
              f"({report['platform']['auth_mode']}) at {report['platform']['base_url']}")
        print(f"[proof] product  {report['product']['repository']} "
              f"{report['product']['revision'][:12]}")
        for row in report["scenarios"]:
            print(f"[proof] {row['verdict']:<8} {row['scenario']:<32} {row['assertion']}")
        summary = report["summary"]
        print(f"[proof] {summary['passed']}/{summary['total']} passed, "
              f"{summary['failed']} failed, {summary['unproven']} unproven -> {report['verdict']}")

    return 0 if report["verdict"] == PASS else 1


if __name__ == "__main__":
    raise SystemExit(main())
