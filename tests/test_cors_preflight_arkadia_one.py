"""Browser preflight contract for the Arkadia One production origin.

The observed production failure was ``OPTIONS /api/me`` (and the two SolSpire
paths) returning ``400 Disallowed CORS origin`` for
``https://arkadia-one.vercel.app``. These tests exercise the composed FastAPI
application, not a copy of the middleware configuration.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from api.cors_policy import ARKADIA_ONE_ORIGIN, resolve_cors_origins
from api.main import app

client = TestClient(app)

AFFECTED_PATHS = ["/api/me", "/solspire/projects", "/solspire/workspace"]
REQUIRED_HEADERS = "authorization,content-type"


def _preflight(path: str, *, origin: str = ARKADIA_ONE_ORIGIN, method: str = "GET"):
    return client.options(
        path,
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": method,
            "Access-Control-Request-Headers": REQUIRED_HEADERS,
        },
    )


def test_production_default_admits_arkadia_one_and_keeps_render_origin():
    origins = resolve_cors_origins(configured="", production=True)

    assert ARKADIA_ONE_ORIGIN in origins
    assert "https://arkadia-qzu4.onrender.com" in origins
    assert "*" not in origins
    assert not any(origin.startswith("http://localhost") for origin in origins)


def test_configured_origins_are_preserved_and_arkadia_one_is_added():
    origins = resolve_cors_origins(
        configured="https://existing.example,https://second.example", production=True
    )

    assert origins[:2] == ["https://existing.example", "https://second.example"]
    assert ARKADIA_ONE_ORIGIN in origins
    assert len(origins) == 3
    assert "*" not in origins


def test_configured_wildcard_is_not_admitted():
    origins = resolve_cors_origins(configured="*,https://existing.example", production=True)

    assert "*" not in origins
    assert "https://existing.example" in origins
    assert ARKADIA_ONE_ORIGIN in origins


@pytest.mark.parametrize("path", AFFECTED_PATHS)
def test_preflight_from_arkadia_one_is_admitted(path):
    response = _preflight(path)

    assert response.status_code == 200, response.text
    assert response.headers["access-control-allow-origin"] == ARKADIA_ONE_ORIGIN
    assert "GET" in response.headers["access-control-allow-methods"]
    assert response.headers["access-control-allow-credentials"] == "true"

    allowed_headers = {
        header.strip().lower()
        for header in response.headers["access-control-allow-headers"].split(",")
    }
    assert {"authorization", "content-type"} <= allowed_headers


def test_preflight_admits_post_for_mission_creation():
    response = _preflight("/api/lab/engineering/sessions", method="POST")

    assert response.status_code == 200, response.text
    assert response.headers["access-control-allow-origin"] == ARKADIA_ONE_ORIGIN
    assert "POST" in response.headers["access-control-allow-methods"]


def test_preflight_rejects_an_unapproved_origin():
    response = _preflight("/api/me", origin="https://not-arkadia.example")

    assert response.status_code == 400
    assert "Disallowed CORS origin" in response.text
    assert "access-control-allow-origin" not in response.headers


def test_no_wildcard_origin_is_emitted():
    response = _preflight("/api/me")

    assert response.headers["access-control-allow-origin"] == ARKADIA_ONE_ORIGIN
    assert response.headers["access-control-allow-origin"] != "*"


@pytest.mark.parametrize("path", AFFECTED_PATHS)
def test_authentication_remains_required_after_cors_admission(path):
    response = client.get(path, headers={"Origin": ARKADIA_ONE_ORIGIN})

    assert response.status_code == 401
    assert response.json()["detail"] == "Authentication required"
    assert response.headers["access-control-allow-origin"] == ARKADIA_ONE_ORIGIN


def test_authorization_boundary_remains_required_after_cors_admission():
    response = client.get(
        "/api/lab/engineering/repository", headers={"Origin": ARKADIA_ONE_ORIGIN}
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Authentication required"
    assert response.headers["access-control-allow-origin"] == ARKADIA_ONE_ORIGIN
