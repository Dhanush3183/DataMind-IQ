"""Stateless Business Intelligence PDF report preview and generation routes (Phase 7)."""

from __future__ import annotations

import logging

from fastapi import APIRouter, File, Form, Request, Response, UploadFile, status
from pydantic import ValidationError

from app.api.routes.forecast import parse_forecast_config, parse_json_object, parse_role_mappings
from app.config import Settings
from app.exceptions import DatasetProcessingError
from app.schemas.analysis import AnalysisConfigRequest
from app.schemas.forecast import InventoryConfigRequest
from app.schemas.report import ReportConfigRequest, ReportPreviewResponse
from app.services.analytics.analysis_engine import _validate_role_overrides
from app.services.dataset_types import SheetSelectionNeeded
from app.services.file_loader import load_uploaded_dataset
from app.services.reporting.report_service import generate_pdf_report, preview_report_structure

logger = logging.getLogger("datamind_iq.report")
router = APIRouter(prefix="/report", tags=["Reports"])


def _parse_report_config(raw: str | None) -> ReportConfigRequest:
    obj = parse_json_object(raw, "report_config", "INVALID_REPORT_CONFIG")
    try:
        return ReportConfigRequest.model_validate(obj)
    except ValidationError as exc:
        msg = exc.errors()[0]["msg"] if exc.errors() else "validation failed"
        raise DatasetProcessingError(
            status.HTTP_400_BAD_REQUEST,
            "INVALID_REPORT_CONFIG",
            f"Invalid report_config parameters: {msg}.",
        ) from exc


def _parse_analysis_cfg(raw: str | None) -> AnalysisConfigRequest:
    obj = parse_json_object(raw, "analysis_config", "INVALID_ANALYSIS_CONFIG")
    try:
        return AnalysisConfigRequest.model_validate(obj)
    except ValidationError as exc:
        msg = exc.errors()[0]["msg"] if exc.errors() else "validation failed"
        raise DatasetProcessingError(
            status.HTTP_400_BAD_REQUEST,
            "INVALID_ANALYSIS_CONFIG",
            f"Invalid analysis_config parameters: {msg}.",
        ) from exc


def _parse_inventory_cfg(raw: str | None) -> InventoryConfigRequest:
    obj = parse_json_object(raw, "inventory_config", "INVALID_INVENTORY_CONFIG")
    try:
        return InventoryConfigRequest.model_validate(obj)
    except ValidationError as exc:
        msg = exc.errors()[0]["msg"] if exc.errors() else "validation failed"
        raise DatasetProcessingError(
            status.HTTP_400_BAD_REQUEST,
            "INVALID_INVENTORY_CONFIG",
            f"Invalid inventory_config parameters: {msg}.",
        ) from exc


@router.post(
    "/preview",
    response_model=ReportPreviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Inspect real section availability and metadata before generating a PDF report",
)
async def preview_report_endpoint(
    request: Request,
    file: UploadFile = File(...),
    sheet_name: str | None = Form(default=None),
    column_role_mappings: str | None = Form(default=None),
    report_config: str | None = Form(default=None),
    analysis_config: str | None = Form(default=None),
    forecast_config: str | None = Form(default=None),
    inventory_config: str | None = Form(default=None),
) -> ReportPreviewResponse:
    settings: Settings = request.app.state.settings
    r_cfg = _parse_report_config(report_config)
    a_cfg = _parse_analysis_cfg(analysis_config)
    f_cfg = parse_forecast_config(forecast_config)
    i_cfg = _parse_inventory_cfg(inventory_config)
    roles_raw = parse_role_mappings(column_role_mappings)

    try:
        loaded = await load_uploaded_dataset(upload=file, settings=settings, sheet_name=sheet_name)
    finally:
        await file.close()

    if isinstance(loaded, SheetSelectionNeeded):
        raise DatasetProcessingError(
            status.HTTP_400_BAD_REQUEST,
            "SHEET_SELECTION_REQUIRED",
            "Multiple usable worksheets exist. Provide sheet_name before previewing reports.",
        )

    roles = _validate_role_overrides(loaded, roles_raw)
    return await preview_report_structure(
        loaded=loaded,
        role_overrides=roles,
        report_config=r_cfg,
        analysis_config=a_cfg,
        forecast_config=f_cfg,
        inventory_config=i_cfg,
        settings=settings,
    )


@router.post(
    "/pdf",
    status_code=status.HTTP_200_OK,
    summary="Generate and stream a Business Intelligence PDF report strictly in memory",
    responses={
        200: {
            "content": {"application/pdf": {}},
            "description": "Validated in-memory PDF attachment.",
        }
    },
)
async def generate_pdf_report_endpoint(
    request: Request,
    file: UploadFile = File(...),
    sheet_name: str | None = Form(default=None),
    column_role_mappings: str | None = Form(default=None),
    report_config: str | None = Form(default=None),
    analysis_config: str | None = Form(default=None),
    forecast_config: str | None = Form(default=None),
    inventory_config: str | None = Form(default=None),
) -> Response:
    settings: Settings = request.app.state.settings
    r_cfg = _parse_report_config(report_config)
    a_cfg = _parse_analysis_cfg(analysis_config)
    f_cfg = parse_forecast_config(forecast_config)
    i_cfg = _parse_inventory_cfg(inventory_config)
    roles_raw = parse_role_mappings(column_role_mappings)

    try:
        loaded = await load_uploaded_dataset(upload=file, settings=settings, sheet_name=sheet_name)
    finally:
        await file.close()

    if isinstance(loaded, SheetSelectionNeeded):
        raise DatasetProcessingError(
            status.HTTP_400_BAD_REQUEST,
            "SHEET_SELECTION_REQUIRED",
            "Multiple usable worksheets exist. Provide sheet_name before generating a PDF report.",
        )

    roles = _validate_role_overrides(loaded, roles_raw)
    try:
        pdf_bytes, safe_filename, page_count, ai_used = await generate_pdf_report(
            loaded=loaded,
            role_overrides=roles,
            report_config=r_cfg,
            analysis_config=a_cfg,
            forecast_config=f_cfg,
            inventory_config=i_cfg,
            settings=settings,
        )
    except Exception as exc:
        logger.error("pdf_generation_failed error_type=%s", type(exc).__name__)
        raise DatasetProcessingError(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "PDF_GENERATION_FAILED",
            "Unable to compile the PDF report for this dataset and configuration.",
        ) from exc

    # Safe operational log only (zero filenames, zero raw data, zero titles, zero secrets).
    logger.info(
        "pdf_report_generated type=%s theme=%s pages=%d bytes=%d ai_used=%s",
        r_cfg.report_type,
        r_cfg.theme,
        page_count,
        len(pdf_bytes),
        ai_used,
    )

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{safe_filename}"',
            "X-Report-Pages": str(page_count),
            "X-Report-AI-Used": "true" if ai_used else "false",
            "Cache-Control": "no-store",
        },
    )
