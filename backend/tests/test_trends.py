"""Historical time-series trend analysis tests (strictly no future dates)."""

from __future__ import annotations

import pytest

from app.config import Settings
from app.schemas.analysis import AnalysisConfigRequest
from app.services.analytics.analysis_engine import run_analysis
from app.services.csv_service import load_csv_bytes


@pytest.mark.parametrize(
    ("granularity", "expected_first", "expected_last", "expected_len"),
    [
        ("daily", "2024-01-01", "2025-04-01", None),
        ("weekly", "2024-01-01", "2025-03-31", None),
        ("monthly", "2024-01", "2025-04", 16),
        ("quarterly", "2024-Q1", "2025-Q2", 6),
        ("yearly", "2024", "2025", 2),
    ],
)
def test_all_granularities_and_sorting(
    granularity: str,
    expected_first: str,
    expected_last: str,
    expected_len: int | None,
) -> None:
    settings = Settings(environment="test")
    # Unsorted input spanning > 400 days so all granularities are available.
    raw = (
        "Date,Amount\n"
        "2025-04-01,200\n"
        "2024-01-01,100\n"
        "2024-07-15,150\n"
        "2025-01-10,180\n"
    ).encode("utf-8")

    loaded = load_csv_bytes(raw, "span.csv", settings)
    res = run_analysis(loaded, config=AnalysisConfigRequest(time_granularity=granularity))  # type: ignore[arg-type]

    assert res.trends.enabled is True
    assert res.trends.granularity == granularity
    assert res.trends.data[0].period == expected_first
    assert res.trends.data[-1].period == expected_last
    if expected_len is not None:
        assert len(res.trends.data) == expected_len
    # No future date past 2025-04-01
    assert res.trends.summary is not None
    assert res.trends.summary.last_period == expected_last


def test_missing_periods_and_zero_baseline_percentage_safe() -> None:
    settings = Settings(environment="test")
    raw = (
        "Date,Sales\n"
        "2025-01-05,0\n"
        "2025-03-05,120\n"
        "2025-04-05,180\n"
        "not-a-date,999\n"
    ).encode("utf-8")

    loaded = load_csv_bytes(raw, "gaps.csv", settings)
    res = run_analysis(loaded, config=AnalysisConfigRequest(time_granularity="monthly"))

    assert res.trends.enabled is True
    # Timeline: 2025-01 (0), 2025-02 (missing/null!), 2025-03 (120), 2025-04 (180)
    assert len(res.trends.data) == 4
    assert res.trends.data[1].period == "2025-02"
    assert res.trends.data[1].is_missing_period is True
    assert res.trends.data[1].value is None
    assert res.trends.summary is not None
    assert res.trends.summary.missing_period_count == 1
    assert res.trends.summary.percentage_change is None  # Zero baseline -> never Infinity!
    assert res.trends.excluded_rows_note is not None
