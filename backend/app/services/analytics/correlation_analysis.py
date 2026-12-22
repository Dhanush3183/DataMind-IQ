"""Pairwise numerical correlation analysis (Pearson & Spearman, zero causal claims)."""

from __future__ import annotations

import math

import pandas as pd

from app.schemas.analysis import (
    CorrelationAnalysisSection,
    CorrelationMethod,
    CorrelationPair,
    CorrelationStrength,
    ExcludedCorrelationColumn,
)
from app.services.analytics.prepared import PreparedDataset
from app.utils.serialization import round_safe

MAX_CORRELATION_COLUMNS = 12
MIN_PAIR_OBSERVATIONS = 3


def classify_correlation_strength(coefficient: float) -> CorrelationStrength:
    abs_r = abs(coefficient)
    if abs_r < 0.10:
        return "very_weak"
    if abs_r < 0.30:
        return "weak"
    if abs_r < 0.50:
        return "moderate"
    if abs_r < 0.80:
        return "strong"
    return "very_strong"


def compute_correlation_analysis(
    prepared: PreparedDataset,
    method: CorrelationMethod = "pearson",
    requested_columns: list[str] | None = None,
) -> CorrelationAnalysisSection:
    """Compute pairwise valid Pearson or Spearman correlation matrix and strongest pairs."""
    # Exclude identifiers & ignored columns by default.
    available = [
        opt.name
        for opt in prepared.options.numeric_columns
        if prepared.effective_roles.get(opt.name) not in {"identifier", "ignore"}
    ]

    if requested_columns:
        chosen_raw = [col for col in requested_columns if col in available]
    else:
        chosen_raw = list(available[:MAX_CORRELATION_COLUMNS])

    excluded: list[ExcludedCorrelationColumn] = []
    if not requested_columns and len(available) > MAX_CORRELATION_COLUMNS:
        for col in available[MAX_CORRELATION_COLUMNS:]:
            excluded.append(
                ExcludedCorrelationColumn(
                    column=col,
                    reason=f"Omitted from default matrix (capped at {MAX_CORRELATION_COLUMNS} columns). Select manually to include.",
                )
            )

    eligible: list[str] = []
    for col in chosen_raw[:MAX_CORRELATION_COLUMNS]:
        s = prepared.numeric_series[col].dropna()
        if len(s) < MIN_PAIR_OBSERVATIONS:
            excluded.append(
                ExcludedCorrelationColumn(
                    column=col,
                    reason=f"Fewer than {MIN_PAIR_OBSERVATIONS} valid numeric observations.",
                )
            )
            continue
        if s.nunique() <= 1:
            excluded.append(
                ExcludedCorrelationColumn(
                    column=col,
                    reason="Constant column (zero variance); correlation is undefined.",
                )
            )
            continue
        eligible.append(col)

    if len(eligible) < 2:
        return CorrelationAnalysisSection(
            enabled=False,
            reason="At least two non-constant numerical columns with sufficient observations are required for correlation analysis.",
            method=method,
            available_columns=available,
            excluded_columns=excluded,
        )

    num_df = pd.DataFrame({col: prepared.numeric_series[col] for col in eligible})
    corr_df = num_df.corr(method=method, min_periods=MIN_PAIR_OBSERVATIONS)

    matrix: list[list[float | None]] = []
    sample_counts: list[list[int]] = []
    pairs: list[CorrelationPair] = []

    for i, col_a in enumerate(eligible):
        row_vals: list[float | None] = []
        count_vals: list[int] = []
        for j, col_b in enumerate(eligible):
            pair_n = int((num_df[col_a].notna() & num_df[col_b].notna()).sum())
            count_vals.append(pair_n)

            raw_r = corr_df.iloc[i, j]
            if pd.isna(raw_r) or not math.isfinite(float(raw_r)):
                row_vals.append(None)
            else:
                r = round_safe(float(raw_r), 4)
                row_vals.append(r)
                if j > i and r is not None:
                    direction = "positive" if r > 0 else ("negative" if r < 0 else "none")
                    pairs.append(
                        CorrelationPair(
                            column_a=col_a,
                            column_b=col_b,
                            coefficient=r,
                            pair_count=pair_n,
                            direction=direction,
                            strength=classify_correlation_strength(r),
                        )
                    )
        matrix.append(row_vals)
        sample_counts.append(count_vals)

    pairs.sort(key=lambda p: abs(p.coefficient), reverse=True)
    positives = [p for p in pairs if p.coefficient > 0]
    negatives = [p for p in pairs if p.coefficient < 0]

    strongest_pos = max(positives, key=lambda p: p.coefficient) if positives else None
    strongest_neg = min(negatives, key=lambda p: p.coefficient) if negatives else None

    return CorrelationAnalysisSection(
        enabled=True,
        method=method,
        columns=eligible,
        available_columns=available,
        excluded_columns=excluded,
        matrix=matrix,
        sample_counts=sample_counts,
        pairs=pairs[:25],
        strongest_positive=strongest_pos,
        strongest_negative=strongest_neg,
    )
