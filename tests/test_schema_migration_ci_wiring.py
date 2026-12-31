"""The schema-migration gate must actually execute the guards it claims to.

``tests/test_schema_migrations.py`` and ``tests/test_schema_currency_report.py``
were both added by pull requests that no workflow named, so neither had ever run
under CI: ``grep -rn schema_migrations .github/workflows/`` returned nothing. A
guard no workflow executes is decoration.

This file is the guard for that class, and it is written so it cannot be
disarmed by editing the workflow:

* the domain is derived from the filesystem (``tests/test_schema_*.py``), not
  restated, so a new guard enters the domain and reddens this file until the gate
  executes it;
* "executes" means a real ``pytest`` invocation whose arguments name the file or
  its directory - ``echo pytest tests/...`` is not an execution, and that is
  proven by a negative control;
* the controls run against the **real** workflow text, doctored in memory, so a
  detector that agrees with itself is not enough to pass.
"""
from __future__ import annotations

import os
import re
import shlex
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = ".github/workflows/schema-migration-contract.yml"
WORKFLOW = REPO_ROOT / WORKFLOW_PATH

#: Files the gate's guards read. Editing one changes what the guards assert, so
#: the filter must select the gate when one changes.
INPUTS = (
    "persistence/schema_migrations.py",
    "persistence/durable.py",
    "solspire/project_store.py",
    "solspire/project_manager.py",
    "scripts/schema_status.py",
)


def _domain() -> list[str]:
    """Every schema guard present in the tree, derived rather than declared."""
    return sorted(
        str(path.relative_to(REPO_ROOT))
        for path in (REPO_ROOT / "tests").glob("test_schema_*.py")
    )


def _load(text: str | None = None) -> dict:
    return yaml.safe_load(text if text is not None else WORKFLOW.read_text())


def _triggers(document: dict) -> dict:
    # PyYAML parses a bare ``on:`` key as the boolean True.
    return document.get("on") or document.get(True) or {}


def _steps(document: dict) -> list[dict]:
    steps: list[dict] = []
    for job in (document.get("jobs") or {}).values():
        steps.extend(job.get("steps") or [])
    return steps


def _commands(script: str) -> list[list[str]]:
    """Tokenise a ``run:`` block into candidate commands, skipping heredoc bodies."""
    out: list[list[str]] = []
    heredoc_end: str | None = None
    for raw in script.splitlines():
        line = raw.strip()
        if heredoc_end is not None:
            if line == heredoc_end:
                heredoc_end = None
            continue
        opener = re.search(r"<<-?\s*['\"]?(\w+)['\"]?", line)
        if opener:
            heredoc_end = opener.group(1)
        try:
            tokens = shlex.split(line, comments=True)
        except ValueError:
            continue
        if tokens:
            out.append(tokens)
    return out


def pytest_targets(script: str) -> set[str]:
    """The paths a script actually hands to ``pytest``.

    ``pytest`` must be the invoked command word: either the first token, or the
    token after ``-m``. A ``pytest`` that appears anywhere else - inside ``echo``,
    a comment, or a variable name - is not an execution and is not counted.
    """
    targets: set[str] = set()
    for tokens in _commands(script):
        for index, token in enumerate(tokens):
            if token != "pytest":
                continue
            # `pytest ...` directly, or `python -m pytest ...` where the
            # interpreter is the command word. Anything else - `echo python -m
            # pytest ...`, a heredoc body, a variable name - is text, not an
            # execution.
            direct = index == 0
            module = (
                index == 2
                and tokens[0] in {"python", "python3", "py"}
                and tokens[1] == "-m"
            )
            if not (direct or module):
                continue
            for argument in tokens[index + 1 :]:
                if argument.startswith("-"):
                    continue
                targets.add(argument)
            break
    return targets


def executed_paths(document: dict) -> set[str]:
    """Every path any step actually executes, in either directory or file form."""
    executed: set[str] = set()
    for step in _steps(document):
        script = step.get("run")
        if isinstance(script, str):
            executed |= pytest_targets(script)
    return executed


def executes(document: dict, path: str) -> bool:
    executed = executed_paths(document)
    return path in executed or str(Path(path).parent) in executed


def _paths(document: dict, event: str) -> list[str]:
    trigger = _triggers(document).get(event) or {}
    return list(trigger.get("paths") or [])


# --- the gate is a real gate -------------------------------------------------


def test_the_workflow_exists_and_parses():
    assert WORKFLOW.is_file()
    document = _load()
    assert document.get("jobs"), "a workflow with no job executes nothing"


def test_every_schema_guard_in_the_tree_is_executed_by_the_gate():
    document = _load()
    domain = _domain()
    assert "tests/test_schema_currency_report.py" in domain
    assert "tests/test_schema_migrations.py" in domain
    missing = [path for path in domain if not executes(document, path)]
    assert missing == [], f"the gate does not execute {missing!r}"


def test_the_gate_selects_itself_and_every_input_its_guards_read():
    document = _load()
    required = (*_domain(), *INPUTS, WORKFLOW_PATH)
    for event in ("pull_request", "push"):
        selected = _paths(document, event)
        absent = [path for path in required if path not in selected]
        assert absent == [], f"{event} filter omits {absent!r}"


def test_the_pull_request_and_push_filters_are_identical():
    document = _load()
    assert _paths(document, "pull_request") == _paths(document, "push")


def test_the_gate_can_be_dispatched_against_an_exact_revision():
    document = _load()
    assert "workflow_dispatch" in _triggers(document)


def test_no_step_or_job_can_swallow_its_own_failure():
    document = _load()
    for name, job in (document.get("jobs") or {}).items():
        assert job.get("continue-on-error") in (None, False), name
        assert job.get("if") not in (False, "false"), name
        for step in job.get("steps") or []:
            label = step.get("name") or step.get("uses") or "<unnamed>"
            assert step.get("continue-on-error") in (None, False), label
            assert step.get("if") not in (False, "false"), label


# --- the detector cannot be disarmed ----------------------------------------


def test_a_negative_control_echoing_pytest_is_not_an_execution():
    """The pre-repair shape: the word ``pytest`` present, nothing executed."""
    assert pytest_targets("echo pytest tests/test_schema_currency_report.py") == set()
    assert pytest_targets("# pytest tests/test_schema_currency_report.py") == set()
    assert pytest_targets("echo 'python -m pytest tests/x.py'") == set()
    # The subtle one: `echo python -m pytest ...` tokenises with `-m` immediately
    # before `pytest`, so a detector that only looks one token back is fooled.
    assert pytest_targets("echo python -m pytest tests/x.py") == set()
    # ... and the real forms are recognised, so the controls above are not vacuous.
    assert pytest_targets("python -m pytest -q tests/x.py") == {"tests/x.py"}
    assert pytest_targets("python3 -m pytest tests/x.py") == {"tests/x.py"}
    assert pytest_targets("pytest tests/x.py") == {"tests/x.py"}


def test_a_negative_control_on_the_real_workflow_text_detects_a_dropped_step():
    """Doctoring the real file must redden the coverage check, not a fixture."""
    text = WORKFLOW.read_text()
    target = "python -m pytest -q tests/test_schema_currency_report.py"
    assert target in text, "the control edits a step that must exist"
    doctored = _load(text.replace(target, f"echo {target}"))
    assert executes(_load(), "tests/test_schema_currency_report.py")
    assert not executes(doctored, "tests/test_schema_currency_report.py")


def test_a_negative_control_on_the_real_workflow_text_detects_a_swallowed_failure():
    text = WORKFLOW.read_text()
    marker = "      - name: Execute the gate's own wiring guard\n"
    assert marker in text
    doctored = text.replace(marker, marker + "        continue-on-error: true\n")
    document = _load(doctored)
    swallowed = [
        step
        for step in _steps(document)
        if step.get("continue-on-error") is True
    ]
    assert swallowed, "the control must produce a step that swallows its failure"


def test_a_negative_control_on_the_real_workflow_text_detects_a_narrowed_filter():
    text = WORKFLOW.read_text()
    assert f'      - "{WORKFLOW_PATH}"' in text
    doctored = _load(text.replace(f'      - "{WORKFLOW_PATH}"\n', ""))
    assert WORKFLOW_PATH not in _paths(doctored, "pull_request")
