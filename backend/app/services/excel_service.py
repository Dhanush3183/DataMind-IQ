"""In-memory XLSX validation, archive security checks, and worksheet parsing."""

from __future__ import annotations

import io
import zipfile
from typing import Any

import openpyxl
import pandas as pd
from fastapi import status
from openpyxl.utils.exceptions import InvalidFileException

from app.config import Settings
from app.exceptions import DatasetProcessingError
from app.services.dataset_types import (
    LoadedDataset,
    SheetSelectionNeeded,
    normalize_headers,
)

_ZIP_MAGIC = b"PK\x03\x04"
_REQUIRED_OOXML_ENTRIES = {"[Content_Types].xml", "xl/workbook.xml"}


def _validate_xlsx_archive(raw_bytes: bytes, settings: Settings) -> None:
    """Validate XLSX ZIP structure, macro absence, and zip-bomb bounds."""
    if not raw_bytes.startswith(_ZIP_MAGIC):
        raise DatasetProcessingError(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            "UNSUPPORTED_FILE_TYPE",
            "The uploaded file does not appear to be a valid XLSX workbook. Please upload a .xlsx or .csv file.",
        )

    try:
        with zipfile.ZipFile(io.BytesIO(raw_bytes), mode="r") as archive:
            infos = archive.infolist()
            if not infos:
                raise DatasetProcessingError(
                    status.HTTP_422_UNPROCESSABLE_CONTENT,
                    "INVALID_EXCEL_FILE",
                    "The uploaded XLSX archive is empty or corrupted.",
                )

            if len(infos) > settings.max_xlsx_zip_entries:
                raise DatasetProcessingError(
                    status.HTTP_422_UNPROCESSABLE_CONTENT,
                    "INVALID_EXCEL_FILE",
                    "The uploaded XLSX archive contains an unusually large number of internal files and was rejected for safety.",
                )

            names: set[str] = set()
            total_uncompressed = 0

            for info in infos:
                member_name = info.filename
                names.add(member_name)

                # Reject path traversal entries.
                normalized_parts = member_name.replace("\\", "/").split("/")
                if member_name.startswith(("/", "\\")) or ".." in normalized_parts:
                    raise DatasetProcessingError(
                        status.HTTP_422_UNPROCESSABLE_CONTENT,
                        "INVALID_EXCEL_FILE",
                        "The uploaded XLSX archive contains unsafe internal paths.",
                    )

                # Reject macro-enabled workbooks disguised with .xlsx extension.
                lower_name = member_name.lower()
                if lower_name.endswith("vbaproject.bin") or lower_name.endswith("vbadata.xml"):
                    raise DatasetProcessingError(
                        status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                        "UNSUPPORTED_FILE_TYPE",
                        "Macro-enabled Excel workbooks are not supported. Save the file as a standard .xlsx workbook without macros.",
                    )

                total_uncompressed += info.file_size
                if total_uncompressed > settings.max_xlsx_uncompressed_bytes:
                    raise DatasetProcessingError(
                        status.HTTP_413_CONTENT_TOO_LARGE,
                        "ARCHIVE_TOO_LARGE",
                        (
                            f"The uncompressed Excel workbook exceeds the safety limit of "
                            f"{settings.max_xlsx_uncompressed_mb} MB."
                        ),
                    )

                if info.file_size > 1024 * 1024 and info.compress_size > 0:
                    ratio = info.file_size / info.compress_size
                    if ratio > settings.max_xlsx_compression_ratio:
                        raise DatasetProcessingError(
                            status.HTTP_422_UNPROCESSABLE_CONTENT,
                            "INVALID_EXCEL_FILE",
                            "The uploaded XLSX file has an abnormal compression ratio and was rejected for safety.",
                        )

            missing_entries = _REQUIRED_OOXML_ENTRIES - names
            if missing_entries:
                raise DatasetProcessingError(
                    status.HTTP_422_UNPROCESSABLE_CONTENT,
                    "INVALID_EXCEL_FILE",
                    "The uploaded file is missing required XLSX workbook metadata and may be corrupted.",
                )

            # Double-check [Content_Types].xml for macro-enabled workbook declarations.
            try:
                content_types = archive.read("[Content_Types].xml").decode(
                    "utf-8", errors="ignore"
                )
            except (KeyError, RuntimeError, zipfile.BadZipFile) as exc:
                raise DatasetProcessingError(
                    status.HTTP_422_UNPROCESSABLE_CONTENT,
                    "INVALID_EXCEL_FILE",
                    "Could not read XLSX workbook metadata.",
                ) from exc

            if "macroenabled" in content_types.lower():
                raise DatasetProcessingError(
                    status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                    "UNSUPPORTED_FILE_TYPE",
                    "Macro-enabled Excel workbooks are not supported. Please upload a standard .xlsx file.",
                )
    except DatasetProcessingError:
        raise
    except (zipfile.BadZipFile, zipfile.LargeZipFile, OSError) as exc:
        raise DatasetProcessingError(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "INVALID_EXCEL_FILE",
            "The uploaded XLSX file appears to be corrupted or unreadable.",
        ) from exc


def _cell_has_value(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str) and value.strip() == "":
        return False
    return True


def _sheet_has_usable_data(ws: Any) -> bool:
    for row in ws.iter_rows(values_only=True):
        if any(_cell_has_value(cell) for cell in row):
            return True
    return False


def _read_worksheet_to_dataframe(
    ws: Any,
    settings: Settings,
) -> tuple[pd.DataFrame, list[str], int]:
    """Read a worksheet strictly within row/column limits while trimming phantom margins.

    Returns ``(dataframe, raw_header_strings, leading_blank_rows_skipped)``.
    """
    raw_rows: list[tuple[Any, ...]] = []
    leading_blank_rows = 0
    header_found = False
    pending_trailing_blank: list[tuple[Any, ...]] = []
    max_used_col = -1

    for row in ws.iter_rows(values_only=True):
        # Determine rightmost cell with non-empty content in this row.
        last_non_empty = -1
        for idx, cell in enumerate(row):
            if _cell_has_value(cell):
                last_non_empty = idx

        if not header_found:
            if last_non_empty == -1:
                leading_blank_rows += 1
                continue
            header_found = True
            max_used_col = max(max_used_col, last_non_empty)
            if max_used_col + 1 > settings.max_dataset_columns:
                raise DatasetProcessingError(
                    status.HTTP_422_UNPROCESSABLE_CONTENT,
                    "COLUMN_LIMIT_EXCEEDED",
                    (
                        f"This worksheet uses at least {max_used_col + 1} columns, which exceeds "
                        f"the maximum limit of {settings.max_dataset_columns} columns."
                    ),
                )
            raw_rows.append(row)
            continue

        if last_non_empty == -1:
            pending_trailing_blank.append(row)
            continue

        if pending_trailing_blank:
            raw_rows.extend(pending_trailing_blank)
            pending_trailing_blank.clear()
            if len(raw_rows) - 1 > settings.max_dataset_rows:
                raise DatasetProcessingError(
                    status.HTTP_422_UNPROCESSABLE_CONTENT,
                    "ROW_LIMIT_EXCEEDED",
                    (
                        f"This worksheet exceeds the maximum limit of "
                        f"{settings.max_dataset_rows:,} rows."
                    ),
                )

        max_used_col = max(max_used_col, last_non_empty)
        if max_used_col + 1 > settings.max_dataset_columns:
            raise DatasetProcessingError(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                "COLUMN_LIMIT_EXCEEDED",
                (
                    f"This worksheet uses at least {max_used_col + 1} columns, which exceeds "
                    f"the maximum limit of {settings.max_dataset_columns} columns."
                ),
            )

        raw_rows.append(row)
        if len(raw_rows) - 1 > settings.max_dataset_rows:
            raise DatasetProcessingError(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                "ROW_LIMIT_EXCEEDED",
                (
                    f"This worksheet exceeds the maximum limit of "
                    f"{settings.max_dataset_rows:,} rows."
                ),
            )

    if not header_found or max_used_col < 0:
        raise DatasetProcessingError(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "EMPTY_WORKSHEET",
            "The selected worksheet contains no usable data.",
        )

    width = max_used_col + 1

    header_tuple = raw_rows[0]
    raw_headers = [
        "" if (idx >= len(header_tuple) or header_tuple[idx] is None) else str(header_tuple[idx])
        for idx in range(width)
    ]

    data_rows: list[list[Any]] = []
    for row in raw_rows[1:]:
        normalized_row = [row[idx] if idx < len(row) else None for idx in range(width)]
        data_rows.append(normalized_row)

    headers, _ = normalize_headers(raw_headers)
    display_names = [h.display_name for h in headers]
    df = pd.DataFrame(data_rows, columns=display_names, dtype=object)

    return df, raw_headers, leading_blank_rows


def load_xlsx_bytes(
    raw_bytes: bytes,
    filename: str,
    settings: Settings,
    sheet_name: str | None = None,
) -> LoadedDataset | SheetSelectionNeeded:
    """Validate an XLSX workbook and either request sheet selection or load the sheet."""
    if not raw_bytes:
        raise DatasetProcessingError(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "EMPTY_FILE",
            "The uploaded Excel file is empty.",
        )

    _validate_xlsx_archive(raw_bytes, settings)

    try:
        workbook = openpyxl.load_workbook(
            io.BytesIO(raw_bytes),
            read_only=True,
            data_only=True,
        )
    except (InvalidFileException, zipfile.BadZipFile, KeyError, ValueError, OSError) as exc:
        raise DatasetProcessingError(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "INVALID_EXCEL_FILE",
            "Could not open the uploaded Excel workbook. Confirm it is a valid, unencrypted .xlsx file.",
        ) from exc

    try:
        all_sheets = list(workbook.sheetnames)
        if not all_sheets:
            raise DatasetProcessingError(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                "EMPTY_WORKBOOK",
                "The uploaded Excel workbook does not contain any worksheets.",
            )

        selected = sheet_name.strip() if sheet_name and sheet_name.strip() else None

        if selected is not None:
            if selected not in all_sheets:
                raise DatasetProcessingError(
                    status.HTTP_422_UNPROCESSABLE_CONTENT,
                    "INVALID_SHEET_NAME",
                    (
                        f"Worksheet '{selected}' was not found in '{filename}'. "
                        f"Available worksheets: {', '.join(all_sheets)}."
                    ),
                )
            chosen_sheet = selected
        else:
            usable_sheets: list[str] = []
            empty_sheets: list[str] = []
            for name in all_sheets:
                if _sheet_has_usable_data(workbook[name]):
                    usable_sheets.append(name)
                else:
                    empty_sheets.append(name)

            if len(usable_sheets) == 0:
                raise DatasetProcessingError(
                    status.HTTP_422_UNPROCESSABLE_CONTENT,
                    "EMPTY_WORKBOOK",
                    "None of the worksheets in this Excel workbook contain usable data.",
                )

            if len(usable_sheets) > 1:
                return SheetSelectionNeeded(
                    filename=filename,
                    file_size_bytes=len(raw_bytes),
                    sheets=usable_sheets,
                    empty_sheets=empty_sheets,
                )

            chosen_sheet = usable_sheets[0]

        worksheet = workbook[chosen_sheet]
        df, raw_headers, leading_blank_rows = _read_worksheet_to_dataframe(
            worksheet, settings
        )
        headers, duplicate_names = normalize_headers(raw_headers)

        notes = [
            "Excel formulas are not recalculated by DataMind IQ; cached workbook cell values are used.",
        ]
        if leading_blank_rows > 0:
            notes.append(
                f"Skipped {leading_blank_rows} leading blank row(s) before detecting the header row."
            )
        if duplicate_names:
            notes.append(
                "Duplicate column headers were preserved with numbered labels so no columns were overwritten."
            )
        if any(h.is_empty_header for h in headers):
            notes.append(
                "Empty column headers were assigned placeholder names (e.g. Unnamed_1) for inspection."
            )

        return LoadedDataset(
            filename=filename,
            file_type="xlsx",
            file_size_bytes=len(raw_bytes),
            dataframe=df,
            headers=headers,
            selected_sheet=chosen_sheet,
            available_sheets=all_sheets,
            encoding=None,
            delimiter=None,
            formulas_not_recalculated=True,
            notes=notes,
        )
    finally:
        workbook.close()
