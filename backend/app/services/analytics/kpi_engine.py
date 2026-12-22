"""Adaptive generic and sales-specific KPI engine (strictly evidence-gated)."""

from __future__ import annotations

import pandas as pd

from app.schemas.analysis import KPICardItem, PeriodComparisonBlock
from app.services.analytics.prepared import PreparedDataset
from app.utils.serialization import is_missing_cell, round_safe


def _distinct_valid_ids(series: pd.Series) -> tuple[int, int]:
    """Return ``(distinct_non_missing_count, non_missing_count)`` for an ID column."""
    cleaned = [
        str(v).strip()
        for v in series.tolist()
        if not is_missing_cell(v)
    ]
    return len(set(cleaned)), len(cleaned)


def compute_kpis(
    prepared: PreparedDataset,
    primary_metric: str | None,
    secondary_metric: str | None,
    quantity_col: str | None,
    identifier_col: str | None,
    date_col: str | None,
    period_comparison: PeriodComparisonBlock | None,
) -> list[KPICardItem]:
    """Calculate generic KPIs and strictly justified sales KPIs without fabricated metrics."""
    df = prepared.loaded.dataframe
    row_count = int(len(df))
    kpis: list[KPICardItem] = []

    currency = prepared.currency
    rev_col = prepared.revenue_col
    qty_col = quantity_col if (quantity_col and quantity_col in prepared.numeric_series) else prepared.quantity_col
    order_col = identifier_col if (identifier_col and identifier_col in df.columns) else prepared.order_id_col

    # Always include Total Records (explicitly NOT labeled "Orders").
    kpis.append(
        KPICardItem(
            id="total_records",
            name="Total Records",
            category="generic",
            value=row_count,
            format_hint="number",
            explanation="Total data rows parsed from the uploaded dataset (excluding the header row).",
            data_coverage=f"{prepared.loaded.file_type.upper()} · {int(len(prepared.loaded.headers))} columns",
        )
    )

    # Sales-specific KPIs ONLY when genuine columns support each calculation.
    if rev_col and rev_col in prepared.numeric_series:
        rev_s = prepared.numeric_series[rev_col]
        valid_rev = rev_s.dropna()
        if len(valid_rev) > 0:
            total_rev = float(valid_rev.sum())
            avg_rev = float(valid_rev.mean())
            neg_count = int((valid_rev < 0).sum())
            excluded_cnt = row_count - int(len(valid_rev))
            coverage = f"{len(valid_rev):,} of {row_count:,} rows valid"
            if excluded_cnt > 0:
                coverage += f" ({excluded_cnt:,} missing/invalid excluded)"
            if neg_count > 0:
                coverage += f" · includes {neg_count:,} negative/return value(s)"

            kpis.append(
                KPICardItem(
                    id="total_revenue",
                    name=f"Total Revenue ({rev_col})",
                    category="sales",
                    value=round_safe(total_rev, 2),
                    unit=currency,
                    format_hint="currency" if currency else "number",
                    comparison_label=(
                        f"vs {period_comparison.previous_period}"
                        if (period_comparison and period_comparison.enabled and primary_metric == rev_col)
                        else None
                    ),
                    comparison_change_pct=(
                        period_comparison.percentage_change
                        if (period_comparison and period_comparison.enabled and primary_metric == rev_col)
                        else None
                    ),
                    comparison_is_partial=(
                        period_comparison.is_partial
                        if (period_comparison and period_comparison.enabled and primary_metric == rev_col)
                        else False
                    ),
                    explanation=f"Sum of valid numeric entries in '{rev_col}'. Negative values/returns are preserved.",
                    data_coverage=coverage,
                )
            )

            kpis.append(
                KPICardItem(
                    id="avg_selling_value",
                    name=f"Average Record Value ({rev_col})",
                    category="sales",
                    value=round_safe(avg_rev, 2),
                    unit=currency,
                    format_hint="currency" if currency else "number",
                    explanation=f"Arithmetic mean of valid values in '{rev_col}' (record-level, distinct from AOV).",
                    data_coverage=f"{len(valid_rev):,} valid values",
                )
            )

    if qty_col and qty_col in prepared.numeric_series:
        qty_s = prepared.numeric_series[qty_col].dropna()
        if len(qty_s) > 0:
            excluded_cnt = row_count - int(len(qty_s))
            kpis.append(
                KPICardItem(
                    id="total_units_sold",
                    name=f"Total Units ({qty_col})",
                    category="sales" if prepared.dataset_mode == "sales_transactional" else "generic",
                    value=round_safe(float(qty_s.sum()), 2),
                    format_hint="number",
                    explanation=f"Sum of valid numeric values in '{qty_col}'.",
                    data_coverage=(
                        f"{len(qty_s):,} of {row_count:,} rows valid"
                        + (f" ({excluded_cnt:,} excluded)" if excluded_cnt > 0 else "")
                    ),
                )
            )

    # Distinct order count ONLY when an order/invoice/transaction ID column exists.
    if order_col and order_col in df.columns and prepared.order_id_col is not None and order_col == prepared.order_id_col:
        distinct_orders, valid_order_rows = _distinct_valid_ids(df[order_col])
        if distinct_orders > 0:
            kpis.append(
                KPICardItem(
                    id="number_of_orders",
                    name=f"Distinct Orders ({order_col})",
                    category="sales",
                    value=distinct_orders,
                    format_hint="number",
                    explanation=f"Count of unique non-empty identifiers in '{order_col}' (distinct from row count).",
                    data_coverage=f"{valid_order_rows:,} rows with valid order ID",
                )
            )

            # Average Order Value ONLY when matched with a genuine revenue column.
            if rev_col and rev_col in prepared.numeric_series:
                rev_s = prepared.numeric_series[rev_col]
                id_s = df[order_col]
                matched_rev = 0.0
                matched_ids: set[str] = set()
                matched_rows = 0
                for oid, rv in zip(id_s.tolist(), rev_s.tolist()):
                    if is_missing_cell(oid) or pd.isna(rv):
                        continue
                    matched_ids.add(str(oid).strip())
                    matched_rev += float(rv)
                    matched_rows += 1
                if matched_ids:
                    aov = matched_rev / len(matched_ids)
                    kpis.append(
                        KPICardItem(
                            id="average_order_value",
                            name="Average Order Value",
                            category="sales",
                            value=round_safe(aov, 2),
                            unit=currency,
                            format_hint="currency" if currency else "number",
                            explanation=(
                                f"Matched '{rev_col}' total divided by distinct valid '{order_col}' values."
                            ),
                            data_coverage=f"{len(matched_ids):,} orders across {matched_rows:,} matched rows",
                        )
                    )

    # Generic primary measure KPIs when not already emitted as revenue/units.
    if primary_metric and primary_metric in prepared.numeric_series and primary_metric not in {rev_col, qty_col}:
        pm_s = prepared.numeric_series[primary_metric].dropna()
        if len(pm_s) > 0:
            is_curr = bool(currency)
            kpis.append(
                KPICardItem(
                    id="primary_metric_mean",
                    name=f"Average {primary_metric}",
                    category="generic",
                    value=round_safe(float(pm_s.mean()), 2),
                    unit=currency if is_curr else None,
                    format_hint="currency" if is_curr else "number",
                    explanation=f"Mean across valid numeric values in '{primary_metric}'.",
                    data_coverage=f"{len(pm_s):,} of {row_count:,} rows valid",
                )
            )
            kpis.append(
                KPICardItem(
                    id="primary_metric_median",
                    name=f"Median {primary_metric}",
                    category="generic",
                    value=round_safe(float(pm_s.median()), 2),
                    unit=currency if is_curr else None,
                    format_hint="currency" if is_curr else "number",
                    explanation=f"50th percentile of valid values in '{primary_metric}' (robust to outliers).",
                    data_coverage=f"{len(pm_s):,} valid values",
                )
            )
            kpis.append(
                KPICardItem(
                    id="primary_metric_range",
                    name=f"Total {primary_metric}",
                    category="generic",
                    value=round_safe(float(pm_s.sum()), 2),
                    unit=currency if is_curr else None,
                    format_hint="currency" if is_curr else "number",
                    comparison_label=(
                        f"vs {period_comparison.previous_period}"
                        if (period_comparison and period_comparison.enabled)
                        else None
                    ),
                    comparison_change_pct=(
                        period_comparison.percentage_change
                        if (period_comparison and period_comparison.enabled)
                        else None
                    ),
                    comparison_is_partial=(
                        period_comparison.is_partial
                        if (period_comparison and period_comparison.enabled)
                        else False
                    ),
                    explanation=f"Sum of valid numeric observations in '{primary_metric}'.",
                    data_coverage=f"Min {round_safe(float(pm_s.min()), 2):,} · Max {round_safe(float(pm_s.max()), 2):,}",
                )
            )

    # Secondary measure generic summary if helpful and not already covered.
    if (
        secondary_metric
        and secondary_metric in prepared.numeric_series
        and secondary_metric not in {primary_metric, rev_col, qty_col}
    ):
        sm_s = prepared.numeric_series[secondary_metric].dropna()
        if len(sm_s) > 0:
            kpis.append(
                KPICardItem(
                    id="secondary_metric_mean",
                    name=f"Average {secondary_metric}",
                    category="generic",
                    value=round_safe(float(sm_s.mean()), 2),
                    format_hint="number",
                    explanation=f"Mean across valid numeric values in '{secondary_metric}'.",
                    data_coverage=f"{len(sm_s):,} valid values",
                )
            )

    # Generic unique identifier count if different from order_id.
    if identifier_col and identifier_col in df.columns and identifier_col != prepared.order_id_col:
        distinct_ents, valid_ent_rows = _distinct_valid_ids(df[identifier_col])
        if distinct_ents > 0:
            kpis.append(
                KPICardItem(
                    id="unique_entities",
                    name=f"Unique {identifier_col}",
                    category="generic",
                    value=distinct_ents,
                    format_hint="number",
                    explanation=f"Count of unique non-empty values in '{identifier_col}'.",
                    data_coverage=f"{valid_ent_rows:,} non-empty rows",
                )
            )

    # Date coverage KPI when reliable date column exists.
    if date_col and date_col in prepared.date_series:
        dt_s = prepared.date_series[date_col].dropna()
        if len(dt_s) >= 2:
            earliest = pd.Timestamp(dt_s.min()).strftime("%Y-%m-%d")
            latest = pd.Timestamp(dt_s.max()).strftime("%Y-%m-%d")
            span = int((dt_s.max() - dt_s.min()).days)
            kpis.append(
                KPICardItem(
                    id="date_coverage",
                    name="Date Coverage",
                    category="generic",
                    value=f"{earliest} → {latest}",
                    format_hint="date_range",
                    explanation=f"Historical time span observed in '{date_col}'.",
                    data_coverage=f"{span:,} days · {len(dt_s):,} valid dates",
                )
            )

    # Overall data completeness KPI (always relevant).
    kpis.append(
        KPICardItem(
            id="completeness",
            name="Data Completeness",
            category="generic",
            value=prepared.completeness_percentage,
            unit="%",
            format_hint="percentage",
            explanation="Share of non-missing cells across the entire dataset.",
            data_coverage=f"{prepared.missing_cell_count:,} missing cells",
        )
    )

    return kpis
