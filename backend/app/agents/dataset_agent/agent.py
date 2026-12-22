"""Dataset Intelligence specialist LangGraph node."""

from __future__ import annotations

from typing import Any

from langgraph.runtime import Runtime

from app.agents._specialist_runner import execute_specialist_task
from app.graph.runtime_context import GraphRuntimeContext
from app.graph.state import DataMindGraphState


async def dataset_intelligence_node(
    state: DataMindGraphState,
    runtime: Runtime[GraphRuntimeContext],
) -> dict[str, Any]:
    task = state.get("current_task") or {}
    out = await execute_specialist_task(
        agent_name="dataset_intelligence",
        task=task,
        runtime=runtime.context,
    )
    out["active_agents"] = ["dataset_intelligence"]
    return out
