"""Hand-calculated metric tests, chronological leakage checks, and prediction intervals."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from app.services.forecasting.backtesting import build_chronological_folds
from app.services.forecasting.features import build_training_matrix
from app.services.forecasting.metrics import compute_metrics
from app.services.forecasting.prediction_intervals import compute_empirical_intervals


def test_metrics_hand_calculated_and_zero_denominators() -> None:
    # actuals: [10, 20, 30], preds: [12, 18, 36]
    # abs errs: [2, 2, 6] -> MAE = 10/3 = 3.3333
    # sq errs: [4, 4, 36] -> RMSE = sqrt(44/3) = 3.8297
    # WAPE = 10 / 60 * 100 = 16.67%
    # sMAPE = mean([4/22, 4/38, 12/66]) * 100 = 15.63%
    m = compute_metrics([10, 20, 30], [12, 18, 36], in_sample_series=[10, 12, 14, 16])
    assert m.mae == pytest.approx(3.3333, rel=1e-4)
    assert m.rmse == pytest.approx(3.8297, rel=1e-4)
    assert m.wape == pytest.approx(16.67, abs=0.02)
    assert m.smape == pytest.approx(15.63, abs=0.05)
    assert m.mase == pytest.approx((10 / 3) / 2.0, rel=1e-4)

    # Zero actuals -> WAPE is None (never Infinity!), sMAPE(0,0) == 0.0
    m_zero = compute_metrics([0.0, 0.0], [0.0, 0.0])
    assert m_zero.mae == 0.0
    assert m_zero.wape is None
    assert m_zero.smape == 0.0


def test_chronological_folds_preserve_order_and_never_overlap() -> None:
    folds, val_h, strategy, _note = build_chronological_folds(
        series_len=48, requested_val_horizon=6, forecast_horizon=6, max_folds=4
    )
    assert strategy == "expanding_window"
    assert val_h == 6
    assert len(folds) >= 2
    prev_end = 0
    for train_end, val_end in folds:
        assert train_end < val_end
        assert train_end >= prev_end
        assert val_end - train_end == val_h
        prev_end = val_end


def test_feature_builder_has_zero_future_data_leakage() -> None:
    # Perturb ONLY the last observation heavily -> earlier rows in X MUST be 100% identical!
    periods = list(pd.period_range("2025-01-01", periods=25, freq="D"))
    base_vals = np.arange(1.0, 26.0)
    perturbed_vals = base_vals.copy()
    perturbed_vals[-1] = 999999.0  # Extreme spike in final future step

    X_base, y_base, _ = build_training_matrix(base_vals, periods, "daily", [1, 2, 3], [3])
    X_pert, y_pert, _ = build_training_matrix(perturbed_vals, periods, "daily", [1, 2, 3], [3])

    # Every feature row BEFORE the last row must be completely unchanged.
    pd.testing.assert_frame_equal(X_base.iloc[:-1], X_pert.iloc[:-1])
    # Even the LAST row's features (predicting step 24) MUST NOT see perturbed_vals[-1]!
    pd.testing.assert_series_equal(X_base.iloc[-1], X_pert.iloc[-1])
    # Only target y[-1] changes.
    assert np.allclose(y_base[:-1], y_pert[:-1])
    assert y_pert[-1] == 999999.0


def test_empirical_prediction_intervals_calibration_and_suppression() -> None:
    preds = np.asarray([100.0, 105.0, 110.0])

    # Too few residuals -> bands suppressed cleanly.
    l80, u80, _l95, _u95, itype, _note = compute_empirical_intervals(preds, [1.0, -2.0, 3.0])
    assert itype == "unavailable"
    assert all(v is None for v in l80)
    assert all(v is None for v in u80)

    # Sufficient residuals -> ordered enclosing bands.
    residuals = [-12.0, -8.0, -5.0, -3.0, -1.0, 0.0, 2.0, 4.0, 6.0, 9.0, 14.0, -6.0]
    l80, u80, l95, u95, itype, note = compute_empirical_intervals(preds, residuals, non_negative=True)
    assert itype == "empirical_prediction_band"
    assert "empirical uncertainty estimates" in note.lower()
    for p, a, b, c, d in zip(preds, l95, l80, u80, u95):
        assert a is not None and b is not None and c is not None and d is not None
        assert 0.0 <= a <= b <= p <= c <= d
