"""Dataset profiling orchestrator converting a LoadedDataset into a JSON-safe profile."""

from __future__ import annotations

from collections import Counter

import numpy as np
import pandas as pd

from app.schemas.dataset import (
    ColumnProfile,
    DatasetOverviewMetrics,
    DatasetProfileResponse,
    DatasetSummary,
    DateColumnStatistics,
    NumericColumnStatistics,
    ValueFrequency,
)
from app.services.column_detector import ColumnDetectionResult, detect_column_type_and_role
from app.services.data_quality import analyze_data_quality, count_duplicate_rows
from app.services.dataset_types import LoadedDataset
from app.services.preview_service import build_preview
from app.utils.serialization import classify_missing_cell, is_missing_cell, round_safe, to_json_scalar


def _compute_numeric_stats(det: ColumnDetectionResult) -> NumericColumnStatistics | None:
    if not det.numeric_values:
        return None
    arr = np.asarray(det.numeric_values, dtype=float)
    std_val = float(np.std(arr, ddof=1)) if len(arr) >= 2 else None
    return NumericColumnStatistics(
        minimum=round_safe(float(np.min(arr)), 4),
        maximum=round_safe(float(np.max(arr)), 4),
        mean=round_safe(float(np.mean(arr)), 4),
        median=round_safe(float(np.median(arr)), 4),
        standard_deviation=round_safe(std_val, 4),
        parsed_count=len(det.numeric_values),
        failed_parse_count=det.numeric_failed_count,
        stored_as_string=det.stored_as_string_numeric,
    )


def _compute_date_stats(det: ColumnDetectionResult) -> DateColumnStatistics | None:
    if not det.date_values:
        return None
    sorted_dates = sorted(det.date_values)
    return DateColumnStatistics(
        earliest_date=sorted_dates[0].isoformat(),
        latest_date=sorted_dates[-1].isoformat(),
        parsed_count=len(det.date_values),
        failed_parse_count=det.date_failed_count,
        format_ambiguous=det.date_format_ambiguous,
    )


def _compute_unique_and_samples(
    series: pd.Series,
    include_top_values: bool,
) -> tuple[int, list[object], list[ValueFrequency]]:
    counts: Counter[tuple[str, str]] = Counter()
    repr_to_scalar: dict[tuple[str, str], object] = {}
    samples: list[object] = []
    seen_sample_keys: set[tuple[str, str]] = set()
    non_missing_total = 0

    for val in series.tolist():
        if is_missing_cell(val):
            continue
        non_missing_total += 1
        scalar = to_json_scalar(val, max_str_length=200)
        key = (type(scalar).__name__, str(scalar))
        counts[key] += 1
        if key not in repr_to_scalar:
            repr_to_scalar[key] = scalar
        if len(samples) < 5 and key not in seen_sample_keys:
            seen_sample_keys.add(key)
            samples.append(scalar)

    top_values: list[ValueFrequency] = []
    if include_top_values and non_missing_total > 0:
        for key, freq in counts.most_common(10):
            top_values.append(
                ValueFrequency(
                    value=repr_to_scalar[key],
                    count=freq,
                    percentage=round(freq / non_missing_total * 100, 2),
                )
            )

    return len(counts), samples, top_values


def profile_dataset(
    dataset: LoadedDataset,
    preview_limit: int = 100,
) -> DatasetProfileResponse:
    """Compute overview metrics, column profiles, quality diagnostics, and first preview page."""
    df = dataset.dataframe
    row_count = int(len(df))
    column_count = int(len(dataset.headers))

    column_profiles: list[ColumnProfile] = []
    detections: list[ColumnDetectionResult] = []
    total_missing_cells = 0

    for header in dataset.headers:
        series = df.iloc[:, header.index]

        null_count = 0
        empty_str_count = 0
        whitespace_count = 0
        for cell in series.tolist():
            kind = classify_missing_cell(cell)
            if kind == "null":
                null_count += 1
            elif kind == "empty_string":
                empty_str_count += 1
            elif kind == "whitespace_only":
                whitespace_count += 1

        missing_count = null_count + empty_str_count + whitespace_count
        non_null_count = row_count - missing_count
        total_missing_cells += missing_count
        missing_pct = round(missing_count / row_count * 100, 2) if row_count > 0 else None

        det = detect_column_type_and_role(header.display_name, series)
        detections.append(det)

        include_top = det.inferred_type in {"categorical", "boolean", "text"}
        unique_count, sample_values, top_values = _compute_unique_and_samples(
            series, include_top_values=include_top
        )
        # Only expose top_values for text if values actually repeat.
        if det.inferred_type == "text" and all(item.count == 1 for item in top_values):
            top_values = []

        numeric_stats = (
            _compute_numeric_stats(det)
            if det.inferred_type in {"numeric", "mixed"} and det.numeric_values
            else None
        )
        date_stats = (
            _compute_date_stats(det)
            if det.inferred_type in {"datetime", "mixed"} and det.date_values
            else None
        )

        col_warnings: list[str] = []
        if header.is_empty_header:
            col_warnings.append("Original column header was empty.")
        if header.is_duplicate_header:
            col_warnings.append(
                f"Original header '{header.original_name}' was duplicated in this file."
            )

        column_profiles.append(
            ColumnProfile(
                index=header.index,
                name=header.display_name,
                original_name=header.original_name,
                is_empty_header=header.is_empty_header,
                is_duplicate_header=header.is_duplicate_header,
                pandas_dtype=str(series.dtype),
                inferred_type=det.inferred_type,
                suggested_role=det.suggested_role,
                role_reason=det.role_reason,
                non_null_count=non_null_count,
                missing_count=missing_count,
                null_count=null_count,
                empty_string_count=empty_str_count,
                whitespace_only_count=whitespace_count,
                missing_percentage=missing_pct,
                unique_count=unique_count,
                status="not_applicable",
                sample_values=sample_values,
                numeric_statistics=numeric_stats,
                date_statistics=date_stats,
                top_values=top_values,
                warnings=col_warnings,
            )
        )

    total_cells = row_count * column_count
    non_missing_cells = total_cells - total_missing_cells
    completeness_pct = (
        round(non_missing_cells / total_cells * 100, 2) if total_cells > 0 else None
    )

    duplicate_row_count = count_duplicate_rows(df)
    duplicate_pct = (
        round(duplicate_row_count / row_count * 100, 2) if row_count > 0 else None
    )

    quality_report = analyze_data_quality(
        dataset=dataset,
        column_profiles=column_profiles,
        detections=detections,
        duplicate_row_count=duplicate_row_count,
        completeness_percentage=completeness_pct,
    )

    preview = build_preview(dataset, offset=0, limit=preview_limit)

    summary = DatasetSummary(
        filename=dataset.filename,
        file_type=dataset.file_type,
        file_size_bytes=dataset.file_size_bytes,
        selected_sheet=dataset.selected_sheet,
        available_sheets=dataset.available_sheets,
        row_count=row_count,
        column_count=column_count,
        encoding=dataset.encoding,
        delimiter=dataset.delimiter,
        formulas_not_recalculated=dataset.formulas_not_recalculated,
        notes=dataset.notes,
    )

    overview = DatasetOverviewMetrics(
        total_cells=total_cells,
        non_missing_cells=non_missing_cells,
        missing_cells=total_missing_cells,
        completeness_percentage=completeness_pct,
        duplicate_row_count=duplicate_row_count,
        duplicate_row_percentage=duplicate_pct,
    )

    return DatasetProfileResponse(
        status="ready",
        dataset=summary,
        overview=overview,
        columns=column_profiles,
        quality=quality_report,
        preview=preview,
    )
