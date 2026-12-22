"""Shared API error response schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    """Structured error detail payload."""

    code: str = Field(..., description="Machine-readable error identifier.")
    message: str = Field(..., description="Human-readable error summary.")
    status_code: int = Field(..., description="HTTP status code associated with the error.")


class ErrorResponse(BaseModel):
    """Standardized JSON envelope returned for API errors."""

    error: ErrorDetail
