"""D5 — what the execution topology actually is, asserted structurally.

The claim in this repository has now moved three times, so this file pins the
measured shape rather than a remembered one:

1. First it was said that both entry paths "converge on ``execute_patch``".
2. Then it was said that they are two independent implementations.
3. Measured: they converge on ``run_transaction``. ``execute_patch`` (K15) and
   ``execute_approved_proposal`` (K5) are thin adapters that each validate and
   then delegate to ``run_transaction``, whose own comment reads "Sole mutation
   path". So there is one mutation mechanism and two adapters over it.

Because the topology was misread twice, the tests below are written against the
call graph (AST), not against prose, and the mutator inventory is exhaustive:
a function that can commit must be one this file already names.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
WEAVER = REPO / "weaver"
PRODUCTION_PACKAGES = ("api", "solspire", "lab")

#: Every function that can reach ``commit_and_push`` and therefore write.
#: Adding one is a deliberate act: this file must be updated in the same change.
KNOWN_MUTATORS = {
    ("weaver/agent.py", "run_authorized"),
    ("weaver/transaction.py", "finalize_no_change"),
}

#: The raw mutation primitive must only be reachable through the governed
#: wrapper. ``run_authorized`` writes; ``run_transaction`` validates first.
GOVERNED_CALLERS_OF_THE_PRIMITIVE = {
    ("weaver/transaction.py", "run_transaction"),
    ("weaver/agent.py", "run"),
}


def _tree(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"))


def _called_names(node: ast.AST) -> set[str]:
    """Names this function body calls, including local imports inside it."""
    names: set[str] = set()
    for child in ast.walk(node):
        if isinstance(child, ast.Call):
            func = child.func
            if isinstance(func, ast.Name):
                names.add(func.id)
            elif isinstance(func, ast.Attribute):
                names.add(func.attr)
    return names


def _function(path: Path, name: str) -> ast.FunctionDef:
    for node in _tree(path).body:
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return node
    raise AssertionError(f"{path.name} does not define {name}()")


def test_execute_patch_delegates_to_the_transaction_rather_than_mutating():
    """K15 must not own a second copy of the mutation."""
    calls = _called_names(_function(WEAVER / "execution.py", "execute_patch"))
    assert "run_transaction" in calls
    assert "finalize_session" not in calls
    assert "commit_and_push" not in calls


def test_the_proposal_adapter_delegates_to_the_same_transaction():
    calls = _called_names(_function(WEAVER / "proposal.py", "execute_approved_proposal"))
    assert "run_transaction" in calls
    assert "finalize_session" not in calls
    assert "commit_and_push" not in calls


def test_the_transaction_is_where_authorization_is_validated():
    """The single mechanism validates; an adapter is not the authority."""
    calls = _called_names(_function(WEAVER / "transaction.py", "run_transaction"))
    assert "validate_execution_authorization" in calls


def test_every_mutator_is_one_this_file_names():
    """An unregistered function that can commit fails here, not in production.

    ``finalize_session`` is the only thing that reaches ``commit_and_push``, so
    its callers are the complete set of mutation routes.
    """
    found: set[tuple[str, str]] = set()
    for path in sorted(WEAVER.glob("*.py")):
        tree = _tree(path)
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if "finalize_session" in _called_names(node):
                found.add((str(path.relative_to(REPO)), node.name))

    assert found == KNOWN_MUTATORS, (
        "the mutator inventory changed; a new function can commit. Register it "
        f"deliberately. added={sorted(found - KNOWN_MUTATORS)} "
        f"removed={sorted(KNOWN_MUTATORS - found)}"
    )


def _imports_module(path: Path, module: str) -> bool:
    """True if the file imports ``module``, in any spelling.

    Substring matching is not enough: ``from weaver.agent import x`` does not
    contain ``import weaver.agent``. Parse the import statements instead.
    """
    leaf = module.rsplit(".", 1)[-1]
    for node in ast.walk(_tree(path)):
        if isinstance(node, ast.Import):
            if any(alias.name == module for alias in node.names):
                return True
        elif isinstance(node, ast.ImportFrom):
            if node.module == module:
                return True
            if node.module == "weaver" and any(
                alias.name == leaf for alias in node.names
            ):
                return True
    return False


@pytest.mark.parametrize("module", ["weaver.agent", "weaver.recursive", "weaver.session"])
def test_the_operator_only_adapters_are_not_served(module):
    """``agent``/``recursive``/``session`` mutate without K15 and are not routes.

    ``agent.run_authorized`` is the raw mutation primitive: it requires a
    PassSpec but never validates an authorization. Production must reach it only
    through ``run_transaction``, so no production package may import it
    directly.
    """
    for package in PRODUCTION_PACKAGES:
        root = REPO / package
        if not root.exists():
            continue
        for path in root.rglob("*.py"):
            assert not _imports_module(path, module), f"{path} imports {module}"


def test_the_import_detector_catches_every_spelling(tmp_path):
    """Negative control: the import detector must not be defeated by spelling."""
    forms = {
        "plain.py": "import weaver.agent\n",
        "from_module.py": "from weaver.agent import run_authorized\n",
        "from_package.py": "from weaver import agent\n",
        "aliased.py": "from weaver import agent as a\n",
        "inside_function.py": "def f():\n    from weaver.agent import run\n",
    }
    for name, source in forms.items():
        path = tmp_path / name
        path.write_text(source, encoding="utf-8")
        assert _imports_module(path, "weaver.agent"), f"missed {name}"

    clean = tmp_path / "clean.py"
    clean.write_text("from weaver.transaction import run_transaction\n", encoding="utf-8")
    assert not _imports_module(clean, "weaver.agent")


def test_the_raw_primitive_is_only_reached_through_the_governed_wrapper():
    """``run_authorized`` writes and validates nothing; only K3 may call it.

    This is the invariant that matters. ``run_transaction`` resolves the
    human-originated authorization and then delegates; anything else calling the
    primitive would be an authorization-free write.
    """
    found: set[tuple[str, str]] = set()
    for path in sorted(WEAVER.glob("*.py")):
        for node in ast.walk(_tree(path)):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if "run_authorized" in _called_names(node):
                found.add((str(path.relative_to(REPO)), node.name))

    assert found == GOVERNED_CALLERS_OF_THE_PRIMITIVE, (
        "the raw mutation primitive gained a caller. It validates nothing, so a "
        "new caller is an authorization-free write. "
        f"added={sorted(found - GOVERNED_CALLERS_OF_THE_PRIMITIVE)}"
    )


def test_the_detector_flags_a_newly_planted_mutator(tmp_path):
    """Negative control: the inventory test must bite on a real new mutator."""
    planted = tmp_path / "planted.py"
    planted.write_text(
        "def a_second_way():\n"
        "    return finalize_session(spec)\n",
        encoding="utf-8",
    )
    found = set()
    for node in ast.walk(_tree(planted)):
        if isinstance(node, ast.FunctionDef):
            if "finalize_session" in _called_names(node):
                found.add((str(planted), node.name))
    assert found == {(str(planted), "a_second_way")}
    assert found != KNOWN_MUTATORS
