"""Phase 6 LangGraph multi-agent orchestration, permission, validation, and stateless tests."""

from __future__ import annotations

import asyncio
import json
import os
from types import SimpleNamespace

import pandas as pd
from google.genai import types

from app.agents.permissions import is_tool_allowed_for_agent
from app.agents.supervisor.agent import _sanitize_and_validate_plan
from app.agents.supervisor.schemas import SupervisorPlan
from app.agents.validation_agent.agent import detect_numerical_discrepancies
from app.config import Settings
from app.graph.reducers import merge_agent_activity, merge_agent_results, merge_unique_strings
from app.graph.workflow import build_datamind_graph, run_multi_agent_copilot
from app.schemas.analysis import AnalysisConfigRequest
from app.schemas.forecast import ForecastConfigRequest
from app.services.copilot.context_builder import build_copilot_context
from app.services.dataset_types import ColumnHeaderMeta, LoadedDataset


def _make_ctx(df: pd.DataFrame, filename: str = "multi_agent.csv"):
    loaded = LoadedDataset(
        filename=filename,
        file_type="csv",
        file_size_bytes=1024,
        dataframe=df,
        headers=[ColumnHeaderMeta(index=i, display_name=c, original_name=c) for i, c in enumerate(df.columns)],
    )
    return build_copilot_context(loaded, {}, AnalysisConfigRequest(), ForecastConfigRequest())


def _sample_sales_df() -> pd.DataFrame:
    dates = pd.date_range("2025-01-01", periods=50, freq="D")
    rows = []
    for i, d in enumerate(dates):
        prod = ("Burger", "Pizza", "Pasta")[i % 3]
        qty = 20 + (i % 5) * 3 + (10 if prod == "Burger" else 0)
        price = 12.0 if prod == "Burger" else (16.0 if prod == "Pizza" else 14.0)
        # Drop revenue sharply near the end so recommendation checks trigger cleanly.
        rev = round(qty * price * (0.5 if d.month == 2 else 1.0), 2)
        rows.append(
            {
                "Order_Date": d.strftime("%Y-%m-%d"),
                "Product": prod,
                "Region": "West" if i % 2 == 0 else "East",
                "Quantity": qty,
                "Unit_Price": price,
                "Revenue": rev,
            }
        )
    return pd.DataFrame(rows)


class _ScriptedGeminiClient:
    def __init__(self, plan_dict: dict, synthesis_text: str = "Unified verified answer [E1]."):
        self.plan_json = json.dumps(plan_dict)
        self.synthesis_text = synthesis_text
        self.calls = 0
        self.aio = SimpleNamespace(models=SimpleNamespace(generate_content=self._gen))

    async def _gen(self, *, model, contents, config):
        self.calls += 1
        if getattr(config, "response_mime_type", None) == "application/json":
            return SimpleNamespace(
                text=self.plan_json,
                candidates=[
                    SimpleNamespace(
                        content=types.Content(role="model", parts=[types.Part.from_text(text=self.plan_json)]),
                        finish_reason=types.FinishReason.STOP,
                    )
                ],
            )
        return SimpleNamespace(
            candidates=[
                SimpleNamespace(
                    content=types.Content(role="model", parts=[types.Part.from_text(text=self.synthesis_text)]),
                    finish_reason=types.FinishReason.STOP,
                )
            ]
        )


def test_graph_compiles_without_checkpointer_or_store_and_tracing_disabled() -> None:
    graph = build_datamind_graph()
    assert graph.checkpointer is None
    assert graph.store is None
    assert os.environ.get("LANGSMITH_TRACING", "false").lower() == "false"
    assert os.environ.get("LANGCHAIN_TRACING_V2", "false").lower() == "false"


def test_reducers_prevent_duplicates_and_preserve_parallel_updates() -> None:
    assert merge_unique_strings(["a", "b"], ["b", "c"]) == ["a", "b", "c"]
    r1 = [{"agent": "business_analytics", "objective": "Compare", "phase": "primary"}]
    r2 = [{"agent": "forecasting", "objective": "Predict", "phase": "primary"}]
    assert len(merge_agent_results(r1, r2)) == 2
    assert len(merge_agent_results(r1, r1)) == 1
    a1 = [{"agent": "supervisor", "phase": "primary", "status": "completed"}]
    assert len(merge_agent_activity(a1, a1)) == 1


def test_supervisor_permissions_strip_unauthorized_tools_and_cap_specialists() -> None:
    assert is_tool_allowed_for_agent("dataset_intelligence", "get_dataset_overview")
    assert not is_tool_allowed_for_agent("dataset_intelligence", "run_forecast")
    assert not is_tool_allowed_for_agent("business_analytics", "simulate_business_scenario")
    assert not is_tool_allowed_for_agent("supervisor", "describe_metric")
    assert not is_tool_allowed_for_agent("validation", "run_sql")

    bad_plan = SupervisorPlan.model_validate(
        {
            "intent": "mixed",
            "complexity": "multi_domain",
            "tasks": [
                {
                    "agent": "dataset_intelligence",
                    "objective": "Try unauthorized tool",
                    "required_tools": [
                        {"name": "run_forecast", "arguments_json": "{}"},
                        {"name": "get_dataset_overview", "arguments_json": "{}"},
                    ],
                },
                {
                    "agent": "business_analytics",
                    "objective": "Sum rev",
                    "required_tools": [{"name": "describe_metric", "arguments_json": '{"metric":"Revenue","statistic":"sum"}'}],
                },
                {
                    "agent": "forecasting",
                    "objective": "Forecast",
                    "required_tools": [{"name": "run_forecast", "arguments_json": "{}"}],
                },
                {
                    "agent": "scenario_inventory",
                    "objective": "Simulate",
                    "required_tools": [{"name": "simulate_business_scenario", "arguments_json": '{"adjustment_percentage":20}'}],
                },
            ],
        }
    )
    primary, _dep, warnings = _sanitize_and_validate_plan(bad_plan, max_specialists=3)
    assert len(primary) == 3
    assert any("unauthorized" in w.lower() for w in warnings)
    assert any("capped at 3" in w.lower() for w in warnings)


def test_parallel_fanout_and_multi_domain_collaboration_without_duplicate_activity() -> None:
    ctx = _make_ctx(_sample_sales_df())
    plan = {
        "intent": "decline_and_forecast",
        "complexity": "multi_domain",
        "request_visualization": True,
        "tasks": [
            {
                "agent": "business_analytics",
                "objective": "Check period decline and product contribution",
                "required_tools": [
                    {"name": "compare_periods", "arguments_json": '{"date_column":"Order_Date","metric":"Revenue","granularity":"monthly"}'},
                    {"name": "compare_groups", "arguments_json": '{"metric":"Revenue","group_by":"Product","limit":3,"include_chart":true}'},
                ],
            },
            {
                "agent": "forecasting",
                "objective": "Forecast next 7 days",
                "required_tools": [
                    {"name": "run_forecast", "arguments_json": '{"date_column":"Order_Date","target_column":"Quantity","frequency":"daily","horizon":7,"include_chart":true}'}
                ],
            },
        ],
    }
    fake = _ScriptedGeminiClient(plan, "Revenue declined [E1] with Burger leading [E2], and demand forecast is ready [E3].")
    resp = asyncio.run(
        run_multi_agent_copilot(
            copilot_ctx=ctx,
            question="Why did revenue decline and what should I expect next week?",
            conversation_history=[],
            conversation_id="cid-1",
            settings=Settings(gemini_api_key="test-key"),
            gemini_client_override=fake,
        )
    )
    assert resp.status == "success"
    assert resp.execution_metadata is not None
    assert resp.execution_metadata.parallel_tasks_run == 2
    assert resp.execution_metadata.gemini_calls == 2
    # Ensure Supervisor activity emitted ONCE (not duplicated per parallel Send!).
    sup_entries = [a for a in resp.agent_activity if a.agent == "supervisor"]
    assert len(sup_entries) == 1
    assert set(resp.used_tools) == {"compare_periods", "compare_groups", "run_forecast"}
    assert len(resp.evidence) == 3
    assert [e.evidence_id for e in resp.evidence] == ["E1", "E2", "E3"]
    assert len(resp.visualizations) == 2
    assert len({v.title for v in resp.visualizations}) == 2
    assert resp.workflow_summary is not None
    assert resp.workflow_summary.validation_status == "passed"
    assert len(resp.recommendations) >= 1


def test_sequential_dependency_top_products_then_forecast() -> None:
    ctx = _make_ctx(_sample_sales_df())
    plan = {
        "intent": "top_products_forecast",
        "complexity": "multi_domain",
        "tasks": [
            {
                "agent": "business_analytics",
                "objective": "Find top 2 products by quantity",
                "required_tools": [
                    {"name": "compare_groups", "arguments_json": '{"metric":"Quantity","group_by":"Product","limit":2}'}
                ],
            },
            {
                "agent": "forecasting",
                "objective": "Forecast top 2 products",
                "depends_on_top_groups_from": "business_analytics",
                "required_tools": [
                    {"name": "run_forecast", "arguments_json": '{"date_column":"Order_Date","target_column":"Quantity","frequency":"daily","horizon":7}'}
                ],
            },
        ],
    }
    fake = _ScriptedGeminiClient(plan, "Top 2 products forecasted [E1] [E2].")
    resp = asyncio.run(
        run_multi_agent_copilot(
            copilot_ctx=ctx,
            question="Compare product performance and predict demand for the top two products.",
            conversation_history=[],
            conversation_id="cid-seq",
            settings=Settings(gemini_api_key="test-key"),
            gemini_client_override=fake,
        )
    )
    assert resp.status == "success"
    assert "business_analytics" in resp.execution_metadata.agents_used
    assert "forecasting" in resp.execution_metadata.agents_used
    assert len(resp.evidence) == 2


def test_partial_failure_preserves_successful_agent_and_conflict_detector_flags_mismatch() -> None:
    ctx = _make_ctx(_sample_sales_df())
    plan = {
        "intent": "rev_and_inventory",
        "complexity": "multi_domain",
        "tasks": [
            {
                "agent": "business_analytics",
                "objective": "Compute total revenue",
                "required_tools": [
                    {"name": "describe_metric", "arguments_json": '{"metric":"Revenue","statistic":"sum"}'}
                ],
            },
            {
                "agent": "scenario_inventory",
                "objective": "Check inventory without stock column",
                "required_tools": [{"name": "analyze_inventory", "arguments_json": "{}"}],
            },
        ],
    }
    fake = _ScriptedGeminiClient(plan, "Revenue calculated [E1]; inventory unavailable.")
    resp = asyncio.run(
        run_multi_agent_copilot(
            copilot_ctx=ctx,
            question="Total revenue and which items have low stock?",
            conversation_history=[],
            conversation_id="cid-part",
            settings=Settings(gemini_api_key="test-key"),
            gemini_client_override=fake,
        )
    )
    assert resp.workflow_summary.validation_status == "partial"
    assert len(resp.evidence) == 1
    assert resp.evidence[0].tool == "describe_metric"

    # Direct conflict test for Validation Agent discrepancy detector.
    fake_evidence = [
        {"evidence_id": "E1", "tool": "describe_metric", "verified_result": {"ok": True, "metric": "Revenue", "statistic": "sum", "value": 1000.0}},
        {"evidence_id": "E2", "tool": "describe_metric", "verified_result": {"ok": True, "metric": "Revenue", "statistic": "sum", "value": 1450.0}},
    ]
    conflicts = detect_numerical_discrepancies(fake_evidence)
    assert len(conflicts) == 1
    assert "differs" in conflicts[0]


def test_general_question_and_clarification_skip_dataset_specialists() -> None:
    ctx = _make_ctx(_sample_sales_df())

    general_client = _ScriptedGeminiClient(
        {"intent": "general_concept", "complexity": "general", "tasks": []},
        "WAPE measures weighted absolute percentage error.",
    )
    gen_resp = asyncio.run(
        run_multi_agent_copilot(
            copilot_ctx=ctx,
            question="What is WAPE?",
            conversation_history=[],
            conversation_id="cid-gen",
            settings=Settings(gemini_api_key="test-key"),
            gemini_client_override=general_client,
        )
    )
    assert gen_resp.used_tools == []
    assert "general_assistant" in gen_resp.execution_metadata.agents_used
    assert gen_resp.execution_metadata.tool_calls == 0

    clarify_client = _ScriptedGeminiClient(
        {
            "intent": "ambiguous_compare",
            "complexity": "clarification",
            "needs_clarification": True,
            "clarification_question": "Should I compare Revenue or Quantity?",
            "tasks": [],
        }
    )
    clr_resp = asyncio.run(
        run_multi_agent_copilot(
            copilot_ctx=ctx,
            question="Compare them.",
            conversation_history=[],
            conversation_id="cid-clr",
            settings=Settings(gemini_api_key="test-key"),
            gemini_client_override=clarify_client,
        )
    )
    assert clr_resp.message.content == "Should I compare Revenue or Quantity?"
    assert clr_resp.execution_metadata.gemini_calls == 1
    assert clr_resp.execution_metadata.tool_calls == 0
