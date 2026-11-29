#!/usr/bin/env python3
"""Decide which repository the hourly portfolio worker acts on next.

`docs/control-plane/openhands/hourly-weaver/2026-11-21-weekly-closure-directive.md`
turns the Hourly Weaver into a three-repository portfolio worker and requires
two artefacts that did not exist: a durable per-repository ledger, and a
deterministic fairness rule ("select the repository with the oldest verified
`last_progress_at` among repositories that have a legal, unblocked task; break
ties Sonata -> FSN -> Arkadia").

Fairness cannot be reconstructed from session memory, so it has to be derived
from something durable. This module is the offline half: it validates the two
committed artefacts and recomputes the selection from them, so a hand edit, a
dropped repository, or an abbreviated SHA fails in CI instead of silently
changing which repository the worker visits.

Two files, deliberately separate:

* ``portfolio-state.json`` is **derived** -- every field is measured from
  GitHub by ``scripts/portfolio_state_refresh.py``. Nothing in it is typed by
  hand, so it cannot drift from the authority that produced it.
* ``portfolio-cursor.json`` is **authored** -- phase, active item, blockers and
  the next legal task are judgements, not measurements.

Mixing the two is what makes a ledger drift: a derived field that a human may
edit has no oracle. Keeping them apart lets ``findings()`` check the derived
file against its own arithmetic (`last_progress_at` must equal the maximum of
the observed activity timestamps) without needing the network.

`last_progress_at` is derived from *repository activity* only, never from
"the worker ran a pulse". A pulse that produced nothing did not progress, and
letting a no-op pulse reset the clock is how a stalled repository is starved
forever -- the exact failure this fairness rule exists to prevent.

"Repository activity" has to mean *push-bearing* activity, which is why the
clock reads `pushed_at` and not a pull request's `updated_at`. GitHub moves
`updated_at` on a comment, a label or a title edit, so a pulse that merely talks
about a repository would reset the very clock the fairness rule reads. Measured
2026-11-27 at `main` `8f746f9e`: PR #741 carried `updated_at`
`2026-11-26T08:37:43Z` against a head commit of `2026-11-25T22:13:53Z` -- 10h24m
of apparent progress whose only cause was the `commented` timeline event at that
exact second (#747: 1h13m, same cause). `pushed_at` cannot be moved that way, so
it is the clock; `latest_open_pull.updated_at` is recorded for a reviewer and is
deliberately not an input.

Usage:
    python scripts/portfolio_state.py --check      # validate, exit 1 on findings
    python scripts/portfolio_state.py --select     # print the next repository
    python scripts/portfolio_state.py --check --verify-live
        # operator-only: also compare the committed ledger with live GitHub

A cursor block is dated (``blocked_at``) and names what is outstanding
(``blocked_ref``), because a bare boolean cannot distinguish a block re-derived
this pulse from one inherited across six hours of missed pulses. The comparison
is **two-sided**: a block displaced from the measurement it is attached to by
more than ``PULSE_BLOCK_MAX_AGE`` in *either* direction is not an attestation of
that measurement. A one-sided age test (only ``derived_at - blocked_at``) read a
block dated in the future as perfectly fresh, so a single clock skew or hand
edit could exclude a repository from the fairness rule permanently and silently
-- the exact failure the dated block was introduced to prevent.

Currency against live GitHub cannot be decided
offline -- a wall-clock check would redden ``main`` for elapsed time no commit
caused -- so ``--verify-live`` measures drift instead, and it stays an operator
command because a repository-scoped CI token cannot read the other two
repositories.

Exit codes: 0 clean, 1 findings, 2 the artefacts are unreadable.
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
HOURLY_DIR = REPO / "docs" / "control-plane" / "openhands" / "hourly-weaver"
STATE_PATH = HOURLY_DIR / "portfolio-state.json"
CURSOR_PATH = HOURLY_DIR / "portfolio-cursor.json"

STATE_SCHEMA = "arkadia.portfolio-state/1.2"
CURSOR_SCHEMA = "arkadia.portfolio-cursor/1.1"

# A block is a claim about the present, so it is dated and must be re-attested
# whenever the ledger is re-measured. Two hours is one cadence plus slack: a
# pulse that re-derives the ledger and inherits an older block reddens the guard
# instead of silently excluding a repository from the fairness rule forever.
PULSE_BLOCK_MAX_AGE = datetime.timedelta(hours=2)

# The authorized repository set, in the directive's tie-break order
# (Sonata -> FSN -> Arkadia). Order is load-bearing: it is the tie-break, so it
# is data rather than a set.
CANONICAL_REPOS: tuple[str, ...] = (
    "Arkadia-Oversoul-Prism/sonata",
    "Arkadia-Oversoul-Prism/family-safety-network",
    "Arkadia-Oversoul-Prism/Arkadia",
)

# An observation is the worker's confidence that the row describes live state.
#
# PARTIAL is distinct from UNKNOWN on purpose. Both refuse the row as a fairness
# input, but they answer different questions: UNKNOWN says "GitHub could not be
# read", PARTIAL says "GitHub was read and one list was too long, so a count is
# a floor". Collapsing them made a truncated count indistinguishable from an
# access failure in the ledger and in ``drift_findings``, so a reviewer could
# not tell a repository the worker cannot see from one it can see too much of --
# and the two need opposite responses (acquire access vs. raise the scan bound).
OBSERVATIONS = ("VERIFIED", "PARTIAL", "UNKNOWN", "BLOCKED")

_SHA = re.compile(r"^[0-9a-f]{40}$")
_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z$")

# ---------------------------------------------------------------------------
# Queue triage: what a non-SUCCESS check is actually evidence about.
#
# An open pull is not "red" or "green". A non-SUCCESS conclusion can mean four
# different things and only one of them is a defect in the tree under review.
# Measured 2026-11-29 on Arkadia's 65 open drafts: 23 carried a non-SUCCESS
# check, but 21 of those were the same external-provider workflow
# (n-atlas-external-beta.yml, a live N-ATLaS call), 1 was a main-only gate whose
# job is *skipped* on a pull (runtime-revision-identity.yml), and exactly 1 was
# a repository gate (mie-android-build.yml, already owned by #719). Reading "23
# red" as 23 branch defects overstates the work by roughly 23x, and a classifier
# that counts SKIPPED as a failure manufactures an alarm out of correct
# behaviour -- the same polarity defect the gate-2 marker oracle was repaired
# for. Classifying the *cause* is what makes the queue triageable.
# ---------------------------------------------------------------------------

# Workflows whose failure is evidence about a live external provider, not about
# the branch under test. A failure here is not attributable to the pull. Adding
# a name is a claim: it must be measured (the failing run's ``path``) before it
# is listed, and the evidence is recorded with the change.
EXTERNAL_PROVIDER_WORKFLOWS = frozenset({
    ".github/workflows/n-atlas-external-beta.yml",
})

# Conclusions that are not a failure of anything: the job either passed or was
# deliberately not run (a main-only gate on a pull request is correctly skipped).
NOT_A_FAILURE_CONCLUSIONS = frozenset({"success", "skipped", "neutral"})
# Conclusions that stopped before producing a verdict. They block nothing on
# their own, but they are recorded so a queue is never called green on them.
INCONCLUSIVE_CONCLUSIONS = frozenset({"cancelled", "timed_out", "stale", "action_required"})

# One pull's verdict, in precedence order. REPOSITORY_GATE and UNKNOWN are the
# only two that a worker can act on or must resolve; the rest are recorded.
QUEUE_VERDICTS = (
    "REPOSITORY_GATE",
    "UNKNOWN",
    "EXTERNAL_PROVIDER",
    "INCONCLUSIVE",
    "NOT_A_FAILURE",
    "PASSED",
    "NO_CHECKS",
)


def classify_check(conclusion: str | None, workflow_path: str | None) -> str:
    """One check's verdict. Pure: no network, no clock, no side effects."""
    value = (conclusion or "").strip().lower()
    if value in NOT_A_FAILURE_CONCLUSIONS:
        return "PASSED" if value == "success" else "NOT_A_FAILURE"
    if value in INCONCLUSIVE_CONCLUSIONS:
        return "INCONCLUSIVE"
    if workflow_path in EXTERNAL_PROVIDER_WORKFLOWS:
        return "EXTERNAL_PROVIDER"
    if workflow_path:
        return "REPOSITORY_GATE"
    # A failure whose workflow could not be resolved is not evidence either way.
    return "UNKNOWN"


def classify_pull(checks: list[dict]) -> dict:
    """Aggregate one pull's checks into a verdict plus its blocking set.

    ``checks`` is a sequence of mappings with ``conclusion`` and
    ``workflow_path`` (``None`` when the run behind the check could not be
    resolved). ``attributable`` is true only for a REPOSITORY_GATE, i.e. a
    failure of a repository workflow that is not a declared external provider.
    """
    if not checks:
        return {"verdict": "NO_CHECKS", "counts": {}, "blocking": [], "attributable": False}

    verdicts = [classify_check(c.get("conclusion"), c.get("workflow_path")) for c in checks]
    counts: dict[str, int] = {}
    for verdict in verdicts:
        counts[verdict] = counts.get(verdict, 0) + 1

    # Precedence: an attributable defect outranks an unresolved check, which
    # outranks a provider failure, and so on. The first class present wins.
    selected = next(candidate for candidate in QUEUE_VERDICTS if candidate in counts)
    blocking = [
        {"name": check.get("name"), "conclusion": check.get("conclusion"),
         "workflow_path": check.get("workflow_path")}
        for check, check_verdict in zip(checks, verdicts)
        if check_verdict in ("REPOSITORY_GATE", "UNKNOWN")
    ]
    return {
        "verdict": selected,
        "counts": counts,
        "blocking": blocking,
        "attributable": counts.get("REPOSITORY_GATE", 0) > 0,
    }


def parse_iso(value: str) -> datetime.datetime:
    """Parse a GitHub UTC timestamp, with or without fractional seconds."""
    parsed = datetime.datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=datetime.timezone.utc)


def last_progress_at(row: dict) -> str | None:
    """The verified progress timestamp: the latest *push-bearing* activity.

    Only measured activity counts. A cursor's ``last_pulse_at`` is deliberately
    excluded -- see the module docstring.

    ``latest_open_pull.updated_at`` is excluded as well, and that exclusion is
    the point: GitHub advances it on a comment, so including it lets a
    conversation reset a repository's fairness clock (measured on #741 and
    #747 -- see the module docstring). ``pushed_at`` is the widest push-bearing
    signal available without one request per open pull.
    """
    candidates = []
    if row.get("head_committed_at"):
        candidates.append(row["head_committed_at"])
    if row.get("pushed_at"):
        candidates.append(row["pushed_at"])
    if not candidates:
        return None
    return max(candidates, key=parse_iso)


def _hours(delta: datetime.timedelta) -> str:
    total = int(abs(delta.total_seconds()))
    return f"{total // 3600}h{total % 3600 // 60:02d}m"


def cursor_rows(cursor: dict) -> dict[str, dict]:
    return {
        row["repository"]: row
        for row in cursor.get("repositories", [])
        if isinstance(row, dict) and isinstance(row.get("repository"), str)
    }


def select_next(state: dict, cursor: dict) -> dict:
    """The deterministic next repository, or an explicit refusal.

    A row is a candidate only when it was VERIFIED and the cursor does not
    declare it blocked with a legal task outstanding. Everything else is
    reported by name, so a refusal is auditable rather than silent.
    """
    rows = {row["repository"]: row for row in state.get("repositories", [])}
    authored = cursor_rows(cursor)
    eligible: list[tuple[datetime.datetime, int, str]] = []
    skipped: list[str] = []
    stale_blocks: list[str] = []
    derived = state.get("derived_at")
    measured = parse_iso(derived) if isinstance(derived, str) else None

    for index, name in enumerate(CANONICAL_REPOS):
        row = rows.get(name)
        if row is None:
            skipped.append(f"{name}: absent from the ledger")
            continue
        if row.get("observation") != "VERIFIED":
            observation = row.get("observation")
            detail = (row.get("detail") or "no detail").strip()
            if observation == "PARTIAL":
                # A floor is not a count: the row was measured, but not to the
                # resolution the fairness comparison needs.
                skipped.append(
                    f"{name}: observation is PARTIAL ({detail}); a truncated "
                    f"measurement cannot support a fairness decision"
                )
            else:
                skipped.append(f"{name}: observation is {observation} ({detail})")
            continue
        entry = authored.get(name)
        if entry is None:
            skipped.append(f"{name}: no cursor row")
            continue
        if entry.get("blocked"):
            at = entry.get("blocked_at")
            reference = (entry.get("blocked_ref") or "no reference recorded").strip()
            line = f"{name}: blocked at {at if isinstance(at, str) else 'an unrecorded time'} ({reference})"
            if measured is not None and isinstance(at, str) and _ISO.match(at):
                offset = parse_iso(at) - measured
                if abs(offset) > PULSE_BLOCK_MAX_AGE:
                    side = "after" if offset > datetime.timedelta(0) else "before"
                    line += (
                        f" -- STALE: declared {_hours(offset)} {side} the measurement "
                        f"at {derived}; re-derive it"
                    )
                    stale_blocks.append(line)
            skipped.append(line)
            continue
        if not (entry.get("next_legal_task") or "").strip():
            skipped.append(f"{name}: no legal task recorded")
            continue
        progress = row.get("last_progress_at")
        if not progress:
            skipped.append(f"{name}: no verified progress timestamp")
            continue
        eligible.append((parse_iso(progress), index, name))

    if not eligible:
        return {
            "repository": None,
            "reason": "no eligible repository: " + "; ".join(skipped),
            "skipped": skipped,
            "stale_blocks": stale_blocks,
        }

    eligible.sort()
    stamp, _, name = eligible[0]
    return {
        "repository": name,
        "reason": (
            f"oldest verified last_progress_at among {len(eligible)} unblocked "
            f"repositories of {len(CANONICAL_REPOS)} ({stamp.strftime('%Y-%m-%dT%H:%M:%SZ')}); "
            f"{len(skipped)} excluded -- see skipped, each with the date and reference of its "
            f"block; tie-break order Sonata -> FSN -> Arkadia"
        ),
        "skipped": skipped,
        "stale_blocks": stale_blocks,
    }


def _check_row(row: dict) -> list[str]:
    problems: list[str] = []
    name = row.get("repository", "<unnamed>")
    for field, kind in (
        ("default_branch", str),
        ("head_sha", (str, type(None))),
        ("head_committed_at", (str, type(None))),
        ("pushed_at", (str, type(None))),
        ("open_pulls", int),
        ("open_issues", int),
        ("latest_open_pull", (dict, type(None))),
        ("last_progress_at", (str, type(None))),
        ("observation", str),
        ("detail", str),
    ):
        if not isinstance(row.get(field), kind):
            problems.append(f"{name}: field {field!r} missing or wrong type")
    if row.get("observation") not in OBSERVATIONS:
        problems.append(
            f"{name}: observation {row.get('observation')!r} not in {OBSERVATIONS}"
        )
    sha = row.get("head_sha")
    if sha is not None and not (isinstance(sha, str) and _SHA.match(sha)):
        problems.append(
            f"{name}: head_sha must be a full 40-character sha, got {sha!r}"
        )
    for field in ("head_committed_at", "pushed_at", "last_progress_at"):
        value = row.get(field)
        if value is not None and not (isinstance(value, str) and _ISO.match(value)):
            problems.append(f"{name}: {field} must be UTC ISO-8601 ending in Z")
    latest = row.get("latest_open_pull")
    if isinstance(latest, dict):
        if not isinstance(latest.get("number"), int):
            problems.append(f"{name}: latest_open_pull.number must be an int")
        # Descriptive only: recorded so a reviewer can see which pull was
        # touched, never an input to the fairness clock (see last_progress_at).
        updated = latest.get("updated_at")
        if not (isinstance(updated, str) and _ISO.match(updated)):
            problems.append(f"{name}: latest_open_pull.updated_at must be UTC ISO-8601")
    if row.get("observation") in ("VERIFIED", "PARTIAL"):
        # A "verified" row with no head is the shape a hardcoded `main` produces
        # for a repository whose default branch is something else. `pushed_at`
        # belongs in this list because it is the fairness clock's only input.
        # PARTIAL is held to the same standard: truncation happens *after* the
        # head and push are read, so those fields were measured and must be
        # present. A PARTIAL row that cannot name them is not a truncated read,
        # it is an unmeasured one wearing a truncation label.
        for field in ("default_branch", "head_sha", "head_committed_at", "pushed_at"):
            if not row.get(field):
                problems.append(
                    f"{name}: observation is {row.get('observation')} but {field} is empty"
                )
    if row.get("observation") == "PARTIAL" and not (row.get("detail") or "").strip():
        problems.append(
            f"{name}: observation is PARTIAL but detail is empty; a truncation "
            f"must name what was truncated"
        )
    for field in ("open_pulls", "open_issues"):
        value = row.get(field)
        if isinstance(value, int) and value < 0:
            problems.append(f"{name}: {field} cannot be negative")
    # The fairness input must be the arithmetic result, not a typed value.
    expected = last_progress_at(row)
    if row.get("last_progress_at") != expected:
        problems.append(
            f"{name}: last_progress_at {row.get('last_progress_at')!r} is not the "
            f"maximum observed activity {expected!r}"
        )
    return problems


def findings(state: dict, cursor: dict) -> list[str]:
    """Every reason the committed artefacts do not support the selection."""
    problems: list[str] = []

    if state.get("schema") != STATE_SCHEMA:
        problems.append(f"state schema is {state.get('schema')!r}, expected {STATE_SCHEMA!r}")
    if not (isinstance(state.get("derived_at"), str) and _ISO.match(state["derived_at"])):
        problems.append("state derived_at must be UTC ISO-8601 ending in Z")

    rows = state.get("repositories")
    if not isinstance(rows, list):
        problems.append("state repositories must be a list")
        return problems
    names = [row.get("repository") for row in rows if isinstance(row, dict)]
    for name in CANONICAL_REPOS:
        if name not in names:
            problems.append(f"state is missing the canonical repository {name}")
    for name in names:
        if name not in CANONICAL_REPOS:
            problems.append(f"state carries a non-canonical repository {name!r}")
    if len(names) != len(set(names)):
        problems.append("state repeats a repository")
    for row in rows:
        if isinstance(row, dict):
            problems.extend(_check_row(row))

    if cursor.get("schema") != CURSOR_SCHEMA:
        problems.append(
            f"cursor schema is {cursor.get('schema')!r}, expected {CURSOR_SCHEMA!r}"
        )
    authored = cursor.get("repositories")
    if not isinstance(authored, list):
        problems.append("cursor repositories must be a list")
        return problems
    seen = set()
    for entry in authored:
        if not isinstance(entry, dict):
            problems.append("cursor carries a non-object row")
            continue
        name = entry.get("repository")
        if name not in CANONICAL_REPOS:
            problems.append(f"cursor names a non-canonical repository {name!r}")
            continue
        if name in seen:
            problems.append(f"cursor repeats {name}")
        seen.add(name)
        for field in ("phase", "next_legal_task"):
            if not isinstance(entry.get(field), str):
                problems.append(f"cursor {name}: field {field!r} must be a string")
        if not isinstance(entry.get("blocked"), bool):
            problems.append(f"cursor {name}: field 'blocked' must be a bool")
        if not isinstance(entry.get("blockers"), list):
            problems.append(f"cursor {name}: field 'blockers' must be a list")
        pulse = entry.get("last_pulse_at")
        if pulse is not None and not (isinstance(pulse, str) and _ISO.match(pulse)):
            problems.append(f"cursor {name}: last_pulse_at must be UTC ISO-8601")
        problems.extend(_block_problems(entry, state.get("derived_at")))
    for name in CANONICAL_REPOS:
        if name not in seen:
            problems.append(f"cursor is missing the canonical repository {name}")

    recorded = state.get("selection") or {}
    recomputed = select_next(state, cursor)
    if recorded.get("repository") != recomputed["repository"]:
        problems.append(
            f"recorded selection {recorded.get('repository')!r} is not the "
            f"recomputed selection {recomputed['repository']!r}"
        )
    # The exclusion lists are the audit trail for the winner, so they are judged
    # too. A state file derived *before* its cursor was re-attested keeps the old
    # block dates and STALE suffixes while the winner still matches, and a guard
    # that only compares the winner reports nothing -- measured on this branch's
    # own head, where the state claimed both blocks were stale while the cursor in
    # the same commit carried the fresh dates.
    for field in ("skipped", "stale_blocks"):
        wanted = recomputed[field]
        given = recorded.get(field)
        if given == wanted:
            continue
        # Counts can match while the entries differ (a re-attested block keeps the
        # same number of exclusions and changes their dates), so name an entry that
        # the recomputation carries and the record does not.
        if not isinstance(given, list):
            detail = "the field is absent or not a list"
        else:
            extra = next((item for item in wanted if item not in given), None)
            detail = f"{len(given)} recorded, {len(wanted)} recomputed"
            if extra is not None:
                detail += f"; recomputed only: {extra[:140]!r}"
        problems.append(
            f"recorded selection {field} disagrees with the recomputation ({detail}); "
            f"the state was derived from a different cursor, so re-derive the state "
            f"after editing the cursor"
        )
    return problems


def _block_problems(entry: dict, derived_at: str | None) -> list[str]:
    """A block is a dated claim, not a permanent flag.

    The cursor used to carry a bare boolean, so a pulse that refused a repository
    "for this pulse only" excluded it from the fairness rule indefinitely -- the
    prose saying so was the only record, and nothing could tell a re-derived
    block from one inherited across six hours of missed pulses. A block now
    names when it was made and what is outstanding, and one displaced from the
    measurement it is attached to by more than ``PULSE_BLOCK_MAX_AGE`` in either
    direction is reported instead of silently winning the selection. The
    direction matters: a block dated *after* its measurement is as unattested as
    an old one, and the one-sided age test treated it as fresh forever.
    """
    name = entry.get("repository", "<unnamed>")
    at = entry.get("blocked_at")
    reference = entry.get("blocked_ref")
    problems: list[str] = []
    if entry.get("blocked") is True:
        if not (isinstance(at, str) and _ISO.match(at)):
            problems.append(
                f"cursor {name}: blocked but blocked_at is not UTC ISO-8601"
            )
        if not (isinstance(reference, str) and reference.strip()):
            problems.append(f"cursor {name}: blocked but blocked_ref is empty")
        if (
            isinstance(derived_at, str)
            and _ISO.match(derived_at)
            and isinstance(at, str)
            and _ISO.match(at)
            and abs(parse_iso(derived_at) - parse_iso(at)) > PULSE_BLOCK_MAX_AGE
        ):
            problems.append(
                f"cursor {name}: block declared at {at} is displaced from the "
                f"measurement at {derived_at} by more than "
                f"{_hours(PULSE_BLOCK_MAX_AGE)}; re-derive it instead of inheriting it"
            )
    elif at is not None or reference is not None:
        problems.append(
            f"cursor {name}: not blocked but blocked_at/blocked_ref are set"
        )
    return problems


def drift_findings(state: dict, live_rows: list[dict]) -> list[str]:
    """The ledger is stale when live GitHub disagrees with what it recorded.

    This is the only currency check the artefact can carry. A wall-clock age
    check was rejected: it would redden ``main`` for elapsed time that no commit
    caused, and a repository-scoped ``GITHUB_TOKEN`` cannot read the other two
    repositories, so the gate could not run it either. Drift is measured
    against the same fields the fairness clock is built from, so a ledger that
    would pick the wrong repository is exactly the ledger this reports.
    """
    recorded = {
        row.get("repository"): row
        for row in state.get("repositories", [])
        if isinstance(row, dict)
    }
    problems: list[str] = []
    for live in live_rows:
        name = live.get("repository")
        row = recorded.get(name)
        if row is None:
            problems.append(f"live read produced {name!r}, which the ledger has no row for")
            continue
        if live.get("observation") != "VERIFIED":
            # Two different reasons, two different responses. A truncated live
            # read means the scan bound is too low for the repository's current
            # activity; an UNKNOWN live read means the credential or the network
            # failed. Reporting both as "drift is unprovable" hid that choice.
            if live.get("observation") == "PARTIAL":
                problems.append(
                    f"{name}: live observation is PARTIAL "
                    f"({live.get('detail') or 'no detail'}); the live read was "
                    f"truncated, so drift is unprovable -- raise the scan bound "
                    f"rather than re-reading"
                )
            else:
                problems.append(
                    f"{name}: live observation is {live.get('observation')}"
                    f" ({live.get('detail') or 'no detail'}); drift is unprovable"
                )
            continue
        if row.get("observation") != "VERIFIED":
            problems.append(
                f"{name}: ledger recorded {row.get('observation')} but the live read succeeded"
            )
            continue
        for field in ("default_branch", "head_sha", "pushed_at", "open_pulls", "open_issues"):
            if row.get(field) != live.get(field):
                problems.append(
                    f"{name}: {field} recorded {row.get(field)!r} but live is "
                    f"{live.get(field)!r}; the ledger is stale"
                )
        if row.get("last_progress_at") != live.get("last_progress_at"):
            problems.append(
                f"{name}: last_progress_at recorded {row.get('last_progress_at')!r} "
                f"but live is {live.get('last_progress_at')!r}; the ledger is stale"
            )
    return problems


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _live_problems(state: dict) -> list[str]:
    """Re-read all three repositories and compare them with the ledger.

    Operator-only. The cross-repository read needs a token that can see all
    three repositories, which a repository-scoped CI ``GITHUB_TOKEN`` cannot
    (the gate would be permanently red), so this is deliberately not wired into
    ``.github/workflows/portfolio-state.yml``.
    """
    import portfolio_state_refresh

    token = portfolio_state_refresh._token()
    if not token:
        return ["VERIFY-LIVE UNPROVABLE: no GH_TOKEN/GITHUB_TOKEN in the environment"]
    live = [portfolio_state_refresh.observe(name, token=token) for name in CANONICAL_REPOS]
    return drift_findings(state, live)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="validate the artefacts")
    parser.add_argument("--select", action="store_true", help="print the next repository")
    parser.add_argument(
        "--verify-live",
        action="store_true",
        help="compare the committed ledger with live GitHub (needs a three-repository token)",
    )
    parser.add_argument("--state", type=Path, default=STATE_PATH)
    parser.add_argument("--cursor", type=Path, default=CURSOR_PATH)
    args = parser.parse_args(argv)

    try:
        state = load(args.state)
        cursor = load(args.cursor)
    except (OSError, ValueError) as exc:
        print(f"UNREADABLE: {exc}", file=sys.stderr)
        return 2

    selection = select_next(state, cursor)
    if args.select or not (args.check or args.verify_live):
        print(json.dumps(selection, indent=2))
    if args.check or args.verify_live:
        problems = findings(state, cursor)
        if args.verify_live:
            problems.extend(_live_problems(state))
        if problems:
            for problem in problems:
                print(f"FINDING {problem}")
            return 1
        print(
            "portfolio state PASS "
            f"({len(state['repositories'])} repositories, next: {selection['repository']})"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
