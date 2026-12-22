"""Strict Pydantic execution plan schema for the Supervisor Agent."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

SpecialistAgentName = Literal[
    "dataset_intelligence",
    "business_analytics",
    "forecasting",
    "scenario_inventory",
]


class PlannedToolCall(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=1, max_length=64)
    arguments_json: str = Field(
        default="{}",
        max_length=1500,
        description="JSON object string of arguments for the approved tool.",
    )


class PlannedAgentTask(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agent: SpecialistAgentName
    objective: str = Field(..., min_length=3, max_length=240)
    required_tools: list[PlannedToolCall] = Field(default_factory=list, max_length=4)
    depends_on_top_groups_from: Literal["business_analytics"] | None = Field(
        default=None,
        description="Set to 'business_analytics' when forecasting should wait for top groups discovered by compare_groups.",
    )


class SupervisorPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    intent: str = Field(..., min_length=2, max_length=120)
    complexity: Literal["general", "simple", "multi_domain", "clarification"] = "simple"
    tasks: list[PlannedAgentTask] = Field(default_factory=list, max_length=4)
    request_visualization: bool = Field(
        default=False,
        description="Set true when the user asks to plot/chart/visualize data or a chart clearly helps.",
    )
    needs_clarification: bool = False
    clarification_question: str | None = Field(default=None, max_length=300)


def normalized_tool_dict(tool_call: PlannedToolCall, json_loader: Any) -> tuple[str, dict[str, Any]]:
    try:
        parsed = json_loader(tool_call.arguments_json or "{}")
        args = parsed if isinstance(parsed, dict) else {}
    except Exception:
        args = {}
    return tool_call.name.strip(), args
