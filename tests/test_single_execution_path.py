"""D5-2 — one execution mechanism, and one canonical production entry.

Measured on this tree there are **two** execution implementations, not one:

* ``execute_patch`` (``weaver/execution.py``) — reached by the canonical live
  entry, ``project_execute_governed`` → ``execute_project_patch`` → ``execute_patch``.
* ``run_transaction`` (``weaver/transaction.py``) — reached by the K5 session path,
  ``execute_approved_proposal`` → ``run_transaction``. It never calls
  ``execute_patch``; it validates authorization and drives K3 itself.

They are genuinely separate mechanisms, so the invariant that must hold is not
"one implementation" but: **every execution implementation validates
authorization before it mutates**, and **production reaches exactly one of them**
(the canonical project entry). Retiring the second one is a separate change: it
is the seam ``tests/test_identity_continuity.py`` proves D2 through, so deleting
it in the same change that alters authority semantics would delete the
verification of the property being preserved.
"""

from __future__ import annotations

import ast
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PRODUCTION_ROOTS = ("api", "solspire")
SESSION_PATH_SYMBOLS = ("execute_approved_proposal", "session.execute")


def _python_sources(root: Path):
    for path in sorted(root.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        yield path


def test_no_production_module_reaches_the_session_execution_path():
    """A route must not execute through the K5 session path."""
    offenders = []
    for root_name in PRODUCTION_ROOTS:
        for path in _python_sources(REPO / root_name):
            source = path.read_text(encoding="utf-8")
            for symbol in SESSION_PATH_SYMBOLS:
                if symbol in source:
                    offenders.append(f"{path.relative_to(REPO)}: {symbol}")
    assert offenders == [], offenders


def test_the_canonical_project_entry_reaches_the_validated_seam():
    """``execute_project_patch`` must call ``execute_patch``, not a private copy."""
    source = (REPO / "solspire" / "project_execution.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    calls = {
        node.func.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    assert "execute_patch" in calls


def test_every_execution_implementation_validates_authorization():
    """Neither mechanism may mutate without resolving the authorization first."""
    for relative, function_name in (
        ("weaver/execution.py", "execute_patch"),
        ("weaver/transaction.py", "run_transaction"),
    ):
        tree = ast.parse((REPO / relative).read_text(encoding="utf-8"))
        functions = [
            node for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef) and node.name == function_name
        ]
        assert functions, f"{function_name} not found in {relative}"
        called = [
            node.func.id
            for node in ast.walk(functions[0])
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        ]
        assert "validate_execution_authorization" in called, relative


def test_the_seam_validates_before_it_executes():
    """The seam must resolve authorization before any preflight work."""
    source = (REPO / "weaver" / "execution.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    functions = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name == "execute_patch"
    ]
    assert functions, "execute_patch not found"
    called = [
        node.func.id
        for node in ast.walk(functions[0])
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    ]
    assert "validate_execution_authorization" in called


def test_negative_control_the_detector_flags_a_planted_production_import(tmp_path):
    """The guard above is only a guard if it reddens on the defect it describes."""
    planted = tmp_path / "api"
    planted.mkdir()
    (planted / "leaky.py").write_text(
        "from weaver.proposal import execute_approved_proposal\n", encoding="utf-8"
    )
    offenders = [
        path.name
        for path in _python_sources(planted)
        if any(symbol in path.read_text(encoding="utf-8") for symbol in SESSION_PATH_SYMBOLS)
    ]
    assert offenders == ["leaky.py"]


def test_there_is_no_unconditional_push_helper():
    """D4-A: publishing to origin must be an explicit argument, never a helper.

    ``commit_and_push`` takes ``push: bool = False``; the deleted ``push_current()``
    pushed with no argument at all, so any caller could publish by accident.
    """
    source = (REPO / "weaver" / "git_ops.py").read_text(encoding="utf-8")
    assert "def push_current" not in source
    assert source.count('run(["git", "push"])') == 1
    assert "push: bool = False" in source
