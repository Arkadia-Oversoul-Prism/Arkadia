"""D7 — deterministic application of an authorized patch.

The invariant this module exists to hold:

    the bytes approved in the persisted authorization record are the bytes
    applied to the checkout.

Everything else in the governed path may be model-assisted. Generation is a
*proposal*: it produces bytes and touches nothing. This module is the only code
that writes, and it writes exactly the bytes it was given — it never asks a model
to regenerate, reinterpret, or "improve" an approved change.

A post-write hash check would be detection: it can discover that the wrong diff
was written, but it cannot prevent the write. So the checks that matter run
*before* the first byte is written:

1. the bound patch is internally consistent (its digest matches its files),
2. the checkout is still at the base the patch was approved against,
3. every path is inside the authorized scope,
4. every file's current content is still exactly what the patch expects.

Only then are the approved bytes written, and the result is re-read and compared.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import os
from dataclasses import dataclass, field
from typing import Any, Iterable

from .pathguard import PathEscape, is_within, normalize as normalize_path, resolve_within


class ApplyError(Exception):
    """A refusal or failure, with enough detail to state what actually happened.

    ``written`` is populated only for a partial application: the files already
    changed before the failure. A partial application is a distinct, recoverable
    state — the checkout is neither untouched nor rolled back, and the caller must
    not present it as either.
    """

    def __init__(self, code: str, message: str, *, written: list[str] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.written = list(written or [])
        self.partial = bool(self.written)


@dataclass(frozen=True)
class BoundFile:
    path: str
    before: str
    after: str
    operation: str = "MODIFY"

    @property
    def content_hash(self) -> str:
        return _sha256(self.after)


@dataclass(frozen=True)
class BoundPatch:
    patch_id: str
    base_sha: str
    files: tuple[BoundFile, ...]
    digest: str
    bound_at: dict[str, Any] = field(default_factory=dict)

    def as_record(self) -> dict[str, Any]:
        """What an approval persists: paths, exact content, hashes, base sha."""
        return {
            "patch_id": self.patch_id,
            "base_sha": self.base_sha,
            "digest": self.digest,
            "files": [
                {
                    "path": f.path,
                    "operation": f.operation,
                    "content_hash": f.content_hash,
                    "after": f.after,
                }
                for f in self.files
            ],
            **self.bound_at,
        }


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _digest_of(files: Iterable[BoundFile]) -> str:
    blob = json.dumps(
        [[f.path, f.content_hash] for f in files], sort_keys=True, separators=(",", ":")
    )
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def bind_patch(patch: dict[str, Any], **bound_at: Any) -> BoundPatch:
    """Freeze a proposed patch into the artifact an approval binds.

    Refuses an unbindable patch rather than binding something ambiguous: a patch
    with no base sha, no files, or a file without exact ``after`` content cannot
    be applied deterministically, so it must not be approvable.
    """
    if not isinstance(patch, dict):
        # Callers hand us either a plain mapping or the proposed-patch object the
        # K15 layer builds. Normalize rather than reject our own pipeline's type.
        if hasattr(patch, "to_dict"):
            patch = patch.to_dict()
        elif dataclasses.is_dataclass(patch):
            patch = dataclasses.asdict(patch)
        else:
            raise ApplyError("APPLY_UNBOUND", f"a patch must be a mapping; got {type(patch).__name__}")
    base_sha = str(patch.get("base_head_sha") or patch.get("base_sha") or "").strip()
    if len(base_sha) != 40:
        raise ApplyError(
            "APPLY_UNBOUND",
            f"a patch must name the 40-character base commit it applies to; got {base_sha!r}",
        )
    raw_files = patch.get("files") or []
    if not raw_files:
        raise ApplyError("APPLY_UNBOUND", "a patch with no files authorizes nothing")

    files: list[BoundFile] = []
    seen: set[str] = set()
    for entry in raw_files:
        path = str((entry or {}).get("path") or "").strip()
        if not path:
            raise ApplyError("APPLY_UNBOUND", "every file entry needs a path")
        # Containment is decided here, not at write time: a path that cannot be
        # contained must not become an artifact a human can approve.
        try:
            path = normalize_path(path)
        except PathEscape as exc:
            raise ApplyError("APPLY_PATH_INVALID", f"'{path}' cannot be bound: {exc}") from None
        if path in seen:
            raise ApplyError(
                "APPLY_UNBOUND",
                f"'{path}' appears twice; a file must have exactly one authorized result",
            )
        seen.add(path)
        after = entry.get("after")
        before = entry.get("before", "")
        if not isinstance(after, str):
            raise ApplyError(
                "APPLY_UNBOUND",
                f"'{path}' has no exact 'after' content; only exact bytes are applicable",
            )
        if not isinstance(before, str):
            raise ApplyError("APPLY_UNBOUND", f"'{path}' has a non-text 'before'")
        files.append(
            BoundFile(
                path=path,
                before=before,
                after=after,
                operation=str(entry.get("operation") or "MODIFY").upper(),
            )
        )

    bound = BoundPatch(
        patch_id=str(patch.get("patch_id") or ""),
        base_sha=base_sha,
        files=tuple(files),
        digest=_digest_of(files),
        bound_at=dict(bound_at),
    )
    # The digest must be derivable from the artifact alone, or a later comparison
    # is checking the artifact against itself.
    if _digest_of(bound.files) != bound.digest:
        raise ApplyError("APPLY_DIGEST_MISMATCH", "the bound digest does not match its files")
    return bound


def _head_sha(repo_root: str) -> str:
    import subprocess

    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=repo_root, text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        raise ApplyError(
            "APPLY_NOT_A_CHECKOUT", f"'{repo_root}' is not a git checkout"
        ) from None


def _read(repo_root: str, path: str) -> str | None:
    try:
        target = resolve_within(repo_root, path)
    except PathEscape as exc:
        raise ApplyError("APPLY_PATH_ESCAPE", f"refusing to read '{path}': {exc}") from None
    try:
        with open(target, encoding="utf-8") as handle:
            return handle.read()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise ApplyError("APPLY_UNREADABLE", f"cannot read '{path}': {exc}") from None


def _in_scope(path: str, allowed: Iterable[str]) -> bool:
    for entry in allowed:
        entry = str(entry)
        if path == entry or path.startswith(entry.rstrip("/") + "/"):
            return True
    return False


def validate_before_apply(
    bound: BoundPatch, *, spec: Any, repo_root: str
) -> None:
    """Every check that can prevent a wrong write, before any write happens."""
    if _digest_of(bound.files) != bound.digest:
        raise ApplyError("APPLY_DIGEST_MISMATCH", "the bound patch was modified after approval")

    head = _head_sha(repo_root)
    if head != bound.base_sha:
        raise ApplyError(
            "APPLY_BASE_SHA_MISMATCH",
            f"the patch was approved against {bound.base_sha}, the checkout is at {head}",
        )

    allowed = list(getattr(spec, "allowed_paths", []) or [])
    for entry in bound.files:
        if not _in_scope(entry.path, allowed):
            raise ApplyError(
                "APPLY_SCOPE_VIOLATION",
                f"'{entry.path}' is outside the authorized scope {allowed}",
            )

    for entry in bound.files:
        current = _read(repo_root, entry.path)
        if entry.operation in {"ADD", "CREATE"}:
            if current is not None:
                raise ApplyError(
                    "APPLY_BEFORE_MISMATCH",
                    f"'{entry.path}' was authorized as a new file but already exists",
                )
            continue
        if current != entry.before:
            raise ApplyError(
                "APPLY_BEFORE_MISMATCH",
                f"'{entry.path}' no longer matches the content the patch was approved against",
            )


def apply_bound(bound: BoundPatch, repo_root: str) -> list[str]:
    """Write the approved bytes, then re-read and compare them.

    A partial failure is reported with the files already written, so the caller
    can say what happened rather than claim nothing did.
    """
    written: list[str] = []
    for entry in bound.files:
        # Containment is enforced again here, at the writer, because this is the
        # operation that actually touches the filesystem.
        try:
            target = resolve_within(repo_root, entry.path)
        except PathEscape as exc:
            raise ApplyError(
                "APPLY_PATH_ESCAPE",
                f"refusing to write '{entry.path}' after {written}: {exc}",
                written=written,
            ) from None
        try:
            os.makedirs(os.path.dirname(target) or ".", exist_ok=True)
            with open(target, "w", encoding="utf-8") as handle:
                handle.write(entry.after)
        except OSError as exc:
            raise ApplyError(
                "APPLY_WRITE_FAILED",
                f"writing '{entry.path}' failed after {written}: {exc}. The checkout is "
                "partially modified and was NOT rolled back.",
                written=written,
            ) from None
        written.append(entry.path)

    for entry in bound.files:
        if _read(repo_root, entry.path) != entry.after:
            raise ApplyError(
                "APPLY_AFTER_MISMATCH",
                f"'{entry.path}' does not contain the approved content after writing",
            )
    return written


def verify_applied(
    bound: BoundPatch,
    repo_root: str,
    *,
    preexisting: Iterable[str] = (),
    allow: Iterable[str] = (),
) -> list[str]:
    """Authoritative post-application verification.

    Covers the three ways an application can be wrong: a file the patch approved
    is **missing**, one is **altered** (its bytes are not the approved bytes), or
    the working tree contains a change nobody approved (**unexpected**). The
    third is what a per-file content check alone cannot see.
    """
    approved = {f.path for f in bound.files}
    findings: list[str] = []

    for entry in bound.files:
        # An artifact that escapes the checkout is not verifiable — say so rather
        # than reading the file the escape points at and calling that a match.
        if not is_within(repo_root, entry.path):
            findings.append(f"outside checkout: {entry.path}")
            continue
        current = _read(repo_root, entry.path)
        if current is None:
            findings.append(f"missing: {entry.path}")
        elif current != entry.after:
            findings.append(f"altered: {entry.path}")

    allowed_prefixes = tuple(allow)
    for path in _changed_paths(repo_root):
        if path in approved or path in set(preexisting):
            continue
        if any(path == p or path.startswith(p) for p in allowed_prefixes):
            continue
        findings.append(f"unexpected: {path}")
    return findings


def _changed_paths(repo_root: str) -> list[str]:
    import subprocess

    try:
        out = subprocess.check_output(
            ["git", "status", "--porcelain", "-uall"], cwd=repo_root, text=True,
            stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.CalledProcessError):
        return []
    paths = []
    for line in out.splitlines():
        if len(line) > 3:
            paths.append(line[3:].strip().strip('"'))
    return paths


__all__ = [
    "ApplyError",
    "BoundFile",
    "BoundPatch",
    "apply_bound",
    "bind_patch",
    "validate_before_apply",
    "verify_applied",
]
