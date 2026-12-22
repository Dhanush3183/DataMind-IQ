"""Visualization Agent selecting and validating Plotly specs from verified evidence."""

from __future__ import annotations

import time
from typing import Any

from langgraph.runtime import Runtime

from app.graph.runtime_context import GraphRuntimeContext
from app.graph.state import DataMindGraphState
from app.schemas.copilot import CopilotChartSeries, CopilotHeatmapData, CopilotVisualization
from app.services.copilot.response_validator import validate_visualization


def _build_chart_from_evidence(ev: dict[str, Any]) -> CopilotVisualization | None:
    tool = ev.get("tool")
    res = ev.get("verified_result") or {}
    if not isinstance(res, dict) or not res.get("ok"):
        return None

    if tool == "compare_groups":
        rows = res.get("results") or []
        if not rows:
            return None
        metric = str(res.get("metric") or "Metric")
        grp = str(res.get("group_by") or "Group")
        agg = str(res.get("aggregation") or "sum")
        curr = res.get("currency")
        return CopilotVisualization(
            chart_type="bar",
            title=f"{metric} by {grp} ({agg})",
            subtitle=f"Verified top {len(rows)} groups",
            x_label=grp,
            y_label=f"{agg.title()} of {metric}",
            series=[
                CopilotChartSeries(
                    name=f"{agg.title()} of {metric}",
                    x=[str(r.get("group")) for r in rows[:15]],
                    y=[r.get("value") for r in rows[:15]],
                )
            ],
            value_format="currency" if curr else "number",
            currency=curr,
        )

    if tool == "analyze_time_trend":
        pts = res.get("points") or []
        if not pts:
            return None
        metric = str(res.get("metric") or "Metric")
        date_col = str(res.get("date_column") or "Period")
        gran = str(res.get("granularity") or "")
        curr = res.get("currency")
        return CopilotVisualization(
            chart_type="line",
            title=f"{metric} Trend ({gran})",
            subtitle=f"Verified historical {res.get('aggregation', 'sum')}",
            x_label=date_col,
            y_label=metric,
            series=[
                CopilotChartSeries(
                    name=metric,
                    x=[str(p.get("period")) for p in pts],
                    y=[p.get("value") for p in pts],
                    mode="lines+markers",
                )
            ],
            value_format="currency" if curr else "number",
            currency=curr,
        )

    if tool == "analyze_correlation":
        cols = res.get("columns") or []
        pairs = res.get("top_pairs") or []
        if len(cols) < 2 or not pairs:
            return None
        idx_map = {c: i for i, c in enumerate(cols)}
        mat: list[list[float | None]] = [[1.0 if i == j else None for j in range(len(cols))] for i in range(len(cols))]
        for p in pairs:
            a, b, r = p.get("column_a"), p.get("column_b"), p.get("coefficient")
            if a in idx_map and b in idx_map:
                mat[idx_map[a]][idx_map[b]] = r
                mat[idx_map[b]][idx_map[a]] = r
        return CopilotVisualization(
            chart_type="heatmap",
            title=f"{str(res.get('method', 'pearson')).title()} Correlation Matrix",
            subtitle="Statistical association only (not causation)",
            heatmap=CopilotHeatmapData(x_labels=cols, y_labels=cols, z=mat),
        )

    return None


async def visualization_node(
    state: DataMindGraphState,
    runtime: Runtime[GraphRuntimeContext],
) -> dict[str, Any]:
    _ = runtime
    """Validate specialist-emitted charts and synthesize a chart spec when requested."""
    started = time.perf_counter()
    raw_specs = state.get("visualization_specs") or []
    want_chart = bool(state.get("request_visualization"))
    evidence = state.get("evidence_registry") or []

    validated: list[dict[str, Any]] = []
    seen_titles: set[str] = set()
    for spec in raw_specs:
        try:
            viz = validate_visualization(CopilotVisualization.model_validate(spec))
        except Exception:
            continue
        if viz is not None and viz.title not in seen_titles:
            seen_titles.add(viz.title)
            validated.append(viz.model_dump())

    # If the user requested a chart and none was emitted by tools yet, build one from verified evidence.
    if want_chart and not validated:
        for ev in evidence:
            candidate = validate_visualization(_build_chart_from_evidence(ev))
            if candidate is not None and candidate.title not in seen_titles:
                seen_titles.add(candidate.title)
                validated.append(candidate.model_dump())
                break

    # Cap chart count cleanly so responses stay compact.
    validated = validated[:3]
    elapsed = max(1, int((time.perf_counter() - started) * 1000))

    if not validated and not want_chart:
        return {
            "agent_activity": [
                {
                    "agent": "visualization",
                    "display_name": "Visualization Agent",
                    "phase": "post",
                    "status": "skipped",
                    "summary": "No chart requested for this question.",
                    "tool_calls_count": 0,
                    "duration_ms": elapsed,
                }
            ],
            "graph_steps": 1,
        }

    status = "completed" if validated else "skipped"
    summary = (
        f"Validated {len(validated)} interactive Plotly chart specification(s)."
        if validated
        else "No verified chartable data available for visualization."
    )
    return {
        "visualization_specs": validated,
        "active_agents": ["visualization"] if validated else [],
        "agent_activity": [
            {
                "agent": "visualization",
                "display_name": "Visualization Agent",
                "phase": "post",
                "status": status,
                "summary": summary,
                "tool_calls_count": 0,
                "duration_ms": elapsed,
            }
        ],
        "graph_steps": 1,
    }
