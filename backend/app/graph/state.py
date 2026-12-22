"""Typed stateless LangGraph state schema (zero DataFrames, zero persistence)."""

from __future__ import annotations

from typing import Annotated, Any, TypedDict

from app.graph.reducers import (
    add_int,
    merge_agent_activity,
    merge_agent_results,
    merge_append_dicts,
    merge_unique_strings,
)


class DataMindGraphState(TypedDict, total=False):
    # Request inputs (ephemeral per HTTP invocation).
    conversation_id: str
    user_question: str
    conversation_history: list[dict[str, str]]
    dataset_context: dict[str, Any]
    analysis_configuration: dict[str, Any]
    forecast_configuration: dict[str, Any]

    # Supervisor plan & routing control.
    execution_plan: dict[str, Any]
    primary_tasks: list[dict[str, Any]]
    dependent_tasks: list[dict[str, Any]]
    request_visualization: bool
    needs_clarification: bool
    clarification_question: str | None
    is_general_question: bool
    active_agents: Annotated[list[str], merge_unique_strings]

    # Fan-out specialist payload injected via Send().
    current_task: dict[str, Any]

    # Merged specialist outputs (protected by reducers for concurrent fan-out).
    agent_results: Annotated[list[dict[str, Any]], merge_agent_results]
    agent_activity: Annotated[list[dict[str, Any]], merge_agent_activity]
    evidence_registry: list[dict[str, Any]]
    visualization_specs: Annotated[list[dict[str, Any]], merge_append_dicts]
    warnings: Annotated[list[str], merge_unique_strings]
    used_tools: Annotated[list[str], merge_unique_strings]

    # Resource counters.
    tool_calls_count: Annotated[int, add_int]
    gemini_calls_count: Annotated[int, add_int]
    parallel_tasks_run: Annotated[int, add_int]
    graph_steps: Annotated[int, add_int]

    # Validation, cross-domain synthesis, and final output.
    validation_results: dict[str, Any]
    business_insights: list[dict[str, Any]]
    suggested_followups: list[str]
    final_response: dict[str, Any]
    error_message: str | None
