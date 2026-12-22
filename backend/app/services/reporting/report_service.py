"""High-level stateless report preview and PDF generation service."""

from __future__ import annotations

import asyncio

from app.config import Settings
from app.schemas.analysis import AnalysisConfigRequest
from app.schemas.dataset import ColumnRole
from app.schemas.forecast import ForecastConfigRequest, InventoryConfigRequest
from app.schemas.report import ReportConfigRequest, ReportPreviewResponse
from app.services.dataset_types import LoadedDataset
from app.services.reporting.pdf_builder import build_pdf_bytes
from app.services.reporting.report_context import build_report_context
from app.services.reporting.report_styles import fmt_number, sanitize_download_filename
from app.services.reporting.report_templates import estimate_report_complexity
from app.services.reporting.report_validation import validate_pdf_bytes


async def preview_report_structure(
    *,
    loaded: LoadedDataset,
    role_overrides: dict[str, ColumnRole],
    report_config: ReportConfigRequest,
    analysis_config: AnalysisConfigRequest,
    forecast_config: ForecastConfigRequest,
    inventory_config: InventoryConfigRequest,
    settings: Settings,
) -> ReportPreviewResponse:
    """Inspect real dataset/analysis/forecast availability before compiling a PDF."""
    ctx = await build_report_context(
        loaded=loaded,
        role_overrides=role_overrides,
        report_config=report_config,
        analysis_config=analysis_config,
        forecast_config=forecast_config,
        inventory_config=inventory_config,
        settings=settings,
        run_ai=False,
    )
    fc_ok = bool(ctx.forecast and ctx.forecast.status == "success")
    inv_ok = bool(ctx.inventory and ctx.inventory.status == "success")
    est_pages, complexity = estimate_report_complexity(
        report_config.report_type, len(ctx.enabled_sections)
    )

    highlights: list[str] = [
        f"{ctx.profile.dataset.row_count:,} rows x {ctx.profile.dataset.column_count} columns · {fmt_number(ctx.profile.overview.completeness_percentage)}% complete",
    ]
    for k in ctx.analysis.overview.kpis[:3]:
        if k.id != "total_records" and k.id != "completeness":
            val = fmt_number(k.value, k.unit) if isinstance(k.value, (int, float)) else str(k.value)
            highlights.append(f"{k.name}: {val}")
    if fc_ok and ctx.forecast and ctx.forecast.selected_model:
        highlights.append(
            f"Forecast ready: {ctx.forecast.selected_model.display_name} (WAPE {fmt_number(ctx.forecast.selected_model.metrics.wape)}%)"
        )

    return ReportPreviewResponse(
        dataset_filename=ctx.loaded.filename,
        file_type=ctx.loaded.file_type,
        sheet_name=ctx.loaded.selected_sheet,
        row_count=ctx.profile.dataset.row_count,
        column_count=ctx.profile.dataset.column_count,
        report_type=report_config.report_type,
        theme=report_config.theme,
        page_size=report_config.page_size,
        available_sections=ctx.available_sections,
        forecast_available=fc_ok,
        forecast_reason=None if fc_ok else (ctx.forecast.suitability.reason if ctx.forecast else "Forecast unavailable."),
        inventory_available=inv_ok,
        inventory_reason=None if inv_ok else (ctx.inventory.reason if ctx.inventory else "Stock/lead-time missing."),
        ai_available=settings.is_gemini_configured,
        ai_note=ctx.ai_note,
        estimated_pages_range=est_pages,
        complexity_label=complexity,
        summary_highlights=highlights,
        warnings=ctx.warnings,
    )


async def generate_pdf_report(
    *,
    loaded: LoadedDataset,
    role_overrides: dict[str, ColumnRole],
    report_config: ReportConfigRequest,
    analysis_config: AnalysisConfigRequest,
    forecast_config: ForecastConfigRequest,
    inventory_config: InventoryConfigRequest,
    settings: Settings,
) -> tuple[bytes, str, int, bool]:
    """Build and validate a complete PDF strictly in memory.

    Returns ``(pdf_bytes, safe_filename, page_count, ai_used)``.
    """
    ctx = await build_report_context(
        loaded=loaded,
        role_overrides=role_overrides,
        report_config=report_config,
        analysis_config=analysis_config,
        forecast_config=forecast_config,
        inventory_config=inventory_config,
        settings=settings,
        run_ai=report_config.include_ai_insights,
    )
    pdf_bytes = await asyncio.to_thread(build_pdf_bytes, ctx)
    page_count = validate_pdf_bytes(pdf_bytes)
    safe_name = sanitize_download_filename(
        report_config.metadata.title,
        report_config.report_type,
    )
    return pdf_bytes, safe_name, page_count, ctx.ai_used
