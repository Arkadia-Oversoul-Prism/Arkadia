#!/usr/bin/env python3
"""Report execution-authority coverage over the mutation surface.

Coverage is a number that can be printed and a gate that can go red, not a
claim. A mutation route counts as covered only when it is listed in `WIRED`
(it calls the gate) — being present in the operation registry is necessary but
not sufficient.

    python3 scripts/ao_execution_authority_coverage.py            # report
    python3 scripts/ao_execution_authority_coverage.py --strict   # exit 1 if uncovered
    python3 scripts/ao_execution_authority_coverage.py --json out.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.ao_mutation_surface_inventory import scan_routes  # noqa: E402

#: Routes that call the execution-authority gate. Add an entry only with a test.
WIRED: dict[tuple[str, str], str] = {
    ("POST", "/api/provider-keys"): "provider_key.write",
    ("DELETE", "/api/provider-keys/{provider}"): "provider_key.delete",
    ("PATCH", "/api/provider-keys/{provider}/reset-quota"): "provider_key.quota_reset",
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--json", default="")
    args = parser.parse_args()

    routes = scan_routes()
    covered, uncovered = [], []
    for route in routes:
        key = (route["method"], route["path"])
        entry = {
            "method": route["method"],
            "path": route["path"],
            "file": route["file"],
            "operation": WIRED.get(key, ""),
        }
        (covered if key in WIRED else uncovered).append(entry)

    total = len(routes)
    report = {
        "mutation_routes": total,
        "covered": len(covered),
        "uncovered": len(uncovered),
        "coverage_percent": round(100.0 * len(covered) / total, 1) if total else 0.0,
        "covered_routes": covered,
        "uncovered_routes": uncovered,
    }
    print(json.dumps({k: v for k, v in report.items() if not k.endswith("_routes")}, indent=2))
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if args.strict and uncovered:
        print(f"FAIL: {len(uncovered)} mutation routes are not gated", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
