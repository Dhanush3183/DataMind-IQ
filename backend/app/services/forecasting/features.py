"""Leakage-safe lag, rolling, trend, and calendar feature builder for ML forecasters."""

from __future__ import annotations

import numpy as np
import pandas as pd

from app.schemas.forecast import ForecastFrequency

FEATURE_GROUPS: dict[str, str] = {}


def select_feature_spec(frequency: ForecastFrequency, history_len: int) -> tuple[list[int], list[int]]:
    """Choose lag offsets and rolling windows supported safely by history length."""
    candidate_lags = [1, 2, 3]
    if frequency == "daily":
        candidate_lags.append(7)
    elif frequency == "monthly":
        candidate_lags.append(12)
    elif frequency == "quarterly":
        candidate_lags.append(4)

    # Keep lags that leave at least 18 training rows after dropping initial NaNs.
    lags = [lag for lag in candidate_lags if history_len - lag >= 18]
    if not lags and history_len >= 12:
        lags = [1, 2, 3]

    rolling_windows = [w for w in (3, 7) if history_len - w >= 18]
    if frequency == "monthly":
        rolling_windows = [w for w in (3, 6) if history_len - w >= 18]
    elif frequency == "quarterly":
        rolling_windows = [w for w in (2, 4) if history_len - w >= 18]

    return sorted(set(lags)), sorted(set(rolling_windows))


def _calendar_features(period: pd.Period, frequency: ForecastFrequency) -> dict[str, float]:
    ts = period.start_time
    feats: dict[str, float] = {}
    if frequency == "daily":
        feats["cal_day_of_week"] = float(ts.dayofweek)
        feats["cal_day_of_month"] = float(ts.day)
        feats["cal_month"] = float(ts.month)
    elif frequency == "weekly":
        feats["cal_month"] = float(ts.month)
        feats["cal_quarter"] = float(ts.quarter)
    elif frequency == "monthly":
        feats["cal_month"] = float(ts.month)
        feats["cal_quarter"] = float(ts.quarter)
    elif frequency == "quarterly":
        feats["cal_quarter"] = float(ts.quarter)
    return feats


def feature_group_for_name(name: str) -> str:
    if name.startswith("lag_"):
        return "lag"
    if name.startswith("roll_"):
        return "rolling"
    if name.startswith("cal_"):
        return "calendar"
    return "trend"


def build_feature_row(
    history_buffer: list[float],
    time_index: int,
    period: pd.Period,
    frequency: ForecastFrequency,
    lags: list[int],
    rolling_windows: list[int],
) -> dict[str, float]:
    """Build ONE leakage-safe feature row using strictly past values in history_buffer."""
    row: dict[str, float] = {"trend_index": float(time_index)}
    n = len(history_buffer)

    for lag in lags:
        row[f"lag_{lag}"] = float(history_buffer[n - lag])

    for window in rolling_windows:
        slice_vals = np.asarray(history_buffer[n - window : n], dtype=float)
        row[f"roll_mean_{window}"] = float(np.mean(slice_vals))
        row[f"roll_median_{window}"] = float(np.median(slice_vals))
        row[f"roll_std_{window}"] = float(np.std(slice_vals, ddof=1)) if len(slice_vals) >= 2 else 0.0

    row.update(_calendar_features(period, frequency))
    return row


def build_training_matrix(
    values: np.ndarray,
    periods: list[pd.Period],
    frequency: ForecastFrequency,
    lags: list[int],
    rolling_windows: list[int],
) -> tuple[pd.DataFrame, np.ndarray, list[str]]:
    """Create strictly causal training matrix (X, y, feature_names) from historical series."""
    max_lookback = max([0, *lags, *rolling_windows])
    if len(values) <= max_lookback:
        return pd.DataFrame(), np.asarray([], dtype=float), []

    rows: list[dict[str, float]] = []
    targets: list[float] = []
    hist_list = [float(v) for v in values]

    for idx in range(max_lookback, len(hist_list)):
        # Strictly past values [0:idx] — NEVER includes index idx or future!
        past = hist_list[:idx]
        rows.append(
            build_feature_row(
                history_buffer=past,
                time_index=idx,
                period=periods[idx],
                frequency=frequency,
                lags=lags,
                rolling_windows=rolling_windows,
            )
        )
        targets.append(hist_list[idx])

    X = pd.DataFrame(rows)
    y = np.asarray(targets, dtype=float)
    return X, y, list(X.columns)
