"""The operational runbook is bound to the service it describes.

``docs/operations/PLATFORM-ADAPTER-RUNBOOK.md`` is the operational half of acceptance
gate G8. Prose drifts: a route gets renamed, a procedure stops describing what the
service does, and the document stays confidently wrong while an operator follows it
during an incident. Three bindings prevent that, and each one is asserted here:

* every ``/api/platform/v1/...`` path the runbook names is published by the live route
  table;
* the runbook and ``scripts/platform_recovery_drill.py`` name exactly the same set of
  procedures, in both directions;
* the drill actually passes, so a procedure is *executed* rather than asserted.

The route comparison normalises ``{...}`` on **both** sides. A parameter name is display
copy, not contract, so comparing them literally would report drift where only the label
differs -- and a one-way normalisation would manufacture a match for a path that does
not exist.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
RUNBOOK = REPO_ROOT / "docs" / "operations" / "PLATFORM-ADAPTER-RUNBOOK.md"

PLATFORM = "/api/platform/v1"

#: A platform path mentioned in the runbook. The character class excludes prose
#: punctuation, so a path embedded in a sentence or a table cell is read whole.
_PATH_RE = re.compile(r"/api/platform/v1[/A-Za-z0-9_{}-]*")

_PROCEDURE_RE = re.compile(r"^###\s+(R-\d+)\s+\u2014\s+(.+)$", re.MULTILINE)


def _normalised(path: str) -> str:
    """One route identity, with every parameter placeholder spelled the same."""
    return re.sub(r"\{[^}]*\}", "{}", path.rstrip("/"))


def _live_routes() -> set:
    from solspire.platform_workspace_router import router

    return {_normalised(route.path) for route in router.routes}


def _documented_paths(text: str) -> set:
    """Every *operation* path the runbook names.

    The bare prefix is a namespace, not an operation, so it is excluded here rather
    than being excused in the assertion: a runbook that names only the prefix has
    named no operation, and ``test_the_route_extraction_is_not_trivially_empty``
    would then report that.
    """
    found = {
        match.group(0).rstrip(".,;:)")
        for match in _PATH_RE.finditer(text)
    }
    return {path for path in found if path.rstrip("/") != PLATFORM}


def _documented_procedures(text: str) -> dict:
    return {match.group(1): match.group(2).strip() for match in _PROCEDURE_RE.finditer(text)}


def _drill_procedures() -> dict:
    import sys

    scripts = str(REPO_ROOT / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import platform_recovery_drill

    return {procedure.identifier: procedure.title
            for procedure in platform_recovery_drill.PROCEDURES}


@pytest.fixture(scope="module")
def runbook_text() -> str:
    assert RUNBOOK.exists(), f"the runbook is missing: {RUNBOOK}"
    return RUNBOOK.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Bindings
# ---------------------------------------------------------------------------

def test_the_runbook_names_only_published_routes(runbook_text):
    """A documented operation that does not exist is an incident-time trap."""
    live = _live_routes()
    documented = _documented_paths(runbook_text)
    assert documented, "the runbook names no platform path; the extractor is broken"
    unpublished = sorted(path for path in documented if _normalised(path) not in live)
    assert unpublished == [], (
        f"the runbook documents platform paths the service does not publish: {unpublished}"
    )


def test_the_route_extraction_is_not_trivially_empty(runbook_text):
    """A detector that finds nothing cannot report drift."""
    assert len(_documented_paths(runbook_text)) >= 10


def test_every_documented_procedure_is_executed(runbook_text):
    """A procedure the drill does not run is prose, not a recovery path."""
    documented = set(_documented_procedures(runbook_text))
    executed = set(_drill_procedures())
    assert documented, "the runbook documents no procedure"
    assert documented - executed == set(), (
        f"documented but not executed by the drill: {sorted(documented - executed)}"
    )


def test_every_executed_procedure_is_documented(runbook_text):
    """A drill step an operator cannot look up is a hidden capability."""
    documented = set(_documented_procedures(runbook_text))
    executed = set(_drill_procedures())
    assert executed - documented == set(), (
        f"executed by the drill but absent from the runbook: {sorted(executed - documented)}"
    )


def test_the_drill_passes():
    """The procedures are executed, not described."""
    import sys

    scripts = str(REPO_ROOT / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import platform_recovery_drill

    report = platform_recovery_drill.drill()
    failed = [item for item in report["procedures"] if item["verdict"] != "PASS"]
    assert report["verdict"] == "PASS", (
        f"the recovery drill did not pass: {report.get('reason')} {failed}"
    )
    assert len(report["procedures"]) == len(platform_recovery_drill.PROCEDURES)


# ---------------------------------------------------------------------------
# Negative and positive controls
# ---------------------------------------------------------------------------

def test_a_documented_path_the_service_does_not_publish_is_reported():
    """Negative control: an invented operation must be caught, not normalised away."""
    invented = (
        "POST /api/platform/v1/organisation-workspaces/{workspace_id}"
        "/members/{membership_id}/restore-membership"
    )
    documented = _documented_paths(invented)
    live = _live_routes()
    assert documented, "the extractor missed a path in isolation"
    assert sorted(path for path in documented if _normalised(path) not in live) != []


def test_a_procedure_only_the_runbook_knows_is_reported(runbook_text):
    """Negative control: a procedure the drill does not run must be caught."""
    synthetic = runbook_text + "\n### R-99 \u2014 A procedure nobody executes\n\nNothing.\n"
    documented = set(_documented_procedures(synthetic))
    assert documented - set(_drill_procedures()) == {"R-99"}


def test_a_procedure_only_the_drill_knows_is_reported(runbook_text):
    """Negative control: a drill step with no runbook entry must be caught."""
    documented = set(_documented_procedures(runbook_text))
    executed = set(_drill_procedures()) | {"R-98"}
    assert executed - documented == {"R-98"}


def test_parameter_names_are_not_part_of_route_identity():
    """Positive control: a page-local parameter name is not drift."""
    live = _live_routes()
    assert _normalised(f"{PLATFORM}/organisation-workspaces/{{id}}") in live
    assert _normalised(f"{PLATFORM}/organisation-workspaces/{{workspace_id}}") in live


def test_a_one_way_prefix_strip_cannot_manufacture_a_match():
    """Positive control: an /api-prefixed twin of a bare route is a different route."""
    live = _live_routes()
    assert f"{PLATFORM}/solspire/projects" not in live
    assert _normalised(f"{PLATFORM}/solspire/projects") not in live
