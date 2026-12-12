"""API-layer import surface for the isolated runtime worker client.

The implementation lives in ``solspire.runtime_worker_client`` so that the
runtime-core integration-health probe does not import upward into the API layer.
"""
from __future__ import annotations

from solspire.runtime_worker_client import (
    RuntimeClient,
    RuntimeWorkerError,
    get_runtime_client,
    reset_runtime_client,
)

__all__ = [
    "RuntimeClient",
    "RuntimeWorkerError",
    "get_runtime_client",
    "reset_runtime_client",
]
