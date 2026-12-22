"""Seasonal naive baseline (repeats the previous complete seasonal cycle)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from app.schemas.forecast import ForecastFrequency
from app.services.forecasting.models.base_model import BaseForecaster
from app.utils.serialization import JsonScalar


class SeasonalNaiveForecaster(BaseForecaster):
    model_id = "seasonal_naive"
    display_name = "Seasonal Naive"
    model_type = "baseline"
    suitability_rule = "Requires at least 2 complete seasonal cycles (m > 1)."
    complexity_rank = 2

    def check_eligibility(
        self,
        train_values: np.ndarray,
        frequency: ForecastFrequency,
        seasonal_period: int,
    ) -> tuple[bool, str | None]:
        if seasonal_period <= 1:
            return False, f"No repeating intra-year seasonal cycle applies to {frequency} frequency."
        min_needed = seasonal_period * 2
        if len(train_values) < min_needed:
            return (
                False,
                f"Requires at least {min_needed} periods (2 full seasonal cycles of {seasonal_period}); found {len(train_values)}.",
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
        cycle = train_values[-seasonal_period:]
        horizon = len(future_periods)
        preds = np.asarray([float(cycle[i % seasonal_period]) for i in range(horizon)], dtype=float)
        return (
            preds,
            {"strategy": "repeat_last_season", "seasonal_period": seasonal_period},
            [],
        )
