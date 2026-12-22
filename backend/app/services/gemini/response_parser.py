"""Defensive response parsing for Google GenAI GenerateContent responses."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from google.genai import types

_BLOCKED_FINISH_REASONS = {
    "SAFETY",
    "RECITATION",
    "BLOCKLIST",
    "PROHIBITED_CONTENT",
    "SPII",
    "IMAGE_SAFETY",
    "IMAGE_PROHIBITED_CONTENT",
    "MODEL_ARMOR",
}


@dataclass
class ExtractedFunctionCall:
    name: str
    args: dict[str, Any]
    call_id: str | None = None


@dataclass
class ParsedGeminiTurn:
    text: str
    function_calls: list[ExtractedFunctionCall] = field(default_factory=list)
    candidate_content: types.Content | None = None
    finish_reason: str | None = None
    is_blocked: bool = False
    is_malformed: bool = False


def parse_generate_content_response(response: Any) -> ParsedGeminiTurn:
    """Safely extract text, function calls, and finish status from a Gemini response."""
    if response is None:
        return ParsedGeminiTurn(text="", is_malformed=True)

    candidates = getattr(response, "candidates", None) or []
    if not candidates:
        # Check prompt_feedback block reason when no candidates are returned.
        feedback = getattr(response, "prompt_feedback", None)
        block_reason = getattr(feedback, "block_reason", None) if feedback else None
        if block_reason is not None:
            return ParsedGeminiTurn(
                text="",
                finish_reason=str(block_reason),
                is_blocked=True,
            )
        return ParsedGeminiTurn(text="", is_malformed=True)

    cand = candidates[0]
    raw_reason = getattr(cand, "finish_reason", None)
    finish_name = getattr(raw_reason, "name", None) or (str(raw_reason) if raw_reason is not None else None)
    if finish_name in _BLOCKED_FINISH_REASONS:
        return ParsedGeminiTurn(
            text="",
            finish_reason=finish_name,
            is_blocked=True,
        )

    content = getattr(cand, "content", None)
    parts = getattr(content, "parts", None) or [] if content is not None else []

    text_chunks: list[str] = []
    calls: list[ExtractedFunctionCall] = []

    for part in parts:
        # Ignore internal thinking summaries when collecting visible assistant text.
        is_thought = bool(getattr(part, "thought", False))
        fc = getattr(part, "function_call", None)
        if fc is not None:
            fc_name = str(getattr(fc, "name", "") or "")
            raw_args = getattr(fc, "args", None)
            args_dict = dict(raw_args) if isinstance(raw_args, dict) else {}
            fc_id = getattr(fc, "id", None)
            calls.append(
                ExtractedFunctionCall(
                    name=fc_name,
                    args=args_dict,
                    call_id=str(fc_id) if fc_id is not None else None,
                )
            )
            continue

        part_text = getattr(part, "text", None)
        if isinstance(part_text, str) and part_text and not is_thought:
            text_chunks.append(part_text)

    combined_text = "\n".join(text_chunks).strip()
    if not combined_text and not calls and finish_name == "MALFORMED_FUNCTION_CALL":
        return ParsedGeminiTurn(text="", finish_reason=finish_name, is_malformed=True)

    return ParsedGeminiTurn(
        text=combined_text,
        function_calls=calls,
        candidate_content=content,
        finish_reason=finish_name,
        is_blocked=False,
        is_malformed=False,
    )
