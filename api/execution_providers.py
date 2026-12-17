"""Composition root for execution providers.

Configuration is read here, once, and passed into the adapter. The adapter
itself never reads the environment, so a caller cannot inherit ambient settings
it did not choose — and ``lab/`` never imports ``solspire`` or the API layer,
which keeps the layer boundaries intact (both ``lab`` and ``solspire`` are
layer 2, so a cross-directory import would be a new same-layer dependency).

Adding a provider is an injection at this root, not an edit inside the contract.
"""
from __future__ import annotations

import threading
from typing import Any

from lab.engineering_lab.dispatch import GovernedExecutionDispatch
from lab.engineering_lab.execution_provider import ExecutionProvider
from lab.engineering_lab.openhands_provider import provider_from_env
from lab.engineering_lab.runtime import get_runtime

_LOCK = threading.Lock()
_PROVIDER: ExecutionProvider | None = None
_DISPATCH: GovernedExecutionDispatch | None = None


def _provider_locked() -> ExecutionProvider:
    """The configured provider. Caller must already hold ``_LOCK``.

    ``_LOCK`` is a plain (non-reentrant) ``threading.Lock``, so any path that
    holds it must call this helper rather than the public accessor. Doing
    otherwise deadlocks the caller against itself — the same shape already
    recorded for the Gemini key pool.
    """
    global _PROVIDER
    if _PROVIDER is None:
        _PROVIDER = provider_from_env()
    return _PROVIDER


def get_execution_provider() -> ExecutionProvider:
    """The configured provider. An unconfigured adapter is still returned.

    Returning an unconfigured adapter rather than ``None`` is deliberate: its
    ``status()`` can then report *which* settings are missing, and ``dispatch``
    fails closed with a reason instead of a bare attribute error.
    """
    if _PROVIDER is not None:
        return _PROVIDER
    with _LOCK:
        return _provider_locked()


def register_execution_provider(provider: ExecutionProvider) -> None:
    """Bind a provider explicitly. The injection seam for future runtimes."""
    global _PROVIDER, _DISPATCH
    with _LOCK:
        _PROVIDER = provider
        _DISPATCH = None


def get_execution_dispatch() -> GovernedExecutionDispatch:
    global _DISPATCH
    if _DISPATCH is not None:
        return _DISPATCH
    with _LOCK:
        if _DISPATCH is None:
            _DISPATCH = GovernedExecutionDispatch(
                runtime=get_runtime(), provider=_provider_locked()
            )
        return _DISPATCH


def describe_execution_providers() -> dict[str, Any]:
    """Configuration, reachability, readiness and verification — kept separate."""
    return get_execution_dispatch().describe()


def reset_execution_provider() -> None:
    """Forget the bound provider. Test seam only."""
    global _PROVIDER, _DISPATCH
    with _LOCK:
        _PROVIDER = None
        _DISPATCH = None
