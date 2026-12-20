"""Console contract — project-scoped repositories.

The canonical handlers existed before this change, but the console surfaced a
bare count (`ProjectRuntimeCanvas`), so a project's repositories could be
declared through the API and never seen, checked, or removed from the UI. Worse,
the GitHub corpus adapter silently substituted Arkadia's own repository for the
one the caller selected.

This guard pins the properties that make the surface trustworthy:

1. Every path the panel calls is served by the canonical app — derived from the
   live OpenAPI document, not restated from the panel's own copy.
2. Nothing is attached implicitly. Arkadia's own repository is never a default,
   in the panel or in the adapter.
3. Authorization is presented as a *reading*. The panel may show what the token
   reports; it must not present that as write authority the app grants.
4. A failed mutation is reported, not swallowed into an optimistic success.
5. The panel is mounted where projects are managed.

Each detector is exercised against a shape it must reject, so a guard that
silently stopped detecting cannot pass.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "web" / "arkadia_console" / "src"
PANEL = SRC / "components" / "projects" / "ProjectRepositoriesPanel.tsx"
ENDPOINTS = SRC / "lib" / "endpoints.ts"
PAGE = SRC / "pages" / "ProjectsPage.tsx"
ACCESS = ROOT / "solspire" / "repository_access.py"
ADAPTER = ROOT / "corpus" / "github.py"

#: The repository whose implicit attachment this workstream removed.
ARKADIA_REPO = "Arkadia-Oversoul-Prism/Arkadia"


def _panel() -> str:
    return PANEL.read_text(encoding="utf-8")


def _endpoints() -> str:
    return ENDPOINTS.read_text(encoding="utf-8")


def _helper_body(name: str) -> str:
    """The return expression of one endpoint helper."""
    text = _endpoints()
    match = re.search(rf"export function {name}\([^)]*\): string \{{\s*(.*?)\n\}}", text, re.S)
    assert match, f"endpoint helper {name} is not defined"
    return match.group(1)


def _served(method: str, path: str) -> bool:
    """True when the canonical app serves *method path*."""
    from api.main import app

    return method.lower() in app.openapi()["paths"].get(path, {})


def _reports_failures(text: str) -> bool:
    """True when a rejected mutation surfaces to the reader."""
    return bool(re.search(r"setError\(", text)) and bool(
        re.search(r'data-testid="project-repositories-error"', text)
    )


def _claims_write_authority(text: str) -> bool:
    """True when the panel presents provider-reported permissions as a grant."""
    granted = re.compile(
        r"(write access granted|you can now write|write permission granted|authorized to push)",
        re.I,
    )
    return bool(granted.search(text))


def _attaches_arkadia(text: str) -> bool:
    return ARKADIA_REPO in text


# ---------------------------------------------------------------------------
# Detector controls — each must reject the shape it exists to catch
# ---------------------------------------------------------------------------


def test_detector_flags_a_swallowed_failure():
    optimistic = "const link = async () => { await apiRequest(path); setNotice('linked'); };"
    assert not _reports_failures(optimistic)
    assert _reports_failures(_panel())


def test_detector_flags_a_write_authority_claim():
    assert _claims_write_authority("Access confirmed — write access granted.")
    assert not _claims_write_authority(_panel())


def test_detector_flags_an_implicit_arkadia_attachment():
    assert _attaches_arkadia(f'const repo = "{ARKADIA_REPO}";')
    assert not _attaches_arkadia(_panel())


# ---------------------------------------------------------------------------
# 1. The panel reaches handlers the canonical app serves
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "helper,method,suffix",
    [
        ("solspireProjectRepositories", "get", "/repositories"),
        ("solspireProjectRepositories", "post", "/repositories"),
        ("solspireProjectRepositoryVerify", "post", "/{repo_id}/verify"),
        ("solspireProjectRepositoryResolution", "get", "/repository-resolution"),
    ],
)
def test_every_helper_addresses_a_served_route(helper, method, suffix):
    body = _helper_body(helper)
    # The helper must build on the canonical project path (directly or through
    # the repositories collection), not on a literal.
    assert "solspireProject(projectId)" in body or "solspireProjectRepositories(projectId)" in body, (
        f"{helper} does not build on the canonical project path"
    )
    if suffix.startswith("/{repo_id}"):
        assert "/verify" in body
        path = f"/solspire/projects/{{project_id}}/repositories{suffix}"
    else:
        assert suffix in body, f"{helper} does not address {suffix}"
        path = f"/solspire/projects/{{project_id}}{suffix}"
    assert _served(method, path), f"{method.upper()} {path} is not served by the canonical app"


def test_the_panel_uses_the_registry_helpers_not_literal_paths():
    text = _panel()
    assert "solspireProjectRepositories(" in text
    assert "solspireProjectRepositoryVerify(" in text
    assert "solspireProjectRepositoryResolution(" in text
    assert '"/solspire/' not in text, "the panel hardcodes a backend path instead of using the registry"


# ---------------------------------------------------------------------------
# 2. Nothing is attached implicitly
# ---------------------------------------------------------------------------


def test_no_implicit_arkadia_repository_in_the_panel():
    assert not _attaches_arkadia(_panel())


def test_the_adapter_has_no_implicit_default_repository():
    """The adapter must not fall back to any repository, Arkadia's included."""
    text = ADAPTER.read_text(encoding="utf-8")
    assert not _attaches_arkadia(text), "the adapter still hardcodes Arkadia's repository"
    assert '_env("CORPUS_GITHUB_REPO", "")' in text, (
        "the adapter still supplies a non-empty default repository"
    )


def test_the_empty_state_says_nothing_is_attached():
    text = _panel()
    assert 'data-testid="project-repositories-empty"' in text
    assert re.search(r"not selected a repository|Nothing is attached", text), (
        "an empty repository list must state that nothing is attached implicitly"
    )


# ---------------------------------------------------------------------------
# 3. Authorization is a reading, not a grant
# ---------------------------------------------------------------------------


def test_the_panel_reports_the_authorization_state_verbatim():
    text = _panel()
    assert "authorization?.state" in text or "auth?.state" in text
    # Every terminal state the backend can return has reader-facing copy.
    for state in ("verified", "no_connection", "not_found", "forbidden", "credential_rejected"):
        assert state in text, f"the panel has no copy for the {state!r} reading"


def test_the_panel_attributes_permissions_to_the_token():
    """Provider permissions are reported as what the token says, not as a grant."""
    text = _panel()
    assert "token reports" in text, (
        "permissions must be attributed to the token's own report, not to this app"
    )
    assert not _claims_write_authority(text)


def test_the_backend_reads_only_the_callers_connection():
    """The deployment's own GITHUB_TOKEN must never authorize a user."""
    text = ACCESS.read_text(encoding="utf-8")
    assert "GITHUB_TOKEN" not in text.replace("``GITHUB_TOKEN``", ""), (
        "repository_access reads the process-global GITHUB_TOKEN"
    )
    assert "os.environ" not in text, "repository_access reads ambient credentials directly"
    # Credential access is injected (SolSpire is layer 2, the vault is layer 1)
    # and unwired is the safe state.
    assert "configure_credential_source" in text
    assert "if _CREDENTIAL_SOURCE is None:" in text, (
        "an unwired credential source must authorize nothing"
    )
    assert "from api.source_connections import" not in text, (
        "the layer-2 module imports the layer-1 vault directly"
    )


# ---------------------------------------------------------------------------
# 4. Failures are reported
# ---------------------------------------------------------------------------


def test_a_failed_mutation_is_reported():
    assert _reports_failures(_panel())


# ---------------------------------------------------------------------------
# 5. Mounted where projects are managed
# ---------------------------------------------------------------------------


def test_the_project_detail_surface_mounts_the_repositories_panel():
    text = PAGE.read_text(encoding="utf-8")
    assert "ProjectRepositoriesPanel" in text
    assert re.search(r"<ProjectRepositoriesPanel\b", text), (
        "ProjectsPage imports the repositories panel but does not mount it"
    )
