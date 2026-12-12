from __future__ import annotations

from solspire.integration_health import project_integration_health


def test_integration_health_requires_live_probes_and_explicit_larder_binding(monkeypatch):
    from solspire import project_knowledge, project_store
    from types import SimpleNamespace

    monkeypatch.setattr("lab.engineering_lab.runtime.get_runtime", lambda: SimpleNamespace(
        overview=lambda uid: {"subject": uid}
    ))
    monkeypatch.setattr(project_knowledge, "build_project_context_for_weaver", lambda project: {
        "project_id": project["id"], "owner": project["owner_uid"],
        "authorization": {"Execution": "LOCKED"},
    })
    monkeypatch.setattr(project_knowledge, "build_knowledge_summary", lambda pid: {
        "project_id": pid, "sources": {"files": 1}
    })
    monkeypatch.setattr(project_knowledge, "build_derived_graph", lambda pid: {
        "project_id": pid, "kind": "DERIVED_BOUNDED_SEMANTIC",
        "counts": {"nodes": 1, "edges": 0},
    })
    monkeypatch.setattr(project_store, "list_events", lambda pid, limit=500: [
        {"event_type": "living_larder_order_bound",
         "data": {"order_id": "LL-TEST", "status": "pending", "total": 1000,
                  "source": "living_larder_orders"}}
    ])
    monkeypatch.setattr("solspire.integration_health._load_larder_orders", lambda: [
        {"order_id": "LL-TEST", "status": "pending", "total": 1000}
    ])
    monkeypatch.setattr("solspire.workspace_manager.get_workspace_manager", lambda:
                        SimpleNamespace(get_for_subject=lambda uid: SimpleNamespace(id="workspace-owner")))
    monkeypatch.setattr("solspire.workevent_manager.get_workevent_manager", lambda:
                        SimpleNamespace(list=lambda uid, workspace_ref, limit: [
                            SimpleNamespace(event_type="LIVING_LARDER_ORDER_BOUND",
                                            scope_ref="project-1", work_ref="project-1",
                                            artifact_refs=["living-larder-order:LL-TEST"])
                        ]))
    monkeypatch.setenv("SOLSPIRE_AGENT_IMAGE", "registry.example/agent@sha256:" + "a" * 64)
    monkeypatch.setenv("SOLSPIRE_CONTAINER_RUNTIME", "docker")
    monkeypatch.setattr("solspire.integration_health.shutil.which", lambda runtime: "/usr/bin/docker")
    monkeypatch.setattr("solspire.integration_health.subprocess.run", lambda *args, **kwargs:
                        SimpleNamespace(returncode=0, stdout="ok", stderr=""))

    result = project_integration_health(
        subject_uid="owner-1", project={"id": "project-1", "owner_uid": "owner-1"}
    )
    assert result["contract"] == "solspire.integration-health.v1"
    assert result["all_required_available"] is True
    assert result["capabilities"]["living_larder"]["detail"]["binding_state"] == "PROJECT_BOUND"
    assert result["capabilities"]["isolated_execution"]["detail"]["smoke_test_passed"] is True


def test_integration_health_does_not_infer_larder_binding(monkeypatch):
    from solspire import project_knowledge, project_store
    from types import SimpleNamespace

    monkeypatch.setattr("lab.engineering_lab.runtime.get_runtime", lambda: SimpleNamespace(
        overview=lambda uid: {"subject": uid}
    ))
    monkeypatch.setattr(project_knowledge, "build_project_context_for_weaver", lambda project: {
        "project_id": project["id"], "owner": project["owner_uid"], "authorization": {}
    })
    monkeypatch.setattr(project_knowledge, "build_knowledge_summary", lambda pid: {
        "project_id": pid, "sources": {}
    })
    monkeypatch.setattr(project_knowledge, "build_derived_graph", lambda pid: {
        "project_id": pid, "kind": "DERIVED_BOUNDED_SEMANTIC", "counts": {"nodes": 0, "edges": 0}
    })
    monkeypatch.setattr(project_store, "list_events", lambda pid, limit=500: [])
    monkeypatch.setattr("solspire.integration_health._load_larder_orders", lambda: [])
    monkeypatch.setattr("solspire.workspace_manager.get_workspace_manager", lambda:
                        SimpleNamespace(get_for_subject=lambda uid: None))
    monkeypatch.setenv("SOLSPIRE_AGENT_IMAGE", "registry.example/agent@sha256:" + "a" * 64)
    monkeypatch.setattr("solspire.integration_health.shutil.which", lambda runtime: "/usr/bin/docker")
    monkeypatch.setattr("solspire.integration_health.subprocess.run", lambda *args, **kwargs:
                        SimpleNamespace(returncode=0, stdout="ok", stderr=""))

    result = project_integration_health(
        subject_uid="owner-1", project={"id": "project-1", "owner_uid": "owner-1"}
    )
    assert result["capabilities"]["living_larder"]["state"] == "UNBOUND"
    assert result["all_required_available"] is False


def test_integration_health_reports_worker_readiness(monkeypatch):
    from types import SimpleNamespace
    from solspire import integration_health

    fake_client = SimpleNamespace(
        is_configured=lambda: True,
        configuration_problems=lambda: [],
        signing_key="worker-secret",
        key_id="worker-01",
        image="registry.example/agent@sha256:" + "b" * 64,
        health=lambda: {
            "schema": "arkadia.isolated-execution.health/1",
            "worker_id": "worker-01",
            "worker_version": "1.0.0",
            "key_id": "worker-01",
            "image_digest": "registry.example/agent@sha256:" + "b" * 64,
            "ready": True,
            "checks": {
                "worker_configured": True,
                "signature_configured": True,
                "image_digest_configured": True,
                "runtime_available": True,
                "image_present": True,
                "smoke_test_passed": True,
                "work_root_writable": True,
                "state_store_writable": True,
            },
            "last_successful_health_check": "2026-12-11T00:00:00+00:00",
            "failure_reason": None,
        },
    )
    monkeypatch.setattr("solspire.runtime_worker_client.get_runtime_client", lambda: fake_client)
    original_probe = integration_health._probe

    def fake_probe(name, fn):
        if name == "isolated_execution":
            return original_probe(name, fn)
        return {"capability": name, "state": "AVAILABLE", "detail": {}}

    monkeypatch.setattr(integration_health, "_probe", fake_probe)
    result = integration_health.project_integration_health(
        subject_uid="owner-1", project={"id": "project-1", "owner_uid": "owner-1"}
    )
    detail = result["capabilities"]["isolated_execution"]["detail"]
    assert result["capabilities"]["isolated_execution"]["state"] == "AVAILABLE"
    assert detail["transport"] == "worker"
    assert detail["worker_reachable"] is True
    assert detail["last_successful_health_check"] == "2026-12-11T00:00:00+00:00"


def test_integration_health_reports_missing_api_side_worker_configuration(monkeypatch):
    from types import SimpleNamespace
    from solspire import integration_health

    fake_client = SimpleNamespace(
        is_configured=lambda: True,
        configuration_problems=lambda: ["worker signing key is not configured"],
        signing_key="",
        key_id="worker-01",
        image="registry.example/agent@sha256:" + "b" * 64,
        health=lambda: {
            "schema": "arkadia.isolated-execution.health/1",
            "worker_id": "worker-01",
            "key_id": "worker-01",
            "image_digest": "registry.example/agent@sha256:" + "b" * 64,
            "ready": True,
            "checks": {
                "worker_configured": True,
                "signature_configured": True,
                "image_digest_configured": True,
                "runtime_available": True,
                "image_present": True,
                "smoke_test_passed": True,
                "work_root_writable": True,
                "state_store_writable": True,
            },
            "last_successful_health_check": "2026-12-11T00:00:00+00:00",
            "failure_reason": None,
        },
    )
    monkeypatch.setattr("solspire.runtime_worker_client.get_runtime_client", lambda: fake_client)
    original_probe = integration_health._probe

    def fake_probe(name, fn):
        if name == "isolated_execution":
            return original_probe(name, fn)
        return {"capability": name, "state": "AVAILABLE", "detail": {}}

    monkeypatch.setattr(integration_health, "_probe", fake_probe)
    result = integration_health.project_integration_health(
        subject_uid="owner-1", project={"id": "project-1", "owner_uid": "owner-1"}
    )
    capability = result["capabilities"]["isolated_execution"]
    assert capability["state"] == "UNAVAILABLE"
    assert capability["detail"]["signature_configured"] is False
    assert "signing key" in capability["detail"]["reason"]


def test_integration_health_worker_unavailable_is_visible(monkeypatch):
    from types import SimpleNamespace
    from solspire import integration_health

    fake_client = SimpleNamespace(
        is_configured=lambda: True,
        configuration_problems=lambda: [],
        signing_key="worker-secret",
        key_id="worker-01",
        image="registry.example/agent@sha256:" + "b" * 64,
        health=lambda: {
            "schema": "arkadia.isolated-execution.health/1",
            "worker_id": None,
            "key_id": "worker-01",
            "image_digest": "registry.example/agent@sha256:" + "b" * 64,
            "ready": False,
            "checks": {
                "worker_configured": True,
                "signature_configured": False,
                "image_digest_configured": False,
                "runtime_available": False,
                "image_present": False,
                "smoke_test_passed": False,
                "state_store_writable": False,
            },
            "last_successful_health_check": None,
            "failure_reason": "worker health request failed: URLError",
        },
    )
    monkeypatch.setattr("solspire.runtime_worker_client.get_runtime_client", lambda: fake_client)
    original_probe = integration_health._probe

    def fake_probe(name, fn):
        if name == "isolated_execution":
            return original_probe(name, fn)
        return {"capability": name, "state": "AVAILABLE", "detail": {}}

    monkeypatch.setattr(integration_health, "_probe", fake_probe)
    result = integration_health.project_integration_health(
        subject_uid="owner-1", project={"id": "project-1", "owner_uid": "owner-1"}
    )
    capability = result["capabilities"]["isolated_execution"]
    assert capability["state"] == "UNAVAILABLE"
    assert capability["detail"]["reason"].startswith("worker health request failed")


def test_integration_health_reports_worker_image_digest_mismatch(monkeypatch):
    from types import SimpleNamespace
    from solspire import integration_health

    fake_client = SimpleNamespace(
        is_configured=lambda: True,
        configuration_problems=lambda: [],
        signing_key="worker-secret",
        key_id="worker-01",
        image="registry.example/agent@sha256:" + "b" * 64,
        health=lambda: {
            "schema": "arkadia.isolated-execution.health/1",
            "worker_id": "worker-01",
            "worker_version": "1.0.0",
            "key_id": "worker-01",
            "image_digest": "registry.example/agent@sha256:" + "c" * 64,
            "ready": True,
            "checks": {
                "worker_configured": True,
                "signature_configured": True,
                "image_digest_configured": True,
                "runtime_available": True,
                "image_present": True,
                "smoke_test_passed": True,
                "work_root_writable": True,
                "state_store_writable": True,
            },
            "last_successful_health_check": "2026-12-11T00:00:00+00:00",
            "failure_reason": None,
        },
    )
    monkeypatch.setattr("solspire.runtime_worker_client.get_runtime_client", lambda: fake_client)
    original_probe = integration_health._probe

    def fake_probe(name, fn):
        if name == "isolated_execution":
            return original_probe(name, fn)
        return {"capability": name, "state": "AVAILABLE", "detail": {}}

    monkeypatch.setattr(integration_health, "_probe", fake_probe)
    result = integration_health.project_integration_health(
        subject_uid="owner-1", project={"id": "project-1", "owner_uid": "owner-1"}
    )
    capability = result["capabilities"]["isolated_execution"]
    assert capability["state"] == "UNAVAILABLE"
    assert capability["detail"]["image_digest_matches"] is False
    assert "image digest" in capability["detail"]["reason"]


def test_integration_health_does_not_call_missing_identity_a_mismatch(monkeypatch):
    from types import SimpleNamespace
    from solspire import integration_health

    fake_client = SimpleNamespace(
        is_configured=lambda: True,
        configuration_problems=lambda: [],
        signing_key="worker-secret",
        key_id="worker-01",
        image="registry.example/agent@sha256:" + "b" * 64,
        health=lambda: {
            "schema": "arkadia.isolated-execution.health/1",
            "worker_id": "worker-01",
            "ready": True,
            "checks": {
                "worker_configured": True,
                "signature_configured": True,
                "image_digest_configured": True,
                "runtime_available": True,
                "image_present": True,
                "smoke_test_passed": True,
                "work_root_writable": True,
                "state_store_writable": True,
            },
            "last_successful_health_check": "2026-12-11T00:00:00+00:00",
            "failure_reason": None,
        },
    )
    monkeypatch.setattr("solspire.runtime_worker_client.get_runtime_client", lambda: fake_client)
    original_probe = integration_health._probe

    def fake_probe(name, fn):
        if name == "isolated_execution":
            return original_probe(name, fn)
        return {"capability": name, "state": "AVAILABLE", "detail": {}}

    monkeypatch.setattr(integration_health, "_probe", fake_probe)
    result = integration_health.project_integration_health(
        subject_uid="owner-1", project={"id": "project-1", "owner_uid": "owner-1"}
    )
    capability = result["capabilities"]["isolated_execution"]
    assert capability["state"] == "UNAVAILABLE"
    assert capability["detail"]["image_digest_matches"] is None
    assert capability["detail"]["key_id_matches"] is None
    assert "lacks image/key identity" in capability["detail"]["reason"]
