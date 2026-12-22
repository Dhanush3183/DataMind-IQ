"""Scikit-learn Ridge Regression recursive multi-step forecaster."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from app.schemas.forecast import ForecastFrequency
from app.services.forecasting.features import (
    build_feature_row,
    build_training_matrix,
    select_feature_spec,
)
from app.services.forecasting.models.base_model import BaseForecaster
from app.utils.serialization import JsonScalar


class RidgeForecaster(BaseForecaster):
    model_id = "ridge"
    display_name = "Ridge Regression (ML)"
    model_type = "ml"
    suitability_rule = "Requires ≥ 24 periods (enough rows after lag/rolling feature creation)."
    complexity_rank = 4

    def check_eligibility(
        self,
        train_values: np.ndarray,
        frequency: ForecastFrequency,
        seasonal_period: int,
    ) -> tuple[bool, str | None]:
        if len(train_values) < 24:
            return (
                False,
                f"Ridge ML forecaster requires at least 24 training periods (found {len(train_values)}).",
            )
        if float(np.std(train_values)) == 0.0:
            return False, "Series is constant (zero variance); baseline models are exact."
        return True, None

    def _build_pipeline(self) -> Pipeline:
        return Pipeline(
            steps=[
                ("scaler", StandardScaler()),
                ("model", Ridge(alpha=1.0, random_state=42)),
            ]
        )

    def fit_predict(
        self,
        train_values: np.ndarray,
        train_periods: list[pd.Period],
        future_periods: list[pd.Period],
        frequency: ForecastFrequency,
        seasonal_period: int,
    ) -> tuple[np.ndarray, dict[str, JsonScalar], list[str]]:
        lags, rolling_windows = select_feature_spec(frequency, len(train_values))
        X_train, y_train, feature_names = build_training_matrix(
            train_values, train_periods, frequency, lags, rolling_windows
        )
        if len(X_train) < 12:
            raise RuntimeError("Insufficient training rows remained after lag feature creation.")

        pipeline = self._build_pipeline()
        pipeline.fit(X_train, y_train)

        buffer = [float(v) for v in train_values]
        preds: list[float] = []
        base_idx = len(buffer)

        for step, f_period in enumerate(future_periods):
            row_dict = build_feature_row(
                history_buffer=buffer,
                time_index=base_idx + step,
                period=f_period,
                frequency=frequency,
                lags=lags,
                rolling_windows=rolling_windows,
            )
            X_step = pd.DataFrame([row_dict], columns=feature_names)
            pred = float(pipeline.predict(X_step)[0])
            if not np.isfinite(pred):
                raise RuntimeError("Ridge forecaster produced non-finite predictions.")
            preds.append(pred)
            buffer.append(pred)

        params: dict[str, JsonScalar] = {
            "alpha": 1.0,
            "lags": ", ".join(str(l) for l in lags),
            "rolling_windows": ", ".join(str(w) for w in rolling_windows) or "none",
            "strategy": "recursive_multi_step",
            "training_rows": int(len(X_train)),
        }
        return np.asarray(preds, dtype=float), params, feature_names

    def fit_model(
        self,
        train_values: np.ndarray,
        train_periods: list[pd.Period],
        frequency: ForecastFrequency,
    ) -> tuple[Pipeline, list[int], list[int], list[str]] | None:
        lags, rolling_windows = select_feature_spec(frequency, len(train_values))
        X_train, y_train, feature_names = build_training_matrix(
            train_values, train_periods, frequency, lags, rolling_windows
        )
        if len(X_train) < 12:
            return None
        pipeline = self._build_pipeline()
        pipeline.fit(X_train, y_train)
        return pipeline, lags, rolling_windows, feature_names
