"""Hard-bounded execution for worker snapshot inspection.

A Python thread cannot be stopped while it is blocked in a filesystem call, so
the deadline is enforced by a disposable child process. The parent kills the
child on expiry and returns only blocked observations; no partial content is
exposed after the deadline.
"""
from __future__ import annotations

import multiprocessing
import os
import shutil
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from .protocol import snapshot_digest
from .snapshot import SnapshotError


@dataclass(frozen=True)
class ExecutionOutcome:
    observations: list[dict[str, Any]]
    materialized_digest: str | None
    timed_out: bool = False
    error: str | None = None


def _blocked(operations: list[dict[str, str]], reason: str) -> list[dict[str, Any]]:
    return [
        {
            "kind": operation["kind"],
            "target": operation["target"],
            "ok": False,
            "error": reason[:400],
        }
        for operation in operations
    ]


def _child(
    connection,
    workspace_factory: Callable[..., Any],
    files: list[dict[str, str]],
    operations: list[dict[str, str]],
    work_root: str,
    deadline: float,
) -> None:
    workspace = None
    try:
        workspace = workspace_factory(files, work_root=work_root)
        materialized = workspace.materialized_digest(files)
        if materialized != snapshot_digest(files):
            raise RuntimeError("materialized snapshot digest does not match the signed request")
        observations = workspace.observe(operations, deadline=deadline)
        connection.send(
            {
                "ok": True,
                "observations": observations,
                "materialized_digest": materialized,
            }
        )
    except BaseException as exc:
        if isinstance(exc, SnapshotError):
            error = f"{type(exc).__name__}: {str(exc)[:400]}"
        else:
            error = f"{type(exc).__name__}: worker operation failed"
        connection.send({"ok": False, "error": error})
    finally:
        if workspace is not None:
            try:
                workspace.cleanup()
            except Exception:
                pass
        connection.close()


def _context(workspace_factory: Callable[..., Any]):
    # The real worker factory is picklable, so use spawn and avoid forking a
    # multi-threaded HTTP server. Test doubles remain fork-only for local
    # classes that cannot be imported by a spawned child.
    from .snapshot import SnapshotWorkspace

    if getattr(workspace_factory, "__self__", None) is SnapshotWorkspace:
        try:
            return multiprocessing.get_context("spawn")
        except ValueError:
            pass
    try:
        return multiprocessing.get_context("fork")
    except ValueError:
        return multiprocessing.get_context()


def run_bounded(
    *,
    workspace_factory: Callable[..., Any],
    files: list[dict[str, str]],
    operations: list[dict[str, str]],
    work_root: str | None,
    timeout_seconds: float,
    deadline: float,
) -> ExecutionOutcome:
    request_root = Path(tempfile.mkdtemp(prefix="arkadia-worker-request-", dir=work_root))
    os.chmod(request_root, 0o700)
    context = _context(workspace_factory)
    parent, child = context.Pipe(duplex=False)
    process = context.Process(
        target=_child,
        args=(child, workspace_factory, files, operations, str(request_root), deadline),
        daemon=True,
    )
    process.start()
    child.close()
    try:
        remaining = max(0.0, deadline - time.monotonic())
        # Do not join before reading: a large result can fill the pipe buffer and
        # block the child until the parent consumes it.
        if not parent.poll(remaining):
            if process.is_alive():
                process.terminate()
                process.join(1.0)
                if process.is_alive():
                    process.kill()
                    process.join(1.0)
                return ExecutionOutcome(
                    observations=_blocked(operations, "execution deadline exceeded"),
                    materialized_digest=None,
                    timed_out=True,
                    error="execution deadline exceeded",
                )
            return ExecutionOutcome(
                observations=_blocked(operations, "worker execution produced no result"),
                materialized_digest=None,
                error="worker execution produced no result",
            )
        try:
            payload = parent.recv()
        except EOFError:
            return ExecutionOutcome(
                observations=_blocked(operations, "worker execution produced no result"),
                materialized_digest=None,
                error="worker execution produced no result",
            )
        process.join(1.0)
        if process.is_alive():
            process.terminate()
            process.join(1.0)
            if process.is_alive():
                process.kill()
                process.join(1.0)
        if not isinstance(payload, dict) or not payload.get("ok"):
            error = str(payload.get("error") if isinstance(payload, dict) else "worker execution failed")
            return ExecutionOutcome(
                observations=_blocked(operations, error or "worker execution failed"),
                materialized_digest=None,
                error=error or "worker execution failed",
            )
        return ExecutionOutcome(
            observations=list(payload.get("observations") or []),
            materialized_digest=payload.get("materialized_digest"),
        )
    finally:
        parent.close()
        if process.is_alive():
            process.terminate()
            process.join(1.0)
        shutil.rmtree(request_root, ignore_errors=True)


__all__ = ["ExecutionOutcome", "run_bounded"]
