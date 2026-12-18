"""HTTP execution adapter for ``arkadia.execution-provider.openhands/1``.

The wire contract this adapter speaks is *declared here* because no OpenHands
API contract existed in this repository to bind to. That is a deliberate,
recorded decision (see the evidence document): the alternative was to invent a
client against an API we had never called and report it as compatible.

Wire contract
-------------
``GET  {base}/v1/health``                  -> ``{"ready": bool, ...}``
``POST {base}/v1/executions``              -> ``{"execution_ref": str, "state": str}``
``GET  {base}/v1/executions/{ref}``        -> ``{"execution_ref": str, "state": str, "detail": str}``
``POST {base}/v1/executions/{ref}/cancel`` -> ``{"execution_ref": str, "state": str}``
``GET  {base}/v1/executions/{ref}/result`` -> outcome payload (see ``ExecutionOutcome``)

``POST /v1/executions`` carries ``Idempotency-Key``; replaying a key returns the
same ``execution_ref`` rather than starting a second execution.

What this adapter will not claim
--------------------------------
``status().verified`` is **always false**. A health probe and a completed
execution against a fake runtime are not evidence of compatibility with a real
OpenHands runtime, and only an observed live execution could make it true. The
adapter therefore reports three facts it can measure (configured, reachable,
ready) and refuses to manufacture the fourth.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from .execution_provider import (
    ALL_CAPABILITIES,
    CONTRACT_ID,
    ExecutionCapabilities,
    ExecutionHandle,
    ExecutionOutcome,
    ExecutionProvider,
    ExecutionRequest,
    ExecutionStatus,
    ProviderStatus,
    ProviderUnavailable,
    sanitize_outcome,
)

PROVIDER_CONTRACT = "arkadia.execution-provider.openhands/1"

#: Environment contract. Read by the composition root, never by this class —
#: the adapter receives its configuration so a caller cannot accidentally
#: inherit ambient settings it did not choose.
ENV_BASE_URL = "OPENHANDS_EXECUTION_BASE_URL"
ENV_TOKEN = "OPENHANDS_EXECUTION_TOKEN"
ENV_TIMEOUT = "OPENHANDS_EXECUTION_TIMEOUT"
ENV_CAPABILITIES = "OPENHANDS_EXECUTION_CAPABILITIES"

_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1", "localhost", "[::1]"})

#: Health probes are frequent and must never hang a request path.
_PROBE_TIMEOUT_SECONDS = 2.0


class OpenHandsExecutionProvider(ExecutionProvider):
    """A runtime reached over HTTPS. Reports what it observes; decides nothing."""

    provider_id = "openhands_compatible"
    contract = PROVIDER_CONTRACT

    def __init__(
        self,
        *,
        base_url: str | None = None,
        token: str | None = None,
        timeout: float = 30.0,
        operations: frozenset[str] | None = None,
    ) -> None:
        self._base_url = (base_url or "").strip().rstrip("/")
        self._token = (token or "").strip()
        self._timeout = float(timeout)
        self._operations = frozenset(operations) if operations is not None else frozenset(ALL_CAPABILITIES)

    # -- configuration -------------------------------------------------------

    def configuration_problems(self) -> list[str]:
        """Everything missing before a dispatch could be attempted. Fail closed."""
        problems: list[str] = []
        if not self._base_url:
            problems.append(f"{ENV_BASE_URL} is not configured")
        else:
            parsed = urllib.parse.urlparse(self._base_url)
            if parsed.scheme not in {"http", "https"} or not parsed.hostname:
                problems.append(f"{ENV_BASE_URL} is not an absolute http(s) URL")
            elif parsed.scheme == "http" and parsed.hostname not in _LOOPBACK_HOSTS:
                # A bearer token over cleartext to a remote host is a credential
                # disclosure, not a configuration preference.
                problems.append(
                    f"{ENV_BASE_URL} must use https for a non-loopback host "
                    "(a bearer token over cleartext discloses the credential)"
                )
        if not self._token:
            problems.append(f"{ENV_TOKEN} is not configured")
        unknown = sorted(self._operations - set(ALL_CAPABILITIES))
        if unknown:
            problems.append(f"unknown declared capabilities: {', '.join(unknown)}")
        return problems

    def is_configured(self) -> bool:
        return not self.configuration_problems()

    def capabilities(self) -> ExecutionCapabilities:
        return ExecutionCapabilities(operations=self._operations)

    # -- status --------------------------------------------------------------

    def status(self) -> ProviderStatus:
        """Report configuration, reachability and readiness — never verification."""
        problems = self.configuration_problems()
        if problems:
            return ProviderStatus(
                provider=self.provider_id,
                contract=self.contract,
                configured=False,
                reachable=None,
                ready=None,
                verified=False,
                detail="not configured; no dispatch is possible",
                problems=tuple(problems),
            )
        reachable, ready, detail = self._probe()
        return ProviderStatus(
            provider=self.provider_id,
            contract=self.contract,
            configured=True,
            reachable=reachable,
            ready=ready,
            # Deliberately false: reachability and readiness are not execution
            # verification, and this adapter has observed no execution.
            verified=False,
            detail=detail + "; execution verification requires an observed live run",
            problems=(),
        )

    def _probe(self) -> tuple[bool, bool | None, str]:
        try:
            payload = self._request("GET", "/v1/health", timeout=_PROBE_TIMEOUT_SECONDS)
        except ProviderUnavailable as exc:
            # An HTTP error means the host answered — it is reachable but not
            # ready. Only a transport failure is unreachability. Reporting a 503
            # as "unreachable" would misdirect an operator to the network.
            if exc.failure_kind in ("provider_error", "provider_auth_rejected"):
                return True, False, "health endpoint answered with an error status"
            return False, None, f"health probe failed: {exc}"
        ready = payload.get("ready")
        return True, (bool(ready) if isinstance(ready, bool) else None), "health endpoint responded"

    # -- execution -----------------------------------------------------------

    def dispatch(self, request: ExecutionRequest) -> ExecutionHandle:
        if not self.is_configured():
            raise ProviderUnavailable(
                "execution provider is not configured: "
                + "; ".join(self.configuration_problems()),
                failure_kind="provider_misconfigured",
            )
        if not request.idempotency_key:
            raise ProviderUnavailable(
                "dispatch requires an idempotency key before it is recorded", failure_kind="missing_idempotency"
            )
        payload = self._request(
            "POST",
            "/v1/executions",
            body=request.to_dict(),
            idempotency_key=request.idempotency_key,
        )
        execution_ref = str(payload.get("execution_ref") or "").strip()
        if not execution_ref:
            raise ProviderUnavailable(
                "provider returned no execution_ref", failure_kind="provider_response_invalid"
            )
        return ExecutionHandle(
            provider=self.provider_id,
            execution_ref=execution_ref,
            state=str(payload.get("state") or "PENDING"),
            idempotency_key=request.idempotency_key,
            detail=str(payload.get("detail") or ""),
        )

    def poll(self, handle: ExecutionHandle) -> ExecutionStatus:
        payload = self._request("GET", f"/v1/executions/{_quote(handle.execution_ref)}")
        return ExecutionStatus(
            execution_ref=handle.execution_ref,
            state=str(payload.get("state") or "UNKNOWN"),
            detail=str(payload.get("detail") or ""),
        )

    def cancel(self, handle: ExecutionHandle) -> ExecutionStatus:
        payload = self._request(
            "POST", f"/v1/executions/{_quote(handle.execution_ref)}/cancel"
        )
        return ExecutionStatus(
            execution_ref=handle.execution_ref,
            state=str(payload.get("state") or "UNKNOWN"),
            detail=str(payload.get("detail") or ""),
        )

    def collect(self, handle: ExecutionHandle) -> ExecutionOutcome:
        payload = self._request("GET", f"/v1/executions/{_quote(handle.execution_ref)}/result")
        cleaned, removed = sanitize_outcome(payload)
        return ExecutionOutcome(
            execution_ref=handle.execution_ref,
            state=str(cleaned.get("state") or "UNKNOWN"),
            exit_code=_optional_int(cleaned.get("exit_code")),
            stdout=str(cleaned.get("stdout") or ""),
            stderr=str(cleaned.get("stderr") or ""),
            diff=str(cleaned.get("diff") or ""),
            changed_files=tuple(str(p) for p in (cleaned.get("changed_files") or ())),
            test_results=dict(cleaned.get("test_results") or {}),
            artifacts=tuple(
                dict(a) for a in (cleaned.get("artifacts") or ()) if isinstance(a, dict)
            ),
            failure_kind=str(cleaned.get("failure_kind") or ""),
            duration_seconds=_optional_float(cleaned.get("duration_seconds")),
            provider_asserted_forbidden_fields=removed,
        )

    # -- transport -----------------------------------------------------------

    def _request(
        self,
        method: str,
        path: str,
        *,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        timeout: float | None = None,
    ) -> dict[str, Any]:
        url = self._base_url + path
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Accept": "application/json", "Authorization": f"Bearer {self._token}"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        request = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=timeout or self._timeout) as response:
                raw = response.read()
        except urllib.error.HTTPError as exc:
            # The credential is never included in the message; the status code
            # and the provider's own detail are enough to act on.
            detail = _error_detail(exc)
            failure_kind = "provider_auth_rejected" if exc.code in (401, 403) else "provider_error"
            raise ProviderUnavailable(
                f"{method} {path} failed with HTTP {exc.code}: {detail}",
                failure_kind=failure_kind,
            ) from exc
        except urllib.error.URLError as exc:
            raise ProviderUnavailable(
                f"{method} {path} unreachable: {exc.reason}",
                failure_kind="provider_unreachable",
            ) from exc
        except Exception as exc:  # noqa: BLE001 - transport failure is unavailability
            raise ProviderUnavailable(
                f"{method} {path} failed: {type(exc).__name__}",
                failure_kind="provider_unreachable",
            ) from exc
        if not raw:
            return {}
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ProviderUnavailable(
                f"{method} {path} returned a non-JSON body",
                failure_kind="provider_response_invalid",
            ) from exc
        if not isinstance(payload, dict):
            raise ProviderUnavailable(
                f"{method} {path} returned {type(payload).__name__}, expected an object",
                failure_kind="provider_response_invalid",
            )
        return payload


def _quote(value: str) -> str:
    return urllib.parse.quote(value, safe="")


def _error_detail(exc: urllib.error.HTTPError) -> str:
    try:
        raw = exc.read()
    except Exception:  # noqa: BLE001
        return "(no detail)"
    try:
        payload = json.loads(raw.decode("utf-8"))
    except Exception:  # noqa: BLE001
        return raw.decode("utf-8", "replace")[:200] or "(no detail)"
    if isinstance(payload, dict):
        return str(payload.get("detail") or payload.get("error") or payload)[:200]
    return str(payload)[:200]


def _optional_int(value: Any) -> int | None:
    try:
        return None if value is None else int(value)
    except (TypeError, ValueError):
        return None


def _optional_float(value: Any) -> float | None:
    try:
        return None if value is None else float(value)
    except (TypeError, ValueError):
        return None


def provider_from_env(env: dict[str, str] | None = None) -> OpenHandsExecutionProvider:
    """Build the adapter from configuration. Used only by the composition root."""
    source = os.environ if env is None else env
    raw_capabilities = (source.get(ENV_CAPABILITIES) or "").strip()
    operations = (
        frozenset(part.strip() for part in raw_capabilities.split(",") if part.strip())
        if raw_capabilities
        else frozenset(ALL_CAPABILITIES)
    )
    try:
        timeout = float(source.get(ENV_TIMEOUT) or 30.0)
    except ValueError:
        timeout = 30.0
    return OpenHandsExecutionProvider(
        base_url=source.get(ENV_BASE_URL),
        token=source.get(ENV_TOKEN),
        timeout=timeout,
        operations=operations,
    )
