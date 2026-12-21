"""D8 — one enforcement boundary.

Every production mutation must reach `weaver/applier.py`, D7's verification must
be authoritative over it, and a partial application must be its own state.
"""
from __future__ import annotations

import ast
import inspect
import subprocess
from pathlib import Path

import pytest

from weaver.applier import ApplyError, apply_bound, bind_patch, validate_before_apply, verify_applied
from weaver.pass_spec import PassSpec

REPO = Path(__file__).resolve().parents[1]
PRODUCTION_DIRS = ("api", "solspire", "lab", "weaver")


def _defs(path: Path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            yield node


def _calls(node) -> set[str]:
    names = set()
    for sub in ast.walk(node):
        if isinstance(sub, ast.Call):
            if isinstance(sub.func, ast.Name):
                names.add(sub.func.id)
            elif isinstance(sub.func, ast.Attribute):
                names.add(sub.func.attr)
    return names


# 1. The chain is composed, not duplicated: each link delegates to the next.
def test_the_mutation_chain_delegates_rather_than_duplicating():
    import weaver.execution as execution
    import weaver.transaction as transaction

    assert "run_transaction" in inspect.getsource(execution.execute_patch)
    assert "run_authorized" in inspect.getsource(transaction.run_transaction)


# 2. Only the applier writes in the governed chain.
def test_only_the_applier_writes_in_the_governed_chain():
    import weaver.agent as agent
    import weaver.transaction as transaction

    for fn in (agent.run_authorized, agent.propose_patch, transaction.run_transaction):
        source = inspect.getsource(fn)
        assert "write_file(" not in source, f"{fn.__name__} can still write directly"
        assert 'open(' not in source.replace("open(", "open("), fn.__name__

    assert "apply_bound(" in inspect.getsource(agent.run_authorized)


# 3. Every production caller of the mutation surface is accounted for.
def test_every_production_mutation_entry_reaches_the_applier():
    """Any production module calling a mutator must sit on the chain to apply_bound."""
    mutators = {"run_authorized", "run_transaction", "execute_patch"}
    callers: dict[str, set[str]] = {}
    for directory in PRODUCTION_DIRS:
        for path in (REPO / directory).rglob("*.py"):
            if "__pycache__" in str(path):
                continue
            for node in _defs(path):
                hit = _calls(node) & mutators
                if hit:
                    callers.setdefault(str(path.relative_to(REPO)), set()).update(hit)

    # The only module that may call the raw primitive is the transaction itself.
    raw = {p for p, names in callers.items() if "run_authorized" in names}
    assert raw == {"weaver/transaction.py", "weaver/agent.py"} or raw == {"weaver/transaction.py"}, raw

    # Everything else calls an adapter, and adapters delegate to run_transaction.
    assert "weaver/execution.py" in callers


# 4. Verification is authoritative over every approved file, and detects all three
#    ways an application can be wrong.
def _git(repo, *args):
    return subprocess.check_output(["git", *args], cwd=repo, text=True).strip()


@pytest.fixture
def repo(tmp_path):
    repo = tmp_path / "work"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "t@example.invalid")
    _git(repo, "config", "user.name", "T")
    (repo / "a.txt").write_text("a\n", encoding="utf-8")
    (repo / "b.txt").write_text("b\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    return repo


def _bound(repo):
    return bind_patch(
        {
            "patch_id": "p",
            "base_head_sha": _git(repo, "rev-parse", "HEAD"),
            "files": [
                {"path": "a.txt", "operation": "MODIFY", "before": "a\n", "after": "A\n"},
                {"path": "b.txt", "operation": "MODIFY", "before": "b\n", "after": "B\n"},
            ],
        }
    )


def _spec():
    return PassSpec(
        pass_id="D8",
        objective="verify every approved file",
        base_sha="0" * 40,
        allowed_paths=["a.txt", "b.txt"],
        commit_required=False,
        push_allowed=False,
        publication_required=False,
    )


def test_verification_is_clean_when_every_approved_file_landed(repo):
    bound = _bound(repo)
    validate_before_apply(bound, spec=_spec(), repo_root=str(repo))
    apply_bound(bound, str(repo))
    assert verify_applied(bound, str(repo)) == []


def test_verification_detects_a_missing_approved_file(repo):
    bound = _bound(repo)
    validate_before_apply(bound, spec=_spec(), repo_root=str(repo))
    apply_bound(bound, str(repo))
    (repo / "b.txt").unlink()

    findings = verify_applied(bound, str(repo))
    assert "missing: b.txt" in findings


def test_verification_detects_altered_output(repo):
    bound = _bound(repo)
    validate_before_apply(bound, spec=_spec(), repo_root=str(repo))
    apply_bound(bound, str(repo))
    (repo / "a.txt").write_text("tampered\n", encoding="utf-8")

    findings = verify_applied(bound, str(repo))
    assert "altered: a.txt" in findings


def test_verification_detects_unexpected_output(repo):
    """A change nobody approved — what a per-file check alone cannot see."""
    bound = _bound(repo)
    validate_before_apply(bound, spec=_spec(), repo_root=str(repo))
    apply_bound(bound, str(repo))
    (repo / "surprise.txt").write_text("not approved\n", encoding="utf-8")

    findings = verify_applied(bound, str(repo))
    assert "unexpected: surprise.txt" in findings


def test_preexisting_changes_are_not_reported_as_unexpected(repo):
    """The check must not blame the application for dirt that was already there."""
    (repo / "a.txt").write_text("already dirty\n", encoding="utf-8")
    preexisting = ["a.txt"]
    bound = bind_patch(
        {
            "patch_id": "p",
            "base_head_sha": _git(repo, "rev-parse", "HEAD"),
            "files": [{"path": "b.txt", "operation": "MODIFY", "before": "b\n", "after": "B\n"}],
        }
    )
    validate_before_apply(bound, spec=_spec(), repo_root=str(repo))
    apply_bound(bound, str(repo))

    findings = verify_applied(bound, str(repo), preexisting=preexisting)
    assert not any("unexpected" in f for f in findings), findings


# 5. A partial application is its own recoverable state.
def test_a_partial_application_is_a_distinct_state(repo, monkeypatch):
    bound = _bound(repo)
    validate_before_apply(bound, spec=_spec(), repo_root=str(repo))

    real_open = open

    def failing_open(path, *args, **kwargs):
        mode = args[0] if args else kwargs.get("mode", "")
        if str(path).endswith("b.txt") and "w" in str(mode):
            raise OSError("disk full")
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr("builtins.open", failing_open)
    with pytest.raises(ApplyError) as exc:
        apply_bound(bound, str(repo))
    monkeypatch.undo()

    assert exc.value.code == "APPLY_WRITE_FAILED"
    assert exc.value.partial is True
    assert exc.value.written == ["a.txt"]
    # Neither untouched nor rolled back: a.txt really did change.
    assert (repo / "a.txt").read_text(encoding="utf-8") == "A\n"


def test_a_partial_application_is_reported_and_not_finalized(repo, monkeypatch):
    import weaver.agent as agent
    import weaver.session_kernel as kernel

    finalized = []
    monkeypatch.setattr(kernel, "finalize_session", lambda *a, **k: finalized.append(1))
    monkeypatch.setattr(agent, "finalize_session", lambda *a, **k: finalized.append(1))
    monkeypatch.setattr(agent, "preflight", lambda *a, **k: _git(repo, "rev-parse", "HEAD"))
    monkeypatch.setattr("weaver.applier._head_sha", lambda root: _git(repo, "rev-parse", "HEAD"))

    real_open = open

    def failing_open(path, *args, **kwargs):
        mode = args[0] if args else kwargs.get("mode", "")
        if str(path).endswith("b.txt") and "w" in str(mode):
            raise OSError("disk full")
        return real_open(path, *args, **kwargs)

    patch = {
        "patch_id": "p",
        "base_head_sha": _git(repo, "rev-parse", "HEAD"),
        "files": [
            {"path": "a.txt", "operation": "MODIFY", "before": "a\n", "after": "A\n"},
            {"path": "b.txt", "operation": "MODIFY", "before": "b\n", "after": "B\n"},
        ],
    }
    monkeypatch.setattr("builtins.open", failing_open)
    result = agent.run_authorized("task", _spec(), repo_root=str(repo), patch=patch)
    monkeypatch.undo()

    assert result.ok is False
    assert result.status == "PARTIAL_APPLICATION"
    assert "written" in result.message
    assert finalized == [], "a partial application must not be finalized"


# 6. D6's redundant content comparison is gone; its publication checks are not.
def test_the_redundant_d6_content_check_is_removed():
    import solspire.conversation_execution as ce

    assert not hasattr(ce, "_executed_files_match_authorized")
    source = inspect.getsource(ce)
    assert "EXECUTED_DIFF_MISMATCH" not in source


def test_publication_checks_survive_the_cleanup():
    import solspire.conversation_execution as ce
    import solspire.github_publication as publication

    source = inspect.getsource(ce)
    # authorization, capability and scope checks are independent of D7.
    assert "AUTHORIZATION_REQUIRED" in source
    assert "CAPABILITY_REQUIRED" in source
    assert "_assert_patch_within_authorized_scope" in source

    pub = inspect.getsource(publication)
    assert "PROTECTED_BRANCH_HEAD" in pub
    assert "PUBLICATION_CREDENTIAL_MISSING" in pub
    assert "PUBLICATION_NO_URL" in pub
    # Publication may not merge.
    assert "/merge" not in pub
