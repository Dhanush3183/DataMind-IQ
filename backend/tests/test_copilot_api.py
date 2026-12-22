"""FastAPI integration tests for Phase 5 Copilot endpoints & rate limiting."""

from __future__ import annotations

import io
import json
from types import SimpleNamespace
from unittest.mock import patch

import openpyxl
from fastapi.testclient import TestClient
from google.genai import types

from app.config import Settings
from app.main import create_app
from app.services.copilot.rate_limiter import copilot_rate_limiter


def _make_csv_bytes(rows: list[str]) -> bytes:
    return "\n".join(rows).encode("utf-8")


def _make_multi_sheet_xlsx() -> bytes:
    wb = openpyxl.Workbook()
    ws1 = wb.active
    ws1.title = "Sales"
    ws1.append(["Order_Date", "Product", "Revenue"])
    ws1.append(["2025-01-01", "Coffee", 120])
    ws1.append(["2025-01-02", "Tea", 80])
    ws2 = wb.create_sheet("Regions")
    ws2.append(["Region", "Revenue"])
    ws2.append(["North", 500])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _reset_rate_limiter() -> None:
    with copilot_rate_limiter._lock:
        copilot_rate_limiter._hits.clear()
        copilot_rate_limiter._active_requests = 0


def test_copilot_status_and_unconfigured_chat_return_honest_response() -> None:
    _reset_rate_limiter()
    app = create_app(Settings(gemini_api_key=None))
    client = TestClient(app)

    status_res = client.get("/api/v1/copilot/status")
    assert status_res.status_code == 200
    body = status_res.json()
    assert body["configured"] is False
    assert body["tool_count"] == 14
    assert "api_key" not in str(body).lower()

    csv_data = _make_csv_bytes(["Order_Date,Product,Revenue", "2025-01-01,A,100", "2025-01-02,B,200"])
    chat_res = client.post(
        "/api/v1/copilot/chat",
        files={"file": ("sales.csv", csv_data, "text/csv")},
        data={"question": "What is my total revenue?"},
    )
    assert chat_res.status_code == 200
    chat_body = chat_res.json()
    assert chat_body["status"] == "configuration_required"
    assert "GEMINI_API_KEY" in chat_body["message"]["content"]


def test_copilot_validation_errors_and_xlsx_sheet_selection() -> None:
    _reset_rate_limiter()
    app = create_app(Settings(gemini_api_key="dummy-key-for-api-test"))
    client = TestClient(app)
    csv_data = _make_csv_bytes(["Product,Revenue", "A,10", "B,20"])

    # Empty question -> 400
    r1 = client.post(
        "/api/v1/copilot/chat",
        files={"file": ("sales.csv", csv_data, "text/csv")},
        data={"question": "   "},
    )
    assert r1.status_code == 400

    # Oversized question -> 400
    r2 = client.post(
        "/api/v1/copilot/chat",
        files={"file": ("sales.csv", csv_data, "text/csv")},
        data={"question": "x" * 2050},
    )
    assert r2.status_code == 400

    # Invalid JSON history -> 400
    r3 = client.post(
        "/api/v1/copilot/chat",
        files={"file": ("sales.csv", csv_data, "text/csv")},
        data={"question": "Hi", "conversation_history": "{bad-json"},
    )
    assert r3.status_code == 400

    # Multi-sheet XLSX without sheet_name -> 400
    xlsx_data = _make_multi_sheet_xlsx()
    r4 = client.post(
        "/api/v1/copilot/chat",
        files={"file": ("multi.xlsx", xlsx_data, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        data={"question": "Total revenue?"},
    )
    assert r4.status_code == 400
    assert r4.json()["error"]["code"] == "SHEET_SELECTION_REQUIRED"


def test_copilot_end_to_end_mocked_gemini_stateless_isolation_and_rate_limit() -> None:
    _reset_rate_limiter()
    app = create_app(Settings(gemini_api_key="dummy-key-for-api-test", copilot_rate_limit_per_minute=2))
    client = TestClient(app)

    plan_json = json.dumps(
        {
            "intent": "total_revenue",
            "complexity": "simple",
            "tasks": [
                {
                    "agent": "business_analytics",
                    "objective": "Calculate total revenue",
                    "required_tools": [
                        {"name": "describe_metric", "arguments_json": json.dumps({"metric": "Revenue", "statistic": "sum"})}
                    ],
                }
            ],
            "request_visualization": False,
            "needs_clarification": False,
        }
    )

    async def _fake_gen_content(*, model, contents, config):
        if getattr(config, "response_mime_type", None) == "application/json":
            return SimpleNamespace(
                text=plan_json,
                candidates=[
                    SimpleNamespace(
                        content=types.Content(role="model", parts=[types.Part.from_text(text=plan_json)]),
                        finish_reason=types.FinishReason.STOP,
                    )
                ],
            )
        # Extract verified evidence value from synthesized team packet.
        packet_text = contents[0].parts[0].text
        start = packet_text.find("{")
        end = packet_text.rfind("}")
        packet = json.loads(packet_text[start : end + 1])
        total_val = packet["verified_evidence"][0]["verified_result"]["value"]
        return SimpleNamespace(
            candidates=[
                SimpleNamespace(
                    content=types.Content(
                        role="model",
                        parts=[types.Part.from_text(text=f"Verified total revenue is {total_val} [E1].")],
                    ),
                    finish_reason=types.FinishReason.STOP,
                )
            ]
        )

    fake_client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=_fake_gen_content)))

    csv_one = _make_csv_bytes(["Product,Revenue", "A,100", "B,250"])
    csv_two = _make_csv_bytes(["Product,Revenue", "X,400", "Y,600"])

    with (
        patch("app.agents.supervisor.agent.get_gemini_client", return_value=fake_client),
        patch("app.agents.response_agent.agent.get_gemini_client", return_value=fake_client),
    ):
        res1 = client.post(
            "/api/v1/copilot/chat",
            files={"file": ("one.csv", csv_one, "text/csv")},
            data={
                "question": "Total revenue?",
                "conversation_history": json.dumps([{"role": "user", "content": "Hello"}]),
            },
        )
        assert res1.status_code == 200
        b1 = res1.json()
        assert b1["status"] == "success"
        assert "350.0" in b1["message"]["content"]
        assert b1["used_tools"] == ["describe_metric"]
        assert b1["execution_metadata"]["gemini_calls"] == 2
        assert b1["workflow_summary"]["validation_status"] == "passed"
        assert b1["evidence"][0]["evidence_id"] == "E1"

        # Second completely different CSV confirms zero cross-request caching/state.
        res2 = client.post(
            "/api/v1/copilot/chat",
            files={"file": ("two.csv", csv_two, "text/csv")},
            data={"question": "Total revenue?"},
        )
        assert res2.status_code == 200
        b2 = res2.json()
        assert "1000.0" in b2["message"]["content"]

        # Third request in same minute triggers in-memory per-IP rate limit (429).
        res3 = client.post(
            "/api/v1/copilot/chat",
            files={"file": ("two.csv", csv_two, "text/csv")},
            data={"question": "Again?"},
        )
        assert res3.status_code == 429
        assert res3.json()["error"]["code"] == "COPILOT_RATE_LIMITED"

    # Existing Phase 1 health endpoint unaffected.
    assert client.get("/health").status_code == 200
