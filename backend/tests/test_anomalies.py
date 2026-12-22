"""Statistical anomaly detection tests (IQR, Modified MAD, zero-MAD, small samples)."""

from __future__ import annotations

from app.config import Settings
from app.schemas.analysis import AnalysisConfigRequest
from app.services.analytics.analysis_engine import run_analysis
from app.services.csv_service import load_csv_bytes


def test_iqr_and_mad_detect_known_extreme_outlier() -> None:
    settings = Settings(environment="test")
    # 9 normal values around 100 + 1 extreme value 1000
    vals = [95, 98, 99, 100, 100, 101, 102, 103, 105, 1000]
    rows = ["Order_ID,Revenue"] + [f"O{i},{v}" for i, v in enumerate(vals, start=1)]
    raw = ("\n".join(rows) + "\n").encode("utf-8")

    loaded = load_csv_bytes(raw, "outliers.csv", settings)

    res_iqr = run_analysis(
        loaded,
        config=AnalysisConfigRequest(anomaly_method="iqr", anomaly_column="Revenue"),
    )
    assert res_iqr.anomalies.enabled is True
    r_iqr = res_iqr.anomalies.results[0]
    assert r_iqr.enabled is True
    assert r_iqr.outlier_count == 1
    assert r_iqr.outlier_percentage == 10.0
    assert r_iqr.samples[0].value == 1000.0
    assert r_iqr.samples[0].direction == "high"
    assert r_iqr.samples[0].row_number == 10

    res_mad = run_analysis(
        loaded,
        config=AnalysisConfigRequest(anomaly_method="mad", anomaly_column="Revenue"),
    )
    r_mad = res_mad.anomalies.results[0]
    assert r_mad.enabled is True
    assert r_mad.outlier_count == 1
    assert r_mad.samples[0].value == 1000.0
    assert r_mad.samples[0].score is not None and r_mad.samples[0].score > 3.5


def test_zero_mad_and_small_samples_handled_safely() -> None:
    settings = Settings(environment="test")
    # Majority identical -> MAD = 0
    rows = ["Metric"] + ["10"] * 7 + ["500"]
    raw = ("\n".join(rows) + "\n").encode("utf-8")
    loaded = load_csv_bytes(raw, "zeromad.csv", settings)

    res = run_analysis(loaded, config=AnalysisConfigRequest(anomaly_method="mad"))
    assert res.anomalies.results[0].enabled is False
    assert "MAD is zero" in (res.anomalies.results[0].reason or "")

    # Small sample (< 4 rows for IQR)
    loaded_tiny = load_csv_bytes(b"Metric\n1\n2\n3\n", "tiny.csv", settings)
    res_tiny = run_analysis(loaded_tiny, config=AnalysisConfigRequest(anomaly_method="iqr"))
    assert res_tiny.anomalies.enabled is False
