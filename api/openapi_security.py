"""OpenAPI security metadata derived from FastAPI's actual dependency graph.

The schema is descriptive, not an authorization engine. Route dependencies remain the
runtime authority. Every operation gets an explicit OpenAPI security field plus a
machine-readable x-arkadia-auth-boundary classification so CI can detect drift.
"""
from __future__ import annotations

from typing import Any, Iterable
import inspect

from fastapi import FastAPI
from fastapi.routing import APIRoute

HTTP_METHODS = {"get", "put", "post", "delete", "options", "head", "patch", "trace"}
BEARER_SCHEME = "FirebaseBearer"
SOVEREIGN_SCHEME = "SovereignKeyHeader"
WEBHOOK_SCHEME = "GitHubWebhookHMAC"
#: Broker-issued machine JWT for the Executive Office principal. A distinct
#: scheme from FirebaseBearer: a human token cannot satisfy it and a machine
#: token cannot satisfy FirebaseBearer.
EXECUTIVE_MACHINE_SCHEME = "ExecutiveMachineBearer"

# These are intentionally public entry points in the N-ATLaS tester flow. Their
# subsequent run token is path-scoped by api.auth.require_auth and must not grant
# authority to other routes.
PUBLIC_CAPABILITY_PATHS = {
    "/api/lab/engineering/n-atlas/test-session",
    "/api/lab/engineering/n-atlas/catalog",
}

#: HMAC-verified ingress endpoints. Their authentication is a signature over the
#: raw body plus a server-side installation/repository binding, both verified
#: inside the handler — not an account session. Named explicitly so the boundary
#: is declared rather than inferred from whether a literal happens to appear in
#: the handler source.
WEBHOOK_HMAC_PATHS = {
    "/api/lab/engineering/pr-review/webhook",
}

def _dependency_callables(dependant: Any) -> Iterable[Any]:
    """Walk nested FastAPI dependencies, including router-level dependencies."""
    for item in getattr(dependant, "dependencies", ()) or ():
        yield item.call
        yield from _dependency_callables(item)

def _name(call: Any) -> str:
    return getattr(call, "__name__", call.__class__.__name__)


def _handler_source(endpoint: Any) -> str:
    """Read a handler's own lines straight from its compiled file.

    `inspect.getsource` resolves through `linecache`, whose entries survive
    `checkcache()` when they carry the file's real (size, mtime). A stale entry
    therefore returns *wrong lines with no error*: a route whose handler
    authenticates inline was silently classified `anonymous_no_auth_guard`, which
    is a false claim about a security boundary rather than a missing one. Reading
    the compiled file directly cannot be poisoned by another module's cache.

    Raises OSError when the source cannot be read, so the caller can refuse to
    adjudicate instead of guessing.
    """
    code = getattr(endpoint, "__code__", None)
    filename = getattr(code, "co_filename", None)
    if not code or not filename:
        raise OSError("endpoint has no compiled source file")
    with open(filename, "r", encoding="utf-8") as handle:
        lines = handle.readlines()
    first = code.co_firstlineno
    if hasattr(code, "co_lines"):
        last = max((lineno for _, _, lineno in code.co_lines() if lineno), default=first)
    else:
        last = first
    if first < 1 or last > len(lines):
        raise OSError(f"handler lines {first}-{last} fall outside {filename}")
    return "".join(lines[first - 1:last])

def _join_path(prefix: str, path: str) -> str:
    if not prefix:
        return path
    if path == prefix or path.startswith(prefix.rstrip("/") + "/"):
        return path
    return prefix.rstrip("/") + "/" + path.lstrip("/")


def _route_bindings(routes: Iterable[Any], prefix: str = "", inherited: tuple[Any, ...] = ()):
    """Flatten FastAPI's lazy included-router wrappers while preserving prefixes."""
    for item in routes:
        if isinstance(item, APIRoute):
            yield _join_path(prefix, item.path), item, inherited
            continue
        original_router = getattr(item, "original_router", None)
        if original_router is not None:
            context = getattr(item, "include_context", None)
            child_prefix = _join_path(prefix, getattr(context, "prefix", "") or "")
            child_dependencies = tuple(getattr(context, "dependencies", ()) or ())
            yield from _route_bindings(
                getattr(original_router, "routes", ()),
                child_prefix,
                inherited + child_dependencies,
            )
            continue
        nested = getattr(item, "routes", None)
        if nested:
            yield from _route_bindings(nested, prefix, inherited)


def _boundary(
    route: APIRoute, inherited_dependencies: tuple[Any, ...] = (), effective_path: str | None = None
) -> tuple[list[dict[str, list[Any]]], dict[str, Any]]:
    calls = list(_dependency_callables(route.dependant))
    inherited_calls = [
        getattr(dependency, "dependency", dependency)
        for dependency in inherited_dependencies
    ]
    names = {_name(call) for call in calls + inherited_calls}
    path = effective_path or route.path

    if path in PUBLIC_CAPABILITY_PATHS and "require_lab_auth" in names:
        return [], {
            "classification": "public_capability_entry",
            "runtime_guard": "require_lab_auth",
            "note": "Public entry only; subsequent capability is session- and path-scoped.",
        }

    # Declared HMAC ingress, checked before the account guards: the Lab router's
    # `require_lab_auth` dependency is present on every route, but this path is
    # exempted from it and authenticated by the signature instead. Classifying it
    # as a bearer route would disclose a guard it does not have.
    if path in WEBHOOK_HMAC_PATHS:
        return [{WEBHOOK_SCHEME: []}], {
            "classification": "github_webhook_hmac",
            "runtime_guard": "X-Hub-Signature-256",
            "algorithm": "HMAC-SHA256",
        }

    if "require_sovereign" in names:
        return [{BEARER_SCHEME: []}], {
            "classification": "firebase_bearer_sovereign",
            "runtime_guard": "require_sovereign",
            "minimum_access_level": 3,
        }

    # Executive Office machine principal (ARKADIA-CHIEF-001). Checked before the
    # human guards because `require_founder_human` itself depends on
    # `require_auth`; the machine routes must not be documented as human ones.
    if "require_executive_principal" in names:
        return [{EXECUTIVE_MACHINE_SCHEME: []}], {
            "classification": "executive_machine_bearer",
            "runtime_guard": "require_executive_principal",
            "note": (
                "Broker-issued short-lived machine JWT plus a live delegation "
                "check on every request. Not satisfiable by a Firebase token."
            ),
        }

    if "require_founder_human" in names:
        return [{BEARER_SCHEME: []}], {
            "classification": "firebase_bearer",
            "runtime_guard": "require_founder_human",
            "note": "Human Founder identity; machine tokens are explicitly refused.",
        }

    if "require_auth" in names or "require_lab_auth" in names or "require_project_owner" in names:
        return [{BEARER_SCHEME: []}], {
            "classification": "firebase_bearer",
            "runtime_guard": sorted(names.intersection({
                "require_auth", "require_lab_auth", "require_project_owner"
            })),
        }

    if "get_current_user" in names or "_get_current_user" in names:
        return [{BEARER_SCHEME: []}, {}], {
            "classification": "optional_firebase_bearer",
            "runtime_guard": "get_current_user",
        }

    try:
        source = _handler_source(route.endpoint)
    except (OSError, TypeError, ValueError) as exc:
        # An unreadable handler is an *unknown* boundary, not an anonymous one.
        # Reporting `anonymous_no_auth_guard` here asserts a security property we
        # could not read, which is how the `/api/forge` boundary silently degraded.
        # Fail closed and demand adjudication.
        return [], {
            "classification": "source_unavailable",
            "runtime_guard": None,
            "review_required": True,
            "note": f"handler source unreadable ({type(exc).__name__}); boundary not adjudicated",
        }

    # Inline calls to the same auth helpers are runtime boundaries even when they
    # are not expressed as FastAPI Depends nodes.
    if "require_auth(" in source or "await require_auth" in source:
        return [{BEARER_SCHEME: []}], {
            "classification": "firebase_bearer",
            "runtime_guard": "require_auth_called_inline",
        }

    if "X-Hub-Signature-256" in source:
        return [{WEBHOOK_SCHEME: []}], {
            "classification": "github_webhook_hmac",
            "runtime_guard": "X-Hub-Signature-256",
            "algorithm": "HMAC-SHA256",
        }

    # HTTP header names are case-insensitive, so this must match the repository's
    # own lowercase spellings (`request.headers.get("x-sovereign-key")`) as well as
    # the canonical mixed case. A case-sensitive match declared every such route
    # anonymous while it refused anonymous callers at runtime.
    lowered_source = source.lower()
    if "sovereign_key" in lowered_source and "x-sovereign-key" in lowered_source:
        return [{SOVEREIGN_SCHEME: []}], {
            "classification": "sovereign_key_header",
            "runtime_guard": "X-Sovereign-Key",
        }

    if "_get_current_user" in source or "get_current_user" in source:
        requires_identity = (
            ("if not user" in source or "if user is None" in source)
            and ("status_code=401" in source or "Authentication required" in source)
        )
        if requires_identity:
            return [{BEARER_SCHEME: []}], {
                "classification": "firebase_bearer",
                "runtime_guard": "inline_identity_check",
            }
        return [{BEARER_SCHEME: []}, {}], {
            "classification": "optional_firebase_bearer",
            "runtime_guard": "inline_get_current_user",
        }

    # No auth dependency or inline auth check exists in the handler: document the
    # actual anonymous boundary explicitly. This is a disclosure of current runtime
    # behavior, not an endorsement that mutating public routes are safe.
    return [], {
        "classification": "anonymous_no_auth_guard",
        "runtime_guard": None,
    }

def install_openapi_security(app: FastAPI) -> None:
    """Install explicit per-operation security metadata on the completed application."""
    original_openapi = app.openapi

    def custom_openapi() -> dict[str, Any]:
        if app.openapi_schema:
            return app.openapi_schema
        schema = original_openapi()
        schemes = schema.setdefault("components", {}).setdefault("securitySchemes", {})
        schemes[BEARER_SCHEME] = {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "Firebase ID token or path-scoped N-ATLaS capability",
            "description": "Firebase ID token verified by Arkadia auth; N-ATLaS tester capabilities are accepted only on their scoped run endpoint.",
        }
        schemes[SOVEREIGN_SCHEME] = {
            "type": "apiKey",
            "in": "header",
            "name": "X-Sovereign-Key",
            "description": "Sovereign gate key for the forge operation.",
        }
        schemes[WEBHOOK_SCHEME] = {
            "type": "apiKey",
            "in": "header",
            "name": "X-Hub-Signature-256",
            "description": "GitHub webhook HMAC-SHA256 signature; requires the configured SOVEREIGN_KEY secret.",
        }
        schemes[EXECUTIVE_MACHINE_SCHEME] = {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "Broker-issued EdDSA machine JWT (max 5 minutes)",
            "description": (
                "Short-lived machine token issued by the Arkadia Executive Identity "
                "Broker for service:ARKADIA-CHIEF-001. Validated against the live "
                "delegation record on every request; a Firebase human token is not "
                "accepted, and this token is not accepted on human routes."
            ),
        }
        routes = {
            (effective_path, method.lower()): (route, inherited_dependencies)
            for effective_path, route, inherited_dependencies in _route_bindings(app.routes)
            for method in route.methods or ()
            if method.lower() in HTTP_METHODS
        }
        for path, path_item in schema.get("paths", {}).items():
            for method, operation in path_item.items():
                if method.lower() not in HTTP_METHODS or not isinstance(operation, dict):
                    continue
                binding = routes.get((path, method.lower()))
                if binding is None:
                    operation["security"] = []
                    operation["x-arkadia-auth-boundary"] = {
                        "classification": "unmatched_openapi_operation",
                        "review_required": True,
                    }
                    continue
                route, inherited_dependencies = binding
                security, boundary = _boundary(route, inherited_dependencies, path)
                operation["security"] = security
                operation["x-arkadia-auth-boundary"] = boundary
        app.openapi_schema = schema
        return schema

    app.openapi = custom_openapi  # type: ignore[method-assign]
