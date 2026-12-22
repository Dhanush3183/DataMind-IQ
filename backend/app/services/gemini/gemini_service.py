"""Stateless Gemini GenerateContent orchestrator with bounded manual tool dispatch.

Why GenerateContent instead of Interactions API in Phase 5:
- No live GEMINI_API_KEY was available in this build environment to verify the
  Interactions API wire contract against Google's servers.
- GenerateContent with declarative FunctionDeclarations, explicit stateless history,
  AutomaticFunctionCallingConfig(disable=True), and verbatim candidate replay
  (preserving thought signatures for thinking models like gemini-4-hydrogen) guarantees
  100% stateless, manually validated tool dispatch without server-persisted IDs.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any

from fastapi import status
from google.genai import types

from app.config import Settings
from app.exceptions import CopilotServiceError
from app.schemas.copilot import (
    ChatHistoryMessage,
    CopilotEvidenceItem,
    CopilotVisualization,
)
from app.services.copilot.context_builder import CopilotDatasetContext
from app.services.copilot.tool_dispatcher import dispatch_tool_call
from app.services.copilot.tool_registry import get_gemini_function_declarations
from app.services.gemini.client import (
    get_gemini_client,
    is_transient_provider_error,
    map_gemini_exception,
)
from app.services.gemini.conversation_manager import build_initial_contents, sanitize_history
from app.services.gemini.response_parser import parse_generate_content_response
from app.services.gemini.system_prompt import build_system_instruction

MAX_CALLS_PER_ROUND = 5


@dataclass
class CopilotTurnResult:
    text: str
    status: str = "success"  # "success" | "blocked" | "unavailable"
    evidence: list[CopilotEvidenceItem] = field(default_factory=list)
    used_tools: list[str] = field(default_factory=list)
    visualization: CopilotVisualization | None = None
    warnings: list[str] = field(default_factory=list)
    tool_rounds: int = 0
    tool_calls_executed: int = 0
    duration_ms: int = 0


def _build_config(
    settings: Settings,
    system_instruction: str,
    allow_tools: bool,
) -> types.GenerateContentConfig:
    if allow_tools:
        tool_decls = get_gemini_function_declarations()
        return types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=settings.gemini_temperature,
            max_output_tokens=settings.gemini_max_output_tokens,
            tools=[types.Tool(function_declarations=tool_decls)],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )
    return types.GenerateContentConfig(
        system_instruction=system_instruction,
        temperature=settings.gemini_temperature,
        max_output_tokens=settings.gemini_max_output_tokens,
        tool_config=types.ToolConfig(
            function_calling_config=types.FunctionCallingConfig(
                mode=types.FunctionCallingConfigMode.NONE
            )
        ),
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    )


async def _call_gemini_once(
    client: Any,
    settings: Settings,
    contents: list[types.Content],
    config: types.GenerateContentConfig,
) -> Any:
    """Execute one async GenerateContent call with timeout and max 1 transient retry."""
    last_exc: Exception | None = None
    for attempt in range(2):
        try:
            return await asyncio.wait_for(
                client.aio.models.generate_content(
                    model=settings.gemini_model,
                    contents=contents,
                    config=config,
                ),
                timeout=float(settings.gemini_request_timeout_seconds),
            )
        except Exception as exc:
            last_exc = exc
            if attempt == 0 and is_transient_provider_error(exc):
                await asyncio.sleep(0.5)
                continue
            raise map_gemini_exception(exc, settings.gemini_model) from exc

    assert last_exc is not None
    raise map_gemini_exception(last_exc, settings.gemini_model)


async def run_copilot_turn(
    *,
    ctx: CopilotDatasetContext,
    question: str,
    raw_history: list[ChatHistoryMessage],
    settings: Settings,
    client_override: Any | None = None,
) -> CopilotTurnResult:
    """Execute one bounded, stateless Gemini conversational turn with manual tool dispatch."""
    started = time.perf_counter()
    client = client_override if client_override is not None else get_gemini_client(settings)

    history = sanitize_history(raw_history, max_turns=settings.copilot_max_history_turns)
    contents = build_initial_contents(
        history=history,
        question=question,
        compact_dataset_context=ctx.to_compact_prompt_context(),
    )
    system_instruction = build_system_instruction()

    evidence: list[CopilotEvidenceItem] = []
    used_tools: list[str] = []
    warnings: list[str] = []
    visualization: CopilotVisualization | None = None
    tool_rounds = 0
    tool_calls_executed = 0

    for round_idx in range(settings.gemini_max_tool_rounds):
        config = _build_config(settings, system_instruction, allow_tools=True)
        response = await _call_gemini_once(client, settings, contents, config)
        parsed = parse_generate_content_response(response)

        if parsed.is_blocked:
            elapsed = max(1, int((time.perf_counter() - started) * 1000))
            return CopilotTurnResult(
                text=(
                    "This request could not be answered because the AI safety filter blocked the "
                    "response. Try rephrasing your analytical question."
                ),
                status="blocked",
                evidence=evidence,
                used_tools=used_tools,
                visualization=visualization,
                warnings=[f"Blocked reason: {parsed.finish_reason or 'policy'}"],
                tool_rounds=tool_rounds,
                tool_calls_executed=tool_calls_executed,
                duration_ms=elapsed,
            )

        if parsed.is_malformed:
            raise CopilotServiceError(
                status.HTTP_502_BAD_GATEWAY,
                "GEMINI_MALFORMED_RESPONSE",
                "Gemini returned an incomplete or malformed response. Please try again.",
            )

        if not parsed.function_calls:
            elapsed = max(1, int((time.perf_counter() - started) * 1000))
            return CopilotTurnResult(
                text=parsed.text,
                status="success",
                evidence=evidence,
                used_tools=used_tools,
                visualization=visualization,
                warnings=warnings,
                tool_rounds=tool_rounds,
                tool_calls_executed=tool_calls_executed,
                duration_ms=elapsed,
            )

        # Replay verbatim model Content (preserves thought signatures for Gemini 4).
        if parsed.candidate_content is not None:
            contents.append(parsed.candidate_content)

        tool_rounds += 1
        calls_to_run = parsed.function_calls[:MAX_CALLS_PER_ROUND]
        if len(parsed.function_calls) > MAX_CALLS_PER_ROUND:
            warnings.append(
                f"Additional tool calls in round {round_idx + 1} were capped at {MAX_CALLS_PER_ROUND}."
            )

        response_parts: list[types.Part] = []
        for fc in calls_to_run:
            result = dispatch_tool_call(
                ctx=ctx,
                tool_name=fc.name,
                raw_args=fc.args,
                max_output_chars=settings.copilot_max_tool_output_chars,
                configured_api_key=settings.gemini_api_key,
            )
            tool_calls_executed += 1
            if result.tool_name not in used_tools:
                used_tools.append(result.tool_name)
            if result.evidence is not None:
                evidence.append(result.evidence)
            if result.visualization is not None:
                visualization = result.visualization

            response_parts.append(
                types.Part.from_function_response(
                    name=fc.name,
                    response=result.response_payload,
                    id=fc.call_id,
                )
            )

        contents.append(types.Content(role="user", parts=response_parts))

    # Max tool rounds reached — request one final synthesis turn with tools disabled.
    warnings.append(
        f"Reached the maximum of {settings.gemini_max_tool_rounds} analytical tool rounds; summarizing verified results collected so far."
    )
    contents.append(
        types.Content(
            role="user",
            parts=[
                types.Part.from_text(
                    text="Please provide a final concise answer using only the verified tool results already returned above. Do not request more tools."
                )
            ],
        )
    )
    final_config = _build_config(settings, system_instruction, allow_tools=False)
    final_resp = await _call_gemini_once(client, settings, contents, final_config)
    final_parsed = parse_generate_content_response(final_resp)
    elapsed = max(1, int((time.perf_counter() - started) * 1000))

    if final_parsed.is_blocked:
        return CopilotTurnResult(
            text="The final explanation was blocked by the AI safety filter. Review the verified evidence summary below.",
            status="blocked",
            evidence=evidence,
            used_tools=used_tools,
            visualization=visualization,
            warnings=warnings,
            tool_rounds=tool_rounds,
            tool_calls_executed=tool_calls_executed,
            duration_ms=elapsed,
        )

    return CopilotTurnResult(
        text=final_parsed.text,
        status="success",
        evidence=evidence,
        used_tools=used_tools,
        visualization=visualization,
        warnings=warnings,
        tool_rounds=tool_rounds,
        tool_calls_executed=tool_calls_executed,
        duration_ms=elapsed,
    )
