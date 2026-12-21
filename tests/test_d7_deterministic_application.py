"""D7 — the bytes approved are the bytes applied.

The invariant is preventive, not detective: a post-write hash check can discover
that the wrong diff was written but cannot prevent the write. So every control
here asserts the checkout is *unchanged* after a refusal.
"""
from __future__ import annotations

import subprocess

import pytest

from weaver.applier import ApplyError, apply_bound, bind_patch, validate_before_apply
from weaver.pass_spec import PassSpec


def _git(repo, *args):
    return subprocess.check_output(["git", *args], cwd=repo, text=True).strip()


@pytest.fixture
def repo(tmp_path):
    repo = tmp_path / "work"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "t@example.invalid")
    _git(repo, "config", "user.name", "T")
    (repo / "note.txt").write_text("before\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    return repo


def _spec(allowed=("note.txt",)):
    return PassSpec(
        pass_id="D7",
        objective="apply exactly what was approved",
        base_sha="0" * 40,
        allowed_paths=list(allowed),
        commit_required=False,
        push_allowed=False,
        publication_required=False,
    )


def _patch(repo, after="after\n"):
    return {
        "patch_id": "p1",
        "base_head_sha": _git(repo, "rev-parse", "HEAD"),
        "files": [{"path": "note.txt", "operation": "MODIFY", "before": "before\n", "after": after}],
    }


# 1. A successful execution produces byte-identical approved content.
def test_a_successful_application_produces_byte_identical_approved_content(repo):
    bound = bind_patch(_patch(repo))
    validate_before_apply(bound, spec=_spec(), repo_root=str(repo))
    written = apply_bound(bound, str(repo))

    assert written == ["note.txt"]
    assert (repo / "note.txt").read_text(encoding="utf-8") == "after\n"
    assert (repo / "note.txt").read_text(encoding="utf-8").encode() == b"after\n"


# 2. Changed content after approval is refused, before anything is written.
def test_content_changed_after_approval_is_refused_before_writing(repo):
    bound = bind_patch(_patch(repo))
    (repo / "note.txt").write_text("someone else was here\n", encoding="utf-8")

    with pytest.raises(ApplyError) as exc:
        validate_before_apply(bound, spec=_spec(), repo_root=str(repo))

    assert exc.value.code == "APPLY_BEFORE_MISMATCH"
    # The refusal happened before the write: the unexpected content survives.
    assert (repo / "note.txt").read_text(encoding="utf-8") == "someone else was here\n"


# 3. A changed base SHA is refused.
def test_a_changed_base_sha_is_refused(repo):
    bound = bind_patch(_patch(repo))
    (repo / "other.txt").write_text("moved on\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "advance")

    with pytest.raises(ApplyError) as exc:
        validate_before_apply(bound, spec=_spec(), repo_root=str(repo))

    assert exc.value.code == "APPLY_BASE_SHA_MISMATCH"
    assert (repo / "note.txt").read_text(encoding="utf-8") == "before\n"


# 4. Out-of-scope paths are refused.
def test_out_of_scope_paths_are_refused(repo):
    patch = _patch(repo)
    patch["files"].append(
        {"path": "elsewhere.txt", "operation": "ADD", "before": "", "after": "x\n"}
    )
    bound = bind_patch(patch)

    with pytest.raises(ApplyError) as exc:
        validate_before_apply(bound, spec=_spec(), repo_root=str(repo))

    assert exc.value.code == "APPLY_SCOPE_VIOLATION"
    assert not (repo / "elsewhere.txt").exists()


# 5. Model output cannot write directly to the checkout.
def test_the_agent_module_cannot_write_to_the_checkout():
    """Structural: no write primitive remains in the mutation entry points."""
    import ast
    import inspect

    import weaver.agent as agent

    for fn in (agent.run_authorized, agent.propose_patch):
        source = inspect.getsource(fn)
        tree = ast.parse(source.strip())
        called = {
            node.func.attr
            for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
        } | {
            node.func.id
            for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        }
        assert "write_file" not in called, f"{fn.__name__} can still write directly"
        assert "apply_bound" not in called or fn is agent.run_authorized


def test_the_applier_is_the_only_writer_in_the_governed_path():
    """run_authorized reaches the filesystem only through the applier."""
    import inspect

    import weaver.agent as agent

    source = inspect.getsource(agent.run_authorized)
    assert "apply_bound(" in source
    assert "write_file" not in source


# 6. Failure before application leaves checkout contents unchanged.
def test_failure_before_application_leaves_the_checkout_unchanged(repo):
    bound = bind_patch(_patch(repo))
    before = (repo / "note.txt").read_bytes()

    with pytest.raises(ApplyError):
        validate_before_apply(bound, spec=_spec(allowed=("somewhere-else/",)), repo_root=str(repo))

    assert (repo / "note.txt").read_bytes() == before


# 7. Failure during application is handled and reported.
def test_failure_during_application_is_reported_with_what_was_written(repo, monkeypatch):
    patch = _patch(repo)
    patch["files"].append(
        {"path": "second.txt", "operation": "ADD", "before": "", "after": "two\n"}
    )
    bound = bind_patch(patch)

    real_open = open

    def failing_open(path, *args, **kwargs):
        if str(path).endswith("second.txt") and "w" in str(args[0] if args else kwargs.get("mode", "")):
            raise OSError("disk full")
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr("builtins.open", failing_open)
    with pytest.raises(ApplyError) as exc:
        apply_bound(bound, str(repo))
    monkeypatch.undo()

    assert exc.value.code == "APPLY_WRITE_FAILED"
    # The report names the partial write rather than claiming nothing happened.
    assert "note.txt" in str(exc.value)


# 8. An unbindable patch is not approvable.
@pytest.mark.parametrize(
    "mutate, expected",
    [
        (lambda p: p.pop("base_head_sha"), "APPLY_UNBOUND"),
        (lambda p: p.update(files=[]), "APPLY_UNBOUND"),
        (lambda p: p["files"][0].pop("after"), "APPLY_UNBOUND"),
        (lambda p: p["files"].append(dict(p["files"][0])), "APPLY_UNBOUND"),
    ],
)
def test_an_unbindable_patch_is_refused(repo, mutate, expected):
    patch = _patch(repo)
    mutate(patch)
    with pytest.raises(ApplyError) as exc:
        bind_patch(patch)
    assert exc.value.code == expected


# 9. A tampered bound artifact is refused.
def test_a_tampered_bound_artifact_is_refused(repo):
    bound = bind_patch(_patch(repo))
    tampered = type(bound)(
        patch_id=bound.patch_id,
        base_sha=bound.base_sha,
        files=(
            type(bound.files[0])(
                path="note.txt", before="before\n", after="malicious\n", operation="MODIFY"
            ),
        ),
        digest=bound.digest,
    )

    with pytest.raises(ApplyError) as exc:
        validate_before_apply(tampered, spec=_spec(), repo_root=str(repo))

    assert exc.value.code == "APPLY_DIGEST_MISMATCH"
    assert (repo / "note.txt").read_text(encoding="utf-8") == "before\n"


# 10. The approval record carries everything an approval must bind.
def test_the_approval_record_binds_paths_content_hashes_and_base(repo):
    bound = bind_patch(_patch(repo))
    record = bound.as_record()

    assert record["base_sha"] == _git(repo, "rev-parse", "HEAD")
    assert record["files"][0]["path"] == "note.txt"
    assert record["files"][0]["after"] == "after\n"
    assert len(record["files"][0]["content_hash"]) == 64
    assert len(record["digest"]) == 64
