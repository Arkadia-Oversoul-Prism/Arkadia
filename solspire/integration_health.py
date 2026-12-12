"""Live, owner-scoped capability probes. Configuration is not proof of operation."""
from __future__ import annotations

import os
import shutil
import subprocess
from typing import Any


def _load_larder_orders() -> list[dict[str, Any]]:
    """Read the same canonical JSON order store used by the Living Larder API."""
    import json
    from pathlib import Path
    path = Path("data/orders.json")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise RuntimeError("Living Larder order store is unavailable: data/orders.json is missing") from exc
    except (OSError, ValueError) as exc:
        raise RuntimeError(f"Living Larder order store is unreadable: {exc}") from exc
    if not isinstance(raw, list):
        raise RuntimeError("Living Larder order store has an invalid top-level shape")
    return [item for item in raw if isinstance(item, dict) and item.get("order_id")]


def _probe(name: str, fn) -> dict[str, Any]:
    try:
        detail = fn()
        if not isinstance(detail, dict):
            return {"capability": name, "state": "AVAILABLE", "detail": detail}
        declared = detail.get("state")
        if declared in {"AVAILABLE", "UNAVAILABLE", "UNBOUND"}:
            state = declared
        elif detail.get("binding_state") == "UNBOUND":
            state = "UNBOUND"
        else:
            state = "AVAILABLE"
        return {"capability": name, "state": state, "detail": detail}
    except Exception as exc:
        return {"capability": name, "state": "UNAVAILABLE",
                "detail": f"{type(exc).__name__}: {exc}"}


def project_integration_health(*, subject_uid: str, project: dict[str, Any]) -> dict[str, Any]:
    """Exercise real local capability paths and report unknown/unbound seams honestly."""
    project_id = str(project.get("id") or "")
    results: dict[str, dict[str, Any]] = {}

    def probe_weaver():
        from lab.engineering_lab.runtime import get_runtime
        overview = get_runtime().overview(subject_uid)
        from solspire.project_knowledge import build_project_context_for_weaver
        context = build_project_context_for_weaver(project)
        if not isinstance(overview, dict) or context.get("project_id") != project_id:
            raise RuntimeError("Weaver runtime/context binding did not resolve this project")
        return {"runtime_overview": "resolved", "project_context": "resolved",
                "authorization": context.get("authorization")}

    def probe_arkana():
        from solspire.project_knowledge import build_project_context_for_weaver
        context = build_project_context_for_weaver(project)
        if context.get("project_id") != project_id or context.get("owner") != subject_uid:
            raise RuntimeError("Arkana context is not bound to the authenticated owner/project")
        return {"project_id": project_id, "owner_scope": "verified",
                "conversation_interface": "project_context_resolved"}

    def probe_knowledge():
        from solspire.project_knowledge import build_knowledge_summary, build_derived_graph
        summary = build_knowledge_summary(project_id)
        graph = build_derived_graph(project_id)
        if summary.get("project_id") != project_id or graph.get("project_id") != project_id:
            raise RuntimeError("Knowledge OS returned a mismatched project")
        if (summary.get("source_health") or {}).get("state") == "PARTIAL":
            raise RuntimeError(f"Knowledge OS sources unavailable: {(summary.get('source_health') or {}).get('errors')}")
        return {"sources": summary.get("sources", {}),
                "source_health": summary.get("source_health", {"state": "UNKNOWN"}),
                "graph_counts": graph.get("counts", {}),
                "graph_kind": graph.get("kind")}

    def probe_larder():
        from solspire.project_store import list_events
        from solspire.workspace_manager import get_workspace_manager
        from solspire.workevent_manager import get_workevent_manager
        import json
        events = list_events(project_id, limit=500)
        larder_orders_live = _load_larder_orders()
        live_order_ids = {str(item["order_id"]) for item in larder_orders_live}
        workspace = get_workspace_manager().get_for_subject(subject_uid)
        if workspace is None:
            return {"binding_state": "UNBOUND", "bound_order_count": 0,
                    "detail": "Canonical workspace is missing; WorkEvent evidence cannot be verified."}
        work_events = get_workevent_manager().list(subject_uid, workspace.id, 500)
        witnessed = {
            str(ref).removeprefix("living-larder-order:")
            for work_event in work_events
            if work_event.event_type == "LIVING_LARDER_ORDER_BOUND"
            and (work_event.scope_ref == project_id or work_event.work_ref == project_id)
            for ref in work_event.artifact_refs
            if str(ref).startswith("living-larder-order:")
        }
        bindings = []
        missing_witnesses = []
        for event in events:
            if str(event.get("event_type") or "") != "living_larder_order_bound":
                continue
            raw = event.get("data") or {}
            data = json.loads(raw) if isinstance(raw, str) else raw
            if not isinstance(data, dict) or not data.get("order_id"):
                continue
            order_id = str(data["order_id"])
            if order_id not in live_order_ids:
                missing_witnesses.append(order_id + " (missing from live Larder store)")
                continue
            if order_id not in witnessed:
                missing_witnesses.append(order_id + " (missing WorkEvent evidence)")
                continue
            bindings.append({"order_id": order_id, "status": data.get("status"),
                             "total": data.get("total"), "currency": "NGN",
                             "source": data.get("source", "living_larder_orders"),
                             "workevent_evidence": "VERIFIED"})
        if not bindings:
            return {"binding_state": "UNBOUND", "bound_order_count": 0,
                    "missing_workevent_evidence": missing_witnesses,
                    "detail": "No Living Larder order has both a project binding and matching WorkEvent evidence."}
        return {"binding_state": "PROJECT_BOUND", "bound_order_count": len(bindings),
                "orders": bindings[:100], "missing_workevent_evidence": missing_witnesses}

    results["weaver"] = _probe("weaver", probe_weaver)
    results["arkana"] = _probe("arkana", probe_arkana)
    results["knowledge_os"] = _probe("knowledge_os", probe_knowledge)
    results["living_larder"] = _probe("living_larder", probe_larder)
    def probe_isolated_execution() -> dict[str, Any]:
        from solspire.runtime_worker_client import REQUIRED_WORKER_CHECKS, get_runtime_client

        client = get_runtime_client()
        if client.is_configured():
            health = client.health()
            checks = health.get("checks") if isinstance(health.get("checks"), dict) else {}
            api_problems = client.configuration_problems()
            api_signature = bool(client.signing_key)
            api_image_digest = bool(client.image and "@sha256:" in client.image)
            worker_reachable = bool(health.get("worker_id"))
            image_digest_matches = (
                health.get("image_digest") == getattr(client, "image", None)
                if health.get("image_digest")
                else None
            )
            key_id_matches = (
                health.get("key_id") == getattr(client, "key_id", None)
                if health.get("key_id")
                else None
            )
            ready = (
                not api_problems
                and worker_reachable
                and image_digest_matches is True
                and key_id_matches is True
                and bool(health.get("ready"))
                and all(bool(checks.get(name)) for name in REQUIRED_WORKER_CHECKS)
            )
            reason = (
                "; ".join(api_problems)
                if api_problems
                else (
                    health.get("failure_reason")
                    if not health.get("ready")
                    else "worker image digest does not match SOLSPIRE_AGENT_IMAGE"
                    if image_digest_matches is False
                    else "worker key id does not match ARKADIA_RUNTIME_WORKER_KEY_ID"
                    if key_id_matches is False
                    else "worker health response lacks image/key identity"
                    if image_digest_matches is None or key_id_matches is None
                    else None if ready else "worker readiness is incomplete"
                )
            )
            return {
                "state": "AVAILABLE" if ready else "UNAVAILABLE",
                "transport": "worker",
                "worker_configured": True,
                "worker_reachable": worker_reachable,
                "signature_configured": api_signature and bool(checks.get("signature_configured")),
                "image_digest_configured": api_image_digest and bool(checks.get("image_digest_configured")),
                "image_digest_matches": image_digest_matches,
                "key_id_matches": key_id_matches,
                "runtime_available": bool(checks.get("runtime_available")),
                "image_present": bool(checks.get("image_present")),
                "smoke_test_passed": bool(checks.get("smoke_test_passed")),
                "work_root_writable": bool(checks.get("work_root_writable")),
                "state_store_writable": bool(checks.get("state_store_writable")),
                "last_successful_health_check": health.get("last_successful_health_check"),
                "worker_version": health.get("worker_version"),
                "reason": reason,
            }

        image = os.environ.get("SOLSPIRE_AGENT_IMAGE", "")
        runtime_name = os.environ.get("SOLSPIRE_CONTAINER_RUNTIME", "docker")
        runtime = shutil.which(runtime_name)
        image_digest = image.rsplit("@sha256:", 1)[-1] if "@sha256:" in image else ""
        image_pinned = len(image_digest) == 64 and all(ch in "0123456789abcdef" for ch in image_digest.lower())
        runtime_live = False
        image_present = False
        smoke_test_passed = False
        runtime_error = None
        if runtime and image_pinned:
            try:
                info = subprocess.run([runtime, "info"], shell=False, capture_output=True,
                                      text=True, timeout=5, check=False)
                runtime_live = info.returncode == 0
                if not runtime_live:
                    runtime_error = (info.stderr or info.stdout or "runtime info failed")[:500]
                else:
                    inspected = subprocess.run([runtime, "image", "inspect", image],
                                               shell=False, capture_output=True, text=True,
                                               timeout=5, check=False)
                    image_present = inspected.returncode == 0
                    if not image_present:
                        runtime_error = (inspected.stderr or inspected.stdout or "configured image not present")[:500]
                    else:
                        smoke = subprocess.run(
                            [runtime, "run", "--rm", "--network=none", "--read-only",
                             "--cap-drop=ALL", "--security-opt=no-new-privileges:true",
                             "--pids-limit", "16", "--memory", "64m", "--cpus", "0.25",
                             "--user", "65532:65532", "--entrypoint", "/bin/true", image],
                            shell=False, capture_output=True, text=True, timeout=10, check=False,
                        )
                        smoke_test_passed = smoke.returncode == 0
                        if not smoke_test_passed:
                            runtime_error = (smoke.stderr or smoke.stdout or "isolated container smoke test failed")[:500]
            except Exception as exc:
                runtime_error = f"{type(exc).__name__}: {exc}"
        ready = bool(runtime and image_pinned and runtime_live and image_present and smoke_test_passed)
        return {
            "state": "AVAILABLE" if ready else "UNAVAILABLE",
            "transport": "local_container",
            "runtime_found": bool(runtime),
            "runtime_live": runtime_live,
            "image_digest_pinned": image_pinned,
            "image_present": image_present,
            "smoke_test_passed": smoke_test_passed,
            "runtime_name": runtime_name,
            "reason": None if ready else runtime_error or
            "container runtime, live daemon, immutable image digest, or local image is missing",
        }

    results["isolated_execution"] = _probe("isolated_execution", probe_isolated_execution)
    larder_detail = results["living_larder"].get("detail")
    larder_bound = isinstance(larder_detail, dict) and larder_detail.get("binding_state") == "PROJECT_BOUND"
    return {
        "contract": "solspire.integration-health.v1",
        "project_id": project_id,
        "owner_uid": subject_uid,
        "capabilities": results,
        "all_required_available": all(results[k]["state"] == "AVAILABLE"
                                      for k in ("weaver", "arkana", "knowledge_os", "isolated_execution"))
                                      and larder_bound,
        "semantics": {
            "AVAILABLE": "the probe exercised the capability path successfully",
            "UNAVAILABLE": "the probe failed or required runtime/configuration is missing",
            "UNBOUND": "no explicit project binding exists; no relationship is inferred",
            "authorization": "capability health never grants execution or patch approval",
        },
    }


__all__ = ["project_integration_health"]
