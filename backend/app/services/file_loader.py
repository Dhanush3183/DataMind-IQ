"""Validated upload reading and dispatcher for CSV and XLSX datasets."""

from __future__ import annotations

from pathlib import Path

from fastapi import UploadFile, status

from app.config import Settings
from app.exceptions import DatasetProcessingError
from app.services.csv_service import load_csv_bytes
from app.services.dataset_types import LoadedDataset, SheetSelectionNeeded
from app.services.excel_service import load_xlsx_bytes

_SUPPORTED_EXTENSIONS = {".csv": "csv", ".xlsx": "xlsx"}
_READ_CHUNK_BYTES = 64 * 1024


def sanitize_filename(raw_filename: str | None) -> str:
    """Strip any directory path segments and fall back cleanly when missing."""
    if not raw_filename:
        return "uploaded_file"
    cleaned = Path(raw_filename.replace("\\", "/")).name.strip()
    return cleaned or "uploaded_file"


def validate_extension(filename: str) -> str:
    """Return canonical file type ('csv' or 'xlsx') or raise HTTP 415."""
    ext = Path(filename).suffix.lower()
    file_type = _SUPPORTED_EXTENSIONS.get(ext)
    if file_type is None:
        raise DatasetProcessingError(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            "UNSUPPORTED_FILE_TYPE",
            (
                f"Unsupported file format '{ext or 'unknown'}'. "
                "Please upload a standard CSV (.csv) or Excel (.xlsx) file."
            ),
        )
    return file_type


async def read_upload_bytes(upload: UploadFile, settings: Settings) -> bytes:
    """Stream-read an uploaded file in chunks and enforce the maximum size limit."""
    max_bytes = settings.max_upload_size_bytes
    buffer = bytearray()

    while True:
        chunk = await upload.read(_READ_CHUNK_BYTES)
        if not chunk:
            break
        buffer.extend(chunk)
        if len(buffer) > max_bytes:
            raise DatasetProcessingError(
                status.HTTP_413_CONTENT_TOO_LARGE,
                "FILE_TOO_LARGE",
                (
                    f"The uploaded file exceeds the maximum allowed size of "
                    f"{settings.max_upload_size_mb} MB."
                ),
            )

    return bytes(buffer)


async def load_uploaded_dataset(
    upload: UploadFile,
    settings: Settings,
    sheet_name: str | None = None,
) -> LoadedDataset | SheetSelectionNeeded:
    """Validate, stream-read, and parse an uploaded CSV or XLSX file entirely in memory."""
    filename = sanitize_filename(upload.filename)
    file_type = validate_extension(filename)

    raw_bytes = await read_upload_bytes(upload, settings)
    if len(raw_bytes) == 0:
        raise DatasetProcessingError(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "EMPTY_FILE",
            f"The uploaded file '{filename}' is empty.",
        )

    if file_type == "csv":
        return load_csv_bytes(raw_bytes, filename, settings)

    return load_xlsx_bytes(raw_bytes, filename, settings, sheet_name=sheet_name)
