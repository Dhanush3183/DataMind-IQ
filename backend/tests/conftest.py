"""Pytest fixtures for DataMind IQ backend tests."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


@pytest.fixture()
def test_settings() -> Settings:
    """Return deterministic settings mirroring local development defaults."""
    return Settings(
        environment="test",
        allowed_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    )


@pytest.fixture()
def client(test_settings: Settings) -> TestClient:
    """Return a FastAPI TestClient wired to a fresh application instance."""
    app = create_app(test_settings)
    with TestClient(app) as test_client:
        yield test_client
