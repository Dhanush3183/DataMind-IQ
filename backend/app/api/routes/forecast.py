"""PredictIQ stateless forecasting API route."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, File, Form, Request, UploadFile, status
from pydantic import ValidationError

from app.config import Settings
from app.exceptions import DatasetProcessingError
from app.schemas.forecast import ForecastConfigRequest, ForecastRunResponse
from app.services.dataset_types import SheetSelectionNeeded
from app.services.file_loader import load_uploaded_dataset
from app.services.forecasting.forecast_engine import run_forecast

router = APIRouter(prefix="/forecast", tags=["Forecasting"])


def parse_json_object(raw: str | None, field_name: str, error_code: str) -> dict[str, Any]:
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


def parse_role_mappings(raw: str | None) -> dict[str, str]:
    obj = parse_json_object(raw, "column_role_mappings", "INVALID_COLUMN_MAPPINGS")
    cleaned: dict[str, str] = {}
    for k, v in obj.items():
        if not isinstance(k, str) or not isinstance(v, str):
            raise DatasetProcessingError(
                status.HTTP_400_BAD_REQUEST,
                "INVALID_COLUMN_MAPPINGS",
                "column_role_mappings must map string column names to string role values.",
            )
        cleaned[k] = v
    return cleaned


def parse_forecast_config(raw: str | None) -> ForecastConfigRequest:
    obj = parse_json_object(raw, "forecast_config", "INVALID_FORECAST_CONFIG")
    try:
        return ForecastConfigRequest.model_validate(obj)
    except ValidationError as exc:
        msg = exc.errors()[0]["msg"] if exc.errors() else "validation failed"
        raise DatasetProcessingError(
            status.HTTP_400_BAD_REQUEST,
            "INVALID_FORECAST_CONFIG",
            f"Invalid forecast_config parameters: {msg}.",
        ) from exc


@router.post(
    "/run",
    response_model=ForecastRunResponse,
    status_code=status.HTTP_200_OK,
    summary="Run PredictIQ time-series forecasting and chronological backtesting",
)
async def run_forecast_endpoint(
    request: Request,
    file: UploadFile = File(..., description="Original CSV (.csv) or Excel (.xlsx) file."),
    sheet_name: str | None = Form(default=None),
    column_role_mappings: str | None = Form(default=None),
    forecast_config: str | None = Form(default=None),
) -> ForecastRunResponse:
    settings: Settings = request.app.state.settings
    roles = parse_role_mappings(column_role_mappings)
    cfg = parse_forecast_config(forecast_config)

    try:
        loaded = await load_uploaded_dataset(upload=file, settings=settings, sheet_name=sheet_name)
    finally:
        await file.close()

    if isinstance(loaded, SheetSelectionNeeded):
        raise DatasetProcessingError(
            status.HTTP_400_BAD_REQUEST,
            "SHEET_SELECTION_REQUIRED",
            "Multiple usable worksheets exist. Provide sheet_name before running forecasting.",
        )

    return run_forecast(loaded=loaded, role_overrides=roles, config=cfg)
