"""FastAPI application entry point and factory for DataMind IQ."""

from __future__ import annotations

import logging
from typing import Awaitable, Callable

from fastapi import FastAPI, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.router import api_router
from app.config import Settings, get_settings
from app.exceptions import CopilotServiceError, DatasetProcessingError
from app.schemas.common import ErrorDetail, ErrorResponse

logger = logging.getLogger("datamind_iq.api")

_HTTP_ERROR_CODES: dict[int, str] = {
    status.HTTP_400_BAD_REQUEST: "bad_request",
    status.HTTP_403_FORBIDDEN: "forbidden",
    status.HTTP_404_NOT_FOUND: "not_found",
    status.HTTP_405_METHOD_NOT_ALLOWED: "method_not_allowed",
    status.HTTP_413_CONTENT_TOO_LARGE: "payload_too_large",
    status.HTTP_422_UNPROCESSABLE_CONTENT: "validation_error",
    status.HTTP_429_TOO_MANY_REQUESTS: "rate_limited",
    status.HTTP_502_BAD_GATEWAY: "provider_error",
    status.HTTP_503_SERVICE_UNAVAILABLE: "service_unavailable",
    status.HTTP_504_GATEWAY_TIMEOUT: "gateway_timeout",
}


def _build_error_response(status_code: int, code: str, message: str) -> JSONResponse:
    payload = ErrorResponse(
        error=ErrorDetail(
            code=code,
            message=message,
            status_code=status_code,
        )
    )
    return JSONResponse(status_code=status_code, content=payload.model_dump())


def _register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(DatasetProcessingError)
    async def dataset_error_handler(
        _request: Request, exc: DatasetProcessingError
    ) -> JSONResponse:
        return _build_error_response(exc.status_code, exc.code, exc.message)

    @app.exception_handler(CopilotServiceError)
    async def copilot_error_handler(
        _request: Request, exc: CopilotServiceError
    ) -> JSONResponse:
        return _build_error_response(exc.status_code, exc.code, exc.message)

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        _request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        code = _HTTP_ERROR_CODES.get(exc.status_code, "http_error")
        message = (
            exc.detail
            if isinstance(exc.detail, str) and exc.detail.strip()
            else "The request could not be completed."
        )
        return _build_error_response(exc.status_code, code, message)

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _request: Request, _exc: RequestValidationError
    ) -> JSONResponse:
        return _build_error_response(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "validation_error",
            "The request payload or parameters failed validation.",
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        # Log only route metadata and exception type; never log request bodies or raw datasets.
        logger.error(
            "Unhandled error on %s %s: %s",
            request.method,
            request.url.path,
            type(exc).__name__,
        )
        return _build_error_response(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "internal_server_error",
            "An unexpected internal error occurred.",
        )


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure a FastAPI application instance."""
    resolved_settings = settings or get_settings()

    app = FastAPI(
        title=resolved_settings.app_name,
        version=resolved_settings.version,
        description=(
            "Stateless, session-based business intelligence, predictive analytics, "
            "LangGraph multi-agent Gemini Copilot, and in-memory ReportLab PDF reporting API. "
            "No database or permanent storage."
        ),
    )
    app.state.settings = resolved_settings

    # Strict CORS configuration sourced from ALLOWED_ORIGINS (no wildcards).
    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Accept"],
        expose_headers=["Content-Disposition", "X-Report-Pages", "X-Report-AI-Used"],
    )

    @app.middleware("http")
    async def apply_security_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
        response.headers.setdefault("Cache-Control", "no-store")
        return response

    _register_exception_handlers(app)
    app.include_router(api_router)

    return app


app = create_app()
