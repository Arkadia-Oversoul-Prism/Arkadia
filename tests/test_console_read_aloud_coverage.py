"""Read-aloud coverage — the surfaces that must expose it.

The console had one read-aloud component and two mounts, so every other place a
person reads something — a project, a knowledge result, an artifact — had no
way to listen. Adding the component was never the gap; mounting it everywhere
was.

This guard names the surfaces the product requires and asserts each one mounts
the shared component. The mount is required inside the surface that renders the
content, not merely imported, because an unused import reads as coverage in a
grep and delivers nothing.

`test_detector_flags_an_imported_but_unmounted_surface` is the negative control:
it feeds the detector the shape that a naive "does the file mention ReadAloud"
check would accept.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "web" / "arkadia_console" / "src"

#: Surfaces that carry readable content and must offer read-aloud.
REQUIRED_SURFACES: dict[str, str] = {
    "pages/ArkanaPage.tsx": "Arkana conversation replies",
    "pages/ProjectsPage.tsx": "project overview",
    "components/knowledge/KnowledgeSearchPanel.tsx": "knowledge search results",
    "components/lab/LabArtifactCanvas.tsx": "engineering lab artifacts",
    "components/arkana/interface/ChiefConversation.tsx": "chief conversation replies",
}


def _mounts_read_aloud(text: str) -> bool:
    """True when the file renders ``<ReadAloud`` rather than only importing it."""
    return bool(re.search(r"<ReadAloud\b", text))


def _imports_read_aloud(text: str) -> bool:
    return bool(re.search(r"import\s*\{[^}]*ReadAloud[^}]*\}\s*from", text))


@pytest.mark.parametrize("relative", sorted(REQUIRED_SURFACES))
def test_required_surface_mounts_read_aloud(relative: str):
    path = SRC / relative
    assert path.exists(), f"{relative} does not exist"
    text = path.read_text(encoding="utf-8")
    assert _imports_read_aloud(text), f"{relative} does not import ReadAloud"
    assert _mounts_read_aloud(text), (
        f"{relative} renders {REQUIRED_SURFACES[relative]} but mounts no read-aloud control"
    )


def test_detector_flags_an_imported_but_unmounted_surface():
    """Negative control: an import alone must not count as coverage."""
    imported_only = (
        'import { ReadAloud } from "../ReadAloud";\n'
        "export function Page() { return <p>Some prose.</p>; }\n"
    )
    assert _imports_read_aloud(imported_only)
    assert not _mounts_read_aloud(imported_only)
    mounted = (
        'import { ReadAloud } from "../ReadAloud";\n'
        "export function Page() { return <ReadAloud text={'x'} />; }\n"
    )
    assert _mounts_read_aloud(mounted)


def test_read_aloud_is_one_component():
    """There is exactly one player; surfaces mount it rather than reimplement it."""
    players = [
        path
        for path in SRC.rglob("*.tsx")
        if "speechChunks(" in path.read_text(encoding="utf-8")
    ]
    assert [p.name for p in players] == ["ReadAloud.tsx"], (
        "read-aloud playback must live in one component; found it in "
        + ", ".join(str(p.relative_to(SRC)) for p in players)
    )


def test_synthesis_client_is_one_module():
    """Provider access lives in the voice client, not in each surface."""
    callers = [
        path
        for path in SRC.rglob("*.ts*")
        if "synthesiseSpeech(" in path.read_text(encoding="utf-8")
    ]
    names = sorted(p.name for p in callers)
    assert names == ["ReadAloud.tsx", "voice.ts"], (
        "synthesis must be reached through lib/voice.ts; found "
        + ", ".join(str(p.relative_to(SRC)) for p in callers)
    )
