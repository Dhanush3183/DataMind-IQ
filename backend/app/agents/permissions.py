"""Strict role-based tool permission allowlists enforced by the graph and dispatcher."""

from __future__ import annotations

AGENT_DISPLAY_NAMES: dict[str, str] = {
    "supervisor": "Supervisor Agent",
    "dataset_intelligence": "Dataset Intelligence Agent",
    "business_analytics": "Business Analytics Agent",
    "forecasting": "Forecasting Agent",
    "scenario_inventory": "Scenario & Inventory Agent",
    "visualization": "Visualization Agent",
    "business_insights": "Business Insights Agent",
    "validation": "Validation Agent",
    "response_composer": "Response Composer",
    "general_assistant": "General Assistant",
}

SPECIALIST_EXECUTION_AGENTS: frozenset[str] = frozenset(
    {
        "dataset_intelligence",
        "business_analytics",
        "forecasting",
        "scenario_inventory",
    }
)

AGENT_TOOL_PERMISSIONS: dict[str, frozenset[str]] = {
    "dataset_intelligence": frozenset(
        {
            "get_dataset_overview",
            "list_available_columns",
            "get_column_profile",
        }
    ),
    "business_analytics": frozenset(
        {
            "describe_metric",
            "compare_groups",
            "compare_periods",
            "analyze_time_trend",
            "analyze_correlation",
            "inspect_anomalies",
        }
    ),
    "forecasting": frozenset(
        {
            "run_forecast",
            "compare_forecast_models",
            "explain_forecast",
        }
    ),
    "scenario_inventory": frozenset(
        {
            "simulate_business_scenario",
            "analyze_inventory",
        }
    ),
    "visualization": frozenset(),
    "business_insights": frozenset(),
    "validation": frozenset(),
    "supervisor": frozenset(),
    "response_composer": frozenset(),
    "general_assistant": frozenset(),
}


def is_tool_allowed_for_agent(agent_name: str, tool_name: str) -> bool:
    allowed = AGENT_TOOL_PERMISSIONS.get(agent_name)
    if not allowed:
        return False
    return tool_name in allowed
