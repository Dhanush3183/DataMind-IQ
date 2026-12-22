"""Main orchestrator for stateless Phase 3 exploratory and business intelligence analysis."""

from __future__ import annotations

from typing import Literal

from fastapi import status

from app.exceptions import DatasetProcessingError
from app.schemas.analysis import (
    AnalysisConfigRequest,
    AnalysisDatasetInfo,
    AnalysisMetadata,
    AnalysisOverviewSection,
    AnalysisRunResponse,
    AnomalyAnalysisSection,
    BusinessAnalysisSection,
    CategoryAnalysisSection,
    CorrelationAnalysisSection,
    TrendAnalysisSection,
)
from app.schemas.dataset import ColumnRole
from app.services.analytics.anomaly_detection import compute_anomaly_analysis
from app.services.analytics.business_analysis import compute_business_analysis
from app.services.analytics.category_analysis import compute_category_analysis
from app.services.analytics.correlation_analysis import compute_correlation_analysis
from app.services.analytics.descriptive_stats import (
    compute_dataset_summary,
    compute_descriptive_statistics,
)
from app.services.analytics.insight_engine import generate_automated_insights
from app.services.analytics.kpi_engine import compute_kpis
from app.services.analytics.prepared import prepare_dataset_for_analysis
from app.services.analytics.trend_analysis import compute_trend_analysis
from app.services.dataset_types import LoadedDataset

_VALID_ROLES = {"date", "measure", "dimension", "identifier", "text", "ignore", "unknown"}


def _validate_role_overrides(
    loaded: LoadedDataset,
    role_overrides: dict[str, str],
) -> dict[str, ColumnRole]:
    valid_columns = {h.display_name for h in loaded.headers}
    cleaned: dict[str, ColumnRole] = {}
    for col, role in role_overrides.items():
        if col not in valid_columns:
            raise DatasetProcessingError(
                status.HTTP_400_BAD_REQUEST,
                "INVALID_COLUMN_MAPPINGS",
                f"Column '{col}' in column_role_mappings does not exist in this dataset.",
            )
        if role not in _VALID_ROLES:
            raise DatasetProcessingError(
                status.HTTP_400_BAD_REQUEST,
                "INVALID_COLUMN_MAPPINGS",
                f"Invalid role '{role}' provided for column '{col}'.",
            )
        cleaned[col] = role  # type: ignore[assignment]
    return cleaned


def _validate_explicit_columns(loaded: LoadedDataset, config: AnalysisConfigRequest) -> None:
    valid_columns = {h.display_name for h in loaded.headers}
    single_fields = {
        "date_column": config.date_column,
        "primary_metric": config.primary_metric,
        "secondary_metric": config.secondary_metric,
        "quantity_column": config.quantity_column,
        "identifier_column": config.identifier_column,
        "group_by": config.group_by,
        "secondary_group_by": config.secondary_group_by,
        "anomaly_column": config.anomaly_column,
    }
    for field_name, col_val in single_fields.items():
        if col_val is not None and col_val != "" and col_val not in valid_columns:
            raise DatasetProcessingError(
                status.HTTP_400_BAD_REQUEST,
                "INVALID_ANALYSIS_CONFIG",
                f"Selected {field_name} '{col_val}' does not exist in this dataset.",
            )
    if config.correlation_columns:
        for col in config.correlation_columns:
            if col not in valid_columns:
                raise DatasetProcessingError(
                    status.HTTP_400_BAD_REQUEST,
                    "INVALID_ANALYSIS_CONFIG",
                    f"Correlation column '{col}' does not exist in this dataset.",
                )


def run_analysis(
    loaded: LoadedDataset,
    role_overrides: dict[str, str] | None = None,
    config: AnalysisConfigRequest | None = None,
) -> AnalysisRunResponse:
    """Execute Phase 3 exploratory & BI analysis on a single already-parsed LoadedDataset."""
    resolved_config = config or AnalysisConfigRequest()
    validated_roles = _validate_role_overrides(loaded, role_overrides or {})
    _validate_explicit_columns(loaded, resolved_config)

    prepared = prepare_dataset_for_analysis(loaded, validated_roles, resolved_config)
    limitations = list(prepared.limitations)

    if len(loaded.dataframe) == 0:
        limitations.append("Dataset contains headers only (0 data rows). Statistical sections are unavailable.")

    # Resolve active columns with validated fallbacks.
    date_col = (
        resolved_config.date_column
        if resolved_config.date_column in prepared.date_series
        else prepared.default_date_col
    )
    primary_metric = (
        resolved_config.primary_metric
        if resolved_config.primary_metric in prepared.numeric_series
        else prepared.default_primary_metric
    )
    secondary_metric = (
        resolved_config.secondary_metric
        if resolved_config.secondary_metric in prepared.numeric_series
        else prepared.default_secondary_metric
    )
    qty_col = (
        resolved_config.quantity_column
        if resolved_config.quantity_column in prepared.numeric_series
        else prepared.quantity_col
    )
    id_col = (
        resolved_config.identifier_column
        if resolved_config.identifier_column in loaded.dataframe.columns
        else prepared.order_id_col or (
            prepared.options.identifier_columns[0].name
            if prepared.options.identifier_columns
            else None
        )
    )
    group_by = (
        resolved_config.group_by
        if resolved_config.group_by in loaded.dataframe.columns
        else prepared.default_group_by
    )
    secondary_group = (
        resolved_config.secondary_group_by
        if resolved_config.secondary_group_by in loaded.dataframe.columns
        else None
    )

    # 1. Descriptive statistics & dataset summary.
    summary = compute_dataset_summary(prepared)
    descriptive = compute_descriptive_statistics(prepared)

    # 2. Isolated analytical sections so one unavailable section never fails the dashboard.
    try:
        business = compute_business_analysis(
            prepared=prepared,
            primary_metric=primary_metric,
            group_by=group_by,
            secondary_group_by=secondary_group,
            quantity_col=qty_col,
            date_col=date_col,
            preferred_granularity=resolved_config.time_granularity,
        )
    except Exception:
        business = BusinessAnalysisSection(
            enabled=False,
            reason="Business performance comparisons could not be computed for the selected columns.",
        )

    try:
        trends = compute_trend_analysis(
            prepared=prepared,
            date_col=date_col,
            metric=primary_metric,
            aggregation=resolved_config.aggregation,
            requested_granularity=resolved_config.time_granularity,
        )
    except Exception:
        trends = TrendAnalysisSection(
            enabled=False,
            reason="Historical trend analysis could not be computed for the selected date and metric.",
        )

    try:
        categories = compute_category_analysis(
            prepared=prepared,
            dimension=group_by,
            metric=primary_metric,
            aggregation=resolved_config.aggregation,
            top_n=resolved_config.top_n_categories,
        )
    except Exception:
        categories = CategoryAnalysisSection(
            enabled=False,
            reason="Category analysis could not be computed for the selected dimension and metric.",
        )

    try:
        correlations = compute_correlation_analysis(
            prepared=prepared,
            method=resolved_config.correlation_method,
            requested_columns=resolved_config.correlation_columns,
        )
    except Exception:
        correlations = CorrelationAnalysisSection(
            enabled=False,
            reason="Correlation analysis could not be computed for the selected numerical columns.",
            method=resolved_config.correlation_method,
        )

    try:
        anomalies = compute_anomaly_analysis(
            prepared=prepared,
            method=resolved_config.anomaly_method,
            selected_column=resolved_config.anomaly_column,
        )
    except Exception:
        anomalies = AnomalyAnalysisSection(
            enabled=False,
            reason="Statistical anomaly detection could not be computed for this dataset.",
            method=resolved_config.anomaly_method,
        )

    # 3. Adaptive KPIs & deterministic Automated Data Insights.
    kpis = compute_kpis(
        prepared=prepared,
        primary_metric=primary_metric,
        secondary_metric=secondary_metric,
        quantity_col=qty_col,
        identifier_col=id_col,
        date_col=date_col,
        period_comparison=business.period_comparison,
    )
    insights = generate_automated_insights(
        prepared=prepared,
        descriptive=descriptive,
        business=business,
        trends=trends,
        categories=categories,
        correlations=correlations,
        anomalies=anomalies,
    )

    generated_sections = ["overview"]
    if business.enabled:
        generated_sections.append("business")
    if trends.enabled:
        generated_sections.append("trends")
    if categories.enabled:
        generated_sections.append("categories")
    if correlations.enabled:
        generated_sections.append("correlations")
    if anomalies.enabled:
        generated_sections.append("anomalies")

    if not trends.enabled and trends.reason:
        limitations.append(trends.reason)
    if not correlations.enabled and correlations.reason:
        limitations.append(correlations.reason)

    mode: Literal["sales_transactional", "general_business"] = (
        "sales_transactional" if prepared.dataset_mode == "sales_transactional" else "general_business"
    )
    currency_src: Literal["detected", "user_selected", "none"] = (
        "detected"
        if prepared.currency_source == "detected"
        else ("user_selected" if prepared.currency_source == "user_selected" else "none")
    )

    return AnalysisRunResponse(
        status="success",
        dataset=AnalysisDatasetInfo(
            filename=loaded.filename,
            file_type=loaded.file_type,
            row_count=int(len(loaded.dataframe)),
            column_count=int(len(loaded.headers)),
            sheet_name=loaded.selected_sheet,
        ),
        analysis_metadata=AnalysisMetadata(
            dataset_mode=mode,
            mode_reason=prepared.mode_reason,
            currency=prepared.currency,
            currency_source=currency_src,
            generated_sections=generated_sections,
            resolved_config={
                "date_column": date_col,
                "primary_metric": primary_metric,
                "secondary_metric": secondary_metric,
                "quantity_column": qty_col,
                "identifier_column": id_col,
                "group_by": group_by,
                "aggregation": resolved_config.aggregation,
                "time_granularity": trends.granularity,
                "top_n_categories": resolved_config.top_n_categories,
                "correlation_method": resolved_config.correlation_method,
                "correlation_columns": correlations.columns,
                "anomaly_method": resolved_config.anomaly_method,
                "anomaly_column": anomalies.selected_column,
                "currency": prepared.currency,
            },
            limitations=list(dict.fromkeys(limitations)),
        ),
        options=prepared.options,
        overview=AnalysisOverviewSection(
            summary=summary,
            kpis=kpis,
            descriptive_statistics=descriptive,
            insights=insights,
        ),
        business_analysis=business,
        trends=trends,
        categories=categories,
        correlations=correlations,
        anomalies=anomalies,
    )
