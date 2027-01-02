"""The register must not fall behind the pulse records the tree already carries.

`tests/test_programme_register_structure.py` judges the register's *structure*:
unique headings, one section per pulse, every named pulse has a record file,
chronological appends. Every one of those asks **register -> record**.

Measured at `main` `c49f6e6d`, the unasked direction was the one that failed.
`docs/programme/pulses/` carried records through `PULSE-105` while the register's
newest state section still read `measured by pulse 98`: **seven successful pulses
landed with no register section**, and the structure guard stayed green on all of
them because nothing was structurally wrong. The register had simply stopped
being current, which is exactly what directive section B forbids ("update it at
every successful pulse") and what makes a fresh-sandbox pulse unable to
reconstruct state without re-deriving it from GitHub.

Two commits are the evidence that the gap was invisible rather than absent:

    ba0998c7  "Programme register S25 and pulse 104"   -> changed pulses/PULSE-104.md only
    3a44a6ed  "Pulse 105 ..."                          -> changed pulses/PULSE-105.md only

A commit message that claims a register update is not a register update. The
guard therefore reads the register and the records, never a commit message.

This is the frontier invariant, not a completeness sweep. Historical pulses with
no state section (an old, accepted shape) are not this check's subject; only
records newer than the newest pulse the register reports are.
"""

from __future__ import annotations

import importlib.util
import shlex
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
REGISTER = ROOT / "docs" / "programme" / "ARK-ECOSYSTEM-001-REGISTER.md"
PULSE_DIR = ROOT / "docs" / "programme" / "pulses"
SCRIPT = ROOT / "scripts" / "programme_register_currency.py"

_GUARD = "tests/test_programme_register_currency.py"
_SCRIPT = "scripts/programme_register_currency.py"
_SELF = ".github/workflows/programme-register-integrity.yml"
_DOMAIN = "docs/programme/**"
_DOMAIN_PREFIX = "docs/programme/"

_FALSEY = {"false", "${{ false }}", "0"}


def _currency():
    """The derivation module, loaded from `scripts/` by path."""
    spec = importlib.util.spec_from_file_location("programme_register_currency", SCRIPT)
    assert spec and spec.loader, f"cannot load {_SCRIPT}"
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_the_register_is_not_behind_the_pulse_records_in_the_tree():
    currency = _currency()
    outstanding = currency.check(REGISTER, PULSE_DIR)
    assert outstanding == [], (
        "these pulse records are newer than the register's newest state section and "
        "no section reports them; record them before the next pulse relies on this "
        f"file as durable memory: {outstanding}"
    )


def test_the_register_reports_the_newest_pulse_record():
    currency = _currency()
    records = currency.record_pulses(PULSE_DIR)
    assert records, "no pulse records found; the guard's domain is empty"
    reported = currency.reported_pulses(REGISTER.read_text(encoding="utf-8"))
    assert max(records) in reported, (
        f"the newest pulse record is {max(records)} but the register reports a "
        f"frontier of {currency.frontier(reported)}"
    )


# --------------------------------------------------------------------------- #
# The parser: both forms, and the range form is load-bearing
# --------------------------------------------------------------------------- #

def test_a_singular_claim_is_parsed():
    assert _currency().reported_pulses("## 19. State, measured by pulse 98") == {98}


def test_a_range_claim_is_parsed_inclusively():
    text = "## 26. Reconstructed, measured by pulses 99-105"
    assert _currency().reported_pulses(text) == {99, 100, 101, 102, 103, 104, 105}


@pytest.mark.parametrize("separator", ["-", "\u2013", "\u2014", "..", "to"])
def test_every_range_separator_is_accepted(separator):
    text = f"measured by pulses 12{separator}14"
    assert _currency().reported_pulses(text) == {12, 13, 14}


def test_the_range_form_is_what_makes_a_multi_pulse_append_expressible():
    """A single range claim must cover records a singular claim cannot.

    Without range support a pulse that reconstructs 99-101 must either author three
    sections (which the register cannot compose -- every head appends, so every
    append conflicts with every sibling) or report only the newest and leave the
    rest invisible. This pins that the range support is not dead code: it reaches
    a record the singular form does not.
    """
    currency = _currency()
    recorded = {99: "b", 100: "c", 101: "d"}
    singular_only = currency.reported_pulses("measured by pulse 101")
    with_range = currency.reported_pulses("measured by pulses 99-101")

    assert currency.unreported_beyond_frontier(singular_only, recorded) == []
    assert 100 not in singular_only, "the singular form cannot name an interior pulse"
    assert 100 in with_range, "the range form must name interior pulses"


# --------------------------------------------------------------------------- #
# Controls: the detector must fail on the defect and be silent once repaired
# --------------------------------------------------------------------------- #

def test_negative_control_a_record_beyond_the_frontier_is_reported():
    """The exact pre-repair shape: frontier 98, records through 105."""
    currency = _currency()
    reported = {98}
    records = {98: "a", **{n: "b" for n in range(99, 106)}}
    assert currency.unreported_beyond_frontier(reported, records) == [99, 100, 101, 102, 103, 104, 105]


def test_positive_control_a_register_at_the_newest_record_is_silent():
    currency = _currency()
    records = {98: "a", 105: "b"}
    assert currency.unreported_beyond_frontier({98, 105}, records) == []


def test_older_unreported_records_are_not_the_frontiers_subject():
    """Prior debt stays out of scope; only what a pulse owes is judged."""
    currency = _currency()
    records = {3: "old", 4: "old", 98: "a"}
    assert currency.unreported_beyond_frontier({98}, records) == []


def test_the_checked_tree_is_the_shipped_tree():
    """A guard reading a fixture instead of the register judges nothing."""
    currency = _currency()
    assert currency.REGISTER == REGISTER
    assert currency.PULSE_DIR == PULSE_DIR


# --------------------------------------------------------------------------- #
# The CLI: a surfaced verdict must also be an acted-on verdict
# --------------------------------------------------------------------------- #

def test_the_cli_exits_non_zero_on_a_register_behind_its_records(tmp_path):
    register = tmp_path / "register.md"
    register.write_text("## 19. State, measured by pulse 98\n", encoding="utf-8")
    pulses = tmp_path / "pulses"
    pulses.mkdir()
    for number in (98, 99):
        (pulses / f"PULSE-{number}.md").write_text(f"# Pulse {number} — x\n", encoding="utf-8")

    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--register", str(register), "--pulse-dir", str(pulses), "--check"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1, result.stderr
    assert "99" in result.stderr


def test_the_cli_exits_zero_once_the_register_is_current(tmp_path):
    register = tmp_path / "register.md"
    register.write_text("## 19. State, measured by pulse 99\n", encoding="utf-8")
    pulses = tmp_path / "pulses"
    pulses.mkdir()
    (pulses / "PULSE-99.md").write_text("# Pulse 99 — x\n", encoding="utf-8")

    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--register", str(register), "--pulse-dir", str(pulses), "--check"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


# --------------------------------------------------------------------------- #
# Wiring: executes to selects, stated over every workflow that runs this guard
# --------------------------------------------------------------------------- #

def _load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _trigger(workflow: dict) -> dict:
    block = workflow.get(True, workflow.get("on"))
    return block if isinstance(block, dict) else {}


def _path_filter(trigger: dict, event: str) -> set[str] | None:
    block = trigger.get(event)
    if not isinstance(block, dict):
        return None
    paths = block.get("paths")
    return None if paths is None else set(paths)


def _steps(workflow: dict):
    for job_name, job in (workflow.get("jobs") or {}).items():
        for step in (job or {}).get("steps") or []:
            yield job_name, job or {}, step


def _run_lines(step: dict) -> list[list[str]]:
    run = step.get("run")
    if not isinstance(run, str):
        return []
    commands = []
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


def _command_tokens(tokens: list[str]) -> list[str]:
    i = 1 if tokens and tokens[0] == "env" else 0
    while i < len(tokens):
        head = tokens[i].split("=", 1)[0]
        if "=" in tokens[i] and head.isidentifier():
            i += 1
            continue
        break
    return tokens[i:]


def _pytest_index(tokens: list[str]) -> int | None:
    """`pytest` only when it is the invoked command word; `echo pytest` is not."""
    cmd = _command_tokens(tokens)
    for i, token in enumerate(cmd):
        if token == "pytest" or token.endswith("/pytest"):
            if i == 0 or cmd[i - 1] == "-m":
                return i
    return None


def _invokes(tokens: list[str], target: str) -> bool:
    index = _pytest_index(tokens)
    if index is None:
        return False
    for arg in _command_tokens(tokens)[index + 1:]:
        if arg == target or arg.startswith(target + "::"):
            return True
    return False


def _mentions(workflow: dict) -> bool:
    if any(_GUARD in str(step.get("run", "")) for _, _, step in _steps(workflow)):
        return True
    trigger = _trigger(workflow)
    return any(_GUARD in (_path_filter(trigger, e) or set()) for e in ("pull_request", "push"))


def _exemption(job: dict, step: dict) -> str | None:
    if job.get("continue-on-error", False):
        return "job continue-on-error"
    if str(job.get("if", "")).strip().lower() in _FALSEY:
        return "job if: false"
    if str(step.get("if", "")).strip().lower() in _FALSEY:
        return "step if: false"
    if step.get("continue-on-error", False):
        return "step continue-on-error"
    return None


def _audit(workflow: dict) -> list[str]:
    if not _mentions(workflow):
        return []
    defects: list[str] = []
    executed = [
        step
        for _, job, step in _steps(workflow)
        if any(_invokes(cmd, _GUARD) for cmd in _run_lines(step)) and _exemption(job, step) is None
    ]
    if not executed:
        defects.append("no step executes this guard, or every such step is exempted")
    trigger = _trigger(workflow)
    if "workflow_dispatch" not in trigger:
        defects.append("no workflow_dispatch: the guard cannot be run on demand")
    declared = [
        (event, paths)
        for event in ("pull_request", "push")
        for paths in [_path_filter(trigger, event)]
        if paths
    ]
    if not declared:
        defects.append(f"no pull_request or push filter selects {_GUARD}")
    for event, paths in declared:
        for selector in (_GUARD, _SELF, _SCRIPT):
            if selector not in paths:
                defects.append(f"{event} paths filter omits {selector}")
        if not any(p == _DOMAIN or p.startswith(_DOMAIN_PREFIX) for p in paths):
            defects.append(f"{event} paths filter omits {_DOMAIN}")
    return defects


def _candidates() -> list[tuple[Path, dict]]:
    return [
        (path, workflow)
        for path in sorted((ROOT / ".github" / "workflows").glob("*.yml"))
        for workflow in [_load(path)]
        if _mentions(workflow)
    ]


def test_some_workflow_executes_this_guard():
    assert _candidates(), f"no workflow selects or runs {_GUARD}: a guard no gate runs is decoration"


@pytest.mark.parametrize("path,workflow", _candidates(), ids=lambda v: getattr(v, "name", ""))
def test_every_workflow_that_runs_this_guard_satisfies_the_invariant(path, workflow):
    assert _audit(workflow) == [], f"{path.name}: {_audit(workflow)}"


def _minimal(run: str, **overrides: object) -> dict:
    base = [_DOMAIN, _GUARD, _SELF, _SCRIPT]
    trigger = {
        "pull_request": {"paths": base},
        "push": {"branches": ["main"], "paths": base},
        "workflow_dispatch": {},
    }
    trigger.update(overrides)
    return {True: trigger, "jobs": {"g": {"steps": [{"run": run}]}}}


_WIRED = f"python -m pytest {_GUARD} -q"


def test_positive_control_the_wired_shape_is_silent():
    assert _audit(_minimal(_WIRED)) == []


def test_negative_control_mention_without_executing():
    assert _audit(_minimal(f"echo pytest {_GUARD}")) != []


def test_negative_control_script_not_selected():
    defects = _audit(_minimal(_WIRED, pull_request={"paths": [_DOMAIN, _GUARD, _SELF]}))
    assert any(_SCRIPT in defect for defect in defects)


def test_negative_control_exempted_step():
    workflow = _minimal(_WIRED)
    workflow["jobs"]["g"]["steps"][0]["continue-on-error"] = True
    assert _audit(workflow) != []
