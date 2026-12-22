"""Stateless DataMind Multi-Agent Copilot API routes (Phase 6 — LangGraph + Gemini)."""

from __future__ import annotations

import json
import logging
import uuid

from fastapi import APIRouter, File, Form, Request, UploadFile, status
from pydantic import ValidationError

from app.agents.permissions import AGENT_DISPLAY_NAMES
from app.api.routes.forecast import parse_forecast_config, parse_json_object, parse_role_mappings
from app.config import Settings
from app.exceptions import CopilotServiceError, DatasetProcessingError
from app.graph.workflow import run_multi_agent_copilot
from app.schemas.analysis import AnalysisConfigRequest
from app.schemas.copilot import (
    ChatHistoryMessage,
    CopilotChatResponse,
    CopilotMessagePayload,
    CopilotResponseMetadata,
    CopilotStatusResponse,
)
from app.services.analytics.analysis_engine import _validate_role_overrides
from app.services.copilot.context_builder import build_copilot_context
from app.services.copilot.rate_limiter import copilot_rate_limiter
from app.services.copilot.tool_registry import list_registered_tool_names
from app.services.dataset_types import SheetSelectionNeeded
from app.services.file_loader import load_uploaded_dataset

logger = logging.getLogger("datamind_iq.copilot")
router = APIRouter(prefix="/copilot", tags=["Copilot"])

_PRIVACY_NOTE = (
    "Uploaded files are processed in memory by the backend. Relevant dataset metadata "
    "and aggregated analytical results are sent to Google Gemini to generate responses. "
    "DataMind IQ does not maintain permanent application-level dataset or chat storage."
)


def _parse_history(raw: str | None) -> list[ChatHistoryMessage]:
    if raw is None or not raw.strip():
        return []
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise DatasetProcessingError(
            status.HTTP_400_BAD_REQUEST,
            "INVALID_CONVERSATION_HISTORY",
            "Field 'conversation_history' must contain valid JSON.",
        ) from exc
    if not isinstance(parsed, list):
        raise DatasetProcessingError(
            status.HTTP_400_BAD_REQUEST,
            "INVALID_CONVERSATION_HISTORY",
            "Field 'conversation_history' must be a JSON array.",
        )
    if len(parsed) > 50:
        parsed = parsed[-50:]

    messages: list[ChatHistoryMessage] = []
    for item in parsed:
        try:
            messages.append(ChatHistoryMessage.model_validate(item))
        except ValidationError as exc:
            raise DatasetProcessingError(
                status.HTTP_400_BAD_REQUEST,
                "INVALID_CONVERSATION_HISTORY",
                "Each entry in 'conversation_history' must have role ('user' or 'assistant') and non-empty content.",
            ) from exc
    return messages


def _parse_analysis_config(raw: str | None) -> AnalysisConfigRequest:
    obj = parse_json_object(raw, "analysis_configuration", "INVALID_ANALYSIS_CONFIG")
    try:
        return AnalysisConfigRequest.model_validate(obj)
    except ValidationError as exc:
        msg = exc.errors()[0]["msg"] if exc.errors() else "validation failed"
        raise DatasetProcessingError(
            status.HTTP_400_BAD_REQUEST,
            "INVALID_ANALYSIS_CONFIG",
            f"Invalid analysis_configuration parameters: {msg}.",
        ) from exc


def _resolve_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        first = forwarded.split(",")[0].strip()
        if first:
            return first
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


@router.get(
    "/status",
    response_model=CopilotStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Inspect non-sensitive Gemini Copilot configuration status",
)
async def get_copilot_status(request: Request) -> CopilotStatusResponse:
    settings: Settings = request.app.state.settings
    tools = list_registered_tool_names()
    return CopilotStatusResponse(
        configured=settings.is_gemini_configured,
        model=settings.gemini_model,
        api_interface="generate_content",
        orchestration="langgraph_multi_agent",
        max_question_length=settings.copilot_max_question_length,
        max_history_turns=settings.copilot_max_history_turns,
        max_tool_rounds=settings.gemini_max_tool_rounds,
        rate_limit_per_minute=settings.copilot_rate_limit_per_minute,
        tool_count=len(tools),
        tools=tools,
        agents=list(AGENT_DISPLAY_NAMES.keys()),
        privacy_note=_PRIVACY_NOTE,
    )


@router.post(
    "/chat",
    response_model=CopilotChatResponse,
    status_code=status.HTTP_200_OK,
    summary="Ask DataMind Copilot a natural-language question about the uploaded dataset",
)
async def copilot_chat_endpoint(
    request: Request,
    file: UploadFile = File(..., description="Original CSV (.csv) or Excel (.xlsx) file."),
    question: str = Form(..., description="Current user question."),
    conversation_history: str | None = Form(default=None),
    sheet_name: str | None = Form(default=None),
    column_role_mappings: str | None = Form(default=None),
    analysis_configuration: str | None = Form(default=None),
    forecast_configuration: str | None = Form(default=None),
    conversation_id: str | None = Form(default=None),
    active_section: str | None = Form(default=None),
    selected_metric: str | None = Form(default=None),
) -> CopilotChatResponse:
    settings: Settings = request.app.state.settings
    conv_id = (conversation_id or "").strip()[:80] or str(uuid.uuid4())

    cleaned_question = (question or "").strip()
    if not cleaned_question:
        raise DatasetProcessingError(
            status.HTTP_400_BAD_REQUEST,
            "EMPTY_QUESTION",
            "Please enter a question for DataMind Copilot.",
        )
    if len(cleaned_question) > settings.copilot_max_question_length:
        raise DatasetProcessingError(
            status.HTTP_400_BAD_REQUEST,
            "QUESTION_TOO_LONG",
            f"Question exceeds the maximum length of {settings.copilot_max_question_length:,} characters.",
        )

    history = _parse_history(conversation_history)
    roles_raw = parse_role_mappings(column_role_mappings)
    a_cfg = _parse_analysis_config(analysis_configuration)
    f_cfg = parse_forecast_config(forecast_configuration)

    if not settings.is_gemini_configured:
        await file.close()
        return CopilotChatResponse(
            status="configuration_required",
            conversation_id=conv_id,
            message=CopilotMessagePayload(
                content=(
                    "DataMind Copilot is not yet connected because `GEMINI_API_KEY` is not "
                    "configured on the backend. Add your key to `backend/.env` (or Render "
                    "environment variables) and restart the server. All upload, BI analysis, "
                    "and PredictIQ forecasting features remain fully usable."
                )
            ),
            warnings=["GEMINI_API_KEY is missing on the server."],
            metadata=CopilotResponseMetadata(model=settings.gemini_model),
        )

    # Lightweight per-IP sliding window rate limiter + concurrency guard.
    client_ip = _resolve_client_ip(request)
    allowed, reason, remaining = copilot_rate_limiter.try_acquire(
        client_key=client_ip,
        max_per_minute=settings.copilot_rate_limit_per_minute,
        max_active=settings.copilot_max_active_requests,
    )
    if not allowed:
        await file.close()
        detail = (
            "Too many Copilot requests are running simultaneously. Please wait a moment and retry."
            if reason == "concurrency_limit"
            else f"Copilot rate limit reached ({settings.copilot_rate_limit_per_minute} questions/min). Please wait shortly before asking again."
        )
        raise CopilotServiceError(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "COPILOT_RATE_LIMITED",
            detail,
        )

    try:
        try:
            loaded = await load_uploaded_dataset(
                upload=file, settings=settings, sheet_name=sheet_name
            )
        finally:
            await file.close()

        if isinstance(loaded, SheetSelectionNeeded):
            raise DatasetProcessingError(
                status.HTTP_400_BAD_REQUEST,
                "SHEET_SELECTION_REQUIRED",
                "Multiple usable worksheets exist. Provide sheet_name before asking Copilot questions.",
            )

        validated_roles = _validate_role_overrides(loaded, roles_raw)
        ctx = build_copilot_context(
            loaded=loaded,
            role_overrides=validated_roles,
            analysis_config=a_cfg,
            forecast_config=f_cfg,
            active_section=active_section,
            selected_metric=selected_metric,
        )

        response = await run_multi_agent_copilot(
            copilot_ctx=ctx,
            question=cleaned_question,
            conversation_history=history,
            conversation_id=conv_id,
            settings=settings,
            rate_limit_remaining=remaining,
        )
        # Safe observability metadata only (never log prompts, files, keys, or raw values).
        if response.execution_metadata:
            logger.info(
                "copilot_graph_completed agents=%s tools=%d gemini_calls=%d steps=%d duration_ms=%d",
                ",".join(response.execution_metadata.agents_used),
                response.execution_metadata.tool_calls,
                response.execution_metadata.gemini_calls,
                response.execution_metadata.graph_steps,
                response.execution_metadata.duration_ms,
            )
        return response
    finally:
        copilot_rate_limiter.release()
