"""Main PredictIQ orchestrator running preparation, backtesting, selection, and forecasting."""

from __future__ import annotations

import numpy as np
from fastapi import status

from app.exceptions import DatasetProcessingError
from app.schemas.dataset import ColumnRole
from app.schemas.forecast import (
    ForecastConfigRequest,
    ForecastDatasetInfo,
    ForecastMetadata,
    ForecastPayload,
    ForecastRunResponse,
    ForecastSuitability,
    HistoricalSeriesPoint,
    SelectedModelInfo,
    ValidationPayload,
)
from app.services.dataset_types import LoadedDataset
from app.services.forecasting.backtesting import run_backtest_suite
from app.services.forecasting.demand_analysis import build_demand_intelligence
from app.services.forecasting.explainability import build_explainability
from app.services.forecasting.frequency_detection import (
    SEASONAL_PERIODS,
    build_future_periods,
    clamp_horizon,
    format_period_label,
)
from app.services.forecasting.grouped_forecasting import run_grouped_forecasts
from app.services.forecasting.model_selection import select_best_model
from app.services.forecasting.prediction_intervals import compute_empirical_intervals
from app.services.forecasting.preparation import (
    build_forecast_prepared_dataset,
    build_suggestions,
    prepare_time_series,
)
from app.services.forecasting.suitability import evaluate_suitability
from app.utils.serialization import round_safe

_VALID_ROLES = {"date", "measure", "dimension", "identifier", "text", "ignore", "unknown"}


def validate_forecast_role_overrides(
    loaded: LoadedDataset,
    role_overrides: dict[str, str] | None,
) -> dict[str, ColumnRole]:
    valid_cols = {h.display_name for h in loaded.headers}
    cleaned: dict[str, ColumnRole] = {}
    for col, role in (role_overrides or {}).items():
        if col not in valid_cols:
            raise DatasetProcessingError(
                status.HTTP_400_BAD_REQUEST,
                "INVALID_COLUMN_MAPPINGS",
                f"Column '{col}' does not exist in this dataset.",
            )
        if role not in _VALID_ROLES:
            raise DatasetProcessingError(
                status.HTTP_400_BAD_REQUEST,
                "INVALID_COLUMN_MAPPINGS",
                f"Invalid role '{role}' for column '{col}'.",
            )
        cleaned[col] = role  # type: ignore[assignment]
    return cleaned


def run_forecast(
    loaded: LoadedDataset,
    role_overrides: dict[str, str] | None = None,
    config: ForecastConfigRequest | None = None,
    include_grouped: bool = True,
) -> ForecastRunResponse:
    """Execute complete stateless PredictIQ pipeline on a single parsed LoadedDataset."""
    cfg = config or ForecastConfigRequest()
    roles = validate_forecast_role_overrides(loaded, role_overrides)
    valid_cols = {h.display_name for h in loaded.headers}

    for field_name, val in (
        ("date_column", cfg.date_column),
        ("target_column", cfg.target_column),
        ("group_by", cfg.group_by),
    ):
        if val is not None and val != "" and val not in valid_cols:
            raise DatasetProcessingError(
                status.HTTP_400_BAD_REQUEST,
                "INVALID_FORECAST_CONFIG",
                f"Selected {field_name} '{val}' does not exist in this dataset.",
            )

    prepared = build_forecast_prepared_dataset(loaded, roles, cfg)
    suggestions = build_suggestions(prepared, group_by=cfg.group_by)

    dataset_info = ForecastDatasetInfo(
        filename=loaded.filename,
        file_type=loaded.file_type,
        row_count=int(len(loaded.dataframe)),
        column_count=int(len(loaded.headers)),
        sheet_name=loaded.selected_sheet,
    )

    date_col = (
        cfg.date_column
        if (cfg.date_column and cfg.date_column in prepared.date_series)
        else suggestions.date_column
    )
    target_col = (
        cfg.target_column
        if (cfg.target_column and cfg.target_column in prepared.numeric_series)
        else suggestions.target_column
    )

    if not date_col or date_col not in prepared.date_series:
        return ForecastRunResponse(
            status="unavailable",
            dataset=dataset_info,
            suggestions=suggestions,
            forecast_metadata=ForecastMetadata(currency=prepared.currency),
            suitability=ForecastSuitability(
                status="unsupported",
                valid_observations=0,
                observed_periods=0,
                missing_periods=0,
                reason="No valid date/time column is available. Conventional time-series forecasting requires a date column.",
            ),
            limitations=["Upload a dataset containing a recognizable date column or override a column's role to Date."],
        )

    if cfg.aggregation != "count" and (not target_col or target_col not in prepared.numeric_series):
        return ForecastRunResponse(
            status="unavailable",
            dataset=dataset_info,
            suggestions=suggestions,
            forecast_metadata=ForecastMetadata(date_column=date_col, currency=prepared.currency),
            suitability=ForecastSuitability(
                status="unsupported",
                valid_observations=0,
                observed_periods=0,
                missing_periods=0,
                reason="No valid numeric target column is available for forecasting.",
            ),
            limitations=["Select a numerical target column or switch aggregation to Count."],
        )

    effective_target = target_col or date_col
    series = prepare_time_series(
        prepared=prepared,
        date_column=date_col,
        target_column=effective_target,
        aggregation=cfg.aggregation,
        requested_frequency=cfg.frequency,
        missing_period_policy=cfg.missing_period_policy,
        confirm_missing_zero=cfg.confirm_missing_zero,
        anomaly_policy=cfg.anomaly_policy,
    )

    suitability = evaluate_suitability(series)
    history_points = [
        HistoricalSeriesPoint(
            timestamp=ts,
            value=round_safe(float(val), 4) or 0.0,
            is_imputed=imp,
            was_clipped=clip,
        )
        for ts, val, imp, clip in zip(
            series.timestamps, series.values.tolist(), series.imputed_mask, series.clipped_mask
        )
    ]

    if suitability.status in {"insufficient_data", "unsupported"}:
        return ForecastRunResponse(
            status="unavailable",
            dataset=dataset_info,
            suggestions=suggestions,
            forecast_metadata=ForecastMetadata(
                date_column=date_col,
                target_column=effective_target,
                target_kind=series.target_kind,
                aggregation=cfg.aggregation,
                frequency=series.frequency,
                missing_period_policy=cfg.missing_period_policy,
                anomaly_policy=cfg.anomaly_policy,
                non_negative_target=cfg.non_negative_target,
                imputed_periods_count=series.imputed_periods_count,
                outliers_clipped_count=series.outliers_clipped_count,
                currency=prepared.currency,
                warnings=suitability.warnings,
            ),
            suitability=suitability,
            history=history_points,
            limitations=[suitability.reason or "Dataset is not suitable for forecasting."],
        )

    horizon, horizon_warnings = clamp_horizon(series.frequency, cfg.horizon, len(series.values))
    all_warnings = list(dict.fromkeys([*suitability.warnings, *horizon_warnings]))
    seasonal_period = SEASONAL_PERIODS[series.frequency]

    suite = run_backtest_suite(
        series=series,
        seasonal_period=seasonal_period,
        forecast_horizon=horizon,
        validation_horizon=cfg.validation_horizon,
        moving_average_window=cfg.moving_average_window,
        non_negative=cfg.non_negative_target,
    )

    selected, selection_reason, is_manual = select_best_model(
        suite.outcomes,
        selection_metric=cfg.selection_metric,
        manual_model=cfg.manual_model,
    )
    comparison_entries = [out.entry for out in suite.outcomes.values()]

    if selected is None or selected.entry.metrics is None:
        return ForecastRunResponse(
            status="unavailable",
            dataset=dataset_info,
            suggestions=suggestions,
            forecast_metadata=ForecastMetadata(
                date_column=date_col,
                target_column=effective_target,
                target_kind=series.target_kind,
                aggregation=cfg.aggregation,
                frequency=series.frequency,
                seasonal_period=seasonal_period if seasonal_period > 1 else None,
                horizon=horizon,
                validation_horizon=suite.validation_horizon,
                history_start=series.timestamps[0] if series.timestamps else None,
                history_end=series.timestamps[-1] if series.timestamps else None,
                missing_period_policy=cfg.missing_period_policy,
                anomaly_policy=cfg.anomaly_policy,
                non_negative_target=cfg.non_negative_target,
                imputed_periods_count=series.imputed_periods_count,
                outliers_clipped_count=series.outliers_clipped_count,
                validation_strategy=suite.strategy,
                validation_folds=len(suite.folds),
                currency=prepared.currency,
                warnings=all_warnings,
            ),
            suitability=suitability,
            history=history_points,
            model_comparison=comparison_entries,
            limitations=["All eligible forecasting models failed to produce valid predictions."],
        )

    # Retrain selected model on ALL valid historical data.
    future_periods = build_future_periods(series.periods[-1], horizon, series.frequency)
    try:
        raw_preds, final_params, features_used = selected.forecaster.fit_predict(
            train_values=series.values,
            train_periods=series.periods,
            future_periods=future_periods,
            frequency=series.frequency,
            seasonal_period=seasonal_period,
        )
        if cfg.non_negative_target:
            raw_preds = np.maximum(0.0, raw_preds)
    except Exception as exc:
        raise DatasetProcessingError(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "FORECAST_FIT_FAILED",
            f"Final forecast fit failed for {selected.entry.display_name} ({type(exc).__name__}). Try selecting a different model.",
        ) from exc

    future_labels = [format_period_label(p, series.frequency) for p in future_periods]
    preds_rounded = [round_safe(float(v), 4) or 0.0 for v in raw_preds.tolist()]

    l80, u80, l95, u95, interval_type, interval_note = compute_empirical_intervals(
        predictions=raw_preds,
        residuals=selected.residuals,
        non_negative=cfg.non_negative_target,
    )

    peak_idx = int(np.argmax(raw_preds))
    low_idx = int(np.argmin(raw_preds))
    total_applicable = cfg.aggregation in {"sum", "count"}

    forecast_payload = ForecastPayload(
        timestamps=future_labels,
        predictions=preds_rounded,
        lower_80=l80,
        upper_80=u80,
        lower_95=l95,
        upper_95=u95,
        interval_type=interval_type,  # type: ignore[arg-type]
        interval_note=interval_note,
        total_predicted=round_safe(float(np.sum(raw_preds)), 2) if total_applicable else None,
        average_predicted=round_safe(float(np.mean(raw_preds)), 2),
        peak_period=future_labels[peak_idx],
        peak_value=round_safe(float(raw_preds[peak_idx]), 2),
        low_period=future_labels[low_idx],
        low_value=round_safe(float(raw_preds[low_idx]), 2),
        total_is_applicable=total_applicable,
    )

    validation_payload = ValidationPayload(
        strategy=suite.strategy,
        folds=len(suite.folds),
        validation_horizon=suite.validation_horizon,
        metrics=selected.entry.metrics,
        points=selected.points,
        confidence_note=suite.confidence_note,
    )

    explainability = build_explainability(
        outcome=selected,
        series=series,
        selection_reason=selection_reason,
        final_parameters=final_params,
        features_used=features_used,
        validation_strategy=suite.strategy,
    )

    grouped_payload = None
    if include_grouped and cfg.group_by:
        grouped_payload = run_grouped_forecasts(
            prepared=prepared,
            date_column=date_col,
            target_column=effective_target,
            frequency=series.frequency,
            horizon=horizon,
            config=cfg,
        )

    demand_payload = build_demand_intelligence(
        series=series,
        forecast=forecast_payload,
        group_summaries=grouped_payload.groups if grouped_payload else None,
    )

    limitations = list(dict.fromkeys([*prepared.limitations, *explainability.limitations]))

    return ForecastRunResponse(
        status="success",
        dataset=dataset_info,
        suggestions=suggestions,
        forecast_metadata=ForecastMetadata(
            date_column=date_col,
            target_column=effective_target,
            target_kind=series.target_kind,
            aggregation=cfg.aggregation,
            frequency=series.frequency,
            seasonal_period=seasonal_period if seasonal_period > 1 else None,
            horizon=horizon,
            validation_horizon=suite.validation_horizon,
            history_start=series.timestamps[0],
            history_end=series.timestamps[-1],
            forecast_start=future_labels[0],
            forecast_end=future_labels[-1],
            missing_period_policy=cfg.missing_period_policy,
            anomaly_policy=cfg.anomaly_policy,
            non_negative_target=cfg.non_negative_target,
            outliers_clipped_count=series.outliers_clipped_count,
            imputed_periods_count=series.imputed_periods_count,
            validation_strategy=suite.strategy,
            validation_folds=len(suite.folds),
            currency=prepared.currency,
            warnings=all_warnings,
        ),
        suitability=suitability,
        history=history_points,
        model_comparison=comparison_entries,
        selected_model=SelectedModelInfo(
            model_id=selected.entry.model_id,
            display_name=selected.entry.display_name,
            model_type=selected.entry.model_type,
            selection_reason=selection_reason,
            selection_metric=cfg.selection_metric,
            manual_override=is_manual,
            parameters=final_params,
            metrics=selected.entry.metrics,
            runtime_ms=selected.entry.runtime_ms,
        ),
        forecast=forecast_payload,
        validation=validation_payload,
        explainability=explainability,
        grouped_forecasts=grouped_payload,
        demand_intelligence=demand_payload,
        limitations=limitations,
    )
