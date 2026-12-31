"""Pulse 64 — the programme register must be able to receive a pulse.

``docs/programme/ARK-ECOSYSTEM-001-REGISTER.md`` is the programme's durable
memory, and directive section B requires it to be updated at every successful
pulse. Measured at ``main`` ``3716ef77``, it could not be: all 17 open Arkadia
heads appended a section at end-of-file, so #863–#866 composed (they are a
stack) and then **#867 through #879 each conflicted** — 13 consecutive conflicts
on one path. Every head merged cleanly against ``main`` alone, so the defect
existed only in composition and no single pulse could observe it.

A second defect was in the same file: pulses 47, 48 and 52 each authored
``## 13.``, so a cross-reference to "§13" could not identify a measurement.

This guard makes both machine-detectable. It judges the register as it stands,
so it passes on a reconciled tree and fails on the shape that produced it.

Properties, none implied by another:

1. **Heading identifiers are unique**, except a fixed set of duplicates that
   already existed on ``main`` before pulse 64 appended anything. Those are
   pinned to their exact counts, so the set cannot silently grow (a new
   collision) or shrink (a claim that the debt was repaired when it was not).
2. **Each pulse is reported by at most one current-state section**, so a pulse
   that reuses another's number is caught even when the numbers differ.
3. **Every pulse named by a section has a record file**, because a section that
   cites ``pulses/PULSE-n.md`` which does not exist is not a record.
4. **Current-state sections are chronological**, so the log reads in pulse order
   and a misplaced append is visible.

The negative controls below feed the detector the measured pre-reconciliation
shape. Without them a detector that returned no findings for any input would
satisfy every assertion above.
"""

from __future__ import annotations

import collections
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
REGISTER = REPO_ROOT / "docs" / "programme" / "ARK-ECOSYSTEM-001-REGISTER.md"
PULSE_DIR = REPO_ROOT / "docs" / "programme" / "pulses"

# Measured on `main` `3716ef77` before this pulse appended: section numbers that
# earlier parallel appends reused. Left unrepaired because renumbering them
# would rewrite section numbers other pulses chose.
KNOWN_DUPLICATE_HEADINGS = {"0.4": 2, "7": 2, "8": 2}

_HEADING = re.compile(r"^##\s+([0-9]+(?:\.[0-9]+)*)\.?\s+(.*)$", re.M)
_PULSE = re.compile(r"measured by pulse (\d+)")


def headings(text: str) -> list[tuple[str, str]]:
    """Every ``## <number> <title>`` heading, as ``(identifier, title)``."""
    return _HEADING.findall(text)


def duplicate_identifiers(text: str) -> dict[str, int]:
    counts = collections.Counter(identifier for identifier, _ in headings(text))
    return {identifier: count for identifier, count in counts.items() if count > 1}


def current_state_sections(text: str) -> list[tuple[str, int]]:
    """``(heading identifier, pulse number)`` for every measured-state section."""
    sections = []
    for identifier, title in headings(text):
        match = _PULSE.search(title)
        if match:
            sections.append((identifier, int(match.group(1))))
    return sections


def unreported_pulses(text: str) -> list[int]:
    """Pulses named by a section whose record file is absent."""
    return [
        pulse
        for _, pulse in current_state_sections(text)
        if not (PULSE_DIR / f"PULSE-{pulse}.md").exists()
    ]


def repeated_pulses(text: str) -> list[int]:
    counts = collections.Counter(pulse for _, pulse in current_state_sections(text))
    return sorted(pulse for pulse, count in counts.items() if count > 1)


def out_of_order_pulses(text: str) -> list[int]:
    sequence = [pulse for _, pulse in current_state_sections(text)]
    return [pulse for pulse, expected in zip(sequence, sorted(sequence)) if pulse != expected]


def identifier_index(text: str) -> dict[str, list[int]]:
    index: dict[str, list[int]] = collections.defaultdict(list)
    for position, (identifier, _) in enumerate(headings(text)):
        index[identifier].append(position)
    return dict(index)


# --------------------------------------------------------------------------- #
# The register as committed
# --------------------------------------------------------------------------- #

def test_no_new_duplicate_heading_identifiers():
    duplicates = duplicate_identifiers(REGISTER.read_text())
    unexpected = {
        identifier: count
        for identifier, count in duplicates.items()
        if identifier not in KNOWN_DUPLICATE_HEADINGS
    }
    assert not unexpected, (
        "these section numbers are each used by more than one section; give the new "
        f"append a number no earlier pulse claimed: {unexpected}"
    )


def test_known_duplicates_are_exactly_the_measured_set():
    assert duplicate_identifiers(REGISTER.read_text()) == KNOWN_DUPLICATE_HEADINGS


def test_each_pulse_is_reported_by_at_most_one_section():
    assert repeated_pulses(REGISTER.read_text()) == []


def test_every_named_pulse_has_a_record_file():
    assert unreported_pulses(REGISTER.read_text()) == []


def test_current_state_sections_are_chronological():
    assert out_of_order_pulses(REGISTER.read_text()) == []


def test_the_reconciled_headings_are_the_only_ones_reassigned():
    """§13.1 and §16.1 exist because pulses 48 and 52 collided with pulse 47."""
    index = identifier_index(REGISTER.read_text())
    assert "13.1" in index and "16.1" in index
    by_identifier = dict(current_state_sections(REGISTER.read_text()))
    assert by_identifier["13.1"] == 48
    assert by_identifier["16.1"] == 52
    # Exactly one section may claim a bare §13, and it is the first pulse to do so.
    assert by_identifier["13"] == 47
    assert len(index["13"]) == 1


def test_the_reconciliation_names_what_it_changed():
    text = REGISTER.read_text()
    section = text[text.index("## 28. Current authoritative state"):]
    assert "§13.1" in section and "§16.1" in section
    assert "collided with pulse 47" in section
    assert "collided with pulses 47 and 48" in section


# --------------------------------------------------------------------------- #
# Negative controls — the detector must fail on the shape that produced this
# --------------------------------------------------------------------------- #

PRE_RECONCILIATION = """\
## 12. Current authoritative state — measured by pulse 46 (2026-12-29)

body

## 13. Current authoritative state — measured by pulse 47 (2026-12-29)

body

## 13. Current authoritative state — measured by pulse 48 (2026-12-29)

body

## 13. Current authoritative state — measured by pulse 52 (2026-12-29)

body
"""


def test_negative_control_three_pulses_sharing_one_number():
    assert duplicate_identifiers(PRE_RECONCILIATION) == {"13": 3}


def test_negative_control_a_pulse_reported_twice():
    text = """\
## 13. Current authoritative state — measured by pulse 47 (2026-12-29)

body

## 13.1. Current authoritative state — measured by pulse 47 (2026-12-29)

body
"""
    assert duplicate_identifiers(text) == {}
    assert repeated_pulses(text) == [47]


def test_negative_control_a_section_naming_an_absent_record():
    text = """\
## 90. Current authoritative state — measured by pulse 9999 (2026-12-30)

body
"""
    assert unreported_pulses(text) == [9999]


def test_negative_control_an_out_of_order_append():
    text = """\
## 13. Current authoritative state — measured by pulse 47 (2026-12-29)

body

## 14. Current authoritative state — measured by pulse 53 (2026-12-30)

body

## 15. Current authoritative state — measured by pulse 48 (2026-12-29)

body
"""
    assert out_of_order_pulses(text) != []


def test_the_detector_is_not_vacuously_silent():
    """A clean document must produce no findings, or every control above is empty."""
    clean = """\
## 1. Stable section

body

## 13. Current authoritative state — measured by pulse 47 (2026-12-29)

body

## 14. Current authoritative state — measured by pulse 48 (2026-12-29)

body
"""
    assert duplicate_identifiers(clean) == {}
    assert repeated_pulses(clean) == []
    assert unreported_pulses(clean) == []
    assert out_of_order_pulses(clean) == []
