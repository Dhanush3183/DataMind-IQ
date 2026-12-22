"""Stateless exploratory data analysis and business intelligence API route."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, File, Form, Request, UploadFile, status
from pydantic import ValidationError

from app.config import Settings
from app.exceptions import DatasetProcessingError
from app.schemas.analysis import AnalysisConfigRequest, AnalysisRunResponse
from app.services.analytics.analysis_engine import run_analysis
from app.services.dataset_types import SheetSelectionNeeded
from app.services.file_loader import load_uploaded_dataset

router = APIRouter(prefix="/analysis", tags=["Analysis"])


def _parse_json_dict(raw: str | None, field_name: str, error_code: str) -> dict[str, Any]:
    if raw is None or not raw.strip():
        return {}
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise DatasetProcessingError(
            status.HTTP_400_BAD_REQUEST,
            error_code,
            f"Field '{field_name}' must contain valid JSON.",
        ) from exc
    if not isinstance(parsed, dict):
        raise DatasetProcessingError(
            status.HTTP_400_BAD_REQUEST,
            error_code,
            f"Field '{field_name}' must be a JSON object.",
        )
    return parsed


@router.post(
    "/run",
    response_model=AnalysisRunResponse,
    status_code=status.HTTP_200_OK,
    summary="Run exploratory data analysis and business intelligence calculations",
    description=(
        "Statelessly parses the uploaded CSV or XLSX file once in memory, validates role "
        "mappings and analysis settings, and runs descriptive stats, KPIs, business comparisons, "
        "historical trends, category analysis, correlations, statistical anomaly detection, and "
        "rule-based automated data insights."
    ),
)
async def run_dataset_analysis(
    request: Request,
    file: UploadFile = File(..., description="Original CSV (.csv) or Excel (.xlsx) file."),
    sheet_name: str | None = Form(
        default=None,
        description="Optional worksheet name for Excel (.xlsx) workbooks.",
    ),
    column_role_mappings: str | None = Form(
        default=None,
        description="Optional JSON object mapping column names to roles.",
    ),
    analysis_config: str | None = Form(
        default=None,
        description="Optional JSON object configuring metrics, granularity, correlations, and anomalies.",
    ),
) -> AnalysisRunResponse:
    settings: Settings = request.app.state.settings

    raw_mappings = _parse_json_dict(
        column_role_mappings,
        "column_role_mappings",
        "INVALID_COLUMN_MAPPINGS",
    )
    role_overrides: dict[str, str] = {}
    for key, val in raw_mappings.items():
        if not isinstance(key, str) or not isinstance(val, str):
            raise DatasetProcessingError(
                status.HTTP_400_BAD_REQUEST,
                "INVALID_COLUMN_MAPPINGS",
                "column_role_mappings must map string column names to string role values.",
            )
        role_overrides[key] = val

    raw_config = _parse_json_dict(
        analysis_config,
        "analysis_config",
        "INVALID_ANALYSIS_CONFIG",
    )
    try:
        parsed_config = AnalysisConfigRequest.model_validate(raw_config)
    except ValidationError as exc:
        raise DatasetProcessingError(
            status.HTTP_400_BAD_REQUEST,
            "INVALID_ANALYSIS_CONFIG",
            f"Invalid analysis_config parameters: {exc.errors()[0]['msg'] if exc.errors() else 'validation failed'}.",
        ) from exc

    try:
        loaded = await load_uploaded_dataset(
            upload=file,
            settings=settings,
            sheet_name=sheet_name,
        )
    finally:
        await file.close()

    if isinstance(loaded, SheetSelectionNeeded):
        raise DatasetProcessingError(
            status.HTTP_400_BAD_REQUEST,
            "SHEET_SELECTION_REQUIRED",
            "Multiple usable worksheets exist. Provide sheet_name before running analysis.",
        )

    return run_analysis(
        loaded=loaded,
        role_overrides=role_overrides,
        config=parsed_config,
    )
