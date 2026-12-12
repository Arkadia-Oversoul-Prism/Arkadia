from solspire.runtime_worker_client import RuntimeClient


def test_configuration_problems_require_http_and_a_digest_pinned_image():
    client = RuntimeClient(
        base_url="ftp://worker.invalid",
        signing_key="secret",
        key_id="worker-test",
        image="registry.example/arkadia/agent:latest",
    )
    problems = client.configuration_problems()
    assert any("http(s)" in problem for problem in problems)
    assert any("pinned by a full sha256 digest" in problem for problem in problems)


def test_configuration_problems_accept_a_complete_worker_configuration():
    client = RuntimeClient(
        base_url="https://worker.invalid",
        signing_key="secret",
        key_id="worker-test",
        image="registry.example/arkadia/agent@sha256:" + "a" * 64,
    )
    assert client.configuration_problems() == []


def test_configuration_problems_reject_plaintext_non_loopback_worker_url():
    client = RuntimeClient(
        base_url="http://worker.example",
        signing_key="secret",
        key_id="worker-test",
        image="registry.example/arkadia/agent@sha256:" + "a" * 64,
    )
    problems = client.configuration_problems()
    assert any("must use https" in problem for problem in problems)


def test_configuration_problems_accept_loopback_http_for_tests():
    client = RuntimeClient(
        base_url="http://127.0.0.1:18081",
        signing_key="secret",
        key_id="worker-test",
        image="registry.example/arkadia/agent@sha256:" + "a" * 64,
    )
    assert client.configuration_problems() == []


def test_configuration_problems_reject_a_partial_digest():
    client = RuntimeClient(
        base_url="https://worker.example",
        signing_key="secret",
        key_id="worker-test",
        image="registry.example/arkadia/agent@sha256:abc",
    )
    problems = client.configuration_problems()
    assert any("full sha256 digest" in problem for problem in problems)
