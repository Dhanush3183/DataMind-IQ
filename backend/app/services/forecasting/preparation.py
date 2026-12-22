"""Reusable, non-mutating time-series preparation & column suggestion service."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from app.schemas.analysis import AggregationMethod, AnalysisConfigRequest
from app.schemas.dataset import ColumnRole
from app.schemas.forecast import (
    AnomalyPolicy,
    ForecastConfigRequest,
    ForecastFrequency,
    ForecastSuggestions,
    MissingPeriodPolicy,
    TargetKind,
)
from app.services.analytics.prepared import (
    PreparedDataset,
    clean_dimension_series,
    matches_any_token,
    prepare_dataset_for_analysis,
)
from app.services.dataset_types import LoadedDataset
from app.services.forecasting.frequency_detection import (
    PANDAS_PERIOD_FREQ,
    detect_frequency,
    format_period_label,
)

_STOCK_TOKENS = ("stock", "inventory", "on_hand", "qty_on_hand", "available_stock", "current_stock")
_LEAD_TIME_TOKENS = ("lead_time", "lead_days", "replenishment_days", "delivery_days")
_UNIT_PRICE_TOKENS = ("unit_price", "item_price", "selling_price", "price")
_MAX_PERIOD_GRID = 2000


@dataclass
class PreparedTimeSeries:
    """Clean, regularized single time series derived without mutating raw data."""

    date_column: str
    target_column: str
    target_kind: TargetKind
    aggregation: AggregationMethod
    frequency: ForecastFrequency
    is_regular: bool
    periods: list[pd.Period]
    timestamps: list[str]
    values: np.ndarray
    imputed_mask: list[bool]
    clipped_mask: list[bool]
    valid_observations: int
    observed_periods: int
    missing_periods: int
    imputed_periods_count: int
    outliers_clipped_count: int
    duplicate_timestamps_aggregated: int
    missing_period_policy: MissingPeriodPolicy
    anomaly_policy: AnomalyPolicy
    warnings: list[str] = field(default_factory=list)
    strict_blocked_reason: str | None = None


def infer_target_kind(target_column: str | None, prepared: PreparedDataset) -> TargetKind:
    if not target_column:
        return "generic"
    if target_column == prepared.quantity_col or matches_any_token(
        target_column, ("quantity", "qty", "units_sold", "units", "demand")
    ):
        return "demand"
    if target_column == prepared.revenue_col or matches_any_token(
        target_column, ("revenue", "sales", "net_sales", "gross_sales", "turnover", "total_sales")
    ):
        return "revenue"
    if matches_any_token(target_column, ("orders", "order_count", "transactions", "txn_count")):
        return "orders"
    return "generic"


def build_forecast_prepared_dataset(
    loaded: LoadedDataset,
    role_overrides: dict[str, ColumnRole],
    config: ForecastConfigRequest,
) -> PreparedDataset:
    """Reuse Phase 3 PreparedDataset cleanly so parsing happens once per request."""
    analysis_cfg = AnalysisConfigRequest(
        date_column=config.date_column,
        primary_metric=config.target_column,
        group_by=config.group_by,
        aggregation=config.aggregation,
        currency=config.currency,
    )
    return prepare_dataset_for_analysis(loaded, role_overrides, analysis_cfg)


def build_suggestions(prepared: PreparedDataset, group_by: str | None = None) -> ForecastSuggestions:
    measure_names = [opt.name for opt in prepared.options.numeric_columns]
    stock_col = next((c for c in measure_names if matches_any_token(c, _STOCK_TOKENS)), None)
    lead_time_col = next((c for c in measure_names if matches_any_token(c, _LEAD_TIME_TOKENS)), None)
    unit_price_col = next((c for c in measure_names if matches_any_token(c, _UNIT_PRICE_TOKENS)), None)

    active_group_col = group_by or prepared.product_col or prepared.category_col or prepared.default_group_by
    available_groups: list[str] = []
    if active_group_col and active_group_col in prepared.loaded.dataframe.columns:
        cleaned = clean_dimension_series(prepared.loaded.dataframe[active_group_col]).dropna()
        available_groups = [str(x) for x in cleaned.value_counts().index[:50].tolist()]

    # Prefer quantity for demand forecasting or revenue when present.
    suggested_target = prepared.revenue_col or prepared.quantity_col or prepared.default_primary_metric

    return ForecastSuggestions(
        date_column=prepared.default_date_col,
        target_column=suggested_target,
        group_by=active_group_col,
        quantity_column=prepared.quantity_col,
        revenue_column=prepared.revenue_col,
        unit_price_column=unit_price_col,
        stock_column=stock_col,
        lead_time_column=lead_time_col,
        date_columns=prepared.options.date_columns,
        numeric_columns=prepared.options.numeric_columns,
        dimension_columns=prepared.options.dimension_columns,
        available_groups=available_groups,
    )


def _aggregate_group(grouped: pd.core.groupby.SeriesGroupBy, agg: AggregationMethod) -> pd.Series:
    if agg == "sum":
        return grouped.sum()
    if agg == "mean":
        return grouped.mean()
    if agg == "median":
        return grouped.median()
    return grouped.count()


def prepare_time_series(
    prepared: PreparedDataset,
    date_column: str,
    target_column: str,
    aggregation: AggregationMethod = "sum",
    requested_frequency: ForecastFrequency | None = None,
    missing_period_policy: MissingPeriodPolicy = "zero",
    confirm_missing_zero: bool = False,
    anomaly_policy: AnomalyPolicy = "keep",
    row_mask: pd.Series | None = None,
) -> PreparedTimeSeries:
    """Aggregate, regularize, and optionally impute/clip a single historical series."""
    warnings: list[str] = []
    target_kind = infer_target_kind(target_column, prepared)

    dt_s = prepared.date_series[date_column]
    if aggregation == "count":
        val_s = pd.Series(1.0, index=dt_s.index, dtype="float64")
    else:
        val_s = prepared.numeric_series[target_column]

    frame = pd.DataFrame({"dt": dt_s, "val": val_s})
    if row_mask is not None:
        frame = frame.loc[row_mask]

    valid = frame.dropna(subset=["dt", "val"]).sort_values("dt")
    valid_observations = int(len(valid))

    if prepared.date_ambiguous.get(date_column, False):
        warnings.append(
            f"Date order in '{date_column}' is ambiguous (DD/MM vs MM/DD). Verify historical period alignment."
        )

    if valid_observations == 0:
        return PreparedTimeSeries(
            date_column=date_column,
            target_column=target_column,
            target_kind=target_kind,
            aggregation=aggregation,
            frequency=requested_frequency or "monthly",
            is_regular=False,
            periods=[],
            timestamps=[],
            values=np.asarray([], dtype=float),
            imputed_mask=[],
            clipped_mask=[],
            valid_observations=0,
            observed_periods=0,
            missing_periods=0,
            imputed_periods_count=0,
            outliers_clipped_count=0,
            duplicate_timestamps_aggregated=0,
            missing_period_policy=missing_period_policy,
            anomaly_policy=anomaly_policy,
            warnings=warnings,
            strict_blocked_reason="No valid paired date and numeric target observations exist.",
        )

    detected_freq, is_regular = detect_frequency(valid["dt"])
    frequency: ForecastFrequency = requested_frequency or detected_freq
    freq_code = PANDAS_PERIOD_FREQ[frequency]

    periods_col = valid["dt"].dt.to_period(freq_code)
    dup_timestamps = int(len(valid) - periods_col.nunique())

    grouped = valid.groupby(periods_col, sort=True)["val"]
    agg_s = _aggregate_group(grouped, aggregation).sort_index()
    observed_periods = int(len(agg_s))

    if observed_periods == 1:
        only_p = agg_s.index[0]
        return PreparedTimeSeries(
            date_column=date_column,
            target_column=target_column,
            target_kind=target_kind,
            aggregation=aggregation,
            frequency=frequency,
            is_regular=False,
            periods=[only_p],
            timestamps=[format_period_label(only_p, frequency)],
            values=np.asarray([float(agg_s.iloc[0])], dtype=float),
            imputed_mask=[False],
            clipped_mask=[False],
            valid_observations=valid_observations,
            observed_periods=1,
            missing_periods=0,
            imputed_periods_count=0,
            outliers_clipped_count=0,
            duplicate_timestamps_aggregated=dup_timestamps,
            missing_period_policy=missing_period_policy,
            anomaly_policy=anomaly_policy,
            warnings=warnings,
        )

    full_range = pd.period_range(start=agg_s.index[0], end=agg_s.index[-1], freq=freq_code)
    if len(full_range) > _MAX_PERIOD_GRID:
        # Avoid allocating huge sparse grids when dates span centuries or sparse outliers.
        warnings.append(
            f"Calendar grid ({len(full_range)} periods) is too wide for full regularization; using observed periods only."
        )
        full_periods = list(agg_s.index)
        missing_periods = 0
        reindexed = agg_s.astype(float)
    else:
        reindexed = agg_s.reindex(full_range).astype(float)
        full_periods = list(full_range)
        missing_periods = int(reindexed.isna().sum())

    imputed_mask = [bool(pd.isna(v)) for v in reindexed.tolist()]
    imputed_count = 0
    strict_blocked_reason: str | None = None

    if missing_periods > 0:
        if missing_period_policy == "strict":
            strict_blocked_reason = (
                f"{missing_periods} missing {frequency} period(s) detected and policy is set to 'Do not fill'. "
                "Choose a fill policy (zero, interpolate, or forward fill) to regularize the series."
            )
            filled = reindexed.dropna()
            full_periods = list(filled.index)
            reindexed = filled
            imputed_mask = [False] * len(reindexed)
        elif missing_period_policy == "zero":
            if not confirm_missing_zero:
                warnings.append(
                    f"{missing_periods} missing {frequency} period(s) were filled with 0. "
                    "Verify whether missing dates mean zero activity rather than missing records."
                )
            else:
                warnings.append(
                    f"{missing_periods} missing {frequency} period(s) filled with 0 (confirmed by user)."
                )
            reindexed = reindexed.fillna(0.0)
            imputed_count = missing_periods
        elif missing_period_policy == "interpolate":
            reindexed = reindexed.interpolate(method="linear").bfill().ffill()
            imputed_count = missing_periods
            warnings.append(
                f"{missing_periods} missing {frequency} period(s) filled via linear interpolation."
            )
        else:  # ffill
            reindexed = reindexed.ffill().bfill()
            imputed_count = missing_periods
            warnings.append(
                f"{missing_periods} missing {frequency} period(s) filled via forward fill."
            )

    values = reindexed.to_numpy(dtype=float)
    clipped_mask = [False] * len(values)
    outliers_clipped = 0

    if anomaly_policy == "clip_iqr" and len(values) >= 6:
        q1 = float(np.quantile(values, 0.25))
        q3 = float(np.quantile(values, 0.75))
        iqr = q3 - q1
        if iqr > 0:
            low = q1 - 1.5 * iqr
            high = q3 + 1.5 * iqr
            clipped = np.clip(values, low, high)
            diff_mask = clipped != values
            outliers_clipped = int(np.sum(diff_mask))
            if outliers_clipped > 0:
                clipped_mask = [bool(x) for x in diff_mask]
                values = clipped
                warnings.append(
                    f"{outliers_clipped} period(s) clipped to IQR bounds [{low:,.2f}, {high:,.2f}] before model fitting."
                )

    timestamps = [format_period_label(p, frequency) for p in full_periods]

    return PreparedTimeSeries(
        date_column=date_column,
        target_column=target_column,
        target_kind=target_kind,
        aggregation=aggregation,
        frequency=frequency,
        is_regular=is_regular and missing_periods == 0,
        periods=full_periods,
        timestamps=timestamps,
        values=values,
        imputed_mask=imputed_mask,
        clipped_mask=clipped_mask,
        valid_observations=valid_observations,
        observed_periods=observed_periods,
        missing_periods=missing_periods,
        imputed_periods_count=imputed_count,
        outliers_clipped_count=outliers_clipped,
        duplicate_timestamps_aggregated=dup_timestamps,
        missing_period_policy=missing_period_policy,
        anomaly_policy=anomaly_policy,
        warnings=warnings,
        strict_blocked_reason=strict_blocked_reason,
    )
