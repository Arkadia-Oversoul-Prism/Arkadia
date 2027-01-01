#!/usr/bin/env python
"""Derive a product adapter's conformance manifest from the adapter's own source.

Usage:

    python scripts/derive_adapter_manifest.py --product-repo ../church-media-os
    python scripts/derive_adapter_manifest.py --product-repo ../church-media-os --write \
        tests/fixtures/adapter_conformance/church-media-os.json
    python scripts/derive_adapter_manifest.py --product-repo ../church-media-os --verify \
        tests/fixtures/adapter_conformance/church-media-os.json

Why this exists
---------------
The manifest the oracle judges is a declaration about another repository. If a
human types it, it records what someone believed at the time, and the oracle's
verdict is only as current as that belief. This tool reads the adapter's own
`contract.ts` and `client.ts` and emits the declaration from them, so the
manifest can be regenerated from the revision it claims to describe.

What it will not do
-------------------
It never invents a value. A fact the adapter does not declare is reported as a
declaration gap and the run exits 3 with no manifest: an undeclared dependency
is a real defect in the product, and guessing it here would hide exactly the
drift this oracle exists to find.

Measured 2027-01-01: both products now declare every derived fact, so both
manifests are derived rather than typed. The Farm adapter declares
``ARKADIA_ERROR_ENVELOPE_PATH`` in its own ``contract.ts`` and derivation exits 0
against ``8c6c6ac``. (This paragraph previously named the Farm adapter as the
live example of a declaration gap. That was true when it was written and is now
stale, which is the drift this tool exists to expose - including in its own prose.)

Nothing here performs a request, opens a database or needs a credential. It
reads two files and one local git checkout.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

ADAPTER_DIR = Path("src") / "lib" / "integration" / "arkadia"
CONTRACT_FILE = "contract.ts"
CLIENT_FILE = "client.ts"
TOOL_NAME = "scripts/derive_adapter_manifest.py"

#: Manifest keys this tool derives. ``--verify`` compares exactly these, so a
#: key added here is judged the moment it is added rather than silently skipped.
DERIVED_KEYS: tuple[str, ...] = (
    "manifest_version",
    "product_id",
    "product_repo",
    "product_commit",
    "derived_from",
    "platform_path",
    "contract_version",
    "request_headers",
    "endpoints",
    "error_envelope_path",
    "error_request_id_path",
    "installation_states",
    "read_only",
)

_STRING_CONST = re.compile(r'export\s+const\s+(?P<name>[A-Z0-9_]+)\s*=\s*"(?P<value>[^"]*)"\s*;')
_LIST_CONST = re.compile(
    r"export\s+const\s+(?P<name>[A-Z0-9_]+)\s*=\s*\[(?P<body>[^\]]*)\]\s*as\s+const\s*;",
    re.S,
)
_LIST_ITEM = re.compile(r'"([^"]*)"')
_GET_JSON_CALL = re.compile(r'this\.getJson\(\s*token\s*,\s*(?P<lit>"[^"]*"|`[^`]*`)')
_TEMPLATE_INTERPOLATION = re.compile(r"\$\{\s*(?:encodeURIComponent\(\s*)?([A-Za-z_$][\w$]*)\s*\)?\s*\}")
_HTTP_METHOD = re.compile(r'method:\s*"([A-Z]+)"')
_HEADERS_BLOCK = re.compile(r"headers:\s*\{(?P<body>.*?)\n\s*\}", re.S)
_LITERAL_HEADER = re.compile(r"^\s*([A-Za-z][\w-]*)\s*:", re.M)
_COMPUTED_HEADER = re.compile(r"\[(?P<name>[A-Z0-9_]+)\]")


@dataclass
class Derivation:
    """A derived manifest plus every fact the adapter failed to declare."""

    manifest: dict[str, Any]
    gaps: list[dict[str, str]] = field(default_factory=list)

    @property
    def derivable(self) -> bool:
        return not self.gaps


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def parse_constants(source: str) -> dict[str, Any]:
    """Every `export const NAME = "..."` and `[...] as const` in the module."""
    constants: dict[str, Any] = {}
    for match in _STRING_CONST.finditer(source):
        constants[match.group("name")] = match.group("value")
    for match in _LIST_CONST.finditer(source):
        constants[match.group("name")] = _LIST_ITEM.findall(match.group("body"))
    return constants


def normalise_endpoint(literal: str) -> str:
    """Turn a TypeScript path literal into the route identity a manifest names.

    A template literal addresses the same route as the platform's `{param}`
    form, so the interpolation is reduced to a parameter placeholder. The
    interpolation's expression name is kept, because it is the only place the
    adapter states which value it substitutes.
    """
    body = literal[1:-1]
    return _TEMPLATE_INTERPOLATION.sub(r"{\1}", body)


def parse_endpoints(client_source: str) -> list[dict[str, str]]:
    """The read routes the client actually calls, in source order."""
    seen: list[dict[str, str]] = []
    for match in _GET_JSON_CALL.finditer(client_source):
        path = normalise_endpoint(match.group("lit"))
        endpoint = {"method": "GET", "path": path}
        if endpoint not in seen:
            seen.append(endpoint)
    return seen


def parse_http_methods(client_source: str) -> list[str]:
    return sorted({match.group(1).upper() for match in _HTTP_METHOD.finditer(client_source)})


def parse_request_headers(client_source: str, constants: dict[str, Any]) -> tuple[list[str], list[str]]:
    """Header names the client sends, resolving keys named by a constant.

    Returns the headers and the names of any constants the block references but
    the contract module does not define.
    """
    block = _HEADERS_BLOCK.search(client_source)
    if block is None:
        return [], []
    body = block.group("body")
    headers: list[str] = []
    unresolved: list[str] = []
    for name in _LITERAL_HEADER.findall(body):
        if name.lower() not in {header.lower() for header in headers}:
            headers.append(name)
    for name in _COMPUTED_HEADER.findall(body):
        value = constants.get(name)
        if not isinstance(value, str):
            unresolved.append(name)
            continue
        if value.lower() not in {header.lower() for header in headers}:
            headers.append(value)
    return headers, unresolved


def _git(repo: Path, *args: str) -> str | None:
    try:
        completed = subprocess.run(
            ["git", "-C", str(repo), *args],
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return completed.stdout.strip()


def _repo_slug(url: str) -> str | None:
    """`https://host/owner/name.git` and `git@host:owner/name` -> `owner/name`."""
    cleaned = url.strip().rstrip("/")
    if cleaned.endswith(".git"):
        cleaned = cleaned[: -len(".git")]
    cleaned = cleaned.replace(":", "/")
    parts = [part for part in cleaned.split("/") if part]
    if len(parts) < 2:
        return None
    return f"{parts[-2]}/{parts[-1]}"


def derive(product_repo: Path, *, derived_at: str | None = None) -> Derivation:
    """Read the adapter's declarations and build the manifest they imply."""
    adapter = product_repo / ADAPTER_DIR
    contract_path = adapter / CONTRACT_FILE
    client_path = adapter / CLIENT_FILE
    gaps: list[dict[str, str]] = []

    if not contract_path.is_file():
        gaps.append({"code": "CONTRACT_MODULE_ABSENT", "detail": str(contract_path)})
    if not client_path.is_file():
        gaps.append({"code": "CLIENT_MODULE_ABSENT", "detail": str(client_path)})
    if gaps:
        return Derivation(manifest={}, gaps=gaps)

    constants = parse_constants(_read(contract_path))
    client_source = _read(client_path)

    def declared(name: str, code: str) -> Any:
        if name not in constants:
            gaps.append(
                {
                    "code": code,
                    "detail": f"{CONTRACT_FILE} declares no {name}; the dependency is read by the "
                    "client but never stated, so a manifest cannot record it without guessing",
                }
            )
            return None
        return constants[name]

    product_id = declared("ARKADIA_PRODUCT_ID", "PRODUCT_ID_UNDECLARED")
    contract_version = declared("ARKADIA_CONTRACT_VERSION", "CONTRACT_VERSION_UNDECLARED")
    platform_path = declared("ARKADIA_PLATFORM_PATH", "PLATFORM_PATH_UNDECLARED")
    error_envelope_path = declared("ARKADIA_ERROR_ENVELOPE_PATH", "ERROR_ENVELOPE_PATH_UNDECLARED")
    installation_states = declared("ARKADIA_INSTALLATION_STATES", "INSTALLATION_STATES_UNDECLARED")
    error_request_id_path = constants.get("ARKADIA_ERROR_REQUEST_ID_PATH")

    headers, unresolved = parse_request_headers(client_source, constants)
    for name in unresolved:
        gaps.append(
            {
                "code": "HEADER_CONSTANT_UNDEFINED",
                "detail": f"{CLIENT_FILE} sends a header named by {name}, which {CONTRACT_FILE} does not define",
            }
        )
    if not headers:
        gaps.append(
            {
                "code": "REQUEST_HEADERS_UNDECLARED",
                "detail": f"{CLIENT_FILE} carries no readable headers block",
            }
        )

    endpoints = parse_endpoints(client_source)
    if not endpoints:
        gaps.append(
            {
                "code": "ENDPOINTS_UNDECLARED",
                "detail": f"{CLIENT_FILE} calls no path this tool can read; an empty list is not a pass",
            }
        )

    methods = parse_http_methods(client_source)
    if not methods:
        gaps.append(
            {
                "code": "HTTP_METHOD_UNDECLARED",
                "detail": f"{CLIENT_FILE} states no HTTP method, so read-only cannot be derived",
            }
        )

    commit = _git(product_repo, "rev-parse", "HEAD")
    if commit is None or len(commit) != 40:
        gaps.append(
            {
                "code": "PRODUCT_COMMIT_UNRESOLVED",
                "detail": f"{product_repo} is not a readable git checkout; a manifest must bind to a commit",
            }
        )
        commit = None

    remote = _git(product_repo, "remote", "get-url", "origin")
    repo_slug = _repo_slug(remote) if remote else None
    if repo_slug is None:
        gaps.append(
            {
                "code": "PRODUCT_REPO_UNRESOLVED",
                "detail": f"{product_repo} has no readable origin remote",
            }
        )

    if gaps:
        return Derivation(manifest={}, gaps=gaps)

    manifest: dict[str, Any] = {
        "manifest_version": "1",
        "product_id": product_id,
        "product_repo": repo_slug,
        "product_commit": commit,
        "derived_from": [f"{ADAPTER_DIR.as_posix()}/{CONTRACT_FILE}", f"{ADAPTER_DIR.as_posix()}/{CLIENT_FILE}"],
        "derived_at": derived_at or date.today().isoformat(),
        "derived_by": TOOL_NAME,
        "platform_path": platform_path,
        "contract_version": contract_version,
        "request_headers": headers,
        "endpoints": endpoints,
        "error_envelope_path": error_envelope_path,
        "installation_states": installation_states,
        "read_only": set(methods) == {"GET"},
    }
    if isinstance(error_request_id_path, list):
        manifest["error_request_id_path"] = error_request_id_path
    return Derivation(manifest=manifest)


def compare(manifest: dict[str, Any], committed: dict[str, Any]) -> list[dict[str, Any]]:
    """Every derived key whose committed value disagrees with a fresh derivation."""
    differences = []
    for key in DERIVED_KEYS:
        derived = manifest.get(key)
        recorded = committed.get(key)
        if derived != recorded:
            differences.append({"key": key, "derived": derived, "committed": recorded})
    # A manifest cannot claim it could not be derived *and* carry derived values.
    # An inherited block describes a failed attempt; leaving it in place makes a
    # regenerated manifest assert the opposite of what it records.
    recorded_status = (committed.get("derivation") or {}).get("status")
    if recorded_status == "UNDERIVABLE":
        differences.append({"key": "derivation.status", "derived": "DERIVED", "committed": recorded_status})
    return differences


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--product-repo", required=True, type=Path, help="local checkout of the product")
    parser.add_argument("--write", type=Path, default=None, help="write the derived manifest here")
    parser.add_argument("--verify", type=Path, default=None, help="compare against a committed manifest")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    result = derive(args.product_repo)

    if not result.derivable:
        payload = {"status": "UNDERIVABLE", "gaps": result.gaps}
        print(json.dumps(payload, indent=2, sort_keys=True) if args.json else _render_gaps(result.gaps))
        return 3

    if args.verify is not None:
        committed = json.loads(args.verify.read_text(encoding="utf-8"))
        differences = compare(result.manifest, committed)
        if differences:
            print(
                json.dumps({"status": "DRIFT", "differences": differences}, indent=2, sort_keys=True)
                if args.json
                else _render_drift(differences)
            )
            return 1
        print(f"{args.verify}: reproduced from {result.manifest['product_commit']}")
        return 0

    manifest = result.manifest
    if args.write is not None:
        if args.write.is_file():
            recorded = json.loads(args.write.read_text(encoding="utf-8"))
            # Keep facts this tool cannot derive (the pull request a manifest was
            # taken from), but never a stale `derivation` block: it recorded a
            # failed attempt, and a successful derivation supersedes it.
            recorded.pop("derivation", None)
            for key, value in recorded.items():
                manifest.setdefault(key, value)
        args.write.parent.mkdir(parents=True, exist_ok=True)
        args.write.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {args.write} from {manifest['product_commit']}")
        return 0

    print(json.dumps(manifest, indent=2, sort_keys=True) if args.json else _render_manifest(manifest))
    return 0


def _render_gaps(gaps: list[dict[str, str]]) -> str:
    lines = ["UNDERIVABLE — the adapter does not declare every fact a manifest records:"]
    lines.extend(f"  {gap['code']}: {gap['detail']}" for gap in gaps)
    lines.append("No manifest was written. A guessed value would hide the defect this tool exists to find.")
    return "\n".join(lines)


def _render_drift(differences: list[dict[str, Any]]) -> str:
    lines = ["DRIFT — the committed manifest does not match the adapter source:"]
    lines.extend(
        f"  {item['key']}: derived {item['derived']!r}, committed {item['committed']!r}" for item in differences
    )
    return "\n".join(lines)


def _render_manifest(manifest: dict[str, Any]) -> str:
    return "\n".join(f"{key}: {json.dumps(value)}" for key, value in sorted(manifest.items()))


if __name__ == "__main__":
    raise SystemExit(main())
