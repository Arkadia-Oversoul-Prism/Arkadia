"""Rendered narrow-viewport acceptance for the Knowledge OS timeline.

Uses the real KnowledgePage and KnowledgeTimelinePanel in Chromium. The timeline
API response is deterministic synthetic fixture data containing long unbroken
tokens so wrapping is exercised even when the disposable backend has no events.
All other page requests use the disposable CI backend/test identity.
"""
from __future__ import annotations

import json
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE_URL = "http://127.0.0.1:5200"
OUT = Path(__file__).resolve().parent / "render_evidence"
VIEWPORTS = [320, 360, 375, 390]
LONG_EVENT_TYPE = "timeline_event_with_a_deliberately_long_unbroken_identifier_0123456789"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    results = []
    failures = []

    with sync_playwright() as p:
        browser = p.chromium.launch()
        for width in VIEWPORTS:
            context = browser.new_context(
                viewport={"width": width, "height": 844},
                device_scale_factor=2,
                is_mobile=True,
                has_touch=True,
            )
            page = context.new_page()

            def timeline_fixture(route):
                route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps([{
                        "id": 987654,
                        "event_type": LONG_EVENT_TYPE,
                        "payload": {
                            "summary": "A long synthetic timeline payload verifies wrapping at narrow widths."
                        },
                        "note_id": None,
                        "project_id": None,
                        "provider": None,
                        "persona": None,
                        "user_id": "disposable-owner",
                        "created_at": "2026-12-26T12:00:00.000Z",
                    }]),
                )

            page.route("**/api/knowledge/timeline*", timeline_fixture)
            page.goto(f"{BASE_URL}/knowledge", wait_until="networkidle", timeout=60000)
            page.wait_for_selector('[data-testid="knowledge-timeline-panel"]', timeout=30000)
            page.wait_for_selector('[data-testid="knowledge-timeline-event-987654"]', timeout=30000)

            metrics = page.evaluate("""() => {
              const panel = document.querySelector('[data-testid="knowledge-timeline-panel"]');
              const events = document.querySelector('[data-testid="knowledge-timeline-events"]');
              const row = document.querySelector('[data-testid="knowledge-timeline-event-987654"]');
              const eventType = row?.querySelector('p');
              const rect = (el) => {
                const r = el.getBoundingClientRect();
                return { x: Math.round(r.x), right: Math.round(r.right), width: Math.round(r.width) };
              };
              const overflowNodes = [...panel.querySelectorAll('*')].filter(el =>
                !el.classList.contains('sr-only') &&
                getComputedStyle(el).visibility !== 'hidden' &&
                el.getBoundingClientRect().width > 0 &&
                el.scrollWidth > el.clientWidth + 1
              ).map(el => ({
                tag: el.tagName,
                testid: el.getAttribute('data-testid'),
                className: String(el.className || '').slice(0, 160),
                scrollWidth: el.scrollWidth,
                clientWidth: el.clientWidth
              }));
              return {
                viewport: window.innerWidth,
                document: { scrollWidth: document.documentElement.scrollWidth, clientWidth: document.documentElement.clientWidth },
                panel: { ...rect(panel), scrollWidth: panel.scrollWidth, clientWidth: panel.clientWidth },
                events: { ...rect(events), scrollWidth: events.scrollWidth, clientWidth: events.clientWidth },
                row: rect(row),
                eventTypeOverflowWrap: eventType ? getComputedStyle(eventType).overflowWrap : null,
                identityBanner: Boolean(document.querySelector('[data-testid="test-identity-banner"]')),
                overflowNodes
              };
            }""")
            # Capture the timeline itself in the live viewport, not only as a
            # full-page image (fixed mobile navigation would otherwise appear
            # over unrelated lower-page content in the stitched screenshot).
            page.evaluate("""() => {
              const action = document.querySelector('[data-testid="knowledge-timeline-load-older"]');
              const nav = document.querySelector('nav[aria-label="Primary navigation (mobile)"]');
              const actionBottom = action.getBoundingClientRect().bottom;
              const navTop = nav ? nav.getBoundingClientRect().top : window.innerHeight;
              // The panel can be taller than the viewport at 320px. Measure the
              // end-of-timeline action instead of requiring the entire card to
              // fit at once: scrolling must bring the final control above the
              // fixed mobile navigation so it remains reachable.
              window.scrollBy(0, actionBottom - (navTop - 16));
            }""")
            page.wait_for_timeout(150)
            visible = page.evaluate("""() => {
              const action = document.querySelector('[data-testid="knowledge-timeline-load-older"]');
              const nav = document.querySelector('nav[aria-label="Primary navigation (mobile)"]');
              const a = action.getBoundingClientRect();
              const n = nav?.getBoundingClientRect();
              return {
                actionTop: Math.round(a.top),
                actionBottom: Math.round(a.bottom),
                navTop: n ? Math.round(n.top) : null,
                actionNavOverlap: n ? Math.max(0, Math.min(a.bottom, n.bottom) - Math.max(a.top, n.top)) : 0
              };
            }""")
            metrics["visibleViewport"] = visible
            page.screenshot(path=str(OUT / f"knowledge_timeline_{width}.png"), full_page=False)
            results.append(metrics)

            if metrics["document"]["scrollWidth"] > width + 1:
                failures.append(f"{width}px: document horizontal overflow {metrics['document']['scrollWidth'] - width}px")
            if metrics["panel"]["x"] < 0 or metrics["panel"]["right"] > width + 1:
                failures.append(f"{width}px: timeline panel escapes viewport: {metrics['panel']}")
            if metrics["panel"]["scrollWidth"] > metrics["panel"]["clientWidth"] + 1:
                failures.append(f"{width}px: timeline panel has internal horizontal overflow")
            if metrics["events"]["scrollWidth"] > metrics["events"]["clientWidth"] + 1:
                failures.append(f"{width}px: timeline event list has internal horizontal overflow")
            if metrics["eventTypeOverflowWrap"] not in ("break-word", "anywhere"):
                failures.append(f"{width}px: event type is not configured to wrap ({metrics['eventTypeOverflowWrap']})")
            if metrics["overflowNodes"]:
                failures.append(f"{width}px: descendant overflow nodes: {metrics['overflowNodes']}")
            if metrics["visibleViewport"]["actionNavOverlap"] > 1:
                failures.append(f"{width}px: fixed mobile navigation obscures the final timeline action")
            if metrics["visibleViewport"]["actionTop"] < 0:
                failures.append(f"{width}px: final timeline action is outside the visible viewport")
            if not metrics["identityBanner"]:
                failures.append(f"{width}px: disposable authenticated test identity banner missing")

            context.close()
        browser.close()

    report = {"viewports": results, "failures": failures}
    (OUT / "knowledge_timeline_narrow_viewports.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    if failures:
        raise SystemExit(1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
