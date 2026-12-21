#!/usr/bin/env python3
"""D9 — offline finish-line demonstration.

Answers one question: can an ordinary engineering instruction become a
human-authorized, deterministically applied and independently verified change
through Arkadia's actual production path?

This drives production components — `solspire.conversation_execution.build_request`,
`weaver.authorization_service.approve`, `solspire.conversation_execution.execute_approved`
(→ `run_transaction` → `run_authorized` → `apply_bound`) and
`solspire.github_publication.create_pull_request` — against a disposable git
repository. No network. No push. No deployment.

Run: python3 scripts/d9_offline_demonstration.py [--json PATH]
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def _git(cwd, *args):
    return subprocess.check_output(["git", *args], cwd=cwd, text=True).strip()


def _state(work):
    return {
        "head": _git(work, "rev-parse", "HEAD"),
        # Do not strip leading whitespace: porcelain status encodes the index
        # state in column 1, so ` M path` and `M  path` differ.
        "status": subprocess.check_output(
            ["git", "status", "--porcelain", "-uall"], cwd=work, text=True
        ).rstrip("\n"),
        "content": (work / "session.py").read_text(encoding="utf-8"),
    }


def _model_credential_present():
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        if os.environ.get(name):
            return True
    return False


def run() -> dict:
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    report: dict = {"steps": [], "assertions": {}}

    def _arkadia_status():
        return subprocess.check_output(
            ["git", "status", "--porcelain"], cwd=REPO_ROOT, text=True
        )

    arkadia_before = _arkadia_status()

    def step(name, **fields):
        report["steps"].append({"step": name, **fields})

    with tempfile.TemporaryDirectory(prefix="d9-") as tmp:
        tmp = Path(tmp)
        # Isolate every store: nothing in the repository or its data/ is touched.
        os.environ["SOLSPIRE_PROJECTS_DB"] = str(tmp / "projects.db")

        import weaver.enterprise_orchestration as orchestration
        import weaver.authorization_service as authorization_service

        orchestration._DB_PATH = str(tmp / "orchestration.db")
        store = orchestration.EnterpriseOrchestrationStore()

        checkouts = tmp / "checkouts"
        authorization_service.checkout_path = lambda owner, repo: str(checkouts / owner / repo)

        # Both modules resolve their DB path at import time, so rebind it rather
        # than relying on the environment alone.
        import solspire.project_manager as project_manager_mod
        import solspire.project_store as project_store_mod

        project_manager_mod._DB_PATH = str(tmp / "projects.db")
        project_store_mod._DB_PATH = str(tmp / "projects.db")

        from solspire.project_manager import get_project_manager
        from solspire.project_store import link_repository

        # ── 1. a disposable checkout, no implicit attachment ────────────────
        work = checkouts / "demo-owner" / "demo-repo"
        origin = tmp / "origin.git"
        subprocess.run(["git", "init", "-q", "--bare", str(origin)], check=True)
        work.mkdir(parents=True)
        for cmd in (["git", "init", "-q"],
                    ["git", "config", "user.email", "demo@example.invalid"],
                    ["git", "config", "user.name", "D9"],
                    ["git", "remote", "add", "origin", str(origin)]):
            subprocess.run(cmd, cwd=work, check=True)
        (work / "session.py").write_text(
            "TOKEN = 'stale'\n\n\ndef refresh():\n    return TOKEN\n", encoding="utf-8"
        )
        subprocess.run(["git", "add", "."], cwd=work, check=True)
        subprocess.run(["git", "commit", "-qm", "init"], cwd=work, check=True)
        head = _git(work, "rev-parse", "HEAD")
        subprocess.run(["git", "update-ref", "refs/remotes/origin/main", head], cwd=work, check=True)
        subprocess.run(["git", "push", "-q", "origin", "HEAD:refs/heads/main"], cwd=work, check=True)

        project = get_project_manager().create("D9 demo project", owner_uid="demo-subject")
        step("project created", project=project.id, repositories_declared=[])

        # FINDING: weaver/git_ops.py:37 resolves its target from the REPO_ROOT
        # environment variable and ignores the repo_root it is passed, so the
        # commit step must be pointed at the checkout explicitly.
        os.environ["REPO_ROOT"] = str(work)
        os.environ["ARKADIA_CHECKPOINT_ROOT"] = str(tmp / "control-plane" / "checkpoints")
        step("commit target pinned", note="weaver/git_ops.commit_and_push reads REPO_ROOT, not repo_root")

        before = _state(work)
        step("checkout state before", **before)

        from solspire.conversation_execution import (
            ConversationExecutionError,
            ProducedWork,
            build_request,
            execute_approved,
            publication_capability,
        )
        from weaver.patch import _unified_diff

        # ── 2. no implicit repository attachment ────────────────────────────
        try:
            build_request(
                subject="demo-subject", project_ref=project.id,
                repository="demo-owner/demo-repo", session_ref="demo-session",
                instruction="refresh the session token",
            allowed_paths=["session.py"],
                publication_required=False, store=store,
            )
            refused = None
        except ConversationExecutionError as exc:
            refused = exc.code
        report["assertions"]["undeclared_repository_refused"] = refused == "APPROVAL_REPOSITORY_NOT_DECLARED"
        step("undeclared repository refused", code=refused)

        link_repository(project.id, "demo-owner", "demo-repo", "main", "primary")
        step("repository explicitly attached", repository="demo-owner/demo-repo")

        # ── 3. instruction → persisted preview, no mutation ─────────────────
        record = build_request(
            subject="demo-subject", project_ref=project.id,
            repository="demo-owner/demo-repo", session_ref="demo-session",
            instruction="refresh the session token",
            allowed_paths=["session.py"],
            publication_required=False, store=store,
        )
        after_request = _state(work)
        report["assertions"]["no_mutation_before_authorization"] = after_request == before
        step("preview persisted, nothing written",
             request_id=record["request_id"], state=record["state"],
             checkout_unchanged=after_request == before)

        # ── 4. (authorization moves below: D12 requires the artifact first) ──

        # ── 5. proposal: model if credentialed, else labelled fixture ──────
        model_available = _model_credential_present()
        proposal_source = "model" if model_available else "deterministic_fixture"
        if not model_available:
            report["limitation"] = (
                "No model credential present. A deterministic fixture produced the "
                "proposal. Model generation was NOT exercised."
            )
        step("proposal source", source=proposal_source, model_exercised=model_available)

        before_text = (work / "session.py").read_text(encoding="utf-8")
        after_text = before_text.replace("TOKEN = 'stale'", "TOKEN = 'refreshed'")

        def producer(spec, repo_root, instruction):
            patch = {
                "patch_id": "d9-patch",
                "plan_id": "d9-plan",
                "plan_content_hash": "d9-plan-hash",
                "changeset_id": "d9-changeset",
                "status": "VALID",
                "base_head_sha": spec["base_sha"],
                "base_origin_sha": spec["base_sha"],
                "files": [{
                    "path": "session.py",
                    "operation": "MODIFY",
                    "symbols_or_regions": [],
                    "before": before_text,
                    "after": after_text,
                    "patch_text": _unified_diff("session.py", before_text, after_text, "MODIFY"),
                }],
                "tests": {}, "impact": {}, "validation": {},
                "review": {"objective": "refresh the session token"},
                "authorization": {}, "execution": {},
            }
            return ProducedWork(
                patch=patch, head_branch="arkadia/d9-demo", base_branch="main",
                title="D9: refresh the session token",
            )

        publisher_calls = []

        def publisher(**kwargs):
            publisher_calls.append(kwargs)
            return {"url": "https://example.invalid/must-not-happen"}

        # ── 6. freeze the artifact, then authorize exactly that artifact ────
        from weaver.applier import bind_patch as _bind_before_approval

        frozen = _bind_before_approval(
            producer({"base_sha": head}, str(work), "").patch
        )
        approval = authorization_service.approve(
            record["request_id"], decider="demo-subject", store=store,
            artifact=frozen, review_source="test_seam",
        )
        step("authorization granted", state=getattr(approval, "state", str(approval)),
             artifact_digest=frozen.digest)

        # ── 7. application through the production chain ─────────────────────
        result = execute_approved(
            subject="demo-subject", request_id=record["request_id"],
            producer=producer, instruction="refresh the session token",
            reviewer=authorization_service.ReviewerIdentity.test_seam("demo-subject"),
            repo_root=str(work),
            store=store, publisher=publisher,
        )
        step("execution", state=result.get("state"), message=result.get("evidence", {}).get("execution", {}).get("message"), publication=result.get("evidence", {}).get("publication"))

        after = _state(work)
        report["assertions"]["exact_approved_bytes_applied"] = after["content"] == after_text
        changed = [line[3:].strip() for line in after["status"].splitlines() if line.strip()]
        report["assertions"]["only_the_approved_path_changed"] = all(
            path == "session.py" or path.startswith("data/weaver/checkpoints/")
            for path in changed
        )
        report["changed_paths_after"] = changed
        committed = _git(work, "show", "--name-only", "--pretty=format:", "HEAD").split()
        report["assertions"]["approved_change_was_committed"] = "session.py" in committed
        report["assertions"]["commit_contains_only_authorized_artifacts"] = all(
            path == "session.py" for path in committed
        )
        report["assertions"]["checkpoint_outside_the_checkout"] = not any(
            path.startswith("data/") for path in committed
        )
        report["commit"] = {"head_after": after["head"], "files": committed}
        step("checkout state after", **after)

        # ── 7. independent verification ─────────────────────────────────────
        from weaver.applier import bind_patch, verify_applied

        bound = bind_patch({
            "patch_id": "d9-patch",
            "base_head_sha": head,
            "files": [{"path": "session.py", "operation": "MODIFY",
                       "before": before_text, "after": after_text}],
        })
        findings = verify_applied(bound, str(work))
        report["assertions"]["verify_applied_clean"] = findings == []
        step("verify_applied", findings=findings)

        # ── 8. publication boundary, no network ─────────────────────────────
        os.environ.pop("ARKADIA_GITHUB_PUBLICATION_ENABLED", None)
        report["assertions"]["capability_off"] = publication_capability() is False

        record2 = build_request(
            subject="demo-subject", project_ref=project.id,
            repository="demo-owner/demo-repo", session_ref="demo-session-2",
            instruction="refresh the session token again",
            allowed_paths=["session.py"],
            publication_required=True, store=store,
        )
        frozen2 = _bind_before_approval(
            producer({"base_sha": _state(work)["head"]}, str(work), "").patch
        )
        authorization_service.approve(
            record2["request_id"], decider="demo-subject", store=store,
            artifact=frozen2, review_source="test_seam",
        )

        state_before_refusal = _state(work)
        try:
            execute_approved(
                subject="demo-subject", request_id=record2["request_id"],
                producer=producer, instruction="refresh the session token again",
                reviewer=authorization_service.ReviewerIdentity.test_seam("demo-subject"),
            repo_root=str(work),
                store=store, publisher=publisher,
            )
            refusal = None
        except ConversationExecutionError as exc:
            refusal = exc.code

        report["assertions"]["publication_refused_capability"] = refusal == "CAPABILITY_REQUIRED"
        report["assertions"]["refusal_before_any_work"] = _state(work) == state_before_refusal
        report["assertions"]["publisher_never_called"] = publisher_calls == []
        step("publication refusal", code=refusal, publisher_calls=len(publisher_calls),
             checkout_unchanged=_state(work) == state_before_refusal)

        # The publication module refuses on its own too, with no credential.
        from solspire.github_publication import PublicationError, create_pull_request

        os.environ.pop("GITHUB_TOKEN", None)
        os.environ.pop("GH_TOKEN", None)
        try:
            create_pull_request(
                owner="demo-owner", repo="demo-repo", head="arkadia/d9-demo",
                base="main", title="D9", body="D9", authorization_ref="demo",
            )
            publication_code = None
        except PublicationError as exc:
            publication_code = exc.code
        report["assertions"]["publication_module_refuses_without_credential"] = (
            publication_code == "PUBLICATION_CREDENTIAL_MISSING"
        )
        step("publication module refusal", code=publication_code)

        report["repository"] = {"work": str(work), "head": head}
        report["instruction"] = "refresh the session token"
        report["project"] = project.id
        report["disposable"] = True

    report["assertions"]["arkadia_tree_untouched"] = _arkadia_status() == arkadia_before
    step("Arkadia tree unchanged", before=arkadia_before.splitlines(),
         after=_arkadia_status().splitlines())
    return report


def main(argv=None) -> int:
    argv = argv or sys.argv[1:]
    report = run()
    failures = [k for k, v in report["assertions"].items() if not v]
    report["result"] = "PASS" if not failures else "FAIL"
    report["failed_assertions"] = failures

    if "--json" in argv:
        path = Path(argv[argv.index("--json") + 1])
        path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    for entry in report["steps"]:
        print(f"  {entry['step']}")
    print()
    for name, ok in report["assertions"].items():
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}")
    print(f"\nRESULT: {report['result']}")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
