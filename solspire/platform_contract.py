"""Transport-level error contract for the versioned platform API.

CONTRACT-02 section 6 fixes one error shape for every failure of
``/api/platform/v1``:

    {"error": {"code": "...", "message": "...", "request_id": "..."}}

A product adapter has to branch on ``error.code`` (CONTRACT-02 section 8 item 7:
never turn *unavailable* or *forbidden* into an empty success). Before this
module the surface emitted FastAPI's default shapes instead - ``detail`` as a
dict for domain errors, a bare string for 401, and a pydantic list for request
validation - so a caller had to parse three different payloads and still had no
machine code for an unauthenticated request and no correlation identifier.

The envelope is applied by ``PlatformContractRoute`` (see
``solspire.platform_workspace_router``), which wraps only that router's route
handlers. Non-platform routes keep FastAPI's default handling byte for byte.
"""
from __future__ import annotations

import logging
import uuid

from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse

logger = logging.getLogger("arkadia.platform.contract")

PLATFORM_PREFIX = "/api/platform/v1"
REQUEST_ID_HEADER = "x-request-id"
REQUEST_ID_MAX_LENGTH = 128

#: The header a caller uses to declare which contract version it was written
#: against. Both product adapters send it; before this module no platform code
#: read it, so a caller's declared version was unobservable and the platform
#: answered every caller in its own version regardless of what was declared.
CONTRACT_VERSION_HEADER = "x-arkadia-contract-version"

#: Request headers this contract reads. A header outside this set is not a
#: platform-contract fact: an adapter must not claim one, and this module must
#: not pretend to honour one. ``solspire.platform_adapter_conformance`` derives
#: its header requirement from this tuple rather than restating it.
CONTRACT_REQUEST_HEADERS: tuple[str, ...] = (REQUEST_ID_HEADER, CONTRACT_VERSION_HEADER)

#: Fallback machine codes when a failure carries no explicit code of its own.
#: Stable by contract: a client may branch on these.
STATUS_CODES: dict[int, str] = {
    400: "REQUEST_INVALID",
    401: "IDENTITY_REQUIRED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    406: "NOT_ACCEPTABLE",
    409: "CONFLICT",
    413: "REQUEST_TOO_LARGE",
    415: "UNSUPPORTED_MEDIA_TYPE",
    422: "VALIDATION_FAILED",
    429: "RATE_LIMITED",
    500: "INTERNAL_ERROR",
    503: "UNAVAILABLE",
}

DEFAULT_MESSAGES: dict[int, str] = {
    401: "Authentication required.",
    403: "You do not have access to this resource.",
    404: "Resource not found.",
    405: "Method not allowed.",
    409: "State conflict.",
    422: "Request validation failed.",
    429: "Rate limit exceeded. Retry under the documented policy.",
    500: "Unexpected platform failure.",
    503: "Platform capability unavailable.",
}


def is_platform_path(path: str | None) -> bool:
    return bool(path) and (path == PLATFORM_PREFIX or path.startswith(PLATFORM_PREFIX + "/"))


def request_id_for(request: Request) -> str:
    """Correlation identifier for this exchange.

    Echoed from ``X-Request-Id`` when the caller supplies one so an adapter can
    correlate its own log line with the platform's; generated otherwise so no
    error response is ever uncorrelatable.
    """
    supplied = (request.headers.get(REQUEST_ID_HEADER) or "").strip()
    if supplied:
        return supplied[:REQUEST_ID_MAX_LENGTH]
    return f"REQ-{uuid.uuid4().hex[:16]}"


def served_contract_version() -> str:
    """The contract version this platform serves.

    Derived from the product registry, which is the single declaration of the
    version the catalogue advertises. The import is deferred because the
    registry's own error vocabulary is built on the workspace authority, which
    imports this module.
    """
    from solspire.platform_product_registry import CONTRACT_VERSION

    return CONTRACT_VERSION


def declared_contract_version(request: Request) -> str | None:
    """The version the caller declared, or ``None`` when it declared none.

    A leading ``v`` is tolerated because ``v1`` and ``1`` name the same
    version; anything else is compared literally, so a caller cannot widen the
    served set by spelling.
    """
    raw = (request.headers.get(CONTRACT_VERSION_HEADER) or "").strip()
    if not raw:
        return None
    return raw[1:] if raw[:1] in ("v", "V") else raw


def contract_version_refusal(request: Request, declared: str, served: str) -> JSONResponse:
    """409 in the documented envelope when a caller speaks an unserved version.

    Same machine code as the registry's install-time refusal, so a client
    branches on one code whether the mismatch is discovered at the transport
    boundary or inside the installation flow.
    """
    request_id = request_id_for(request)
    return JSONResponse(
        status_code=409,
        content=error_body(
            "CONTRACT_VERSION_UNSUPPORTED",
            f"Contract version {declared!r} is not served; this platform serves {served!r}.",
            request_id,
            details=[{"declared": declared, "served": served}],
        ),
        headers={"X-Request-Id": request_id},
    )


def error_body(code: str, message: str, request_id: str, details: list | None = None) -> dict:
    error: dict = {"code": code, "message": message, "request_id": request_id}
    if details is not None:
        error["details"] = details
    return {"error": error}


def _code_for(status_code: int, detail: object) -> tuple[str, str, str | None]:
    """Split a raised ``detail`` into (code, message, explicit request id)."""
    if isinstance(detail, dict):
        code = detail.get("code")
        message = detail.get("message")
        rid = detail.get("request_id")
        return (
            code if isinstance(code, str) and code else STATUS_CODES.get(status_code, "PLATFORM_ERROR"),
            message if isinstance(message, str) and message else DEFAULT_MESSAGES.get(status_code, "Request failed."),
            rid if isinstance(rid, str) and rid else None,
        )
    if isinstance(detail, str) and detail:
        return STATUS_CODES.get(status_code, "PLATFORM_ERROR"), detail, None
    return (
        STATUS_CODES.get(status_code, "PLATFORM_ERROR"),
        DEFAULT_MESSAGES.get(status_code, "Request failed."),
        None,
    )


def http_error_response(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    code, message, explicit_id = _code_for(exc.status_code, exc.detail)
    request_id = explicit_id or request_id_for(request)
    headers = {"X-Request-Id": request_id}
    for name, value in (exc.headers or {}).items():
        headers.setdefault(name, value)
    return JSONResponse(
        status_code=exc.status_code,
        content=error_body(code, message, request_id),
        headers=headers,
    )


def validation_error_response(request: Request, exc: RequestValidationError) -> JSONResponse:
    """422 in the documented envelope.

    Only the field path and the reason are published. Pydantic's ``input`` and
    ``ctx`` are deliberately dropped: they can carry credential-shaped payload
    and CONTRACT-02 section 4.3 forbids reflecting token material.
    """
    details = [
        {
            "field": ".".join(str(part) for part in error.get("loc", ())),
            "message": str(error.get("msg", "invalid value")),
        }
        for error in exc.errors()
    ]
    request_id = request_id_for(request)
    return JSONResponse(
        status_code=422,
        content=error_body(
            STATUS_CODES[422], DEFAULT_MESSAGES[422], request_id, details=details
        ),
        headers={"X-Request-Id": request_id},
    )


def _internal_error_response(request: Request, exc: BaseException) -> JSONResponse:
    """500 in the documented envelope for a failure nothing anticipated.

    Section 6 fixes one shape for *every* failure, and section 8 item 7 requires
    an adapter to branch on ``error.code``: it must never turn *unavailable* into
    an empty success. An unexpected server-side failure is the case where that
    matters most, and it was the one case this module did not cover - an
    unhandled exception left Starlette's ``text/plain`` "Internal Server Error"
    with no machine code and no correlation id, so a caller could not tell the
    platform's failure apart from a proxy's, and had nothing to quote when
    reporting it.

    The exception's own message is logged, never published: it can carry
    credential-shaped or persistence-shaped detail (section 4.3 forbids
    reflecting token material, and an internal message is attacker-influenced in
    the general case). Only the neutral contract code reaches the caller.
    """
    request_id = request_id_for(request)
    logger.exception(
        "platform internal failure", extra={"request_id": request_id, "path": request.url.path}
    )
    return JSONResponse(
        status_code=500,
        content=error_body(STATUS_CODES[500], DEFAULT_MESSAGES[500], request_id),
        headers={"X-Request-Id": request_id},
    )


def rate_limited_response(path: str, retry_after: int, request_id: str) -> JSONResponse:
    """429 for the shared limiter, in the documented envelope on platform paths."""
    return JSONResponse(
        status_code=429,
        content=error_body(
            STATUS_CODES[429],
            DEFAULT_MESSAGES[429],
            request_id,
            details=[{"retry_after": retry_after}],
        ),
        headers={"Retry-After": str(retry_after), "X-Request-Id": request_id},
    )


class PlatformContractRoute(APIRoute):
    """Route class that serialises this router's failures into the contract.

    Applied through ``APIRouter(route_class=...)`` rather than an application
    exception handler so the envelope is scoped to this router's handlers and
    cannot alter the response shape of any other surface. Validation failures,
    raised ``HTTPException``s and unexpected exceptions all pass through here,
    which is what makes the unauthenticated 401, the pydantic 422 and the
    unanticipated 500 obey section 6 as well.

    The last of those is load-bearing for failure isolation: an adapter that
    receives an uncoded ``text/plain`` 500 cannot satisfy section 8 item 7, and
    an operator cannot correlate one product's failure with anything.
    """

    def get_route_handler(self):
        handler = super().get_route_handler()

        async def contract_handler(request: Request):
            # Version negotiation runs before the handler so a caller speaking an
            # unserved contract cannot reach a mutation and be told about the
            # mismatch only afterwards.
            if is_platform_path(request.url.path):
                declared = declared_contract_version(request)
                if declared is not None:
                    served = served_contract_version()
                    if declared != served:
                        return contract_version_refusal(request, declared, served)
            try:
                return await handler(request)
            except RequestValidationError as exc:
                if not is_platform_path(request.url.path):
                    raise
                return validation_error_response(request, exc)
            except StarletteHTTPException as exc:
                if not is_platform_path(request.url.path):
                    raise
                return http_error_response(request, exc)
            except Exception as exc:
                # Deliberately last, so every failure that already carries a
                # documented code keeps it. Only the unclassified remainder is
                # collapsed into INTERNAL_ERROR.
                if not is_platform_path(request.url.path):
                    raise
                return _internal_error_response(request, exc)

        return contract_handler


__all__ = [
    "PLATFORM_PREFIX", "REQUEST_ID_HEADER", "CONTRACT_VERSION_HEADER",
    "CONTRACT_REQUEST_HEADERS", "STATUS_CODES", "DEFAULT_MESSAGES",
    "PlatformContractRoute", "contract_version_refusal", "declared_contract_version",
    "error_body", "http_error_response", "is_platform_path", "rate_limited_response",
    "request_id_for", "served_contract_version", "validation_error_response",
]
