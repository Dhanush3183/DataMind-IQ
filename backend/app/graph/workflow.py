"""Stateless compiled LangGraph StateGraph singleton (zero checkpointer, zero store).

Logical flow:
  START -> request_validator -> context_builder -> supervisor
        -> (clarification -> response_composer -> final_response_validator -> END)
        -> (general_assistant -> final_response_validator -> END)
        -> (Send fan-out to dataset_intelligence / business_analytics / forecasting / scenario_inventory)
           -> merge_results
           -> [dependent_executor (sequential top-N -> forecast)]
           -> visualization_agent
           -> validation_agent
           -> business_insights
           -> response_composer
           -> final_response_validator
           -> END
"""

from __future__ import annotations

import asyncio
import threading
from typing import Any

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from app.agents._specialist_runner import execute_specialist_task
from app.agents.analytics_agent.agent import business_analytics_node
from app.agents.business_insight_agent.agent import business_insights_node
from app.agents.dataset_agent.agent import dataset_intelligence_node
from app.agents.forecasting_agent.agent import extract_top_groups_from_results, forecasting_node
from app.agents.response_agent.agent import general_assistant_node, response_composer_node
from app.agents.scenario_agent.agent import scenario_inventory_node
from app.agents.supervisor.agent import supervisor_node
from app.agents.validation_agent.agent import validation_node
from app.agents.visualization_agent.agent import visualization_node
from app.config import Settings
from app.graph.routing import route_after_merge_results, route_after_supervisor
from app.graph.runtime_context import GraphRuntimeContext
from app.graph.state import DataMindGraphState
from app.schemas.copilot import (
    AgentActivityItem,
    BusinessRecommendation,
    ChatHistoryMessage,
    CopilotChatResponse,
    CopilotEvidenceItem,
    CopilotMessagePayload,
    CopilotResponseMetadata,
    CopilotVisualization,
    ExecutionMetadata,
    WorkflowSummary,
)
from app.services.copilot.context_builder import CopilotDatasetContext
from app.services.copilot.response_validator import (
    validate_assistant_text,
    validate_followups,
    validate_visualization,
)
from app.services.gemini.conversation_manager import sanitize_history


async def _request_validator_node(
    state: DataMindGraphState,
    runtime: Runtime[GraphRuntimeContext],
) -> dict[str, Any]:
    rt = runtime.context
    raw_msgs = [
        ChatHistoryMessage(role=m["role"], content=m["content"])  # type: ignore[arg-type]
        for m in (state.get("conversation_history") or [])
        if m.get("role") in {"user", "assistant"} and str(m.get("content") or "").strip()
    ]
    bounded = sanitize_history(raw_msgs, max_turns=rt.settings.copilot_max_history_turns)
    return {
        "conversation_history": [{"role": m.role, "content": m.content} for m in bounded],
        "graph_steps": 1,
    }


async def _context_builder_node(
    _state: DataMindGraphState,
    runtime: Runtime[GraphRuntimeContext],
) -> dict[str, Any]:
    compact = runtime.context.copilot_ctx.to_compact_prompt_context()
    return {
        "dataset_context": compact,
        "graph_steps": 1,
    }


def _assign_evidence_ids(agent_results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Assign unique backend-generated E1, E2, ... evidence IDs deterministically."""
    registry: list[dict[str, Any]] = []
    counter = 1
    for rec in agent_results:
        for ev in rec.get("evidence_items") or []:
            item = dict(ev)
            item["evidence_id"] = f"E{counter}"
            counter += 1
            registry.append(item)
    return registry


async def _merge_results_node(
    state: DataMindGraphState,
    runtime: Runtime[GraphRuntimeContext],
) -> dict[str, Any]:
    _ = runtime
    primary_count = len(state.get("primary_tasks") or [])
    registry = _assign_evidence_ids(state.get("agent_results") or [])
    return {
        "evidence_registry": registry,
        "parallel_tasks_run": primary_count if primary_count > 1 else 0,
        "graph_steps": 1,
    }


async def _dependent_executor_node(
    state: DataMindGraphState,
    runtime: Runtime[GraphRuntimeContext],
) -> dict[str, Any]:
    """Run dependent specialist tasks sequentially using verified primary results."""
    dep_tasks = state.get("dependent_tasks") or []
    prior_results = state.get("agent_results") or []
    grp_col, top_labels = extract_top_groups_from_results(prior_results, limit=5)

    merged_updates: dict[str, Any] = {
        "agent_results": [],
        "agent_activity": [],
        "visualization_specs": [],
        "used_tools": [],
        "warnings": [],
        "active_agents": [],
        "tool_calls_count": 0,
        "graph_steps": 1,
    }
    for task in dep_tasks:
        agent_name = str(task.get("agent") or "")
        override = (
            {"group_by": grp_col, "selected_groups": top_labels}
            if (agent_name == "forecasting" and grp_col and top_labels)
            else None
        )
        out = await execute_specialist_task(
            agent_name=agent_name,
            task=task,
            runtime=runtime.context,
            injected_args_override=override,
        )
        merged_updates["agent_results"].extend(out.get("agent_results") or [])
        merged_updates["agent_activity"].extend(out.get("agent_activity") or [])
        merged_updates["visualization_specs"].extend(out.get("visualization_specs") or [])
        merged_updates["used_tools"].extend(out.get("used_tools") or [])
        merged_updates["warnings"].extend(out.get("warnings") or [])
        merged_updates["active_agents"].append(agent_name)
        merged_updates["tool_calls_count"] += int(out.get("tool_calls_count") or 0)

    # Re-number combined evidence registry cleanly across primary + dependent findings.
    all_results = list(prior_results) + list(merged_updates["agent_results"])
    merged_updates["evidence_registry"] = _assign_evidence_ids(all_results)
    return merged_updates


async def _final_response_validator_node(
    state: DataMindGraphState,
    runtime: Runtime[GraphRuntimeContext],
) -> dict[str, Any]:
    """Final safety scrubber ensuring clean schema and zero leaked secrets/raw state."""
    rt = runtime.context
    final = dict(state.get("final_response") or {})
    cleaned_text = validate_assistant_text(
        str(final.get("content") or ""),
        configured_api_key=rt.settings.gemini_api_key,
    )
    cleaned_followups = validate_followups(
        list(state.get("suggested_followups") or []),
        configured_api_key=rt.settings.gemini_api_key,
    )
    return {
        "final_response": {
            "status": final.get("status") or "success",
            "content": cleaned_text,
        },
        "suggested_followups": cleaned_followups,
        "graph_steps": 1,
    }


_graph_lock = threading.Lock()
_compiled_graph: Any | None = None


def build_datamind_graph() -> Any:
    """Compile the stateless LangGraph StateGraph (NO checkpointer, NO store)."""
    builder = StateGraph(DataMindGraphState, context_schema=GraphRuntimeContext)

    builder.add_node("request_validator", _request_validator_node)
    builder.add_node("context_builder", _context_builder_node)
    builder.add_node("supervisor", supervisor_node)
    builder.add_node("general_assistant", general_assistant_node)

    builder.add_node("dataset_intelligence", dataset_intelligence_node)
    builder.add_node("business_analytics", business_analytics_node)
    builder.add_node("forecasting", forecasting_node)
    builder.add_node("scenario_inventory", scenario_inventory_node)

    builder.add_node("merge_results", _merge_results_node)
    builder.add_node("dependent_executor", _dependent_executor_node)
    builder.add_node("visualization_agent", visualization_node)
    builder.add_node("validation_agent", validation_node)
    builder.add_node("business_insights", business_insights_node)
    builder.add_node("response_composer", response_composer_node)
    builder.add_node("final_response_validator", _final_response_validator_node)

    builder.add_edge(START, "request_validator")
    builder.add_edge("request_validator", "context_builder")
    builder.add_edge("context_builder", "supervisor")

    builder.add_conditional_edges(
        "supervisor",
        route_after_supervisor,
        [
            "general_assistant",
            "response_composer",
            "dataset_intelligence",
            "business_analytics",
            "forecasting",
            "scenario_inventory",
        ],
    )

    builder.add_edge("general_assistant", "final_response_validator")

    for specialist in (
        "dataset_intelligence",
        "business_analytics",
        "forecasting",
        "scenario_inventory",
    ):
        builder.add_edge(specialist, "merge_results")

    builder.add_conditional_edges(
        "merge_results",
        route_after_merge_results,
        ["dependent_executor", "visualization_agent"],
    )
    builder.add_edge("dependent_executor", "visualization_agent")
    builder.add_edge("visualization_agent", "validation_agent")
    builder.add_edge("validation_agent", "business_insights")
    builder.add_edge("business_insights", "response_composer")
    builder.add_edge("response_composer", "final_response_validator")
    builder.add_edge("final_response_validator", END)

    # STRICTLY stateless compilation: checkpointer=None, store=None.
    return builder.compile(checkpointer=None, store=None)


def get_compiled_graph() -> Any:
    """Return the shared immutable compiled LangGraph structure (thread-safe singleton)."""
    global _compiled_graph
    with _graph_lock:
        if _compiled_graph is None:
            _compiled_graph = build_datamind_graph()
        return _compiled_graph


async def run_multi_agent_copilot(
    *,
    copilot_ctx: CopilotDatasetContext,
    question: str,
    conversation_history: list[ChatHistoryMessage],
    conversation_id: str,
    settings: Settings,
    rate_limit_remaining: int | None = None,
    gemini_client_override: Any | None = None,
) -> CopilotChatResponse:
    """Execute one completely fresh, stateless LangGraph invocation and map to API schema."""
    graph = get_compiled_graph()
    runtime_ctx = GraphRuntimeContext(
        copilot_ctx=copilot_ctx,
        settings=settings,
        gemini_client=gemini_client_override,
    )

    initial_state: DataMindGraphState = {
        "conversation_id": conversation_id,
        "user_question": question,
        "conversation_history": [
            {"role": m.role, "content": m.content} for m in conversation_history
        ],
        "analysis_configuration": copilot_ctx.analysis_config.model_dump(),
        "forecast_configuration": copilot_ctx.forecast_config.model_dump(),
        "active_agents": [],
        "agent_results": [],
        "agent_activity": [],
        "evidence_registry": [],
        "visualization_specs": [],
        "warnings": [],
        "used_tools": [],
        "tool_calls_count": 0,
        "gemini_calls_count": 0,
        "parallel_tasks_run": 0,
        "graph_steps": 0,
    }

    recursion_limit = max(12, settings.langgraph_max_graph_steps * 2)
    final_state: dict[str, Any] = await asyncio.wait_for(
        graph.ainvoke(
            initial_state,
            config={"recursion_limit": recursion_limit},
            context=runtime_ctx,
        ),
        timeout=float(settings.langgraph_request_timeout_seconds),
    )

    # Convert internal evidence dicts to public CopilotEvidenceItem (stripping raw verified_result).
    public_evidence: list[CopilotEvidenceItem] = []
    for ev in final_state.get("evidence_registry") or []:
        public_evidence.append(
            CopilotEvidenceItem(
                evidence_id=ev.get("evidence_id"),
                source_agent=ev.get("source_agent"),
                tool=str(ev.get("tool") or ""),
                title=str(ev.get("title") or ev.get("tool") or ""),
                metric=ev.get("metric"),
                group_by=ev.get("group_by"),
                date_column=ev.get("date_column"),
                method=ev.get("method"),
                result_summary=str(ev.get("result_summary") or ""),
                values=ev.get("values") or {},
                limitations=ev.get("limitations") or [],
            )
        )

    activity_items: list[AgentActivityItem] = []
    for act in final_state.get("agent_activity") or []:
        try:
            activity_items.append(
                AgentActivityItem(
                    agent=act["agent"],
                    display_name=act.get("display_name") or act["agent"],
                    status=act.get("status") or "completed",
                    summary=act.get("summary") or "",
                    tool_calls_count=int(act.get("tool_calls_count") or 0),
                    duration_ms=act.get("duration_ms"),
                )
            )
        except Exception:
            continue

    recs: list[BusinessRecommendation] = []
    for r in final_state.get("business_insights") or []:
        try:
            recs.append(BusinessRecommendation.model_validate(r))
        except Exception:
            continue

    visualizations: list[CopilotVisualization] = []
    for v in final_state.get("visualization_specs") or []:
        try:
            validated_v = validate_visualization(CopilotVisualization.model_validate(v))
            if validated_v is not None:
                visualizations.append(validated_v)
        except Exception:
            continue

    plan = final_state.get("execution_plan") or {}
    val = final_state.get("validation_results") or {}
    workflow_summary = WorkflowSummary(
        intent=str(plan.get("intent") or "analysis"),
        complexity=plan.get("complexity") if plan.get("complexity") in {"general", "simple", "multi_domain", "clarification"} else "simple",
        needs_clarification=bool(plan.get("needs_clarification")),
        clarification_question=plan.get("clarification_question"),
        validation_status=val.get("status") if val.get("status") in {"passed", "passed_with_warnings", "partial", "failed"} else "passed",
        discrepancies=list(val.get("discrepancies") or []),
        rejected_findings_count=int(val.get("rejected_findings_count") or 0),
    )

    agent_results_summary = [
        {
            "agent": r.get("agent"),
            "status": r.get("status"),
            "summary": r.get("task_summary"),
            "duration_ms": r.get("duration_ms"),
        }
        for r in (final_state.get("agent_results") or [])
    ]

    duration_ms = runtime_ctx.elapsed_ms()
    used_tools = list(final_state.get("used_tools") or [])
    tool_calls = int(final_state.get("tool_calls_count") or 0)
    gemini_calls = int(final_state.get("gemini_calls_count") or 0)
    graph_steps = int(final_state.get("graph_steps") or 0)
    parallel_tasks = int(final_state.get("parallel_tasks_run") or 0)
    active_agents = list(final_state.get("active_agents") or [])

    final_resp = final_state.get("final_response") or {}
    status_val = final_resp.get("status") if final_resp.get("status") in {"success", "unavailable", "blocked"} else "success"

    return CopilotChatResponse(
        status=status_val,  # type: ignore[arg-type]
        conversation_id=conversation_id,
        message=CopilotMessagePayload(content=str(final_resp.get("content") or "")),
        agent_activity=activity_items,
        workflow_summary=workflow_summary,
        agent_results_summary=agent_results_summary,
        evidence=public_evidence,
        recommendations=recs,
        used_tools=used_tools,
        visualization=visualizations[0] if visualizations else None,
        visualizations=visualizations,
        suggested_followups=list(final_state.get("suggested_followups") or []),
        warnings=list(final_state.get("warnings") or []),
        metadata=CopilotResponseMetadata(
            model=settings.gemini_model,
            api_interface="generate_content",
            tool_rounds=1 if tool_calls > 0 else 0,
            tool_calls_executed=tool_calls,
            duration_ms=duration_ms,
            rate_limit_remaining=rate_limit_remaining,
        ),
        execution_metadata=ExecutionMetadata(
            agents_used=active_agents,
            tool_calls=tool_calls,
            gemini_calls=gemini_calls,
            graph_steps=graph_steps,
            parallel_tasks_run=parallel_tasks,
            duration_ms=duration_ms,
        ),
    )
