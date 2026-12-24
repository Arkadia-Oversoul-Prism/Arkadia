"""Capture Arkadia One responsive and interaction evidence.

Runs the real application (the `harness.html` entry point mounts the same
providers, shell, console, inspector and lenses) against deterministic local
fixtures, at every viewport the commission names, and records what it actually
observed: horizontal overflow, console errors, and which surfaces rendered.

Every image is harness evidence. It is not an authenticated acceptance run.

Usage:
    python verification/capture.py [--port 5199] [--json]
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

APP = Path(__file__).resolve().parent.parent
OUT = APP / "verification" / "flagship-one"

PROJECT_ID = "7f3c2a1e-0000-4000-8000-00000000c0de"

VIEWPORTS = [
    ("small-mobile", 360, 800),
    ("standard-mobile", 390, 844),
    ("large-mobile", 430, 932),
    ("tablet", 768, 1024),
    ("compact-desktop", 1024, 768),
    ("desktop", 1280, 800),
    ("large-desktop", 1440, 900),
]


def chromium_path() -> str | None:
    for candidate in ("/usr/bin/chromium", "/usr/bin/chromium-browser", "/usr/bin/google-chrome"):
        if Path(candidate).exists():
            return candidate
    return shutil.which("chromium") or shutil.which("google-chrome")


def start_dev_server(port: int) -> subprocess.Popen:
    env = dict(os.environ, VITE_ARKADIA_TEST_IDENTITY="1", CI="1")
    process = subprocess.Popen(
        ["corepack", "pnpm", "exec", "vite", "--port", str(port), "--strictPort", "--host", "127.0.0.1"],
        cwd=APP,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    deadline = time.time() + 90
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/harness.html", timeout=2) as response:
                if response.status == 200:
                    return process
        except Exception:
            time.sleep(0.5)
    process.terminate()
    raise RuntimeError("The Vite dev server did not become ready within 90s.")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=5199)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    from playwright.sync_api import sync_playwright

    OUT.mkdir(parents=True, exist_ok=True)
    executable = chromium_path()
    server = start_dev_server(args.port)
    base = f"http://127.0.0.1:{args.port}/harness.html"
    report: dict[str, object] = {"entry_point": "harness.html", "url": base, "viewports": []}

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=executable, args=["--no-sandbox"])

            for name, width, height in VIEWPORTS:
                context = browser.new_context(
                    viewport={"width": width, "height": height},
                    device_scale_factor=2 if width < 768 else 1,
                    is_mobile=width < 768,
                    has_touch=width < 768,
                )
                page = context.new_page()
                console_errors: list[str] = []
                page.on("console", lambda message: console_errors.append(message.text) if message.type == "error" else None)
                page.on("pageerror", lambda error: console_errors.append(str(error)))

                page.goto(base, wait_until="networkidle")
                page.wait_for_selector('[data-testid="conversation-canvas"]', timeout=20000)
                page.wait_for_timeout(500)

                entry: dict[str, object] = {"viewport": name, "width": width, "height": height, "shots": []}

                def shot(label: str) -> None:
                    path = OUT / f"{name}-{label}.png"
                    page.screenshot(path=str(path))
                    entry["shots"].append(path.name)

                def metrics() -> dict[str, object]:
                    return page.evaluate(
                        """() => ({
                          scrollWidth: document.documentElement.scrollWidth,
                          innerWidth: window.innerWidth,
                          overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
                          tabbar: !!document.querySelector('[data-testid="mobile-tabbar"]'),
                          tabbarVisible: (() => {
                            const el = document.querySelector('.workspace-mobile-nav');
                            if (!el) return false;
                            return getComputedStyle(el).display !== 'none';
                          })(),
                          canvasBarVisible: (() => {
                            const el = document.querySelector('.workspace-canvas-bar');
                            if (!el) return false;
                            return getComputedStyle(el).display !== 'none';
                          })(),
                          // The desktop shell is a layout, not a decoration: at >=1024 the
                          // rail and the context column must be on screen. Without these the
                          // harness passed while a stylesheet override had removed both.
                          railVisible: (() => {
                            const el = document.querySelector('.workspace-rail');
                            if (!el) return false;
                            const box = el.getBoundingClientRect();
                            return getComputedStyle(el).display !== 'none' && box.width > 0 && box.height > 0;
                          })(),
                          inspectorVisible: (() => {
                            const el = document.querySelector('.workspace-inspector');
                            if (!el) return false;
                            const box = el.getBoundingClientRect();
                            return getComputedStyle(el).display !== 'none' && box.width > 0 && box.height > 0;
                          })(),
                          navTriggerVisible: (() => {
                            const el = document.querySelector('.workspace-nav-trigger');
                            if (!el) return false;
                            const box = el.getBoundingClientRect();
                            return getComputedStyle(el).display !== 'none' && box.width > 0 && box.height > 0;
                          })(),
                          smallTargets: Array.from(document.querySelectorAll('button')).filter((b) => {
                            const r = b.getBoundingClientRect();
                            if (r.width === 0 && r.height === 0) return false;
                            return r.height < 24;
                          }).length,
                        })"""
                    )

                entry["landing"] = metrics()
                shot("01-conversation")

                # Select the canonical project, then open its console.
                row = f'[data-testid="project-row-{PROJECT_ID}"]'
                if width < 1024:
                    page.click('[data-testid="mobile-tab-menu"]')
                    page.wait_for_timeout(350)
                    shot("02-nav-sheet")
                    page.click(row)
                    page.wait_for_timeout(400)
                    page.click('[data-testid="rail-open-project"]')
                    page.wait_for_timeout(300)
                    page.click('[data-testid="workspace-close-nav"]')
                else:
                    page.click(row)
                    page.wait_for_timeout(400)
                    page.click('[data-testid="rail-open-project"]')
                page.wait_for_timeout(300)
                page.wait_for_selector('[data-testid="project-workspace"]', timeout=10000)
                page.wait_for_timeout(500)
                entry["project"] = metrics()
                shot("03-project-overview")

                # Files: list, then a rendered Markdown preview.
                page.click('[data-testid="project-tab-files"]')
                page.wait_for_selector('[data-testid="files-workspace"]', timeout=10000)
                page.wait_for_timeout(400)
                shot("04-files-list")
                page.click('[data-testid="file-row-file-md"] .file-row-open')
                page.wait_for_selector('[data-testid="markdown-preview"]', timeout=10000)
                page.wait_for_timeout(400)
                entry["file_preview"] = page.evaluate(
                    """() => {
                      const el = document.querySelector('.files-preview-panel');
                      const r = el ? el.getBoundingClientRect() : null;
                      return {
                        previewHeight: r ? Math.round(r.height) : 0,
                        listHidden: (() => {
                          const list = document.querySelector('.files-list-panel');
                          return list ? getComputedStyle(list).display === 'none' : false;
                        })(),
                      };
                    }"""
                )
                shot("05-file-preview")

                # Artifacts (Solariun canvas).
                page.click('[data-testid="project-tab-artifacts"]')
                page.wait_for_selector('[data-testid="artifacts-workspace"]', timeout=10000)
                page.wait_for_timeout(400)
                entry["artifacts"] = page.evaluate(
                    "() => ({ rows: document.querySelectorAll('.artifact-row').length, provenance: (document.querySelector('[data-testid=\"artifact-provenance\"]')||{}).textContent || '' })"
                )
                shot("06-artifacts")

                # Knowledge lens.
                page.click('[data-testid="project-tab-knowledge"]')
                page.wait_for_selector('[data-testid="knowledge-panel"]', timeout=10000)
                page.wait_for_timeout(500)
                shot("07-knowledge")

                # Activity and evidence.
                page.click('[data-testid="project-tab-activity"]')
                page.wait_for_selector('[data-testid="activity-workspace"]', timeout=10000)
                page.wait_for_timeout(500)
                entry["activity"] = page.evaluate(
                    "() => ({ events: document.querySelectorAll('.activity-entry').length, evidence: document.querySelectorAll('.evidence-entry').length })"
                )
                shot("08-activity")

                # Missions (governed execution surface).
                page.click('[data-testid="project-tab-missions"]')
                page.wait_for_selector('[data-testid="arkadia-one-mission"]', timeout=10000)
                page.wait_for_timeout(600)
                shot("09-missions")

                # Context inspector: inline column on desktop, sheet below 1280.
                if width >= 1280:
                    page.wait_for_selector('[data-testid="inspector"]', timeout=10000)
                else:
                    if width < 1024:
                        page.click('[data-testid="mobile-tab-context"]')
                    else:
                        page.click('[data-testid="workspace-toggle-inspector"]')
                    page.wait_for_timeout(400)
                page.wait_for_selector('[data-testid="inspector"]', timeout=10000)
                entry["inspector_sections"] = page.evaluate(
                    "() => Array.from(document.querySelectorAll('.inspector-section > summary')).map((n) => n.textContent.trim())"
                )
                shot("10-context-inspector")

                entry["console_errors"] = console_errors
                entry["final"] = metrics()
                report["viewports"].append(entry)
                context.close()

            browser.close()
    finally:
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()

    (OUT / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    failures = []
    for entry in report["viewports"]:
        label = entry["viewport"]
        if entry["landing"]["overflow"]:
            failures.append(f"{label}: horizontal overflow at landing ({entry['landing']['scrollWidth']} > {entry['landing']['innerWidth']})")
        if entry["project"]["overflow"]:
            failures.append(f"{label}: horizontal overflow in the project console")
        if entry["console_errors"]:
            failures.append(f"{label}: console errors: {entry['console_errors']}")
        expects_tabbar = entry["width"] < 1024
        if entry["landing"]["tabbarVisible"] != expects_tabbar:
            failures.append(f"{label}: bottom navigation visibility {entry['landing']['tabbarVisible']} (expected {expects_tabbar})")
        if entry["landing"]["canvasBarVisible"] == expects_tabbar:
            failures.append(f"{label}: canvas bar visibility {entry['landing']['canvasBarVisible']} conflicts with the mobile control surface")
        if not expects_tabbar:
            if not entry["landing"]["railVisible"]:
                failures.append(f"{label}: the navigation rail is not on screen at desktop width")
            if not entry["landing"]["inspectorVisible"]:
                failures.append(f"{label}: the context column is not on screen at desktop width")
            if entry["landing"]["navTriggerVisible"]:
                failures.append(f"{label}: a drawer trigger is shown beside the permanent rail")
        if len(entry["inspector_sections"]) != 8:
            failures.append(f"{label}: inspector exposed {len(entry['inspector_sections'])} sections, expected 8")

    summary = {
        "viewports": len(report["viewports"]),
        "failures": failures,
        "console_error_count": sum(len(e["console_errors"]) for e in report["viewports"]),
        "overflow_count": sum(1 for e in report["viewports"] if e["landing"]["overflow"] or e["project"]["overflow"]),
        "artifact_rows": {e["viewport"]: e["artifacts"]["rows"] for e in report["viewports"]},
        "activity_events": {e["viewport"]: e["activity"]["events"] for e in report["viewports"]},
        "evidence_entries": {e["viewport"]: e["activity"]["evidence"] for e in report["viewports"]},
    }
    report["summary"] = summary
    (OUT / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(f"captured {summary['viewports']} viewports into {OUT}")
        for key, value in summary.items():
            if key != "viewports":
                print(f"  {key}: {value}")
    if failures:
        print("\nFAILURES:", file=sys.stderr)
        for failure in failures:
            print(f"  - {failure}", file=sys.stderr)
        return 1
    print("\nAll responsive checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
