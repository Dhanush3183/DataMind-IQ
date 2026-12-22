"""Exploratory descriptive statistics for numeric, categorical, and date columns."""

from __future__ import annotations

import math
from collections import Counter

import numpy as np
import pandas as pd

from app.schemas.analysis import (
    CategoricalDescriptiveStat,
    CategoryFrequencyEntry,
    DatasetLevelSummary,
    DateDescriptiveStat,
    DatePeriodCount,
    DescriptiveStatisticsSection,
    HistogramBin,
    NumericDescriptiveStat,
)
from app.services.analytics.prepared import PreparedDataset, clean_dimension_series
from app.utils.serialization import round_safe


def _build_histogram(values: np.ndarray, max_bins: int = 16) -> list[HistogramBin]:
    if len(values) < 2:
        return []
    if float(np.min(values)) == float(np.max(values)):
        return []
    bin_count = min(max_bins, max(5, int(math.sqrt(len(values)))))
    counts, edges = np.histogram(values, bins=bin_count)
    bins: list[HistogramBin] = []
    for idx, count in enumerate(counts):
        start = float(edges[idx])
        end = float(edges[idx + 1])
        bins.append(
            HistogramBin(
                label=f"{start:,.2f} – {end:,.2f}",
                start=round_safe(start, 4) or 0.0,
                end=round_safe(end, 4) or 0.0,
                count=int(count),
            )
        )
    return bins


def compute_dataset_summary(prepared: PreparedDataset) -> DatasetLevelSummary:
    df = prepared.loaded.dataframe
    row_count = int(len(df))
    col_count = int(len(prepared.loaded.headers))

    type_counts: Counter[str] = Counter()
    for det in prepared.detections.values():
        type_counts[det.inferred_type] += 1

    total_numeric_values = sum(
        int(series.notna().sum())
        for name, series in prepared.numeric_series.items()
        if prepared.effective_roles.get(name) != "identifier"
    )

    return DatasetLevelSummary(
        total_rows=row_count,
        total_columns=col_count,
        numeric_column_count=type_counts["numeric"],
        categorical_column_count=type_counts["categorical"],
        date_column_count=type_counts["datetime"],
        text_column_count=type_counts["text"],
        boolean_column_count=type_counts["boolean"],
        identifier_column_count=type_counts["identifier"],
        mixed_column_count=type_counts["mixed"],
        empty_column_count=type_counts["empty"],
        missing_cell_count=prepared.missing_cell_count,
        duplicate_row_count=prepared.duplicate_row_count,
        unique_record_count=max(0, row_count - prepared.duplicate_row_count),
        completeness_percentage=prepared.completeness_percentage,
        total_numeric_values=total_numeric_values,
    )


def compute_descriptive_statistics(prepared: PreparedDataset) -> DescriptiveStatisticsSection:
    df = prepared.loaded.dataframe
    numeric_stats: list[NumericDescriptiveStat] = []
    categorical_stats: list[CategoricalDescriptiveStat] = []
    date_stats: list[DateDescriptiveStat] = []

    # 1. Numeric descriptive stats (skip identifiers & ignored columns).
    for opt in prepared.options.numeric_columns:
        col_name = opt.name
        series = prepared.numeric_series[col_name]
        valid = series.dropna()
        count = int(len(valid))
        missing = prepared.column_missing_counts[col_name]
        excluded = prepared.numeric_invalid_counts.get(col_name, 0)
        as_str = prepared.numeric_stored_as_string.get(col_name, False)

        if count == 0:
            numeric_stats.append(
                NumericDescriptiveStat(
                    column=col_name,
                    role=prepared.effective_roles[col_name],
                    count=0,
                    missing_count=missing,
                    excluded_non_numeric_count=excluded,
                    stored_as_string=as_str,
                    is_constant=False,
                )
            )
            continue

        arr = valid.to_numpy(dtype=float)
        min_v = float(np.min(arr))
        max_v = float(np.max(arr))
        is_constant = bool(min_v == max_v)
        q1 = float(np.quantile(arr, 0.25))
        q3 = float(np.quantile(arr, 0.75))
        iqr = q3 - q1
        std_val = float(np.std(arr, ddof=1)) if count >= 2 else None
        var_val = float(np.var(arr, ddof=1)) if count >= 2 else None
        skew_val: float | None = None
        if count >= 3 and std_val is not None and std_val > 0:
            raw_skew = float(valid.skew())
            skew_val = round_safe(raw_skew, 4)

        numeric_stats.append(
            NumericDescriptiveStat(
                column=col_name,
                role=prepared.effective_roles[col_name],
                count=count,
                missing_count=missing,
                excluded_non_numeric_count=excluded,
                stored_as_string=as_str,
                is_constant=is_constant,
                mean=round_safe(float(np.mean(arr)), 4),
                median=round_safe(float(np.median(arr)), 4),
                std_dev=round_safe(std_val, 4),
                variance=round_safe(var_val, 4),
                minimum=round_safe(min_v, 4),
                maximum=round_safe(max_v, 4),
                q1=round_safe(q1, 4),
                q3=round_safe(q3, 4),
                iqr=round_safe(iqr, 4),
                skewness=skew_val,
                histogram=_build_histogram(arr) if not is_constant else [],
            )
        )

    # 2. Categorical statistics (top 10 + Other count + least frequent).
    for opt in prepared.options.dimension_columns:
        col_name = opt.name
        cleaned = clean_dimension_series(df[col_name]).dropna()
        non_null = int(len(cleaned))
        missing = prepared.column_missing_counts[col_name]
        if non_null == 0:
            categorical_stats.append(
                CategoricalDescriptiveStat(
                    column=col_name,
                    role=prepared.effective_roles[col_name],
                    non_null_count=0,
                    missing_count=missing,
                    unique_count=0,
                )
            )
            continue

        vc = cleaned.value_counts(dropna=True)
        unique_count = int(len(vc))
        top_slice = vc.iloc[:10]
        top_entries = [
            CategoryFrequencyEntry(
                label=str(idx),
                count=int(cnt),
                percentage=round(int(cnt) / non_null * 100, 2),
            )
            for idx, cnt in top_slice.items()
        ]
        other_count = int(vc.iloc[10:].sum()) if unique_count > 10 else 0

        least_entries: list[CategoryFrequencyEntry] = []
        if unique_count > 1:
            tail_slice = vc.iloc[-min(5, unique_count) :].iloc[::-1]
            least_entries = [
                CategoryFrequencyEntry(
                    label=str(idx),
                    count=int(cnt),
                    percentage=round(int(cnt) / non_null * 100, 2),
                )
                for idx, cnt in tail_slice.items()
            ]

        categorical_stats.append(
            CategoricalDescriptiveStat(
                column=col_name,
                role=prepared.effective_roles[col_name],
                non_null_count=non_null,
                missing_count=missing,
                unique_count=unique_count,
                most_frequent_value=top_entries[0].label if top_entries else None,
                most_frequent_count=top_entries[0].count if top_entries else 0,
                most_frequent_percentage=top_entries[0].percentage if top_entries else None,
                top_categories=top_entries,
                other_count=other_count,
                least_frequent_categories=least_entries,
                high_cardinality_warning=unique_count > 50,
            )
        )

    # 3. Date statistics.
    for opt in prepared.options.date_columns:
        col_name = opt.name
        dt_series = prepared.date_series[col_name]
        valid = dt_series.dropna()
        valid_count = int(len(valid))
        missing = prepared.column_missing_counts[col_name]
        invalid = prepared.date_invalid_counts.get(col_name, 0)

        if valid_count == 0:
            date_stats.append(
                DateDescriptiveStat(
                    column=col_name,
                    valid_count=0,
                    invalid_count=invalid,
                    missing_count=missing,
                    distinct_dates=0,
                    format_ambiguous=prepared.date_ambiguous.get(col_name, False),
                )
            )
            continue

        earliest = valid.min()
        latest = valid.max()
        span_days = int((latest - earliest).days)
        distinct_dates = int(valid.dt.normalize().nunique())

        # Choose a compact period granularity for overview distribution.
        if span_days > 730:
            periods = valid.dt.to_period("Q").astype(str)
        elif span_days > 60:
            periods = valid.dt.to_period("M").astype(str)
        else:
            periods = valid.dt.strftime("%Y-%m-%d")

        period_counts = periods.value_counts().sort_index()
        if len(period_counts) > 36:
            period_counts = period_counts.iloc[-36:]

        dist = [DatePeriodCount(period=str(k), count=int(v)) for k, v in period_counts.items()]

        date_stats.append(
            DateDescriptiveStat(
                column=col_name,
                valid_count=valid_count,
                invalid_count=invalid,
                missing_count=missing,
                distinct_dates=distinct_dates,
                earliest_date=pd.Timestamp(earliest).isoformat(),
                latest_date=pd.Timestamp(latest).isoformat(),
                span_days=span_days,
                format_ambiguous=prepared.date_ambiguous.get(col_name, False),
                period_distribution=dist,
            )
        )

    return DescriptiveStatisticsSection(
        numeric=numeric_stats,
        categorical=categorical_stats,
        dates=date_stats,
    )
