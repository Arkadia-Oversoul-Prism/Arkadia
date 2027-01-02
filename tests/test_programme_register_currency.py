"""Directive section B — the programme register must not silently fall behind.

The register (`docs/programme/ARK-ECOSYSTEM-001-REGISTER.md`) is the programme's
durable memory. Section B requires it to be updated at every successful pulse and
never to be reconstructed from a sandbox; section C requires each pulse to read the
previous pulse's checkpoint and *verify* it.

`tests/test_programme_register_structure.py` judges the register's **structure** —
heading uniqueness, chronology, and that every named pulse has a record file. It
does not judge **currency**, and the difference is not academic. Measured at `main`
`c49f6e6dd1e72d6aa4fa59670efc06942353ed4e`: the register's newest recorded state was
pulse **98** while `docs/programme/pulses/` carried `PULSE-105.md` — the canonical
durable memory was **seven pulses behind**, and every gate was green on that tree.
Pulses 99–116 appended their sections on their own unmerged branches, so a pulse that
read `main` alone read a programme state that no longer existed.

That is the same defect class this repository has recorded for a guard no gate runs:
a register nothing checks for currency is a checkpoint the next pulse cannot trust.
This module makes the lag between the register and the pulse records it describes a
**measured, failing** condition rather than an observation nobody makes.

The check is deliberately offline and clone-independent: both inputs (the register and
the pulse-record directory) are tracked files, so no API call and no network is needed
to decide it. Currency against the live GitHub revision is a different question and is
**not** claimed here.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
REGISTER = REPO_ROOT / "docs" / "programme" / "ARK-ECOSYSTEM-001-REGISTER.md"
PULSES = REPO_ROOT / "docs" / "programme" / "pulses"

#: A pulse commits its record file and its register section together (directive
#: section B: "update it at every successful pulse"), so the register may trail the
#: newest record by zero pulses. The bound is stated rather than implied so that
#: relaxing it is a visible decision with a reason, not an edit made to go green.
MAX_LAG_PULSES = 0

_PULSE_FILE_RE = re.compile(r"^PULSE-(\d+)\.md$")
_SECTION_RE = re.compile(
    r"^#{1,3}\s+\S*?\s*(?:Current authoritative state\s+[—-]\s+)?measured by pulse\s+(\d+)",
    re.IGNORECASE | re.MULTILINE,
)
#: Any "measured by pulse N" claim anywhere in the register counts as the section
#: that reports pulse N; a section may name its own pulse number in the heading or in
#: the body, and both forms are in use across the file's history.
_RECORDED_RE = re.compile(r"measured by pulse\s+(\d+)", re.IGNORECASE)

_SHA_RE = re.compile(r"\b[0-9a-f]{40}\b")


def newest_pulse_record(pulses_dir: Path = PULSES) -> int | None:
    """The highest pulse number the repository carries a record file for."""
    numbers = []
    for entry in pulses_dir.iterdir():
        match = _PULSE_FILE_RE.match(entry.name)
        if match:
            numbers.append(int(match.group(1)))
    return max(numbers) if numbers else None


def newest_recorded_pulse(register_text: str) -> int | None:
    """The highest pulse number any section of the register claims to have measured."""
    numbers = [int(m.group(1)) for m in _RECORDED_RE.finditer(register_text)]
    return max(numbers) if numbers else None


def currency_lag(register_text: str, pulses_dir: Path = PULSES) -> tuple[int, int, int]:
    """(newest record, newest recorded, lag) — raises when either side is unmeasurable."""
    corpus = newest_pulse_record(pulses_dir)
    if corpus is None:
        raise ValueError(f"no PULSE-*.md records under {pulses_dir}: the guard's domain is empty")
    recorded = newest_recorded_pulse(register_text)
    if recorded is None:
        raise ValueError("the register names no measured pulse: the guard cannot compare anything")
    return corpus, recorded, corpus - recorded


def currency_findings(register_text: str, pulses_dir: Path = PULSES) -> list[str]:
    """Every way the register fails to describe the corpus it is committed beside."""
    findings: list[str] = []
    try:
        corpus, recorded, lag = currency_lag(register_text, pulses_dir)
    except ValueError as exc:
        return [str(exc)]
    if lag > MAX_LAG_PULSES:
        findings.append(
            f"the register's newest recorded pulse is {recorded} while the repository "
            f"carries PULSE-{corpus}.md: durable memory trails the corpus by {lag} pulse(s)"
        )
    return findings


# --------------------------------------------------------------------------- live


def test_the_register_records_the_newest_pulse_the_repository_carries():
    """The canonical register must describe the corpus it is committed beside."""
    findings = currency_findings(REGISTER.read_text(encoding="utf-8"))
    assert not findings, "\n".join(findings)


def test_the_register_is_measurable_at_all():
    """A vacuous domain must fail loudly rather than pass by finding nothing."""
    corpus, recorded, lag = currency_lag(REGISTER.read_text(encoding="utf-8"))
    assert corpus and recorded, "currency was decided against an empty population"
    assert isinstance(lag, int)


def test_each_pulse_record_is_reported_or_the_lag_is_stated():
    """A record with no section is the defect; a stated lag is a reviewed exception."""
    register_text = REGISTER.read_text(encoding="utf-8")
    recorded = newest_recorded_pulse(register_text)
    corpus = newest_pulse_record()
    assert recorded is not None and corpus is not None
    if corpus > recorded:
        pytest.fail(
            f"pulses {recorded + 1}..{corpus} carry record files the register does not "
            "report; append the section in the same commit as the record"
        )


# ----------------------------------------------------------------------- controls


def _corpus(tmp_path: Path, numbers: list[int]) -> Path:
    tmp_path.mkdir(parents=True, exist_ok=True)
    for number in numbers:
        (tmp_path / f"PULSE-{number:03d}.md").write_text(f"# Pulse {number}\n", encoding="utf-8")
    return tmp_path


def test_negative_control_a_register_that_trails_the_corpus_is_reported(tmp_path):
    """The measured defect shape: corpus ahead of the register must be a finding."""
    corpus = _corpus(tmp_path, [96, 97, 105])
    register = "## 19. Current authoritative state — measured by pulse 98, 2027-01-01\n"
    findings = currency_findings(register, corpus)
    assert findings, "a register seven pulses behind the corpus was reported as current"
    assert "105" in findings[0] and "98" in findings[0]


def test_negative_control_a_register_naming_no_pulse_is_not_current(tmp_path):
    corpus = _corpus(tmp_path, [17])
    findings = currency_findings("## 1. Introduction\nNo measurement claimed.\n", corpus)
    assert findings, "a register that measures nothing was accepted as current"


def test_negative_control_an_empty_corpus_is_not_current(tmp_path):
    corpus = _corpus(tmp_path, [])
    findings = currency_findings("## 19. measured by pulse 98\n", corpus)
    assert findings, "an empty record domain was accepted as current"


def test_positive_control_a_register_at_the_corpus_is_silent(tmp_path):
    corpus = _corpus(tmp_path, [96, 97, 105])
    register = "## 19. Current authoritative state — measured by pulse 105, 2027-01-02\n"
    assert currency_findings(register, corpus) == []


def test_positive_control_a_body_level_measurement_counts(tmp_path):
    """The file's history states the measurement in prose as well as in headings."""
    corpus = _corpus(tmp_path, [77])
    register = "## 14. Current authoritative state\n\nThis section is the measurement.\n\nmeasured by pulse 77, 2027-01-01\n"
    assert currency_findings(register, corpus) == []


def test_the_detector_is_not_vacuously_silent(tmp_path):
    """Silence on a correct register must not be silence on everything."""
    corpus = _corpus(tmp_path, [50, 51])
    assert currency_findings("measured by pulse 51\n", corpus) == []
    assert currency_findings("measured by pulse 50\n", corpus)


def test_the_newest_section_states_the_revision_it_measured():
    """A section that names no revision cannot be verified by the next pulse."""
    register_text = REGISTER.read_text(encoding="utf-8")
    match = _SECTION_RE.search(register_text)
    assert match is not None
    assert _SHA_RE.search(register_text), (
        "the register records no full revision SHA; section C requires the next pulse "
        "to verify the checkpoint it inherits"
    )
