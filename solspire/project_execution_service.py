"""Governed project execution and reviewed canonical patch application."""
from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
from pathlib import Path
from typing import Any

from solspire.project_execution_boundary import BoundaryError, require_reviewed_patch, safe_relative_path

def _canonical_files(project_id: str) -> list[dict[str, Any]]:
    from solspire.project_store import get_file, list_files
    rows = []
    for item in list_files(project_id):
        full = get_file(str(item.get("id") or ""))
        if full and full.get("project_id") == project_id:
            rows.append(full)
    return sorted(rows, key=lambda row: str(row.get("name") or ""))


def canonical_base_digest(project_id: str) -> str:
    """Stable digest over canonical file IDs, names, MIME types and contents."""
    rows = _canonical_files(project_id)
    payload = [
        {"id": r["id"], "name": r["name"], "mime_type": r.get("mime_type", ""),
         "content": r.get("content", "")}
        for r in rows
    ]
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def assert_container_runtime_ready(*, image: str, runtime: str = "docker") -> dict[str, str]:
    """Require a live OCI daemon and the exact configured digest-pinned image."""
    import re
    import subprocess
    if not re.fullmatch(r".+@sha256:[0-9a-fA-F]{64}", image or ""):
        raise BoundaryError("SOLSPIRE_AGENT_IMAGE must be pinned by immutable SHA-256 digest")
    executable = shutil.which(runtime)
    if not executable:
        raise BoundaryError("container runtime unavailable; refusing project execution")
    try:
        info = subprocess.run([executable, "info"], shell=False, capture_output=True,
                              text=True, timeout=5, check=False)
        if info.returncode != 0:
            raise BoundaryError("container runtime daemon is unavailable")
        inspected = subprocess.run([executable, "image", "inspect", image], shell=False,
                                   capture_output=True, text=True, timeout=5, check=False)
        if inspected.returncode != 0:
            raise BoundaryError("configured digest-pinned agent image is not present in the runtime")
        smoke = subprocess.run(
            [executable, "run", "--rm", "--network=none", "--read-only",
             "--cap-drop=ALL", "--security-opt=no-new-privileges:true",
             "--pids-limit", "16", "--memory", "64m", "--cpus", "0.25",
             "--user", "65532:65532", "--entrypoint", "/bin/true", image],
            shell=False, capture_output=True, text=True, timeout=10, check=False,
        )
        if smoke.returncode != 0:
            raise BoundaryError("configured agent image failed the isolated container smoke test")
    except subprocess.TimeoutExpired as exc:
        raise BoundaryError("container runtime probe timed out") from exc
    return {"runtime": executable, "image": image, "state": "READY",
            "smoke_test": "PASSED"}


def create_disposable_workspace(subject_uid: str, project_id: str) -> dict[str, Any]:
    """Create a fresh per-execution copy, never exposing the canonical store path."""
    from solspire.project_canvas import prepare_project_workspace
    temp_base = Path(tempfile.mkdtemp(prefix="arkadia-solspire-run-")).resolve()
    base_before = canonical_base_digest(project_id)
    try:
        snapshot = prepare_project_workspace(subject_uid, project_id, base_root=temp_base)
        root = Path(snapshot["root"]).resolve(strict=True)
        # The container runs as UID 65532. Make only this disposable copy writable
        # to that unprivileged identity; canonical project storage is untouched.
        root.chmod(0o777)
        for child in root.rglob("*"):
            if child.is_symlink():
                raise BoundaryError("symlinks are not allowed in disposable project snapshots")
            if child.is_dir():
                child.chmod(0o777)
            elif child.is_file():
                child.chmod(0o666)
        base_after = canonical_base_digest(project_id)
        if base_before != base_after:
            raise BoundaryError("canonical project changed while the disposable snapshot was being created")
        return {
            **snapshot,
            "cleanup_root": str(temp_base),
            "canonical_base_digest": base_before,
            "disposable": True,
        }
    except Exception:
        import shutil
        shutil.rmtree(temp_base, ignore_errors=True)
        raise


def execute_container_command(*, workspace: str, command: list[str], image: str,
                              runtime: str = "docker", timeout_seconds: int = 60,
                              cwd: str = ".") -> dict[str, Any]:
    """Execute an argv command inside the configured digest-pinned OCI image."""
    from solspire.project_execution_boundary import run_isolated, safe_relative_path
    root = Path(workspace).resolve(strict=True)
    rel = "." if cwd == "." else safe_relative_path(cwd)
    working = root if rel == "." else (root / rel).resolve(strict=True)
    try:
        working.relative_to(root)
    except ValueError as exc:
        raise BoundaryError("working directory escapes disposable workspace") from exc
    if "@sha256:" not in image or len(image.rsplit("@sha256:", 1)[-1]) != 64:
        raise BoundaryError("container image must be pinned by immutable sha256 digest")
    result = run_isolated(image=image, workspace=root, command=command,
                          timeout_seconds=timeout_seconds, runtime=runtime,
                          working_directory=rel)
    return {"ok": result.returncode == 0, "returncode": result.returncode,
            "stdout": result.stdout[:200000], "stderr": result.stderr[:200000],
            "runtime": runtime, "container_image": image, "network": "disabled"}


def candidate_patch_digest(changes: list[dict[str, str]]) -> str:
    """Digest the exact ordered candidate patch the human reviews."""
    payload = [{"path": str(change.get("path") or ""),
                "content": change.get("content", "")} for change in changes]
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def collect_candidate_patch(*, project_id: str, workspace: str,
                           base_digest: str) -> dict[str, Any]:
    """Compare an execution copy with canonical files and return review-only edits."""
    canonical = _canonical_files(project_id)
    by_name = {str(row.get("name") or ""): row for row in canonical}
    root = Path(workspace).resolve(strict=True)
    changes: list[dict[str, str]] = []
    rejected_paths: list[str] = []
    observed_paths: set[str] = set()
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            rejected_paths.append(str(path.relative_to(root)))
            continue
        if not path.is_file():
            continue
        relative = str(path.relative_to(root)).replace("\\", "/")
        if relative.startswith(".git/") or relative == ".git":
            continue
        try:
            name = safe_relative_path(relative)
        except BoundaryError:
            rejected_paths.append(relative)
            continue
        observed_paths.add(name)
        if name not in by_name:
            rejected_paths.append(name)
            continue
        if path.stat().st_size > 2_000_000:
            rejected_paths.append(name)
            continue
        content = path.read_text(encoding="utf-8")
        if content != str(by_name[name].get("content") or ""):
            changes.append({"path": name, "content": content})
    for name in by_name:
        if name not in observed_paths:
            rejected_paths.append(name + " (deleted)")
    digest = candidate_patch_digest(changes)
    return {
        "project_id": project_id,
        "base_digest": base_digest,
        "candidate_patch_digest": digest,
        "changes": changes,
        "changed_paths": [change["path"] for change in changes],
        "rejected_paths": sorted(set(rejected_paths)),
        "requires_human_review": bool(changes),
        "persistence": "NOT_APPLIED",
    }


def collect_agent_candidate_patch(*, project_id: str, base_digest: str,
                                  turns: list[dict[str, Any]],
                                  allowed_paths: list[str] | tuple[str, ...]) -> dict[str, Any]:
    """Extract explicit agent edit proposals from inspectable loop turns, without writing files."""
    canonical = _canonical_files(project_id)
    names = {str(row.get("name") or "") for row in canonical}
    allowed = {safe_relative_path(path) for path in allowed_paths}
    changes: list[dict[str, str]] = []
    rejected: list[dict[str, str]] = []
    seen: set[str] = set()
    for turn in turns or []:
        if turn.get("tool_name") != "filesystem.propose_edit":
            continue
        observation = turn.get("observation") or {}
        proposal = observation.get("proposal") or {}
        raw_path = str(proposal.get("path") or (turn.get("tool_arguments") or {}).get("path") or "")
        try:
            path = safe_relative_path(raw_path)
        except BoundaryError:
            rejected.append({"path": raw_path, "reason": "unsafe_path"})
            continue
        content = proposal.get("content")
        if not observation.get("ok") or not isinstance(content, str):
            rejected.append({"path": path, "reason": "proposal_not_accepted"})
            continue
        if path not in allowed or path not in names:
            rejected.append({"path": path, "reason": "outside_existing_project_allowlist"})
            continue
        if path in seen:
            rejected.append({"path": path, "reason": "duplicate_proposal_requires_reconciliation"})
            changes = [item for item in changes if item["path"] != path]
            continue
        seen.add(path)
        changes.append({"path": path, "content": content})
    return {
        "project_id": project_id,
        "base_digest": base_digest,
        "candidate_patch_digest": candidate_patch_digest(changes),
        "changes": changes,
        "changed_paths": [change["path"] for change in changes],
        "rejected_proposals": rejected,
        "requires_human_review": bool(changes),
        "persistence": "NOT_APPLIED",
    }


def apply_reviewed_project_patch(*, subject_uid: str, project_id: str,
                                 expected_base_digest: str, approved_patch_digest: str,
                                 changes: list[dict[str, str]],
                                 allowed_paths: list[str],
                                 work_ref: str | None = None) -> dict[str, Any]:
    """Apply an explicitly reviewed patch to existing canonical project files.

    The authenticated caller is recorded as approver. Only existing file names
    can be updated in this operation; additions/deletions need a separate
    governed operation. All checks occur before the first canonical write.
    """
    from solspire.project_store import apply_reviewed_file_patch
    from solspire.workspace_manager import get_workspace_manager
    from solspire.workevent_manager import get_workevent_manager

    current = _canonical_files(project_id)
    observed = canonical_base_digest(project_id)
    workspace = get_workspace_manager().get_for_subject(subject_uid)
    if workspace is None:
        raise BoundaryError("canonical workspace missing; refusing patch without WorkEvent evidence binding")
    paths = [str(change.get("path") or "") for change in changes]
    accepted = require_reviewed_patch(
        readiness_acknowledged=bool(approved_patch_digest),
        expected_base_digest=expected_base_digest,
        observed_base_digest=observed, changed_paths=paths,
        allowed_paths=allowed_paths,
    )
    by_name: dict[str, dict[str, Any]] = {}
    for row in current:
        name = str(row.get("name") or "")
        if name in by_name:
            raise BoundaryError("canonical project has duplicate file names; refusing ambiguous patch")
        by_name[name] = row
    normalized: list[tuple[dict[str, Any], str]] = []
    for change, path in zip(changes, accepted):
        if path not in by_name:
            raise BoundaryError(f"patch path is not an existing canonical file: {path}")
        content = change.get("content")
        if not isinstance(content, str):
            raise BoundaryError(f"patch content must be text: {path}")
        normalized.append((by_name[path], content))

    patch_digest = candidate_patch_digest(
        [{"path": path, "content": content} for path, (_, content) in zip(accepted, normalized)]
    )
    if not approved_patch_digest or approved_patch_digest != patch_digest:
        raise BoundaryError("human approval must match the exact candidate patch digest")
    # Recheck immediately before mutation to reject stale reviews.
    if canonical_base_digest(project_id) != expected_base_digest:
        raise BoundaryError("canonical base changed during review; refresh approval")

    apply_reviewed_file_patch(project_id, [
        {"id": row["id"], "name": row["name"], "content": content}
        for row, content in normalized
    ])

    event = get_workevent_manager().create(
        subject_ref=subject_uid, workspace_ref=workspace.id,
        event_type="PROJECT_PATCH_APPLIED", occurred_at=__import__("time").time(),
        work_ref=work_ref or project_id, scope_ref=project_id, actor_ref=subject_uid,
        artifact_refs=[f"project-file:{row['id']}" for row, _ in normalized],
        state_before_ref=expected_base_digest,
        state_after_ref=canonical_base_digest(project_id),
        decision_ref=f"human-approval:{subject_uid}:{patch_digest}",
        witness_ref=f"sha256:{patch_digest}", status="RECORDED",
    )
    return {"ok": True, "project_id": project_id, "patch_digest": patch_digest,
            "approved_by": subject_uid, "changed_paths": accepted,
            "work_event": event.to_dict(),
            "canonical_base_digest": canonical_base_digest(project_id)}


__all__ = ["apply_reviewed_project_patch", "assert_container_runtime_ready", "candidate_patch_digest", "canonical_base_digest",
           "collect_agent_candidate_patch", "collect_candidate_patch", "create_disposable_workspace", "execute_container_command"]
