#!/usr/bin/env python
"""Judge a product adapter's declared platform dependencies against the platform.

Usage:

    python scripts/arkadia_adapter_conformance.py                 # every fixture manifest
    python scripts/arkadia_adapter_conformance.py --manifest p.json [--manifest q.json]
    python scripts/arkadia_adapter_conformance.py --json

Exit status is 0 only when every manifest is conformant. A non-zero exit is the
verdict, not a crash: it means the declaration and the platform disagree.

This is a static oracle. It performs no request and needs no credential, so it
can run in CI on every pull request. It does not prove the adapter works against
a running deployment; that needs an authorised identity and is a separate,
human-run step.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from solspire.platform_adapter_conformance import (  # noqa: E402
    check_paths,
    platform_facts,
    report,
)

DEFAULT_MANIFEST_DIR = REPO_ROOT / "tests" / "fixtures" / "adapter_conformance"


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--manifest",
        action="append",
        default=None,
        metavar="PATH",
        help="adapter conformance manifest; repeatable (default: every fixture)",
    )
    parser.add_argument("--json", action="store_true", help="machine-readable report")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    if args.manifest:
        paths = [Path(p) for p in args.manifest]
    else:
        paths = sorted(DEFAULT_MANIFEST_DIR.glob("*.json"))

    if not paths:
        print(f"no manifests found under {DEFAULT_MANIFEST_DIR}", file=sys.stderr)
        return 2

    facts = platform_facts()
    results = check_paths(paths, facts)
    data = report(results, facts)

    if args.json:
        print(json.dumps(data, indent=2, sort_keys=True))
    else:
        print(f"platform {facts.platform_path} contract {facts.contract_version}")
        print(f"catalogue: {', '.join(sorted(facts.products))}")
        print(f"installation states: {', '.join(sorted(facts.installation_states))}")
        print(f"served GET routes: {len(facts.get_routes)}")
        for entry in data["manifests"]:
            verdict = "CONFORMANT" if entry["conformant"] else "NON-CONFORMANT"
            print(f"\n{entry['manifest']}: {verdict}")
            for finding in entry["findings"]:
                print(f"  {finding['code']}: {finding['detail']}")

    return 0 if data["conformant"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
