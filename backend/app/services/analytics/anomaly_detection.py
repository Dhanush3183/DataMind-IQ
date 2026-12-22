"""Lightweight statistical outlier detection using IQR and Modified MAD z-scores."""

from __future__ import annotations

import numpy as np

from app.schemas.analysis import (
    AnomalyAnalysisSection,
    AnomalyMethod,
    AnomalyRecordSample,
    ColumnAnomalyResult,
)
from app.services.analytics.prepared import PreparedDataset
from app.utils.serialization import is_missing_cell, round_safe, to_json_scalar

MAX_ANOMALY_SAMPLES = 20
MAX_CHART_SAMPLE_VALUES = 400
MAD_Z_THRESHOLD = 3.5
MAD_SCALE = 0.6745


def _pick_context_columns(prepared: PreparedDataset, target_col: str) -> list[str]:
    candidates: list[str] = []
    for col in (prepared.order_id_col, prepared.default_date_col, prepared.product_col, prepared.region_col, prepared.category_col):
        if col and col != target_col and col not in candidates and col in prepared.loaded.dataframe.columns:
            candidates.append(col)
    if len(candidates) < 3:
        for opt in prepared.options.identifier_columns + prepared.options.dimension_columns:
            if opt.name != target_col and opt.name not in candidates:
                candidates.append(opt.name)
            if len(candidates) >= 4:
                break
    return candidates[:4]


def _detect_column_anomalies(
    prepared: PreparedDataset,
    column_name: str,
    method: AnomalyMethod,
) -> ColumnAnomalyResult:
    series = prepared.numeric_series[column_name]
    valid = series.dropna()
    n = int(len(valid))

    min_required = 4 if method == "iqr" else 5
    if n < min_required:
        return ColumnAnomalyResult(
            column=column_name,
            enabled=False,
            reason=f"At least {min_required} valid numeric observations are required for {method.upper()} detection (found {n}).",
            method=method,
            observations_examined=n,
        )

    arr = valid.to_numpy(dtype=float)
    median_val = float(np.median(arr))
    q1 = float(np.quantile(arr, 0.25))
    q3 = float(np.quantile(arr, 0.75))
    iqr_val = q3 - q1

    if method == "iqr":
        if iqr_val == 0.0:
            return ColumnAnomalyResult(
                column=column_name,
                enabled=False,
                reason="IQR is zero (the middle 50% of values are identical); IQR bounds cannot distinguish spread.",
                method="iqr",
                observations_examined=n,
                q1=round_safe(q1, 4),
                q3=round_safe(q3, 4),
                iqr=0.0,
                median=round_safe(median_val, 4),
                method_note="Try inspecting distribution counts directly or using another column.",
            )
        lower_bound = q1 - 1.5 * iqr_val
        upper_bound = q3 + 1.5 * iqr_val
        outlier_mask = (valid < lower_bound) | (valid > upper_bound)
        mad_val = None
        method_note = "IQR rule flags values outside [Q1 − 1.5×IQR, Q3 + 1.5×IQR]."
    else:
        abs_dev = np.abs(arr - median_val)
        mad_val = float(np.median(abs_dev))
        if mad_val == 0.0:
            return ColumnAnomalyResult(
                column=column_name,
                enabled=False,
                reason="MAD is zero (at least half of values equal the median); modified z-score cannot distinguish spread.",
                method="mad",
                observations_examined=n,
                q1=round_safe(q1, 4),
                q3=round_safe(q3, 4),
                iqr=round_safe(iqr_val, 4),
                median=round_safe(median_val, 4),
                mad=0.0,
                z_threshold=MAD_Z_THRESHOLD,
                method_note="Switch to IQR if the column has non-zero interquartile spread.",
            )
        scores_arr = MAD_SCALE * (arr - median_val) / mad_val
        outlier_mask_np = np.abs(scores_arr) > MAD_Z_THRESHOLD
        lower_bound = median_val - (MAD_Z_THRESHOLD * mad_val / MAD_SCALE)
        upper_bound = median_val + (MAD_Z_THRESHOLD * mad_val / MAD_SCALE)
        outlier_mask = valid.index[outlier_mask_np]
        method_note = (
            f"Modified MAD z-score flags values with |0.6745 × (x − median) / MAD| > {MAD_Z_THRESHOLD}."
        )

    if method == "iqr":
        outlier_series = valid[outlier_mask]
        score_map: dict[int, float] = {}
    else:
        outlier_series = valid.loc[outlier_mask]
        score_map = {
            int(idx): float(MAD_SCALE * (float(val) - median_val) / mad_val)
            for idx, val in outlier_series.items()
        }

    outlier_count = int(len(outlier_series))
    outlier_pct = round(outlier_count / n * 100, 2)

    # Sort outliers by distance from median so most extreme examples come first.
    ranked_items = sorted(
        outlier_series.items(),
        key=lambda kv: abs(float(kv[1]) - median_val),
        reverse=True,
    )

    df = prepared.loaded.dataframe
    ctx_cols = _pick_context_columns(prepared, column_name)
    samples: list[AnomalyRecordSample] = []
    high_vals: list[float] = []
    low_vals: list[float] = []

    for idx, val in ranked_items:
        fval = float(val)
        direction = "high" if fval > upper_bound else "low"
        if direction == "high" and len(high_vals) < 100:
            high_vals.append(round_safe(fval, 4) or 0.0)
        elif direction == "low" and len(low_vals) < 100:
            low_vals.append(round_safe(fval, 4) or 0.0)

        if len(samples) < MAX_ANOMALY_SAMPLES:
            row_pos = int(idx)
            ctx: dict[str, str | int | float | bool | None] = {}
            for cname in ctx_cols:
                raw = df.iloc[row_pos][cname]
                if not is_missing_cell(raw):
                    ctx[cname] = to_json_scalar(raw, max_str_length=80)
            samples.append(
                AnomalyRecordSample(
                    row_number=row_pos + 1,
                    value=round_safe(fval, 4) or 0.0,
                    direction=direction,
                    score=round_safe(score_map.get(row_pos), 3) if row_pos in score_map else None,
                    context=ctx,
                )
            )

    # Compact sampled distribution for boxplot/strip rendering without huge browser payloads.
    if n <= MAX_CHART_SAMPLE_VALUES:
        sampled_values = [round_safe(float(v), 4) or 0.0 for v in arr]
    else:
        step = max(1, n // MAX_CHART_SAMPLE_VALUES)
        sampled_values = [round_safe(float(v), 4) or 0.0 for v in arr[::step][:MAX_CHART_SAMPLE_VALUES]]

    return ColumnAnomalyResult(
        column=column_name,
        enabled=True,
        method=method,
        observations_examined=n,
        outlier_count=outlier_count,
        outlier_percentage=outlier_pct,
        lower_bound=round_safe(lower_bound, 4),
        upper_bound=round_safe(upper_bound, 4),
        q1=round_safe(q1, 4),
        q3=round_safe(q3, 4),
        iqr=round_safe(iqr_val, 4),
        median=round_safe(median_val, 4),
        mad=round_safe(mad_val, 4),
        z_threshold=MAD_Z_THRESHOLD if method == "mad" else None,
        sampled_values=sampled_values,
        outlier_values_high=high_vals,
        outlier_values_low=low_vals,
        samples=samples,
        method_note=method_note,
    )


def compute_anomaly_analysis(
    prepared: PreparedDataset,
    method: AnomalyMethod = "iqr",
    selected_column: str | None = None,
) -> AnomalyAnalysisSection:
    """Run statistical outlier detection across eligible numeric columns (identifiers excluded)."""
    available = [
        opt.name
        for opt in prepared.options.numeric_columns
        if prepared.effective_roles.get(opt.name) not in {"identifier", "ignore"}
    ]
    if not available:
        return AnomalyAnalysisSection(
            enabled=False,
            reason="No eligible numerical columns exist for statistical outlier detection.",
            method=method,
        )

    chosen = selected_column if (selected_column and selected_column in available) else available[0]

    # Put selected column first and evaluate up to 6 numeric columns for overview insights.
    target_cols = [chosen] + [c for c in available if c != chosen][:5]
    results = [_detect_column_anomalies(prepared, col, method) for col in target_cols]

    any_enabled = any(r.enabled for r in results)
    return AnomalyAnalysisSection(
        enabled=any_enabled,
        reason=None if any_enabled else "Insufficient variation or observations for outlier detection.",
        method=method,
        selected_column=chosen,
        available_columns=available,
        results=results,
    )
