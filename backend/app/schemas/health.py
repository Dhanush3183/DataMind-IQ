"""Health-check response schema."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Response returned by GET /health."""

    status: Literal["ok"] = Field(default="ok", description="Operational status of the service.")
    service: str = Field(..., description="Canonical service identifier.")
    version: str = Field(..., description="Semantic API version.")
