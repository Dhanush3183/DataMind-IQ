"""Category and dimension aggregation analysis."""

from __future__ import annotations

import pandas as pd

from app.schemas.analysis import (
    AggregationMethod,
    CategoryAnalysisSection,
    CategoryRankingRow,
)
from app.services.analytics.prepared import PreparedDataset, clean_dimension_series
from app.utils.serialization import round_safe


def _aggregate_series(grouped: pd.core.groupby.SeriesGroupBy, agg: AggregationMethod) -> pd.Series:
    if agg == "sum":
        return grouped.sum()
    if agg == "mean":
        return grouped.mean()
    if agg == "median":
        return grouped.median()
    return grouped.count()


def compute_category_analysis(
    prepared: PreparedDataset,
    dimension: str | None,
    metric: str | None,
    aggregation: AggregationMethod = "sum",
    top_n: int = 10,
) -> CategoryAnalysisSection:
    """Rank categories by selected metric/aggregation without mixing missing categories."""
    available_dims = [opt.name for opt in prepared.options.dimension_columns]
    available_metrics = [opt.name for opt in prepared.options.numeric_columns]

    if not dimension or dimension not in prepared.loaded.dataframe.columns:
        return CategoryAnalysisSection(
            enabled=False,
            reason="No suitable categorical dimension column is available for category comparison.",
            available_dimensions=available_dims,
            available_metrics=available_metrics,
        )

    dim_series = clean_dimension_series(prepared.loaded.dataframe[dimension])
    missing_mask = dim_series.isna()
    missing_cat_count = int(missing_mask.sum())

    # Allow count-based breakdown even when no numeric metric exists.
    if not metric or metric not in prepared.numeric_series:
        effective_agg: AggregationMethod = "count"
        valid_df = pd.DataFrame({"dim": dim_series[~missing_mask]})
        if len(valid_df) == 0:
            return CategoryAnalysisSection(
                enabled=False,
                reason=f"Column '{dimension}' has no non-empty category values.",
                dimension=dimension,
                available_dimensions=available_dims,
                available_metrics=available_metrics,
            )
        vc = valid_df["dim"].value_counts()
        total_val = float(vc.sum())
        all_rows = [
            CategoryRankingRow(
                rank=idx + 1,
                label=str(lbl),
                total=None,
                average=None,
                median=None,
                count=int(cnt),
                metric_value=float(cnt),
                contribution_percentage=round(float(cnt) / total_val * 100, 2) if total_val > 0 else None,
            )
            for idx, (lbl, cnt) in enumerate(vc.items())
        ]
        missing_metric_total = float(missing_cat_count) if missing_cat_count > 0 else None
        note = "No numeric measure selected; showing record counts per category."
        effective_metric = None
    else:
        effective_agg = aggregation
        effective_metric = metric
        metric_series = prepared.numeric_series[metric]
        combined = pd.DataFrame({"dim": dim_series, "val": metric_series})

        missing_metric_valid = combined.loc[missing_mask, "val"].dropna()
        missing_metric_total = (
            round_safe(float(missing_metric_valid.sum()), 2)
            if len(missing_metric_valid) > 0
            else None
        )

        valid_df = combined.loc[~missing_mask & combined["val"].notna()]
        if len(valid_df) == 0:
            return CategoryAnalysisSection(
                enabled=False,
                reason=f"No valid paired records exist for dimension '{dimension}' and metric '{metric}'.",
                dimension=dimension,
                metric=metric,
                available_dimensions=available_dims,
                available_metrics=available_metrics,
            )

        grouped = valid_df.groupby("dim", sort=False)["val"]
        agg_s = _aggregate_series(grouped, effective_agg).sort_values(ascending=False)
        sums = grouped.sum()
        means = grouped.mean()
        medians = grouped.median()
        counts = grouped.count()

        # Contribution share only makes sense for additive sum/count with strictly positive total.
        can_share = effective_agg in {"sum", "count"}
        has_negative = bool((valid_df["val"] < 0).any())
        denom = float(agg_s.sum()) if can_share else 0.0
        show_share = can_share and denom > 0 and not has_negative

        all_rows = []
        for idx, (lbl, metric_val) in enumerate(agg_s.items()):
            mv = float(metric_val)
            all_rows.append(
                CategoryRankingRow(
                    rank=idx + 1,
                    label=str(lbl),
                    total=round_safe(float(sums[lbl]), 2),
                    average=round_safe(float(means[lbl]), 2),
                    median=round_safe(float(medians[lbl]), 2),
                    count=int(counts[lbl]),
                    metric_value=round_safe(mv, 2) or 0.0,
                    contribution_percentage=round(mv / denom * 100, 2) if show_share else None,
                )
            )

        note_parts: list[str] = []
        excluded_missing_metric = int((~missing_mask & combined["val"].isna()).sum())
        if excluded_missing_metric > 0:
            note_parts.append(
                f"{excluded_missing_metric:,} row(s) excluded because '{metric}' was missing or non-numeric."
            )
        if has_negative and can_share:
            note_parts.append(
                "Percentage contribution omitted because negative values/returns are present."
            )
        elif not can_share:
            note_parts.append(
                f"Contribution percentages apply only to Sum or Count aggregations (currently {effective_agg})."
            )
        note = " ".join(note_parts) if note_parts else None

    total_categories = len(all_rows)
    high_cardinality = total_categories > 50
    safe_top_n = max(3, min(15, top_n))

    top_rows = all_rows[:safe_top_n]
    bottom_rows = (
        list(reversed(all_rows[-min(5, total_categories) :]))
        if total_categories > 1
        else []
    )

    chart_rows = list(top_rows)
    other_bucket_value: float | None = None
    other_bucket_count = 0
    if total_categories > safe_top_n:
        remainder = all_rows[safe_top_n:]
        other_bucket_count = sum(r.count for r in remainder)
        if effective_agg in {"sum", "count"}:
            other_total = sum(r.metric_value for r in remainder)
            other_bucket_value = round_safe(other_total, 2)
            # Compute Other contribution share when valid.
            full_total = sum(r.metric_value for r in all_rows)
            other_share = (
                round(other_total / full_total * 100, 2)
                if full_total > 0 and all(r.contribution_percentage is not None for r in top_rows)
                else None
            )
            chart_rows.append(
                CategoryRankingRow(
                    rank=safe_top_n + 1,
                    label=f"Other ({len(remainder)} categories)",
                    total=round_safe(other_total, 2) if effective_agg == "sum" else None,
                    average=None,
                    median=None,
                    count=other_bucket_count,
                    metric_value=round_safe(other_total, 2) or 0.0,
                    contribution_percentage=other_share,
                )
            )

    return CategoryAnalysisSection(
        enabled=True,
        dimension=dimension,
        metric=effective_metric,
        aggregation=effective_agg,
        top_n=safe_top_n,
        total_categories=total_categories,
        high_cardinality_warning=high_cardinality,
        missing_category_count=missing_cat_count,
        missing_category_metric_total=missing_metric_total,
        top_categories=top_rows,
        bottom_categories=bottom_rows,
        chart_categories=chart_rows,
        other_bucket_value=other_bucket_value,
        other_bucket_count=other_bucket_count,
        available_dimensions=available_dims,
        available_metrics=available_metrics,
        note=note,
    )
