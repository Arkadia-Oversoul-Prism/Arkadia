"""Boundary guard: the migration engine must be executed, and selected, by its gate.

`persistence/schema_migrations.py` is the only path by which an existing database
receives a column its store's DDL has since gained. Measured on `main` @ `f604495d`,
it read every row positionally while `durable.connect` opens psycopg with
`row_factory=dict_row`, so **every** PostgreSQL store connection raised
`KeyError: 0` inside `reconcile_additive_columns`. `tests/test_schema_migrations.py`
held 32 nodes covering that engine and **no workflow executed it**, and
`.github/workflows/solspire-postgres-persistence.yml` did not select
`persistence/**` at all — so a change to the migration engine triggered no gate
anywhere in the repository, and the defect reached `main` through a red gate that
reported a symptom (`persistence-contract`) without judging the cause.

The invariant is stated over every workflow that **executes** the contract:

1. Some workflow executes it with pytest on `pull_request`.
2. Such a workflow is dispatchable, so the contract can be run against an exact
   revision without a source change under the corpus.
3. Every declared `paths` filter selects **every input the contract reads**. The
   inputs are derived from the contract's own AST, not restated here: a second
   hand-maintained copy drifts and makes the coverage assertion vacuous.
4. The executing step and its job can fail: no `continue-on-error`, no `if: false`.

The detectors are proven against the forms they are meant to catch, including the
mention-without-executing form, so a rewrite of the workflow cannot silently
disarm the boundary.
"""

from __future__ import annotations

import ast
import re
import shlex
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"

_CONTRACT_FILE = "tests/test_schema_migrations.py"
_GUARD_FILE = "tests/test_persistence_migration_ci_wiring.py"

_FALSEY = {"false", "False", "${{ false }}", "${{false}}", "0", "no"}


# ── derivation ───────────────────────────────────────────────────────────────


def _local_imports(module: str, root: Path = ROOT) -> list[str]:
    """Repo-relative local modules the contract imports, derived from its AST."""
    tree = ast.parse((root / module).read_text(encoding="utf-8"))
    found: list[str] = []

    def add(candidate: Path) -> None:
        if candidate.is_file():
            rel = candidate.relative_to(root).as_posix()
            if rel not in found:
                found.append(rel)

    def add_module(dotted: str) -> None:
        for base_root in (root, root / "tests"):
            base = base_root.joinpath(*dotted.split("."))
            add(base.with_suffix(".py"))
            add(base / "__init__.py")

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if node.level or not node.module:
                continue
            add_module(node.module)
            for alias in node.names:
                add_module(f"{node.module}.{alias.name}")
        elif isinstance(node, ast.Import):
            for alias in node.names:
                add_module(alias.name)
    return found


_DERIVED_INPUTS = _local_imports(_CONTRACT_FILE)
_REQUIRED_SELECTORS = (_CONTRACT_FILE, _GUARD_FILE, *_DERIVED_INPUTS)


# ── workflow reading ─────────────────────────────────────────────────────────


def _workflow_paths() -> list[Path]:
    return sorted(WORKFLOWS.glob("*.yml"))


def _load(path: Path | str) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def _trigger_block(workflow: dict) -> dict:
    """The `on:` mapping. PyYAML parses the bare key `on` as the boolean `True`."""
    block = workflow.get(True, workflow.get("on"))
    return block if isinstance(block, dict) else {}


def _path_filter(trigger_block: dict, event: str) -> set[str] | None:
    event_block = trigger_block.get(event)
    if not isinstance(event_block, dict):
        return None
    paths = event_block.get("paths")
    return None if paths is None else {str(p) for p in paths}


def _glob_to_regex(pattern: str) -> re.Pattern[str]:
    """Compile a GitHub `paths` glob to a whole-string regex."""
    placeholders = {"\x00": "**/", "\x01": "**", "\x02": "*", "\x03": "?"}
    tokens = {"\x00": "(?:.*/)?", "\x01": ".*", "\x02": "[^/]*", "\x03": "[^/]"}
    body = pattern
    for ph, token in placeholders.items():
        body = body.replace(token, ph)
    body = body.replace(".", r"\.")
    for ph, rx in tokens.items():
        body = body.replace(ph, rx)
    return re.compile("^" + body + "$")


def _selects(path_filter: set[str], path: str) -> bool:
    return any(_glob_to_regex(pattern).match(path) for pattern in path_filter)


def _steps(workflow: dict):
    for job_name, job in (workflow.get("jobs") or {}).items():
        for step in (job or {}).get("steps") or []:
            yield job_name, job or {}, step or {}


def _run_commands(step: dict) -> list[list[str]]:
    run = step.get("run")
    if not isinstance(run, str):
        return []
    commands: list[list[str]] = []
    for line in run.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        try:
            tokens = shlex.split(stripped, comments=True)
        except ValueError:
            tokens = stripped.split()
        if tokens:
            commands.append(tokens)
    return commands


def _invoked(tokens: list[str]) -> list[str]:
    """The tokens from the invoked executable onward (leading `env`/`NAME=value` dropped)."""
    index = 1 if tokens and tokens[0] == "env" else 0
    while index < len(tokens):
        head, sep, _ = tokens[index].partition("=")
        if sep and head.isidentifier():
            index += 1
            continue
        break
    return tokens[index:]


def _pytest_command(cmd: list[str]) -> list[str] | None:
    """The arguments of a real pytest invocation, or ``None``.

    `pytest x` and `python -m pytest x` count. `echo pytest x` does not: a pytest
    *word* appearing as an argument is a mention, not an execution.
    """
    for i, tok in enumerate(cmd):
        if tok == "pytest" or tok.endswith("/pytest"):
            if i == 0 or cmd[i - 1] == "-m":
                return cmd[i + 1 :]
    return None


def _executes(tokens: list[str], target: str) -> bool:
    """Whether this shell command executes pytest against `target`."""
    cmd = _invoked(tokens)
    args = _pytest_command(cmd)
    if args is None:
        return False
    target_dir = str(Path(target).parent)
    for arg in args:
        if arg == target or arg.startswith(target + "::"):
            return True
        if arg == target_dir:
            return True
    return False


def _executing_steps(workflow: dict, target: str) -> list[tuple[str, dict, dict]]:
    return [
        (job_name, job, step)
        for job_name, job, step in _steps(workflow)
        if any(_executes(tokens, target) for tokens in _run_commands(step))
    ]


def _falsey(condition: Any) -> bool:
    return isinstance(condition, str) and condition.strip() in _FALSEY


def _step_exemptions(job: dict, step: dict) -> list[str]:
    """Every way this step can be prevented from failing the run."""
    findings: list[str] = []
    if step.get("continue-on-error") is True:
        findings.append("step continue-on-error")
    if job.get("continue-on-error") is True:
        findings.append("job continue-on-error")
    if _falsey(step.get("if")):
        findings.append("step if: false")
    if _falsey(job.get("if")):
        findings.append("job if: false")
    return findings


def _gate_findings(workflow: dict, target: str = _CONTRACT_FILE) -> list[str]:
    """Every way this workflow fails to be a complete gate for `target`."""
    findings: list[str] = []
    triggers = _trigger_block(workflow)
    pr_paths = _path_filter(triggers, "pull_request")
    if pr_paths is None:
        return [f"declares no pull_request path filter for {target}"]

    executions = _executing_steps(workflow, target)
    if not executions:
        findings.append(f"no step executes {target} with pytest")
        return findings

    if "workflow_dispatch" not in triggers:
        findings.append("not dispatchable (no workflow_dispatch)")

    for event in ("pull_request", "push"):
        filters = _path_filter(triggers, event)
        if filters is None:
            continue
        for selector in _REQUIRED_SELECTORS:
            if not _selects(filters, selector):
                findings.append(f"{event} filter omits {selector}")

    for _job_name, job, step in executions:
        findings.extend(_step_exemptions(job, step))

    return findings


def _workflows_executing(target: str) -> list[str]:
    return [
        path.relative_to(ROOT).as_posix()
        for path in _workflow_paths()
        if _executing_steps(_load(path), target)
    ]


# ── invariants over the live corpus ──────────────────────────────────────────


def test_the_derived_input_list_is_not_empty():
    """The filter-coverage assertion is vacuous if the AST derivation finds nothing."""
    assert _DERIVED_INPUTS, "the contract's local imports were not derived"
    assert "persistence/schema_migrations.py" in _REQUIRED_SELECTORS
    assert _CONTRACT_FILE in _REQUIRED_SELECTORS


@pytest.mark.parametrize("workflow_file", _workflows_executing(_CONTRACT_FILE))
def test_executing_workflow_is_a_complete_gate(workflow_file: str):
    """Every workflow that runs the contract must select, and be able to fail, on it."""
    findings = _gate_findings(_load(ROOT / workflow_file))
    assert findings == [], f"{workflow_file}: " + "; ".join(findings)


def test_some_workflow_executes_the_contract():
    """A guard no gate executes is decoration."""
    assert _workflows_executing(_CONTRACT_FILE), (
        f"no workflow executes {_CONTRACT_FILE}; the migration engine could regress "
        "on `main` without any check reporting it"
    )


# ── negative controls ────────────────────────────────────────────────────────


def _minimal_workflow(run: str, *, dispatch: bool = True) -> dict:
    """A workflow shaped like a complete gate, so one defect at a time can be planted.

    The derived inputs are covered by their top-level directory globs, which is the
    form the real gate uses, so removing one glob is a realistic mutation.
    """
    roots = sorted({f"{Path(path).parts[0]}/**" for path in _DERIVED_INPUTS})
    paths = [".github/workflows/probe.yml", _CONTRACT_FILE, _GUARD_FILE, *roots]
    trigger: dict = {
        "pull_request": {"paths": list(paths)},
        "push": {"branches": ["main"], "paths": list(paths)},
    }
    if dispatch:
        trigger["workflow_dispatch"] = None
    return {
        "on": trigger,
        "jobs": {"probe": {"runs-on": "ubuntu-latest", "steps": [{"run": run}]}},
    }


def test_the_detector_is_silent_on_a_complete_gate():
    """Positive control: the invariant must not redden a correct workflow."""
    workflow = _minimal_workflow(f"python -m pytest -q {_CONTRACT_FILE}")
    assert _gate_findings(workflow) == []


def test_detector_flags_a_gate_that_mentions_the_contract_without_executing_it():
    """Negative control: `echo pytest …` is a mention, not an execution."""
    workflow = _minimal_workflow(f"echo pytest {_CONTRACT_FILE}")
    findings = _gate_findings(workflow)
    assert any("no step executes" in finding for finding in findings), findings


def test_detector_flags_a_filter_that_omits_a_read_input():
    """Negative control: the defect this guard exists for — an unselected input.

    `persistence/**` is dropped from both filters, which is exactly the state
    `main` @ `f604495d` was in: the migration engine's own directory was not
    selected by any gate, so changing it triggered nothing.
    """
    workflow = _minimal_workflow(f"python -m pytest -q {_CONTRACT_FILE}")
    orphaned = [path for path in _DERIVED_INPUTS if path.startswith("persistence/")]
    assert orphaned, "the control is vacuous without an input under persistence/"
    for event in ("pull_request", "push"):
        workflow["on"][event]["paths"] = [
            path for path in workflow["on"][event]["paths"] if path != "persistence/**"
        ]
    findings = _gate_findings(workflow)
    assert findings == [
        f"{event} filter omits {path}"
        for event in ("pull_request", "push")
        for path in orphaned
    ], findings


def test_detector_flags_an_undispatchable_gate():
    workflow = _minimal_workflow(f"python -m pytest -q {_CONTRACT_FILE}", dispatch=False)
    assert "not dispatchable (no workflow_dispatch)" in _gate_findings(workflow)


@pytest.mark.parametrize(
    "shape",
    [
        {"step": {"continue-on-error": True}},
        {"job": {"continue-on-error": True}},
        {"step": {"if": "false"}},
        {"job": {"if": "false"}},
    ],
)
def test_detector_flags_every_exemption_that_hides_a_failure(shape: dict):
    workflow = _minimal_workflow(f"python -m pytest -q {_CONTRACT_FILE}")
    job = workflow["jobs"]["probe"]
    if "job" in shape:
        job.update(shape["job"])
    if "step" in shape:
        job["steps"][0].update(shape["step"])
    assert _step_exemptions(job, job["steps"][0]), "an exemption must be reported"
    assert _gate_findings(workflow), "an exempted gate must not read as complete"
