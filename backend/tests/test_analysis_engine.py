"""Tests for analysis_engine orchestrator, descriptive stats, and role overrides."""

from __future__ import annotations

import json

import pytest

from app.config import Settings
from app.exceptions import DatasetProcessingError
from app.schemas.analysis import AnalysisConfigRequest
from app.services.analytics.analysis_engine import run_analysis
from app.services.csv_service import load_csv_bytes


def test_descriptive_statistics_hand_calculated_and_json_safe() -> None:
    settings = Settings(environment="test")
    # Score values: [10, 20, 30, 40, 50] -> mean=30, median=30, q1=20, q3=40, iqr=20, var=250, std=sqrt(250)=15.8114
    raw = (
        "Dept,Score,ConstantCol,Note\n"
        "A,10,5,ok\n"
        "A,20,5,ok\n"
        "B,30,5,ok\n"
        "B,40,5,ok\n"
        "C,50,5,ok\n"
        "C,,5,\n"
    ).encode("utf-8")

    loaded = load_csv_bytes(raw, "general.csv", settings)
    result = run_analysis(loaded)

    assert result.analysis_metadata.dataset_mode == "general_business"
    assert result.overview.summary.total_rows == 6
    assert result.overview.summary.missing_cell_count == 2

    score_stat = next(s for s in result.overview.descriptive_statistics.numeric if s.column == "Score")
    assert score_stat.count == 5
    assert score_stat.missing_count == 1
    assert score_stat.mean == 30.0
    assert score_stat.median == 30.0
    assert score_stat.q1 == 20.0
    assert score_stat.q3 == 40.0
    assert score_stat.iqr == 20.0
    assert score_stat.variance == 250.0
    assert score_stat.std_dev == pytest.approx(15.8114, rel=1e-4)

    const_stat = next(s for s in result.overview.descriptive_statistics.numeric if s.column == "ConstantCol")
    assert const_stat.is_constant is True
    assert const_stat.skewness is None
    assert const_stat.histogram == []

    # JSON serialization strictly forbids NaN/Infinity.
    json.dumps(result.model_dump(), allow_nan=False)


def test_role_override_ignore_excludes_column_from_analysis() -> None:
    settings = Settings(environment="test")
    raw = b"MetricA,MetricB,Cat\n1,10,X\n2,20,Y\n3,30,X\n4,40,Y\n"
    loaded = load_csv_bytes(raw, "override.csv", settings)

    result = run_analysis(loaded, role_overrides={"MetricB": "ignore"})
    num_cols = [s.column for s in result.overview.descriptive_statistics.numeric]
    assert "MetricA" in num_cols
    assert "MetricB" not in num_cols
    assert result.correlations.enabled is False


def test_header_only_dataset_returns_graceful_disabled_sections() -> None:
    settings = Settings(environment="test")
    loaded = load_csv_bytes(b"Order_Date,Product,Revenue\n", "empty_rows.csv", settings)
    result = run_analysis(loaded)

    assert result.dataset.row_count == 0
    assert result.business_analysis.enabled is False
    assert result.trends.enabled is False
    assert result.categories.enabled is False
    assert result.correlations.enabled is False
    assert result.anomalies.enabled is False
    assert any("headers only" in lim for lim in result.analysis_metadata.limitations)


def test_invalid_column_mapping_and_config_raise_400() -> None:
    settings = Settings(environment="test")
    loaded = load_csv_bytes(b"A,B\n1,2\n3,4\n", "small.csv", settings)

    with pytest.raises(DatasetProcessingError) as exc_map:
        run_analysis(loaded, role_overrides={"DoesNotExist": "measure"})
    assert exc_map.value.status_code == 400
    assert exc_map.value.code == "INVALID_COLUMN_MAPPINGS"

    with pytest.raises(DatasetProcessingError) as exc_cfg:
        run_analysis(loaded, config=AnalysisConfigRequest(primary_metric="MissingCol"))
    assert exc_cfg.value.status_code == 400
    assert exc_cfg.value.code == "INVALID_ANALYSIS_CONFIG"
