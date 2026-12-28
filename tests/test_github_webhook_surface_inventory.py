"""Webhook ingress surface inventory.

Three operations the application serves take webhook traffic, and they have
different authentication postures:

``POST /api/github/webhook``
    Verifies an HMAC-SHA256 signature (``X-Hub-Signature-256``) when
    ``SOVEREIGN_KEY`` is configured, and busts the in-memory corpus cache.

``POST /api/webhook/github``
    Has no runtime guard at all and forces a full corpus re-ingest
    (``_get_scrolls(force=True)``) for any caller that sends
    ``X-GitHub-Event: push``.

``POST /api/lab/engineering/pr-review/webhook``
    GitHub App delivery ingress (``api/lab_routes.py``). Verifies the same
    ``X-Hub-Signature-256`` signature, deduplicates by delivery id, and
    enqueues — it never executes. Declared as an HMAC ingress in
    ``api/openapi_security.WEBHOOK_HMAC_PATHS``.

Every posture is *disclosed* — ``api/openapi_security.py`` derives
``x-arkadia-auth-boundary`` from the handler's dependency graph, and the second
route is classified ``anonymous_no_auth_guard`` rather than left unclassified.
Disclosure is not endorsement: changing that route's authorization is a
sovereign decision, so this guard does not change it.

What was missing is binding. ``tests/test_openapi_security_production_contract.py``
pins one route's ``security`` and nothing else, so the anonymous route could
change posture — or a third webhook could be mounted — with no test to report
it. This file binds the whole surface to a recorded inventory: the set of
webhook operations, each one's auth classification, runtime guard and security
schemes. Any addition, removal or posture change is then a visible, reviewed
edit to this record rather than a silent drift.

The surface is selected by *posture as well as by name*. Keying the inventory on
``"webhook" in path`` alone let the Lab ingress sit in the served surface but not
in the record, because the record was written before that route existed and
nothing bound an ingress whose path happens to spell something else. An
operation that requires the ``GitHubWebhookHMAC`` scheme is a webhook ingress
whatever its path says, so the detector unions the two signals — and a control
proves the name-only shape misses an HMAC ingress at ``/api/lab/pr-review/events``.

The same measurement found the second handler *shadowed* the first at module
level: both were named ``github_webhook`` (``ruff --select F811``). FastAPI had
already captured each function at decoration time, so behaviour was unaffected,
but a maintainer editing ``github_webhook`` would silently edit the wrong
handler. The duplicate is renamed, and the emitted ``operationId`` is pinned
here so the rename stays schema-neutral.

Negative controls feed the detectors the defect shapes they exist to catch, so a
guard that stops detecting cannot pass by agreeing with itself.
"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
MAIN_PATH = ROOT / "api" / "main.py"

HTTP_METHODS = {"get", "put", "post", "delete", "options", "head", "patch", "trace"}

#: The published ``operationId`` of the corpus-resync route. Pinned because the
#: handler was renamed to remove a module-level shadowing; the emitted schema
#: must not move with it.
RECORDED_RESYNC_OPERATION_ID = "github_webhook_api_webhook_github_post"

#: Every webhook operation the application serves, with the posture the OpenAPI
#: metadata reports for it. ``security`` is normalized by
#: :func:`_security_schemes` to a tuple of scheme-name tuples.
#:
#: Literal content on purpose: it is a record to review, not a value computed
#: from the schema it is supposed to judge.
RECORDED_WEBHOOK_OPERATIONS: dict[tuple[str, str], dict] = {
    ("post", "/api/github/webhook"): {
        "classification": "github_webhook_hmac",
        "runtime_guard": "X-Hub-Signature-256",
        "security": (("GitHubWebhookHMAC",),),
    },
    ("post", "/api/lab/engineering/pr-review/webhook"): {
        "classification": "github_webhook_hmac",
        "runtime_guard": "X-Hub-Signature-256",
        "security": (("GitHubWebhookHMAC",),),
    },
    ("post", "/api/webhook/github"): {
        "classification": "anonymous_no_auth_guard",
        "runtime_guard": None,
        "security": (),
    },
}


# ---------------------------------------------------------------------------
# Detectors (module level, so the negative controls exercise the same code the
# live assertions use).
# ---------------------------------------------------------------------------


def _security_schemes(operation: dict) -> tuple[tuple[str, ...], ...]:
    """An operation's ``security`` requirement, normalized for comparison."""
    return tuple(
        tuple(sorted(requirement)) for requirement in operation.get("security") or []
    )


def _declared_webhook_schemes() -> tuple[str, ...]:
    """The security scheme the platform uses for signature-verified ingress.

    Read from ``api.openapi_security`` rather than restated here, so the detector
    and the metadata producer cannot disagree about what a webhook looks like.
    Imported lazily: this module stays importable without the application stack.
    """
    from api import openapi_security

    return (openapi_security.WEBHOOK_SCHEME,)


def _declared_hmac_paths() -> set[str]:
    """Ingress paths the platform declares HMAC-verified by name."""
    from api import openapi_security

    return set(openapi_security.WEBHOOK_HMAC_PATHS)


def _is_webhook_operation(
    path: str, operation: dict, webhook_schemes: tuple[str, ...]
) -> bool:
    """An ingress is selected by its path name **or** by the scheme it requires.

    The name alone is a convention, not the surface: an HMAC-verified receiver
    mounted at ``/api/lab/pr-review/events`` is a webhook the application serves
    and the record must carry. Passing ``webhook_schemes=()`` reproduces the
    name-only shape, which is how the controls prove the widening is load-bearing.
    """
    if "webhook" in path.lower():
        return True
    required = {
        scheme for requirement in _security_schemes(operation) for scheme in requirement
    }
    return bool(required.intersection(webhook_schemes))


def _webhook_inventory(
    schema: dict, webhook_schemes: tuple[str, ...] | None = None
) -> dict[tuple[str, str], dict]:
    """Every served webhook operation, with the posture the metadata reports."""
    schemes = _declared_webhook_schemes() if webhook_schemes is None else webhook_schemes
    inventory: dict[tuple[str, str], dict] = {}
    for path, operations in (schema.get("paths") or {}).items():
        for method, operation in operations.items():
            if method not in HTTP_METHODS:
                continue
            if not _is_webhook_operation(path, operation, schemes):
                continue
            boundary = operation.get("x-arkadia-auth-boundary") or {}
            inventory[(method, path)] = {
                "classification": boundary.get("classification"),
                "runtime_guard": boundary.get("runtime_guard"),
                "security": _security_schemes(operation),
            }
    return inventory


def _inventory_drift(
    actual: dict[tuple[str, str], dict],
    recorded: dict[tuple[str, str], dict],
) -> list[str]:
    """Differences between the served surface and the recorded one.

    An empty list means the two agree. A new webhook, a retired one, and a
    changed posture are reported separately: they call for different reviews.
    """
    drift: list[str] = []
    for key in sorted(set(actual) - set(recorded)):
        drift.append(
            f"{key[0].upper()} {key[1]} is a webhook operation absent from the "
            f"recorded inventory"
        )
    for key in sorted(set(recorded) - set(actual)):
        drift.append(
            f"{key[0].upper()} {key[1]} is recorded but is no longer served"
        )
    for key in sorted(set(actual) & set(recorded)):
        if actual[key] != recorded[key]:
            drift.append(
                f"{key[0].upper()} {key[1]} posture drifted: recorded "
                f"{recorded[key]!r}, served {actual[key]!r}"
            )
    return drift


def _duplicate_function_names(source: str) -> list[str]:
    """Module-level function names defined more than once in ``source``.

    The ``ruff`` F811 class. Only module-level definitions are considered: a
    second definition of the same name silently replaces the first binding, so
    the name a reader edits is not necessarily the object the decorator captured.
    """
    lines: dict[str, list[int]] = {}
    for node in ast.parse(source).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            lines.setdefault(node.name, []).append(node.lineno)
    return sorted(name for name, seen in lines.items() if len(seen) > 1)


# ---------------------------------------------------------------------------
# Live assertions.
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def schema() -> dict:
    from api.main import app

    return app.openapi()


def test_live_webhook_surface_matches_the_recorded_inventory(schema: dict) -> None:
    drift = _inventory_drift(_webhook_inventory(schema), RECORDED_WEBHOOK_OPERATIONS)
    assert drift == [], "\n".join(drift)


def test_recorded_inventory_is_literal_content_for_every_webhook() -> None:
    """The record is content, not a wildcard: removing an entry is an edit.

    Without this, the record could be derived from the schema it judges (or
    widened to a wildcard) and the inventory check would agree with itself.
    """
    assert set(RECORDED_WEBHOOK_OPERATIONS) == {
        ("post", "/api/github/webhook"),
        ("post", "/api/lab/engineering/pr-review/webhook"),
        ("post", "/api/webhook/github"),
    }
    assert (
        RECORDED_WEBHOOK_OPERATIONS[("post", "/api/webhook/github")]["runtime_guard"]
        is None
    ), "the anonymous resync route is recorded as unguarded; a guard is a posture change"


def _postures_by_path() -> dict[str, dict]:
    """The recorded postures keyed by path, for the ingress-path comparison."""
    return {
        path: posture for (_method, path), posture in RECORDED_WEBHOOK_OPERATIONS.items()
    }


def test_every_declared_hmac_ingress_is_recorded() -> None:
    """A path the platform declares HMAC-verified must carry an inventory entry.

    Derived from ``api.openapi_security`` rather than restated, so declaring a new
    ingress and forgetting the record is the edit that reddens this node.
    """
    declared = _declared_hmac_paths() | {"/api/github/webhook"}
    schemes = set(_declared_webhook_schemes())
    recorded = {
        path
        for path, posture in _postures_by_path().items()
        if schemes.intersection(
            scheme for requirement in posture["security"] for scheme in requirement
        )
    }
    assert recorded == declared, (
        "the recorded HMAC ingress paths and the platform's declared ones disagree: "
        f"declared {sorted(declared)}, recorded {sorted(recorded)}"
    )


def test_resync_route_keeps_its_published_operation_id(schema: dict) -> None:
    operation = schema["paths"]["/api/webhook/github"]["post"]
    assert operation["operationId"] == RECORDED_RESYNC_OPERATION_ID


def test_main_module_defines_no_duplicate_function_name() -> None:
    duplicates = _duplicate_function_names(MAIN_PATH.read_text(encoding="utf-8"))
    assert duplicates == [], (
        "api/main.py defines these function names more than once, so a second "
        f"definition shadows the first: {duplicates}"
    )


# ---------------------------------------------------------------------------
# Controls. These prove the detectors report the defects they exist to catch.
# ---------------------------------------------------------------------------


def _schema_from(entries: dict[tuple[str, str], dict]) -> dict:
    """Render recorded/perturbed postures as an OpenAPI-shaped schema."""
    schema: dict = {"paths": {}}
    for (method, path), posture in entries.items():
        schema["paths"].setdefault(path, {})[method] = {
            "x-arkadia-auth-boundary": {
                "classification": posture["classification"],
                "runtime_guard": posture["runtime_guard"],
            },
            "security": [
                {scheme: [] for scheme in requirement} for requirement in posture["security"]
            ],
        }
    return schema


#: The posture a signature-verified ingress carries, used by the controls to
#: build a surface that conforms to the record before perturbing one entry.
HMAC_POSTURE = {
    "classification": "github_webhook_hmac",
    "runtime_guard": "X-Hub-Signature-256",
    "security": (("GitHubWebhookHMAC",),),
}


def _recorded_surface(overrides: dict[tuple[str, str], dict] | None = None) -> dict:
    """A schema built from the record, with per-operation overrides.

    The controls exist to prove the *detector* reports the defect class it claims
    to catch, so they start from a conformant surface and perturb exactly one
    operation. The record's own completeness is judged by the live assertion and
    by :func:`test_every_declared_hmac_ingress_is_recorded`.
    """
    entries = dict(RECORDED_WEBHOOK_OPERATIONS)
    entries.update(overrides or {})
    return _schema_from(entries)


def test_positive_control_accepts_the_recorded_inventory() -> None:
    """The same detector is silent when the surface matches: not trivially noisy."""
    schema = _recorded_surface()
    assert _inventory_drift(_webhook_inventory(schema), RECORDED_WEBHOOK_OPERATIONS) == []


def test_negative_control_reports_an_unrecorded_webhook() -> None:
    schema = _recorded_surface(
        {
            ("post", "/api/webhook/github/extra"): {
                "classification": "anonymous_no_auth_guard",
                "runtime_guard": None,
                "security": (),
            }
        }
    )
    drift = _inventory_drift(_webhook_inventory(schema), RECORDED_WEBHOOK_OPERATIONS)
    assert any("/api/webhook/github/extra" in finding for finding in drift), drift


def test_negative_control_reports_an_hmac_ingress_at_a_non_webhook_path() -> None:
    """Selection by posture, not by spelling: this is what the widening repairs.

    The name-only shape (``webhook_schemes=()``) is silent on the same surface,
    so the control fails against the pre-repair detector rather than agreeing with
    it. Measured class: the Lab ingress sat outside the record for exactly this
    reason until the record was extended.
    """
    schema = _recorded_surface({("post", "/api/lab/pr-review/events"): dict(HMAC_POSTURE)})

    widened = _inventory_drift(_webhook_inventory(schema), RECORDED_WEBHOOK_OPERATIONS)
    assert any("/api/lab/pr-review/events" in finding for finding in widened), widened

    name_only = _inventory_drift(
        _webhook_inventory(schema, webhook_schemes=()), RECORDED_WEBHOOK_OPERATIONS
    )
    assert name_only == [], (
        "the name-only shape is expected to miss this ingress; if it now reports it, "
        f"the widening is not load-bearing: {name_only}"
    )


def test_negative_control_reports_a_posture_change() -> None:
    # The anonymous route gained a guard: a real posture change.
    schema = _recorded_surface({("post", "/api/webhook/github"): dict(HMAC_POSTURE)})
    drift = _inventory_drift(_webhook_inventory(schema), RECORDED_WEBHOOK_OPERATIONS)
    assert any("posture drifted" in finding for finding in drift), drift


def test_negative_control_reports_a_retired_webhook() -> None:
    """A recorded ingress that stops being served is reported, whichever it is."""
    served = dict(RECORDED_WEBHOOK_OPERATIONS)
    retired = next(iter(served))
    served.pop(retired)
    drift = _inventory_drift(
        _webhook_inventory(_schema_from(served)), RECORDED_WEBHOOK_OPERATIONS
    )
    assert any(retired[1] in finding and "no longer served" in finding for finding in drift), drift


def test_negative_control_reports_a_duplicate_function_name() -> None:
    source = "async def github_webhook(request):\n    pass\n\n\nasync def github_webhook(request):\n    pass\n"
    assert _duplicate_function_names(source) == ["github_webhook"]
