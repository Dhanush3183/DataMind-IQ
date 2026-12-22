"""Supervisor / Orchestrator Agent node creating validated execution plans via Gemini."""

from __future__ import annotations

import asyncio
import json
import re
import time
from typing import Any

from google.genai import types
from langgraph.runtime import Runtime
from pydantic import ValidationError

from app.agents.permissions import is_tool_allowed_for_agent
from app.agents.supervisor.prompts import build_supervisor_system_prompt
from app.agents.supervisor.schemas import SupervisorPlan, normalized_tool_dict
from app.graph.runtime_context import GraphRuntimeContext
from app.graph.state import DataMindGraphState
from app.services.copilot.tool_registry import _clean_json_schema
from app.services.gemini.client import get_gemini_client, is_transient_provider_error

_GENERAL_CONCEPT_RE = re.compile(
    r"^\s*(what is|what does|explain the concept|define|difference between)\s+"
    r"(correlation|mae|rmse|wape|smape|iqr|mad|forecasting|time series|machine learning|"
    r"exponential smoothing|ridge|gradient boosting|reorder point|anomaly detection)\b",
    re.IGNORECASE,
)


def _sanitize_and_validate_plan(
    plan: SupervisorPlan,
    max_specialists: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    """Strip unauthorized tools/agents and enforce specialist limits."""
    primary: list[dict[str, Any]] = []
    dependent: list[dict[str, Any]] = []
    warnings: list[str] = []
    seen_agents: set[str] = set()

    for task in plan.tasks:
        if len(primary) + len(dependent) >= max_specialists:
            warnings.append(
                f"Plan capped at {max_specialists} specialist agents; omitted '{task.agent}'."
            )
            break

        valid_tools: list[dict[str, Any]] = []
        seen_tool_keys: set[str] = set()
        for tc in task.required_tools:
            t_name, t_args = normalized_tool_dict(tc, json.loads)
            if not is_tool_allowed_for_agent(task.agent, t_name):
                warnings.append(
                    f"Supervisor removed unauthorized tool '{t_name[:40]}' from {task.agent}."
                )
                continue
            dedup = f"{t_name}:{json.dumps(t_args, sort_keys=True, default=str)}"
            if dedup in seen_tool_keys:
                continue
            seen_tool_keys.add(dedup)
            valid_tools.append({"name": t_name, "arguments": t_args})

        if not valid_tools:
            continue

        # Ensure unique primary agent slots per parallel fan-out.
        if task.agent in seen_agents and not task.depends_on_top_groups_from:
            for existing in primary:
                if existing["agent"] == task.agent:
                    existing["required_tools"].extend(valid_tools)
                    break
            continue

        seen_agents.add(task.agent)
        task_dict = {
            "agent": task.agent,
            "objective": task.objective,
            "required_tools": valid_tools[:4],
            "depends_on_top_groups_from": task.depends_on_top_groups_from,
            "phase": "dependent" if task.depends_on_top_groups_from else "primary",
        }
        if task.depends_on_top_groups_from:
            dependent.append(task_dict)
        else:
            primary.append(task_dict)

    # A dependent task only makes sense if its upstream agent is in primary.
    primary_names = {t["agent"] for t in primary}
    promoted_dependent: list[dict[str, Any]] = []
    for dt_task in dependent:
        if dt_task["depends_on_top_groups_from"] not in primary_names:
            dt_task["depends_on_top_groups_from"] = None
            dt_task["phase"] = "primary"
            primary.append(dt_task)
        else:
            promoted_dependent.append(dt_task)

    return primary, promoted_dependent, warnings


def _build_deterministic_fallback_plan(
    question: str,
    dataset_context: dict[str, Any],
) -> tuple[SupervisorPlan, str]:
    """Safe capability-aware fallback ONLY used if Gemini planner JSON fails/times out."""
    q = question.lower()
    if _GENERAL_CONCEPT_RE.search(q):
        return SupervisorPlan(intent="general_concept", complexity="general", tasks=[]), "general"

    biz = dataset_context.get("detected_business_columns") or {}
    rev_col = biz.get("revenue")
    qty_col = biz.get("quantity")
    metric = rev_col or qty_col
    date_col = biz.get("date")
    dim_col = biz.get("product") or biz.get("region") or biz.get("category")
    want_chart = any(w in q for w in ("chart", "plot", "graph", "visual", "heatmap", "show "))

    tasks: list[dict[str, Any]] = []
    if any(w in q for w in ("column", "schema", "quality", "missing", "duplicate", "overview", "summarize", "summary", "explain my dataset")):
        tasks.append(
            {
                "agent": "dataset_intelligence",
                "objective": "Summarize dataset structure and data-quality diagnostics",
                "required_tools": [{"name": "get_dataset_overview", "arguments_json": "{}"}],
            }
        )
    if metric and any(w in q for w in ("total", "sum", "average", "mean", "revenue", "sales", "decline", "decrease", "top", "best", "highest", "product", "region", "category", "compare", "trend", "month", "quarter", "correlat", "outlier", "anomal")):
        analytics_tools: list[dict[str, Any]] = []
        if "correlat" in q:
            analytics_tools.append({"name": "analyze_correlation", "arguments_json": json.dumps({"include_chart": want_chart})})
        elif any(w in q for w in ("outlier", "anomal", "unusual")):
            analytics_tools.append({"name": "inspect_anomalies", "arguments_json": json.dumps({"column": metric, "include_chart": want_chart})})
        elif any(w in q for w in ("trend", "month", "over time", "last six")) and date_col:
            analytics_tools.append({"name": "analyze_time_trend", "arguments_json": json.dumps({"date_column": date_col, "metric": metric, "include_chart": want_chart})})
        elif dim_col and any(w in q for w in ("product", "region", "category", "top", "best", "highest", "compare")):
            analytics_tools.append({"name": "compare_groups", "arguments_json": json.dumps({"metric": metric, "group_by": dim_col, "limit": 5, "include_chart": want_chart})})
        elif any(w in q for w in ("decline", "decrease", "previous", "compare")) and date_col:
            analytics_tools.append({"name": "compare_periods", "arguments_json": json.dumps({"date_column": date_col, "metric": metric, "granularity": "monthly"})})
        else:
            analytics_tools.append({"name": "describe_metric", "arguments_json": json.dumps({"metric": metric, "statistic": "sum"})})
        tasks.append(
            {
                "agent": "business_analytics",
                "objective": "Run historical business performance calculations",
                "required_tools": analytics_tools,
            }
        )
    if any(w in q for w in ("forecast", "predict", "next month", "next 30", "future", "model", "accuracy", "wape")):
        fc_tools = []
        if any(w in q for w in ("compare model", "compare the", "accuracy", "which model")):
            fc_tools.append({"name": "compare_forecast_models", "arguments_json": "{}"})
        elif any(w in q for w in ("why was", "explain the model", "explain forecast", "model selected", "why model")):
            fc_tools.append({"name": "explain_forecast", "arguments_json": "{}"})
        else:
            fc_tools.append({"name": "run_forecast", "arguments_json": json.dumps({"include_chart": True})})
        tasks.append(
            {
                "agent": "forecasting",
                "objective": "Evaluate historical backtesting and future forecast",
                "required_tools": fc_tools,
            }
        )
    if any(w in q for w in ("what happens", "what-if", "what if", "scenario", "increase by", "decrease by", "inventory", "stock", "reorder", "lead time")):
        sc_tools = []
        if any(w in q for w in ("inventory", "stock", "reorder", "lead time")):
            sc_tools.append({"name": "analyze_inventory", "arguments_json": "{}"})
        else:
            sc_tools.append({"name": "simulate_business_scenario", "arguments_json": json.dumps({"adjustment_percentage": 20, "include_chart": want_chart})})
        tasks.append(
            {
                "agent": "scenario_inventory",
                "objective": "Run scenario simulation or inventory check",
                "required_tools": sc_tools,
            }
        )

    if not tasks:
        tasks.append(
            {
                "agent": "dataset_intelligence",
                "objective": "Inspect dataset overview to respond accurately",
                "required_tools": [{"name": "get_dataset_overview", "arguments_json": "{}"}],
            }
        )

    complexity = "multi_domain" if len(tasks) > 1 else "simple"
    return (
        SupervisorPlan.model_validate(
            {
                "intent": "fallback_analytical_plan",
                "complexity": complexity,
                "tasks": tasks[:3],
                "request_visualization": want_chart,
            }
        ),
        "fallback",
    )


async def supervisor_node(
    state: DataMindGraphState,
    runtime: Runtime[GraphRuntimeContext],
) -> dict[str, Any]:
    """Plan and route the request to only the minimum required specialist agents."""
    started = time.perf_counter()
    rt = runtime.context
    question = state.get("user_question", "")
    history = state.get("conversation_history", [])
    ctx_meta = state.get("dataset_context", {})
    warnings: list[str] = []
    gemini_used = 0
    plan: SupervisorPlan | None = None
    planner_mode = "gemini"

    if rt.try_consume_gemini_call():
        gemini_used = 1
        client = rt.gemini_client if rt.gemini_client is not None else get_gemini_client(rt.settings)
        hist_text = json.dumps(history[-12:], ensure_ascii=False, default=str) if history else "[]"
        meta_text = json.dumps(ctx_meta, ensure_ascii=False, default=str)
        user_payload = (
            f"<dataset_metadata>\n{meta_text}\n</dataset_metadata>\n\n"
            f"<conversation_history>\n{hist_text}\n</conversation_history>\n\n"
            f"User question:\n{question}"
        )
        # Strip Pydantic-only keywords (e.g. additionalProperties) so Gemini response_schema accepts it,
        # while still validating the returned JSON strictly with SupervisorPlan (extra="forbid").
        cleaned_plan_schema = _clean_json_schema(SupervisorPlan.model_json_schema())
        cfg = types.GenerateContentConfig(
            system_instruction=build_supervisor_system_prompt(),
            temperature=0.0,
            max_output_tokens=1024,
            response_mime_type="application/json",
            response_schema=cleaned_plan_schema,
            thinking_config=types.ThinkingConfig(thinking_level="LOW"),
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )

        last_exc: Exception | None = None
        for attempt in range(2):
            try:
                resp = await asyncio.wait_for(
                    client.aio.models.generate_content(
                        model=rt.settings.gemini_model,
                        contents=[types.Content(role="user", parts=[types.Part.from_text(text=user_payload)])],
                        config=cfg,
                    ),
                    timeout=float(rt.settings.gemini_request_timeout_seconds),
                )
                raw_text = (getattr(resp, "text", None) or "").strip()
                if not raw_text:
                    raise ValueError("Empty planner response.")
                plan = SupervisorPlan.model_validate_json(raw_text)
                break
            except (ValidationError, ValueError, Exception) as exc:
                last_exc = exc
                if attempt == 0 and is_transient_provider_error(exc):
                    await asyncio.sleep(0.4)
                    continue
                break

        if plan is None:
            warnings.append(
                f"Supervisor used deterministic fallback routing ({type(last_exc).__name__ if last_exc else 'planner_unavailable'})."
            )
            plan, planner_mode = _build_deterministic_fallback_plan(question, ctx_meta)
    else:
        warnings.append("Gemini call budget exhausted before planning; using safe deterministic routing.")
        plan, planner_mode = _build_deterministic_fallback_plan(question, ctx_meta)

    primary_tasks, dependent_tasks, plan_warnings = _sanitize_and_validate_plan(
        plan, max_specialists=rt.settings.langgraph_max_specialist_agents
    )
    warnings.extend(plan_warnings)

    is_general = plan.complexity == "general" and not plan.needs_clarification and not primary_tasks
    elapsed = max(1, int((time.perf_counter() - started) * 1000))

    if plan.needs_clarification and plan.clarification_question:
        summary = "Requested clarification before executing analytical tools."
    elif is_general:
        summary = "Routed general concept question directly without dataset tool calls."
    else:
        names = [t["agent"] for t in primary_tasks + dependent_tasks]
        summary = f"Planned {len(names)} specialist task(s): {', '.join(names)}."

    return {
        "execution_plan": {
            "intent": plan.intent,
            "complexity": plan.complexity,
            "planner_mode": planner_mode,
            "primary_count": len(primary_tasks),
            "dependent_count": len(dependent_tasks),
            "request_visualization": plan.request_visualization,
            "needs_clarification": plan.needs_clarification,
            "clarification_question": plan.clarification_question,
        },
        "primary_tasks": primary_tasks,
        "dependent_tasks": dependent_tasks,
        "request_visualization": plan.request_visualization,
        "needs_clarification": bool(plan.needs_clarification and plan.clarification_question),
        "clarification_question": plan.clarification_question,
        "is_general_question": is_general,
        "active_agents": ["supervisor"],
        "agent_activity": [
            {
                "agent": "supervisor",
                "display_name": "Supervisor Agent",
                "phase": "primary",
                "status": "completed",
                "summary": summary,
                "tool_calls_count": 0,
                "duration_ms": elapsed,
            }
        ],
        "warnings": warnings,
        "gemini_calls_count": gemini_used,
        "graph_steps": 1,
    }
