"""Arkana conversation contract — the prompt decides, not a mode switch.

The Arkana surface used to ask the user to pick one of four operating modes
(Research / Reason / Create / Plan) before they could type anything, and the
capability behind a turn was whatever the last button press said. That made the
conversation a mode picker: the question did not scope the answer, a control
did, and the user had to select identity, authority and scope by hand.

The surface is now a conversation. Prompt intent analysis (`lib/intent.ts`) reads
the message and names the lens and, when the prompt names one, the capability
from the *existing* registry (`lib/capabilities.ts`). The reading is *stated*
beside the composer, so a wrong reading is visible rather than hidden behind an
automatic dispatch.

These are source-level contracts over ``web/arkadia_console`` — this
repository's frontend-test convention — and each detector has a negative control
that calls the same module-level function the live assertion uses, so the guard
cannot be disarmed by editing the console source alone.

Disjoint from ``test_console_unified_interface_contract.py`` (one shell, grouped
navigation) and ``test_console_shell_nav_contract.py`` (one nav model, one
router): this file covers which surfaces are sidebar destinations, and that no
capability is selected by hand on the Arkana surface.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "web" / "arkadia_console" / "src"
PAGE_PATH = SRC / "pages" / "ArkanaPage.tsx"
INTENT_PATH = SRC / "lib" / "intent.ts"
SURFACES_PATH = SRC / "lib" / "surfaces.ts"
MARKDOWN_PATH = SRC / "components" / "arkana" / "MarkdownViewer.tsx"

PAGE = PAGE_PATH.read_text(encoding="utf-8")
INTENT = INTENT_PATH.read_text(encoding="utf-8")
SURFACES = SURFACES_PATH.read_text(encoding="utf-8")

#: Markup that means "the user selects the capability by hand". Any of these on
#: the surface is the mode picker this contract removes.
MANUAL_SELECTION_MARKERS = (
    "arkana-mode-switcher",
    "arkana-mode-option",
    "arkana-select-",
    "activateMode(",
    "setActiveMode",
    "aria-pressed",
)


def _manual_selection_markers(source: str) -> list[str]:
    """The hand-selection markers ``source`` still carries.

    Module level so the live assertion and its negative control call the *same*
    code; a control that re-checked a literal inline could not fail for an edit
    to the live detector.
    """
    return [marker for marker in MANUAL_SELECTION_MARKERS if marker in source]


def test_the_prompt_decides_and_no_mode_control_is_rendered():
    """Arkana reads the message; there is no mode to select first."""
    assert _manual_selection_markers(PAGE) == [], (
        "the Arkana surface still asks the user to select a mode: "
        f"{_manual_selection_markers(PAGE)}"
    )
    # The prompt is what decides, and the decision is taken on every turn.
    assert "analyzeIntent(" in PAGE, "the surface does not analyse the prompt"
    assert PAGE.count("analyzeIntent(") >= 2, (
        "the reading must drive the live preview and the turn itself, not only one of them"
    )


def test_negative_control_a_reintroduced_mode_switch_is_detected():
    """The detector is proven on synthetic input: a mode strip must be reported."""
    assert _manual_selection_markers(PAGE) == [], "the repaired surface must not be reported"
    reintroduced = PAGE.replace(
        '<div className="arkana-composer-wrap">',
        '<nav data-testid="arkana-mode-switcher">'
        '<button aria-pressed={false} onClick={() => activateMode("research")}>Research</button>'
        "</nav>\n    <div className=\"arkana-composer-wrap\">",
        1,
    )
    assert reintroduced != PAGE, "control did not mutate the page -- detector unproven"
    assert _manual_selection_markers(reintroduced), (
        "a reintroduced mode switch must be reported"
    )


def test_intent_analysis_routes_only_verified_dispatchable_capabilities():
    """The reading reaches no capability the composer could not dispatch."""
    assert 'from "./capabilities"' in INTENT, (
        "intent analysis must read the one capability registry, not a second list"
    )
    assert 'status === "verified" && c.dispatchable !== false' in INTENT, (
        "intent analysis must exclude verified-but-automatic capabilities"
    )
    # It declares no capability and reaches no endpoint of its own.
    assert "CAPABILITIES: Capability[]" not in INTENT, (
        "intent analysis declares a second capability registry"
    )
    assert "apiRequest" not in INTENT and "fetch(" not in INTENT, (
        "intent analysis reaches a contract directly instead of naming one"
    )


def test_a_prompt_that_names_no_capability_is_scoped_to_its_lens_only():
    """An unnamed capability is stated as none, never attributed silently."""
    assert "capability: Capability | null" in INTENT, (
        "the reading must be able to name no capability"
    )
    assert "No capability was named by this prompt" in INTENT, (
        "the turn preamble must state that no capability was named"
    )


def test_the_reading_is_stated_beside_the_composer():
    """The lens and capability are shown; they are never a control to press."""
    assert 'data-testid="arkana-intent-read"' in PAGE, (
        "the surface does not state what it read from the prompt"
    )
    assert "setReading(" not in PAGE and "setIntent(" not in PAGE, (
        "the reading must be derived from the prompt, not held as selectable state"
    )


def test_research_queries_the_existing_knowledge_os_contract():
    """A turn read as research still retrieves from the Knowledge OS corpus."""
    assert 'apiRequest<unknown>(endpoints.knowledgeSearch' in PAGE
    assert 'modes: RESEARCH_SEARCH_MODES' in PAGE
    assert 'isKnowledgeSearchData(payload)' in PAGE
    assert 'top_k: 12' in PAGE
    assert 'No research synthesis was generated.' in PAGE


def test_markdown_is_rendered_in_the_main_conversation_canvas():
    renderer = MARKDOWN_PATH.read_text(encoding="utf-8")
    assert '<MarkdownViewer content={turn.content}' in PAGE
    assert 'data-testid="arkana-conversation-canvas"' in PAGE
    assert '"data-testid": "arkana-markdown"' in renderer
    # The stale literal this guard used to pin never matched the renderer; the
    # protocol check is real, so it is pinned as it is written.
    assert 'const protocol = href.split(":")[0].toLowerCase()' in renderer


# ---------------------------------------------------------------------------
# Sidebar destinations: the lenses are reached, not listed (AO-002 follow-up)
# ---------------------------------------------------------------------------
#
# The one interface's four lenses (Workspace, Arkana, Weaver, Engineering Lab)
# each have a real route, but they are ways *into* the conversation, not four
# products in the sidebar. Declaring `nav: false` keeps the route, the router
# alias and the composition-root case, and removes only the duplicate
# destination.

_SURFACE_BLOCK = re.compile(r'\{\s*\n\s*id:\s*"([a-z-]+)",(.*?)\n  \},', re.DOTALL)


def _surface_blocks(source: str) -> dict[str, str]:
    """``surface id -> surface object body`` from the one surface table."""
    return {surface_id: body for surface_id, body in _SURFACE_BLOCK.findall(source)}


def _listed_in_navigation(body: str) -> bool:
    """True when a surface object is not excluded from the sidebar."""
    return re.search(r"nav:\s*false", body) is None


def _lens_surfaces_listed(source: str) -> list[str]:
    """The interface lenses that are still listed as sidebar destinations.

    Module level so the live assertion and its negative control call the *same*
    code. A lens being listed is the defect: one interface reading as four
    products again.
    """
    blocks = _surface_blocks(source)
    return sorted(
        lens for lens in ("workspace", "weaver", "engineering-lab")
        if lens in blocks and _listed_in_navigation(blocks[lens])
    )


def test_the_interface_lenses_are_not_sidebar_destinations():
    """The lenses keep their routes and lose only their sidebar entry."""
    assert _lens_surfaces_listed(SURFACES) == [], (
        "the one interface is listed as several sidebar destinations again: "
        f"{_lens_surfaces_listed(SURFACES)}"
    )
    blocks = _surface_blocks(SURFACES)
    for lens in ("workspace", "weaver", "engineering-lab"):
        assert lens in blocks, f"{lens} is no longer a declared surface"
        assert 'path: "/' in blocks[lens], (
            f"{lens} lost its route; `nav: false` removes the listing, not the surface"
        )
    # Arkana itself stays a destination: the interface must remain reachable.
    assert _listed_in_navigation(blocks["arkana"]), "Arkana is no longer navigable"


def test_negative_control_a_relisted_lens_is_detected():
    """The detector is proven: re-listing a lens must be reported."""
    assert _lens_surfaces_listed(SURFACES) == [], "the repaired table must not be reported"
    blocks = _surface_blocks(SURFACES)
    weaver = blocks["weaver"]
    assert "nav: false," in weaver, "the control needs the exclusion to remove"
    relisted = SURFACES.replace(weaver, weaver.replace("nav: false,", "nav: true,", 1), 1)
    assert relisted != SURFACES, "control did not mutate surfaces.ts -- detector unproven"
    assert _lens_surfaces_listed(relisted) == ["weaver"], (
        "a lens listed in navigation must be reported"
    )
