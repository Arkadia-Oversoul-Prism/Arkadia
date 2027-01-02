"""Derive, and check, the currency of the programme register.

Directive section B requires one canonical programme register, persisted in the
Arkadia repository and updated at every successful pulse. Measured at ``main``
``c49f6e6d``: ``docs/programme/pulses/`` carries records through ``PULSE-105``
while the register's newest state section still reads ``measured by pulse 98``.
Seven successful pulses therefore landed with no register section, and nothing
noticed -- because the register's structure guard asks one direction only,
*register -> record* (``every named pulse has a record file``). It never asks
*record -> register*, which is the direction in which the durable memory had
silently stopped being current.

``reported_pulses`` accepts both forms a section title may use::

    measured by pulse 98                  -> {98}
    measured by pulses 99-105             -> {99, ..., 105}

The range form is load-bearing. A pulse that reconstructs several missed
records in one append cannot restate seven singular claims without also
authoring seven sections, and seven sections is what the register cannot
compose (every head appends, so every append conflicts with every sibling).

The invariant is stated over the *frontier*: no pulse record newer than the
newest pulse the register reports may be unreported. Older gaps are prior debt
and are not this check's subject -- only the frontier is what a pulse is
required to keep current.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
REGISTER = REPO_ROOT / "docs" / "programme" / "ARK-ECOSYSTEM-001-REGISTER.md"
PULSE_DIR = REPO_ROOT / "docs" / "programme" / "pulses"

#: `measured by pulse 98` -- a singular claim about exactly one pulse.
_SINGULAR = re.compile(r"measured by pulses?\s+(\d+)")

#: `measured by pulses 99-105` -- a claim about a closed range, inclusive.
_RANGE = re.compile(r"measured by pulses?\s+(\d+)\s*(?:-|\u2013|\u2014|\.\.|to)\s*(\d+)")

_RECORD = re.compile(r"^PULSE-(\d+)\.md$")
_TITLE = re.compile(r"^#\s*(.*)$")


def reported_pulses(text: str) -> set[int]:
    """Every pulse number a register section title claims to have measured."""
    reported: set[int] = set()
    for start, end in _RANGE.findall(text):
        low, high = int(start), int(end)
        if low <= high:
            reported.update(range(low, high + 1))
        else:
            reported.update((low, high))
    for single in _SINGULAR.findall(text):
        reported.add(int(single))
    return reported


def record_pulses(pulse_dir: Path = PULSE_DIR) -> dict[int, str]:
    """Every pulse record in the tree, as ``{number: title}``, ordered by number."""
    records: dict[int, str] = {}
    if not pulse_dir.is_dir():
        return records
    for path in pulse_dir.iterdir():
        match = _RECORD.match(path.name)
        if not match:
            continue
        title = ""
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            heading = _TITLE.match(line.strip())
            if heading and heading.group(1).strip():
                title = heading.group(1).strip()
                break
        records[int(match.group(1))] = title
    return dict(sorted(records.items()))


def frontier(reported: set[int]) -> int:
    """The newest pulse the register claims to have measured."""
    return max(reported) if reported else 0


def unreported_beyond_frontier(
    reported: set[int], records: dict[int, str]
) -> list[int]:
    """Pulse records newer than the frontier that the register never reports.

    Empty means the register is current. Older unreported records are not
    returned: the frontier, not the whole history, is what a pulse owes.
    """
    edge = frontier(reported)
    return sorted(p for p in records if p > edge and p not in reported)


def check(register: Path = REGISTER, pulse_dir: Path = PULSE_DIR) -> list[int]:
    """The unreported records newer than the register's frontier, for a tree."""
    text = register.read_text(encoding="utf-8")
    return unreported_beyond_frontier(reported_pulses(text), record_pulses(pulse_dir))


def _derive(register: Path, pulse_dir: Path) -> str:
    records = record_pulses(pulse_dir)
    reported = reported_pulses(register.read_text(encoding="utf-8"))
    edge = frontier(reported)
    rows = ["| pulse | record | title |", "| ---: | --- | --- |"]
    for number in unreported_beyond_frontier(reported, records):
        title = records[number].replace("|", r"\|")
        rows.append(f"| {number} | `pulses/PULSE-{number}.md` | {title} |")
    header = f"register frontier: {edge}\nrecords present: {max(records) if records else 0}\n"
    return header + "\n".join(rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else "")
    parser.add_argument("--register", type=Path, default=REGISTER)
    parser.add_argument("--pulse-dir", type=Path, default=PULSE_DIR)
    parser.add_argument(
        "--check",
        action="store_true",
        help="exit 1 when a pulse record newer than the register frontier is unreported",
    )
    parser.add_argument(
        "--derive",
        action="store_true",
        help="print the unreported records as a markdown table",
    )
    args = parser.parse_args(argv)

    if args.derive:
        print(_derive(args.register, args.pulse_dir))
        return 0

    outstanding = check(args.register, args.pulse_dir)
    if outstanding:
        print(
            "the register is behind the tree: unreported pulse records "
            + ", ".join(str(p) for p in outstanding),
            file=sys.stderr,
        )
        return 1
    if args.check:
        print("register is current")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
