"""Tests for time-series preparation, frequency detection, missing policies, and suitability."""

from __future__ import annotations

from app.config import Settings
from app.schemas.forecast import ForecastConfigRequest
from app.services.csv_service import load_csv_bytes
from app.services.forecasting.forecast_engine import run_forecast


def test_dataset_e_missing_periods_strict_and_fill_policies() -> None:
    settings = Settings(environment="test")
    # Missing 2025-02 and 2025-04
    raw = (
        "Date,Sales\n"
        "2025-01-01,100\n"
        "2025-03-01,200\n"
        "2025-05-01,300\n"
        "2025-06-01,400\n"
    ).encode("utf-8")
    loaded = load_csv_bytes(raw, "missing.csv", settings)

    # Strict policy refuses to silently fill missing months.
    res_strict = run_forecast(
        loaded,
        config=ForecastConfigRequest(
            date_column="Date",
            target_column="Sales",
            frequency="monthly",
            missing_period_policy="strict",
        ),
    )
    assert res_strict.status == "unavailable"
    assert res_strict.suitability.status == "unsupported"
    assert res_strict.suitability.missing_periods == 2

    # Linear interpolation fills 2025-02=150, 2025-04=250.
    res_interp = run_forecast(
        loaded,
        config=ForecastConfigRequest(
            date_column="Date",
            target_column="Sales",
            frequency="monthly",
            horizon=2,
            missing_period_policy="interpolate",
        ),
    )
    assert res_interp.status == "success"
    hist_map = {p.timestamp: p.value for p in res_interp.history}
    assert hist_map["2025-02"] == 150.0
    assert hist_map["2025-04"] == 250.0
    assert res_interp.forecast_metadata.imputed_periods_count == 2


def test_dataset_h_insufficient_data_and_missing_date() -> None:
    settings = Settings(environment="test")
    loaded_short = load_csv_bytes(b"Date,Sales\n2025-01-01,10\n2025-02-01,20\n", "short.csv", settings)
    res_short = run_forecast(loaded_short)
    assert res_short.status == "unavailable"
    assert res_short.suitability.status == "insufficient_data"

    loaded_nodate = load_csv_bytes(b"Product,Price\nA,10\nB,20\nC,30\n", "nodate.csv", settings)
    res_nodate = run_forecast(loaded_nodate)
    assert res_nodate.status == "unavailable"
    assert res_nodate.suitability.status == "unsupported"
