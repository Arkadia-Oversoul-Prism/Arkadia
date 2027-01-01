"""Full-app OpenAPI security reconciliation gate.

This imports the real composed FastAPI app, so router-level dependencies and mounted
operations are inspected rather than a synthetic subset alone.
"""
import json
from pathlib import Path

from api.main import app

#: The adjudicated inventory. This file used to carry its own hand-maintained
#: operation count as well, and the two literals drifted: the fixture moved to
#: 399 while both still read 392, so this gate and the determinism gate were red
#: on `main` from `3f117dff`. The absolute count is pinned once, in
#: `tests/test_openapi_boundary_determinism.py`, which also documents every
#: growth step; here it is only compared against the inventory.
BOUNDARY_FIXTURE = Path(__file__).parent / "fixtures" / "openapi_auth_boundaries.json"


def pinned_boundaries() -> dict:
    return json.loads(BOUNDARY_FIXTURE.read_text(encoding="utf-8"))


def test_all_composed_operations_have_adjudicated_security_boundaries():
    schema = app.openapi()
    methods = {"get", "put", "post", "delete", "options", "head", "patch", "trace"}
    operations = [
        (method.upper(), path, operation)
        for path, path_item in schema.get("paths", {}).items()
        for method, operation in path_item.items()
        if method.lower() in methods
    ]
    missing_security = [
        f"{method} {path}" for method, path, op in operations if "security" not in op
    ]
    missing_boundary = [
        f"{method} {path}" for method, path, op in operations
        if not isinstance(op.get("x-arkadia-auth-boundary"), dict)
    ]
    unreviewed = [
        f"{method} {path}: {op['x-arkadia-auth-boundary']}"
        for method, path, op in operations
        if op.get("x-arkadia-auth-boundary", {}).get("review_required")
        or op.get("x-arkadia-auth-boundary", {}).get("classification") == "unmatched_openapi_operation"
    ]
    invalid_declarations = [
        f"{method} {path}: {op.get('x-arkadia-auth-boundary')} / security={op.get('security')}"
        for method, path, op in operations
        if (
            op.get("x-arkadia-auth-boundary", {}).get("classification")
            in {"firebase_bearer", "firebase_bearer_sovereign", "sovereign_key_header", "github_webhook_hmac"}
            and not op.get("security")
        ) or (
            op.get("x-arkadia-auth-boundary", {}).get("classification")
            == "anonymous_no_auth_guard" and op.get("security") != []
        )
    ]
    assert not missing_security, f"Operations missing explicit security: {missing_security}"
    assert not missing_boundary, f"Operations missing boundary metadata: {missing_boundary}"
    assert not invalid_declarations, (
        "Security requirements disagree with the declared boundary:\n"
        + "\n".join(invalid_declarations)
    )
    assert not unreviewed, (
        f"{len(unreviewed)} operations still require auth-boundary adjudication:\n"
        + "\n".join(unreviewed)
    )
    # Inventory 366 -> 367 is the same reviewable act for Phase 6 D6: the
    # conversation-side entry to governed execution
    # (`POST /solspire/projects/{project_id}/engineering-requests`) persists a
    # preview and mints nothing. It is named here with its adjudicated boundary
    # so the count cannot drift onto an operation nobody reviewed.
    request_op = schema["paths"].get(
        "/solspire/projects/{project_id}/engineering-requests", {}
    ).get("post", {})
    assert request_op, "the D6 engineering-request operation is no longer served"
    assert request_op.get("x-arkadia-auth-boundary", {}).get("classification") == "firebase_bearer"
    assert request_op.get("security") == [{"FirebaseBearer": []}]
    # Inventory 331 -> 332 is a deliberate, reviewable act (AEAS-01 P0.3,
    # issue #590): the Engineering Lab gained a read-only repository
    # observation, `GET /api/lab/engineering/repository`. The count is pinned
    # *and* the operation is named, so the number can only move when the
    # operation it accounts for is actually present and adjudicated.
    repository_op = schema["paths"].get("/api/lab/engineering/repository", {}).get("get", {})
    assert repository_op, "the Lab repository observation is no longer served"
    assert repository_op.get("x-arkadia-auth-boundary", {}).get("classification") == "firebase_bearer"
    assert repository_op.get("security") == [{"FirebaseBearer": []}]
    # Inventory 332 -> 333 is the same reviewable act for ARKANA A2: the SSE
    # resonance stream (`202bc4e1`) was mounted on the composition root in
    # `a1fe177f`. Named here for the same reason as the entry above, so the
    # count cannot drift onto an operation nobody adjudicated.
    stream_op = schema["paths"].get("/api/commune/resonance/stream", {}).get("post", {})
    assert stream_op, "the A2 SSE resonance stream is no longer served"
    assert stream_op.get("x-arkadia-auth-boundary", {}).get("classification") == "optional_firebase_bearer"
    assert stream_op.get("security") == [{"FirebaseBearer": []}, {}]
    # Inventory 333 -> 336 is the same reviewable act for AO-006 (issue #590):
    # the Arkadia One canvas mounted three read-only operations on the
    # composition root in `api/canvas_routes.py`. Each is named here for the
    # same reason as the entries above, so the count cannot drift onto an
    # operation nobody adjudicated.
    canvas_ops = {
        ("get", "/api/canvas"): "firebase_bearer",
        ("get", "/api/canvas/surfaces"): "firebase_bearer",
        ("get", "/api/canvas/sessions/{session_id}"): "firebase_bearer",
    }
    for (method, path), classification in canvas_ops.items():
        op = schema["paths"].get(path, {}).get(method, {})
        assert op, f"the AO-006 canvas operation {method.upper()} {path} is no longer served"
        assert op.get("x-arkadia-auth-boundary", {}).get("classification") == classification, (
            f"{method.upper()} {path} boundary drifted from {classification!r}"
        )
        assert op.get("security") == [{"FirebaseBearer": []}], (
            f"{method.upper()} {path} must require the Firebase bearer"
        )
    # Inventory 336 -> 344 is the same reviewable act for ARKADIA-CHIEF-001
    # Gate 1 (Executive Office identity and governance): `api/executive_routes.py`
    # mounted seven operations on the composition root, plus the broker issuance
    # route. Each is named here with its adjudicated boundary, so the count
    # cannot drift onto an operation nobody reviewed.
    #
    # The machine routes use a distinct scheme from FirebaseBearer: a human
    # token cannot satisfy them and a machine token cannot satisfy the human
    # routes. That separation is the point of the gate, so it is asserted.
    executive_machine_ops = {
        ("get", "/solspire/executive/whoami"),
        ("get", "/solspire/executive/knowledge/curated"),
    }
    for method, path in executive_machine_ops:
        op = schema["paths"].get(path, {}).get(method, {})
        assert op, f"the Executive Office machine operation {method.upper()} {path} is no longer served"
        assert op.get("x-arkadia-auth-boundary", {}).get("classification") == "executive_machine_bearer", (
            f"{method.upper()} {path} boundary drifted from 'executive_machine_bearer'"
        )
        assert op.get("security") == [{"ExecutiveMachineBearer": []}], (
            f"{method.upper()} {path} must require the executive machine bearer"
        )

    executive_founder_ops = {
        ("get", "/solspire/executive/delegations"),
        ("post", "/solspire/executive/delegations"),
        ("post", "/solspire/executive/token"),
        ("post", "/solspire/executive/delegations/{delegation_id}/suspend"),
        ("post", "/solspire/executive/delegations/{delegation_id}/revoke"),
        ("post", "/solspire/executive/delegations/{delegation_id}/reactivate"),
    }
    for method, path in executive_founder_ops:
        op = schema["paths"].get(path, {}).get(method, {})
        assert op, f"the Executive Office Founder operation {method.upper()} {path} is no longer served"
        assert op.get("x-arkadia-auth-boundary", {}).get("classification") == "firebase_bearer", (
            f"{method.upper()} {path} boundary drifted from 'firebase_bearer'"
        )
        assert op.get("security") == [{"FirebaseBearer": []}], (
            f"{method.upper()} {path} must require the Firebase bearer"
        )

    # Inventory 344 -> 353 includes the Chief PR-review routes and this evidence-review endpoint.
    # ARKADIA-CHIEF-PR-REVIEW-001 and the authenticated human evidence-review capability:
    # eight operations on `api/lab_routes.py`. Seven are account-authenticated Lab
    # routes; the eighth is the GitHub App webhook receiver, whose boundary is the
    # HMAC signature over the raw body plus the server-side installation and
    # repository binding — not an account session. Naming both sets here is what
    # stops the count drifting onto an operation nobody adjudicated.
    chief_pr_review_bearer_ops = {
        ("post", "/api/lab/engineering/sessions/{session_id}/evidence/{evidence_id}/review"),
        ("get", "/api/lab/engineering/pr-review/status"),
        ("post", "/api/lab/engineering/pr-review/request"),
        ("get", "/api/lab/engineering/pr-review/jobs"),
        ("get", "/api/lab/engineering/pr-review/jobs/{job_id}"),
        ("post", "/api/lab/engineering/pr-review/jobs/{job_id}/run"),
        ("post", "/api/lab/engineering/pr-review/jobs/{job_id}/grant"),
        ("post", "/api/lab/engineering/pr-review/jobs/{job_id}/publish"),
    }
    for method, path in chief_pr_review_bearer_ops:
        op = schema["paths"].get(path, {}).get(method, {})
        assert op, f"the Chief PR-review operation {method.upper()} {path} is no longer served"
        assert op.get("x-arkadia-auth-boundary", {}).get("classification") == "firebase_bearer", (
            f"{method.upper()} {path} boundary drifted from 'firebase_bearer'"
        )
        assert op.get("security") == [{"FirebaseBearer": []}], (
            f"{method.upper()} {path} must require the Firebase bearer"
        )

    # The webhook receiver must NOT be disclosed as a bearer route: it is exempt
    # from `require_lab_auth` and authenticated by the signature instead. A
    # bearer classification here would advertise a guard the route does not have.
    webhook_op = schema["paths"]["/api/lab/engineering/pr-review/webhook"]["post"]
    assert webhook_op["x-arkadia-auth-boundary"]["classification"] == "github_webhook_hmac"
    assert webhook_op["security"] == [{"GitHubWebhookHMAC": []}]

    # Inventory 353 -> 355: PostgreSQL project lifecycle adds owner-scoped
    # restore and soft-delete operations. Both remain Firebase-authenticated
    # and are named here so the inventory increase cannot hide an unreviewed route.
    project_lifecycle_ops = {
        ("post", "/solspire/projects/{project_id}/restore"),
        ("delete", "/solspire/projects/{project_id}"),
    }
    for method, path in project_lifecycle_ops:
        op = schema["paths"].get(path, {}).get(method, {})
        assert op, f"the SolSpire lifecycle operation {method.upper()} {path} is no longer served"
        assert op.get("x-arkadia-auth-boundary", {}).get("classification") == "firebase_bearer", (
            f"{method.upper()} {path} must retain the Firebase bearer boundary"
        )
        assert op.get("security") == [{"FirebaseBearer": []}], (
            f"{method.upper()} {path} must require the Firebase bearer"
        )

    # Inventory 355 -> 359: conversation lifecycle adds rename, clear, and
    # per-message edit/delete. Every one of them is owner-scoped through
    # `require_project_owner`, so each must keep the Firebase bearer boundary —
    # named here so the inventory increase cannot hide an unreviewed route.
    conversation_lifecycle_ops = {
        ("patch", "/solspire/projects/{project_id}/conversations/{conv_id}"),
        ("post", "/solspire/projects/{project_id}/conversations/{conv_id}/clear"),
        ("patch", "/solspire/projects/{project_id}/conversations/{conv_id}/messages/{message_id}"),
        ("delete", "/solspire/projects/{project_id}/conversations/{conv_id}/messages/{message_id}"),
    }
    for method, path in conversation_lifecycle_ops:
        op = schema["paths"].get(path, {}).get(method, {})
        assert op, f"the conversation lifecycle operation {method.upper()} {path} is no longer served"
        assert op.get("x-arkadia-auth-boundary", {}).get("classification") == "firebase_bearer", (
            f"{method.upper()} {path} must retain the Firebase bearer boundary"
        )
        assert op.get("security") == [{"FirebaseBearer": []}], (
            f"{method.upper()} {path} must require the Firebase bearer"
        )

    # Inventory 361 -> 366: the engineering authorization capability (D3) adds
    # five `firebase_bearer` operations under /api/weaver/approvals — preview,
    # list, detail, approve, decline. Purely additive: no existing operation
    # changed classification (verified by diffing the pinned fixture).
    # Inventory 359 -> 361: project-scoped repository resolution adds a
    # re-verification action and a resolution read. Both are owner-scoped
    # through `require_project_owner` and take the caller's own GitHub
    # connection, so each must keep the Firebase bearer boundary — named here
    # so the inventory increase cannot hide an unreviewed route.
    repository_resolution_ops = {
        ("get", "/solspire/projects/{project_id}/repository-resolution"),
        ("post", "/solspire/projects/{project_id}/repositories/{repo_id}/verify"),
    }
    for method, path in repository_resolution_ops:
        op = schema["paths"].get(path, {}).get(method, {})
        assert op, f"the repository resolution operation {method.upper()} {path} is no longer served"
        assert op.get("x-arkadia-auth-boundary", {}).get("classification") == "firebase_bearer", (
            f"{method.upper()} {path} must retain the Firebase bearer boundary"
        )
        assert op.get("security") == [{"FirebaseBearer": []}], (
            f"{method.upper()} {path} must require the Firebase bearer"
        )

    # Inventory 367 -> 381: the first Arkadia Platform organisation-workspace
    # API slice adds fourteen operations, including invitation revocation. Every route is account-authenticated
    # through require_auth; name each route so the inventory cannot absorb an
    # unreviewed endpoint or silently weaken the Firebase bearer boundary.
    #
    # Inventory 381 -> 386: the product registry slice adds five operations
    # (catalogue, installation list, installation read, install, revoke). Named
    # here for the same reason: registration is not integration, and each still
    # requires the Firebase bearer.
    #
    # Inventory 386 -> 387: `GET /api/platform/v1/me` is identity introspection
    # under the same `require_auth` guard, named alongside its siblings so the
    # step cannot absorb an unreviewed route.
    #
    # Inventory 387 -> 389: the installation suspension lifecycle adds `suspend`
    # and `resume`. Both are account-authenticated and administrator-authorized
    # inside the handler, so they carry the same Firebase bearer boundary.
    platform_workspace_ops = {
        ("get", "/api/platform/v1/me"),
        ("get", "/api/platform/v1/me/workspaces"),
        ("post", "/api/platform/v1/organisation-workspaces"),
        ("get", "/api/platform/v1/organisation-workspaces/{workspace_id}"),
        ("patch", "/api/platform/v1/organisation-workspaces/{workspace_id}"),
        ("get", "/api/platform/v1/organisation-workspaces/{workspace_id}/members"),
        ("get", "/api/platform/v1/organisation-workspaces/{workspace_id}/audit"),
        ("get", "/api/platform/v1/organisation-workspaces/{workspace_id}/audit/verification"),
        ("post", "/api/platform/v1/organisation-workspaces/{workspace_id}/invitations"),
        ("post", "/api/platform/v1/organisation-workspaces/{workspace_id}/invitations/{invitation_id}/revoke"),
        ("post", "/api/platform/v1/invitations/{invitation_id}/accept"),
        ("post", "/api/platform/v1/organisation-workspaces/{workspace_id}/members/{membership_id}/suspend"),
        ("post", "/api/platform/v1/organisation-workspaces/{workspace_id}/members/{membership_id}/revoke"),
        ("post", "/api/platform/v1/organisation-workspaces/{workspace_id}/members/{membership_id}/restore"),
        ("post", "/api/platform/v1/organisation-workspaces/{workspace_id}/ownership-transfer"),
        ("post", "/api/platform/v1/ownership-transfers/{transfer_id}/accept"),
        ("post", "/api/platform/v1/organisation-workspaces/{workspace_id}/restore"),
        ("post", "/api/platform/v1/organisation-workspaces/{workspace_id}/suspend"),
        ("get", "/api/platform/v1/products"),
        ("get", "/api/platform/v1/organisation-workspaces/{workspace_id}/product-installations"),
        ("get", "/api/platform/v1/organisation-workspaces/{workspace_id}/product-installations/{product_id}"),
        ("post", "/api/platform/v1/organisation-workspaces/{workspace_id}/product-installations"),
        ("post", "/api/platform/v1/organisation-workspaces/{workspace_id}/product-installations/{installation_id}/revoke"),
        ("post", "/api/platform/v1/organisation-workspaces/{workspace_id}/product-installations/{installation_id}/suspend"),
        ("post", "/api/platform/v1/organisation-workspaces/{workspace_id}/product-installations/{installation_id}/resume"),
        ("get", "/api/platform/v1/organisations"),
        ("get", "/api/platform/v1/organisations/{organisation_id}"),
        ("patch", "/api/platform/v1/organisations/{organisation_id}"),
    }
    for method, path in platform_workspace_ops:
        op = schema["paths"].get(path, {}).get(method, {})
        assert op, f"the platform workspace operation {method.upper()} {path} is no longer served"
        assert op.get("x-arkadia-auth-boundary", {}).get("classification") == "firebase_bearer", (
            f"{method.upper()} {path} must retain the Firebase bearer boundary"
        )
        assert op.get("security") == [{"FirebaseBearer": []}], (
            f"{method.upper()} {path} must require the Firebase bearer"
        )

    # 399 -> 411 is the universal Task entity and its approval checkpoint
    # (directive D.1 items 12 and 13): twelve `require_auth` operations, all
    # `firebase_bearer`. The literal read 392 while the fixture already carried
    # 399, so this pin was red on `main` before the step; it now states the
    # inventory the fixture holds.
    #
    # 411 -> 423 restores the eight universal-Production operations the fixture
    # already adjudicated while no live route served them, and adjudicates the
    # three Organisation operations the merged queue left unadjudicated. The
    # literal was stale by four (it read 411 while the application served 415).
    #
    # 423 -> 431 mounts the eight universal-Deliverable operations, whose entity,
    # guard and fixture entries PR #908 merged while its router diff was `1+ 0-`
    # and its base still predated the Production routes. The count is no longer
    # restated here: it is the fixture's length, so it cannot drift from the
    # inventory it pins. The literal was red on `main` three times for that
    # reason alone (392 against 399, 411 against 420, 423 against 431).
    assert len(operations) == len(pinned_boundaries()), (
        f"Expected the {len(pinned_boundaries())}-operation inventory the boundary "
        f"fixture pins; got {len(operations)}"
    )
    assert "FirebaseBearer" in schema["components"]["securitySchemes"]
    assert "ExecutiveMachineBearer" in schema["components"]["securitySchemes"]
    assert "SovereignKeyHeader" in schema["components"]["securitySchemes"]
    assert "GitHubWebhookHMAC" in schema["components"]["securitySchemes"]
    assert schema["paths"]["/api/forge"]["post"]["security"] == [{"SovereignKeyHeader": []}]
    assert schema["paths"]["/api/github/webhook"]["post"]["security"] == [{"GitHubWebhookHMAC": []}]
