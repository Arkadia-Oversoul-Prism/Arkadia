"""The flagship mobile navigation is a bottom tab bar with a full destination sheet.

The previous horizontal strip required route/resize-driven scroll revealing. The
flagship redesign intentionally removes that scrolling model: four high-frequency
destinations stay visible, and every other registered destination remains reachable
through the existing mobile navigation sheet.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHELL = (ROOT / "web/arkadia_console/src/components/Shell.tsx").read_text(encoding="utf-8")
CSS = (ROOT / "web/arkadia_console/src/index.css").read_text(encoding="utf-8")


def test_mobile_tabs_are_the_curated_primary_surfaces_from_the_registry():
    assert 'const MOBILE_TAB_IDS: SurfaceId[] = (["home", "arkana", "projects", "solariun"] as SurfaceId[]).filter((id) => NAV_SURFACES.some((surface) => surface.id === id));' in SHELL
    assert "MOBILE_TAB_IDS.map((id)" in SHELL
    assert 'aria-label="Primary navigation (mobile)"' in SHELL
    assert 'className="arkadia-mobile-tabs md:hidden"' in SHELL
    assert 'active={current === id}' in SHELL
    assert "overflow-x-auto" not in SHELL


def test_more_opens_the_full_destination_sheet_and_marks_non_tab_surfaces():
    assert 'aria-label="More destinations"' in SHELL
    assert 'onClick={() => setDrawerOpen(true)}' in SHELL
    assert 'aria-current={MOBILE_TAB_IDS.includes(current) ? undefined : "page"}' in SHELL
    assert 'data-testid="mobile-menu-open"' in SHELL
    assert "NAV_GROUPS.map" in SHELL
    assert 'className="arkadia-mobile-drawer' in SHELL


def test_mobile_controls_meet_touch_targets_and_composer_clears_the_tab_bar():
    assert ".arkadia-mobile-tabs .cg-nav-item" in CSS
    assert "min-height: 54px" in CSS
    assert ".arkadia-mobile-drawer .cg-nav-item { min-height: 44px;" in CSS
    assert "bottom: calc(68px + env(safe-area-inset-bottom));" in CSS
    assert ".arkadia-main-column main { padding-bottom: calc(76px + env(safe-area-inset-bottom)); }" in CSS
