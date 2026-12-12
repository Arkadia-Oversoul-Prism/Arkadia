from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEPLOY = ROOT / "deploy" / "hetzner-runtime-worker"


def test_rootless_unit_is_the_preferred_worker_unit():
    text = (DEPLOY / "systemd" / "arkadia-runtime-worker-rootless.service").read_text()
    assert "DOCKER_HOST=unix:///run/user/1000/docker.sock" in text
    assert "SupplementaryGroups=docker" not in text
    assert "Requires=docker.service" not in text
    assert "User=arkadia-worker" in text
    for directive in (
        "UMask=0077",
        "NoNewPrivileges=true",
        "PrivateDevices=true",
        "ProtectSystem=strict",
        "ProtectClock=true",
        "RestrictNamespaces=true",
        "SystemCallArchitectures=native",
        "CapabilityBoundingSet=",
        "SystemCallFilter=@system-service",
        "MemoryMax=1G",
    ):
        assert directive in text


def test_root_level_unit_is_explicitly_marked_as_a_fallback():
    text = (DEPLOY / "systemd" / "arkadia-runtime-worker.service").read_text()
    assert "host-root-equivalent" in text
    assert "SupplementaryGroups=docker" in text
    assert "UMask=0077" in text
    assert "CapabilityBoundingSet=" in text


def test_nginx_requires_client_certificates_and_aligns_timeouts():
    text = (DEPLOY / "proxy" / "arkadia-worker-mtls.conf").read_text()
    assert "ssl_verify_client on;" in text
    assert "ssl_client_certificate" in text
    assert "ssl_crl" in text
    assert "proxy_read_timeout 130s;" in text
    assert "proxy_send_timeout 130s;" in text


def test_docs_cover_private_state_and_file_permissions():
    text = (DEPLOY / "README.md").read_text()
    assert "install -m 600" in text
    assert "install -d -m 700" in text
    assert "state.db" in text
    assert "rootless" in text.lower()
    assert "130s" in text


def test_worker_env_example_contains_state_path_and_bind_guard():
    text = (DEPLOY / "worker.env.example").read_text()
    assert "ARKADIA_WORKER_STATE_PATH=" in text
    assert "ARKADIA_WORKER_ALLOW_PUBLIC_BIND=" in text
