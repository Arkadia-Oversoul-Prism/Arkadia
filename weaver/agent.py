"""Weaver agent — K0.1: PassSpec required; scoped writes; terminal publication policy.

D7: this module may *propose* an edit; it may not apply one. The model produces
bytes, `weaver.applier` writes them, and nothing else writes at all. `run_authorized`
therefore requires an already-bound patch — there is no model-driven mutation
route left for an operator or a route to reach.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import re

from .applier import (
    ApplyError,
    BoundPatch,
    _changed_paths,
    apply_bound,
    bind_patch,
    validate_before_apply,
    verify_applied,
)
from .fs import read_repo
from .llm import call_llm
from .provider import invoke_provider, ProviderRequest, ProviderOutcome
from .logger import get_logger
from .pass_spec import PassSpec, PassSpecError, assert_paths_authorized
from .prompts import build_prompt
from .session_kernel import (
    SessionResult,
    filter_authorized_writes,
    finalize_session,
    guard_for,
    preflight,
)

LOGGER = get_logger()


def run(task: str, engine_cycle: int | None = None, pass_spec: PassSpec | None = None):
    if pass_spec is None:
        LOGGER.error(
            "weaver.agent.run refused: PassSpec required (WEAVER-K0.1). "
            "Use run_authorized(task, pass_spec=...)."
        )
        return [], None
    result = run_authorized(task, pass_spec, engine_cycle=engine_cycle)
    if not result.ok:
        return result.changed_paths, None
    return result.changed_paths, result.message


def run_authorized(
    task: str,
    pass_spec: PassSpec,
    *,
    engine_cycle: int | None = None,
    provider: str | None = None,
    repo_root: str = ".",
    patch: dict | BoundPatch | None = None,
    scope: dict[str, Any] | None = None,
) -> SessionResult:
    try:
        preflight(pass_spec, repo_root)
    except PassSpecError as e:
        return SessionResult(
            ok=False,
            pass_id=pass_spec.pass_id,
            stage="lineage",
            status="BLOCKED",
            message=str(e),
        )

    guard = guard_for(pass_spec)
    if not guard.allowed():
        return SessionResult(
            ok=False,
            pass_id=pass_spec.pass_id,
            stage="guard",
            status="BLOCKED",
            message="guard refused this PassSpec",
        )

    if patch is None:
        # D7: no patch, no write. Generation happens in `propose_patch`, which
        # touches nothing; execution applies an approved artifact or nothing.
        return SessionResult(
            ok=False,
            pass_id=pass_spec.pass_id,
            stage="apply",
            status="BLOCKED",
            message=(
                "APPLY_UNBOUND: run_authorized applies an approved patch; it does "
                "not generate one. Use propose_patch() to generate, bind_patch() to "
                "freeze it, then apply the bound artifact."
            ),
        )

    preexisting = _changed_paths(repo_root)
    try:
        bound = patch if isinstance(patch, BoundPatch) else bind_patch(patch)
        validate_before_apply(bound, spec=pass_spec, repo_root=repo_root)
        updated_files = apply_bound(bound, repo_root)
    except ApplyError as exc:
        if exc.partial:
            # A distinct state, not a generic block: part of the checkout has
            # changed, nothing was rolled back, and this must not be finalized.
            return SessionResult(
                ok=False,
                pass_id=pass_spec.pass_id,
                stage="apply",
                status="PARTIAL_APPLICATION",
                message=(
                    f"{exc.code}: {exc} | written={exc.written} | the checkout is "
                    "partially modified and was NOT rolled back; recover by "
                    "discarding or restoring these paths before retrying"
                ),
            )
        return SessionResult(
            ok=False,
            pass_id=pass_spec.pass_id,
            stage="apply",
            status="BLOCKED",
            message=f"{exc.code}: {exc}",
        )

    findings = verify_applied(bound, repo_root, preexisting=preexisting)
    if findings:
        return SessionResult(
            ok=False,
            pass_id=pass_spec.pass_id,
            stage="verify",
            status="VERIFY_FAILED",
            message=f"APPLY_VERIFICATION_FAILED: {findings}",
        )

    commit_msg = f"weaver: {pass_spec.pass_id} — {task[:120]}"
    if engine_cycle is not None:
        commit_msg += f" (cycle {engine_cycle})"

    return finalize_session(
        pass_spec,
        updated_files,
        commit_message=commit_msg,
        status_hint="PASS" if updated_files else "NO_CHANGE",
        repo_root=repo_root,
        scope=scope,
    )


def _read_allowed(allowed_paths, repo_root) -> dict[str, str]:
    """The authorized files only, keyed by repo-relative path.

    The model must see exactly what it is permitted to change — not the whole
    checkout — and `propose_patch` keys its lookup by the relative path.
    """
    root = Path(repo_root)
    out: dict[str, str] = {}
    for rel in allowed_paths or []:
        candidate = root / rel
        if candidate.is_file():
            try:
                out[rel] = candidate.read_text(encoding="utf-8")
            except OSError:
                continue
    return out


def propose_patch(
    task: str,
    pass_spec: PassSpec,
    *,
    provider: str | None = None,
    repo_root: str = ".",
) -> dict:
    """Model-assisted proposal. Produces bytes and writes nothing.

    The result is a patch in the shape `bind_patch` accepts, so a proposal can be
    reviewed, bound and authorized before anything is applied.
    """
    # Reuse the applier's resolution so there is one definition of "the base".
    from . import applier as _applier

    base_sha = _applier._head_sha(repo_root)

    files = _read_allowed(pass_spec.allowed_paths, repo_root)
    prompt = build_prompt(task, files)
    model = provider or pass_spec.provider or "gemini"
    pres = invoke_provider(ProviderRequest(prompt=prompt, provider=model))
    if pres.outcome != ProviderOutcome.SUCCESS:
        raise ApplyError("PROPOSAL_FAILED", f"provider failed: {pres.error or pres.outcome}")
    response = pres.text

    pattern = r"--- FILE: (.*?) ---\n(.*?)(?=--- FILE:|\Z)"
    matches = re.findall(pattern, response, re.S)
    proposed, content_map = [], {}
    for path, content in matches:
        p = path.strip()
        proposed.append(p)
        content_map[p] = content.strip()

    accepted, _rejected = filter_authorized_writes(proposed, content_map, pass_spec)
    return {
        "patch_id": f"proposal-{pass_spec.pass_id}",
        "base_head_sha": base_sha,
        "files": [
            {
                "path": p,
                "operation": "MODIFY",
                "before": files.get(p, ""),
                "after": content_map[p],
            }
            for p in accepted
        ],
    }
