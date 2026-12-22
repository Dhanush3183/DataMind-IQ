"""Backend tests for Phase 1 application startup, health check, errors, and CORS."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings, parse_allowed_origins
from app.main import create_app


def test_app_starts_and_exposes_metadata() -> None:
    app = create_app(Settings(environment="test"))
    assert app.title == "DataMind IQ API"
    assert app.version == "0.1.0"


def test_health_endpoint_returns_expected_payload(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "datamind-iq-api",
        "version": "0.1.0",
    }
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["cache-control"] == "no-store"


def test_invalid_route_returns_structured_404(client: TestClient) -> None:
    response = client.get("/api/v1/does-not-exist")

    assert response.status_code == 404
    body = response.json()
    assert "error" in body
    assert body["error"]["code"] == "not_found"
    assert body["error"]["status_code"] == 404
    assert isinstance(body["error"]["message"], str) and body["error"]["message"]


def test_invalid_method_on_health_returns_structured_405(client: TestClient) -> None:
    response = client.post("/health")

    assert response.status_code == 405
    body = response.json()
    assert body["error"]["code"] == "method_not_allowed"
    assert body["error"]["status_code"] == 405


@pytest.mark.parametrize(
    "origin",
    ["http://localhost:5173", "http://127.0.0.1:5173"],
)
def test_cors_allows_configured_local_origins(client: TestClient, origin: str) -> None:
    response = client.get("/health", headers={"Origin": origin})

    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == origin
    assert response.headers.get("access-control-allow-credentials") is None


def test_cors_preflight_allows_configured_origin(client: TestClient) -> None:
    response = client.options(
        "/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "Accept",
        },
    )

    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_cors_rejects_unlisted_origin(client: TestClient) -> None:
    response = client.get("/health", headers={"Origin": "https://untrusted.example"})

    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") is None


def test_allowed_origins_parser_normalizes_values() -> None:
    parsed = parse_allowed_origins(
        " https://datamind-iq.vercel.app/ , http://localhost:5173 , "
    )
    assert parsed == ["https://datamind-iq.vercel.app", "http://localhost:5173"]


def test_settings_rejects_wildcard_and_malformed_origins() -> None:
    with pytest.raises(ValidationError):
        Settings(allowed_origins=["*"])

    with pytest.raises(ValidationError):
        Settings(allowed_origins=["localhost:5173"])

    with pytest.raises(ValidationError):
        Settings(allowed_origins=[])


def test_unhandled_exception_returns_safe_500() -> None:
    app = create_app(Settings(environment="test"))

    @app.get("/_test-error")
    def trigger_error() -> None:
        raise RuntimeError("sensitive internal detail")

    with TestClient(app, raise_server_exceptions=False) as error_client:
        response = error_client.get("/_test-error")

    assert response.status_code == 500
    body = response.json()
    assert body["error"]["code"] == "internal_server_error"
    assert body["error"]["status_code"] == 500
    assert "sensitive internal detail" not in response.text
