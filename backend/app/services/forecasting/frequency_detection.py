"""Frequency inference, seasonal periods, calendar formatting, and horizon limits."""

from __future__ import annotations

import numpy as np
import pandas as pd

from app.schemas.forecast import ForecastFrequency

SEASONAL_PERIODS: dict[ForecastFrequency, int] = {
    "daily": 7,
    "weekly": 52,
    "monthly": 12,
    "quarterly": 4,
    "yearly": 1,
}

DEFAULT_HORIZONS: dict[ForecastFrequency, int] = {
    "daily": 14,
    "weekly": 8,
    "monthly": 6,
    "quarterly": 4,
    "yearly": 2,
}

MAX_HORIZONS: dict[ForecastFrequency, int] = {
    "daily": 90,
    "weekly": 26,
    "monthly": 24,
    "quarterly": 12,
    "yearly": 5,
}

PANDAS_PERIOD_FREQ: dict[ForecastFrequency, str] = {
    "daily": "D",
    "weekly": "W",
    "monthly": "M",
    "quarterly": "Q",
    "yearly": "Y",
}


def format_period_label(period: pd.Period, frequency: ForecastFrequency) -> str:
    if frequency == "daily":
        return period.start_time.strftime("%Y-%m-%d")
    if frequency == "weekly":
        return period.start_time.strftime("%Y-%m-%d")
    if frequency == "monthly":
        return period.strftime("%Y-%m")
    if frequency == "quarterly":
        return f"{period.year}-Q{period.quarter}"
    return str(period.year)


def detect_frequency(timestamps: pd.Series) -> tuple[ForecastFrequency, bool]:
    """Infer best calendar frequency and whether spacing is reasonably regular."""
    unique_dates = pd.Series(pd.to_datetime(timestamps).dt.normalize().unique()).sort_values()
    if len(unique_dates) < 2:
        return "monthly", False

    diffs = unique_dates.diff().dropna().dt.days.to_numpy(dtype=float)
    median_gap = float(np.median(diffs))
    if median_gap <= 2.5:
        freq: ForecastFrequency = "daily"
        regular = bool(float(np.quantile(diffs, 0.75)) <= 3.5)
    elif median_gap <= 10.5:
        freq = "weekly"
        regular = bool(float(np.quantile(diffs, 0.75)) <= 14.0)
    elif median_gap <= 45.0:
        freq = "monthly"
        regular = bool(float(np.quantile(diffs, 0.75)) <= 45.0)
    elif median_gap <= 120.0:
        freq = "quarterly"
        regular = bool(float(np.quantile(diffs, 0.75)) <= 120.0)
    else:
        freq = "yearly"
        regular = bool(float(np.quantile(diffs, 0.75)) <= 420.0)
    return freq, regular


def clamp_horizon(frequency: ForecastFrequency, requested: int | None, history_len: int) -> tuple[int, list[str]]:
    """Choose a sensible horizon capped by frequency limit and available history length."""
    warnings: list[str] = []
    max_allowed = MAX_HORIZONS[frequency]
    default_h = DEFAULT_HORIZONS[frequency]

    horizon = requested if requested is not None else default_h
    if horizon > max_allowed:
        warnings.append(
            f"Requested horizon ({horizon}) exceeded the maximum of {max_allowed} for {frequency} data and was capped."
        )
        horizon = max_allowed

    # Guard against projecting excessively far from short historical series.
    soft_cap = max(1, min(max_allowed, history_len * 2 if history_len >= 3 else 1))
    if horizon > soft_cap:
        warnings.append(
            f"Forecast horizon ({horizon}) was capped at {soft_cap} period(s) due to limited historical length ({history_len})."
        )
        horizon = soft_cap

    return horizon, warnings


def build_future_periods(
    last_period: pd.Period,
    horizon: int,
    frequency: ForecastFrequency,
) -> list[pd.Period]:
    freq_code = PANDAS_PERIOD_FREQ[frequency]
    return list(pd.period_range(start=last_period + 1, periods=horizon, freq=freq_code))
