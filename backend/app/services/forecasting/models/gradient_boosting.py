"""Scikit-learn HistGradientBoosting recursive multi-step forecaster."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from app.schemas.forecast import ForecastFrequency
from app.services.forecasting.features import (
    build_feature_row,
    build_training_matrix,
    select_feature_spec,
)
from app.services.forecasting.models.base_model import BaseForecaster
from app.utils.serialization import JsonScalar


class GradientBoostingForecaster(BaseForecaster):
    model_id = "hist_gradient_boosting"
    display_name = "HistGradientBoosting (ML)"
    model_type = "ml"
    suitability_rule = "Requires ≥ 30 periods with non-zero variance after feature creation."
    complexity_rank = 5

    def check_eligibility(
        self,
        train_values: np.ndarray,
        frequency: ForecastFrequency,
        seasonal_period: int,
    ) -> tuple[bool, str | None]:
        if len(train_values) < 30:
            return (
                False,
                f"HistGradientBoosting requires at least 30 training periods (found {len(train_values)}).",
            )
        if float(np.std(train_values)) == 0.0:
            return False, "Series is constant (zero variance); baseline models are exact."
        return True, None

    def _build_estimator(self, n_rows: int) -> HistGradientBoostingRegressor:
        return HistGradientBoostingRegressor(
            max_iter=80,
            max_depth=3,
            learning_rate=0.08,
            min_samples_leaf=max(5, min(12, n_rows // 6)),
            l2_regularization=1.0,
            random_state=42,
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
        if len(X_train) < 18:
            raise RuntimeError("Insufficient training rows remained after lag feature creation.")

        estimator = self._build_estimator(len(X_train))
        estimator.fit(X_train, y_train)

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
            pred = float(estimator.predict(X_step)[0])
            if not np.isfinite(pred):
                raise RuntimeError("HistGradientBoosting produced non-finite predictions.")
            preds.append(pred)
            buffer.append(pred)

        params: dict[str, JsonScalar] = {
            "max_iter": 80,
            "max_depth": 3,
            "learning_rate": 0.08,
            "random_state": 42,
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
    ) -> tuple[HistGradientBoostingRegressor, list[int], list[int], list[str]] | None:
        lags, rolling_windows = select_feature_spec(frequency, len(train_values))
        X_train, y_train, feature_names = build_training_matrix(
            train_values, train_periods, frequency, lags, rolling_windows
        )
        if len(X_train) < 18:
            return None
        estimator = self._build_estimator(len(X_train))
        estimator.fit(X_train, y_train)
        return estimator, lags, rolling_windows, feature_names
