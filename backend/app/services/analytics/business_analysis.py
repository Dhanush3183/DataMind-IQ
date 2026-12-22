"""Business performance comparisons across products, regions, categories, and periods."""

from __future__ import annotations

import pandas as pd

from app.schemas.analysis import (
    BusinessAnalysisSection,
    DimensionPerformanceBlock,
    DimensionRankingItem,
    PeriodComparisonBlock,
    TimeGranularity,
)
from app.services.analytics.prepared import PreparedDataset, clean_dimension_series
from app.utils.serialization import round_safe


def _build_dimension_block(
    prepared: PreparedDataset,
    title: str,
    dimension: str,
    metric: str,
    quantity_col: str | None,
) -> DimensionPerformanceBlock | None:
    df = prepared.loaded.dataframe
    if dimension not in df.columns or metric not in prepared.numeric_series:
        return None

    dim_s = clean_dimension_series(df[dimension])
    val_s = prepared.numeric_series[metric]
    frame = pd.DataFrame({"dim": dim_s, "val": val_s})
    has_qty = bool(quantity_col and quantity_col in prepared.numeric_series and quantity_col != metric)
    if has_qty and quantity_col is not None:
        frame["qty"] = prepared.numeric_series[quantity_col]

    valid = frame.dropna(subset=["dim", "val"])
    if len(valid) == 0:
        return None

    grouped = valid.groupby("dim", sort=False)
    totals = grouped["val"].sum().sort_values(ascending=False)
    means = grouped["val"].mean()
    counts = grouped["val"].count()
    units = grouped["qty"].sum() if has_qty else None

    has_negative = bool((valid["val"] < 0).any())
    grand_total = float(totals.sum())
    allow_share = grand_total > 0 and not has_negative

    items: list[DimensionRankingItem] = []
    for label, total_val in totals.items():
        tv = float(total_val)
        items.append(
            DimensionRankingItem(
                label=str(label),
                value=round_safe(tv, 2) or 0.0,
                count=int(counts[label]),
                average=round_safe(float(means[label]), 2),
                units=round_safe(float(units[label]), 2) if units is not None else None,
                contribution_percentage=round(tv / grand_total * 100, 2) if allow_share else None,
            )
        )

    note = (
        "Contribution shares omitted because negative values/returns exist."
        if has_negative
        else None
    )
    return DimensionPerformanceBlock(
        title=title,
        dimension=dimension,
        metric=metric,
        total_categories=len(items),
        top_items=items[:8],
        bottom_items=list(reversed(items[-min(5, len(items)) :])) if len(items) > 1 else [],
        note=note,
    )


def compute_period_comparison(
    prepared: PreparedDataset,
    date_col: str | None,
    metric: str | None,
    preferred_granularity: TimeGranularity | None = None,
) -> PeriodComparisonBlock:
    """Compare the latest historical period against the immediately preceding comparable period."""
    if not date_col or date_col not in prepared.date_series:
        return PeriodComparisonBlock(
            enabled=False,
            note="No reliable date column is available for period-over-period comparison.",
        )
    if not metric or metric not in prepared.numeric_series:
        return PeriodComparisonBlock(
            enabled=False,
            note="No numeric measure selected for period comparison.",
        )

    dt_s = prepared.date_series[date_col]
    val_s = prepared.numeric_series[metric]
    valid = pd.DataFrame({"dt": dt_s, "val": val_s}).dropna()
    if len(valid) < 2:
        return PeriodComparisonBlock(
            enabled=False,
            note="At least two valid dated observations are required for period comparison.",
        )

    span_days = int((valid["dt"].max() - valid["dt"].min()).days)
    gran: TimeGranularity
    if preferred_granularity in {"monthly", "quarterly", "yearly"}:
        gran = preferred_granularity
    elif span_days >= 730:
        gran = "yearly"
    elif span_days >= 180:
        gran = "quarterly"
    elif span_days >= 35:
        gran = "monthly"
    else:
        return PeriodComparisonBlock(
            enabled=False,
            note="Historical span is shorter than two comparable monthly periods.",
        )

    freq = {"monthly": "M", "quarterly": "Q", "yearly": "Y"}[gran]
    periods = valid["dt"].dt.to_period(freq)
    grouped = valid.groupby(periods, sort=True)["val"].sum()
    if len(grouped) < 2:
        return PeriodComparisonBlock(
            enabled=False,
            granularity=gran,
            note=f"Only one {gran} period exists in the dataset.",
        )

    curr_p = grouped.index[-1]
    prev_p = grouped.index[-2]
    curr_val = float(grouped.iloc[-1])
    prev_val = float(grouped.iloc[-2])

    # Detect whether latest period is partial relative to actual observed day coverage.
    max_dt = pd.Timestamp(valid["dt"].max())
    period_end = curr_p.end_time.normalize()
    is_partial = bool(max_dt.normalize() < period_end)

    abs_change = curr_val - prev_val
    pct_change = round(abs_change / abs(prev_val) * 100, 2) if prev_val != 0 else None

    note_parts: list[str] = []
    if curr_p.ordinal - prev_p.ordinal > 1:
        note_parts.append(
            f"Note: there is a gap between {prev_p} and {curr_p} (adjacent calendar period had no records)."
        )
    if is_partial:
        note_parts.append(
            f"Latest period ({curr_p}) is partial — observations end on {max_dt.strftime('%Y-%m-%d')}."
        )
    if prev_val == 0:
        note_parts.append(
            f"Percentage change omitted because previous period ({prev_p}) equals 0."
        )

    return PeriodComparisonBlock(
        enabled=True,
        granularity=gran,
        current_period=str(curr_p),
        previous_period=str(prev_p),
        current_value=round_safe(curr_val, 2),
        previous_value=round_safe(prev_val, 2),
        absolute_change=round_safe(abs_change, 2),
        percentage_change=pct_change,
        is_partial=is_partial,
        note=" ".join(note_parts) if note_parts else None,
    )


def compute_business_analysis(
    prepared: PreparedDataset,
    primary_metric: str | None,
    group_by: str | None,
    secondary_group_by: str | None,
    quantity_col: str | None,
    date_col: str | None,
    preferred_granularity: TimeGranularity | None = None,
) -> BusinessAnalysisSection:
    """Compute product, regional, category, primary dimension, and period comparisons."""
    if not primary_metric or primary_metric not in prepared.numeric_series:
        return BusinessAnalysisSection(
            enabled=False,
            reason="No numeric measure is available for business performance analysis.",
        )

    product_block = (
        _build_dimension_block(prepared, "Product Performance", prepared.product_col, primary_metric, quantity_col)
        if prepared.product_col
        else None
    )
    regional_block = (
        _build_dimension_block(prepared, "Regional Performance", prepared.region_col, primary_metric, quantity_col)
        if prepared.region_col
        else None
    )
    category_block = (
        _build_dimension_block(prepared, "Category Performance", prepared.category_col, primary_metric, quantity_col)
        if prepared.category_col
        else None
    )

    primary_dim_block = None
    if group_by and group_by not in {prepared.product_col, prepared.region_col, prepared.category_col}:
        primary_dim_block = _build_dimension_block(
            prepared, f"Performance by {group_by}", group_by, primary_metric, quantity_col
        )

    period_comp = compute_period_comparison(
        prepared, date_col=date_col, metric=primary_metric, preferred_granularity=preferred_granularity
    )

    excluded_missing = int(prepared.numeric_series[primary_metric].isna().sum())
    excluded_note = (
        f"{excluded_missing:,} row(s) with missing or non-numeric '{primary_metric}' values were excluded from totals."
        if excluded_missing > 0
        else None
    )

    has_any = any([product_block, regional_block, category_block, primary_dim_block, period_comp.enabled])
    return BusinessAnalysisSection(
        enabled=has_any,
        reason=None if has_any else "No suitable dimensions or dates exist for performance comparisons.",
        primary_metric=primary_metric,
        grouping_column=group_by,
        secondary_grouping_column=secondary_group_by,
        product_performance=product_block,
        regional_performance=regional_block,
        category_performance=category_block,
        primary_dimension_performance=primary_dim_block,
        period_comparison=period_comp if period_comp.enabled or period_comp.note else None,
        excluded_records_note=excluded_note,
    )
