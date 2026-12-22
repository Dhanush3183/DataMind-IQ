"""Forecast evaluation metrics with safe zero-denominator handling."""

from __future__ import annotations

import math

import numpy as np

from app.schemas.forecast import EvaluationMetrics
from app.utils.serialization import round_safe


def compute_metrics(
    actuals: list[float] | np.ndarray,
    predictions: list[float] | np.ndarray,
    in_sample_series: list[float] | np.ndarray | None = None,
) -> EvaluationMetrics:
    """Compute MAE, RMSE, WAPE, sMAPE, and optional MASE safely."""
    y_true = np.asarray(actuals, dtype=float)
    y_pred = np.asarray(predictions, dtype=float)

    valid_mask = np.isfinite(y_true) & np.isfinite(y_pred)
    y_true = y_true[valid_mask]
    y_pred = y_pred[valid_mask]

    n = int(len(y_true))
    if n == 0:
        return EvaluationMetrics(residual_count=0)

    abs_err = np.abs(y_true - y_pred)
    mae = float(np.mean(abs_err))
    rmse = float(np.sqrt(np.mean((y_true - y_pred) ** 2)))

    # WAPE = sum(|y - yhat|) / sum(|y|) * 100 (undefined when sum(|y|) == 0)
    sum_abs_actual = float(np.sum(np.abs(y_true)))
    wape = (float(np.sum(abs_err)) / sum_abs_actual * 100.0) if sum_abs_actual > 0 else None

    # sMAPE = mean(2 * |y - yhat| / (|y| + |yhat|)) * 100; 0 when both are 0.
    denom = np.abs(y_true) + np.abs(y_pred)
    smape_terms = np.zeros_like(abs_err, dtype=float)
    np.divide(2.0 * abs_err, denom, out=smape_terms, where=denom != 0.0)
    smape = float(np.mean(smape_terms) * 100.0)

    # Optional MASE scaled by one-step naive MAE on training/in-sample series.
    mase: float | None = None
    if in_sample_series is not None:
        hist = np.asarray(in_sample_series, dtype=float)
        hist = hist[np.isfinite(hist)]
        if len(hist) >= 2:
            naive_scale = float(np.mean(np.abs(np.diff(hist))))
            if naive_scale > 0 and math.isfinite(naive_scale):
                mase = mae / naive_scale

    return EvaluationMetrics(
        mae=round_safe(mae, 4),
        rmse=round_safe(rmse, 4),
        wape=round_safe(wape, 2),
        smape=round_safe(smape, 2),
        mase=round_safe(mase, 4),
        residual_count=n,
    )
