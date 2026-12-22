"""Forecasting specialist LangGraph node (supports dependent top-N group injection)."""

from __future__ import annotations

from typing import Any

from langgraph.runtime import Runtime

from app.agents._specialist_runner import execute_specialist_task
from app.graph.runtime_context import GraphRuntimeContext
from app.graph.state import DataMindGraphState


def extract_top_groups_from_results(agent_results: list[dict[str, Any]], limit: int = 5) -> tuple[str | None, list[str]]:
    """Pull verified top-ranked groups from Business Analytics compare_groups outputs."""
    for rec in agent_results:
        if rec.get("agent") != "business_analytics":
            continue
        for finding in rec.get("findings") or []:
            if finding.get("tool") == "compare_groups":
                payload = finding.get("payload") or {}
                grp_col = payload.get("group_by")
                rows = payload.get("results") or []
                labels = [str(r["group"]) for r in rows[:limit] if r.get("group") is not None]
                if grp_col and labels:
                    return str(grp_col), labels
    return None, []


async def forecasting_node(
    state: DataMindGraphState,
    runtime: Runtime[GraphRuntimeContext],
) -> dict[str, Any]:
    task = state.get("current_task") or {}
    override: dict[str, Any] | None = None
    if task.get("phase") == "dependent" and task.get("depends_on_top_groups_from") == "business_analytics":
        grp_col, labels = extract_top_groups_from_results(state.get("agent_results") or [], limit=5)
        if grp_col and labels:
            override = {"group_by": grp_col, "selected_groups": labels}

    out = await execute_specialist_task(
        agent_name="forecasting",
        task=task,
        runtime=runtime.context,
        injected_args_override=override,
    )
    out["active_agents"] = ["forecasting"]
    return out
