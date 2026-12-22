"""Inventory Intelligence calculations (strictly gated on stock & lead-time inputs)."""

from __future__ import annotations

import numpy as np

from app.schemas.dataset import ColumnRole
from app.schemas.forecast import (
    ForecastConfigRequest,
    InventoryConfigRequest,
    InventoryItemResult,
    InventoryRunResponse,
)
from app.services.analytics.prepared import clean_dimension_series
from app.services.dataset_types import LoadedDataset
from app.services.forecasting.forecast_engine import run_forecast
from app.services.forecasting.preparation import (
    build_forecast_prepared_dataset,
    build_suggestions,
)
from app.utils.serialization import round_safe


def _estimate_lead_time_demand(predictions: list[float], lead_time_periods: float) -> float:
    """Sum predicted demand across the replenishment lead-time duration safely."""
    if not predictions or lead_time_periods <= 0:
        return 0.0
    full_steps = int(lead_time_periods)
    frac = lead_time_periods - full_steps
    total = 0.0

    for i in range(full_steps):
        idx = min(i, len(predictions) - 1)
        total += float(predictions[idx])
    if frac > 0:
        idx = min(full_steps, len(predictions) - 1)
        total += float(predictions[idx]) * frac
    return total


def _evaluate_inventory_item(
    group: str,
    predictions: list[float],
    current_stock: float | None,
    reserved_stock: float,
    lead_time_periods: float | None,
    safety_stock: float,
    safety_is_user_assumption: bool,
    frequency: str | None,
) -> InventoryItemResult:
    if current_stock is None:
        return InventoryItemResult(
            group=group,
            eligible=False,
            reason="Inventory recommendations are unavailable because current stock information is missing.",
            status="unavailable",
        )
    if lead_time_periods is None or lead_time_periods <= 0:
        return InventoryItemResult(
            group=group,
            eligible=False,
            reason="Lead-time duration (in forecast periods) is required to estimate lead-time demand and reorder point.",
            current_stock=round_safe(current_stock, 2),
            status="unavailable",
        )

    available = max(0.0, current_stock - max(0.0, reserved_stock))
    lead_demand = _estimate_lead_time_demand(predictions, lead_time_periods)
    avg_demand = float(np.mean(predictions)) if predictions else 0.0
    coverage = (available / avg_demand) if avg_demand > 0 else None
    reorder_point = lead_demand + max(0.0, safety_stock)
    shortage = max(0.0, lead_demand - available)
    replenish = max(0.0, reorder_point - available)

    notes: list[str] = []
    if safety_is_user_assumption:
        notes.append(f"Safety stock ({safety_stock:,.2f}) reflects a user-supplied assumption.")
    if lead_time_periods > len(predictions):
        notes.append(
            f"Lead time ({lead_time_periods} {frequency} period(s)) extends past forecast horizon ({len(predictions)}); final period average used."
        )

    if available < lead_demand:
        status = "below_lead_time_demand"
        notes.append("Available stock may be below expected lead-time demand.")
    elif available < reorder_point:
        status = "below_reorder_point"
        notes.append("Available stock is below the configured reorder point (lead-time demand + safety stock).")
    else:
        status = "sufficient"

    return InventoryItemResult(
        group=group,
        eligible=True,
        current_stock=round_safe(current_stock, 2),
        reserved_stock=round_safe(reserved_stock, 2) or 0.0,
        available_stock=round_safe(available, 2),
        lead_time_periods=round_safe(lead_time_periods, 2),
        safety_stock=round_safe(safety_stock, 2) or 0.0,
        lead_time_demand=round_safe(lead_demand, 2),
        stock_coverage_periods=round_safe(coverage, 2),
        reorder_point=round_safe(reorder_point, 2),
        suggested_replenishment_qty=round_safe(replenish, 2),
        potential_shortage=round_safe(shortage, 2),
        status=status,  # type: ignore[arg-type]
        notes=notes,
    )


def run_inventory_analysis(
    loaded: LoadedDataset,
    role_overrides: dict[str, ColumnRole],
    forecast_config: ForecastConfigRequest,
    inventory_config: InventoryConfigRequest,
) -> InventoryRunResponse:
    """Compute stock coverage & reorder points strictly when stock and lead-time exist."""
    prepared = build_forecast_prepared_dataset(loaded, role_overrides, forecast_config)
    suggestions = build_suggestions(prepared, group_by=forecast_config.group_by)

    stock_col = inventory_config.stock_column or suggestions.stock_column
    lead_col = inventory_config.lead_time_column or suggestions.lead_time_column
    has_user_assumptions = len(inventory_config.product_assumptions) > 0

    if not stock_col and not has_user_assumptions:
        return InventoryRunResponse(
            status="unavailable",
            reason=(
                "Inventory recommendations are unavailable because current stock information is missing. "
                "Upload a dataset containing a stock column or supply temporary per-product stock and lead-time assumptions."
            ),
        )

    forecast_result = run_forecast(
        loaded=loaded,
        role_overrides=role_overrides,
        config=forecast_config,
        include_grouped=bool(forecast_config.group_by),
    )
    if forecast_result.status != "success" or forecast_result.forecast is None:
        return InventoryRunResponse(
            status="unavailable",
            reason=forecast_result.suitability.reason or "Forecast is unavailable for inventory analysis.",
        )

    freq = forecast_result.forecast_metadata.frequency
    target_col = forecast_result.forecast_metadata.target_column
    warnings: list[str] = []
    if forecast_result.forecast_metadata.target_kind != "demand":
        warnings.append(
            f"Target '{target_col}' does not appear to be a unit quantity/demand column. Verify units before ordering."
        )

    items: list[InventoryItemResult] = []
    assumptions: list[str] = [
        "Reorder Point = Expected Lead-Time Demand + Safety Stock.",
        "Sales data alone cannot determine stockouts; results strictly depend on supplied stock & lead-time values.",
    ]

    user_map = {a.group: a for a in inventory_config.product_assumptions}

    if (
        forecast_result.grouped_forecasts
        and forecast_result.grouped_forecasts.enabled
        and "Overall Series" not in user_map
    ):
        group_col = forecast_result.grouped_forecasts.group_by
        dim_s = (
            clean_dimension_series(loaded.dataframe[group_col])
            if (group_col and group_col in loaded.dataframe.columns)
            else None
        )
        stock_s = prepared.numeric_series.get(stock_col) if stock_col else None
        lead_s = prepared.numeric_series.get(lead_col) if lead_col else None

        for g in forecast_result.grouped_forecasts.groups:
            if not g.eligible:
                items.append(
                    InventoryItemResult(
                        group=g.group,
                        eligible=False,
                        reason=g.reason or "Demand forecast ineligible for this group.",
                        status="unavailable",
                    )
                )
                continue

            if g.group in user_map:
                ua = user_map[g.group]
                items.append(
                    _evaluate_inventory_item(
                        group=g.group,
                        predictions=g.predictions,
                        current_stock=ua.current_stock,
                        reserved_stock=ua.reserved_stock,
                        lead_time_periods=ua.lead_time_periods,
                        safety_stock=ua.safety_stock,
                        safety_is_user_assumption=True,
                        frequency=freq,
                    )
                )
                continue

            cur_stock: float | None = None
            lt_val: float | None = inventory_config.default_lead_time_periods
            if dim_s is not None and stock_s is not None:
                g_stock = stock_s[dim_s == g.group].dropna()
                if len(g_stock) > 0:
                    cur_stock = float(g_stock.iloc[-1])
            if dim_s is not None and lead_s is not None:
                g_lt = lead_s[dim_s == g.group].dropna()
                if len(g_lt) > 0 and float(g_lt.iloc[-1]) > 0:
                    lt_val = float(g_lt.iloc[-1])

            items.append(
                _evaluate_inventory_item(
                    group=g.group,
                    predictions=g.predictions,
                    current_stock=cur_stock,
                    reserved_stock=inventory_config.reserved_stock,
                    lead_time_periods=lt_val,
                    safety_stock=inventory_config.safety_stock,
                    safety_is_user_assumption=inventory_config.safety_stock_is_user_assumption,
                    frequency=freq,
                )
            )
    else:
        # Aggregate-level inventory calculation.
        ua = user_map.get("All") or (inventory_config.product_assumptions[0] if has_user_assumptions else None)
        if ua:
            items.append(
                _evaluate_inventory_item(
                    group=ua.group,
                    predictions=forecast_result.forecast.predictions,
                    current_stock=ua.current_stock,
                    reserved_stock=ua.reserved_stock,
                    lead_time_periods=ua.lead_time_periods,
                    safety_stock=ua.safety_stock,
                    safety_is_user_assumption=True,
                    frequency=freq,
                )
            )
        else:
            cur_stock = None
            if stock_col and stock_col in prepared.numeric_series:
                s_vals = prepared.numeric_series[stock_col].dropna()
                if len(s_vals) > 0:
                    cur_stock = float(s_vals.iloc[-1])
            lt_val = inventory_config.default_lead_time_periods
            if lead_col and lead_col in prepared.numeric_series:
                l_vals = prepared.numeric_series[lead_col].dropna()
                if len(l_vals) > 0 and float(l_vals.iloc[-1]) > 0:
                    lt_val = float(l_vals.iloc[-1])
            items.append(
                _evaluate_inventory_item(
                    group="Overall Series",
                    predictions=forecast_result.forecast.predictions,
                    current_stock=cur_stock,
                    reserved_stock=inventory_config.reserved_stock,
                    lead_time_periods=lt_val,
                    safety_stock=inventory_config.safety_stock,
                    safety_is_user_assumption=inventory_config.safety_stock_is_user_assumption,
                    frequency=freq,
                )
            )

    eligible_items = [i for i in items if i.eligible]
    return InventoryRunResponse(
        status="success" if eligible_items else "unavailable",
        reason=(
            None
            if eligible_items
            else "No items had both current stock and lead-time inputs required for inventory calculations."
        ),
        frequency=freq,
        target_column=target_col,
        items=items,
        warnings=warnings,
        assumptions=assumptions,
    )
