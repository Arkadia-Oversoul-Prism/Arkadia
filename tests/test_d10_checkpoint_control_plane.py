"""D10 — session bookkeeping lives with Arkadia, not in the project checkout.

The invariant: a project execution changes the project; Arkadia records and
governs that execution separately.
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

from weaver.pass_spec import PassSpec
from weaver.session_kernel import (
    checkpoint_root,
    checkpoint_scope_dir,
    write_checkpoint,
)


@pytest.fixture
def checkout(tmp_path):
    repo = tmp_path / "project-checkout"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "t@example.invalid"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "T"], cwd=repo, check=True)
    (repo / "app.py").write_text("x = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=repo, check=True)
    return repo


def _spec():
    return PassSpec(
        pass_id="D10-pass",
        objective="change the project",
        base_sha="0" * 40,
        allowed_paths=["app.py"],
        commit_required=False,
        push_allowed=False,
        publication_required=False,
    )


def _write(checkout, scope=None):
    return write_checkpoint(
        _spec(),
        status="PASS",
        result_sha=None,
        remote_sha=None,
        changed_paths=["app.py"],
        tests_run=[],
        test_results={},
        publication_status="not_attempted",
        repo_root=str(checkout),
        scope=scope,
    )


def test_the_checkpoint_is_written_outside_the_checkout(checkout):
    path = _write(checkout)
    assert os.path.exists(path)
    assert not str(Path(path).resolve()).startswith(str(checkout.resolve()))
    # And nothing was created inside the checkout at all.
    assert not (checkout / "data").exists()


def test_the_checkout_stays_clean_after_a_checkpoint(checkout):
    _write(checkout)
    status = subprocess.check_output(
        ["git", "status", "--porcelain", "-uall"], cwd=checkout, text=True
    ).strip()
    assert status == ""


def test_checkpoints_are_scoped_by_owner_project_repository_session(checkout):
    scope = {
        "owner": "owner-1",
        "project": "proj-7",
        "repository": "org/repo",
        "session": "sess-42",
    }
    path = _write(checkout, scope=scope)
    for segment in ("owner=owner-1", "project=proj-7", "repository=org-repo", "session=sess-42"):
        assert segment in path


def test_scope_segments_are_filesystem_safe(checkout):
    path = _write(
        checkout,
        scope={"owner": "../escape", "project": "a b/c", "repository": "", "session": "s"},
    )
    root = Path(checkpoint_root()).resolve()
    resolved = Path(path).resolve()
    assert resolved.is_relative_to(root)
    # No component may be a traversal or a bare dot.
    relative = resolved.relative_to(root)
    assert all(part not in ("..", ".") for part in relative.parts)


def test_the_checkpoint_records_its_scope_and_project_root(checkout):
    scope = {"owner": "o", "project": "p", "repository": "r", "session": "s"}
    payload = json.loads(Path(_write(checkout, scope=scope)).read_text(encoding="utf-8"))
    assert payload["scope"] == scope
    assert payload["project_repo_root"] == str(checkout.resolve())
    # Recovery metadata survives.
    assert payload["status"] == "PASS"
    assert payload["changed_files"] == ["app.py"]
    assert payload["hard_stop"] is True


def test_existing_checkpoints_are_not_migrated_or_deleted(tmp_path):
    """History is preserved: pre-existing files stay exactly where they are."""
    legacy_dir = Path(checkpoint_root())
    legacy_dir.mkdir(parents=True, exist_ok=True)
    legacy = legacy_dir / "legacy-pre-d10.json"
    legacy.write_text('{"note": "pre-existing"}', encoding="utf-8")

    _write(tmp_path)

    assert legacy.exists(), "a pre-existing checkpoint was removed or migrated"
    assert legacy.read_text(encoding="utf-8") == '{"note": "pre-existing"}'


def test_scoped_checkpoints_do_not_collide_across_sessions(checkout):
    first = _write(checkout, scope={"owner": "o", "project": "p", "session": "one"})
    second = _write(checkout, scope={"owner": "o", "project": "p", "session": "two"})
    assert Path(first).parent != Path(second).parent
    assert os.path.exists(first) and os.path.exists(second)


def test_the_session_artifact_exception_is_gone():
    """D10 removes the exception now that persistence is external."""
    import weaver.applier as applier

    assert not hasattr(applier, "SESSION_ARTIFACTS")
    import inspect

    assert "SESSION_ARTIFACTS" not in inspect.signature(applier.verify_applied).parameters[
        "allow"
    ].default.__class__.__name__


def test_verification_now_treats_a_checkpoint_in_the_checkout_as_unexpected(checkout):
    """If bookkeeping reappeared in the checkout, verification must object."""
    from weaver.applier import apply_bound, bind_patch, verify_applied

    bound = bind_patch(
        {
            "patch_id": "p",
            "base_head_sha": subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=checkout, text=True
            ).strip(),
            "files": [{"path": "app.py", "operation": "MODIFY", "before": "x = 1\n", "after": "x = 2\n"}],
        }
    )
    apply_bound(bound, str(checkout))
    (checkout / "data" / "weaver" / "checkpoints").mkdir(parents=True)
    (checkout / "data" / "weaver" / "checkpoints" / "stray.json").write_text("{}", encoding="utf-8")

    findings = verify_applied(bound, str(checkout))
    assert any("unexpected" in f and "data/" in f for f in findings), findings


def test_scope_dir_without_scope_is_the_root():
    assert checkpoint_scope_dir(None) == checkpoint_root()
