"""Deterministic, rule-based Automated Data Insights generator (no Gemini/LLM calls)."""

from __future__ import annotations

from app.schemas.analysis import (
    AnomalyAnalysisSection,
    AutomatedInsight,
    BusinessAnalysisSection,
    CategoryAnalysisSection,
    CorrelationAnalysisSection,
    DescriptiveStatisticsSection,
    TrendAnalysisSection,
)
from app.services.analytics.prepared import PreparedDataset

MAX_INSIGHTS = 8


def generate_automated_insights(
    prepared: PreparedDataset,
    descriptive: DescriptiveStatisticsSection,
    business: BusinessAnalysisSection,
    trends: TrendAnalysisSection,
    categories: CategoryAnalysisSection,
    correlations: CorrelationAnalysisSection,
    anomalies: AnomalyAnalysisSection,
) -> list[AutomatedInsight]:
    """Synthesize up to 8 prioritized, non-redundant insights backed by exact calculations."""
    insights: list[AutomatedInsight] = []

    # 1. Period-over-period growth/decline insight
    comp = business.period_comparison
    if comp and comp.enabled and comp.percentage_change is not None and comp.previous_period and comp.current_period:
        direction = "increased" if comp.percentage_change > 0 else ("decreased" if comp.percentage_change < 0 else "remained unchanged")
        partial_suffix = " (latest period is partial)" if comp.is_partial else ""
        importance = "high" if abs(comp.percentage_change) >= 10 else "medium"
        metric_name = business.primary_metric or "selected measure"
        insights.append(
            AutomatedInsight(
                id="period_growth",
                title=f"{metric_name} {direction} by {abs(comp.percentage_change):.1f}% vs {comp.previous_period}",
                description=(
                    f"In {comp.current_period}{partial_suffix}, {metric_name} totaled "
                    f"{comp.current_value:,.2f} compared with {comp.previous_value:,.2f} in {comp.previous_period}."
                ),
                category="growth",
                importance=importance,
                columns=[metric_name],
                evidence={
                    "previous_period": comp.previous_period,
                    "previous_value": comp.previous_value,
                    "current_period": comp.current_period,
                    "current_value": comp.current_value,
                    "percentage_change": comp.percentage_change,
                    "is_partial": comp.is_partial,
                },
                suggested_investigation=(
                    "Review top dimensions and historical periods to explore which segments changed most. "
                    "Do not interpret period differences without confirming whether the latest period is complete."
                ),
            )
        )

    # 2. Top dimension concentration
    if categories.enabled and categories.top_categories and categories.dimension:
        top1 = categories.top_categories[0]
        if top1.contribution_percentage is not None and top1.contribution_percentage >= 25.0:
            top3_share = sum(
                c.contribution_percentage for c in categories.top_categories[:3] if c.contribution_percentage is not None
            )
            label_metric = categories.metric or "record count"
            insights.append(
                AutomatedInsight(
                    id="category_leader",
                    title=f"'{top1.label}' accounts for {top1.contribution_percentage:.1f}% of {label_metric}",
                    description=(
                        f"Within '{categories.dimension}', '{top1.label}' holds the largest share "
                        f"({top1.metric_value:,.2f}). The top {min(3, len(categories.top_categories))} "
                        f"categories represent {top3_share:.1f}% combined."
                    ),
                    category="concentration",
                    importance="high" if top1.contribution_percentage >= 40 else "medium",
                    columns=[c for c in (categories.dimension, categories.metric) if c],
                    evidence={
                        "top_category": top1.label,
                        "top_value": top1.metric_value,
                        "top_share_pct": top1.contribution_percentage,
                        "top_3_share_pct": round(top3_share, 2),
                    },
                    suggested_investigation=(
                        "Evaluate concentration exposure and inspect whether lower-ranked categories are growing, "
                        "declining, or simply under-represented."
                    ),
                )
            )

    # 3. Declining historical periods streak / pattern
    if trends.enabled and trends.summary and trends.summary.valid_period_count >= 4:
        ts = trends.summary
        if ts.declining_periods_count >= max(2, (ts.valid_period_count - 1) // 2 + 1):
            insights.append(
                AutomatedInsight(
                    id="declining_periods",
                    title=f"{ts.declining_periods_count} of {ts.valid_period_count - 1} period transitions declined",
                    description=(
                        f"The historical {trends.granularity} series for '{trends.metric or 'record count'}' "
                        f"dropped relative to the prior observed period {ts.declining_periods_count} times "
                        f"(peak: {ts.highest_period} at {ts.highest_value:,.2f}; low: {ts.lowest_period} at {ts.lowest_value:,.2f})."
                    ),
                    category="trend",
                    importance="medium",
                    columns=[c for c in (trends.date_column, trends.metric) if c],
                    evidence={
                        "declining_transitions": ts.declining_periods_count,
                        "total_transitions": ts.valid_period_count - 1,
                        "highest_period": ts.highest_period,
                        "lowest_period": ts.lowest_period,
                    },
                    suggested_investigation=(
                        "Inspect seasonality, pricing changes, or missing reporting periods before drawing directional conclusions."
                    ),
                )
            )

    # 4. Strongest numerical correlation (association caveat required!)
    if correlations.enabled and correlations.pairs:
        strong = next((p for p in correlations.pairs if abs(p.coefficient) >= 0.5), None)
        if strong:
            insights.append(
                AutomatedInsight(
                    id="strong_correlation",
                    title=f"{strong.strength.replace('_', ' ').title()} {strong.direction} association between {strong.column_a} and {strong.column_b}",
                    description=(
                        f"{correlations.method.title()} r = {strong.coefficient:.2f} across "
                        f"{strong.pair_count:,} valid paired observations. Correlation indicates statistical "
                        "association, not proof of causation."
                    ),
                    category="correlation",
                    importance="medium" if abs(strong.coefficient) >= 0.7 else "low",
                    columns=[strong.column_a, strong.column_b],
                    evidence={
                        "method": correlations.method,
                        "coefficient": strong.coefficient,
                        "pair_count": strong.pair_count,
                        "strength": strong.strength,
                    },
                    suggested_investigation=(
                        "Check whether these columns are mathematically derived from one another (e.g., revenue and quantity) "
                        "or vary alongside a common third factor."
                    ),
                )
            )

    # 5. Statistical outliers in selected/key numeric columns
    if anomalies.enabled:
        notable = sorted(
            [r for r in anomalies.results if r.enabled and r.outlier_count > 0],
            key=lambda r: (r.outlier_percentage or 0.0),
            reverse=True,
        )
        if notable:
            top_anom = notable[0]
            high_n = len(top_anom.outlier_values_high)
            low_n = len(top_anom.outlier_values_low)
            insights.append(
                AutomatedInsight(
                    id="statistical_outliers",
                    title=f"'{top_anom.column}' contains {top_anom.outlier_count:,} statistical outlier(s) ({top_anom.outlier_percentage:.1f}%)",
                    description=(
                        f"Detected via {top_anom.method.upper()} thresholds "
                        f"[{top_anom.lower_bound:,.2f}, {top_anom.upper_bound:,.2f}] "
                        f"({high_n} above upper, {low_n} below lower). Unusual values are not automatically errors."
                    ),
                    category="anomaly",
                    importance="medium" if (top_anom.outlier_percentage or 0) >= 5.0 else "low",
                    columns=[top_anom.column],
                    evidence={
                        "method": top_anom.method,
                        "outlier_count": top_anom.outlier_count,
                        "outlier_percentage": top_anom.outlier_percentage,
                        "lower_bound": top_anom.lower_bound,
                        "upper_bound": top_anom.upper_bound,
                    },
                    suggested_investigation=(
                        "Inspect flagged records in the Anomalies tab to determine whether they represent valid peak events, "
                        "bulk transactions, returns, or data-entry mistakes."
                    ),
                )
            )

    # 6. Substantial missing data in key measure/date column
    row_count = int(len(prepared.loaded.dataframe))
    if row_count > 0:
        key_cols = [c for c in (business.primary_metric, trends.date_column) if c]
        for col in dict.fromkeys(key_cols):
            miss = prepared.column_missing_counts.get(col, 0)
            pct = miss / row_count * 100
            if pct >= 5.0:
                insights.append(
                    AutomatedInsight(
                        id=f"missing_{col}",
                        title=f"'{col}' is missing {pct:.1f}% of values",
                        description=(
                            f"{miss:,} of {row_count:,} rows have blank, null, or whitespace-only entries in '{col}'. "
                            "These rows are excluded from calculations that depend on this column."
                        ),
                        category="data_quality",
                        importance="high" if pct >= 15.0 else "medium",
                        columns=[col],
                        evidence={
                            "missing_count": miss,
                            "total_rows": row_count,
                            "missing_percentage": round(pct, 2),
                        },
                        suggested_investigation=(
                            "Confirm in the source system whether missing records represent unrecorded events or deliberate blanks."
                        ),
                    )
                )

    # 7. Duplicate records warning
    if prepared.duplicate_row_count > 0 and row_count > 0:
        dup_pct = prepared.duplicate_row_count / row_count * 100
        if dup_pct >= 1.0:
            insights.append(
                AutomatedInsight(
                    id="duplicate_records",
                    title=f"{prepared.duplicate_row_count:,} exact duplicate row(s) detected ({dup_pct:.1f}%)",
                    description=(
                        "Exact duplicate rows remain in the dataset because Phase 3 does not silently modify source records."
                    ),
                    category="data_quality",
                    importance="high" if dup_pct >= 5.0 else "medium",
                    columns=[],
                    evidence={
                        "duplicate_row_count": prepared.duplicate_row_count,
                        "duplicate_row_percentage": round(dup_pct, 2),
                    },
                    suggested_investigation=(
                        "Verify whether repeated rows are legitimate identical transactions or accidental export duplicates before summing totals."
                    ),
                )
            )

    # 8. Distribution skewness on primary numeric measure
    if business.primary_metric:
        pstat = next((s for s in descriptive.numeric if s.column == business.primary_metric), None)
        if pstat and pstat.skewness is not None and abs(pstat.skewness) >= 1.5 and pstat.count >= 20:
            skew_label = "right-skewed" if pstat.skewness > 0 else "left-skewed"
            insights.append(
                AutomatedInsight(
                    id="distribution_skew",
                    title=f"'{pstat.column}' distribution is strongly {skew_label}",
                    description=(
                        f"Mean ({pstat.mean:,.2f}) differs noticeably from median ({pstat.median:,.2f}), "
                        f"with skewness {pstat.skewness:.2f} across {pstat.count:,} valid observations."
                    ),
                    category="distribution",
                    importance="low",
                    columns=[pstat.column],
                    evidence={
                        "mean": pstat.mean,
                        "median": pstat.median,
                        "skewness": pstat.skewness,
                    },
                    suggested_investigation=(
                        "Consider comparing medians alongside averages so extreme values do not dominate interpretation."
                    ),
                )
            )

    rank = {"high": 0, "medium": 1, "low": 2}
    insights.sort(key=lambda item: rank[item.importance])
    return insights[:MAX_INSIGHTS]
