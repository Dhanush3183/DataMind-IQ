"""Grouped forecasting (Dataset F), What-if simulations, and Inventory Intelligence tests."""

from __future__ import annotations

import datetime as dt

import pytest

from app.config import Settings
from app.schemas.forecast import (
    ForecastConfigRequest,
    InventoryConfigRequest,
    ProductInventoryAssumption,
    ScenarioConfigRequest,
)
from app.services.csv_service import load_csv_bytes
from app.services.forecasting.forecast_engine import run_forecast
from app.services.forecasting.inventory_analysis import run_inventory_analysis
from app.services.forecasting.simulation_engine import run_simulation


def _grouped_csv() -> bytes:
    rows = ["Date,Product,Quantity,Unit_Price"]
    cur = dt.date(2025, 1, 1)
    for i in range(16):
        rows.append(f"{cur.isoformat()},Burger,{20 + i},10")
        rows.append(f"{cur.isoformat()},Pizza,{10 + (i % 4)},15")
        if i < 2:
            rows.append(f"{cur.isoformat()},RareItem,5,20")  # Too short -> ineligible!
        cur += dt.timedelta(days=1)
    return ("\n".join(rows) + "\n").encode("utf-8")


def test_dataset_f_grouped_forecasting_and_ineligible_group() -> None:
    settings = Settings(environment="test")
    loaded = load_csv_bytes(_grouped_csv(), "menu.csv", settings)
    res = run_forecast(
        loaded,
        config=ForecastConfigRequest(
            date_column="Date",
            target_column="Quantity",
            frequency="daily",
            horizon=4,
            group_by="Product",
            selected_groups=["Burger", "Pizza", "RareItem"],
        ),
    )
    assert res.status == "success"
    assert res.grouped_forecasts is not None and res.grouped_forecasts.enabled is True
    by_g = {g.group: g for g in res.grouped_forecasts.groups}
    assert by_g["Burger"].eligible is True
    assert by_g["Pizza"].eligible is True
    assert by_g["RareItem"].eligible is False
    assert "Insufficient history" in (by_g["RareItem"].reason or "")


def test_simulation_multiplier_and_price_quantity_arithmetic() -> None:
    settings = Settings(environment="test")
    loaded = load_csv_bytes(_grouped_csv(), "sim.csv", settings)
    f_cfg = ForecastConfigRequest(
        date_column="Date", target_column="Quantity", frequency="daily", horizon=5
    )

    sim_target = run_simulation(
        loaded,
        role_overrides={},
        forecast_config=f_cfg,
        scenario_config=ScenarioConfigRequest(adjustment_percentage=20.0),
    )
    assert sim_target.status == "success"
    assert sim_target.mode == "target_adjustment"
    scns = {s.name: s for s in sim_target.scenarios}
    assert scns["custom"].total == pytest.approx(scns["baseline"].total * 1.2, abs=0.05)

    sim_pq = run_simulation(
        loaded,
        role_overrides={},
        forecast_config=f_cfg,
        scenario_config=ScenarioConfigRequest(
            adjustment_percentage=10.0,
            price_adjustment_percentage=20.0,
            quantity_column="Quantity",
            unit_price_column="Unit_Price",
        ),
    )
    assert sim_pq.status == "success"
    assert sim_pq.mode == "price_quantity"
    pq_scns = {s.name: s for s in sim_pq.scenarios}
    # 1.10 * 1.20 = 1.32× baseline revenue
    assert pq_scns["custom"].total == pytest.approx(pq_scns["baseline"].total * 1.32, abs=0.2)


def test_inventory_missing_stock_blocked_and_user_assumptions_calculated() -> None:
    settings = Settings(environment="test")
    loaded = load_csv_bytes(_grouped_csv(), "inv.csv", settings)
    f_cfg = ForecastConfigRequest(
        date_column="Date",
        target_column="Quantity",
        frequency="daily",
        horizon=5,
        group_by="Product",
        selected_groups=["Burger"],
    )

    # No stock column & no user assumptions -> unavailable (never invent stockouts!).
    inv_missing = run_inventory_analysis(loaded, {}, f_cfg, InventoryConfigRequest())
    assert inv_missing.status == "unavailable"
    assert "current stock information is missing" in (inv_missing.reason or "").lower()

    # User-supplied assumptions -> exact reorder point = lead_time_demand + safety_stock.
    inv_ok = run_inventory_analysis(
        loaded,
        {},
        f_cfg,
        InventoryConfigRequest(
            product_assumptions=[
                ProductInventoryAssumption(
                    group="Burger",
                    current_stock=30.0,
                    lead_time_periods=3.0,
                    safety_stock=15.0,
                    reserved_stock=5.0,
                )
            ]
        ),
    )
    assert inv_ok.status == "success"
    item = inv_ok.items[0]
    assert item.eligible is True
    assert item.available_stock == 25.0
    assert item.reorder_point == pytest.approx((item.lead_time_demand or 0.0) + 15.0, abs=0.05)
    assert item.status == "below_lead_time_demand"

    # Regression: scalar "Overall Series" assumption also works while group_by is active.
    inv_overall = run_inventory_analysis(
        loaded,
        {},
        f_cfg,
        InventoryConfigRequest(
            product_assumptions=[
                ProductInventoryAssumption(
                    group="Overall Series",
                    current_stock=200.0,
                    lead_time_periods=3.0,
                    safety_stock=20.0,
                    reserved_stock=10.0,
                )
            ]
        ),
    )
    assert inv_overall.status == "success"
    assert inv_overall.items[0].group == "Overall Series"
    assert inv_overall.items[0].available_stock == 190.0
