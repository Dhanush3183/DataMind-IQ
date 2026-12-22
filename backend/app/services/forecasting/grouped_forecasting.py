"""Independent grouped forecasting for products, categories, or regions."""

from __future__ import annotations

import numpy as np

from app.schemas.forecast import (
    ForecastConfigRequest,
    ForecastFrequency,
    GroupedForecastsPayload,
    GroupForecastSummary,
)
from app.services.analytics.prepared import PreparedDataset, clean_dimension_series
from app.services.forecasting.backtesting import run_backtest_suite
from app.services.forecasting.frequency_detection import (
    SEASONAL_PERIODS,
    build_future_periods,
    format_period_label,
)
from app.services.forecasting.model_selection import select_best_model
from app.services.forecasting.preparation import prepare_time_series
from app.utils.serialization import round_safe

AUTO_TOP_GROUPS = 5
MAX_CONCURRENT_GROUPS = 10


def run_grouped_forecasts(
    prepared: PreparedDataset,
    date_column: str,
    target_column: str,
    frequency: ForecastFrequency,
    horizon: int,
    config: ForecastConfigRequest,
) -> GroupedForecastsPayload:
    """Forecast top 5 (or up to 10 user-selected) independent group time series."""
    group_col = config.group_by
    if not group_col or group_col not in prepared.loaded.dataframe.columns:
        return GroupedForecastsPayload(
            enabled=False,
            selection_note="Select a grouping dimension (e.g., Product or Region) to run grouped forecasts.",
        )

    dim_s = clean_dimension_series(prepared.loaded.dataframe[group_col])
    val_s = (
        prepared.numeric_series[target_column]
        if target_column in prepared.numeric_series
        else None
    )
    if val_s is None and config.aggregation != "count":
        return GroupedForecastsPayload(
            enabled=False,
            group_by=group_col,
            selection_note=f"Target column '{target_column}' is not numeric.",
        )

    valid_mask = dim_s.notna() & prepared.date_series[date_column].notna()
    if val_s is not None:
        valid_mask = valid_mask & val_s.notna()

    if int(valid_mask.sum()) == 0:
        return GroupedForecastsPayload(
            enabled=False,
            group_by=group_col,
            selection_note=f"No valid grouped records exist for '{group_col}'.",
        )

    if config.aggregation == "count" or val_s is None:
        ranking = dim_s[valid_mask].value_counts()
    else:
        ranking = val_s[valid_mask].groupby(dim_s[valid_mask]).sum().sort_values(ascending=False)

    total_groups = int(len(ranking))
    if config.selected_groups:
        requested = [g for g in dict.fromkeys(config.selected_groups) if g in ranking.index]
        chosen_groups = [str(g) for g in requested[:MAX_CONCURRENT_GROUPS]]
        selection_note = (
            f"Forecasting {len(chosen_groups)} user-selected group(s) (limit: {MAX_CONCURRENT_GROUPS})."
        )
        if len(requested) > MAX_CONCURRENT_GROUPS:
            selection_note += f" {len(requested) - MAX_CONCURRENT_GROUPS} extra selection(s) omitted."
    else:
        chosen_groups = [str(g) for g in ranking.index[:AUTO_TOP_GROUPS].tolist()]
        selection_note = (
            f"Automatically selected top {len(chosen_groups)} of {total_groups} group(s) by historical aggregate value."
        )

    seasonal_period = SEASONAL_PERIODS[frequency]
    summaries: list[GroupForecastSummary] = []

    for group_name in chosen_groups:
        g_mask = dim_s == group_name
        g_series = prepare_time_series(
            prepared=prepared,
            date_column=date_column,
            target_column=target_column,
            aggregation=config.aggregation,
            requested_frequency=frequency,
            missing_period_policy=config.missing_period_policy,
            confirm_missing_zero=config.confirm_missing_zero,
            anomaly_policy=config.anomaly_policy,
            row_mask=g_mask,
        )

        hist_total = float(np.sum(g_series.values)) if len(g_series.values) > 0 else None
        if g_series.strict_blocked_reason:
            summaries.append(
                GroupForecastSummary(
                    group=group_name,
                    eligible=False,
                    reason=g_series.strict_blocked_reason,
                    historical_observations=int(len(g_series.values)),
                    historical_aggregate=round_safe(hist_total, 2),
                )
            )
            continue

        if len(g_series.values) < 4:
            summaries.append(
                GroupForecastSummary(
                    group=group_name,
                    eligible=False,
                    reason=f"Insufficient history ({len(g_series.values)} periods; minimum 4 required for grouped forecasting).",
                    historical_observations=int(len(g_series.values)),
                    historical_aggregate=round_safe(hist_total, 2),
                )
            )
            continue

        suite = run_backtest_suite(
            series=g_series,
            seasonal_period=seasonal_period,
            forecast_horizon=min(horizon, max(1, len(g_series.values) // 3)),
            validation_horizon=min(horizon, max(1, len(g_series.values) // 3)),
            moving_average_window=config.moving_average_window,
            non_negative=config.non_negative_target,
            max_folds=3,
        )
        selected, _reason, _manual = select_best_model(
            suite.outcomes, selection_metric=config.selection_metric
        )
        if selected is None or selected.entry.metrics is None:
            summaries.append(
                GroupForecastSummary(
                    group=group_name,
                    eligible=False,
                    reason="No forecasting model succeeded for this group.",
                    historical_observations=int(len(g_series.values)),
                    historical_aggregate=round_safe(hist_total, 2),
                )
            )
            continue

        try:
            future_periods = build_future_periods(g_series.periods[-1], horizon, frequency)
            raw_preds, _params, _feats = selected.forecaster.fit_predict(
                train_values=g_series.values,
                train_periods=g_series.periods,
                future_periods=future_periods,
                frequency=frequency,
                seasonal_period=seasonal_period,
            )
            if config.non_negative_target:
                raw_preds = np.maximum(0.0, raw_preds)
        except Exception:
            summaries.append(
                GroupForecastSummary(
                    group=group_name,
                    eligible=False,
                    reason="Final model fit failed on this group's history.",
                    historical_observations=int(len(g_series.values)),
                    historical_aggregate=round_safe(hist_total, 2),
                )
            )
            continue

        recent_avg = float(np.mean(g_series.values[-min(len(g_series.values), max(3, horizon)) :]))
        f_total = float(np.sum(raw_preds))
        f_avg = float(np.mean(raw_preds))

        if len(raw_preds) >= 2:
            diff = float(raw_preds[-1] - raw_preds[0])
            base = abs(float(raw_preds[0]))
            direction = (
                "flat"
                if base > 0 and (abs(diff) / base) < 0.02
                else ("upward" if diff > 0 else ("downward" if diff < 0 else "flat"))
            )
        else:
            direction = "flat"

        tail_len = min(len(g_series.values), 12)
        summaries.append(
            GroupForecastSummary(
                group=group_name,
                eligible=True,
                historical_observations=int(len(g_series.values)),
                historical_aggregate=round_safe(hist_total, 2),
                recent_period_average=round_safe(recent_avg, 2),
                forecast_aggregate=round_safe(f_total, 2),
                forecast_average=round_safe(f_avg, 2),
                trend_direction=direction,  # type: ignore[arg-type]
                selected_model=selected.entry.model_id,
                selected_model_name=selected.entry.display_name,
                validation_wape=selected.entry.metrics.wape,
                validation_mae=selected.entry.metrics.mae,
                timestamps=[format_period_label(p, frequency) for p in future_periods],
                historical_tail_timestamps=g_series.timestamps[-tail_len:],
                historical_tail_values=[round_safe(float(v), 4) or 0.0 for v in g_series.values[-tail_len:]],
                predictions=[round_safe(float(v), 4) or 0.0 for v in raw_preds.tolist()],
            )
        )

    evaluated_count = sum(1 for g in summaries if g.eligible)
    return GroupedForecastsPayload(
        enabled=evaluated_count > 0,
        group_by=group_col,
        total_groups_found=total_groups,
        evaluated_groups_count=evaluated_count,
        excluded_groups_count=max(0, total_groups - evaluated_count),
        selection_note=selection_note,
        groups=summaries,
    )
