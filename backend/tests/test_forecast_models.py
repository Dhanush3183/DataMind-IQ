"""Controlled synthetic dataset tests (Datasets A, B, C, D, G) for all 6 models."""

from __future__ import annotations

import json
import math
import datetime as dt

import numpy as np

from app.config import Settings
from app.schemas.forecast import ForecastConfigRequest
from app.services.csv_service import load_csv_bytes
from app.services.forecasting.forecast_engine import run_forecast


def _csv_from_series(start: dt.date, values: list[float], step_days: int = 1, col: str = "Quantity") -> bytes:
    rows = [f"Date,{col}"]
    cur = start
    for val in values:
        rows.append(f"{cur.isoformat()},{val}")
        cur += dt.timedelta(days=step_days)
    return ("\n".join(rows) + "\n").encode("utf-8")


def test_dataset_a_stable_upward_trend_evaluates_all_ml_models() -> None:
    settings = Settings(environment="test")
    # 60 daily observations with clear upward trend + gentle weekly oscillation
    vals = [round(50 + i * 2.0 + 5.0 * math.sin(2 * math.pi * i / 7.0), 2) for i in range(60)]
    loaded = load_csv_bytes(_csv_from_series(dt.date(2025, 1, 1), vals), "trend.csv", settings)

    res = run_forecast(
        loaded,
        config=ForecastConfigRequest(frequency="daily", horizon=7, validation_horizon=7),
    )
    assert res.status == "success"
    assert res.forecast is not None
    assert len(res.forecast.predictions) == 7
    assert res.forecast.timestamps[0] == "2025-03-02"  # Next day after 60 days from Jan 1.
    assert res.selected_model is not None

    by_id = {m.model_id: m for m in res.model_comparison}
    assert by_id["naive"].status == "evaluated"
    assert by_id["seasonal_naive"].status == "evaluated"
    assert by_id["moving_average"].status == "evaluated"
    assert by_id["exponential_smoothing"].status == "evaluated"
    assert by_id["ridge"].status == "evaluated"
    assert by_id["hist_gradient_boosting"].status == "evaluated"

    # Strict JSON safety (no NaN/Inf).
    json.dumps(res.model_dump(), allow_nan=False)


def test_dataset_b_seasonal_monthly_enables_seasonal_models_only_with_2_cycles() -> None:
    settings = Settings(environment="test")
    # 36 monthly periods -> 3 complete cycles of m=12 -> seasonal models eligible!
    rows = ["Date,Revenue"]
    y, m = 2022, 1
    for i in range(36):
        seasonal = 40.0 * math.sin(2 * math.pi * (i % 12) / 12.0)
        rows.append(f"{y:04d}-{m:02d}-01,{round(200 + seasonal + i * 1.5, 2)}")
        m += 1
        if m > 12:
            m = 1
            y += 1
    loaded = load_csv_bytes(("\n".join(rows) + "\n").encode("utf-8"), "seasonal.csv", settings)
    res = run_forecast(loaded, config=ForecastConfigRequest(frequency="monthly", horizon=6, validation_horizon=6))
    assert res.status == "success"
    by_id = {m.model_id: m for m in res.model_comparison}
    assert by_id["seasonal_naive"].status == "evaluated"
    assert by_id["exponential_smoothing"].status == "evaluated"

    # Short 10-month series (< 2 cycles) -> seasonal_naive skipped!
    short_rows = ["Date,Revenue"] + rows[1:11]
    loaded_short = load_csv_bytes(("\n".join(short_rows) + "\n").encode("utf-8"), "short_seas.csv", settings)
    res_short = run_forecast(loaded_short, config=ForecastConfigRequest(frequency="monthly", horizon=2))
    assert res_short.status == "success"
    by_id_short = {m.model_id: m for m in res_short.model_comparison}
    assert by_id_short["seasonal_naive"].status == "skipped"


def test_dataset_c_constant_values_stays_exact_and_no_errors() -> None:
    settings = Settings(environment="test")
    vals = [100.0] * 15
    loaded = load_csv_bytes(_csv_from_series(dt.date(2025, 1, 1), vals), "const.csv", settings)
    res = run_forecast(loaded, config=ForecastConfigRequest(frequency="daily", horizon=5))

    assert res.status == "success"
    assert res.forecast is not None
    assert all(p == 100.0 for p in res.forecast.predictions)
    assert res.selected_model is not None
    assert res.selected_model.model_id == "naive"
    by_id = {m.model_id: m for m in res.model_comparison}
    assert by_id["exponential_smoothing"].status == "skipped"
    assert by_id["ridge"].status == "skipped"


def test_dataset_d_noisy_and_dataset_g_zero_negative() -> None:
    settings = Settings(environment="test")
    rng = np.random.default_rng(42)
    noisy = [round(float(100 + rng.normal(0, 15)), 2) for _ in range(40)]
    loaded_noisy = load_csv_bytes(_csv_from_series(dt.date(2025, 1, 1), noisy), "noisy.csv", settings)
    res_noisy = run_forecast(loaded_noisy, config=ForecastConfigRequest(frequency="daily", horizon=5))
    assert res_noisy.status == "success"
    assert res_noisy.validation is not None

    # Dataset G: zeros & negatives, non_negative_target=False preserves negative capability cleanly.
    vals_gn = [0.0, -20.0, 10.0, -5.0, 0.0, 15.0, -10.0, 20.0, -15.0, 5.0, -8.0, 12.0]
    loaded_gn = load_csv_bytes(_csv_from_series(dt.date(2025, 1, 1), vals_gn), "zero_neg.csv", settings)
    res_gn = run_forecast(
        loaded_gn,
        config=ForecastConfigRequest(frequency="daily", horizon=3, non_negative_target=False),
    )
    assert res_gn.status == "success"
    assert res_gn.forecast is not None
    json.dumps(res_gn.model_dump(), allow_nan=False)
