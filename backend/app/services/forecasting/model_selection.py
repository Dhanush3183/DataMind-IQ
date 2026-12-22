"""Transparent validation-based model selection with baseline preference tie-breaking."""

from __future__ import annotations

from app.schemas.forecast import ModelName, SelectionMetric
from app.services.forecasting.backtesting import BacktestModelOutcome

_TIE_WAPE_MARGIN = 0.5  # Prefer simpler model if within 0.5 percentage points WAPE.
_TIE_MAE_RATIO = 0.005  # Prefer simpler model if within 0.5% MAE.


def select_best_model(
    outcomes: dict[ModelName, BacktestModelOutcome],
    selection_metric: SelectionMetric = "wape",
    manual_model: ModelName | None = None,
) -> tuple[BacktestModelOutcome | None, str, bool]:
    """Select the most suitable evaluated model and explain why.

    Returns ``(selected_outcome, reason, is_manual_override)``.
    """
    evaluated = [
        out for out in outcomes.values() if out.entry.status == "evaluated" and out.entry.metrics is not None
    ]
    if not evaluated:
        return None, "No candidate models could be evaluated on this series.", False

    # Compute baseline reference (best of naive / seasonal_naive).
    baselines = [out for out in evaluated if out.entry.model_id in {"naive", "seasonal_naive"}]
    use_wape = selection_metric == "wape" and all(
        out.entry.metrics is not None and out.entry.metrics.wape is not None for out in evaluated
    )

    def score_of(out: BacktestModelOutcome) -> float:
        m = out.entry.metrics
        assert m is not None
        if use_wape and m.wape is not None:
            return float(m.wape)
        return float(m.mae) if m.mae is not None else float("inf")

    best_baseline = min(baselines, key=score_of) if baselines else None
    if best_baseline is not None:
        base_score = score_of(best_baseline)
        for out in evaluated:
            if out.entry.model_type == "baseline":
                out.entry.beats_baseline = None
            else:
                out.entry.beats_baseline = score_of(out) < base_score - (
                    _TIE_WAPE_MARGIN if use_wape else max(1e-9, abs(base_score) * _TIE_MAE_RATIO)
                )

    # Honor explicit user selection if evaluated.
    if manual_model is not None:
        chosen = outcomes.get(manual_model)
        if chosen and chosen.entry.status == "evaluated" and chosen.entry.metrics is not None:
            chosen.entry.selected = True
            metric_label = "WAPE" if use_wape else "MAE"
            return (
                chosen,
                f"Manually selected by user ({metric_label} = {score_of(chosen):.2f}{'%' if use_wape else ''}).",
                True,
            )

    # Sort primarily by score, secondarily prefer simpler model.
    best = min(evaluated, key=lambda out: (score_of(out), out.forecaster.complexity_rank))
    best_score = score_of(best)

    # Apply parsimony tie-break against best baseline.
    if best_baseline is not None and best.entry.model_id != best_baseline.entry.model_id:
        base_score = score_of(best_baseline)
        margin = _TIE_WAPE_MARGIN if use_wape else max(1e-9, abs(base_score) * _TIE_MAE_RATIO)
        if best_score >= base_score - margin and best_baseline.forecaster.complexity_rank < best.forecaster.complexity_rank:
            best = best_baseline
            best_score = base_score

    best.entry.selected = True
    metric_name = "WAPE" if use_wape else "MAE"
    unit = "%" if use_wape else ""

    if best.entry.model_type == "baseline":
        adv_evaluated = [o for o in evaluated if o.entry.model_type != "baseline"]
        if adv_evaluated:
            reason = (
                f"Selected {best.entry.display_name} ({metric_name} = {best_score:.2f}{unit}) "
                "because more complex statistical/ML candidates did not meaningfully outperform the baseline."
            )
        else:
            reason = (
                f"Selected {best.entry.display_name} ({metric_name} = {best_score:.2f}{unit}) "
                "as the best eligible baseline for the available historical length."
            )
    else:
        if best_baseline is not None:
            base_score = score_of(best_baseline)
            reason = (
                f"Selected {best.entry.display_name} ({metric_name} = {best_score:.2f}{unit}), "
                f"improving upon {best_baseline.entry.display_name} ({base_score:.2f}{unit}) "
                "on identical chronological validation folds."
            )
        else:
            reason = f"Selected {best.entry.display_name} ({metric_name} = {best_score:.2f}{unit}) based on chronological validation."

    return best, reason, False
