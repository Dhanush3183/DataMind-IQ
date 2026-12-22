"""Statsmodels Holt-Winters Exponential Smoothing forecaster (strictly conservative)."""

from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from app.schemas.forecast import ForecastFrequency
from app.services.forecasting.models.base_model import BaseForecaster
from app.utils.serialization import JsonScalar


class ExponentialSmoothingForecaster(BaseForecaster):
    model_id = "exponential_smoothing"
    display_name = "Exponential Smoothing"
    model_type = "statistical"
    suitability_rule = "Requires ≥ 10 periods (seasonality only when ≥ 2 full seasonal cycles exist)."
    complexity_rank = 3

    def check_eligibility(
        self,
        train_values: np.ndarray,
        frequency: ForecastFrequency,
        seasonal_period: int,
    ) -> tuple[bool, str | None]:
        if len(train_values) < 10:
            return (
                False,
                f"Exponential Smoothing requires at least 10 training periods (found {len(train_values)}).",
            )
        if float(np.std(train_values)) == 0.0:
            return False, "Series is constant (zero variance); baseline models are exact."
        return True, None

    def fit_predict(
        self,
        train_values: np.ndarray,
        train_periods: list[pd.Period],
        future_periods: list[pd.Period],
        frequency: ForecastFrequency,
        seasonal_period: int,
    ) -> tuple[np.ndarray, dict[str, JsonScalar], list[str]]:
        n = len(train_values)
        use_seasonal = seasonal_period > 1 and n >= seasonal_period * 2
        strictly_positive = bool(np.all(train_values > 0))

        # Keep candidate search compact & leakage-safe (fitted strictly on training data!).
        candidates: list[tuple[str | None, bool, str | None, int | None]] = [
            ("add", True, "add", seasonal_period) if use_seasonal else ("add", True, None, None),
            ("add", False, None, None),
            (None, False, None, None),
        ]
        if use_seasonal and strictly_positive:
            candidates.insert(1, ("add", True, "mul", seasonal_period))

        best_fit = None
        best_aic = float("inf")
        best_spec: tuple[str | None, bool, str | None, int | None] | None = None

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            for trend_type, damped, seasonal_type, s_period in candidates:
                try:
                    model = ExponentialSmoothing(
                        train_values,
                        trend=trend_type,
                        damped_trend=damped if trend_type is not None else False,
                        seasonal=seasonal_type,
                        seasonal_periods=s_period if seasonal_type is not None else None,
                        initialization_method="estimated",
                    )
                    fit = model.fit(optimized=True, remove_bias=False)
                    score = float(getattr(fit, "aic", float("inf")))
                    if not np.isfinite(score):
                        score = float(np.mean((fit.fittedvalues - train_values) ** 2))
                    if score < best_aic and np.isfinite(score):
                        best_aic = score
                        best_fit = fit
                        best_spec = (trend_type, damped, seasonal_type, s_period)
                except Exception:
                    continue

        if best_fit is None or best_spec is None:
            raise RuntimeError("Exponential Smoothing failed to converge on this series.")

        raw_preds = np.asarray(best_fit.forecast(len(future_periods)), dtype=float)
        if not np.all(np.isfinite(raw_preds)):
            raise RuntimeError("Exponential Smoothing produced non-finite forecast values.")

        trend_type, damped, seasonal_type, s_period = best_spec
        params: dict[str, JsonScalar] = {
            "level": True,
            "trend": trend_type or "none",
            "damped_trend": bool(damped and trend_type is not None),
            "seasonal": seasonal_type or "none",
            "seasonal_period": s_period if seasonal_type is not None else None,
        }
        return raw_preds, params, []
