"""Service logic for the health-check endpoint."""

from __future__ import annotations

from app.config import Settings
from app.schemas.health import HealthResponse


def get_health_status(settings: Settings) -> HealthResponse:
    """Build the health response payload from active application settings."""
    return HealthResponse(
        status="ok",
        service=settings.service_name,
        version=settings.version,
    )
