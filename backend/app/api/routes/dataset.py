"""Stateless dataset ingestion, profiling, and paginated preview API routes."""

from __future__ import annotations

from typing import Union

from fastapi import APIRouter, File, Form, Request, UploadFile, status

from app.config import Settings
from app.exceptions import DatasetProcessingError
from app.schemas.dataset import (
    DatasetPreviewResponse,
    DatasetProfileResponse,
    SheetSelectionRequiredResponse,
)
from app.services.data_profiler import profile_dataset
from app.services.dataset_types import SheetSelectionNeeded
from app.services.file_loader import load_uploaded_dataset
from app.services.preview_service import build_preview

router = APIRouter(prefix="/dataset", tags=["Dataset"])


@router.post(
    "/profile",
    response_model=Union[DatasetProfileResponse, SheetSelectionRequiredResponse],
    status_code=status.HTTP_200_OK,
    summary="Upload and profile a CSV or XLSX dataset",
    description=(
        "Processes the uploaded file strictly in memory. Returns worksheet choices when an "
        "XLSX workbook contains multiple usable sheets and no sheet_name is provided; "
        "otherwise returns the full profile, data-quality report, and first preview page."
    ),
)
async def profile_uploaded_dataset(
    request: Request,
    file: UploadFile = File(..., description="CSV (.csv) or Excel (.xlsx) dataset file."),
    sheet_name: str | None = Form(
        default=None,
        description="Optional worksheet name for Excel (.xlsx) workbooks.",
    ),
) -> DatasetProfileResponse | SheetSelectionRequiredResponse:
    settings: Settings = request.app.state.settings
    try:
        loaded = await load_uploaded_dataset(
            upload=file,
            settings=settings,
            sheet_name=sheet_name,
        )
    finally:
        await file.close()

    if isinstance(loaded, SheetSelectionNeeded):
        return SheetSelectionRequiredResponse(
            status="sheet_selection_required",
            filename=loaded.filename,
            file_size_bytes=loaded.file_size_bytes,
            sheets=loaded.sheets,
            empty_sheets=loaded.empty_sheets,
            message=(
                f"This workbook contains {len(loaded.sheets)} usable worksheets. "
                "Select a worksheet to profile."
            ),
        )

    return profile_dataset(loaded, preview_limit=settings.max_preview_rows)


@router.post(
    "/preview",
    response_model=DatasetPreviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Fetch a paginated preview slice from an uploaded dataset",
    description=(
        "Statelessly re-validates and re-parses the uploaded file in memory and returns "
        "the requested preview page (up to MAX_PREVIEW_ROWS records)."
    ),
)
async def preview_uploaded_dataset(
    request: Request,
    file: UploadFile = File(..., description="Original CSV (.csv) or Excel (.xlsx) file."),
    sheet_name: str | None = Form(
        default=None,
        description="Optional worksheet name for Excel (.xlsx) workbooks.",
    ),
    offset: int = Form(default=0, ge=0, description="Zero-based starting row index."),
    limit: int = Form(default=100, ge=1, description="Maximum rows to return for this page."),
) -> DatasetPreviewResponse:
    settings: Settings = request.app.state.settings

    if limit > settings.max_preview_rows:
        await file.close()
        raise DatasetProcessingError(
            status.HTTP_400_BAD_REQUEST,
            "PREVIEW_LIMIT_EXCEEDED",
            f"Preview page size cannot exceed {settings.max_preview_rows} rows.",
        )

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
            "Multiple usable worksheets exist. Provide sheet_name to preview a specific worksheet.",
        )

    preview = build_preview(loaded, offset=offset, limit=limit)
    return DatasetPreviewResponse(
        status="ok",
        filename=loaded.filename,
        selected_sheet=loaded.selected_sheet,
        preview=preview,
    )
