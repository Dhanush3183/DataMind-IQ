"""Compact verified evidence builders and dataset-grounded follow-up suggestions."""

from __future__ import annotations

from app.schemas.copilot import CopilotEvidenceItem
from app.services.copilot.context_builder import CopilotDatasetContext
from app.utils.serialization import JsonScalar


def make_evidence(
    *,
    tool: str,
    title: str,
    result_summary: str,
    metric: str | None = None,
    group_by: str | None = None,
    date_column: str | None = None,
    method: str | None = None,
    values: dict[str, JsonScalar] | None = None,
) -> CopilotEvidenceItem:
    return CopilotEvidenceItem(
        tool=tool,
        title=title,
        metric=metric,
        group_by=group_by,
        date_column=date_column,
        method=method,
        result_summary=result_summary,
        values=values or {},
    )


def build_suggested_followups(
    ctx: CopilotDatasetContext,
    used_tools: list[str],
) -> list[str]:
    """Generate up to 3 relevant, dataset-supported follow-up prompts."""
    suggestions: list[str] = []
    metric = (
        ctx.prepared.revenue_col
        or ctx.prepared.quantity_col
        or ctx.prepared.default_primary_metric
    )
    dim = ctx.prepared.product_col or ctx.prepared.region_col or ctx.prepared.default_group_by
    alt_dim = (
        ctx.prepared.region_col
        if (ctx.prepared.region_col and ctx.prepared.region_col != dim)
        else (ctx.prepared.category_col if ctx.prepared.category_col != dim else None)
    )
    date_col = ctx.prepared.default_date_col

    if "compare_groups" in used_tools:
        if alt_dim and metric:
            suggestions.append(f"Compare {metric} by {alt_dim}.")
        if date_col and metric:
            suggestions.append(f"Show the {metric} trend over time.")
            suggestions.append(f"Forecast future {metric} based on historical data.")
    elif "analyze_time_trend" in used_tools or "compare_periods" in used_tools:
        if dim and metric:
            suggestions.append(f"Which {dim} contributed the most to {metric}?")
        if metric:
            suggestions.append(f"Identify unusual observations in {metric}.")
        if date_col and metric:
            suggestions.append(f"Predict next periods for {metric}.")
    elif "run_forecast" in used_tools:
        suggestions.append("Which forecasting model was selected and why?")
        suggestions.append("Compare the accuracy of all evaluated forecast models.")
        suggestions.append("What happens if demand increases by 20%?")
    elif "compare_forecast_models" in used_tools or "explain_forecast" in used_tools:
        suggestions.append("What happens if demand decreases by 15%?")
        if metric and dim:
            suggestions.append(f"Compare {metric} across top {dim} values.")
        suggestions.append("Explain the limitations of this forecast.")
    elif "simulate_business_scenario" in used_tools:
        suggestions.append("Compare a 10% decrease and a 20% increase scenario.")
        suggestions.append("Which forecasting model produced the baseline?")
    elif "analyze_correlation" in used_tools:
        if metric:
            suggestions.append(f"Inspect statistical anomalies in {metric}.")
        if dim and metric:
            suggestions.append(f"Compare {metric} by {dim}.")
    else:
        if dim and metric:
            suggestions.append(f"Which {dim} has the highest {metric}?")
        if date_col and metric:
            suggestions.append(f"Explain the historical {metric} trend.")
        if metric:
            suggestions.append(f"Are there unusual outliers in {metric}?")

    # Ensure uniqueness and cap at 3.
    deduped: list[str] = []
    for item in suggestions:
        if item not in deduped:
            deduped.append(item)
        if len(deduped) >= 3:
            break
    return deduped
