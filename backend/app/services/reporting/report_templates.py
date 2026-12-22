"""Default section templates, labels, and complexity estimators per report type."""

from __future__ import annotations

from typing import Literal

from app.schemas.report import ReportSectionId, ReportType

SECTION_META: dict[ReportSectionId, tuple[str, str]] = {
    "executive_summary": ("Executive Summary", "Concise performance highlights, key risks, and priority actions."),
    "dataset_overview": ("Dataset Overview", "File metadata, schema, column types, roles, and date span."),
    "data_quality": ("Data Quality Analysis", "Missingness, duplicates, type issues, and cleaning recommendations."),
    "kpi_analysis": ("Business KPIs", "Validated generic and sales-specific KPIs with coverage notes."),
    "business_performance": ("Business Performance", "Period-over-period comparisons and top-level business summary."),
    "product_analysis": ("Product Performance", "Top and bottom products with revenue/metric contribution shares."),
    "regional_analysis": ("Regional Performance", "Regional comparisons and geographic concentration analysis."),
    "historical_trends": ("Historical Trends", "Chronological trend line, peak/low periods, and growth direction."),
    "correlation_analysis": ("Correlation Analysis", "Pearson/Spearman matrix and strongest statistical associations."),
    "anomaly_detection": ("Anomaly Detection", "IQR or MAD statistical outliers (non-causal magnitude checks)."),
    "forecasting": ("Forecasting Results", "Selected model predictions, horizon, and empirical uncertainty bands."),
    "model_comparison": ("Model Comparison", "Chronological expanding-window backtest metrics (MAE, RMSE, WAPE, sMAPE)."),
    "demand_intelligence": ("Demand Intelligence", "Grouped product/category demand forecasts and variability notes."),
    "what_if_scenarios": ("What-if Scenarios", "Non-causal arithmetic multipliers vs baseline forecast."),
    "inventory_intelligence": ("Inventory Intelligence", "Lead-time demand, coverage, and reorder points (when supplied)."),
    "recommendations": ("Business Recommendations", "Evidence-backed actions, metrics to monitor, and assumptions."),
    "methodology_limitations": ("Methodology & Limitations", "Definitions, validation approach, uncertainty notes, and constraints."),
}

REPORT_TYPE_DEFAULTS: dict[ReportType, list[ReportSectionId]] = {
    "executive": [
        "executive_summary",
        "kpi_analysis",
        "business_performance",
        "product_analysis",
        "historical_trends",
        "forecasting",
        "data_quality",
        "recommendations",
        "methodology_limitations",
    ],
    "comprehensive": [
        "executive_summary",
        "dataset_overview",
        "data_quality",
        "kpi_analysis",
        "business_performance",
        "product_analysis",
        "regional_analysis",
        "historical_trends",
        "correlation_analysis",
        "anomaly_detection",
        "forecasting",
        "model_comparison",
        "demand_intelligence",
        "what_if_scenarios",
        "inventory_intelligence",
        "recommendations",
        "methodology_limitations",
    ],
    "predictive": [
        "executive_summary",
        "forecasting",
        "model_comparison",
        "demand_intelligence",
        "what_if_scenarios",
        "inventory_intelligence",
        "recommendations",
        "methodology_limitations",
    ],
}

REPORT_TYPE_LABELS: dict[ReportType, str] = {
    "executive": "Executive Business Report",
    "comprehensive": "Comprehensive Analytics Report",
    "predictive": "Predictive Intelligence Report",
}


def estimate_report_complexity(
    report_type: ReportType,
    enabled_count: int,
) -> tuple[str, Literal["Concise", "Standard", "Comprehensive"]]:
    if report_type == "executive" or enabled_count <= 7:
        return "4-8 pages", "Concise"
    if report_type == "predictive" or enabled_count <= 11:
        return "6-12 pages", "Standard"
    return "10-20 pages", "Comprehensive"
