"""Pydantic schemas for Phase 7 Business Intelligence PDF reporting."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ReportType = Literal["executive", "comprehensive", "predictive"]
ReportTheme = Literal["corporate_blue", "minimal_professional", "dark_executive"]
ReportPageSize = Literal["a4", "letter"]

ReportSectionId = Literal[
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
]


class ReportMetadataInput(BaseModel):
    """Optional user-supplied cover branding (strictly escaped before rendering)."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(default="Business Intelligence Report", min_length=1, max_length=120)
    subtitle: str | None = Field(default=None, max_length=180)
    organization: str | None = Field(default=None, max_length=100)
    prepared_by: str | None = Field(default=None, max_length=80)
    reporting_period: str | None = Field(default=None, max_length=80)
    confidentiality_label: str | None = Field(default=None, max_length=40)


class ReportConfigRequest(BaseModel):
    """Validated report configuration submitted to /report/preview and /report/pdf."""

    model_config = ConfigDict(extra="forbid")

    report_type: ReportType = "executive"
    sections: list[ReportSectionId] | None = None
    theme: ReportTheme = "corporate_blue"
    page_size: ReportPageSize = "a4"
    include_ai_insights: bool = False
    scenario_adjustment_pct: float = Field(default=20.0, ge=-50.0, le=100.0)
    metadata: ReportMetadataInput = Field(default_factory=ReportMetadataInput)


class SectionAvailabilityItem(BaseModel):
    id: ReportSectionId
    label: str
    description: str
    available: bool
    default_enabled: bool
    reason: str | None = None


class ReportPreviewResponse(BaseModel):
    """Genuine pre-generation structure summary built from real dataset profiling & analytics."""

    dataset_filename: str
    file_type: Literal["csv", "xlsx"]
    sheet_name: str | None = None
    row_count: int
    column_count: int
    report_type: ReportType
    theme: ReportTheme
    page_size: ReportPageSize
    available_sections: list[SectionAvailabilityItem]
    forecast_available: bool
    forecast_reason: str | None = None
    inventory_available: bool
    inventory_reason: str | None = None
    ai_available: bool
    ai_note: str
    estimated_pages_range: str
    complexity_label: Literal["Concise", "Standard", "Comprehensive"]
    summary_highlights: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class ReadinessResponse(BaseModel):
    """Readiness probe verifying core initialization without invoking external AI."""

    status: Literal["ready"]
    service: str
    version: str
    langgraph_compiled: bool
    gemini_configured: bool
    pdf_engine: str
