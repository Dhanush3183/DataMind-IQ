"""Abstract base class shared by all PredictIQ forecasting models."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Literal

import numpy as np
import pandas as pd

from app.schemas.forecast import ForecastFrequency, ModelName
from app.utils.serialization import JsonScalar


class BaseForecaster(ABC):
    """Consistent contract ensuring identical fit/predict semantics in backtesting and forecasting."""

    model_id: ModelName
    display_name: str
    model_type: Literal["baseline", "statistical", "ml"]
    suitability_rule: str
    complexity_rank: int = 1  # Lower = simpler (used for tie-breaking).

    @abstractmethod
    def check_eligibility(
        self,
        train_values: np.ndarray,
        frequency: ForecastFrequency,
        seasonal_period: int,
    ) -> tuple[bool, str | None]:
        """Return ``(eligible, skip_reason)`` strictly from training data."""

    @abstractmethod
    def fit_predict(
        self,
        train_values: np.ndarray,
        train_periods: list[pd.Period],
        future_periods: list[pd.Period],
        frequency: ForecastFrequency,
        seasonal_period: int,
    ) -> tuple[np.ndarray, dict[str, JsonScalar], list[str]]:
        """Fit strictly on training data and return ``(predictions, parameters, features_used)``."""
