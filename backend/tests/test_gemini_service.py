"""Unit tests for Gemini client error mapping, parser, conversation manager, and tool loop."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pandas as pd
import pytest
from google.genai import errors, types

from app.config import Settings
from app.exceptions import CopilotServiceError
from app.schemas.analysis import AnalysisConfigRequest
from app.schemas.copilot import ChatHistoryMessage
from app.schemas.forecast import ForecastConfigRequest
from app.services.copilot.context_builder import build_copilot_context
from app.services.dataset_types import ColumnHeaderMeta, LoadedDataset
from app.services.gemini.client import clear_client_cache, get_gemini_client, map_gemini_exception
from app.services.gemini.conversation_manager import sanitize_history
from app.services.gemini.gemini_service import run_copilot_turn
from app.services.gemini.response_parser import parse_generate_content_response


class _FakeAPIError(errors.APIError):
    def __init__(self, code: int, message: str = "provider error"):
        super().__init__(code=code, response_json={"error": {"message": message}})


class _FakeAsyncModels:
    def __init__(self, responses):
        self._responses = list(responses)
        self.calls = []

    async def generate_content(self, *, model, contents, config):
        self.calls.append({"model": model, "contents": list(contents), "config": config})
        nxt = self._responses.pop(0)
        if isinstance(nxt, Exception):
            raise nxt
        return nxt


class _FakeClient:
    def __init__(self, responses):
        self.models = _FakeAsyncModels(responses)
        self.aio = SimpleNamespace(models=self.models)


def _sample_ctx():
    df = pd.DataFrame(
        {
            "Order_Date": ["2025-01-01", "2025-01-02", "2025-01-03", "2025-01-04"],
            "Product": ["Alpha", "Beta", "Alpha", "Beta"],
            "Revenue": [100.0, 250.0, 150.0, 300.0],
        }
    )
    loaded = LoadedDataset(
        filename="mini.csv",
        file_type="csv",
        file_size_bytes=128,
        dataframe=df,
        headers=[ColumnHeaderMeta(index=i, display_name=c, original_name=c) for i, c in enumerate(df.columns)],
    )
    return build_copilot_context(loaded, {}, AnalysisConfigRequest(), ForecastConfigRequest())


def _fc_response(name: str, args: dict, call_id: str = "call-1"):
    content = types.Content(
        role="model",
        parts=[
            types.Part.from_text(text="thinking..."),
            types.Part(function_call=types.FunctionCall(name=name, args=args, id=call_id)),
        ],
    )
    return SimpleNamespace(
        candidates=[SimpleNamespace(content=content, finish_reason=types.FinishReason.STOP)]
    )


def _text_response(text: str, finish_reason=types.FinishReason.STOP):
    content = types.Content(role="model", parts=[types.Part.from_text(text=text)])
    return SimpleNamespace(candidates=[SimpleNamespace(content=content, finish_reason=finish_reason)])


def test_missing_key_raises_safe_503() -> None:
    clear_client_cache()
    settings = Settings(gemini_api_key=None)
    with pytest.raises(CopilotServiceError) as exc_info:
        get_gemini_client(settings)
    assert exc_info.value.status_code == 503
    assert exc_info.value.code == "GEMINI_NOT_CONFIGURED"


def test_error_mapping_never_leaks_raw_messages_or_secrets() -> None:
    cases = [
        (_FakeAPIError(400, "secret=xyz"), 502, "GEMINI_BAD_REQUEST"),
        (_FakeAPIError(401, "bad key AIzaSySECRET"), 502, "GEMINI_AUTH_ERROR"),
        (_FakeAPIError(403, "forbidden"), 502, "GEMINI_AUTH_ERROR"),
        (_FakeAPIError(404, "model missing"), 502, "GEMINI_MODEL_UNAVAILABLE"),
        (_FakeAPIError(429, "quota"), 429, "GEMINI_RATE_LIMITED"),
        (_FakeAPIError(500, "boom"), 502, "GEMINI_PROVIDER_ERROR"),
        (_FakeAPIError(503, "busy"), 503, "GEMINI_UNAVAILABLE"),
        (TimeoutError("timeout"), 504, "GEMINI_TIMEOUT"),
    ]
    for exc, expected_status, expected_code in cases:
        mapped = map_gemini_exception(exc, "gemini-4-hydrogen")
        assert mapped.status_code == expected_status
        assert mapped.code == expected_code
        assert "AIzaSySECRET" not in mapped.message
        assert "secret=xyz" not in mapped.message


def test_response_parser_handles_blocks_malformed_and_thought_parts() -> None:
    assert parse_generate_content_response(None).is_malformed
    blocked_resp = SimpleNamespace(
        candidates=[SimpleNamespace(content=None, finish_reason=types.FinishReason.SAFETY)]
    )
    assert parse_generate_content_response(blocked_resp).is_blocked

    prompt_blocked = SimpleNamespace(
        candidates=[], prompt_feedback=SimpleNamespace(block_reason="SAFETY")
    )
    assert parse_generate_content_response(prompt_blocked).is_blocked

    thought_resp = SimpleNamespace(
        candidates=[
            SimpleNamespace(
                content=types.Content(
                    role="model",
                    parts=[
                        types.Part(text="internal reasoning", thought=True),
                        types.Part(text="Final visible answer."),
                    ],
                ),
                finish_reason=types.FinishReason.STOP,
            )
        ]
    )
    parsed = parse_generate_content_response(thought_resp)
    assert parsed.text == "Final visible answer."


def test_sanitize_history_bounds_and_drops_leading_assistant() -> None:
    raw = [
        ChatHistoryMessage(role="assistant", content="orphan"),
        ChatHistoryMessage(role="user", content="Q1"),
        ChatHistoryMessage(role="assistant", content="A1"),
        ChatHistoryMessage(role="user", content="Q2"),
        ChatHistoryMessage(role="assistant", content="A2"),
    ]
    cleaned = sanitize_history(raw, max_turns=2)
    assert [m.content for m in cleaned] == ["Q1", "A1", "Q2", "A2"]


def test_run_copilot_turn_executes_manual_tool_dispatch_and_replays_content() -> None:
    ctx = _sample_ctx()
    settings = Settings(gemini_api_key="test-only-key", gemini_model="gemini-4-hydrogen")
    fake = _FakeClient(
        [
            _fc_response(
                "compare_groups",
                {"metric": "Revenue", "group_by": "Product", "aggregation": "sum", "limit": 2, "include_chart": True},
            ),
            _text_response("Beta generated the highest revenue at 550.00."),
        ]
    )

    result = asyncio.run(
        run_copilot_turn(
            ctx=ctx,
            question="Which product generated the highest revenue?",
            raw_history=[],
            settings=settings,
            client_override=fake,
        )
    )
    assert result.status == "success"
    assert "Beta" in result.text
    assert result.used_tools == ["compare_groups"]
    assert result.tool_rounds == 1
    assert result.tool_calls_executed == 1
    assert result.evidence[0].values["leading_group"] == "Beta"
    assert result.evidence[0].values["leading_value"] == 550.0
    assert result.visualization is not None
    # Confirm AFC was explicitly disabled on every SDK call.
    assert fake.models.calls[0]["config"].automatic_function_calling.disable is True


def test_run_copilot_turn_stops_at_max_rounds_and_forces_synthesis() -> None:
    ctx = _sample_ctx()
    settings = Settings(gemini_api_key="test-only-key", gemini_max_tool_rounds=2)
    fake = _FakeClient(
        [
            _fc_response("get_dataset_overview", {}, "c1"),
            _fc_response("list_available_columns", {}, "c2"),
            _text_response("Final synthesized answer from collected results."),
        ]
    )
    result = asyncio.run(
        run_copilot_turn(
            ctx=ctx,
            question="Keep checking",
            raw_history=[],
            settings=settings,
            client_override=fake,
        )
    )
    assert result.tool_rounds == 2
    assert "maximum" in result.warnings[0].lower()
    final_cfg = fake.models.calls[-1]["config"]
    assert final_cfg.tool_config.function_calling_config.mode == types.FunctionCallingConfigMode.NONE


def test_run_copilot_turn_retries_503_once_and_does_not_retry_429() -> None:
    ctx = _sample_ctx()
    settings = Settings(gemini_api_key="test-only-key")

    fake_503 = _FakeClient([_FakeAPIError(503), _text_response("Recovered cleanly.")])
    res = asyncio.run(
        run_copilot_turn(
            ctx=ctx, question="Hello", raw_history=[], settings=settings, client_override=fake_503
        )
    )
    assert res.text == "Recovered cleanly."
    assert len(fake_503.models.calls) == 2

    fake_429 = _FakeClient([_FakeAPIError(429)])
    with pytest.raises(CopilotServiceError) as exc_info:
        asyncio.run(
            run_copilot_turn(
                ctx=ctx, question="Hello", raw_history=[], settings=settings, client_override=fake_429
            )
        )
    assert exc_info.value.status_code == 429
    assert len(fake_429.models.calls) == 1
