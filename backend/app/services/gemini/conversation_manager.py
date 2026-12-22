"""Stateless conversation history sanitization and Content construction."""

from __future__ import annotations

import json
from typing import Any

from google.genai import types

from app.schemas.copilot import ChatHistoryMessage
from app.services.copilot.privacy_filter import sanitize_untrusted_text


def sanitize_history(
    raw_history: list[ChatHistoryMessage],
    max_turns: int,
    max_message_chars: int = 2500,
) -> list[ChatHistoryMessage]:
    """Bound conversation history to the latest ``max_turns`` exchanges (strictly in-memory)."""
    max_messages = max(2, max_turns * 2)
    cleaned: list[ChatHistoryMessage] = []
    for item in raw_history:
        text = sanitize_untrusted_text(item.content.strip(), max_length=max_message_chars)
        if not text:
            continue
        cleaned.append(ChatHistoryMessage(role=item.role, content=text))

    bounded = cleaned[-max_messages:]
    # Drop leading assistant messages so Gemini always receives alternating user-first history.
    while bounded and bounded[0].role != "user":
        bounded.pop(0)
    return bounded


def build_initial_contents(
    history: list[ChatHistoryMessage],
    question: str,
    compact_dataset_context: dict[str, Any],
) -> list[types.Content]:
    """Build explicit stateless Gemini Content list for a single turn (zero stored IDs)."""
    contents: list[types.Content] = []
    for msg in history:
        gemini_role = "user" if msg.role == "user" else "model"
        contents.append(
            types.Content(
                role=gemini_role,
                parts=[types.Part.from_text(text=msg.content)],
            )
        )

    context_json = json.dumps(compact_dataset_context, ensure_ascii=False, default=str)
    current_turn_text = (
        "<dataset_metadata>\n"
        f"{context_json}\n"
        "</dataset_metadata>\n\n"
        f"User question:\n{question.strip()}"
    )
    contents.append(
        types.Content(
            role="user",
            parts=[types.Part.from_text(text=current_turn_text)],
        )
    )
    return contents
