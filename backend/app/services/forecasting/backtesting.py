"""Leakage-safe chronological expanding-window multi-step backtesting engine."""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import numpy as np

from app.schemas.forecast import (
    EvaluationMetrics,
    ModelComparisonEntry,
    ModelName,
    ValidationFoldPoint,
)
from app.services.forecasting.frequency_detection import format_period_label
from app.services.forecasting.metrics import compute_metrics
from app.services.forecasting.models.base_model import BaseForecaster
from app.services.forecasting.models.exponential_smoothing import ExponentialSmoothingForecaster
from app.services.forecasting.models.gradient_boosting import GradientBoostingForecaster
from app.services.forecasting.models.moving_average import MovingAverageForecaster
from app.services.forecasting.models.naive import NaiveForecaster
from app.services.forecasting.models.ridge_forecaster import RidgeForecaster
from app.services.forecasting.models.seasonal_naive import SeasonalNaiveForecaster
from app.services.forecasting.preparation import PreparedTimeSeries


@dataclass
class BacktestModelOutcome:
    entry: ModelComparisonEntry
    forecaster: BaseForecaster
    points: list[ValidationFoldPoint] = field(default_factory=list)
    residuals: list[float] = field(default_factory=list)
    final_parameters: dict = field(default_factory=dict)
    features_used: list[str] = field(default_factory=list)


@dataclass
class BacktestSuiteResult:
    strategy: str
    folds: list[tuple[int, int]]  # (train_end_exclusive, val_end_exclusive)
    validation_horizon: int
    outcomes: dict[ModelName, BacktestModelOutcome]
    confidence_note: str


def build_candidate_models(moving_average_window: int = 3) -> list[BaseForecaster]:
    return [
        NaiveForecaster(),
        SeasonalNaiveForecaster(),
        MovingAverageForecaster(window=moving_average_window),
        ExponentialSmoothingForecaster(),
        RidgeForecaster(),
        GradientBoostingForecaster(),
    ]


def build_chronological_folds(
    series_len: int,
    requested_val_horizon: int | None,
    forecast_horizon: int,
    max_folds: int = 4,
    seasonal_period: int = 1,
) -> tuple[list[tuple[int, int]], int, str, str]:
    """Generate identical strictly chronological expanding-window folds for all models.

    Returns ``(folds, validation_horizon, strategy, confidence_note)``.
    """
    if series_len < 3:
        return [], 1, "none", "Too few observations for chronological validation."

    # Default validation horizon matches forecast horizon where history allows; else safe smaller holdout.
    target_h = requested_val_horizon if requested_val_horizon is not None else forecast_horizon
    max_feasible_h = max(1, series_len // 3)
    val_h = max(1, min(target_h, max_feasible_h))

    # When the series comfortably supports 2 seasonal cycles plus >=2 validation horizons,
    # ensure the earliest fold has >= 2*seasonal_period rows so seasonal models can compete fairly.
    min_train_floor = max(3, val_h)
    if seasonal_period > 1 and series_len >= (2 * seasonal_period + 2 * val_h):
        min_train_floor = max(min_train_floor, 2 * seasonal_period)

    if series_len >= 6 and (series_len - 2 * val_h) >= min_train_floor:
        # Expanding window: allocate up to `max_folds` non-overlapping tails from newest backwards.
        folds_rev: list[tuple[int, int]] = []
        end = series_len
        while len(folds_rev) < max_folds:
            train_end = end - val_h
            if train_end < min_train_floor:
                break
            folds_rev.append((train_end, end))
            end = train_end
        folds = list(reversed(folds_rev))
        if len(folds) >= 2:
            return (
                folds,
                val_h,
                "expanding_window",
                (
                    f"Expanding-window chronological validation across {len(folds)} fold(s) "
                    f"with a {val_h}-step forecast horizon (identical splits for all models)."
                ),
            )

    # Fallback: single chronological holdout (explicit low-confidence warning).
    holdout_h = max(1, min(val_h, series_len - 2))
    return (
        [(series_len - holdout_h, series_len)],
        holdout_h,
        "chronological_holdout",
        (
            f"Single chronological holdout ({holdout_h} step(s)) due to limited history ({series_len} periods). "
            "Validation confidence is low; treat rankings cautiously."
        ),
    )


def run_backtest_suite(
    series: PreparedTimeSeries,
    seasonal_period: int,
    forecast_horizon: int,
    validation_horizon: int | None = None,
    moving_average_window: int = 3,
    non_negative: bool = True,
    max_folds: int = 4,
    candidates: list[BaseForecaster] | None = None,
) -> BacktestSuiteResult:
    """Evaluate all eligible candidate models on identical chronological multi-step folds."""
    values = series.values
    periods = series.periods
    freq = series.frequency
    n = int(len(values))

    folds, val_h, strategy, confidence_note = build_chronological_folds(
        series_len=n,
        requested_val_horizon=validation_horizon,
        forecast_horizon=forecast_horizon,
        max_folds=max_folds,
        seasonal_period=seasonal_period,
    )

    models = candidates if candidates is not None else build_candidate_models(moving_average_window)
    outcomes: dict[ModelName, BacktestModelOutcome] = {}

    if not folds:
        for model in models:
            outcomes[model.model_id] = BacktestModelOutcome(
                entry=ModelComparisonEntry(
                    model_id=model.model_id,
                    display_name=model.display_name,
                    model_type=model.model_type,
                    suitability_rule=model.suitability_rule,
                    status="skipped",
                    skip_or_error_reason="Insufficient history for chronological validation.",
                ),
                forecaster=model,
            )
        return BacktestSuiteResult(
            strategy="none",
            folds=[],
            validation_horizon=val_h,
            outcomes=outcomes,
            confidence_note=confidence_note,
        )

    # Check eligibility against the earliest fold's training length so every evaluated model
    # is scored on the EXACT same validation folds (apples-to-apples!).
    earliest_train_values = values[: folds[0][0]]

    for model in models:
        eligible, skip_reason = model.check_eligibility(
            earliest_train_values, freq, seasonal_period
        )
        if not eligible:
            # Also check full history length in case the series barely misses due to fold split.
            full_ok, _ = model.check_eligibility(values, freq, seasonal_period)
            detail = skip_reason or "Series does not satisfy minimum history requirements."
            if full_ok:
                detail = (
                    f"{detail} (Earliest backtest fold only has {len(earliest_train_values)} "
                    "training periods for fair multi-fold comparison.)"
                )
            outcomes[model.model_id] = BacktestModelOutcome(
                entry=ModelComparisonEntry(
                    model_id=model.model_id,
                    display_name=model.display_name,
                    model_type=model.model_type,
                    suitability_rule=model.suitability_rule,
                    status="skipped",
                    skip_or_error_reason=detail,
                ),
                forecaster=model,
            )
            continue

        started = time.perf_counter()
        actuals_all: list[float] = []
        preds_all: list[float] = []
        points: list[ValidationFoldPoint] = []
        residuals: list[float] = []
        failed_reason: str | None = None

        try:
            for fold_idx, (train_end, val_end) in enumerate(folds, start=1):
                train_v = values[:train_end]
                train_p = periods[:train_end]
                val_v = values[train_end:val_end]
                val_p = periods[train_end:val_end]

                raw_pred, _params, _feats = model.fit_predict(
                    train_values=train_v,
                    train_periods=train_p,
                    future_periods=val_p,
                    frequency=freq,
                    seasonal_period=seasonal_period,
                )
                if non_negative:
                    raw_pred = np.maximum(0.0, raw_pred)

                for actual, pred, per in zip(val_v.tolist(), raw_pred.tolist(), val_p):
                    if not np.isfinite(pred):
                        raise RuntimeError("Model returned non-finite validation prediction.")
                    res = float(actual - pred)
                    actuals_all.append(float(actual))
                    preds_all.append(float(pred))
                    residuals.append(res)
                    points.append(
                        ValidationFoldPoint(
                            fold=fold_idx,
                            timestamp=format_period_label(per, freq),
                            actual=round(float(actual), 4),
                            predicted=round(float(pred), 4),
                            residual=round(res, 4),
                        )
                    )
        except Exception as exc:
            failed_reason = f"Training or validation failed ({type(exc).__name__})."

        runtime_ms = round((time.perf_counter() - started) * 1000.0, 2)

        if failed_reason:
            outcomes[model.model_id] = BacktestModelOutcome(
                entry=ModelComparisonEntry(
                    model_id=model.model_id,
                    display_name=model.display_name,
                    model_type=model.model_type,
                    suitability_rule=model.suitability_rule,
                    status="failed",
                    skip_or_error_reason=failed_reason,
                    runtime_ms=runtime_ms,
                ),
                forecaster=model,
            )
            continue

        metrics: EvaluationMetrics = compute_metrics(
            actuals=actuals_all,
            predictions=preds_all,
            in_sample_series=values[: folds[-1][0]],
        )
        outcomes[model.model_id] = BacktestModelOutcome(
            entry=ModelComparisonEntry(
                model_id=model.model_id,
                display_name=model.display_name,
                model_type=model.model_type,
                suitability_rule=model.suitability_rule,
                status="evaluated",
                metrics=metrics,
                runtime_ms=runtime_ms,
            ),
            forecaster=model,
            points=points,
            residuals=residuals,
        )

    return BacktestSuiteResult(
        strategy=strategy,
        folds=folds,
        validation_horizon=val_h,
        outcomes=outcomes,
        confidence_note=confidence_note,
    )
