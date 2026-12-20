"""Project lifecycle contract — rename, archive, restore, delete.

The canonical handlers were complete and owner-gated before this change
(`PUT /solspire/projects/{id}`, `/archive`, `/restore`, `DELETE` in
`solspire/console_router.py`), but the console exposed none of them: a project
could be created and opened, never renamed, archived, or removed. The capability
was UNSURFACED, not absent — the same shape as read-aloud.

This guard pins the properties that make the surface safe rather than merely
present:

1. Every action calls a path that the canonical router actually serves, derived
   from the live app rather than restated.
2. Delete is presented as the soft delete it is. The handler answers
   `recoverable: true`, so copy that promises erasure would be a lie — and a
   confirmation that is not required would make a consequential action one click
   deep.
3. Archive and delete are distinct actions, because the backend models them as
   distinct states.
4. A failed mutation is reported, not swallowed into an optimistic success.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "web" / "arkadia_console" / "src"
PANEL = SRC / "components" / "projects" / "ProjectLifecyclePanel.tsx"
ENDPOINTS = SRC / "lib" / "endpoints.ts"
PAGE = SRC / "pages" / "ProjectsPage.tsx"
ROUTER = ROOT / "solspire" / "console_router.py"


# ---------------------------------------------------------------------------
# Detectors
# ---------------------------------------------------------------------------


def _jsx_opening_tags(text: str, name: str) -> list[str]:
    """Every ``<name …>`` opening tag, balanced on braces.

    A regex to the first ``>`` truncates at the arrow in ``onClick={() => …}``,
    and requiring a newline misses a single-line control. Both shapes occur, so
    the tag is scanned with brace depth instead.
    """
    tags: list[str] = []
    for match in re.finditer(rf"<{name}\b", text):
        depth = 0
        for i in range(match.end(), len(text)):
            char = text[i]
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
            elif char == ">" and depth == 0:
                tags.append(text[match.start() : i + 1])
                break
    return tags


def _calls_endpoint_helper(text: str, helper: str) -> bool:
    """True when the panel reaches the backend through a registry helper."""
    return bool(re.search(rf"\b{re.escape(helper)}\(", text))


def _delete_requires_a_typed_confirmation(text: str) -> bool:
    """True when the delete button is gated on a typed match, not a bare click.

    The gate must be *in the disabled condition of the delete button*: a
    confirmation input that does not gate the action is decoration.
    """
    for tag in _jsx_opening_tags(text, "button"):
        if 'data-testid="project-delete"' not in tag:
            continue
        gate = re.search(r"disabled=\{([^}]*)\}", tag)
        return bool(gate and "confirmMatches" in gate.group(1))
    return False


def _confirmation_compares_against_the_project_name(text: str) -> bool:
    """True when the typed confirmation is compared to the project's own name."""
    return bool(
        re.search(
            r"confirmName\.trim\(\)\s*===\s*\(project\.name\s*\?\?\s*\"\"\)\.trim\(\)", text
        )
    )


def _reports_failures(text: str) -> bool:
    """True when a rejected mutation surfaces to the reader."""
    return bool(re.search(r"setError\(", text)) and bool(
        re.search(r"data-testid=\"project-lifecycle-error\"", text)
    )


def _distinguishes_archive_from_delete(text: str) -> bool:
    """True when archive/restore and delete are separate controls and paths."""
    return (
        'data-testid="project-archive"' in text
        and 'data-testid="project-restore"' in text
        and 'data-testid="project-delete"' in text
        and "solspireProjectArchive(" in text
        and "solspireProjectRestore(" in text
    )


def _declares_soft_delete(text: str) -> bool:
    """True when the copy states the record is kept rather than erased."""
    return "recoverable" in text.lower() or "kept" in text.lower()


def _router_serves(method: str, path: str) -> bool:
    """True when the canonical app serves *method path*.

    The app includes several routers lazily, so ``app.routes`` does not flatten
    to a full path list — the OpenAPI document is the served contract.
    """
    from api.main import app

    return method.lower() in app.openapi()["paths"].get(path, {})


# ---------------------------------------------------------------------------
# 1. The actions reach real handlers
# ---------------------------------------------------------------------------


def test_lifecycle_paths_are_served_by_the_canonical_router():
    for method, path in (
        ("PUT", "/solspire/projects/{project_id}"),
        ("DELETE", "/solspire/projects/{project_id}"),
        ("POST", "/solspire/projects/{project_id}/archive"),
        ("POST", "/solspire/projects/{project_id}/restore"),
    ):
        assert _router_serves(method, path), f"{method} {path} is not served"


def test_the_panel_uses_the_registry_rather_than_inline_paths():
    text = PANEL.read_text(encoding="utf-8")
    for helper in ("solspireProject", "solspireProjectArchive", "solspireProjectRestore"):
        assert _calls_endpoint_helper(text, helper), f"the panel does not call {helper}()"
    # A literal backend path in the component would be a second contract.
    assert not re.search(r'"/solspire/projects', text), (
        "the panel inlines a backend path instead of reading the registry"
    )


def test_detector_flags_an_inlined_path():
    assert not _calls_endpoint_helper('fetch("/solspire/projects")', "solspireProject")
    assert _calls_endpoint_helper("apiRequest(solspireProject(id))", "solspireProject")


# ---------------------------------------------------------------------------
# 2. Delete is gated and honestly described
# ---------------------------------------------------------------------------


def test_delete_requires_typing_the_project_name():
    text = PANEL.read_text(encoding="utf-8")
    assert _delete_requires_a_typed_confirmation(text), (
        "the delete button is not gated on a typed confirmation"
    )
    assert _confirmation_compares_against_the_project_name(text), (
        "the confirmation does not compare against the project's own name"
    )


def test_detector_flags_an_ungated_delete():
    """Negative control: a delete button with no typed gate must be reported."""
    ungated = (
        '<button data-testid="project-delete" disabled={busy !== null}>Delete</button>'
    )
    assert not _delete_requires_a_typed_confirmation(ungated)
    gated = (
        '<button data-testid="project-delete" '
        "disabled={busy !== null || !confirmMatches}>Delete</button>"
    )
    assert _delete_requires_a_typed_confirmation(gated)


def test_delete_copy_does_not_claim_erasure():
    text = PANEL.read_text(encoding="utf-8")
    assert _declares_soft_delete(text), (
        "the delete copy does not say the record is kept; the handler performs a "
        "soft delete and answers recoverable: true"
    )
    assert "recoverable" in ROUTER.read_text(encoding="utf-8"), (
        "the handler no longer reports recoverable: true — re-derive the copy"
    )


# ---------------------------------------------------------------------------
# 3. States stay distinct and failures surface
# ---------------------------------------------------------------------------


def test_archive_and_delete_are_distinct_actions():
    assert _distinguishes_archive_from_delete(PANEL.read_text(encoding="utf-8"))


def test_detector_flags_a_collapsed_lifecycle():
    collapsed = '<button data-testid="project-delete">Delete</button>'
    assert not _distinguishes_archive_from_delete(collapsed)


def test_a_rejected_mutation_is_reported():
    text = PANEL.read_text(encoding="utf-8")
    assert _reports_failures(text), "a failed lifecycle mutation is not surfaced"


def test_detector_flags_a_silently_swallowed_failure():
    optimistic = "const save = async () => { await apiRequest(path, opts); setNotice('saved'); };"
    assert not _reports_failures(optimistic)


# ---------------------------------------------------------------------------
# 4. The panel is mounted where projects are managed
# ---------------------------------------------------------------------------


def test_the_project_detail_surface_mounts_the_lifecycle_panel():
    text = PAGE.read_text(encoding="utf-8")
    assert "ProjectLifecyclePanel" in text
    assert re.search(r"<ProjectLifecyclePanel\b", text), (
        "ProjectsPage imports the lifecycle panel but does not mount it"
    )


def test_the_detail_surface_is_titled_by_the_project_not_its_id():
    """A detail headed by a raw UUID hides which project is being edited."""
    text = PAGE.read_text(encoding="utf-8")
    assert re.search(r"\{projectName \?\? projectId\}", text), (
        "the project detail title does not prefer the project's own name"
    )
