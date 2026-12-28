"""Boundary guard: the durable-substrate contract must be executed, on a real server.

`tests/test_durable_substrate.py` holds the SQLite→PostgreSQL translator. Its
load-bearing property is dialect parity: a schema written once must accept the same
data on both backends. Measured on `main` @ `bbf6e67a`, one node reported it and **no
workflow executed it** — `.github/workflows/knowledge-connection-lifecycle-guard.yml`
selected `persistence/durable.py` in its `paths` filters while its step ran only the
Knowledge lifecycle files. A change to the translator therefore triggered a gate that
never judged the translator, and the red node survived on `main`.

The invariant is stated over every workflow that **executes** the contract:

1. Some workflow executes it with pytest on `pull_request`.
2. Such a workflow is dispatchable (`workflow_dispatch`), so the contract can be run
   against an exact revision without a source change under the corpus.
3. Every declared `paths` filter selects **every input the contract reads**. The inputs
   are derived from the contract's own AST — the local modules it imports — not
   restated here; a second hand-maintained copy drifts and makes the assertion vacuous.
4. The executing step and its job can fail: no `continue-on-error`, no `if: false`.
5. The job provides a database for the live parity node. That node skips when
   `ARKADIA_TEST_DATABASE_URL` is unset, and a gate whose strongest assertion always
   skips is an absence that reads as a pass.

The detectors are proven against the forms they are meant to catch (negative controls),
including the mention-without-executing form, so a rewrite of the workflow cannot
silently disarm the boundary.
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

_CONTRACT_FILE = "tests/test_durable_substrate.py"
_GUARD_FILE = "tests/test_durable_substrate_ci_wiring.py"
_DB_ENV = "ARKADIA_TEST_DATABASE_URL"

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


def _job_env(job: dict, step: dict) -> dict:
    """The job's environment, with an executing step's own `env` taking precedence."""
    merged: dict = {}
    for block in (job.get("env"), step.get("env")):
        if isinstance(block, dict):
            merged.update({str(k): v for k, v in block.items()})
    return merged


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
        if not str(_job_env(job, step).get(_DB_ENV, "")).strip():
            findings.append(f"executing job provides no {_DB_ENV}")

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
    assert _CONTRACT_FILE in _REQUIRED_SELECTORS


@pytest.mark.parametrize("workflow_file", _workflows_executing(_CONTRACT_FILE))
def test_executing_workflow_is_a_complete_gate(workflow_file: str):
    """Every workflow that runs the contract must select, and be able to fail, on it."""
    findings = _gate_findings(_load(ROOT / workflow_file))
    assert findings == [], f"{workflow_file}: " + "; ".join(findings)


def test_some_workflow_executes_the_contract():
    """A guard no gate executes is decoration."""
    assert _workflows_executing(_CONTRACT_FILE), (
        f"no workflow executes {_CONTRACT_FILE}; the dialect-parity guard could regress "
        "on `main` without any check reporting it"
    )


# ── negative controls ────────────────────────────────────────────────────────


def _minimal_workflow(run: str, *, env: dict | None = None, dispatch: bool = True) -> dict:
    """A workflow shaped like a complete gate, so one defect at a time can be planted."""
    paths = [
        ".github/workflows/probe.yml",
        "persistence/**",
        _CONTRACT_FILE,
        _GUARD_FILE,
    ]
    trigger: dict = {"pull_request": {"paths": paths}, "push": {"branches": ["main"], "paths": paths}}
    if dispatch:
        trigger["workflow_dispatch"] = None
    job = {
        "runs-on": "ubuntu-latest",
        "env": env if env is not None else {_DB_ENV: "postgresql://probe/probe"},
        "steps": [{"run": run}],
    }
    return {True: trigger, "jobs": {"probe": job}}


def test_positive_control_the_minimal_gate_passes():
    assert _gate_findings(_minimal_workflow(f"python -m pytest {_CONTRACT_FILE} -q")) == []


def test_negative_control_mention_without_execution_is_reported():
    findings = _gate_findings(_minimal_workflow(f"echo pytest {_CONTRACT_FILE}"))
    assert any("no step executes" in f for f in findings), findings


def test_negative_control_a_missing_input_in_the_filter_is_reported():
    workflow = _minimal_workflow(f"pytest {_CONTRACT_FILE}")
    paths = [
        ".github/workflows/probe.yml",
        "persistence/**",
        _CONTRACT_FILE,
        _GUARD_FILE,
    ]
    paths.remove(_GUARD_FILE)
    workflow[True]["pull_request"]["paths"] = paths
    workflow[True]["push"]["paths"] = paths
    findings = _gate_findings(workflow)
    assert any(_GUARD_FILE in f for f in findings), findings


def test_negative_control_continue_on_error_is_reported_at_the_step_and_the_job():
    workflow = _minimal_workflow(f"pytest {_CONTRACT_FILE}")
    workflow["jobs"]["probe"]["steps"][0]["continue-on-error"] = True
    assert any("step continue-on-error" in f for f in _gate_findings(workflow))

    workflow = _minimal_workflow(f"pytest {_CONTRACT_FILE}")
    workflow["jobs"]["probe"]["continue-on-error"] = True
    assert any("job continue-on-error" in f for f in _gate_findings(workflow))


def test_negative_control_a_disabled_step_is_reported():
    workflow = _minimal_workflow(f"pytest {_CONTRACT_FILE}")
    workflow["jobs"]["probe"]["steps"][0]["if"] = "false"
    assert any("if: false" in f for f in _gate_findings(workflow))


def test_negative_control_an_undispatchable_gate_is_reported():
    workflow = _minimal_workflow(f"pytest {_CONTRACT_FILE}", dispatch=False)
    assert any("not dispatchable" in f for f in _gate_findings(workflow))


def test_negative_control_a_gate_without_a_database_is_reported():
    """The live parity node skips without a server, so a silent skip is a finding."""
    workflow = _minimal_workflow(f"pytest {_CONTRACT_FILE}", env={})
    assert any(_DB_ENV in f for f in _gate_findings(workflow)), _gate_findings(workflow)
