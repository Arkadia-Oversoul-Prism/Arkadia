"""Surface evidence harness: the states the layout harness does not cover.

`render_check_layout.py` asserts the workspace grid at four protected routes.
That is one question — "is the conversation canvas the widest region" — and a
review of the Arkadia One reconciliation asked for the other one: *is the
product coherent across surfaces*, including the states that only exist after an
interaction (a project selected, a runtime contract expanded, the persistent
Arkana drawer open over a surface, a stored thread expanded).

This harness captures exactly those states, at three viewports, and asserts the
properties that were found broken or ambiguous:

  * no document-level horizontal overflow in any state;
  * the Arkana drawer fits the viewport, keeps its composer and close control
    visible, and leaves the transcript a readable height on a phone;
  * the drawer distinguishes the live turn from the stored threads — a live
    label is present, and the stored-thread list is a closed disclosure below
    the 1024px side-column breakpoint;
  * the Solariun project scope panel names the selected project, its lifecycle
    and its session binding separately;
  * the runtime contract's raw JSON is a closed disclosure, not body copy;
  * on a phone, Home, Arkana, Projects and Solariun are always-visible bottom
    tabs; the More sheet exposes every other registered destination. Engineering
    Lab and Weaver remain Solariun lenses (`nav: false` keeps them out of the
    global navigation by design).

`--tag` labels the run (`after`/`before`). A `before` run is captured from a
checkout of the base revision and is deliberately **not** asserted: the base
tree does not carry the test ids or the fixes, so the only claim a before run
makes is "this is what the base rendered". That is what makes a before/after
pair honest — the same harness, two trees, no assertion tuned to either.

Measured pair (base `bf7875f2` vs branch head), phone 390x844, the drawer on
Solariun:

  * transcript 159px -> 358-549px; the stored threads were a 320px sibling
    column and are now a disclosure (a 20rem side column at >=1024px);
  * the live eyebrow is absent on the base and names the live turn after;
  * the Engineering Lab and Weaver lenses are unreachable by tap on the base
    (`reached: False` for both the lens step and the owner control) and reachable
    after.

Two caveats this harness states about itself, because each one can be mistaken
for a product claim:

  * `long-scroll` cannot reproduce the unpinned sidebar on the base tree: the
    base has no runtime-contract disclosure to lengthen the page, so the state is
    short there and the sidebar never scrolls out. The defect is in the shell
    CSS, which is identical on both trees, and was measured directly on the
    pre-fix branch: `nav-home` at -2329px with the contract expanded.
  * a `before` run measures the base's *absence* of the test ids, so a field
    that reads `null`/`false` there may mean "no marker", not "no element". The
    history pane is measured through the legacy `aside.arkana-overlay-history`
    selector as well, which is why the pair above describes the same element on
    both trees.

Output: `render_evidence/surfaces_<tag>.json` plus one screenshot per
(state, viewport).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
OUT = HERE / "render_evidence"

VIEWPORTS = [
    {"name": "desktop_1440x900", "width": 1440, "height": 900},
    {"name": "tablet_1024x768", "width": 1024, "height": 768},
    {"name": "mobile_390x844", "width": 390, "height": 844, "dpr": 3, "touch": True},
]

# The transcript must keep a readable share of the drawer on a phone. Before the
# repair it held 170px of an 844px viewport (~20% of the drawer).
MIN_THREAD_SHARE_MOBILE = 0.40

# States that do not touch the stored-thread disclosure: it must be closed there
# on a narrow viewport, or it competes with the transcript it is not part of.
HISTORY_DEFAULT_CLOSED = {"overlay-solariun", "overlay-lab"}

# The fixed mobile bottom-tab navigation (`md:hidden`); the destination sheet
# remains available through the More control.
MOBILE_NAV = 'nav[aria-label="Primary navigation (mobile)"]'

MEASURE_JS = """() => {
  const doc = document.documentElement;
  const rect = (el) => {
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height) };
  };
  const vis = (el) => {
    if (!el) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && r.bottom > 0 && r.top < window.innerHeight;
  };
  const q = (s) => document.querySelector(s);
  const panel = q('.arkana-overlay-panel');
  const thread = q('[data-testid="arkana-overlay-thread"]');
  const history = q('[data-testid="arkana-overlay-history-disclosure"]');
  // The base revision rendered the same history as a plain sibling column with
  // no marker of its own. Measured as well, so the before/after pair describes
  // the same thing on both trees instead of reading `false` on the base merely
  // because the disclosure testid is new.
  const legacyHistory = q('aside.arkana-overlay-history');
  const diagnostics = q('[data-testid="runtime-diagnostics"]');
  return {
    path: location.pathname,
    h1: (q('h1')?.textContent || '').trim().slice(0, 80),
    scrollWidth: doc.scrollWidth,
    clientWidth: doc.clientWidth,
    docOverflow: Math.max(0, doc.scrollWidth - doc.clientWidth),
    panel: rect(panel),
    thread: rect(thread),
    composerVisible: vis(q('[data-testid="arkana-overlay-input"]')),
    closeVisible: vis(q('[data-testid="arkana-overlay-close"]')),
    liveEyebrow: (q('[data-testid="arkana-overlay-live-eyebrow"]')?.textContent || '').trim().slice(0, 80),
    liveNote: (q('[data-testid="arkana-overlay-live-note"]')?.textContent || '').trim().slice(0, 200),
    historyPresent: Boolean(history) || Boolean(legacyHistory),
    historyAside: legacyHistory
      ? (() => { const b = legacyHistory.getBoundingClientRect(); return { y: Math.round(b.y), h: Math.round(b.height) }; })()
      : null,
    historyOpen: history ? history.open === true : null,
    historyIsDisclosure: history ? history.tagName === 'DETAILS' : null,
    scopeText: (q('[data-testid="solariun-project-scope"]')?.innerText || '').replace(/\\s+/g, ' ').trim().slice(0, 400),
    runtimeCanvas: Boolean(q('[data-testid="project-runtime-canvas"]')),
    diagnosticsOpen: diagnostics ? diagnostics.open === true : null,
    bindingChips: [...document.querySelectorAll('[data-testid^="binding-"]')].map((e) => e.textContent.trim().slice(0, 60)),
    scrollY: Math.round(window.scrollY),
    navVisible: vis(window.innerWidth < 768 ? q('nav[aria-label="Primary navigation (mobile)"]') : q('nav[aria-label="Primary navigation (desktop)"]')),
    menuVisible: vis(q('[data-testid="mobile-menu-open"]')),
    viewport: { w: window.innerWidth, h: window.innerHeight },
  };
}"""


# Every click that needed the fallback, for the current state. An asserting run
# must record none: a real pointer click has to land.
CLICK_FALLBACKS: list[str] = []


def _try_click(page, selector: str, timeout: int = 4_000) -> bool:
    """Click if the control exists. A revision without it is recorded, not fatal.

    The base revision has no lens tab, so a capture-only run must be able to
    describe that absence instead of dying before it writes its evidence.
    """
    try:
        page.wait_for_selector(selector, state="visible", timeout=timeout)
    except Exception:  # noqa: BLE001 - the absence is the observation
        return False
    try:
        page.click(selector, timeout=timeout)
    except Exception:  # noqa: BLE001
        return False
    return True


def _tap_until(page, selector: str, path: str, attempts: int = 2, timeout: int = 12_000) -> bool:
    """Tap a control until the route it owns is reached, or say it was not.

    A lens switch mounts its content asynchronously, so a single tap with a short
    visibility wait can land before the control exists. Retrying is what makes
    `reached` a measurement of the navigation rather than of the timing.
    """
    for _ in range(attempts):
        if not _try_click(page, selector, timeout):
            continue
        try:
            page.wait_for_function("(p) => location.pathname === p", arg=path, timeout=timeout)
            return True
        except Exception:  # noqa: BLE001 - retried, then reported
            page.wait_for_timeout(600)
    return page.evaluate("() => location.pathname") == path


def _click(page, selector: str, timeout: int = 8_000) -> None:
    """A real pointer click, falling back to the element's own click handler.

    The base revision renders the identity banner over the first 23px of the
    sticky header, so a pointer click on the "Ask Arkana" control is intercepted
    there. A base-revision capture still has to record what the drawer looked
    like, so the fallback dispatches the same click the control would receive.
    The `after` run passes without the fallback, which is the regression signal.
    """
    try:
        page.click(selector, timeout=timeout)
    except Exception:  # noqa: BLE001 - recorded by the caller, not swallowed
        CLICK_FALLBACKS.append(selector)
        page.eval_on_selector(selector, "el => el.click()")


def _open_overlay(page) -> None:
    _click(page, '[data-testid="arkana-overlay-open"]')
    page.wait_for_selector(".arkana-overlay-panel", state="visible", timeout=15_000)
    page.wait_for_timeout(500)


class NoProjectsInWorkspace(RuntimeError):
    """The workspace holds no project rows, so a selection state cannot be prepared.

    This is a property of the workspace, not of the interface: a fresh backend
    (the CI gate starts with an empty store) has nothing to select. Recorded as
    `not_applicable` so it is neither a pass nor a failure — collapsing it into
    either would misreport what was measured.
    """


def _select_first_project(page) -> None:
    rows = page.locator('[data-testid^="solariun-runtime-"]')
    if rows.count() == 0:
        page.wait_for_timeout(1_200)  # let the project read settle before concluding
        if rows.count() == 0:
            raise NoProjectsInWorkspace("no project rows in this workspace")
    page.wait_for_selector('[data-testid^="solariun-runtime-"]', timeout=20_000)
    button = page.locator('[data-testid^="solariun-runtime-"]').first
    # The control toggles, and the selection persists across routes: clicking an
    # already-selected project deselects it.
    if button.get_attribute("aria-pressed") != "true":
        button.click()
    page.wait_for_selector('[data-testid="project-runtime-canvas"]', timeout=20_000)
    page.wait_for_timeout(800)


def _deselect_project(page) -> None:
    """Clear a persisted selection so the 'nothing selected' state is really that."""
    page.wait_for_selector('[data-testid^="solariun-runtime-"]', timeout=20_000)
    selected = page.locator('[data-testid^="solariun-runtime-"][aria-pressed="true"]')
    if selected.count():
        selected.first.click()
        page.wait_for_timeout(600)


def _expand_runtime(page) -> None:
    details = page.locator('[data-testid="runtime-diagnostics"]')
    if details.count() and not details.first.evaluate("el => el.open"):
        details.first.locator("summary").click()
        page.wait_for_timeout(400)


def _scroll_to_bottom(page) -> None:
    page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
    page.wait_for_timeout(600)


def _expand_history(page) -> None:
    disclosure = page.locator('[data-testid="arkana-overlay-history-disclosure"]')
    if disclosure.count() and not disclosure.first.evaluate("el => el.open"):
        disclosure.first.locator("summary").click()
        page.wait_for_timeout(400)


STATES = [
    {
        "id": "projects",
        "label": "Projects — project list and selection",
        "route": "/projects",
    },
    {
        "id": "solariun",
        "label": "Solariun — project lens, nothing selected",
        "route": "/solariun/projects",
        "prepare": _deselect_project,
    },
    {
        "id": "solariun-selected",
        "label": "Solariun — project selected, scope + canvas",
        "route": "/solariun/projects",
        "prepare": _select_first_project,
    },
    {
        "id": "solariun-runtime",
        "label": "Solariun — runtime contract diagnostics expanded",
        "route": "/solariun/projects",
        "prepare": lambda page: (_select_first_project(page), _expand_runtime(page)),
    },
    {
        "id": "long-scroll",
        "label": "Long surface scrolled to the bottom — navigation stays reachable",
        "route": "/solariun/projects",
        "prepare": lambda page: (_select_first_project(page), _expand_runtime(page), _scroll_to_bottom(page)),
    },
    {
        "id": "overlay-solariun",
        "label": "Arkana drawer over Solariun",
        "route": "/solariun/projects",
        "prepare": _open_overlay,
    },
    {
        "id": "overlay-history",
        "label": "Arkana drawer with the stored-thread list expanded",
        "route": "/solariun/projects",
        "prepare": lambda page: (_open_overlay(page), _expand_history(page)),
    },
    {
        "id": "overlay-lab",
        "label": "Arkana drawer over Engineering Lab",
        "route": "/engineering-lab",
        "prepare": _open_overlay,
    },
]


def _nav_walk(page, base: str, out: Path, vp: dict, tag: str, results: list) -> None:
    """Tap through the five surfaces on a phone and record each step."""
    steps = [
        ("home", "/", None),
        ("arkana", "/arkana", "nav-arkana"),
        ("projects", "/projects", "nav-projects"),
        ("solariun", "/solariun", "nav-solariun"),
    ]
    for name, path, nav in steps:
        if nav:
            # Scope the click to the visible bottom tabs; the More sheet and
            # desktop icon rail intentionally expose the same destinations separately.
            _click(page, f'{MOBILE_NAV} [data-testid="{nav}"]')
            page.wait_for_function("(p) => location.pathname === p", arg=path, timeout=20_000)
        else:
            page.goto(f"{base}{path}", wait_until="networkidle")
        page.wait_for_timeout(700)
        metrics = page.evaluate(MEASURE_JS)
        shot = out / f"nav-walk-{name}_{vp['name']}_{tag}.png"
        page.screenshot(path=str(shot), full_page=False)
        results.append(
            {
                "state": f"nav-walk-{name}",
                "viewport": vp["name"],
                "expected_path": path,
                "reached": metrics["path"] == path,
                "metrics": metrics,
                "screenshot": str(shot.relative_to(HERE)),
            }
        )

    # The drawer menu, for completeness: same surfaces, same destinations.
    if page.locator('[data-testid="mobile-menu-open"]').is_visible():
        _click(page, '[data-testid="mobile-menu-open"]')
        page.wait_for_timeout(500)
        menu_shot = out / f"nav-walk-menu_{vp['name']}_{tag}.png"
        page.screenshot(path=str(menu_shot), full_page=False)
        results.append(
            {
                "state": "nav-walk-menu",
                "viewport": vp["name"],
                "expected_path": page.evaluate("location.pathname"),
                "reached": True,
                "metrics": page.evaluate(MEASURE_JS),
                "screenshot": str(menu_shot.relative_to(HERE)),
            }
        )
        page.keyboard.press("Escape")
        page.wait_for_timeout(300)

    # Engineering Lab and Weaver are lenses of Solariun, not global nav entries.
    for name, lens, owner in (
        ("engineering-lab", "engineering-lab", "solariun-open-engineering-lab"),
        ("weaver", "weaver", "solariun-open-weaver"),
    ):
        page.goto(f"{base}/solariun", wait_until="networkidle")
        page.wait_for_timeout(800)
        reached = _tap_until(page, f'[data-testid="surface-lens-{lens}"]', f"/solariun/{lens}")
        page.wait_for_timeout(700)
        lens_metrics = page.evaluate(MEASURE_JS)
        lens_shot = out / f"nav-walk-solariun-lens-{name}_{vp['name']}_{tag}.png"
        page.screenshot(path=str(lens_shot), full_page=False)
        results.append(
            {
                "state": f"nav-walk-solariun-lens-{name}",
                "viewport": vp["name"],
                "note": "" if reached else "the lens control is absent on this revision",
                "expected_path": f"/solariun/{lens}",
                "reached": lens_metrics["path"] == f"/solariun/{lens}",
                "metrics": lens_metrics,
                "screenshot": str(lens_shot.relative_to(HERE)),
            }
        )
        _tap_until(page, f'[data-testid="{owner}"]', f"/{name}")
        page.wait_for_timeout(900)
        metrics = page.evaluate(MEASURE_JS)
        shot = out / f"nav-walk-{name}_{vp['name']}_{tag}.png"
        page.screenshot(path=str(shot), full_page=False)
        results.append(
            {
                "state": f"nav-walk-{name}",
                "viewport": vp["name"],
                "expected_path": f"/{name}",
                "reached": metrics["path"] == f"/{name}",
                "metrics": metrics,
                "screenshot": str(shot.relative_to(HERE)),
            }
        )


def _assertions(entry: dict, vp: dict) -> list[str]:
    m = entry["metrics"]
    failures: list[str] = []
    where = f"{entry['state']} {vp['name']}"
    if m["docOverflow"] > 1:
        failures.append(f"{where}: document overflows horizontally by {m['docOverflow']}px")
    panel = m.get("panel")
    if panel:
        if panel["x"] < -1 or panel["y"] < -1:
            failures.append(f"{where}: drawer panel starts off-viewport ({panel})")
        if panel["x"] + panel["w"] > m["viewport"]["w"] + 1:
            failures.append(f"{where}: drawer panel is wider than the viewport ({panel})")
        if panel["y"] + panel["h"] > m["viewport"]["h"] + 1:
            failures.append(f"{where}: drawer panel is taller than the viewport ({panel})")
        if not m["composerVisible"]:
            failures.append(f"{where}: the drawer composer is not visible")
        if not m["closeVisible"]:
            failures.append(f"{where}: the drawer close control is not visible")
        if "live turn" not in m["liveEyebrow"].lower():
            failures.append(
                f"{where}: the drawer does not name a live turn ({m['liveEyebrow']!r})"
            )
        if "does not perform" not in m["liveNote"].lower():
            failures.append(
                f"{where}: the live note does not state what the drawer will not do ({m['liveNote']!r})"
            )
        if m.get("historyAside"):
            failures.append(
                f"{where}: stored threads are still an unlabelled sibling column "
                f"({m['historyAside']['h']}px), not a disclosure"
            )
        if not m["historyIsDisclosure"]:
            failures.append(f"{where}: stored threads are not a disclosure")
        if entry["state"] in HISTORY_DEFAULT_CLOSED and vp["width"] < 1024 and m["historyOpen"]:
            failures.append(f"{where}: stored threads are open by default below 1024px")
        thread = m.get("thread") or {"h": 0}
        if vp["width"] < 1024 and panel and thread["h"] < panel["h"] * MIN_THREAD_SHARE_MOBILE:
            failures.append(
                f"{where}: transcript is {thread['h']}px of a {panel['h']}px drawer "
                f"(< {int(MIN_THREAD_SHARE_MOBILE * 100)}%)"
            )
    if entry["state"].startswith("solariun-selected"):
        scope = m.get("scopeText", "")
        if "SELECTED" not in scope:
            failures.append(f"{where}: the scope panel does not name a selected project ({scope[:80]!r})")
        if not m.get("runtimeCanvas"):
            failures.append(f"{where}: the selected project's runtime canvas did not render")
    if entry["state"] == "solariun-runtime":
        # This state opens the disclosure on purpose: the raw contract must be
        # reachable. That it is *closed by default* is asserted on the state that
        # does not open it.
        if m.get("diagnosticsOpen") is not True:
            failures.append(f"{where}: the raw runtime contract did not expand")
    if entry["state"] == "solariun-selected" and m.get("diagnosticsOpen") is not False:
        failures.append(f"{where}: raw runtime contract is open by default, not a disclosure")
    if entry.get("click_fallbacks"):
        # The base revision's identity banner intercepted the header controls, so
        # a pointer click could not land. An asserting run must not need the
        # fallback: this is the banner-layering regression, observed.
        failures.append(
            f"{where}: a pointer click was intercepted, needed the fallback "
            f"({', '.join(entry['click_fallbacks'])})"
        )
    if entry["state"] == "long-scroll":
        # A long surface must not carry the navigation off the top of the
        # window: the desktop column stays pinned, and the phone keeps the
        # header's menu control, which is the sticky one at that width.
        if vp["width"] >= 768 and not m["navVisible"]:
            failures.append(f"{where}: navigation left the viewport on a long page (scrollY {m['scrollY']})")
        if vp["width"] < 768 and not m["menuVisible"]:
            failures.append(f"{where}: the mobile menu control left the viewport (scrollY {m['scrollY']})")
    if entry["state"].startswith("nav-walk"):
        if not entry["reached"]:
            failures.append(f"{where}: navigation did not reach {entry['expected_path']}")
    return failures


def _write_summary(
    path: str, tag: str, results: list[dict], failures: list[str], skipped: list[str]
) -> None:
    """A reviewer reads the run page, not the artifact: put the table there."""
    lines = [f"### Surface evidence (`{tag}`)", "", "| state | viewport | path | overflow | history | nav |", "|---|---|---|---|---|---|"]
    for r in results:
        m = r["metrics"]
        hist = "aside" if m.get("historyAside") else ("disclosure" if m.get("historyIsDisclosure") else "—")
        nav = "yes" if m.get("navVisible") or m.get("menuVisible") else "no"
        if r.get("not_applicable"):
            hist = nav = "n/a"
        lines.append(
            f"| {r['state']} | {r['viewport']} | `{m['path']}` | {m['docOverflow']} | {hist} | {nav} |"
        )
    if skipped:
        lines += ["", "**Not applicable** — a property of the workspace, not of the interface:", ""]
        lines += [f"- {line}" for line in skipped]
    if failures:
        lines += ["", f"**{len(failures)} failure(s)**", ""] + [f"- {f}" for f in failures]
    else:
        lines += ["", "No contract failures." if tag == "after" else "Base revision captured (not asserted)."]
    with open(path, "a", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--tag", default="after", choices=["after", "before"])
    parser.add_argument(
        "--capture-only",
        action="store_true",
        help="Capture without asserting (used for the base revision).",
    )
    parser.add_argument(
        "--summary",
        default=None,
        help="Append a markdown table of the run to this file (e.g. $GITHUB_STEP_SUMMARY).",
    )
    parser.add_argument("--subject", default="ao005-layout-evidence")
    parser.add_argument("--identity-label", default="DISPOSABLE TEST IDENTITY (dev-mode, not Firebase)")
    args = parser.parse_args()

    base = args.base_url.rstrip("/")
    OUT.mkdir(parents=True, exist_ok=True)
    results: list[dict] = []
    failures: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch()
        for vp in VIEWPORTS:
            ctx_args = {"viewport": {"width": vp["width"], "height": vp["height"]}}
            if vp.get("dpr"):
                ctx_args["device_scale_factor"] = vp["dpr"]
            if vp.get("touch"):
                ctx_args["has_touch"] = True
                ctx_args["is_mobile"] = True
            ctx = browser.new_context(**ctx_args)
            page = ctx.new_page()
            page_errors: list[str] = []
            skipped: list[str] = []
            page.on("pageerror", lambda e: page_errors.append(str(e)[:200]))
            # One subject per viewport: the backend rate-limits identity
            # verification per subject, and a single subject exhausts its budget
            # partway through the mobile walk (measured: the second /solariun
            # visit rendered the auth threshold).
            subject = f"{args.subject}-{vp['name'].split('_')[0]}"
            page.add_init_script(
                f"window.__ARKADIA_TEST_IDENTITY_SUBJECT__ = {json.dumps(subject)};"
            )

            for state in STATES:
                CLICK_FALLBACKS.clear()
                page.goto(f"{base}{state['route']}", wait_until="networkidle")
                prepare_error = None
                not_applicable = None
                if "prepare" in state:
                    # A base-revision capture must survive a state the base
                    # cannot reach (a control that did not exist yet). The
                    # failure is recorded with the screenshot, not raised.
                    try:
                        state["prepare"](page)
                    except NoProjectsInWorkspace as exc:
                        not_applicable = str(exc)
                    except Exception as exc:  # noqa: BLE001 - evidence, not control flow
                        prepare_error = f"{type(exc).__name__}: {str(exc).splitlines()[0][:160]}"
                page.wait_for_timeout(700)
                metrics = page.evaluate(MEASURE_JS)
                shot = OUT / f"{state['id']}_{vp['name']}_{args.tag}.png"
                page.screenshot(path=str(shot), full_page=False)
                entry = {
                    "state": state["id"],
                    "label": state["label"],
                    "viewport": vp["name"],
                    "identity": args.identity_label,
                    "metrics": metrics,
                    "page_errors": page_errors[:3],
                    "prepare_error": prepare_error,
                    "not_applicable": not_applicable,
                    "click_fallbacks": list(CLICK_FALLBACKS),
                    "screenshot": str(shot.relative_to(HERE)),
                }
                page_errors.clear()
                if not args.capture_only and not not_applicable:
                    entry["failures"] = _assertions(entry, vp)
                    failures.extend(entry["failures"])
                elif not_applicable:
                    entry["failures"] = []
                    skipped.append(f"{state['id']} {vp['name']}: {not_applicable}")
                results.append(entry)

            if vp["width"] < 1024:
                _nav_walk(page, base, OUT, vp, args.tag, results)
                if not args.capture_only:
                    for entry in results:
                        if entry.get("viewport") == vp["name"] and entry["state"].startswith("nav-walk"):
                            entry["failures"] = _assertions(entry, vp)
                            failures.extend(entry["failures"])

            ctx.close()
        browser.close()

    report = {
        "generated_by": "render_check_surfaces.py",
        "tag": args.tag,
        "base_url": base,
        "identity_label": args.identity_label,
        "capture_only": args.capture_only,
        "results": results,
        "failures": failures,
        # A capture-only run asserts nothing, so it cannot claim a verdict.
        "verdict": ("CAPTURED" if args.capture_only else ("PASS" if not failures else "FAIL")),
    }
    (OUT / f"surfaces_{args.tag}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(json.dumps({f"{r['state']} {r['viewport']}": {k: r["metrics"][k] for k in (
        "path", "docOverflow", "historyOpen", "runtimeCanvas")} for r in results}, indent=2))
    if args.summary:
        _write_summary(args.summary, args.tag, results, failures, skipped)
    print()
    if skipped:
        print("NOT APPLICABLE (a property of the workspace, not of the interface):")
        for line in skipped:
            print(" -", line)
        print()
    if failures:
        print("FAILURES:")
        for f in failures:
            print(" -", f)
        return 1
    print("PASS: every captured surface state satisfies the evidence contract" if not args.capture_only
          else "CAPTURED: base-revision states recorded without assertion")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
