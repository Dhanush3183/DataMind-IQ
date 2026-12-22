"""Model-specific, honest explainability without heavy SHAP dependencies."""

from __future__ import annotations

import numpy as np
from sklearn.inspection import permutation_importance

from app.schemas.forecast import ExplainabilityPayload, FeatureImportanceItem
from app.services.forecasting.backtesting import BacktestModelOutcome
from app.services.forecasting.features import build_training_matrix, feature_group_for_name
from app.services.forecasting.models.gradient_boosting import GradientBoostingForecaster
from app.services.forecasting.models.ridge_forecaster import RidgeForecaster
from app.services.forecasting.preparation import PreparedTimeSeries
from app.utils.serialization import JsonScalar, round_safe


def _compute_holdout_permutation_importance(
    outcome: BacktestModelOutcome,
    series: PreparedTimeSeries,
) -> tuple[list[FeatureImportanceItem], str | None]:
    """Compute held-out chronological validation permutation importance for ML models."""
    values = series.values
    periods = series.periods
    if len(values) < 28:
        return [], "Insufficient history to compute held-out permutation feature importance."

    split_idx = max(18, int(len(values) * 0.75))
    train_v, train_p = values[:split_idx], periods[:split_idx]
    model = outcome.forecaster

    try:
        if isinstance(model, RidgeForecaster):
            fitted = model.fit_model(train_v, train_p, series.frequency)
        elif isinstance(model, GradientBoostingForecaster):
            fitted = model.fit_model(train_v, train_p, series.frequency)
        else:
            return [], None

        if fitted is None:
            return [], "Insufficient rows remained after lag creation to compute importance."

        estimator, lags, rolling_windows, feature_names = fitted
        # Build features strictly over full causal array, then slice ONLY the held-out rows.
        X_all, y_all, _ = build_training_matrix(
            values, periods, series.frequency, lags, rolling_windows
        )
        max_lookback = max([0, *lags, *rolling_windows])
        val_start_row = max(0, split_idx - max_lookback)
        X_val = X_all.iloc[val_start_row:]
        y_val = y_all[val_start_row:]

        if len(X_val) < 5:
            return [], "Held-out chronological slice was too small for permutation importance."

        perm = permutation_importance(
            estimator,
            X_val,
            y_val,
            n_repeats=5,
            random_state=42,
            scoring="neg_mean_absolute_error",
        )
        raw_means = perm.importances_mean
        positive_total = float(np.sum(np.maximum(0.0, raw_means)))
        items: list[FeatureImportanceItem] = []
        for fname, val in zip(feature_names, raw_means):
            score = max(0.0, float(val))
            normalized = (score / positive_total * 100.0) if positive_total > 0 else 0.0
            items.append(
                FeatureImportanceItem(
                    feature=fname,
                    importance=round_safe(normalized, 2) or 0.0,
                    group=feature_group_for_name(fname),  # type: ignore[arg-type]
                )
            )
        items.sort(key=lambda i: i.importance, reverse=True)
        return (
            items[:10],
            (
                "Permutation importance measured on held-out chronological data "
                "(normalized % MAE impact). Reflects model reliance only—not business causality."
            ),
        )
    except Exception:
        return [], "Feature importance could not be computed cleanly for this series."


def build_explainability(
    outcome: BacktestModelOutcome,
    series: PreparedTimeSeries,
    selection_reason: str,
    final_parameters: dict[str, JsonScalar],
    features_used: list[str],
    validation_strategy: str,
) -> ExplainabilityPayload:
    """Produce concise, strictly truthful explanation matching actual fitted parameters."""
    mid = outcome.entry.model_id
    why_selected: list[str] = [selection_reason]
    limitations: list[str] = [
        "Forecasts assume historical patterns remain reasonably relevant; sudden external shocks are not predictable from this series alone.",
        "Model performance is measured on past chronological folds and does not guarantee future accuracy.",
    ]
    feature_importance: list[FeatureImportanceItem] = []
    importance_note: str | None = None

    if mid == "naive":
        summary = (
            "Naive Baseline projects the most recent observed period forward unchanged. "
            "It provides an honest benchmark and avoids overfitting short or noisy histories."
        )
        why_selected.append("Uses only the last valid historical value with zero learned parameters.")
        limitations.append("Cannot capture ongoing upward/downward trends or repeating seasonal cycles.")

    elif mid == "seasonal_naive":
        sp = final_parameters.get("seasonal_period")
        summary = (
            f"Seasonal Naive repeats the previous complete seasonal cycle (period = {sp}). "
            "Suitable when repeating calendar patterns dominate."
        )
        why_selected.append(f"History contained at least 2 full seasonal cycles of {sp} periods.")
        limitations.append("Does not adjust for long-term level shifts or emerging trends.")

    elif mid == "moving_average":
        win = final_parameters.get("window")
        summary = (
            f"Moving Average forecasts recursively using the arithmetic mean of the most recent "
            f"{win} period(s)."
        )
        why_selected.append("Smooths short-term random fluctuations without assuming a parametric trend.")
        limitations.append("Flat multi-step predictions tend to lag sustained trends or seasonality.")

    elif mid == "exponential_smoothing":
        trend = final_parameters.get("trend", "none")
        damped = final_parameters.get("damped_trend", False)
        seasonal = final_parameters.get("seasonal", "none")
        sp = final_parameters.get("seasonal_period")
        summary = (
            f"Holt-Winters Exponential Smoothing fitted with level=true, trend={trend}"
            f"{' (damped)' if damped else ''}, seasonal={seasonal}"
            f"{f' (period={sp})' if sp else ''}."
        )
        if trend != "none":
            why_selected.append(
                f"Included an additive trend component{' with damping' if damped else ''} selected strictly on training data AIC."
            )
        if seasonal != "none":
            why_selected.append(
                f"Included {seasonal} seasonality (period={sp}) because sufficient complete cycles were available."
            )
        else:
            why_selected.append("Seasonal component omitted because history did not warrant or support it.")
        limitations.append("Parameter stability can degrade on sparse or heavily intermittent series.")

    elif mid in {"ridge", "hist_gradient_boosting"}:
        model_label = "Regularized Ridge Regression" if mid == "ridge" else "HistGradientBoosting Regressor"
        summary = (
            f"{model_label} trained on strictly causal historical lag, rolling, trend, and calendar features "
            f"using recursive multi-step prediction."
        )
        why_selected.append(
            f"Used {len(features_used)} leakage-safe engineered feature(s) fitted strictly on past training windows."
        )
        feature_importance, importance_note = _compute_holdout_permutation_importance(outcome, series)
        limitations.append(
            "Recursive multi-step forecasts feed earlier predictions back into lag features, so errors can compound over longer horizons."
        )
        if mid == "hist_gradient_boosting":
            limitations.append(
                "Tree-based models cannot extrapolate trends beyond historical value ranges cleanly without strong trend signals."
            )
    else:
        summary = f"Evaluated using {validation_strategy} validation."

    if series.missing_periods > 0:
        limitations.append(
            f"{series.missing_periods} missing historical period(s) were handled via '{series.missing_period_policy}' policy."
        )

    return ExplainabilityPayload(
        model_id=mid,
        display_name=outcome.entry.display_name,
        summary=summary,
        why_selected=why_selected,
        components=final_parameters,
        features_used=features_used,
        feature_importance=feature_importance,
        importance_note=importance_note,
        limitations=limitations,
    )
