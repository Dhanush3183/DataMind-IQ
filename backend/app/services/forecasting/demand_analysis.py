"""Demand Intelligence analyzer (distinguishes quantity demand from revenue)."""

from __future__ import annotations

import numpy as np

from app.schemas.forecast import (
    DemandFinding,
    DemandIntelligencePayload,
    ForecastPayload,
    GroupForecastSummary,
)
from app.services.forecasting.preparation import PreparedTimeSeries
from app.utils.serialization import round_safe


def build_demand_intelligence(
    series: PreparedTimeSeries,
    forecast: ForecastPayload,
    group_summaries: list[GroupForecastSummary] | None = None,
) -> DemandIntelligencePayload:
    """Summarize target predictions using accurate terminology (demand vs revenue vs orders)."""
    if not forecast.predictions:
        return DemandIntelligencePayload(
            enabled=False,
            target_kind=series.target_kind,
            reason="No forecast predictions available.",
        )

    hist_vals = series.values
    pred_vals = np.asarray(forecast.predictions, dtype=float)
    horizon = len(pred_vals)

    recent_window = hist_vals[-min(len(hist_vals), max(3, horizon)) :]
    recent_avg = float(np.mean(recent_window)) if len(recent_window) > 0 else None
    hist_std = float(np.std(hist_vals, ddof=1)) if len(hist_vals) >= 2 else 0.0
    hist_mean_abs = float(np.mean(np.abs(hist_vals))) if len(hist_vals) > 0 else 0.0
    cv = (hist_std / hist_mean_abs) if hist_mean_abs > 0 else None

    forecast_avg = float(np.mean(pred_vals))
    change_pct: float | None = None
    if recent_avg is not None and recent_avg != 0:
        change_pct = round((forecast_avg - recent_avg) / abs(recent_avg) * 100.0, 2)

    if len(pred_vals) >= 2:
        diff = float(pred_vals[-1] - pred_vals[0])
        base = abs(float(pred_vals[0]))
        if base > 0 and (abs(diff) / base) < 0.02:
            direction = "flat"
        elif diff > 0:
            direction = "upward"
        elif diff < 0:
            direction = "downward"
        else:
            direction = "flat"
    else:
        direction = "unknown"

    label_noun = {
        "demand": "demand",
        "revenue": "revenue",
        "orders": "order volume",
        "generic": f"'{series.target_column}'",
    }[series.target_kind]

    findings: list[DemandFinding] = []
    if change_pct is not None:
        verb = "higher" if change_pct > 0 else ("lower" if change_pct < 0 else "in line with")
        findings.append(
            DemandFinding(
                title=f"Projected {label_noun} is {abs(change_pct):.1f}% {verb} than recent historical average",
                detail=(
                    f"Forecast average ({forecast_avg:,.2f} per {series.frequency} period) vs recent "
                    f"{len(recent_window)}-period average ({recent_avg:,.2f}). Projections are not guaranteed outcomes."
                ),
                importance="high" if abs(change_pct) >= 15 else "medium",
            )
        )

    if cv is not None and cv >= 0.45:
        findings.append(
            DemandFinding(
                title=f"High historical variability detected (CV = {cv:.2f})",
                detail=(
                    f"Historical {label_noun} fluctuates substantially relative to its mean, so forecast uncertainty is elevated."
                ),
                importance="medium",
            )
        )

    if forecast.peak_period and forecast.peak_value is not None:
        findings.append(
            DemandFinding(
                title=f"Expected peak in {forecast.peak_period}",
                detail=(
                    f"Highest projected {label_noun} across the forecast horizon is {forecast.peak_value:,.2f} "
                    f"(lowest: {forecast.low_value:,.2f} in {forecast.low_period})."
                ),
                importance="low",
            )
        )

    if group_summaries:
        eligible_groups = [g for g in group_summaries if g.eligible and g.forecast_aggregate is not None]
        if len(eligible_groups) >= 2:
            leader = max(eligible_groups, key=lambda g: g.forecast_aggregate or 0.0)
            findings.append(
                DemandFinding(
                    title=f"'{leader.group}' leads grouped {label_noun} projections",
                    detail=(
                        f"Projected total of {leader.forecast_aggregate:,.2f} over {horizon} {series.frequency} period(s) "
                        f"using {leader.selected_model_name}."
                    ),
                    importance="medium",
                )
            )

    return DemandIntelligencePayload(
        enabled=True,
        target_kind=series.target_kind,
        recent_historical_avg=round_safe(recent_avg, 2),
        forecast_avg=round_safe(forecast_avg, 2),
        change_vs_recent_pct=change_pct,
        variability_cv=round_safe(cv, 3),
        trend_direction=direction,  # type: ignore[arg-type]
        peak_period=forecast.peak_period,
        peak_value=forecast.peak_value,
        low_period=forecast.low_period,
        low_value=forecast.low_value,
        findings=findings,
    )
