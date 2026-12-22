"""Conditional routing and dynamic Send() fan-out rules for DataMind LangGraph."""

from __future__ import annotations

from typing import Union

from langgraph.types import Send

from app.agents.permissions import SPECIALIST_EXECUTION_AGENTS
from app.graph.state import DataMindGraphState


def route_after_supervisor(state: DataMindGraphState) -> Union[str, list[Send]]:
    """Route to clarification, general concept path, or dynamic parallel fan-out."""
    if state.get("needs_clarification"):
        return "response_composer"

    primary_tasks = state.get("primary_tasks") or []
    if state.get("is_general_question") or not primary_tasks:
        return "general_assistant"

    sends: list[Send] = []
    for task in primary_tasks:
        agent_name = str(task.get("agent") or "")
        if agent_name not in SPECIALIST_EXECUTION_AGENTS:
            continue
        # Send minimal task payload so reducer-backed fields (agent_activity, graph_steps, etc.)
        # are never duplicated across parallel branches.
        sends.append(Send(agent_name, {"current_task": task}))

    return sends if sends else "general_assistant"


def route_after_merge_results(state: DataMindGraphState) -> str:
    """Route sequentially to dependent tasks when planned, else to Visualization Agent."""
    dep_tasks = state.get("dependent_tasks") or []
    already_ran = any(r.get("phase") == "dependent" for r in (state.get("agent_results") or []))
    if dep_tasks and not already_ran:
        return "dependent_executor"
    return "visualization_agent"
