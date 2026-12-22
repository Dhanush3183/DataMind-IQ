"""Thread-safe Gemini SDK client factory and safe provider error mapping."""

from __future__ import annotations

import hashlib
import threading

from fastapi import status
from google import genai
from google.genai import errors, types

from app.config import Settings
from app.exceptions import CopilotServiceError

_client_lock = threading.Lock()
_client_cache: dict[tuple[str, int], genai.Client] = {}


def get_gemini_client(settings: Settings) -> genai.Client:
    """Return a cached google-genai Client without ever exposing or logging the API key."""
    if not settings.is_gemini_configured or not settings.gemini_api_key:
        raise CopilotServiceError(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "GEMINI_NOT_CONFIGURED",
            "GEMINI_API_KEY is not configured on the backend. Add it to backend/.env (or Render environment settings) to enable DataMind Copilot.",
        )

    key = settings.gemini_api_key
    timeout_ms = settings.gemini_request_timeout_seconds * 1000
    key_digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]
    cache_key = (key_digest, timeout_ms)

    with _client_lock:
        client = _client_cache.get(cache_key)
        if client is None:
            if len(_client_cache) >= 4:
                _client_cache.clear()
            client = genai.Client(
                api_key=key,
                http_options=types.HttpOptions(timeout=timeout_ms),
            )
            _client_cache[cache_key] = client
        return client


def clear_client_cache() -> None:
    """Utility for tests to reset cached SDK clients cleanly."""
    with _client_lock:
        _client_cache.clear()


def is_transient_provider_error(exc: Exception) -> bool:
    """Return True only for short-lived 503/connection errors (never 429 quota)."""
    if isinstance(exc, errors.APIError):
        return exc.code == 503
    return isinstance(exc, ConnectionError)


def map_gemini_exception(exc: Exception, model_name: str) -> CopilotServiceError:
    """Translate raw SDK/provider exceptions into safe user-facing errors (zero secrets)."""
    if isinstance(exc, CopilotServiceError):
        return exc
    if isinstance(exc, TimeoutError):
        return CopilotServiceError(
            status.HTTP_504_GATEWAY_TIMEOUT,
            "GEMINI_TIMEOUT",
            "The Gemini API request timed out. Please try a simpler question or try again shortly.",
        )
    if isinstance(exc, errors.APIError):
        code = getattr(exc, "code", None)
        if code == 429:
            return CopilotServiceError(
                status.HTTP_429_TOO_MANY_REQUESTS,
                "GEMINI_RATE_LIMITED",
                "Gemini API rate limit or quota was reached. Please wait a moment and try again.",
            )
        if code in {401, 403}:
            return CopilotServiceError(
                status.HTTP_502_BAD_GATEWAY,
                "GEMINI_AUTH_ERROR",
                "Gemini API authentication failed. Verify the backend GEMINI_API_KEY configuration.",
            )
        if code == 404:
            return CopilotServiceError(
                status.HTTP_502_BAD_GATEWAY,
                "GEMINI_MODEL_UNAVAILABLE",
                f"Configured Gemini model '{model_name}' is unavailable for this API key. Check GEMINI_MODEL.",
            )
        if code == 400:
            return CopilotServiceError(
                status.HTTP_502_BAD_GATEWAY,
                "GEMINI_BAD_REQUEST",
                "Gemini could not process this request format or tool schema. Try rephrasing your question.",
            )
        if code == 503:
            return CopilotServiceError(
                status.HTTP_503_SERVICE_UNAVAILABLE,
                "GEMINI_UNAVAILABLE",
                "Google Gemini is temporarily unavailable. Other DataMind IQ pages remain usable.",
            )
        return CopilotServiceError(
            status.HTTP_502_BAD_GATEWAY,
            "GEMINI_PROVIDER_ERROR",
            "Google Gemini returned an unexpected error. Please try again later.",
        )
    return CopilotServiceError(
        status.HTTP_502_BAD_GATEWAY,
        "GEMINI_PROVIDER_ERROR",
        "Unable to complete the request with Google Gemini. Other DataMind IQ features remain available.",
    )
