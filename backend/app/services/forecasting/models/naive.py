"""Naive baseline forecaster (repeats the last observed value)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from app.schemas.forecast import ForecastFrequency
from app.services.forecasting.models.base_model import BaseForecaster
from app.utils.serialization import JsonScalar, round_safe


class NaiveForecaster(BaseForecaster):
    model_id = "naive"
    display_name = "Naive Baseline"
    model_type = "baseline"
    suitability_rule = "Requires at least 2 historical periods."
    complexity_rank = 1

    def check_eligibility(
        self,
        train_values: np.ndarray,
        frequency: ForecastFrequency,
        seasonal_period: int,
    ) -> tuple[bool, str | None]:
        if len(train_values) < 2:
            return False, "Naive baseline requires at least 2 training periods."
        return True, None

    def fit_predict(
        self,
        train_values: np.ndarray,
        train_periods: list[pd.Period],
        future_periods: list[pd.Period],
        frequency: ForecastFrequency,
        seasonal_period: int,
    ) -> tuple[np.ndarray, dict[str, JsonScalar], list[str]]:
        last_val = float(train_values[-1])
        preds = np.full(len(future_periods), last_val, dtype=float)
        return preds, {"strategy": "last_observation", "last_value": round_safe(last_val, 4)}, []
