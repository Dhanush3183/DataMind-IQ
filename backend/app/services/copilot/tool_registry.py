"""Approved analytical tool registry (14 reusable tools over Phase 2–4 engines).

Designed for manual dispatch in Phase 5 and direct reuse by Phase 6 LangGraph agents.
Zero Python callables are ever passed directly to the Gemini SDK.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Callable

import numpy as np
import pandas as pd
from google.genai import types
from pydantic import BaseModel

from app.schemas.analysis import AggregationMethod, TimeGranularity
from app.schemas.copilot import (
    CopilotChartSeries,
    CopilotEvidenceItem,
    CopilotHeatmapData,
    CopilotVisualization,
)
from app.schemas.forecast import (
    ForecastConfigRequest,
    ForecastRunResponse,
    InventoryConfigRequest,
    ProductInventoryAssumption,
    ScenarioConfigRequest,
)
from app.services.analytics.business_analysis import compute_period_comparison
from app.services.analytics.category_analysis import compute_category_analysis
from app.services.analytics.correlation_analysis import compute_correlation_analysis
from app.services.analytics.anomaly_detection import compute_anomaly_analysis
from app.services.analytics.prepared import clean_dimension_series
from app.services.analytics.trend_analysis import compute_trend_analysis
from app.services.copilot.context_builder import CopilotDatasetContext
from app.services.copilot.evidence_builder import make_evidence
from app.services.copilot.privacy_filter import redact_if_sensitive, sanitize_untrusted_text
from app.services.copilot.tool_schemas import (
    AnalyzeCorrelationArgs,
    AnalyzeInventoryArgs,
    AnalyzeTimeTrendArgs,
    CompareForecastModelsArgs,
    CompareGroupsArgs,
    ComparePeriodsArgs,
    DescribeMetricArgs,
    EmptyToolArgs,
    ExplainForecastArgs,
    GetColumnProfileArgs,
    InspectAnomaliesArgs,
    ListAvailableColumnsArgs,
    RunForecastToolArgs,
    SimulateScenarioArgs,
)
from app.services.forecasting.forecast_engine import run_forecast
from app.services.forecasting.inventory_analysis import run_inventory_analysis
from app.services.forecasting.simulation_engine import run_simulation
from app.utils.serialization import round_safe


@dataclass
class ToolExecutionOutput:
    """Structured output returned by a verified Python tool handler."""

    payload: dict[str, Any]
    evidence: CopilotEvidenceItem | None = None
    visualization: CopilotVisualization | None = None


ToolHandler = Callable[[CopilotDatasetContext, Any], ToolExecutionOutput]


@dataclass(frozen=True)
class ToolSpec:
    """Declarative specification for one allowlisted analytical tool."""

    name: str
    description: str
    args_model: type[BaseModel]
    handler: ToolHandler


def _require_column(ctx: CopilotDatasetContext, name: str, label: str = "column") -> str | None:
    if name not in ctx.valid_columns:
        return f"{label.capitalize()} '{name}' does not exist in this dataset. Call list_available_columns first."
    if ctx.effective_role(name) == "ignore":
        return f"Column '{name}' is currently marked as Ignore in column role mappings."
    return None


def _require_numeric(ctx: CopilotDatasetContext, name: str) -> str | None:
    err = _require_column(ctx, name, "metric")
    if err:
        return err
    if name not in ctx.prepared.numeric_series:
        return f"Column '{name}' is not numerical and cannot be used for this calculation."
    return None


def _require_date(ctx: CopilotDatasetContext, name: str) -> str | None:
    err = _require_column(ctx, name, "date column")
    if err:
        return err
    if name not in ctx.prepared.date_series:
        return f"Column '{name}' could not be parsed reliably as a date column."
    return None


def _aggregate_series(grouped: pd.core.groupby.SeriesGroupBy, agg: AggregationMethod) -> pd.Series:
    if agg == "sum":
        return grouped.sum()
    if agg == "mean":
        return grouped.mean()
    if agg == "median":
        return grouped.median()
    return grouped.count()


def _build_forecast_config(
    ctx: CopilotDatasetContext,
    *,
    date_column: str | None = None,
    target_column: str | None = None,
    frequency: str | None = None,
    horizon: int | None = None,
    aggregation: AggregationMethod | None = None,
    group_by: str | None = None,
    selected_groups: list[str] | None = None,
    manual_model: str | None = None,
    selection_metric: str | None = None,
) -> ForecastConfigRequest:
    base = ctx.forecast_config.model_dump()
    if date_column is not None:
        base["date_column"] = date_column
    if target_column is not None:
        base["target_column"] = target_column
    if frequency is not None:
        base["frequency"] = frequency
    if horizon is not None:
        base["horizon"] = horizon
    if aggregation is not None:
        base["aggregation"] = aggregation
    if group_by is not None:
        base["group_by"] = group_by
    if selected_groups is not None:
        base["selected_groups"] = selected_groups
    if manual_model is not None:
        base["manual_model"] = manual_model
    if selection_metric is not None:
        base["selection_metric"] = selection_metric
    return ForecastConfigRequest.model_validate(base)


def _cached_run_forecast(
    ctx: CopilotDatasetContext,
    cfg: ForecastConfigRequest,
    include_grouped: bool,
) -> ForecastRunResponse:
    """Memoize forecast execution within ONE HTTP request only (zero cross-request state)."""
    key = json.dumps({"cfg": cfg.model_dump(), "grouped": include_grouped}, sort_keys=True)
    cached = ctx.forecast_cache.get(key)
    if cached is not None:
        return cached
    result = run_forecast(
        loaded=ctx.loaded,
        role_overrides=ctx.role_overrides,
        config=cfg,
        include_grouped=include_grouped,
    )
    ctx.forecast_cache[key] = result
    return result


# ---------------------------------------------------------------------------
# Tool Handlers (14 approved read-only tools)
# ---------------------------------------------------------------------------


def _handle_get_dataset_overview(ctx: CopilotDatasetContext, _args: EmptyToolArgs) -> ToolExecutionOutput:
    compact = ctx.to_compact_prompt_context()
    quality_recs = [
        {"severity": r.severity, "title": r.title, "message": r.message}
        for r in ctx.profile.quality.recommendations[:6]
    ]
    payload = {
        "ok": True,
        **compact,
        "top_quality_recommendations": quality_recs,
    }
    ds = ctx.profile.dataset
    ov = ctx.profile.overview
    evidence = make_evidence(
        tool="get_dataset_overview",
        title="Dataset Overview",
        result_summary=(
            f"{ds.row_count:,} rows × {ds.column_count} columns · "
            f"{ov.completeness_percentage if ov.completeness_percentage is not None else 'N/A'}% complete · "
            f"{ov.duplicate_row_count:,} duplicate row(s)."
        ),
        values={
            "rows": ds.row_count,
            "columns": ds.column_count,
            "missing_cells": ov.missing_cells,
            "completeness_pct": ov.completeness_percentage,
            "duplicate_rows": ov.duplicate_row_count,
        },
    )
    return ToolExecutionOutput(payload=payload, evidence=evidence)


def _handle_list_available_columns(
    ctx: CopilotDatasetContext, args: ListAvailableColumnsArgs
) -> ToolExecutionOutput:
    cols: list[dict[str, Any]] = []
    for col in ctx.profile.columns:
        role = ctx.effective_role(col.name)
        if args.filter_role and role != args.filter_role:
            continue
        ops: list[str] = ["get_column_profile"]
        if col.name in ctx.prepared.numeric_series and role not in {"identifier", "ignore"}:
            ops.extend(["describe_metric", "compare_groups", "analyze_correlation", "inspect_anomalies"])
        if col.name in ctx.prepared.date_series and role != "ignore":
            ops.extend(["analyze_time_trend", "compare_periods", "run_forecast"])
        if col.inferred_type in {"categorical", "boolean"} and role not in {"identifier", "ignore"}:
            ops.append("compare_groups")
        if role == "identifier":
            ops.append("describe_metric(unique_count)")

        cols.append(
            {
                "name": col.name,
                "inferred_type": col.inferred_type,
                "effective_role": role,
                "missing_count": col.missing_count,
                "unique_count": col.unique_count,
                "sensitive": col.name in ctx.sensitive_columns,
                "permitted_operations": ops,
            }
        )
    return ToolExecutionOutput(payload={"ok": True, "count": len(cols), "columns": cols})


def _handle_get_column_profile(
    ctx: CopilotDatasetContext, args: GetColumnProfileArgs
) -> ToolExecutionOutput:
    col = ctx.column_map.get(args.column_name)
    if col is None:
        return ToolExecutionOutput(
            payload={"ok": False, "error": f"Column '{args.column_name}' does not exist."}
        )
    safe_samples, is_sensitive = redact_if_sensitive(col.name, col.sample_values)
    top_vals = (
        []
        if is_sensitive
        else [
            {
                "value": sanitize_untrusted_text(str(tv.value), max_length=60),
                "count": tv.count,
                "percentage": tv.percentage,
            }
            for tv in col.top_values[:6]
        ]
    )
    payload: dict[str, Any] = {
        "ok": True,
        "name": col.name,
        "inferred_type": col.inferred_type,
        "effective_role": ctx.effective_role(col.name),
        "non_null_count": col.non_null_count,
        "missing_count": col.missing_count,
        "missing_percentage": col.missing_percentage,
        "unique_count": col.unique_count,
        "sensitive_redacted": is_sensitive,
        "sample_values": safe_samples,
        "warnings": col.warnings[:5],
    }
    if col.numeric_statistics:
        payload["numeric_statistics"] = col.numeric_statistics.model_dump()
    if col.date_statistics:
        payload["date_statistics"] = col.date_statistics.model_dump()
    if top_vals:
        payload["top_values"] = top_vals

    evidence = make_evidence(
        tool="get_column_profile",
        title=f"Column Profile: {col.name}",
        metric=col.name,
        result_summary=(
            f"Type: {col.inferred_type} · Role: {ctx.effective_role(col.name)} · "
            f"{col.missing_count:,} missing · {col.unique_count:,} unique."
        ),
        values={
            "missing_count": col.missing_count,
            "missing_pct": col.missing_percentage,
            "unique_count": col.unique_count,
        },
    )
    return ToolExecutionOutput(payload=payload, evidence=evidence)


def _handle_describe_metric(
    ctx: CopilotDatasetContext, args: DescribeMetricArgs
) -> ToolExecutionOutput:
    err = _require_column(ctx, args.metric, "column")
    if err:
        return ToolExecutionOutput(payload={"ok": False, "error": err})

    if args.statistic == "unique_count":
        cleaned = clean_dimension_series(ctx.loaded.dataframe[args.metric]).dropna()
        val = int(cleaned.nunique())
        valid_n = int(len(cleaned))
        payload = {
            "ok": True,
            "metric": args.metric,
            "statistic": "unique_count",
            "value": val,
            "valid_rows": valid_n,
            "missing_rows": int(len(ctx.loaded.dataframe) - valid_n),
            "note": "Count of distinct non-empty values (distinct from row count).",
        }
        evidence = make_evidence(
            tool="describe_metric",
            title=f"Unique Count ({args.metric})",
            metric=args.metric,
            method="unique_count",
            result_summary=f"{val:,} distinct values across {valid_n:,} non-empty rows.",
            values={"value": val, "valid_rows": valid_n},
        )
        return ToolExecutionOutput(payload=payload, evidence=evidence)

    if args.statistic == "count":
        valid_n = int(clean_dimension_series(ctx.loaded.dataframe[args.metric]).dropna().count())
        payload = {
            "ok": True,
            "metric": args.metric,
            "statistic": "count",
            "value": valid_n,
            "missing_rows": int(len(ctx.loaded.dataframe) - valid_n),
        }
        evidence = make_evidence(
            tool="describe_metric",
            title=f"Count ({args.metric})",
            metric=args.metric,
            method="count",
            result_summary=f"{valid_n:,} non-empty values.",
            values={"value": valid_n},
        )
        return ToolExecutionOutput(payload=payload, evidence=evidence)

    num_err = _require_numeric(ctx, args.metric)
    if num_err:
        return ToolExecutionOutput(payload={"ok": False, "error": num_err})

    series = ctx.prepared.numeric_series[args.metric].dropna()
    n = int(len(series))
    excluded = int(len(ctx.loaded.dataframe) - n)
    if n == 0:
        return ToolExecutionOutput(
            payload={"ok": False, "error": f"Column '{args.metric}' contains no valid numeric values."}
        )

    stat_map: dict[str, float | None] = {
        "sum": round_safe(float(series.sum()), 4),
        "mean": round_safe(float(series.mean()), 4),
        "median": round_safe(float(series.median()), 4),
        "min": round_safe(float(series.min()), 4),
        "max": round_safe(float(series.max()), 4),
        "std": round_safe(float(series.std(ddof=1)), 4) if n >= 2 else None,
    }
    value = stat_map[args.statistic]
    currency = ctx.prepared.currency if args.metric == ctx.prepared.revenue_col else None
    payload = {
        "ok": True,
        "metric": args.metric,
        "statistic": args.statistic,
        "value": value,
        "currency": currency,
        "valid_rows": n,
        "excluded_missing_or_invalid": excluded,
        "negative_values_count": int((series < 0).sum()),
    }
    evidence = make_evidence(
        tool="describe_metric",
        title=f"{args.statistic.title()} of {args.metric}",
        metric=args.metric,
        method=args.statistic,
        result_summary=f"{value:,}" + (f" {currency}" if currency else "") if value is not None else "Unavailable",
        values={"value": value, "valid_rows": n, "excluded": excluded},
    )
    return ToolExecutionOutput(payload=payload, evidence=evidence)


def _handle_compare_groups(
    ctx: CopilotDatasetContext, args: CompareGroupsArgs
) -> ToolExecutionOutput:
    m_err = _require_numeric(ctx, args.metric)
    if m_err and args.aggregation != "count":
        return ToolExecutionOutput(payload={"ok": False, "error": m_err})
    g_err = _require_column(ctx, args.group_by, "grouping column")
    if g_err:
        return ToolExecutionOutput(payload={"ok": False, "error": g_err})
    if args.group_by in ctx.sensitive_columns:
        return ToolExecutionOutput(
            payload={
                "ok": False,
                "error": f"Grouping by privacy-sensitive column '{args.group_by}' is restricted to protect individual records.",
            }
        )

    use_shared_engine = args.sort == "descending" and args.limit <= 15
    rows_out: list[dict[str, Any]] = []
    total_categories = 0
    missing_cat_count = 0
    note: str | None = None

    if use_shared_engine:
        cat_result = compute_category_analysis(
            prepared=ctx.prepared,
            dimension=args.group_by,
            metric=args.metric if args.metric in ctx.prepared.numeric_series else None,
            aggregation=args.aggregation,
            top_n=max(3, args.limit),
        )
        if not cat_result.enabled:
            return ToolExecutionOutput(payload={"ok": False, "error": cat_result.reason or "Comparison unavailable."})
        total_categories = cat_result.total_categories
        missing_cat_count = cat_result.missing_category_count
        note = cat_result.note
        for r in cat_result.top_categories[: args.limit]:
            rows_out.append(
                {
                    "rank": r.rank,
                    "group": sanitize_untrusted_text(r.label, max_length=80),
                    "value": r.metric_value,
                    "total": r.total,
                    "average": r.average,
                    "count": r.count,
                    "contribution_pct": r.contribution_percentage,
                }
            )
    else:
        dim_s = clean_dimension_series(ctx.loaded.dataframe[args.group_by])
        missing_cat_count = int(dim_s.isna().sum())
        if args.aggregation == "count" or args.metric not in ctx.prepared.numeric_series:
            valid = pd.DataFrame({"dim": dim_s.dropna()})
            if len(valid) == 0:
                return ToolExecutionOutput(payload={"ok": False, "error": f"No valid values in '{args.group_by}'."})
            vc = valid["dim"].value_counts(ascending=(args.sort == "ascending"))
            total_categories = int(len(vc))
            total_sum = float(vc.sum())
            for idx, (lbl, cnt) in enumerate(vc.iloc[: args.limit].items(), start=1):
                rows_out.append(
                    {
                        "rank": idx,
                        "group": sanitize_untrusted_text(str(lbl), max_length=80),
                        "value": int(cnt),
                        "count": int(cnt),
                        "contribution_pct": round(int(cnt) / total_sum * 100, 2) if total_sum > 0 else None,
                    }
                )
        else:
            combined = pd.DataFrame({"dim": dim_s, "val": ctx.prepared.numeric_series[args.metric]}).dropna()
            if len(combined) == 0:
                return ToolExecutionOutput(payload={"ok": False, "error": "No valid paired rows found."})
            grp = combined.groupby("dim", sort=False)["val"]
            agg_s = _aggregate_series(grp, args.aggregation).sort_values(ascending=(args.sort == "ascending"))
            sums, means, counts = grp.sum(), grp.mean(), grp.count()
            total_categories = int(len(agg_s))
            denom = float(agg_s.sum()) if args.aggregation == "sum" else 0.0
            allow_share = args.aggregation == "sum" and denom > 0 and not bool((combined["val"] < 0).any())
            for idx, (lbl, mv) in enumerate(agg_s.iloc[: args.limit].items(), start=1):
                rows_out.append(
                    {
                        "rank": idx,
                        "group": sanitize_untrusted_text(str(lbl), max_length=80),
                        "value": round_safe(float(mv), 2),
                        "total": round_safe(float(sums[lbl]), 2),
                        "average": round_safe(float(means[lbl]), 2),
                        "count": int(counts[lbl]),
                        "contribution_pct": round(float(mv) / denom * 100, 2) if allow_share else None,
                    }
                )

    currency = ctx.prepared.currency if args.metric == ctx.prepared.revenue_col and args.aggregation != "count" else None
    leader = rows_out[0] if rows_out else None
    summary = (
        f"Top result ({args.sort}): {leader['group']} = {leader['value']:,}"
        + (f" ({leader['contribution_pct']}%)" if leader.get("contribution_pct") is not None else "")
        if leader
        else "No groups matched."
    )

    viz: CopilotVisualization | None = None
    if args.include_chart and rows_out:
        use_donut = args.chart_type == "donut" and 2 <= len(rows_out) <= 8 and all(
            (r.get("value") or 0) >= 0 for r in rows_out
        )
        viz = CopilotVisualization(
            chart_type="donut" if use_donut else "bar",
            title=f"{args.metric} by {args.group_by} ({args.aggregation})",
            subtitle=f"{args.sort.title()} · top {len(rows_out)} of {total_categories} groups",
            x_label=args.group_by,
            y_label=f"{args.aggregation.title()} of {args.metric}",
            series=[
                CopilotChartSeries(
                    name=f"{args.aggregation.title()} of {args.metric}",
                    x=[str(r["group"]) for r in rows_out],
                    y=[r["value"] for r in rows_out],
                )
            ],
            value_format="currency" if currency else "number",
            currency=currency,
        )

    evidence = make_evidence(
        tool="compare_groups",
        title=f"{args.metric} by {args.group_by}",
        metric=args.metric,
        group_by=args.group_by,
        method=args.aggregation,
        result_summary=summary,
        values={
            "sort": args.sort,
            "groups_returned": len(rows_out),
            "total_categories": total_categories,
            "missing_category_rows": missing_cat_count,
            "leading_group": leader["group"] if leader else None,
            "leading_value": leader["value"] if leader else None,
        },
    )
    return ToolExecutionOutput(
        payload={
            "ok": True,
            "metric": args.metric,
            "group_by": args.group_by,
            "aggregation": args.aggregation,
            "sort": args.sort,
            "currency": currency,
            "total_categories": total_categories,
            "missing_category_rows": missing_cat_count,
            "results": rows_out,
            "note": note,
        },
        evidence=evidence,
        visualization=viz,
    )


def _handle_compare_periods(
    ctx: CopilotDatasetContext, args: ComparePeriodsArgs
) -> ToolExecutionOutput:
    d_err = _require_date(ctx, args.date_column)
    if d_err:
        return ToolExecutionOutput(payload={"ok": False, "error": d_err})
    m_err = _require_numeric(ctx, args.metric)
    if m_err and args.aggregation != "count":
        return ToolExecutionOutput(payload={"ok": False, "error": m_err})

    if not args.current_period and not args.comparison_period and args.aggregation == "sum" and args.granularity in {"monthly", "quarterly", "yearly"}:
        comp = compute_period_comparison(
            ctx.prepared,
            date_col=args.date_column,
            metric=args.metric,
            preferred_granularity=args.granularity,
        )
        if not comp.enabled:
            return ToolExecutionOutput(payload={"ok": False, "error": comp.note or "Period comparison unavailable."})
        payload = {
            "ok": True,
            "metric": args.metric,
            "date_column": args.date_column,
            **comp.model_dump(),
            "aggregation": "sum",
        }
        summary = (
            f"{comp.current_period}: {comp.current_value:,} vs {comp.previous_period}: {comp.previous_value:,} "
            f"(Δ {comp.absolute_change:+,.2f}"
            + (f", {comp.percentage_change:+.2f}%" if comp.percentage_change is not None else "")
            + ")"
        )
        evidence = make_evidence(
            tool="compare_periods",
            title=f"Period Comparison ({args.metric})",
            metric=args.metric,
            date_column=args.date_column,
            method=f"{args.granularity}_sum",
            result_summary=summary,
            values={
                "current_period": comp.current_period,
                "current_value": comp.current_value,
                "previous_period": comp.previous_period,
                "previous_value": comp.previous_value,
                "pct_change": comp.percentage_change,
                "is_partial": comp.is_partial,
            },
        )
        return ToolExecutionOutput(payload=payload, evidence=evidence)

    # Custom periods or non-sum/daily/weekly granularity via Phase 3 trend engine.
    trend = compute_trend_analysis(
        prepared=ctx.prepared,
        date_col=args.date_column,
        metric=args.metric,
        aggregation=args.aggregation,
        requested_granularity=args.granularity,
    )
    if not trend.enabled:
        return ToolExecutionOutput(payload={"ok": False, "error": trend.reason or "Period comparison unavailable."})

    by_period = {p.period: p for p in trend.data if not p.is_missing_period and p.value is not None}
    if len(by_period) < 2:
        return ToolExecutionOutput(payload={"ok": False, "error": "At least two observed periods are required."})

    labels = list(by_period.keys())
    curr_key = args.current_period or labels[-1]
    prev_key = args.comparison_period or (labels[-2] if curr_key == labels[-1] else labels[0])
    if curr_key not in by_period or prev_key not in by_period:
        return ToolExecutionOutput(
            payload={
                "ok": False,
                "error": f"Requested periods not found. Available sample periods include: {labels[-6:]}.",
            }
        )

    curr_pt, prev_pt = by_period[curr_key], by_period[prev_key]
    curr_val = float(curr_pt.value or 0.0)
    prev_val = float(prev_pt.value or 0.0)
    abs_chg = curr_val - prev_val
    pct_chg = round(abs_chg / abs(prev_val) * 100, 2) if prev_val != 0 else None
    note = (
        f"Latest period ({curr_key}) is partial."
        if curr_pt.is_partial_period
        else ("Percentage change omitted because baseline period equals 0." if prev_val == 0 else None)
    )
    summary = (
        f"{curr_key}: {round_safe(curr_val, 2):,} vs {prev_key}: {round_safe(prev_val, 2):,} "
        f"(Δ {round_safe(abs_chg, 2):+,.2f}"
        + (f", {pct_chg:+.2f}%" if pct_chg is not None else "")
        + ")"
    )
    evidence = make_evidence(
        tool="compare_periods",
        title=f"Period Comparison ({args.metric})",
        metric=args.metric,
        date_column=args.date_column,
        method=f"{trend.granularity}_{args.aggregation}",
        result_summary=summary,
        values={
            "current_period": curr_key,
            "current_value": round_safe(curr_val, 2),
            "previous_period": prev_key,
            "previous_value": round_safe(prev_val, 2),
            "pct_change": pct_chg,
        },
    )
    return ToolExecutionOutput(
        payload={
            "ok": True,
            "granularity": trend.granularity,
            "aggregation": args.aggregation,
            "current_period": curr_key,
            "current_value": round_safe(curr_val, 2),
            "previous_period": prev_key,
            "previous_value": round_safe(prev_val, 2),
            "absolute_change": round_safe(abs_chg, 2),
            "percentage_change": pct_chg,
            "is_partial": curr_pt.is_partial_period,
            "note": note,
        },
        evidence=evidence,
    )


def _handle_analyze_time_trend(
    ctx: CopilotDatasetContext, args: AnalyzeTimeTrendArgs
) -> ToolExecutionOutput:
    d_err = _require_date(ctx, args.date_column)
    if d_err:
        return ToolExecutionOutput(payload={"ok": False, "error": d_err})
    m_err = _require_numeric(ctx, args.metric)
    if m_err and args.aggregation != "count":
        return ToolExecutionOutput(payload={"ok": False, "error": m_err})

    trend = compute_trend_analysis(
        prepared=ctx.prepared,
        date_col=args.date_column,
        metric=args.metric,
        aggregation=args.aggregation,
        requested_granularity=args.frequency,
    )
    if not trend.enabled or trend.summary is None:
        return ToolExecutionOutput(payload={"ok": False, "error": trend.reason or "Trend analysis unavailable."})

    points = trend.data[-args.last_n_periods :] if args.last_n_periods else trend.data
    # Compact point array for Gemini prompt budget while retaining full summary.
    compact_points = [
        {
            "period": p.period,
            "value": p.value,
            "count": p.count,
            "is_missing": p.is_missing_period,
            "is_partial": p.is_partial_period,
            "is_anomaly": p.is_anomaly,
        }
        for p in points[-40:]
    ]
    currency = ctx.prepared.currency if args.metric == ctx.prepared.revenue_col and args.aggregation != "count" else None

    viz: CopilotVisualization | None = None
    if args.include_chart and points:
        viz = CopilotVisualization(
            chart_type="line",
            title=f"{args.metric} Trend ({trend.granularity})",
            subtitle=f"{args.aggregation.title()} by {args.date_column}",
            x_label=args.date_column,
            y_label=args.metric,
            series=[
                CopilotChartSeries(
                    name=f"{args.aggregation.title()} of {args.metric}",
                    x=[p.period for p in points],
                    y=[p.value for p in points],
                    mode="lines+markers",
                )
            ],
            value_format="currency" if currency else "number",
            currency=currency,
        )

    s = trend.summary
    evidence = make_evidence(
        tool="analyze_time_trend",
        title=f"Historical Trend: {args.metric}",
        metric=args.metric,
        date_column=args.date_column,
        method=f"{trend.granularity}_{args.aggregation}",
        result_summary=(
            f"Direction: {s.trend_direction} · Peak: {s.highest_period} ({s.highest_value:,}) · "
            f"Low: {s.lowest_period} ({s.lowest_value:,}) · {s.valid_period_count} periods."
        ),
        values={
            "direction": s.trend_direction,
            "first_period": s.first_period,
            "last_period": s.last_period,
            "pct_change": s.percentage_change,
            "highest_period": s.highest_period,
            "highest_value": s.highest_value,
        },
    )
    return ToolExecutionOutput(
        payload={
            "ok": True,
            "date_column": args.date_column,
            "metric": args.metric,
            "granularity": trend.granularity,
            "aggregation": trend.aggregation,
            "currency": currency,
            "summary": s.model_dump(),
            "historical_anomalies_count": trend.historical_anomalies_count,
            "excluded_rows_note": trend.excluded_rows_note,
            "ambiguity_warning": trend.ambiguity_warning,
            "points": compact_points,
        },
        evidence=evidence,
        visualization=viz,
    )


def _handle_analyze_correlation(
    ctx: CopilotDatasetContext, args: AnalyzeCorrelationArgs
) -> ToolExecutionOutput:
    if args.columns:
        for c in args.columns:
            err = _require_numeric(ctx, c)
            if err:
                return ToolExecutionOutput(payload={"ok": False, "error": err})

    corr = compute_correlation_analysis(
        prepared=ctx.prepared,
        method=args.method,
        requested_columns=args.columns,
    )
    if not corr.enabled:
        return ToolExecutionOutput(payload={"ok": False, "error": corr.reason or "Correlation unavailable."})

    viz: CopilotVisualization | None = None
    if args.include_chart and corr.columns:
        viz = CopilotVisualization(
            chart_type="heatmap",
            title=f"{args.method.title()} Correlation Matrix",
            subtitle="Pairwise valid observations (correlation does not prove causation)",
            heatmap=CopilotHeatmapData(
                x_labels=corr.columns,
                y_labels=corr.columns,
                z=corr.matrix,
            ),
        )

    top_pairs = [p.model_dump() for p in corr.pairs[:10]]
    sp = corr.strongest_positive
    summary = (
        f"Strongest positive: {sp.column_a} vs {sp.column_b} (r={sp.coefficient}, {sp.strength})."
        if sp
        else f"Evaluated {len(corr.columns)} numerical columns ({args.method})."
    )
    evidence = make_evidence(
        tool="analyze_correlation",
        title=f"{args.method.title()} Correlation Analysis",
        method=args.method,
        result_summary=summary,
        values={
            "columns_analyzed": len(corr.columns),
            "strongest_pair": f"{sp.column_a} vs {sp.column_b}" if sp else None,
            "strongest_r": sp.coefficient if sp else None,
        },
    )
    return ToolExecutionOutput(
        payload={
            "ok": True,
            "method": corr.method,
            "columns": corr.columns,
            "top_pairs": top_pairs,
            "strongest_positive": sp.model_dump() if sp else None,
            "strongest_negative": corr.strongest_negative.model_dump() if corr.strongest_negative else None,
            "caveat": "Correlation measures statistical association only and does not prove causation.",
        },
        evidence=evidence,
        visualization=viz,
    )


def _handle_inspect_anomalies(
    ctx: CopilotDatasetContext, args: InspectAnomaliesArgs
) -> ToolExecutionOutput:
    err = _require_numeric(ctx, args.column)
    if err:
        return ToolExecutionOutput(payload={"ok": False, "error": err})

    section = compute_anomaly_analysis(
        prepared=ctx.prepared,
        method=args.method,
        selected_column=args.column,
    )
    res = next((r for r in section.results if r.column == args.column), None)
    if res is None or not res.enabled:
        return ToolExecutionOutput(
            payload={"ok": False, "error": (res.reason if res else section.reason) or "Anomaly detection unavailable."}
        )

    # Redact sensitive columns inside anomaly context dictionaries!
    safe_samples = []
    for s in res.samples[:8]:
        safe_ctx = {
            k: ("[redacted]" if k in ctx.sensitive_columns else sanitize_untrusted_text(str(v), max_length=60))
            for k, v in s.context.items()
        }
        safe_samples.append(
            {
                "row_number": s.row_number,
                "value": s.value,
                "direction": s.direction,
                "score": s.score,
                "context": safe_ctx,
            }
        )

    viz: CopilotVisualization | None = None
    if args.include_chart and safe_samples:
        viz = CopilotVisualization(
            chart_type="scatter",
            title=f"Flagged Outliers in {args.column} ({args.method.upper()})",
            subtitle=f"{res.outlier_count} statistical outliers outside [{res.lower_bound}, {res.upper_bound}]",
            x_label="Row Number",
            y_label=args.column,
            series=[
                CopilotChartSeries(
                    name="Outliers",
                    x=[s["row_number"] for s in safe_samples],
                    y=[s["value"] for s in safe_samples],
                    mode="markers",
                )
            ],
        )

    evidence = make_evidence(
        tool="inspect_anomalies",
        title=f"Outlier Detection: {args.column}",
        metric=args.column,
        method=args.method.upper(),
        result_summary=(
            f"{res.outlier_count:,} outlier(s) ({res.outlier_percentage}%) out of {res.observations_examined:,} rows · "
            f"bounds [{res.lower_bound}, {res.upper_bound}]."
        ),
        values={
            "outlier_count": res.outlier_count,
            "outlier_pct": res.outlier_percentage,
            "lower_bound": res.lower_bound,
            "upper_bound": res.upper_bound,
            "observations": res.observations_examined,
        },
    )
    return ToolExecutionOutput(
        payload={
            "ok": True,
            "column": res.column,
            "method": res.method,
            "method_note": res.method_note,
            "observations_examined": res.observations_examined,
            "outlier_count": res.outlier_count,
            "outlier_percentage": res.outlier_percentage,
            "lower_bound": res.lower_bound,
            "upper_bound": res.upper_bound,
            "median": res.median,
            "sample_outliers": safe_samples,
            "caveat": "Statistical outliers indicate unusual magnitude, not confirmed data errors or fraud.",
        },
        evidence=evidence,
        visualization=viz,
    )


def _handle_run_forecast(
    ctx: CopilotDatasetContext, args: RunForecastToolArgs
) -> ToolExecutionOutput:
    for label, col in (("date_column", args.date_column), ("target_column", args.target_column), ("group_by", args.group_by)):
        if col:
            err = _require_column(ctx, col, label)
            if err:
                return ToolExecutionOutput(payload={"ok": False, "error": err})

    cfg = _build_forecast_config(
        ctx,
        date_column=args.date_column,
        target_column=args.target_column,
        frequency=args.frequency,
        horizon=args.horizon,
        aggregation=args.aggregation,
        group_by=args.group_by,
        selected_groups=args.selected_groups,
    )
    result = _cached_run_forecast(ctx, cfg, include_grouped=bool(cfg.group_by))
    if result.status != "success" or result.forecast is None or result.selected_model is None:
        return ToolExecutionOutput(
            payload={
                "ok": False,
                "suitability_status": result.suitability.status,
                "error": result.suitability.reason or "Forecast is unavailable for this configuration.",
                "warnings": result.suitability.warnings,
            }
        )

    fc = result.forecast
    sm = result.selected_model
    meta = result.forecast_metadata
    currency = meta.currency if meta.target_kind == "revenue" else None

    grouped_summary = None
    if result.grouped_forecasts and result.grouped_forecasts.enabled:
        grouped_summary = [
            {
                "group": g.group,
                "eligible": g.eligible,
                "forecast_total": g.forecast_aggregate,
                "forecast_avg": g.forecast_average,
                "trend": g.trend_direction,
                "model": g.selected_model_name,
                "validation_wape": g.validation_wape,
                "reason": g.reason,
            }
            for g in result.grouped_forecasts.groups[:10]
        ]

    viz: CopilotVisualization | None = None
    if args.include_chart:
        tail = result.history[-min(40, len(result.history)) :]
        viz = CopilotVisualization(
            chart_type="line",
            title=f"Forecast: {meta.target_column} ({meta.frequency})",
            subtitle=f"Model: {sm.display_name} · WAPE {sm.metrics.wape}%",
            x_label=meta.date_column,
            y_label=meta.target_column,
            series=[
                CopilotChartSeries(
                    name="Historical",
                    x=[p.timestamp for p in tail],
                    y=[p.value for p in tail],
                    mode="lines",
                ),
                CopilotChartSeries(
                    name=f"Forecast ({sm.display_name})",
                    x=fc.timestamps,
                    y=fc.predictions,
                    mode="lines+markers",
                    dashed=True,
                ),
            ],
            value_format="currency" if currency else "number",
            currency=currency,
        )

    evidence = make_evidence(
        tool="run_forecast",
        title=f"PredictIQ Forecast: {meta.target_column}",
        metric=meta.target_column,
        date_column=meta.date_column,
        method=sm.display_name,
        result_summary=(
            f"Horizon: {meta.horizon} {meta.frequency} period(s) · "
            f"Total predicted: {fc.total_predicted:,} · "
            f"Model: {sm.display_name} (WAPE {sm.metrics.wape}%)."
            if fc.total_predicted is not None
            else f"Avg predicted: {fc.average_predicted:,} · Model: {sm.display_name}."
        ),
        values={
            "model": sm.display_name,
            "frequency": meta.frequency,
            "horizon": meta.horizon,
            "total_predicted": fc.total_predicted,
            "average_predicted": fc.average_predicted,
            "wape_pct": sm.metrics.wape,
            "validation_folds": meta.validation_folds,
        },
    )
    return ToolExecutionOutput(
        payload={
            "ok": True,
            "target_column": meta.target_column,
            "date_column": meta.date_column,
            "frequency": meta.frequency,
            "horizon": meta.horizon,
            "forecast_range": f"{meta.forecast_start} → {meta.forecast_end}",
            "selected_model": {
                "id": sm.model_id,
                "name": sm.display_name,
                "type": sm.model_type,
                "selection_reason": sm.selection_reason,
                "metrics": sm.metrics.model_dump(),
            },
            "summary": {
                "total_predicted": fc.total_predicted,
                "average_predicted": fc.average_predicted,
                "peak_period": fc.peak_period,
                "peak_value": fc.peak_value,
                "low_period": fc.low_period,
                "low_value": fc.low_value,
                "interval_type": fc.interval_type,
                "interval_note": fc.interval_note,
            },
            "predictions": [
                {
                    "period": t,
                    "predicted": p,
                    "lower_80": l8,
                    "upper_80": u8,
                }
                for t, p, l8, u8 in zip(
                    fc.timestamps[:16],
                    fc.predictions[:16],
                    fc.lower_80[:16],
                    fc.upper_80[:16],
                )
            ],
            "grouped_forecasts": grouped_summary,
            "warnings": meta.warnings[:5],
        },
        evidence=evidence,
        visualization=viz,
    )


def _handle_compare_forecast_models(
    ctx: CopilotDatasetContext, args: CompareForecastModelsArgs
) -> ToolExecutionOutput:
    cfg = _build_forecast_config(
        ctx,
        date_column=args.date_column,
        target_column=args.target_column,
        frequency=args.frequency,
        horizon=args.horizon,
        aggregation=args.aggregation,
        selection_metric=args.selection_metric,
    )
    result = _cached_run_forecast(ctx, cfg, include_grouped=False)
    if not result.model_comparison:
        return ToolExecutionOutput(
            payload={"ok": False, "error": result.suitability.reason or "No models could be evaluated."}
        )
    models = [
        {
            "model_id": m.model_id,
            "name": m.display_name,
            "type": m.model_type,
            "status": m.status,
            "selected": m.selected,
            "beats_baseline": m.beats_baseline,
            "mae": m.metrics.mae if m.metrics else None,
            "rmse": m.metrics.rmse if m.metrics else None,
            "wape": m.metrics.wape if m.metrics else None,
            "smape": m.metrics.smape if m.metrics else None,
            "runtime_ms": m.runtime_ms,
            "skip_or_error_reason": m.skip_or_error_reason,
        }
        for m in result.model_comparison
    ]
    sm = result.selected_model
    evidence = make_evidence(
        tool="compare_forecast_models",
        title="Forecast Model Comparison",
        metric=result.forecast_metadata.target_column,
        date_column=result.forecast_metadata.date_column,
        method=result.forecast_metadata.validation_strategy,
        result_summary=(
            f"Winner: {sm.display_name} (WAPE {sm.metrics.wape}%, {result.forecast_metadata.validation_folds} fold(s))."
            if sm
            else "No winning model selected."
        ),
        values={
            "selected_model": sm.display_name if sm else None,
            "wape_pct": sm.metrics.wape if sm else None,
            "folds": result.forecast_metadata.validation_folds,
        },
    )
    return ToolExecutionOutput(
        payload={
            "ok": True,
            "validation_strategy": result.forecast_metadata.validation_strategy,
            "validation_folds": result.forecast_metadata.validation_folds,
            "selection_metric": cfg.selection_metric,
            "selected_reason": sm.selection_reason if sm else None,
            "models": models,
        },
        evidence=evidence,
    )


def _handle_explain_forecast(
    ctx: CopilotDatasetContext, args: ExplainForecastArgs
) -> ToolExecutionOutput:
    cfg = _build_forecast_config(
        ctx,
        date_column=args.date_column,
        target_column=args.target_column,
        frequency=args.frequency,
        horizon=args.horizon,
        aggregation=args.aggregation,
        manual_model=args.manual_model,
    )
    result = _cached_run_forecast(ctx, cfg, include_grouped=False)
    if result.status != "success" or result.explainability is None or result.selected_model is None:
        return ToolExecutionOutput(
            payload={"ok": False, "error": result.suitability.reason or "Forecast explanation unavailable."}
        )
    exp = result.explainability
    sm = result.selected_model
    evidence = make_evidence(
        tool="explain_forecast",
        title=f"Model Explainability: {exp.display_name}",
        metric=result.forecast_metadata.target_column,
        date_column=result.forecast_metadata.date_column,
        method=exp.display_name,
        result_summary=exp.summary,
        values={
            "model_id": exp.model_id,
            "wape_pct": sm.metrics.wape,
            "mae": sm.metrics.mae,
            "folds": result.forecast_metadata.validation_folds,
        },
    )
    return ToolExecutionOutput(
        payload={
            "ok": True,
            "model": exp.display_name,
            "model_type": sm.model_type,
            "summary": exp.summary,
            "why_selected": exp.why_selected,
            "parameters": exp.components,
            "metrics": sm.metrics.model_dump(),
            "validation_strategy": result.forecast_metadata.validation_strategy,
            "validation_folds": result.forecast_metadata.validation_folds,
            "interval_note": result.forecast.interval_note if result.forecast else None,
            "feature_importance": [fi.model_dump() for fi in exp.feature_importance[:8]],
            "importance_note": exp.importance_note,
            "limitations": exp.limitations,
        },
        evidence=evidence,
    )


def _handle_simulate_scenario(
    ctx: CopilotDatasetContext, args: SimulateScenarioArgs
) -> ToolExecutionOutput:
    f_cfg = _build_forecast_config(
        ctx,
        date_column=args.date_column,
        target_column=args.target_column,
        frequency=args.frequency,
        horizon=args.horizon,
    )
    s_cfg = ScenarioConfigRequest(
        adjustment_percentage=args.adjustment_percentage,
        price_adjustment_percentage=args.price_adjustment_percentage,
        optimistic_pct=args.optimistic_pct,
        conservative_pct=args.conservative_pct,
    )
    sim = run_simulation(
        loaded=ctx.loaded,
        role_overrides=ctx.role_overrides,
        forecast_config=f_cfg,
        scenario_config=s_cfg,
    )
    if sim.status != "success":
        return ToolExecutionOutput(payload={"ok": False, "error": sim.reason or "Scenario simulation unavailable."})

    viz: CopilotVisualization | None = None
    if args.include_chart and sim.scenarios:
        viz = CopilotVisualization(
            chart_type="line",
            title=f"What-if Scenario Comparison ({sim.target_column})",
            subtitle="Arithmetic multipliers applied to baseline forecast (non-causal)",
            x_label="Forecast Period",
            y_label=sim.target_column,
            series=[
                CopilotChartSeries(
                    name=sc.label,
                    x=sim.timestamps,
                    y=sc.values,
                    mode="lines+markers",
                    dashed=(sc.name != "baseline"),
                )
                for sc in sim.scenarios
            ],
        )

    custom = next((s for s in sim.scenarios if s.name == "custom"), None)
    summary = (
        f"Custom scenario ({args.adjustment_percentage:+.1f}%): total {custom.total:,} "
        f"(Δ {custom.difference_from_baseline:+,.2f} vs baseline)."
        if custom and custom.total is not None and custom.difference_from_baseline is not None
        else f"Simulated {len(sim.scenarios)} scenario(s) on {sim.target_column}."
    )
    evidence = make_evidence(
        tool="simulate_business_scenario",
        title="What-if Scenario Simulation",
        metric=sim.target_column,
        method=sim.mode,
        result_summary=summary,
        values={
            "adjustment_pct": args.adjustment_percentage,
            "price_adjustment_pct": args.price_adjustment_percentage,
            "custom_total": custom.total if custom else None,
            "diff_from_baseline": custom.difference_from_baseline if custom else None,
        },
    )
    return ToolExecutionOutput(
        payload={
            "ok": True,
            "mode": sim.mode,
            "target_column": sim.target_column,
            "frequency": sim.frequency,
            "price_quantity_supported": sim.price_quantity_supported,
            "price_quantity_note": sim.price_quantity_note,
            "scenarios": [
                {
                    "name": sc.name,
                    "label": sc.label,
                    "adjustment_pct": sc.adjustment_percentage,
                    "price_adjustment_pct": sc.price_adjustment_percentage,
                    "total": sc.total,
                    "difference_from_baseline": sc.difference_from_baseline,
                }
                for sc in sim.scenarios
            ],
            "assumptions": sim.assumptions,
            "caveat": sim.caveat,
        },
        evidence=evidence,
        visualization=viz,
    )


def _handle_analyze_inventory(
    ctx: CopilotDatasetContext, args: AnalyzeInventoryArgs
) -> ToolExecutionOutput:
    f_cfg = _build_forecast_config(
        ctx,
        date_column=args.date_column,
        target_column=args.target_column,
        group_by=args.group_by,
    )
    assumptions: list[ProductInventoryAssumption] = []
    if args.manual_current_stock is not None and args.manual_lead_time_periods is not None:
        assumptions.append(
            ProductInventoryAssumption(
                group=args.manual_group or "Overall Series",
                current_stock=args.manual_current_stock,
                lead_time_periods=args.manual_lead_time_periods,
                safety_stock=args.safety_stock,
                reserved_stock=args.reserved_stock,
            )
        )
    i_cfg = InventoryConfigRequest(
        stock_column=args.stock_column,
        lead_time_column=args.lead_time_column,
        default_lead_time_periods=args.default_lead_time_periods,
        safety_stock=args.safety_stock,
        reserved_stock=args.reserved_stock,
        product_assumptions=assumptions,
    )
    inv = run_inventory_analysis(
        loaded=ctx.loaded,
        role_overrides=ctx.role_overrides,
        forecast_config=f_cfg,
        inventory_config=i_cfg,
    )
    if inv.status != "success":
        return ToolExecutionOutput(
            payload={"ok": False, "error": inv.reason or "Inventory intelligence unavailable."}
        )
    attention = [i for i in inv.items if i.status in {"below_lead_time_demand", "below_reorder_point"}]
    evidence = make_evidence(
        tool="analyze_inventory",
        title="Inventory Intelligence",
        metric=inv.target_column,
        method="reorder_point",
        result_summary=(
            f"Evaluated {len(inv.items)} item(s); {len(attention)} require replenishment attention."
        ),
        values={"items_evaluated": len(inv.items), "items_needing_attention": len(attention)},
    )
    return ToolExecutionOutput(
        payload={
            "ok": True,
            "target_column": inv.target_column,
            "frequency": inv.frequency,
            "items": [i.model_dump() for i in inv.items[:15]],
            "warnings": inv.warnings,
            "assumptions": inv.assumptions,
        },
        evidence=evidence,
    )


# ---------------------------------------------------------------------------
# Allowlisted Registry
# ---------------------------------------------------------------------------

TOOL_SPECS: tuple[ToolSpec, ...] = (
    ToolSpec(
        name="get_dataset_overview",
        description="Return dataset dimensions, column metadata, roles, completeness, duplicates, quality summary, and available analytical capabilities (no raw rows).",
        args_model=EmptyToolArgs,
        handler=_handle_get_dataset_overview,
    ),
    ToolSpec(
        name="list_available_columns",
        description="List exact dataset column names, inferred types, effective roles, sensitivity flags, and permitted operations.",
        args_model=ListAvailableColumnsArgs,
        handler=_handle_list_available_columns,
    ),
    ToolSpec(
        name="get_column_profile",
        description="Inspect missing count, unique count, statistics, and privacy-safe samples for a single column.",
        args_model=GetColumnProfileArgs,
        handler=_handle_get_column_profile,
    ),
    ToolSpec(
        name="describe_metric",
        description="Calculate a verified scalar statistic (sum, mean, median, min, max, std, count, or unique_count) for a dataset column.",
        args_model=DescribeMetricArgs,
        handler=_handle_describe_metric,
    ),
    ToolSpec(
        name="compare_groups",
        description="Rank and compare a numeric metric across categories (product, region, category, etc.) with optional bar or donut chart.",
        args_model=CompareGroupsArgs,
        handler=_handle_compare_groups,
    ),
    ToolSpec(
        name="compare_periods",
        description="Compare two historical time periods (e.g. latest vs previous month/quarter/year, or specified labels) with absolute and percentage change.",
        args_model=ComparePeriodsArgs,
        handler=_handle_compare_periods,
    ),
    ToolSpec(
        name="analyze_time_trend",
        description="Analyze historical time-series trends across daily, weekly, monthly, quarterly, or yearly periods with optional line chart.",
        args_model=AnalyzeTimeTrendArgs,
        handler=_handle_analyze_time_trend,
    ),
    ToolSpec(
        name="analyze_correlation",
        description="Compute pairwise Pearson or Spearman correlation coefficients between numerical columns with optional heatmap.",
        args_model=AnalyzeCorrelationArgs,
        handler=_handle_analyze_correlation,
    ),
    ToolSpec(
        name="inspect_anomalies",
        description="Detect statistical outliers in a numerical column using IQR or Modified MAD z-score with optional scatter plot.",
        args_model=InspectAnomaliesArgs,
        handler=_handle_inspect_anomalies,
    ),
    ToolSpec(
        name="run_forecast",
        description="Run the Phase 4 PredictIQ forecasting pipeline (with chronological backtesting and automatic model selection) for future predictions.",
        args_model=RunForecastToolArgs,
        handler=_handle_run_forecast,
    ),
    ToolSpec(
        name="compare_forecast_models",
        description="Compare evaluated forecasting models (Naive, Seasonal Naive, Moving Average, Exponential Smoothing, Ridge, HistGradientBoosting) using MAE, RMSE, WAPE, and sMAPE.",
        args_model=CompareForecastModelsArgs,
        handler=_handle_compare_forecast_models,
    ),
    ToolSpec(
        name="explain_forecast",
        description="Explain why a forecasting model was selected, its fitted parameters, validation accuracy, empirical intervals, feature importance, and limitations.",
        args_model=ExplainForecastArgs,
        handler=_handle_explain_forecast,
    ),
    ToolSpec(
        name="simulate_business_scenario",
        description="Run transparent non-causal What-if arithmetic scenarios (e.g. +20% demand, -15% demand, or price adjustment) against the baseline forecast.",
        args_model=SimulateScenarioArgs,
        handler=_handle_simulate_scenario,
    ),
    ToolSpec(
        name="analyze_inventory",
        description="Calculate stock coverage, lead-time demand, reorder points, and replenishment status ONLY when stock and lead-time data or user assumptions exist.",
        args_model=AnalyzeInventoryArgs,
        handler=_handle_analyze_inventory,
    ),
)

COPILOT_TOOLS: dict[str, ToolSpec] = {spec.name: spec for spec in TOOL_SPECS}


def _clean_json_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """Strip Pydantic-only metadata keys cleanly so Gemini accepts parameters_json_schema."""
    defs = schema.get("$defs", {})

    def _resolve(node: Any) -> Any:
        if isinstance(node, dict):
            if "$ref" in node:
                ref_name = node["$ref"].split("/")[-1]
                return _resolve(defs.get(ref_name, {}))
            cleaned: dict[str, Any] = {}
            for k, v in node.items():
                if k in {"$defs", "title", "additionalProperties"}:
                    continue
                cleaned[k] = _resolve(v)
            return cleaned
        if isinstance(node, list):
            return [_resolve(item) for item in node]
        return node

    out = _resolve(schema)
    if isinstance(out, dict):
        out.setdefault("type", "object")
        out.setdefault("properties", {})
    return out


def get_gemini_function_declarations() -> list[types.FunctionDeclaration]:
    """Export pure declarative FunctionDeclarations (zero Python callables exposed to SDK)."""
    declarations: list[types.FunctionDeclaration] = []
    for spec in TOOL_SPECS:
        raw_schema = spec.args_model.model_json_schema()
        cleaned_schema = _clean_json_schema(raw_schema)
        declarations.append(
            types.FunctionDeclaration(
                name=spec.name,
                description=spec.description,
                parameters_json_schema=cleaned_schema,
            )
        )
    return declarations


def list_registered_tool_names() -> list[str]:
    return [spec.name for spec in TOOL_SPECS]
