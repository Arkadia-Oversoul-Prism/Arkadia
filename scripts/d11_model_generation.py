"""D11 — real model generation through the governed path.

The distinction from D9: D9 proved Arkadia can safely *apply* a prepared
proposal. D11 proves it can safely *originate* one — the bytes come from a real
model provider, are frozen by the binder, authorized by a human, and applied
without the model being consulted again.

No push, no publication, no deployment.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
INSTRUCTION = "Refresh the stale session token constant in session.py."
SEED = 'TOKEN = \'stale\'\n\n\ndef refresh():\n    return TOKEN\n'


def _unified_diff(path, before, after, operation):
    import difflib

    if operation == "ADD":
        before = ""
    return "".join(
        difflib.unified_diff(
            before.splitlines(keepends=True), after.splitlines(keepends=True),
            fromfile=f"a/{path}", tofile=f"b/{path}",
        )
    )


def _git(cwd, *args):
    return subprocess.check_output(["git", *args], cwd=cwd, text=True).rstrip("\n")


def _state(repo):
    return {
        "head": _git(repo, "rev-parse", "HEAD"),
        "status": subprocess.check_output(
            ["git", "status", "--porcelain", "-uall"], cwd=repo, text=True
        ).rstrip("\n"),
        "content": (repo / "session.py").read_text(encoding="utf-8"),
    }


def run() -> dict:
    report: dict = {"steps": [], "assertions": {}}

    def step(name, **kw):
        report["steps"].append({"step": name, **kw})

    tmp = Path(tempfile.mkdtemp(prefix="d11-"))
    work = tmp / "checkouts" / "d11-owner" / "d11-repo"
    work.mkdir(parents=True)
    subprocess.run(["git", "init", "-q"], cwd=work, check=True)
    subprocess.run(["git", "config", "user.email", "d11@example.invalid"], cwd=work, check=True)
    subprocess.run(["git", "config", "user.name", "D11"], cwd=work, check=True)
    (work / "session.py").write_text(SEED, encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=work, check=True)
    subprocess.run(["git", "commit", "-qm", "seed"], cwd=work, check=True)

    os.environ["REPO_ROOT"] = str(work)
    os.environ["ARKADIA_CHECKPOINT_ROOT"] = str(tmp / "control-plane" / "checkpoints")
    os.environ.setdefault("SOLSPIRE_PROJECTS_DB", str(tmp / "projects.db"))

    try:
        import solspire.project_manager as project_manager_mod
        import solspire.project_store as project_store_mod

        project_manager_mod._DB_PATH = str(tmp / "projects.db")
        project_store_mod._DB_PATH = str(tmp / "projects.db")

        from solspire.conversation_execution import (
            ConversationExecutionError,
            ProducedWork,
            build_request,
            execute_approved,
            publication_capability,
        )
        from solspire.project_manager import get_project_manager
        from solspire.project_store import link_repository
        from weaver import authorization_service
        from weaver.agent import propose_patch
        from weaver.applier import bind_patch, verify_applied
        from weaver.pass_spec import PassSpec

        # ── 0. credential and provider preconditions ───────────────────────
        key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or ""
        report["assertions"]["credential_present"] = bool(key)
        step("credential", present=bool(key), length=len(key))
        if not key:
            report["result"] = "BLOCKED"
            report["limitation"] = "No model credential. D11 requires a real provider."
            return report

        from weaver.provider import ProviderRequest, invoke_provider

        smoke = invoke_provider(
            ProviderRequest(prompt="Reply with exactly: ARKADIA-D11-OK", provider="gemini")
        )
        report["assertions"]["provider_reachable"] = str(smoke.outcome) == "ProviderOutcome.SUCCESS"
        step("provider smoke", outcome=str(smoke.outcome), text=(smoke.text or "")[:40],
             model=getattr(smoke, "model", None), error=(smoke.error or "")[:120])
        if not report["assertions"]["provider_reachable"]:
            report["result"] = "FAIL"
            return report

        # ── 1. project, with an explicitly attached repository ─────────────
        manager = get_project_manager()
        project = manager.create("D11 model generation", owner_uid="d11-subject")
        link_repository(project.id, "d11-owner", "d11-repo", "main", "primary")

        import weaver.enterprise_orchestration as orchestration

        orchestration._DB_PATH = str(tmp / "orchestration.db")
        store = orchestration.EnterpriseOrchestrationStore()
        authorization_service.checkout_path = (
            lambda owner, repo: str(tmp / "checkouts" / owner / repo)
        )

        record = build_request(
            subject="d11-subject", project_ref=project.id,
            repository="d11-owner/d11-repo", session_ref="d11-session",
            instruction=INSTRUCTION, allowed_paths=["session.py"],
            publication_required=False, store=store,
        )

        before = _state(work)

        # ── 2. the model originates the proposal ───────────────────────────
        spec = PassSpec(
            pass_id="D11-pass", objective=INSTRUCTION, base_sha=before["head"],
            allowed_paths=["session.py"], commit_required=True,
            push_allowed=False, publication_required=False, provider="gemini",
        )
        proposal = propose_patch(INSTRUCTION, spec, repo_root=str(work))
        files = proposal.get("files") or []
        report["assertions"]["model_produced_a_patch"] = bool(files)
        step("model proposal", files=[f["path"] for f in files],
             bytes={f["path"]: len(f.get("after") or "") for f in files})

        after_proposal = _state(work)
        report["assertions"]["proposal_wrote_nothing"] = after_proposal == before
        step("proposal wrote nothing", checkout_unchanged=after_proposal == before)

        # ── 3. freeze the proposal: exact bytes, digest, base ──────────────
        bound = bind_patch(proposal)
        artifact_dir = tmp / "control-plane" / "proposals"
        artifact_dir.mkdir(parents=True, exist_ok=True)
        artifact = artifact_dir / "D11-pass.json"
        artifact.write_text(json.dumps(bound.as_record(), indent=2, sort_keys=True), encoding="utf-8")
        report["assertions"]["proposal_bound"] = bool(bound.digest) and all(
            f.content_hash for f in bound.files
        )
        report["assertions"]["proposal_persisted"] = artifact.exists()
        step("bound", digest=bound.digest, base=bound.base_sha,
             files=[f.path for f in bound.files], artifact=str(artifact))

        # ── 4. human authorization of that artifact ────────────────────────
        approval = authorization_service.approve(
            record["request_id"], decider="d11-subject", store=store,
            artifact=bound, review_source="test_seam",
        )
        report["assertions"]["authorized"] = bool(approval)
        step("authorized", request_id=record["request_id"])

        # ── 5. deterministic application of the bound bytes ────────────────
        proposed_after = {f.path: f.after for f in bound.files}
        before_by_path = {f["path"]: f.get("before", "") for f in (proposal.get("files") or [])}

        # The bound bytes are re-expressed in the patch shape the execution seam
        # documents, so nothing downstream needs to know about binding. The
        # content is identical, which is what the digest assertion below proves.
        patch_payload = {
            "patch_id": bound.patch_id,
            "plan_id": "d11-plan",
            "plan_content_hash": "d11-plan-hash",
            "changeset_id": "d11-changeset",
            "status": "VALID",
            "base_head_sha": bound.base_sha,
            "base_origin_sha": bound.base_sha,
            "files": [
                {
                    "path": f.path,
                    "operation": f.operation,
                    "symbols_or_regions": [],
                    "before": before_by_path.get(f.path, ""),
                    "after": f.after,
                    "patch_text": _unified_diff(
                        f.path, before_by_path.get(f.path, ""), f.after, f.operation
                    ),
                }
                for f in bound.files
            ],
            "tests": {}, "impact": {}, "validation": {},
            "review": {"objective": INSTRUCTION},
            "authorization": {}, "execution": {},
        }

        def producer(spec, repo_root, instruction):
            return ProducedWork(
                patch=patch_payload, head_branch="arkadia/d11", base_branch="main",
                title="D11: model-originated change",
            )

        result = execute_approved(
            subject="d11-subject", request_id=record["request_id"],
            producer=producer, instruction=INSTRUCTION,
            reviewer=authorization_service.ReviewerIdentity.test_seam("d11-subject"),
            repo_root=str(work), store=store,
        )
        after = _state(work)
        step("execution", state=result.get("state"),
             message=(result.get("evidence", {}).get("execution", {}) or {}).get("message"))

        # ── 6. the applied bytes are the model's bytes, exactly ────────────
        report["assertions"]["applied_bytes_are_the_model_bytes"] = (
            after["content"] == proposed_after.get("session.py")
        )
        findings = verify_applied(bound, str(work))
        report["assertions"]["verification_clean"] = findings == []
        step("verification", findings=findings)

        changed = [l[3:].strip() for l in after["status"].splitlines() if l.strip()]
        report["assertions"]["only_the_authorized_path_changed"] = all(
            p == "session.py" for p in changed
        )
        committed = _git(work, "show", "--name-only", "--pretty=format:", "HEAD").split()
        report["assertions"]["commit_contains_only_authorized_artifacts"] = all(
            p == "session.py" for p in committed
        )
        report["assertions"]["change_committed"] = "session.py" in committed
        step("commit", files=committed, head=after["head"])

        # ── 7. no push, no publication ─────────────────────────────────────
        remotes = _git(work, "remote").split()
        report["assertions"]["no_remote_configured"] = remotes == []
        report["assertions"]["publication_capability_off"] = publication_capability() is False
        pub = (result.get("evidence", {}) or {}).get("publication") or {}
        report["assertions"]["publication_not_attempted"] = pub.get("status") in (
            "NOT_ATTEMPTED", "REFUSED", None
        )
        step("no push / no publication", remotes=remotes, publication=pub)

        report["model"] = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
        report["applied_content"] = after["content"]
        report["proposal"] = {
            "digest": bound.digest,
            "paths": [f.path for f in bound.files],
            "bytes": {p: len(t) for p, t in proposed_after.items()},
        }
        report["result"] = "PASS" if all(report["assertions"].values()) else "FAIL"
        return report
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main() -> int:
    report = run()
    print(json.dumps({k: v for k, v in report.items() if k != "steps"}, indent=2)[:4000])
    print("\n--- steps ---")
    for s in report.get("steps", []):
        print(" ", json.dumps(s)[:220])
    print("\nRESULT:", report.get("result"))
    if len(sys.argv) > 1 and sys.argv[1] == "--json":
        Path(sys.argv[2]).write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 0 if report.get("result") == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
