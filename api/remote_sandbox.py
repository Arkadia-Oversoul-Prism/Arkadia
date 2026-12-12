"""A Sandbox-shaped view over one validated worker result.

The worker has already executed the exact operation set in the signed request.
This adapter only exposes the returned READ/LIST observations to the existing
Engineering Lab runtime, so run/evidence persistence stays canonical.
"""
from __future__ import annotations

from typing import Any

from lab.engineering_lab.sandbox import SandboxCommandDenied, SandboxError
from runtime_worker.protocol import ProtocolError, normalize_target


def _observation_key(kind: str, target: str) -> tuple[str, str]:
    try:
        return kind, normalize_target(target, allow_root=kind == "list")
    except ProtocolError:
        return kind, target


class RemoteSandbox:
    def __init__(self, result: dict[str, Any]):
        self.result = result
        worker = result.get("worker") or {}
        self.root = f"remote://{worker.get('id', 'worker')}/{result.get('request_id', 'request')}"
        self._observations = {
            _observation_key(str(item.get("kind")), str(item.get("target"))): item
            for item in result.get("observations") or []
        }

    @property
    def events(self) -> list[dict[str, Any]]:
        return list(self.result.get("observations") or [])

    def provenance(self) -> dict[str, Any]:
        worker = self.result.get("worker") or {}
        return {
            "transport": "worker",
            "worker_id": worker.get("id"),
            "worker_version": worker.get("version"),
            "request_id": self.result.get("request_id"),
            "image": self.result.get("image"),
            "snapshot_digest": self.result.get("snapshot_digest"),
            "materialized_digest": self.result.get("materialized_digest"),
            "base_digest": self.result.get("base_digest"),
            "result_digest": self.result.get("result_digest"),
            "duration_ms": self.result.get("duration_ms"),
            "state": self.result.get("state"),
        }

    def _observation(self, kind: str, target: str) -> dict[str, Any]:
        observed = self._observations.get(_observation_key(kind, target))
        if observed is None:
            raise SandboxError(f"worker did not return a {kind} observation for {target}")
        if not observed.get("ok"):
            raise SandboxError(str(observed.get("error") or f"{kind} refused by worker")[:400])
        return observed

    def read(self, rel: str) -> str:
        return str(self._observation("read", rel).get("content") or "")

    def list(self, rel: str = ".") -> list[dict[str, Any]]:
        return list(self._observation("list", rel).get("entries") or [])

    def run(self, argv: list[str], **_: Any) -> dict[str, Any]:
        raise SandboxCommandDenied("worker v1 permits READ/LIST only")

    def run_test(self, **_: Any) -> dict[str, Any]:
        raise SandboxCommandDenied("worker v1 permits READ/LIST only")

    def git(self, *_: Any, **__: Any) -> dict[str, Any]:
        raise SandboxCommandDenied("GIT_STATUS remains on the canonical API")

    def write(self, *_: Any, **__: Any) -> dict[str, Any]:
        raise SandboxCommandDenied("worker v1 is read-only")

    def propose_edit(self, *_: Any, **__: Any) -> dict[str, Any]:
        raise SandboxCommandDenied("worker v1 does not prepare candidate edits")


__all__ = ["RemoteSandbox"]
