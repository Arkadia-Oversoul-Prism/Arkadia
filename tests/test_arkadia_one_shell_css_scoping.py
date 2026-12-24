"""Arkadia One's desktop shell must survive its narrow-viewport rules.

PR #798 added a "conversation-first recovery" block to the *end* of
``apps/arkadia-one/src/workspace.css`` that removed the icon rail, the secondary
panel and the inspector, moved the canvas bar to ``position: absolute`` and hid
the inspector toggle — with no media query around it. Because the block sits last
in the cascade (and uses ``!important`` for the icon rail) it overrode the entire
desktop grid at every width, so the production app at 1440x900 had no navigation,
no context panel, and a canvas floating under an absolute bar.

The responsive harness did not notice: it measured overflow, console errors and
bottom-navigation visibility, but never asked whether the desktop regions were on
screen, so a green harness coexisted with a broken desktop shell.

These tests are source-level because the defect is a cascade-order property: the
question is "which enclosing at-rule scopes this rule", which is decidable from
the stylesheet alone. Every detector here carries a negative control that is fed
the pre-repair shape, so the guard cannot be disarmed by editing the stylesheet
it judges.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parent.parent / "apps" / "arkadia-one" / "src"
WORKSPACE_CSS = APP / "workspace.css"

#: Regions that carry the desktop shell. Hidden below 1024px is intended; hidden
#: at or above 1024px is the defect.
DESKTOP_REGIONS = (".workspace-icon-rail", ".workspace-rail", ".workspace-inspector")

_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
_MAX_WIDTH = re.compile(r"max-width\s*:\s*(\d+)px")
_MIN_WIDTH = re.compile(r"min-width\s*:\s*(\d+)px")


def _strip_comments(css: str) -> str:
    return _COMMENT.sub(" ", css)


def leaf_rules(css: str) -> list[tuple[str, list[str], str]]:
    """Return ``(selector, enclosing_at_rules, body)`` for every declaration block."""
    stack: list[str] = []
    buffer: list[str] = []
    rules: list[tuple[str, list[str], str]] = []
    for char in _strip_comments(css):
        if char == "{":
            stack.append("".join(buffer).strip())
            buffer = []
        elif char == "}":
            body = "".join(buffer)
            buffer = []
            selector = stack.pop() if stack else ""
            rules.append((selector, list(stack), body))
        else:
            buffer.append(char)
    return rules


def hides_region(selector: str, body: str) -> bool:
    """True when this block removes a desktop region from the layout.

    Only a rule whose *subject* is the region counts. A rule qualified by an
    ancestor state — ``.workspace.inspector-collapsed .workspace-inspector`` — is
    the user collapsing the panel, not the shell removing it, so it is out of
    scope here. (That distinction is what keeps this detector from reporting the
    product's own collapse control as a defect.)
    """
    if not re.search(r"display\s*:\s*none", body):
        return False
    for part in selector.split(","):
        part = part.strip()
        for region in DESKTOP_REGIONS:
            index = part.find(region)
            if index < 0:
                continue
            if not part[:index].strip():
                return True
    return False


def is_narrow_only(enclosing: list[str]) -> bool:
    """True when every enclosing at-rule constrains the rule below 1024px.

    An empty list is *not* a narrow scope: a rule at the top level applies at
    every width. Treating "no enclosing at-rule" as acceptable made the detector
    vacuous — it reported zero offenders on the exact block that shipped.
    """
    if not enclosing:
        return False
    for condition in enclosing:
        if not condition.startswith("@media"):
            return False
        if _MIN_WIDTH.search(condition) and not _MAX_WIDTH.search(condition):
            return False
        maximum = _MAX_WIDTH.search(condition)
        if not maximum or int(maximum.group(1)) > 1023:
            return False
    return True


def unscoped_hides(css: str) -> list[str]:
    """Every rule that hides a desktop region without a narrow-viewport scope."""
    offenders = []
    for selector, enclosing, body in leaf_rules(css):
        if hides_region(selector, body) and not is_narrow_only(enclosing):
            offenders.append(f"{selector} (enclosing: {enclosing or 'none'})")
    return offenders


def unscoped_absolute_canvas_bar(css: str) -> list[str]:
    """The canvas bar may only float over the canvas on a narrow viewport."""
    offenders = []
    for selector, enclosing, body in leaf_rules(css):
        if ".workspace-canvas-bar" not in selector:
            continue
        if re.search(r"position\s*:\s*absolute", body) and not is_narrow_only(enclosing):
            offenders.append(f"{selector} (enclosing: {enclosing or 'none'})")
    return offenders


def test_no_desktop_region_is_hidden_outside_a_narrow_viewport_scope():
    offenders = unscoped_hides(WORKSPACE_CSS.read_text())
    assert offenders == [], "desktop shell regions hidden at every width: " + "; ".join(offenders)


def test_canvas_bar_only_floats_on_a_narrow_viewport():
    offenders = unscoped_absolute_canvas_bar(WORKSPACE_CSS.read_text())
    assert offenders == [], "canvas bar absolutely positioned at desktop width: " + "; ".join(offenders)


def test_the_shell_is_actually_restored_at_desktop_width():
    """Positive control: the desktop grid must still declare a rail column.

    Without this, deleting the responsive rules entirely would satisfy the tests
    above while leaving the shell with no desktop layout at all.
    """
    css = WORKSPACE_CSS.read_text()
    base = [
        body
        for selector, enclosing, body in leaf_rules(css)
        if selector.strip() == ".workspace" and not enclosing
    ]
    assert base, "the base .workspace grid must exist"
    assert any(re.search(r"grid-template-columns", body) for body in base)


PRE_REPAIR_SAMPLE = """
.workspace {
  grid-template-columns: 0 minmax(0, 1fr) 0;
  grid-template-rows: 48px minmax(0, 1fr);
}
.workspace-icon-rail { display: none !important; }
.workspace-rail { display: none; }
.workspace-inspector { display: none; }
.workspace-canvas-bar { position: absolute; top: 56px; left: 8px; right: 8px; }
"""


def test_negative_control_flags_the_pre_repair_block():
    """The detector must fail on the shape that shipped, or it proves nothing."""
    assert len(unscoped_hides(PRE_REPAIR_SAMPLE)) == 3
    assert len(unscoped_absolute_canvas_bar(PRE_REPAIR_SAMPLE)) == 1


def test_negative_control_is_silent_once_the_block_is_scoped():
    """Positive control for the detector: the repair itself must read as clean."""
    scoped = "@media (max-width: 1023px) {" + PRE_REPAIR_SAMPLE + "}"
    assert unscoped_hides(scoped) == []
    assert unscoped_absolute_canvas_bar(scoped) == []


@pytest.mark.parametrize(
    "condition",
    [
        "@media (min-width: 1024px)",
        "@media (max-width: 1440px)",
        "@media (min-width: 1024px) and (max-width: 1280px)",
    ],
)
def test_a_scope_that_covers_desktop_is_not_accepted(condition):
    """A media query is not automatically a narrow scope."""
    wrapped = f"{condition} {{" + PRE_REPAIR_SAMPLE + "}"
    assert unscoped_hides(wrapped) != []


def test_recovery_block_belongs_to_one_narrow_media_query():
    """The conversation-first block exists exactly once, and it is scoped."""
    css = _strip_comments(WORKSPACE_CSS.read_text())
    assert css.count("@media (max-width: 1023px)") >= 1
    # A second, unscoped copy would re-introduce the defect behind a green test.
    assert css.count(".workspace-icon-rail { display: none !important; }") == 1
