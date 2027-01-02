#!/usr/bin/env python
"""Prove a product adapter against a *running* platform, not against a manifest.

``scripts/arkadia_adapter_conformance.py`` is a static oracle: it compares what an
adapter *declares* with what the platform *serves*. It cannot see an adapter make a
request, and it cannot see the platform answer one. This script is the operational
counterpart:

  1. it boots a platform surface on a loopback port with a disposable SQLite
     store -- by default the ``/api/platform/v1`` router alone, and with
     ``--platform-app`` the *actual application* (``api.main:app``) that serves
     it in production, then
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
import importlib
import json
import os
import re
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

#: The products this harness can drive. Each entry names the product id the
#: platform catalogue knows and the adapter-owned entry point that is invoked.
#: A product is added here only when its own repository ships that entry point;
#: the harness never synthesises a request the product does not make itself.
PRODUCTS: dict[str, dict[str, str]] = {
    "church-media-os": {
        "entrypoint": "scripts/arkadia-integration-proof.ts",
        "repository": "church-media-os",
        "payload": "workspace list (workspaces[] with installation + integrated)",
    },
    "rhema-farm-os": {
        "entrypoint": "scripts/arkadia-integration-proof.ts",
        "repository": "rhema-farm-os",
        "payload": "farm discovery (organisation + workspace binding + projected records)",
    },
}

DEFAULT_PRODUCT = "church-media-os"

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


#: The product declares its own identity, and this is the only place it does.
#: ``PRODUCTS`` above is the harness's expectation; this is the product's claim.
PRODUCT_DECLARATION = Path("src") / "lib" / "integration" / "arkadia" / "contract.ts"
_PRODUCT_ID_DECLARATION = re.compile(r"ARKADIA_PRODUCT_ID\s*=\s*[\"']([^\"']+)[\"']")


def declared_product_id(product_repo: Path) -> str | None:
    """The product id the checkout claims for itself, or ``None`` if it claims none.

    ``--product`` selects which predicate set scores the run, and it defaults to one
    product. A checkout of the *other* product therefore scores a healthy adapter
    against predicates written for a different payload shape and reports a FAIL that
    belongs to the harness, not to the product. Read the claim instead of trusting the
    flag: the declaration is the product's, and it is what the platform catalogue keys
    on, so disagreement means the run cannot be scored at all.
    """
    path = product_repo / PRODUCT_DECLARATION
    if not path.is_file():
        return None
    match = _PRODUCT_ID_DECLARATION.search(path.read_text(encoding="utf-8", errors="replace"))
    return match.group(1) if match else None


def product_mismatch(product_repo: Path, product_id: str) -> str | None:
    """Why this checkout cannot be scored as ``product_id``, or ``None`` when it can.

    Unscorable is exit 2 (unproven), never exit 1 (a scenario failed): scoring an
    adapter against another product's predicates says nothing about either.
    """
    declared = declared_product_id(product_repo)
    if declared is None:
        return (f"{product_repo} does not declare ARKADIA_PRODUCT_ID in {PRODUCT_DECLARATION}; "
                f"the run could not be attributed to a product")
    if declared != product_id:
        return (f"{product_repo} declares product {declared!r} but --product is {product_id!r}; "
                f"refusing to score one product's adapter against another product's predicates")
    return None


# ── platform process ─────────────────────────────────────────────────────────


class PlatformAppUnimportable(RuntimeError):
    """The declared application surface could not be imported.

    Raised instead of falling back to the router-scoped stub: a harness that silently
    degrades to the stub reports on a surface the product never talks to, and would
    have scored a full pass against a revision whose real application cannot boot.
    """


def _load_asgi_app(target: str) -> Any:
    """Resolve ``module:attribute`` to the ASGI application it names."""
    module_name, separator, attribute = target.partition(":")
    if not separator or not module_name or not attribute:
        raise PlatformAppUnimportable(
            f"{target!r} is not of the form 'module:attribute'")
    try:
        module = importlib.import_module(module_name)
    except Exception as exc:  # noqa: BLE001 - the reason is the finding
        raise PlatformAppUnimportable(
            f"{module_name} could not be imported: {exc.__class__.__name__}: {exc}") from exc
    application = getattr(module, attribute, None)
    if application is None:
        raise PlatformAppUnimportable(
            f"{module_name} exposes no attribute {attribute!r}")
    return application


def _operation_count(application: Any) -> int:
    """How many HTTP operations the served surface advertises."""
    try:
        paths = application.openapi().get("paths", {})
    except Exception:  # noqa: BLE001 - a count is not worth failing a proof over
        return -1
    methods = ("get", "post", "put", "patch", "delete", "head", "options")
    return sum(len([key for key in operation if key in methods])
               for operation in paths.values())


class Platform:
    """A platform surface served on loopback with a disposable store.

    ``platform_app`` selects *which* surface. ``None`` (the historical behaviour)
    serves the ``/api/platform/v1`` router inside a minimal application; the
    application mode serves the real boot surface, so the proof also exercises the
    composition root, the lifespan, and whichever routers happen to be mounted there.
    """

    def __init__(self, data_dir: str, platform_app: str | None = None) -> None:
        # Imported inside the constructor so ``_isolate_environment`` has already run.
        from solspire.organisation_workspace_manager import get_organisation_workspace_manager

        get_organisation_workspace_manager().ensure_schema()
        if platform_app is None:
            from fastapi import FastAPI
            from solspire.platform_workspace_router import router

            self.app = FastAPI(title="Arkadia One platform — integration proof", lifespan=None)
            self.app.include_router(router)
            self.surface_mode = "router_stub"
            self.surface_target = "solspire.platform_workspace_router:router"
        else:
            self.app = _load_asgi_app(platform_app)
            self.surface_mode = "application"
            self.surface_target = platform_app
        self.operations = _operation_count(self.app)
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


def run_adapter(product_repo: Path, base_url: str, token: str, *, product_id: str = DEFAULT_PRODUCT,
                verify: bool = False, project_id: str | None = None,
                actor_email: str | None = None) -> dict[str, Any]:
    """Invoke the product's own adapter entry point and capture its verdict.

    ``actor_email`` is passed to the farm adapter, which binds a *verified platform
    identity* to a Farm account. Setting it to an address that has no Farm account
    is how the unmapped-identity refusal is exercised; leaving it out of the media
    run is deliberate, because media's adapter takes its membership from a
    stand-in inside its own entry point.
    """
    entrypoint = PRODUCTS[product_id]["entrypoint"]
    env = {k: v for k, v in os.environ.items() if not k.startswith("ARKADIA_")}
    env.update({"ARKADIA_PLATFORM_BASE_URL": base_url, "ARKADIA_ID_TOKEN": token,
                "NO_COLOR": "1", "npm_config_update_notifier": "false"})
    if actor_email is not None:
        env["ARKADIA_PROOF_ACTOR_EMAIL"] = actor_email
    if verify:
        env["FIREBASE_PROJECT_ID"] = project_id or "arkadia-proof-project"
    else:
        env["ARKADIA_PROOF_ACCEPT_UNVERIFIED"] = "1"

    command = (["npx", "--yes", "tsx", entrypoint, "--json"]
               if shutil.which("npx") else ["tsx", entrypoint, "--json"])
    completed = subprocess.run(command, cwd=str(product_repo), env=env, capture_output=True,
                               text=True, timeout=180, check=False)
    # A refusal is a result, not an absent result: the farm adapter emits its
    # failure code as JSON and exits 1, so the payload is parsed regardless of
    # exit status. Only an unparseable body yields ``None``.
    payload: Any = None
    if completed.stdout.strip():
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


def get_json(client: Any, path: str, token: str | None, *,
             request_id: str | None = None) -> dict[str, Any]:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    if request_id:
        headers["X-Request-Id"] = request_id
    response = client.get(path, headers=headers)
    body: Any
    try:
        body = response.json()
    except Exception:
        body = None
    return {"status": response.status_code, "body": body,
            "request_id_header": response.headers.get("x-request-id")}


def post_json(client: Any, path: str, token: str, payload: dict[str, Any], *,
              request_id: str | None = None) -> dict[str, Any]:
    headers = {"Authorization": f"Bearer {token}"}
    if request_id:
        headers["X-Request-Id"] = request_id
    response = client.post(path, headers=headers, json=payload)
    try:
        body = response.json()
    except Exception:
        body = None
    return {"status": response.status_code, "body": body,
            "request_id_header": response.headers.get("x-request-id")}


# ── scenarios ────────────────────────────────────────────────────────────────


def _cross_product_isolation(results: list[dict[str, Any]], client: Any, workspace_id: str,
                            product_id: str, token: str) -> None:
    """CONTRACT-02 section 9 on a workspace where two products are installed.

    The rest of this harness drives *one* product per run, so the configuration
    that makes cross-product authorization meaningful — two live installations in
    one workspace — is never built. This scenario builds it and proves the two
    properties that matter operationally:

    * independence: a transition on the other product moves no field of this
      product's installation, and
    * the non-grant: the other product's revocation removes only itself.

    It runs before the adapter leg and touches only the *other* product's
    installation, so every later scenario still sees this product `ENABLED`.
    """
    other = next((candidate for candidate in PRODUCTS if candidate != product_id), None)
    if other is None:
        _record(results, "platform.cross_product_isolation", BLOCKED,
                "a second registered product exists to pair with this one",
                {"products": sorted(PRODUCTS)})
        return

    base = f"/api/platform/v1/organisation-workspaces/{workspace_id}/product-installations"
    paired = post_json(client, base, token, {"product_id": other})
    paired_id = ((paired.get("body") or {}).get("installation") or {}).get("id")
    if paired["status"] != 201 or not paired_id:
        _record(results, "platform.cross_product_isolation", FAIL,
                "both registered products install into one workspace as separate entitlements",
                paired)
        return

    def state_of(name: str) -> dict[str, Any]:
        return (get_json(client, f"{base}/{name}", token).get("body") or {}).get("installation") or {}

    before = state_of(product_id)
    suspend = post_json(client, f"{base}/{paired_id}/suspend", token, {})
    after_suspend = state_of(product_id)
    paired_suspended = state_of(other)
    resume = post_json(client, f"{base}/{paired_id}/resume", token, {})
    revoke = post_json(client, f"{base}/{paired_id}/revoke", token, {})
    concealed = get_json(client, f"{base}/{other}", token)
    after_revoke = state_of(product_id)

    stable = (before == after_suspend == after_revoke and before.get("state") == "ENABLED"
              and bool(before.get("id")))
    verdict = PASS if (stable and suspend["status"] == 200
                       and paired_suspended.get("state") == "SUSPENDED"
                       and resume["status"] == 200 and revoke["status"] == 200
                       and concealed["status"] == 404 and _envelope_ok(concealed)) else FAIL
    _record(results, "platform.cross_product_isolation", verdict,
            "a second product's suspend, resume and revoke move no field of this "
            "product's installation, and its revocation conceals only itself",
            {"product_under_test": product_id, "paired_product": other,
             "installation_before": before, "installation_after_suspend": after_suspend,
             "installation_after_revoke": after_revoke,
             "paired_state_while_suspended": paired_suspended.get("state"),
             "suspend_status": suspend["status"], "resume_status": resume["status"],
             "revoke_status": revoke["status"], "paired_read_after_revoke": concealed["status"]})


def _failure_isolation(results: list[dict[str, Any]], client: Any, workspace_id: str,
                       product_id: str, token: str) -> None:
    """Section E item 8 — a failure stays coded, correlated and confined.

    An adapter satisfies CONTRACT-02 section 8 item 7 by branching on
    ``error.code``; it can only do that if *every* failure of the platform prefix
    arrives in the section 6 envelope, carrying a correlation id it can quote.
    The failure classes an adapter actually meets at this boundary are the
    refusals, and this scenario drives them over real HTTP against the running
    platform with a caller-supplied correlation id, then checks that this
    product's installation is byte-identical afterwards.

    The unanticipated-500 leg is proven in-process by
    ``tests/test_platform_failure_isolation.py``; a running platform offers no
    fault-injection surface, and inventing one here would make the operational
    proof depend on a test hook the product does not have.
    """
    base = f"/api/platform/v1/organisation-workspaces/{workspace_id}/product-installations"
    other = next((candidate for candidate in PRODUCTS if candidate != product_id), None)

    def row(name: str) -> dict[str, Any]:
        return (get_json(client, f"{base}/{name}", token).get("body") or {}).get("installation") or {}

    before = row(product_id)
    other_before = row(other) if other else None

    correlation = f"PROOF-{uuid.uuid4().hex[:12]}"
    unknown = get_json(client, f"{base}/not-a-registered-product", token,
                       request_id=f"{correlation}-a")
    malformed = post_json(client, base, token, {}, request_id=f"{correlation}-b")

    after = row(product_id)
    other_after = row(other) if other else None

    def coded_and_correlated(response: dict[str, Any], expected_id: str) -> bool:
        error = (response.get("body") or {}).get("error") or {}
        return (_envelope_ok(response)
                and error.get("code") != "PLATFORM_ERROR"
                and error.get("request_id") == expected_id
                and response.get("request_id_header") == expected_id)

    confined = before == after and (other is None or other_before == other_after)
    verdict = PASS if (coded_and_correlated(unknown, f"{correlation}-a")
                       and coded_and_correlated(malformed, f"{correlation}-b")
                       and confined and before.get("state") == "ENABLED") else FAIL
    _record(results, "platform.failure_isolation", verdict,
            "every refusal carries a machine code and the caller's correlation id, "
            "and neither refusal moves this product's installation or the paired one",
            {"product_under_test": product_id, "paired_product": other,
             "unknown_product_status": unknown["status"],
             "unknown_product_code": ((unknown.get("body") or {}).get("error") or {}).get("code"),
             "malformed_status": malformed["status"],
             "malformed_code": ((malformed.get("body") or {}).get("error") or {}).get("code"),
             "correlation_echoed": [unknown.get("request_id_header"),
                                    malformed.get("request_id_header")],
             "installation_before": before, "installation_after": after,
             "paired_unchanged": (other is None or other_before == other_after)})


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


def prove(product_repo: Path, product_id: str = DEFAULT_PRODUCT,
          platform_app: str | None = None) -> dict[str, Any]:
    import httpx

    if product_id not in PRODUCTS:
        raise SystemExit(f"unknown product {product_id!r}; known: {sorted(PRODUCTS)}")

    # Checked here as well as in ``main`` so a programmatic caller cannot produce a
    # scored report for a checkout that declares a different product.
    mismatch = product_mismatch(product_repo, product_id)
    if mismatch is not None:
        raise SystemExit(2)

    results: list[dict[str, Any]] = []
    data_dir = tempfile.mkdtemp(prefix="arkadia-platform-proof-")
    subject_a = f"proof-owner-{uuid.uuid4().hex[:8]}"
    subject_b = f"proof-other-{uuid.uuid4().hex[:8]}"
    token_a = _mint_token(subject_a, f"{subject_a}@proof.invalid")
    token_b = _mint_token(subject_b, f"{subject_b}@proof.invalid")

    _isolate_environment(data_dir)
    with Platform(data_dir, platform_app) as platform, httpx.Client(base_url=platform.base_url,
                                                                    timeout=30.0) as client:
        workspace = post_json(client, "/api/platform/v1/organisation-workspaces", token_a,
                              {"display_name": "Proof Congregation"})
        if workspace["status"] != 201:
            _record(results, "platform.setup", FAIL,
                    "a workspace owner can create an organisation workspace",
                    workspace)
            return _package(results, platform, product_repo, data_dir, product_id)
        workspace_id = workspace["body"]["workspace"]["id"]
        _record(results, "platform.setup", PASS,
                "a workspace owner can create an organisation workspace",
                {"status": workspace["status"], "workspace_id": workspace_id,
                 "contract_version": workspace["body"].get("contract_version")})

        installation = post_json(
            client, f"/api/platform/v1/organisation-workspaces/{workspace_id}"
                    f"/product-installations", token_a,
            {"product_id": product_id})
        installation_id = ((installation.get("body") or {}).get("installation") or {}).get("id")
        _record(results, "platform.install", PASS if installation["status"] == 201 else FAIL,
                "the workspace owner can install the product",
                {"status": installation["status"], "installation_id": installation_id})

        # Tenant isolation is a platform property, so it is asserted here once for
        # every product rather than inferred from an adapter's payload: an adapter
        # that refuses for a *different* reason (say, an installation 404) would
        # otherwise let a broken membership predicate pass unnoticed.
        listed = get_json(client, "/api/platform/v1/me/workspaces", token_b)
        visible = [entry for entry in ((listed.get("body") or {}).get("items") or [])
                   if entry.get("workspace_type") == "ORGANISATION"]
        _record(results, "platform.tenant_isolation",
                PASS if (listed["status"] == 200 and visible == []) else FAIL,
                "a non-member's workspace listing contains no organisation workspace of the tenant",
                {"status": listed["status"], "visible_organisation_workspaces": visible,
                 "subject_b": subject_b})

        _cross_product_isolation(results, client, workspace_id, product_id, token_a)
        _failure_isolation(results, client, workspace_id, product_id, token_a)

        if not _node_available():
            for name in _product_scenarios(product_id):
                _record(results, name, SKIPPED,
                        "product adapter invoked against the running platform",
                        {"reason": "node/npx/tsx unavailable in this environment"})
            return _package(results, platform, product_repo, data_dir, product_id)

        if product_id == "rhema-farm-os":
            _farm_adapter_scenarios(
                results, client, platform, product_repo, workspace_id, installation_id,
                token_a, token_b, f"{subject_a}@proof.invalid", f"{subject_b}@proof.invalid")
            return _package(results, platform, product_repo, data_dir, product_id)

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
                                    f"{workspace_id}/product-installations/{product_id}", token_b)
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
                              {"product_id": product_id})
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

    return _package(results, platform, product_repo, data_dir, product_id)


MEDIA_ADAPTER_SCENARIOS = ("adapter.discovery", "adapter.cross_tenant", "platform.tenant_isolation",
                           "platform.cross_product_isolation",
                           "platform.failure_isolation", "adapter.revoked",
                           "adapter.suspended", "adapter.fail_closed")

FARM_ADAPTER_SCENARIOS = ("farm.discovery", "farm.provenance", "farm.cross_tenant",
                          "farm.unmapped_identity", "platform.tenant_isolation",
                          "platform.cross_product_isolation",
                          "platform.failure_isolation",
                          "platform.foreign_workspace", "platform.unauthenticated",
                          "farm.revoked", "farm.suspended", "farm.unauthenticated")


def _product_scenarios(product_id: str) -> tuple[str, ...]:
    """The adapter scenarios a product is expected to record, per product."""
    return FARM_ADAPTER_SCENARIOS if product_id == "rhema-farm-os" else MEDIA_ADAPTER_SCENARIOS


def farm_discovery_ok(payload: dict[str, Any], workspace_id: str, actor_email: str) -> bool:
    """The farm discovery properties CONTRACT-02 §5.1/§5.2/§5.4 describe.

    Pure so a planted defect can be fed to it: the proof's value is that this
    predicate *can* fail, and that is proved in the harness's own test suite.
    """
    identity = payload.get("identity") or {}
    organisation = payload.get("organisation") or {}
    workspace = payload.get("workspace") or {}
    counts = payload.get("counts") or {}
    policy = payload.get("provenance_policy") or {}

    # The summary must agree with the rows it summarises. A count pinned to a
    # literal would pass while the rows said something else, so every count is
    # compared with the collection beside it rather than with a remembered value.
    entity_keys = ("productions", "tasks", "assets", "events", "deliverables", "approvals")
    rows = [row for key in entity_keys for row in (payload.get(key) or [])]
    not_promotable = sum(1 for row in rows
                         if not (row.get("provenance") or {}).get("promotable"))
    counts_agree = all(counts.get(key) == len(payload.get(key) or []) for key in entity_keys)
    counts_agree = counts_agree and counts.get("divisions") == len(payload.get("divisions") or [])

    return bool(
        payload.get("integration") == "arkadia-one"
        and payload.get("product_id") == "rhema-farm-os"
        and payload.get("contract_version") == "1"
        and payload.get("read_only") is True
        and identity.get("binding") == "VERIFIED_EMAIL"
        and identity.get("email") == actor_email
        and organisation.get("workspace_id") == workspace_id
        and workspace.get("status") == "BOUND"
        and workspace.get("workspace_id") == workspace_id
        and workspace.get("installation_state") == "ENABLED"
        and counts_agree
        and len(payload.get("productions") or []) >= 1
        and len(payload.get("divisions") or []) >= 1
        and counts.get("not_promotable") == not_promotable
        and not_promotable >= 1
        and policy.get("unknown_is_not_zero") is True
        and policy.get("promotable_requires_human_confirmation") is True
    )


def farm_provenance_ok(payload: dict[str, Any]) -> bool:
    """Directive §D3: unknown is not zero, and reconstruction is not confirmation."""
    rows = {row.get("farm_record", {}).get("id"): row for row in (payload.get("productions") or [])}

    def record(record_id: str) -> dict[str, Any]:
        return (rows.get(record_id) or {}).get("farm_record") or {}

    def view(record_id: str) -> dict[str, Any]:
        return (rows.get(record_id) or {}).get("provenance") or {}

    return bool(
        rows
        # An unknown quantity is `null`, never a coerced zero.
        and record("prod-unknown").get("quantity") is None
        and record("prod-unknown").get("quantityStatus") == "UNKNOWN"
        and view("prod-unknown").get("class") == "UNKNOWN"
        and view("prod-unknown").get("confirmation") == "PENDING_HUMAN_CONFIRMATION"
        and view("prod-unknown").get("promotable") is False
        # A confirmed count stays promotable: the rule is not "nothing promotes".
        and view("prod-primary").get("class") == "PRIMARY_SOURCE"
        and view("prod-primary").get("promotable") is True
        # A reconstruction is not confirmed operational data.
        and view("prod-reconstructed").get("class") == "RECONSTRUCTED"
        and view("prod-reconstructed").get("promotable") is False
        and view("prod-derived").get("class") == "DERIVED"
        and view("prod-derived").get("promotable") is False
    )


def _farm_adapter_scenarios(results: list[dict[str, Any]], client: Any, platform: Platform,
                            product_repo: Path, workspace_id: str, installation_id: str,
                            token_a: str, token_b: str, email_a: str, email_b: str) -> None:
    """Drive the farm adapter through discovery, refusal, revocation and suspension."""

    def farm_run(token: str, actor_email: str) -> dict[str, Any]:
        return run_adapter(product_repo, platform.base_url, token, product_id="rhema-farm-os",
                           actor_email=actor_email)

    def failure_code(result: dict[str, Any]) -> str | None:
        return ((result.get("payload") or {}).get("error") or {}).get("code")

    first = farm_run(token_a, email_a)
    payload = first.get("payload") or {}
    _record(results, "farm.discovery",
            PASS if (first["exit_code"] == 0 and farm_discovery_ok(payload, workspace_id, email_a))
            else FAIL,
            "the farm adapter binds the verified identity and the ENABLED installation",
            {"exit_code": first["exit_code"],
             "identity": payload.get("identity"),
             "organisation": payload.get("organisation"),
             "workspace": payload.get("workspace"),
             "counts": payload.get("counts"),
             "product_data_source": payload.get("product_data_source"),
             "stderr_tail": first["stderr_tail"]})

    _record(results, "farm.provenance",
            PASS if (first["exit_code"] == 0 and farm_provenance_ok(payload)) else FAIL,
            "unknown is not zero, and reconstructed or derived records are not promotable",
            {"productions": [
                {"id": (row.get("farm_record") or {}).get("id"),
                 "quantity": (row.get("farm_record") or {}).get("quantity"),
                 "provenance": row.get("provenance")}
                for row in (payload.get("productions") or [])]})

    second = farm_run(token_b, email_b)
    _record(results, "farm.cross_tenant",
            PASS if (second["exit_code"] != 0
                     and failure_code(second) in ("WORKSPACE_BINDING_ABSENT",
                                                  "PRODUCT_NOT_INSTALLED")) else FAIL,
            "a mapped farm user who is not a member of the tenant is refused, not shown data",
            {"exit_code": second["exit_code"], "failure_code": failure_code(second),
             "payload": second.get("payload")})

    unmapped = farm_run(token_a, f"unmapped-{uuid.uuid4().hex[:8]}@proof.invalid")
    _record(results, "farm.unmapped_identity",
            PASS if (unmapped["exit_code"] != 0
                     and failure_code(unmapped) == "IDENTITY_UNMAPPED") else FAIL,
            "a verified platform identity with no farm account is refused by the product",
            {"exit_code": unmapped["exit_code"], "failure_code": failure_code(unmapped)})

    outsider = get_json(client, f"/api/platform/v1/organisation-workspaces/"
                                f"{workspace_id}/product-installations/rhema-farm-os", token_b)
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
    after_revoke = farm_run(token_a, email_a)
    _record(results, "farm.revoked",
            PASS if (revoke["status"] == 200 and after_revoke["exit_code"] != 0
                     and failure_code(after_revoke) == "PRODUCT_NOT_INSTALLED") else FAIL,
            "revocation stops farm discovery immediately",
            {"revoke_status": revoke["status"],
             "revoke_body": (revoke.get("body") or {}).get("revocation"),
             "exit_code": after_revoke["exit_code"],
             "failure_code": failure_code(after_revoke)})

    reinstall = post_json(client, f"/api/platform/v1/organisation-workspaces/{workspace_id}"
                                   f"/product-installations", token_a,
                          {"product_id": "rhema-farm-os"})
    reinstall_id = ((reinstall.get("body") or {}).get("installation") or {}).get("id")
    suspend = post_json(client, f"/api/platform/v1/organisation-workspaces/{workspace_id}"
                                 f"/product-installations/{reinstall_id}/suspend", token_a, {})
    while_suspended = farm_run(token_a, email_a)
    resume = post_json(client, f"/api/platform/v1/organisation-workspaces/{workspace_id}"
                                f"/product-installations/{reinstall_id}/resume", token_a, {})
    after_resume = farm_run(token_a, email_a)
    _record(results, "farm.suspended",
            PASS if (suspend["status"] == 200
                     and failure_code(while_suspended) == "PRODUCT_INSTALLATION_SUSPENDED"
                     and resume["status"] == 200
                     and after_resume["exit_code"] == 0
                     and farm_discovery_ok(after_resume.get("payload") or {}, workspace_id,
                                           email_a)) else FAIL,
            "a suspended installation is refused as SUSPENDED and resumes to a working binding",
            {"suspend_status": suspend["status"],
             "failure_code_while_suspended": failure_code(while_suspended),
             "resume_status": resume["status"],
             "exit_code_after_resume": after_resume["exit_code"]})

    no_token = farm_run("", email_a)
    _record(results, "farm.unauthenticated",
            PASS if no_token["exit_code"] != 0 else FAIL,
            "the adapter refuses to run with no caller token",
            {"exit_code": no_token["exit_code"], "stderr_tail": no_token["stderr_tail"]})


def _package(results: list[dict[str, Any]], platform: Platform, product_repo: Path,
             data_dir: str, product_id: str = DEFAULT_PRODUCT) -> dict[str, Any]:
    failures = [r for r in results if r["verdict"] == FAIL]
    skipped = [r for r in results if r["verdict"] in (SKIPPED, BLOCKED)]
    return {
        "programme": "ARK-ECOSYSTEM-001",
        "platform": {
            "surface": "/api/platform/v1",
            "surface_mode": platform.surface_mode,
            "surface_target": platform.surface_target,
            "operations_served": platform.operations,
            "base_url": platform.base_url,
            "auth_mode": "dev-mode (token signature NOT verified)",
            "store": f"disposable SQLite at {data_dir}",
            "revision": _git_revision(REPO_ROOT),
        },
        "product": {
            "product_id": product_id,
            "repository": product_repo.name,
            "adapter_entrypoint": PRODUCTS[product_id]["entrypoint"],
            "payload_shape": PRODUCTS[product_id]["payload"],
            "revision": _git_revision(product_repo),
        },
        "scenarios": results,
        "summary": {"passed": sum(1 for r in results if r["verdict"] == PASS),
                    "failed": len(failures), "unproven": len(skipped),
                    "total": len(results)},
        "verdict": FAIL if failures else (SKIPPED if skipped else PASS),
        "not_claimed": [
            "Firebase token signature verification (needs a Firebase project credential).",
            "Product-side data resolution: each proof entry point declares a stand-in "
            "for its own database and states so; the platform leg is real.",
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
    parser.add_argument("--product", default=DEFAULT_PRODUCT, choices=sorted(PRODUCTS),
                        help="which product adapter to drive (default: %(default)s)")
    parser.add_argument("--json", action="store_true", help="machine-readable report")
    parser.add_argument("--out", type=Path, help="also write the JSON report to this path")
    parser.add_argument(
        "--platform-app",
        metavar="MODULE:ATTRIBUTE",
        help=("serve this ASGI application as the platform surface instead of the "
              "router-scoped stub (e.g. api.main:app). The run is UNPROVEN when it "
              "cannot be imported -- it never degrades to the stub silently."),
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    product_repo = args.product_repo.resolve()
    entrypoint = product_repo / PRODUCTS[args.product]["entrypoint"]
    if not entrypoint.is_file():
        print(f"[proof] UNPROVEN: {entrypoint} does not exist.", file=sys.stderr)
        return 2

    mismatch = product_mismatch(product_repo, args.product)
    if mismatch is not None:
        print(f"[proof] UNPROVEN: {mismatch}", file=sys.stderr)
        return 2

    try:
        report = prove(product_repo, args.product, args.platform_app)
    except PlatformAppUnimportable as exc:
        # Fail closed: an unimportable application is not a licence to score the stub.
        print(f"[proof] UNPROVEN: platform application {args.platform_app!r} "
              f"could not be served: {exc}", file=sys.stderr)
        return 2

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2, sort_keys=False) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(report, indent=2, sort_keys=False))
    else:
        print(f"[proof] platform {report['platform']['revision'][:12]} "
              f"({report['platform']['auth_mode']}) at {report['platform']['base_url']}")
        print(f"[proof] surface  {report['platform']['surface_mode']} "
              f"{report['platform']['surface_target']} "
              f"{report['platform']['operations_served']} operations")
        print(f"[proof] product  {report['product']['product_id']} "
              f"{report['product']['repository']} {report['product']['revision'][:12]}")
        for row in report["scenarios"]:
            print(f"[proof] {row['verdict']:<8} {row['scenario']:<32} {row['assertion']}")
        summary = report["summary"]
        print(f"[proof] {summary['passed']}/{summary['total']} passed, "
              f"{summary['failed']} failed, {summary['unproven']} unproven -> {report['verdict']}")

    return 0 if report["verdict"] == PASS else 1


if __name__ == "__main__":
    raise SystemExit(main())
