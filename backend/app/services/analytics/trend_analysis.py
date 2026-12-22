"""Historical time-series trend analysis (strictly no forecasting or future dates)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from app.schemas.analysis import (
    AggregationMethod,
    TimeGranularity,
    TrendAnalysisSection,
    TrendDirection,
    TrendPoint,
    TrendSummary,
)
from app.services.analytics.prepared import PreparedDataset
from app.utils.serialization import round_safe

_PERIOD_FREQ: dict[TimeGranularity, str] = {
    "daily": "D",
    "weekly": "W",
    "monthly": "M",
    "quarterly": "Q",
    "yearly": "Y",
}
_POP_LABEL: dict[TimeGranularity, str] = {
    "daily": "Day-over-day",
    "weekly": "Week-over-week",
    "monthly": "Month-over-month",
    "quarterly": "Quarter-over-quarter",
    "yearly": "Year-over-year",
}
_MAX_GAP_PERIODS = 400
_MAX_CHART_POINTS = 250


def _format_period(period: pd.Period, granularity: TimeGranularity) -> str:
    if granularity == "daily":
        return period.start_time.strftime("%Y-%m-%d")
    if granularity == "weekly":
        return period.start_time.strftime("%Y-%m-%d")
    if granularity == "monthly":
        return period.strftime("%Y-%m")
    if granularity == "quarterly":
        return f"{period.year}-Q{period.quarter}"
    return str(period.year)


def _available_granularities(span_days: int, distinct_dates: int) -> list[TimeGranularity]:
    options: list[TimeGranularity] = []
    if distinct_dates >= 2:
        options.append("daily")
    if span_days >= 14:
        options.append("weekly")
    if span_days >= 35:
        options.append("monthly")
    if span_days >= 180:
        options.append("quarterly")
    if span_days >= 400:
        options.append("yearly")
    return options or ["daily"]


def _choose_default_granularity(span_days: int, available: list[TimeGranularity]) -> TimeGranularity:
    if span_days >= 1095 and "quarterly" in available:
        return "quarterly"
    if span_days >= 60 and "monthly" in available:
        return "monthly"
    if span_days >= 21 and "weekly" in available:
        return "weekly"
    return available[0]


def _detect_period_anomalies(values: list[float]) -> set[int]:
    """Identify unusual historical aggregated periods via IQR when >= 6 periods exist."""
    if len(values) < 6:
        return set()
    arr = np.asarray(values, dtype=float)
    q1 = float(np.quantile(arr, 0.25))
    q3 = float(np.quantile(arr, 0.75))
    iqr = q3 - q1
    if iqr <= 0:
        return set()
    low = q1 - 1.5 * iqr
    high = q3 + 1.5 * iqr
    return {i for i, v in enumerate(values) if v < low or v > high}


def _aggregate_period_values(grouped: pd.core.groupby.SeriesGroupBy, agg: AggregationMethod) -> pd.Series:
    if agg == "sum":
        return grouped.sum()
    if agg == "mean":
        return grouped.mean()
    if agg == "median":
        return grouped.median()
    return grouped.count()


def compute_trend_analysis(
    prepared: PreparedDataset,
    date_col: str | None,
    metric: str | None,
    aggregation: AggregationMethod = "sum",
    requested_granularity: TimeGranularity | None = None,
) -> TrendAnalysisSection:
    """Aggregate historical observations chronologically without fabricating missing periods."""
    available_date_cols = [opt.name for opt in prepared.options.date_columns]

    if not date_col or date_col not in prepared.date_series:
        return TrendAnalysisSection(
            enabled=False,
            reason="No reliable date column is available for historical trend analysis.",
            available_date_columns=available_date_cols,
        )

    dt_series = prepared.date_series[date_col]
    if aggregation == "count" or not metric or metric not in prepared.numeric_series:
        # Count records per period cleanly even if no numeric measure is selected.
        effective_metric = metric if (metric and metric in prepared.numeric_series) else None
        effective_agg: AggregationMethod = "count"
        valid = pd.DataFrame({"dt": dt_series}).dropna()
        valid["val"] = 1.0
        excluded_rows = int(len(dt_series) - len(valid))
    else:
        effective_metric = metric
        effective_agg = aggregation
        val_series = prepared.numeric_series[metric]
        valid = pd.DataFrame({"dt": dt_series, "val": val_series}).dropna()
        excluded_rows = int(len(dt_series) - len(valid))

    if len(valid) < 2:
        return TrendAnalysisSection(
            enabled=False,
            reason=f"At least 2 valid observations are required to build a historical trend for '{date_col}'.",
            date_column=date_col,
            metric=effective_metric,
            aggregation=effective_agg,
            available_date_columns=available_date_cols,
        )

    valid = valid.sort_values("dt")
    min_dt = pd.Timestamp(valid["dt"].min())
    max_dt = pd.Timestamp(valid["dt"].max())
    span_days = int((max_dt - min_dt).days)
    distinct_dates = int(valid["dt"].dt.normalize().nunique())

    available_grans = _available_granularities(span_days, distinct_dates)
    granularity = (
        requested_granularity
        if requested_granularity in available_grans
        else _choose_default_granularity(span_days, available_grans)
    )
    freq = _PERIOD_FREQ[granularity]

    periods = valid["dt"].dt.to_period(freq)
    grouped = valid.groupby(periods, sort=True)["val"]
    agg_values = _aggregate_period_values(grouped, effective_agg)
    counts = grouped.count()

    observed_periods = list(agg_values.index)
    full_range = pd.period_range(start=observed_periods[0], end=observed_periods[-1], freq=freq)

    # Preserve transparent missing calendar periods when gap span is compact.
    if len(full_range) <= _MAX_GAP_PERIODS:
        timeline = list(full_range)
    else:
        timeline = observed_periods

    observed_vals = [float(agg_values[p]) for p in observed_periods]
    anom_indices_obs = _detect_period_anomalies(observed_vals)
    anom_periods = {observed_periods[i] for i in anom_indices_obs}

    points: list[TrendPoint] = []
    missing_period_count = 0
    for p in timeline:
        is_partial = bool(p == observed_periods[-1] and max_dt.normalize() < p.end_time.normalize() and granularity != "daily")
        if p in agg_values.index:
            points.append(
                TrendPoint(
                    period=_format_period(p, granularity),
                    value=round_safe(float(agg_values[p]), 4),
                    count=int(counts[p]),
                    is_missing_period=False,
                    is_partial_period=is_partial,
                    is_anomaly=(p in anom_periods),
                )
            )
        else:
            missing_period_count += 1
            points.append(
                TrendPoint(
                    period=_format_period(p, granularity),
                    value=None,
                    count=0,
                    is_missing_period=True,
                )
            )

    # Summary strictly calculated from ALL observed periods (never truncated by chart downsampling).
    first_p, last_p = observed_periods[0], observed_periods[-1]
    first_val, last_val = observed_vals[0], observed_vals[-1]
    abs_change = last_val - first_val
    pct_change = round(abs_change / abs(first_val) * 100, 2) if first_val != 0 else None

    max_idx = int(np.argmax(observed_vals))
    min_idx = int(np.argmin(observed_vals))
    avg_val = float(np.mean(observed_vals))

    declining_count = sum(
        1 for i in range(1, len(observed_vals)) if observed_vals[i] < observed_vals[i - 1]
    )

    direction: TrendDirection = "insufficient_data"
    if len(observed_vals) >= 2:
        if pct_change is not None:
            if pct_change > 2.0:
                direction = "upward"
            elif pct_change < -2.0:
                direction = "downward"
            else:
                direction = "flat"
        elif abs_change > 0:
            direction = "upward"
        elif abs_change < 0:
            direction = "downward"
        else:
            direction = "flat"

    # Period-over-period change (latest vs previous observed period).
    pop_label: str | None = None
    pop_change_pct: float | None = None
    pop_note: str | None = None
    if len(observed_periods) >= 2:
        prev_p = observed_periods[-2]
        prev_val = observed_vals[-2]
        pop_label = f"{_POP_LABEL[granularity]} ({_format_period(prev_p, granularity)} → {_format_period(last_p, granularity)})"
        if prev_val != 0:
            pop_change_pct = round((last_val - prev_val) / abs(prev_val) * 100, 2)
        else:
            pop_note = "Percentage change omitted because previous period equals 0."
        if last_p.ordinal - prev_p.ordinal > 1:
            gap_msg = "Adjacent calendar period had no observations."
            pop_note = f"{pop_note} {gap_msg}".strip() if pop_note else gap_msg
        if points and points[-1].is_partial_period:
            partial_msg = f"Latest period ends on {max_dt.strftime('%Y-%m-%d')} (partial)."
            pop_note = f"{pop_note} {partial_msg}".strip() if pop_note else partial_msg

    # Downsample chart array cleanly if huge (calculations remain 100% full-resolution).
    downsampled = False
    chart_points = points
    if len(points) > _MAX_CHART_POINTS:
        step = max(1, int(np.ceil(len(points) / _MAX_CHART_POINTS)))
        chart_points = points[::step]
        if chart_points[-1].period != points[-1].period:
            chart_points.append(points[-1])
        downsampled = True

    ambiguity_warning = (
        f"Date order in '{date_col}' is ambiguous (DD/MM vs MM/DD). Verify period groupings against the source file."
        if prepared.date_ambiguous.get(date_col, False)
        else None
    )
    excluded_note = (
        f"{excluded_rows:,} row(s) excluded due to missing/invalid date or metric values."
        if excluded_rows > 0
        else None
    )

    return TrendAnalysisSection(
        enabled=True,
        date_column=date_col,
        metric=effective_metric,
        aggregation=effective_agg,
        granularity=granularity,
        available_granularities=available_grans,
        available_date_columns=available_date_cols,
        data=chart_points,
        downsampled=downsampled,
        summary=TrendSummary(
            first_period=_format_period(first_p, granularity),
            first_value=round_safe(first_val, 4),
            last_period=_format_period(last_p, granularity),
            last_value=round_safe(last_val, 4),
            absolute_change=round_safe(abs_change, 4),
            percentage_change=pct_change,
            highest_period=_format_period(observed_periods[max_idx], granularity),
            highest_value=round_safe(observed_vals[max_idx], 4),
            lowest_period=_format_period(observed_periods[min_idx], granularity),
            lowest_value=round_safe(observed_vals[min_idx], 4),
            average_period_value=round_safe(avg_val, 4),
            valid_period_count=len(observed_periods),
            missing_period_count=missing_period_count,
            trend_direction=direction,
            declining_periods_count=declining_count,
            pop_label=pop_label,
            pop_change_pct=pop_change_pct,
            pop_note=pop_note,
        ),
        historical_anomalies_count=len(anom_periods),
        excluded_rows_note=excluded_note,
        ambiguity_warning=ambiguity_warning,
    )
