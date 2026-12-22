"""Recursive Moving Average baseline forecaster."""

from __future__ import annotations

import numpy as np
import pandas as pd

from app.schemas.forecast import ForecastFrequency
from app.services.forecasting.models.base_model import BaseForecaster
from app.utils.serialization import JsonScalar


class MovingAverageForecaster(BaseForecaster):
    model_id = "moving_average"
    display_name = "Moving Average"
    model_type = "baseline"
    suitability_rule = "Requires at least as many training periods as the selected moving window."
    complexity_rank = 2

    def __init__(self, window: int = 3) -> None:
        self.window = max(2, int(window))

    def check_eligibility(
        self,
        train_values: np.ndarray,
        frequency: ForecastFrequency,
        seasonal_period: int,
    ) -> tuple[bool, str | None]:
        if len(train_values) < self.window:
            return (
                False,
                f"Moving Average (window={self.window}) requires at least {self.window} training periods (found {len(train_values)}).",
            )
        return True, None

    def fit_predict(
        self,
        train_values: np.ndarray,
        train_periods: list[pd.Period],
        future_periods: list[pd.Period],
        frequency: ForecastFrequency,
        seasonal_period: int,
    ) -> tuple[np.ndarray, dict[str, JsonScalar], list[str]]:
        buffer = [float(v) for v in train_values]
        preds: list[float] = []
        for _ in range(len(future_periods)):
            next_val = float(np.mean(buffer[-self.window :]))
            preds.append(next_val)
            buffer.append(next_val)
        return (
            np.asarray(preds, dtype=float),
            {"window": self.window, "strategy": "recursive_mean"},
            [],
        )
