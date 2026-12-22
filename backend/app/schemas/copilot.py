"""Pydantic request and response schemas for Phase 5 DataMind AI Copilot."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.utils.serialization import JsonScalar

CopilotMessageRole = Literal["user", "assistant"]
CopilotChartType = Literal["bar", "line", "scatter", "donut", "heatmap", "area"]
CopilotStatus = Literal[
    "success",
    "unavailable",
    "rate_limited",
    "configuration_required",
    "blocked",
]
AgentName = Literal[
    "supervisor",
    "dataset_intelligence",
    "business_analytics",
    "forecasting",
    "scenario_inventory",
    "visualization",
    "business_insights",
    "validation",
    "response_composer",
    "general_assistant",
]
AgentActivityStatus = Literal["waiting", "working", "completed", "failed", "skipped"]
ValidationStatus = Literal["passed", "passed_with_warnings", "partial", "failed"]
RecommendationImportance = Literal["high", "medium", "low"]


class ChatHistoryMessage(BaseModel):
    """Single bounded client-supplied conversation message (stateless, in-memory)."""

    model_config = ConfigDict(extra="forbid")

    role: CopilotMessageRole
    content: str = Field(..., min_length=1, max_length=6000)


class CopilotMessagePayload(BaseModel):
    """Assistant message returned to the frontend."""

    role: Literal["assistant"] = "assistant"
    content: str


class CopilotEvidenceItem(BaseModel):
    """Compact, verified analytical evidence emitted by a dispatched Python tool."""

    evidence_id: str | None = None
    source_agent: str | None = None
    tool: str
    title: str
    metric: str | None = None
    group_by: str | None = None
    date_column: str | None = None
    method: str | None = None
    result_summary: str
    values: dict[str, JsonScalar] = Field(default_factory=dict)
    limitations: list[str] = Field(default_factory=list)


class AgentActivityItem(BaseModel):
    """High-level execution status for one agent in the LangGraph workflow (no CoT)."""

    agent: AgentName
    display_name: str
    status: AgentActivityStatus
    summary: str
    tool_calls_count: int = 0
    duration_ms: int | None = None


class BusinessRecommendation(BaseModel):
    """Evidence-grounded business recommendation produced by Business Insights Agent."""

    title: str
    finding: str
    importance: RecommendationImportance = "medium"
    evidence_ids: list[str] = Field(default_factory=list)
    suggested_action: str
    metric_to_monitor: str
    assumptions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class WorkflowSummary(BaseModel):
    """Compact non-sensitive summary of the Supervisor plan and validation outcome."""

    intent: str
    complexity: Literal["general", "simple", "multi_domain", "clarification"]
    needs_clarification: bool = False
    clarification_question: str | None = None
    validation_status: ValidationStatus = "passed"
    discrepancies: list[str] = Field(default_factory=list)
    rejected_findings_count: int = 0


class ExecutionMetadata(BaseModel):
    """Measured runtime and resource metrics for a single stateless graph invocation."""

    agents_used: list[str] = Field(default_factory=list)
    tool_calls: int = 0
    gemini_calls: int = 0
    graph_steps: int = 0
    parallel_tasks_run: int = 0
    duration_ms: int = 0


class CopilotChartSeries(BaseModel):
    """Validated data series for Plotly bar/line/scatter/donut/area visualizations."""

    name: str
    x: list[str | int | float | None] = Field(default_factory=list)
    y: list[float | int | None] = Field(default_factory=list)
    mode: Literal["lines", "lines+markers", "markers"] | None = None
    dashed: bool = False


class CopilotHeatmapData(BaseModel):
    """Validated matrix data for Plotly correlation heatmaps."""

    x_labels: list[str] = Field(default_factory=list)
    y_labels: list[str] = Field(default_factory=list)
    z: list[list[float | None]] = Field(default_factory=list)


class CopilotVisualization(BaseModel):
    """Strict non-executable visualization specification rendered via existing PlotlyChart."""

    chart_type: CopilotChartType
    title: str
    subtitle: str | None = None
    x_label: str | None = None
    y_label: str | None = None
    series: list[CopilotChartSeries] = Field(default_factory=list)
    heatmap: CopilotHeatmapData | None = None
    value_format: Literal["number", "currency", "percentage"] = "number"
    currency: str | None = None


class CopilotResponseMetadata(BaseModel):
    """Non-sensitive execution metadata attached to Copilot responses."""

    model: str
    api_interface: Literal["generate_content"] = "generate_content"
    tool_rounds: int = 0
    tool_calls_executed: int = 0
    duration_ms: int = 0
    rate_limit_remaining: int | None = None


class CopilotChatResponse(BaseModel):
    """Structured response payload for POST /api/v1/copilot/chat."""

    status: CopilotStatus
    conversation_id: str
    message: CopilotMessagePayload
    agent_activity: list[AgentActivityItem] = Field(default_factory=list)
    workflow_summary: WorkflowSummary | None = None
    agent_results_summary: list[dict[str, JsonScalar]] = Field(default_factory=list)
    evidence: list[CopilotEvidenceItem] = Field(default_factory=list)
    recommendations: list[BusinessRecommendation] = Field(default_factory=list)
    used_tools: list[str] = Field(default_factory=list)
    visualization: CopilotVisualization | None = None
    visualizations: list[CopilotVisualization] = Field(default_factory=list)
    suggested_followups: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    metadata: CopilotResponseMetadata
    execution_metadata: ExecutionMetadata | None = None


class CopilotStatusResponse(BaseModel):
    """Read-only status response exposing non-sensitive Copilot configuration details."""

    configured: bool
    model: str
    api_interface: Literal["generate_content"] = "generate_content"
    orchestration: Literal["langgraph_multi_agent"] = "langgraph_multi_agent"
    max_question_length: int
    max_history_turns: int
    max_tool_rounds: int
    rate_limit_per_minute: int
    tool_count: int
    tools: list[str] = Field(default_factory=list)
    agents: list[str] = Field(default_factory=list)
    privacy_note: str
