"""Forecast eligibility and suitability evaluator."""

from __future__ import annotations

import numpy as np

from app.schemas.forecast import ForecastSuitability
from app.services.forecasting.preparation import PreparedTimeSeries


def evaluate_suitability(series: PreparedTimeSeries) -> ForecastSuitability:
    """Assess whether a prepared time series supports reliable forecasting."""
    warnings = list(series.warnings)
    n = int(len(series.values))

    if series.strict_blocked_reason:
        return ForecastSuitability(
            status="unsupported",
            valid_observations=series.valid_observations,
            observed_periods=series.observed_periods,
            missing_periods=series.missing_periods,
            duplicate_timestamps_aggregated=series.duplicate_timestamps_aggregated,
            detected_frequency=series.frequency,
            has_variation=False,
            is_regular=False,
            reason=series.strict_blocked_reason,
            warnings=warnings,
        )

    if n < 3:
        return ForecastSuitability(
            status="insufficient_data",
            valid_observations=series.valid_observations,
            observed_periods=series.observed_periods,
            missing_periods=series.missing_periods,
            duplicate_timestamps_aggregated=series.duplicate_timestamps_aggregated,
            detected_frequency=series.frequency,
            has_variation=False,
            is_regular=series.is_regular,
            reason=(
                f"At least 3 regular historical {series.frequency} periods are required to evaluate "
                f"even a baseline forecast (found {n})."
            ),
            warnings=warnings,
        )

    has_variation = bool(float(np.std(series.values)) > 0.0)
    if not has_variation:
        warnings.append(
            "All historical period values are identical (constant series). Baseline models are sufficient."
        )

    if series.missing_periods > 0 and n > 0:
        miss_ratio = series.missing_periods / n
        if miss_ratio > 0.4:
            warnings.append(
                f"{miss_ratio * 100:.1f}% of timeline periods were missing and filled via '{series.missing_period_policy}'."
            )

    if n < 8:
        warnings.append(
            f"Limited history ({n} periods): only simple baseline models are eligible and uncertainty cannot be calibrated reliably."
        )
        return ForecastSuitability(
            status="limited_history",
            valid_observations=series.valid_observations,
            observed_periods=series.observed_periods,
            missing_periods=series.missing_periods,
            duplicate_timestamps_aggregated=series.duplicate_timestamps_aggregated,
            detected_frequency=series.frequency,
            has_variation=has_variation,
            is_regular=series.is_regular,
            warnings=warnings,
        )

    if warnings:
        return ForecastSuitability(
            status="suitable_with_warnings",
            valid_observations=series.valid_observations,
            observed_periods=series.observed_periods,
            missing_periods=series.missing_periods,
            duplicate_timestamps_aggregated=series.duplicate_timestamps_aggregated,
            detected_frequency=series.frequency,
            has_variation=has_variation,
            is_regular=series.is_regular,
            warnings=warnings,
        )

    return ForecastSuitability(
        status="suitable",
        valid_observations=series.valid_observations,
        observed_periods=series.observed_periods,
        missing_periods=series.missing_periods,
        duplicate_timestamps_aggregated=series.duplicate_timestamps_aggregated,
        detected_frequency=series.frequency,
        has_variation=has_variation,
        is_regular=series.is_regular,
        warnings=warnings,
    )
