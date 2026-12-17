"""Phase 3 — the ``arkadia.execution-provider/1`` contract and its adapter.

These tests hold the adapter to four separate status facts and to one refusal:
it may never report execution verification it has not observed. The fake runtime
makes configuration, reachability and readiness true; ``verified`` must stay
false, because a fake is not a live runtime.
"""
from __future__ import annotations

import socket
import urllib.parse

import pytest

from lab.engineering_lab import execution_provider as contract
from lab.engineering_lab.openhands_provider import (
    ENV_BASE_URL,
    ENV_TOKEN,
    OpenHandsExecutionProvider,
    provider_from_env,
)
from tests.support.fake_execution_runtime import FakeExecutionRuntime


def _closed_port_url() -> str:
    """A loopback URL nothing is listening on."""
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return f"http://127.0.0.1:{port}"


# -- configuration fails closed ----------------------------------------------


def test_unconfigured_provider_names_every_missing_setting():
    provider = OpenHandsExecutionProvider()
    status = provider.status()
    assert status.configured is False
    assert status.reachable is None and status.ready is None
    assert status.verified is False
    assert any(ENV_BASE_URL in problem for problem in status.problems)
    assert any(ENV_TOKEN in problem for problem in status.problems)
    assert status.to_dict()["dispatchable"] is False


def test_dispatch_refuses_before_any_network_call_when_unconfigured():
    provider = OpenHandsExecutionProvider()
    with pytest.raises(contract.ProviderUnavailable) as excinfo:
        provider.dispatch(
            contract.ExecutionRequest(
                mission_ref="m-1",
                subject_ref="u-1",
                session_id="SES-1",
                authorization_ref="AUTH-1",
                objective="o",
                operations=({"kind": "read", "target": "x"},),
                idempotency_key="k-1",
            )
        )
    assert excinfo.value.failure_kind == "provider_misconfigured"


def test_a_bearer_token_over_cleartext_to_a_remote_host_is_refused():
    provider = OpenHandsExecutionProvider(base_url="http://runtime.example.com", token="t")
    problems = provider.configuration_problems()
    assert any("https" in problem for problem in problems)


def test_loopback_cleartext_is_allowed_because_it_never_leaves_the_host():
    provider = OpenHandsExecutionProvider(base_url="http://127.0.0.1:9", token="t")
    assert provider.configuration_problems() == []


def test_provider_from_env_reads_configuration_at_the_composition_root():
    provider = provider_from_env(
        {
            ENV_BASE_URL: "https://runtime.example.com",
            ENV_TOKEN: "secret-token",
            "OPENHANDS_EXECUTION_CAPABILITIES": "read,list",
        }
    )
    assert provider.is_configured() is True
    assert provider.capabilities().operations == frozenset({"read", "list"})


def test_unknown_declared_capability_is_a_configuration_problem():
    provider = OpenHandsExecutionProvider(
        base_url="https://runtime.example.com", token="t", operations=frozenset({"teleport"})
    )
    assert any("unknown declared capabilities" in p for p in provider.configuration_problems())


# -- the four status axes stay separate --------------------------------------


def test_status_reports_configuration_reachability_and_readiness_but_not_verification():
    with FakeExecutionRuntime() as fake:
        provider = OpenHandsExecutionProvider(base_url=fake.base_url, token=fake.token)
        status = provider.status()
    assert status.configured is True
    assert status.reachable is True
    assert status.ready is True
    # The load-bearing assertion: a healthy fake is not a verified runtime.
    assert status.verified is False
    assert "execution verification requires an observed live run" in status.detail


def test_a_runtime_that_answers_with_an_error_is_reachable_but_not_ready():
    with FakeExecutionRuntime(fail_health=True) as fake:
        provider = OpenHandsExecutionProvider(base_url=fake.base_url, token=fake.token)
        status = provider.status()
    assert status.reachable is True
    assert status.ready is False
    assert status.verified is False


def test_a_runtime_that_does_not_answer_is_unreachable_and_ready_is_unknown():
    provider = OpenHandsExecutionProvider(base_url=_closed_port_url(), token="t")
    status = provider.status()
    assert status.configured is True
    assert status.reachable is False
    assert status.ready is None


def test_verification_stays_false_after_a_completed_fake_execution():
    """The strongest form of the honesty rule: success is not verification."""
    from tests.support.execution_fixtures import (
        authorized_session,
        dispatch_and_settle,
        service,
    )
    from lab.engineering_lab.runtime import EngineeringLabRuntime

    runtime = EngineeringLabRuntime()
    _, session, _ = authorized_session(runtime, subject_ref="uid-verified")
    with FakeExecutionRuntime() as fake:
        dispatch = service(runtime, fake)
        out = dispatch_and_settle(dispatch, subject_ref="uid-verified", session_id=session["session_id"])
        dispatch.finalize(subject_ref="uid-verified", run_id=out["run_id"])
        status = dispatch.describe()["provider"]
    assert status["verified"] is False


# -- capability enforcement ---------------------------------------------------


def test_capability_gap_refuses_before_the_provider_is_called():
    from lab.engineering_lab.runtime import EngineeringLabRuntime
    from tests.support.execution_fixtures import authorized_session, service

    runtime = EngineeringLabRuntime()
    _, session, _ = authorized_session(runtime, subject_ref="uid-cap")
    with FakeExecutionRuntime() as fake:
        dispatch = service(runtime, fake, operations=frozenset({"read"}))
        with pytest.raises(contract.ExecutionRefused) as excinfo:
            dispatch.dispatch(
                subject_ref="uid-cap",
                session_id=session["session_id"],
                objective="o",
                operations=({"kind": "test", "target": "pytest"},),
                idempotency_key="cap-1",
            )
        assert excinfo.value.reason == "capability"
        assert fake.requests == []


# -- a provider cannot approve ------------------------------------------------


def test_sanitize_outcome_drops_and_reports_approval_shaped_fields():
    cleaned, removed = contract.sanitize_outcome(
        {"state": "COMPLETED", "exit_code": 0, "approved": True, "reviewed": True, "diff": "d"}
    )
    assert "approved" not in cleaned and "reviewed" not in cleaned
    assert cleaned["diff"] == "d"
    assert removed == ("approved", "reviewed")


def test_sanitize_outcome_is_a_no_op_for_ordinary_output():
    payload = {"state": "COMPLETED", "exit_code": 0, "stdout": "ok"}
    cleaned, removed = contract.sanitize_outcome(dict(payload))
    assert cleaned == payload
    assert removed == ()


# -- layer boundaries and regressions ----------------------------------------


def test_the_lab_package_has_no_module_level_solspire_or_api_import():
    """``lab`` and ``solspire`` are both layer 2; a module-level edge is a new coupling.

    Only *module-level* imports count. ``sandbox.py`` reaches
    ``solspire.project_execution_service`` lazily inside two functions, which
    predates this change and is a runtime lookup rather than a static dependency
    edge — so it is out of scope here rather than silently tolerated.
    """
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "lab"
    offenders = []
    for path in root.rglob("*.py"):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith(("from solspire", "import solspire", "from api.", "import api.")):
                offenders.append(f"{path.name}: {line.strip()}")
    assert offenders == [], offenders


def test_the_new_execution_modules_do_not_reach_outside_their_layer_at_all():
    """The modules this change adds contain no cross-layer import, lazy or not."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "lab" / "engineering_lab"
    for name in ("execution_provider.py", "openhands_provider.py", "dispatch.py"):
        text = (root / name).read_text(encoding="utf-8")
        assert "solspire" not in text, name
        assert "from api" not in text, name


def test_model_gateway_vocabulary_is_unchanged_by_the_execution_contract():
    """This change adds an *execution* seam; the *model* gateway keeps its labels."""
    from lab.engineering_lab.gateway import CONFIG_CLASSES, ModelGateway

    assert CONFIG_CLASSES["openhands_compatible"] == "AGENT_RUNTIME"
    gateway = ModelGateway()
    descriptor = gateway.describe("openhands_compatible")
    # Still unbound as a model adapter: execution dispatch is a different seam.
    assert descriptor.adapter_bound is False
    assert descriptor.status == "UNCONFIGURED"


def test_natlas_and_ollama_descriptors_still_work(monkeypatch):
    from lab.engineering_lab.gateway import ModelGateway

    monkeypatch.delenv("N_ATLAS_BASE_URL", raising=False)
    gateway = ModelGateway()
    assert gateway.describe("n_atlas").status == "UNCONFIGURED"
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:9")
    assert gateway.describe("ollama").configured is False


def test_the_fake_runtime_binds_loopback_only():
    with FakeExecutionRuntime() as fake:
        host = urllib.parse.urlparse(fake.base_url).hostname
    assert host == "127.0.0.1"


def test_the_execution_provider_status_route_is_read_only():
    """The Lab exposes status, not dispatch: dispatch would change its pinned
    mutation surface, which is a separate reviewed decision."""
    from api.lab_routes import router

    routes = {route.path: route for route in router.routes}
    path = "/api/lab/engineering/execution/provider"
    assert path in routes
    assert routes[path].methods <= {"GET"}


def test_the_status_payload_keeps_the_four_axes_apart():
    from api.execution_providers import describe_execution_providers, reset_execution_provider

    reset_execution_provider()
    payload = describe_execution_providers()
    assert payload["contract"] == contract.CONTRACT_ID
    provider = payload["provider"]
    for key in ("configured", "reachable", "ready", "verified"):
        assert key in provider, key
    assert set(payload["capabilities"]["operations"]) <= set(contract.ALL_CAPABILITIES)
    reset_execution_provider()


def test_the_composition_root_does_not_deadlock_on_first_use():
    """``_LOCK`` is non-reentrant, so the dispatch builder must not re-enter it.

    Built as a bounded control rather than a plain call: a regression here hangs
    instead of failing, and a hanging test tells you nothing. The thread is a
    daemon so a deadlock cannot stop the interpreter from exiting.
    """
    import threading

    from api.execution_providers import describe_execution_providers, reset_execution_provider

    reset_execution_provider()
    result: dict = {}

    def build() -> None:
        try:
            result["payload"] = describe_execution_providers()
        except Exception as exc:  # pragma: no cover - surfaced through the assert
            result["error"] = exc

    worker = threading.Thread(target=build, daemon=True)
    worker.start()
    worker.join(timeout=10)
    assert not worker.is_alive(), "get_execution_dispatch deadlocked on _LOCK"
    assert "error" not in result, result.get("error")
    assert result["payload"]["provider"]["configured"] is False
    reset_execution_provider()
