"""WEAVER-K0.1 — machine-readable PassSpec (human authorization object).

Model output is never treated as authorization.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from dataclasses import asdict, dataclass, field

from .pathguard import PathEscape, normalize as normalize_path
from typing import Any


class PassSpecError(Exception):
    """Authorization or lineage violation."""


@dataclass
class PassSpec:
    pass_id: str
    objective: str
    base_sha: str
    allowed_paths: list[str] = field(default_factory=list)
    forbidden_paths: list[str] = field(default_factory=list)
    required_tests: list[str] = field(default_factory=list)
    required_builds: list[str] = field(default_factory=list)
    non_goals: list[str] = field(default_factory=list)
    commit_required: bool = True
    push_allowed: bool = False  # fail closed: publishing is granted, never assumed
    # Fail closed on both halves: a spec publishes only when an operation
    # explicitly asks for it *and* the deployment is configured to publish.
    publication_required: bool = False
    human_approval_required: bool = True
    checkpoint_required: bool = True
    provider: str = "gemini"
    pass_type: str = "engineering"  # engineering | recon | blocked | no_change
    #: Reference to an independently recorded, human-originated authorization
    #: (an ``ew_authorizations`` row). This is a *reference*: constructing a
    #: PassSpec never creates authority, and an absent reference means the spec
    #: may be inspected but not executed. Validated at the K15/K3 boundary by
    #: ``weaver.execution_authorization``.
    authorization_ref: str | None = None
    #: The subject the referenced authorization belongs to. Required to resolve
    #: it: authorizations are subject-scoped, so a bare id is not enough.
    subject_ref: str | None = None
    #: Identity continuity (D2). These name *what* will be executed, so the thing
    #: a human authorized and the thing that runs are the same thing:
    #: ``project_ref`` — the project identity (``projects.id``);
    #: ``repository``   — ``owner/name`` of the repository;
    #: ``session_ref``  — the session identity.
    #: Constructing a spec never requires them (a spec stays inspectable); every
    #: execution requires all three, and each must agree with the authorization
    #: and the resolved checkout.
    project_ref: str | None = None
    repository: str | None = None
    session_ref: str | None = None

    def validate_structure(self) -> None:
        if not self.pass_id or not str(self.pass_id).strip():
            raise PassSpecError("pass_id is required")
        if not self.objective or not str(self.objective).strip():
            raise PassSpecError("objective is required")
        if not self.base_sha or len(str(self.base_sha).strip()) < 7:
            raise PassSpecError("base_sha is required")
        if not self.allowed_paths:
            raise PassSpecError("allowed_paths must be non-empty")
        for entry in self.allowed_paths:
            try:
                normalize_path(entry)
            except PathEscape as exc:
                raise PassSpecError(f"allowed path {entry!r} is invalid: {exc}") from None
        if "self_authorize" in (self.pass_id or "").lower():
            raise PassSpecError("self-authorization is forbidden")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PassSpec":
        if not isinstance(data, dict):
            raise PassSpecError("PassSpec must be a dict")
        known = {f.name for f in cls.__dataclass_fields__.values()}  # type: ignore[attr-defined]
        spec = cls(**{k: v for k, v in data.items() if k in known})
        spec.validate_structure()
        return spec


def spec_content_hash(spec: "PassSpec") -> str:
    """Deterministic hash of a PassSpec's execution-relevant content.

    An authorization binds this hash, so a spec edited after authorization no
    longer matches and is refused. ``authorization_ref``/``subject_ref`` are
    deliberately excluded: they identify the authorization rather than describe
    the intended execution, and including them would make the hash
    self-referential.
    """
    blob = json.dumps(
        {
            "pass_id": spec.pass_id,
            "objective": spec.objective,
            "base_sha": spec.base_sha,
            "allowed_paths": list(spec.allowed_paths),
            "forbidden_paths": list(spec.forbidden_paths),
            "required_tests": list(spec.required_tests),
            "publication_required": bool(getattr(spec, "publication_required", False)),
        },
        sort_keys=True,
    )
    return hashlib.sha256(blob.encode()).hexdigest()


def current_head(repo_root: str = ".") -> str:
    r = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=False,
    )
    if r.returncode != 0:
        raise PassSpecError(f"cannot resolve HEAD: {r.stderr.strip()}")
    return r.stdout.strip()


def current_origin_main(repo_root: str = ".") -> str | None:
    r = subprocess.run(
        ["git", "rev-parse", "origin/main"],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=False,
    )
    if r.returncode != 0:
        return None
    return r.stdout.strip()


def verify_lineage(spec: PassSpec, repo_root: str = ".") -> str:
    """Refuse to operate when HEAD does not match PassSpec.base_sha."""
    spec.validate_structure()
    head = current_head(repo_root)
    base = spec.base_sha.strip()
    if head == base or head.startswith(base) or (len(base) >= 7 and base.startswith(head[: len(base)])):
        return head
    raise PassSpecError(f"HEAD mismatch: HEAD={head} base_sha={base}")


def path_in_allowlist(path: str, allowed_paths: list[str]) -> bool:
    try:
        norm = normalize_path(path)
    except PathEscape:
        return False
    for allowed in allowed_paths:
        # The scope is normalised the same way as the path: "weaver/" and "weaver"
        # are the same authority, and a trailing slash must not stop matching.
        try:
            a = normalize_path(allowed)
        except PathEscape:
            continue
        if norm == a or norm.startswith(a + "/"):
            return True
    return False


def assert_paths_authorized(paths: list[str], spec: PassSpec) -> None:
    for p in paths:
        norm = p.replace("\\", "/").lstrip("./")
        for forbidden in spec.forbidden_paths:
            f = forbidden.replace("\\", "/").lstrip("./")
            if f and (norm == f or norm.startswith(f.rstrip("/") + "/") or norm.startswith(f)):
                raise PassSpecError(f"forbidden path: {p}")
        if not path_in_allowlist(p, spec.allowed_paths):
            raise PassSpecError(f"path not in allowed_paths: {p}")
