"""Numerical correlation analysis tests (Pearson, Spearman, constant cols, caveats)."""

from __future__ import annotations

import pytest

from app.config import Settings
from app.schemas.analysis import AnalysisConfigRequest
from app.services.analytics.analysis_engine import run_analysis
from app.services.csv_service import load_csv_bytes


def test_pearson_and_spearman_strong_positive_negative_and_constant() -> None:
    settings = Settings(environment="test")
    raw = (
        "X,Y_Pos,Y_Neg,ConstCol,Order_ID\n"
        "1,2,100,7,101\n"
        "2,4,90,7,102\n"
        "3,6,80,7,103\n"
        "4,8,70,7,104\n"
        "5,10,60,7,105\n"
        "6,,50,7,106\n"
    ).encode("utf-8")

    loaded = load_csv_bytes(raw, "corr.csv", settings)
    res_p = run_analysis(loaded, config=AnalysisConfigRequest(correlation_method="pearson"))

    assert res_p.correlations.enabled is True
    assert "Order_ID" not in res_p.correlations.columns  # Identifiers excluded by default.
    assert any(e.column == "ConstCol" for e in res_p.correlations.excluded_columns)
    assert res_p.correlations.strongest_positive is not None
    assert res_p.correlations.strongest_positive.coefficient == pytest.approx(1.0, abs=1e-4)
    assert res_p.correlations.strongest_positive.strength == "very_strong"
    assert res_p.correlations.strongest_positive.pair_count == 5  # Pairwise missing handled!
    assert res_p.correlations.strongest_negative is not None
    assert res_p.correlations.strongest_negative.coefficient == pytest.approx(-1.0, abs=1e-4)
    assert "not proof of causation" in res_p.correlations.caveat.lower()

    res_s = run_analysis(loaded, config=AnalysisConfigRequest(correlation_method="spearman"))
    assert res_s.correlations.method == "spearman"
    assert res_s.correlations.strongest_positive is not None
    assert res_s.correlations.strongest_positive.coefficient == pytest.approx(1.0, abs=1e-4)


def test_insufficient_observations_disables_correlation_gracefully() -> None:
    settings = Settings(environment="test")
    raw = b"A,B\n1,2\n3,4\n"
    loaded = load_csv_bytes(raw, "tiny.csv", settings)
    res = run_analysis(loaded)

    assert res.correlations.enabled is False
    assert res.correlations.reason is not None
