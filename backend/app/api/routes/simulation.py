"""PredictIQ What-if simulation and Inventory Intelligence API routes."""

from __future__ import annotations

from fastapi import APIRouter, File, Form, Request, UploadFile, status
from pydantic import ValidationError

from app.api.routes.forecast import (
    parse_forecast_config,
    parse_json_object,
    parse_role_mappings,
)
from app.config import Settings
from app.exceptions import DatasetProcessingError
from app.schemas.forecast import (
    InventoryConfigRequest,
    InventoryRunResponse,
    ScenarioConfigRequest,
    SimulationRunResponse,
)
from app.services.dataset_types import SheetSelectionNeeded
from app.services.file_loader import load_uploaded_dataset
from app.services.forecasting.forecast_engine import validate_forecast_role_overrides
from app.services.forecasting.inventory_analysis import run_inventory_analysis
from app.services.forecasting.simulation_engine import run_simulation

router = APIRouter(prefix="/forecast", tags=["Forecasting"])


@router.post(
    "/simulate",
    response_model=SimulationRunResponse,
    status_code=status.HTTP_200_OK,
    summary="Run What-if arithmetic scenario simulation against baseline forecast",
)
async def simulate_forecast_endpoint(
    request: Request,
    file: UploadFile = File(...),
    sheet_name: str | None = Form(default=None),
    column_role_mappings: str | None = Form(default=None),
    forecast_config: str | None = Form(default=None),
    scenario_config: str | None = Form(default=None),
) -> SimulationRunResponse:
    settings: Settings = request.app.state.settings
    roles = parse_role_mappings(column_role_mappings)
    f_cfg = parse_forecast_config(forecast_config)

    raw_scn = parse_json_object(scenario_config, "scenario_config", "INVALID_SCENARIO_CONFIG")
    try:
        s_cfg = ScenarioConfigRequest.model_validate(raw_scn)
    except ValidationError as exc:
        msg = exc.errors()[0]["msg"] if exc.errors() else "validation failed"
        raise DatasetProcessingError(
            status.HTTP_400_BAD_REQUEST,
            "INVALID_SCENARIO_CONFIG",
            f"Invalid scenario_config parameters: {msg}.",
        ) from exc

    try:
        loaded = await load_uploaded_dataset(upload=file, settings=settings, sheet_name=sheet_name)
    finally:
        await file.close()

    if isinstance(loaded, SheetSelectionNeeded):
        raise DatasetProcessingError(
            status.HTTP_400_BAD_REQUEST,
            "SHEET_SELECTION_REQUIRED",
            "Multiple usable worksheets exist. Provide sheet_name before running simulation.",
        )

    validated_roles = validate_forecast_role_overrides(loaded, roles)
    return run_simulation(
        loaded=loaded,
        role_overrides=validated_roles,
        forecast_config=f_cfg,
        scenario_config=s_cfg,
    )


@router.post(
    "/inventory",
    response_model=InventoryRunResponse,
    status_code=status.HTTP_200_OK,
    summary="Compute lead-time demand, stock coverage, and reorder points",
)
async def inventory_forecast_endpoint(
    request: Request,
    file: UploadFile = File(...),
    sheet_name: str | None = Form(default=None),
    column_role_mappings: str | None = Form(default=None),
    forecast_config: str | None = Form(default=None),
    inventory_config: str | None = Form(default=None),
) -> InventoryRunResponse:
    settings: Settings = request.app.state.settings
    roles = parse_role_mappings(column_role_mappings)
    f_cfg = parse_forecast_config(forecast_config)

    raw_inv = parse_json_object(inventory_config, "inventory_config", "INVALID_INVENTORY_CONFIG")
    try:
        i_cfg = InventoryConfigRequest.model_validate(raw_inv)
    except ValidationError as exc:
        msg = exc.errors()[0]["msg"] if exc.errors() else "validation failed"
        raise DatasetProcessingError(
            status.HTTP_400_BAD_REQUEST,
            "INVALID_INVENTORY_CONFIG",
            f"Invalid inventory_config parameters: {msg}.",
        ) from exc

    try:
        loaded = await load_uploaded_dataset(upload=file, settings=settings, sheet_name=sheet_name)
    finally:
        await file.close()

    if isinstance(loaded, SheetSelectionNeeded):
        raise DatasetProcessingError(
            status.HTTP_400_BAD_REQUEST,
            "SHEET_SELECTION_REQUIRED",
            "Multiple usable worksheets exist. Provide sheet_name before running inventory analysis.",
        )

    validated_roles = validate_forecast_role_overrides(loaded, roles)
    return run_inventory_analysis(
        loaded=loaded,
        role_overrides=validated_roles,
        forecast_config=f_cfg,
        inventory_config=i_cfg,
    )
