"""Empirical residual-based prediction uncertainty bands (non-guaranteed)."""

from __future__ import annotations

import math

import numpy as np

from app.utils.serialization import round_safe

MIN_RESIDUALS_FOR_BANDS = 8


def compute_empirical_intervals(
    predictions: np.ndarray,
    residuals: list[float],
    non_negative: bool = True,
) -> tuple[
    list[float | None],
    list[float | None],
    list[float | None],
    list[float | None],
    str,
    str,
]:
    """Compute empirical 80% and 95% prediction bands from out-of-sample residuals.

    Returns ``(lower_80, upper_80, lower_95, upper_95, interval_type, note)``.
    """
    horizon = len(predictions)
    clean_res = np.asarray([r for r in residuals if math.isfinite(r)], dtype=float)

    if len(clean_res) < MIN_RESIDUALS_FOR_BANDS:
        nones: list[float | None] = [None] * horizon
        return (
            nones,
            list(nones),
            list(nones),
            list(nones),
            "unavailable",
            (
                f"Empirical prediction bands omitted because fewer than {MIN_RESIDUALS_FOR_BANDS} "
                f"out-of-sample validation residuals were available ({len(clean_res)} found)."
            ),
        )

    # Quantiles of actual - predicted residuals; grow gently by sqrt(step) / median factor to reflect horizon uncertainty.
    q10, q90 = float(np.quantile(clean_res, 0.10)), float(np.quantile(clean_res, 0.90))
    q025, q975 = float(np.quantile(clean_res, 0.025)), float(np.quantile(clean_res, 0.975))

    lower_80: list[float | None] = []
    upper_80: list[float | None] = []
    lower_95: list[float | None] = []
    upper_95: list[float | None] = []

    for step_idx, pred in enumerate(predictions.tolist(), start=1):
        # Modest horizon widening factor capped at 2.0x so short-horizon residuals remain realistic.
        scale = min(2.0, math.sqrt(1.0 + 0.1 * (step_idx - 1)))
        l80 = pred + q10 * scale
        u80 = pred + q90 * scale
        l95 = pred + q025 * scale
        u95 = pred + q975 * scale

        # Ensure ordering encloses the point forecast cleanly even with skewed residual quantiles.
        l80 = min(l80, pred)
        u80 = max(u80, pred)
        l95 = min(l95, l80)
        u95 = max(u95, u80)

        if non_negative:
            l80 = max(0.0, l80)
            u80 = max(0.0, u80)
            l95 = max(0.0, l95)
            u95 = max(0.0, u95)

        lower_80.append(round_safe(l80, 4))
        upper_80.append(round_safe(u80, 4))
        lower_95.append(round_safe(l95, 4))
        upper_95.append(round_safe(u95, 4))

    note = (
        f"Empirical 80% and 95% uncertainty bands calibrated from {len(clean_res)} "
        "out-of-sample chronological validation residuals (with modest multi-step widening). "
        "These ranges are empirical uncertainty estimates based on historical validation errors. "
        "Actual future outcomes may fall outside them."
    )
    return lower_80, upper_80, lower_95, upper_95, "empirical_prediction_band", note
