"""Health and readiness check endpoint routes."""

from __future__ import annotations

import reportlab
from fastapi import APIRouter, Request, status

from app.graph.workflow import get_compiled_graph
from app.schemas.health import HealthResponse
from app.schemas.report import ReadinessResponse
from app.services.health_service import get_health_status

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Service health check",
    description="Returns the current operational status, service identifier, and API version.",
)
def health_check(request: Request) -> HealthResponse:
    """Return service health metadata without touching Gemini, ML, database, or disk state."""
    settings = request.app.state.settings
    return get_health_status(settings)


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    status_code=status.HTTP_200_OK,
    summary="Application readiness check",
    description="Confirms core orchestration and PDF engines are initialized without calling external AI.",
)
def readiness_check(request: Request) -> ReadinessResponse:
    settings = request.app.state.settings
    graph = get_compiled_graph()
    return ReadinessResponse(
        status="ready",
        service=settings.service_name,
        version=settings.version,
        langgraph_compiled=graph is not None and graph.checkpointer is None,
        gemini_configured=settings.is_gemini_configured,
        pdf_engine=f"reportlab=={reportlab.__version__}",
    )
