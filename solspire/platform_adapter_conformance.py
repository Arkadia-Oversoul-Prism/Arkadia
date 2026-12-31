"""Read-only conformance oracle for a product adapter of the platform API.

CONTRACT-02 fixes the success shapes (section 5) and exactly one error envelope
(section 6). A product adapter depends on those facts, but it declares them in
its own repository, in its own language, and nothing checked that the two
declarations still agreed. Two adapters can therefore read the platform's error
body at a path the platform stopped emitting and report a clean integration,
because each adapter's tests assert against its own restatement of the contract.

This module closes that gap from the platform side. An adapter publishes a
manifest naming the facts it relies on; this oracle checks the manifest against
the platform **as it actually is**.

Every platform fact is derived from the code that serves it, never restated:

* the namespace and the correlation header from ``platform_contract``;
* the error envelope from ``error_body()`` itself;
* the contract version and product catalogue from ``platform_product_registry``;
* the installation states from the registry's own DDL constraint;
* the served routes from the router's route table.

Nothing here performs a request, opens a database, authenticates or mutates.
It reads imported modules and one JSON file.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Sequence

MANIFEST_VERSION = "1"

#: Fields a manifest must carry for the oracle to judge it at all. A manifest
#: missing one is malformed, not conformant: absence of a declaration is not
#: evidence that the declared behaviour is correct.
REQUIRED_FIELDS: tuple[str, ...] = (
    "manifest_version",
    "product_id",
    "platform_path",
    "contract_version",
    "request_headers",
    "endpoints",
    "error_envelope_path",
    "installation_states",
    "read_only",
)

_MISSING = object()
_PARAM = re.compile(r"\{[^}]*\}")
_STATE_CLAUSE = re.compile(r"state IN \(([^)]*)\)")
_SQL_STRING = re.compile(r"'([^']*)'")


@dataclass(frozen=True)
class Finding:
    """One measured disagreement between a declaration and the platform."""

    code: str
    detail: str
    product_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        data = {"code": self.code, "detail": self.detail}
        if self.product_id is not None:
            data["product_id"] = self.product_id
        return data


@dataclass(frozen=True)
class PlatformFacts:
    """What the platform actually serves, derived from its own modules."""

    platform_path: str
    contract_version: str
    products: dict[str, tuple[str, ...]]
    installation_states: frozenset[str]
    get_routes: frozenset[str]
    request_id_header: str
    contract_version_header: str
    contract_request_headers: frozenset[str]
    error_envelope: dict[str, Any]


def normalise_route(path: str) -> str:
    """Route identity for comparison.

    Parameter *names* are display copy, not contract: an adapter that calls
    ``{workspaceId}`` where the platform serves ``{workspace_id}`` addresses the
    same route. Removing the prefix from one side only would be a falsification
    rather than a normalisation, so both sides are normalised the same way.
    """
    return _PARAM.sub("{}", path).rstrip("/") or "/"


def platform_facts() -> PlatformFacts:
    """Derive the platform's served facts from the modules that serve them."""
    from solspire.platform_contract import (
        CONTRACT_REQUEST_HEADERS,
        CONTRACT_VERSION_HEADER,
        PLATFORM_PREFIX,
        REQUEST_ID_HEADER,
        error_body,
    )
    from solspire.platform_product_registry import (
        CONTRACT_VERSION,
        _SCHEMA,  # noqa: PLC2701 - the DDL is the only declaration of the states
        get_product_registry,
    )
    from solspire.platform_workspace_router import router

    catalogue = get_product_registry().catalogue()
    products = {
        str(entry["product_id"]): tuple(str(v) for v in entry["supported_contract_versions"])
        for entry in catalogue
    }

    # The installation table's CHECK constraint is the platform's declaration of
    # which states exist. Taking the union across the module's clauses yields the
    # full vocabulary while staying derived rather than restated.
    states: set[str] = set()
    for clause in _STATE_CLAUSE.findall("\n".join(_SCHEMA)):
        states.update(_SQL_STRING.findall(clause))

    get_routes = set()
    for route in router.routes:
        methods = {str(m).upper() for m in (getattr(route, "methods", None) or ())}
        if "GET" not in methods:
            continue
        path = str(getattr(route, "path", ""))
        if path == PLATFORM_PREFIX:
            path = "/"
        elif path.startswith(PLATFORM_PREFIX + "/"):
            path = path[len(PLATFORM_PREFIX):]
        get_routes.add(normalise_route(path))

    return PlatformFacts(
        platform_path=PLATFORM_PREFIX,
        contract_version=CONTRACT_VERSION,
        products=products,
        installation_states=frozenset(states),
        get_routes=frozenset(get_routes),
        request_id_header=REQUEST_ID_HEADER,
        contract_version_header=CONTRACT_VERSION_HEADER,
        contract_request_headers=frozenset(CONTRACT_REQUEST_HEADERS),
        error_envelope=error_body("PROBE", "probe", "REQ-PROBE"),
    )


def resolve_path(document: Any, path: Sequence[str]) -> Any:
    """Follow ``path`` into ``document``, returning ``_MISSING`` on any gap."""
    current = document
    for segment in path:
        if not isinstance(current, dict) or segment not in current:
            return _MISSING
        current = current[segment]
    return current


def _is_str_list(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def _schema_findings(declaration: dict, product_id: str | None) -> list[Finding]:
    findings: list[Finding] = []
    missing = [name for name in REQUIRED_FIELDS if name not in declaration]
    if missing:
        findings.append(
            Finding("MANIFEST_INCOMPLETE", f"missing required field(s): {', '.join(missing)}", product_id)
        )
    if declaration.get("manifest_version") not in (None, MANIFEST_VERSION):
        findings.append(
            Finding(
                "MANIFEST_VERSION_UNSUPPORTED",
                f"manifest_version {declaration.get('manifest_version')!r} is not {MANIFEST_VERSION!r}",
                product_id,
            )
        )
    # Type checks apply only to fields that are present: an absent field is
    # already reported once, and reporting it twice inflates the finding count.
    if "endpoints" in declaration and not isinstance(declaration["endpoints"], list):
        findings.append(Finding("MANIFEST_INCOMPLETE", "endpoints must be a list", product_id))
    for name in ("request_headers", "error_envelope_path", "installation_states"):
        if name in declaration and not _is_str_list(declaration[name]):
            findings.append(Finding("MANIFEST_INCOMPLETE", f"{name} must be a list of strings", product_id))
    return findings


def check_declaration(declaration: dict, facts: PlatformFacts | None = None) -> list[Finding]:
    """Judge one adapter manifest against the platform. Empty means conformant."""
    facts = facts or platform_facts()
    product_id = declaration.get("product_id") if isinstance(declaration.get("product_id"), str) else None
    findings = _schema_findings(declaration, product_id)

    if findings:
        # A malformed manifest cannot be judged further without inventing values.
        return findings

    if declaration["platform_path"] != facts.platform_path:
        findings.append(
            Finding(
                "PLATFORM_PATH_MISMATCH",
                f"declares {declaration['platform_path']!r}, platform serves {facts.platform_path!r}",
                product_id,
            )
        )

    if product_id not in facts.products:
        findings.append(
            Finding(
                "PRODUCT_UNKNOWN",
                f"{product_id!r} is not in the platform catalogue ({', '.join(sorted(facts.products))})",
                product_id,
            )
        )
    elif declaration["contract_version"] not in facts.products[product_id]:
        findings.append(
            Finding(
                "CONTRACT_VERSION_UNSUPPORTED",
                f"declares contract version {declaration['contract_version']!r}; "
                f"platform supports {list(facts.products[product_id])} for this product",
                product_id,
            )
        )

    declared_headers = {header.strip().lower() for header in declaration["request_headers"]}
    # The requirement is derived from the headers the contract reads, not from a
    # hardcoded correlation header: a manifest that omits a header the platform
    # reads declares a fact the platform cannot observe, which is how both
    # product adapters came to declare a contract-version header no platform
    # code consumed while the oracle still reported them conformant.
    missing_contract = [
        header for header in sorted(facts.contract_request_headers) if header not in declared_headers
    ]
    if facts.request_id_header.lower() in missing_contract:
        missing_contract.remove(facts.request_id_header.lower())
        findings.append(
            Finding(
                "CORRELATION_HEADER_ABSENT",
                f"does not send {facts.request_id_header!r}, so a platform failure cannot be correlated "
                "to the adapter's own log line",
                product_id,
            )
        )
    for header in missing_contract:
        findings.append(
            Finding(
                "CONTRACT_HEADER_ABSENT",
                f"does not send {header!r}, which the platform contract reads; a declared "
                "contract version the platform never receives cannot be negotiated",
                product_id,
            )
        )

    if declaration["read_only"] is not True:
        findings.append(
            Finding(
                "READ_ONLY_NOT_DECLARED",
                "read_only must be true: CONTRACT-02 section 15 has not accepted governed writes",
                product_id,
            )
        )

    for endpoint in declaration["endpoints"]:
        if not isinstance(endpoint, dict) or "method" not in endpoint or "path" not in endpoint:
            findings.append(Finding("ENDPOINT_MALFORMED", f"endpoint {endpoint!r} needs method and path", product_id))
            continue
        method = str(endpoint["method"]).upper()
        path = str(endpoint["path"])
        if method != "GET":
            findings.append(
                Finding(
                    "ENDPOINT_METHOD_NOT_READ_ONLY",
                    f"calls {method} {path}; read-only integration admits GET only",
                    product_id,
                )
            )
        if path.startswith(facts.platform_path):
            path = path[len(facts.platform_path):] or "/"
        normalised = normalise_route(path)
        if normalised not in facts.get_routes:
            findings.append(
                Finding(
                    "ENDPOINT_NOT_SERVED",
                    f"calls GET {path}, which the platform does not serve; served: "
                    + ", ".join(sorted(facts.get_routes)),
                    product_id,
                )
            )

    resolved = resolve_path(facts.error_envelope, declaration["error_envelope_path"])
    if resolved is _MISSING or not isinstance(resolved, str) or not resolved:
        findings.append(
            Finding(
                "ERROR_ENVELOPE_PATH_UNRESOLVED",
                f"reads the failure code at {declaration['error_envelope_path']}, which does not resolve "
                f"in the platform's error envelope {json.dumps(facts.error_envelope, sort_keys=True)}",
                product_id,
            )
        )

    unknown_states = sorted(set(declaration["installation_states"]) - facts.installation_states)
    if unknown_states:
        findings.append(
            Finding(
                "INSTALLATION_STATE_UNKNOWN",
                f"declares state(s) {unknown_states} the platform does not have "
                f"({sorted(facts.installation_states)})",
                product_id,
            )
        )

    return findings


def load_manifest(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def check_paths(paths: Iterable[str | Path], facts: PlatformFacts | None = None) -> dict[str, list[Finding]]:
    """Check several manifests, keyed by path, sharing one derivation of facts."""
    facts = facts or platform_facts()
    return {str(path): check_declaration(load_manifest(path), facts) for path in paths}


def report(results: dict[str, list[Finding]], facts: PlatformFacts | None = None) -> dict[str, Any]:
    facts = facts or platform_facts()
    manifests = []
    for path, findings in sorted(results.items()):
        manifests.append(
            {
                "manifest": path,
                "conformant": not findings,
                "findings": [finding.to_dict() for finding in findings],
            }
        )
    return {
        "platform_path": facts.platform_path,
        "contract_version": facts.contract_version,
        "contract_version_header": facts.contract_version_header,
        "contract_request_headers": sorted(facts.contract_request_headers),
        "products": {pid: list(versions) for pid, versions in sorted(facts.products.items())},
        "installation_states": sorted(facts.installation_states),
        "get_routes": sorted(facts.get_routes),
        "manifests": manifests,
        "conformant": all(entry["conformant"] for entry in manifests),
    }
