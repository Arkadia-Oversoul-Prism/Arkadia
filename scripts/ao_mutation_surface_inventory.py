#!/usr/bin/env python3
"""Inventory every mutation boundary in Arkadia One.

Produces machine-readable evidence for the execution-authority programme rather
than a hand-typed list that drifts. Two classes are scanned:

  * HTTP mutation routes (POST/PUT/PATCH/DELETE) in ``api/`` — with the
    authorization dependency found in the handler, or the absence of one.
  * Non-HTTP mutation surfaces — database gateways, JSON store writers, GitHub
    write calls, deployment/process actions, background loops.

    python3 scripts/ao_mutation_surface_inventory.py --json out.json --md out.md

The classification is textual and deliberately conservative: "no auth token
found" means exactly that, not "proven unauthenticated". Each row carries the
file and line so a reviewer can check it.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

ROUTE_RE = re.compile(r"@(?:router|app)\.(get|post|put|patch|delete)\(\s*[\"']([^\"']+)[\"']")
DEF_RE = re.compile(r"^(?:async\s+)?def\s+(\w+)\s*\(")

AUTH_TOKENS = {
    "require_auth": "bearer-auth",
    "require_sovereign": "sovereign-access-level>=3",
    "require_operator": "operator-role",
    "get_current_user": "bearer-auth",
    "_get_current_user": "bearer-auth",
    "_optional_user_id": "optional-bearer",
    "Depends(require_": "dependency-guard",
    "verify_natlas_tester_token": "scoped-tester-capability",
}

NON_HTTP_PATTERNS = [
    ("db-gateway", r"\bdef execute\(", ["persistence", "knowledge"]),
    ("json-store-write", r"def _save\(|json\.dump\(", ["api"]),
    ("github-write", r"api\.github\.com[^\n]*(POST|PUT|PATCH|DELETE)|\"method\":\s*\"(POST|PUT|PATCH|DELETE)\"|create_pull_request|gh\s+pr\s+create", ["lab", "weaver", "api", "scripts"]),
    ("git-write", r"subprocess[^\n]*git|git\s+push|\"push\"", ["lab", "weaver", "scripts", "solspire"]),
    ("deploy-action", r"render\.com|vercel|flyctl|kubectl|docker\s+push|ssh\s", ["scripts", "deploy", "ops", "Dockerfile", "render.yaml"]),
    ("external-integration", r"requests\.(post|put|patch|delete)|httpx\.(post|put|patch|delete)|urlopen\(", ["api", "distribution", "corpus"]),
    ("background-loop", r"while True|create_task\(|AsyncIOScheduler|schedule\.every", ["api", "lab", "weaver", "solspire", "knowledge"]),
]


def scan_routes() -> list[dict]:
    rows = []
    for path in sorted((ROOT / "api").glob("*.py")):
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        for index, line in enumerate(lines):
            match = ROUTE_RE.search(line)
            if not match:
                continue
            method, route = match.group(1).upper(), match.group(2)
            if method == "GET":
                continue
            handler, signature, body = "", "", []
            for probe in range(index + 1, min(index + 40, len(lines))):
                def_match = DEF_RE.match(lines[probe])
                if def_match:
                    handler = def_match.group(1)
                    cursor = probe
                    while cursor < len(lines) and "):" not in lines[cursor]:
                        signature += lines[cursor]
                        cursor += 1
                    signature += lines[cursor] if cursor < len(lines) else ""
                    for body_line in lines[cursor + 1:cursor + 60]:
                        if ROUTE_RE.search(body_line):
                            break
                        body.append(body_line)
                    break
            scope = signature + "\n" + "\n".join(body)
            found = sorted({label for token, label in AUTH_TOKENS.items() if token in scope})
            rows.append({
                "method": method,
                "path": route,
                "handler": handler,
                "file": str(path.relative_to(ROOT)),
                "line": index + 1,
                "auth_mechanisms": found,
                "enforcement": "handler-local" if found else "NONE-DETECTED",
            })
    return rows


def scan_non_http() -> list[dict]:
    rows = []
    for kind, pattern, scope in NON_HTTP_PATTERNS:
        regex = re.compile(pattern)
        for base in scope:
            target = ROOT / base
            paths = [target] if target.is_file() else sorted(target.rglob("*")) if target.is_dir() else []
            for path in paths:
                if not path.is_file() or path.suffix not in {".py", ".yml", ".yaml", ".sh", ""}:
                    continue
                if "node_modules" in path.parts or "__pycache__" in path.parts:
                    continue
                try:
                    text = path.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                for number, line in enumerate(text.splitlines(), 1):
                    if regex.search(line):
                        rows.append({
                            "kind": kind,
                            "file": str(path.relative_to(ROOT)),
                            "line": number,
                            "text": line.strip()[:160],
                        })
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="")
    ap.add_argument("--md", default="")
    args = ap.parse_args()

    routes = scan_routes()
    surfaces = scan_non_http()
    unauth = [r for r in routes if not r["auth_mechanisms"]]
    by_file: dict[str, int] = {}
    for row in routes:
        by_file[row["file"]] = by_file.get(row["file"], 0) + 1

    report = {
        "repository": "Arkadia-Oversoul-Prism/Arkadia",
        "generated_by": "scripts/ao_mutation_surface_inventory.py",
        "mutation_routes": len(routes),
        "routes_with_no_auth_token_in_handler": len(unauth),
        "routes_by_file": dict(sorted(by_file.items(), key=lambda kv: -kv[1])),
        "routes": routes,
        "non_http_surfaces": surfaces,
        "non_http_counts": {},
    }
    counts: dict[str, int] = {}
    for row in surfaces:
        counts[row["kind"]] = counts.get(row["kind"], 0) + 1
    report["non_http_counts"] = dict(sorted(counts.items()))

    print(json.dumps({k: v for k, v in report.items() if k not in {"routes", "non_http_surfaces"}}, indent=2))
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if args.md:
        lines = [
            "# Mutation surface inventory (generated)",
            "",
            f"Generated by `scripts/ao_mutation_surface_inventory.py` from the working tree.",
            f"Mutation routes: **{report['mutation_routes']}**; with no auth token found in the handler: "
            f"**{report['routes_with_no_auth_token_in_handler']}**.",
            "",
            "| method | path | handler | file:line | auth found |",
            "|---|---|---|---|---|",
        ]
        for row in routes:
            auth = ", ".join(row["auth_mechanisms"]) or "**NONE DETECTED**"
            lines.append(
                f"| {row['method']} | `{row['path']}` | `{row['handler']}` | "
                f"`{row['file']}:{row['line']}` | {auth} |"
            )
        lines += ["", "## Non-HTTP surfaces", "", "| kind | file:line | text |", "|---|---|---|"]
        for row in surfaces:
            lines.append(f"| {row['kind']} | `{row['file']}:{row['line']}` | `{row['text']}` |")
        Path(args.md).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
