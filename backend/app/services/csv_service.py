"""In-memory CSV parsing with encoding/delimiter detection and strict validation."""

from __future__ import annotations

import csv
import io

import pandas as pd
from fastapi import status

from app.config import Settings
from app.exceptions import DatasetProcessingError
from app.services.dataset_types import LoadedDataset, normalize_headers

_CANDIDATE_DELIMITERS = (",", ";", "\t")
_BINARY_SIGNATURES = (
    b"PK\x03\x04",
    b"PK\x05\x06",
    b"PK\x07\x08",
    b"\xd0\xcf\x11\xe0",  # OLE2 (.xls/.doc)
    b"%PDF-",
    b"\x89PNG\r\n\x1a\n",
    b"\xff\xd8\xff",  # JPEG
    b"GIF87a",
    b"GIF89a",
    b"MZ",  # PE executable
)


def _decode_csv_bytes(raw_bytes: bytes) -> tuple[str, str]:
    """Decode CSV bytes safely using UTF-8 BOM, UTF-8, Windows-1252, or Latin-1."""
    head = raw_bytes[:16]
    for sig in _BINARY_SIGNATURES:
        if head.startswith(sig):
            raise DatasetProcessingError(
                status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                "UNSUPPORTED_FILE_TYPE",
                "The uploaded file content does not match a valid CSV text file. Please upload a CSV or XLSX file.",
            )

    if b"\x00" in raw_bytes[:8192]:
        raise DatasetProcessingError(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            "UNSUPPORTED_FILE_TYPE",
            "The uploaded file appears to contain binary content rather than valid CSV text.",
        )

    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        try:
            return raw_bytes.decode("utf-8-sig"), "utf-8-sig"
        except UnicodeDecodeError as exc:
            raise DatasetProcessingError(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                "INVALID_ENCODING",
                "Could not decode the UTF-8 BOM CSV file. Please re-save it using UTF-8 encoding.",
            ) from exc

    for encoding in ("utf-8", "cp1252", "latin-1"):
        try:
            return raw_bytes.decode(encoding), encoding
        except UnicodeDecodeError:
            continue

    raise DatasetProcessingError(
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "INVALID_ENCODING",
        "Could not decode the CSV file text encoding. Please save the file as UTF-8 CSV.",
    )


def _detect_delimiter(sample_text: str) -> str:
    """Detect CSV delimiter among comma, semicolon, and tab safely."""
    snippet = sample_text[:65536]
    try:
        dialect = csv.Sniffer().sniff(snippet, delimiters="".join(_CANDIDATE_DELIMITERS))
        if dialect.delimiter in _CANDIDATE_DELIMITERS:
            return dialect.delimiter
    except csv.Error:
        pass

    # Fallback: pick candidate with highest consistent per-line delimiter count.
    lines = [line for line in snippet.splitlines() if line.strip()][:25]
    if not lines:
        return ","

    best_delimiter = ","
    best_score = -1
    for delim in _CANDIDATE_DELIMITERS:
        counts = [line.count(delim) for line in lines]
        non_zero = sum(1 for c in counts if c > 0)
        if non_zero == 0:
            continue
        first = counts[0]
        consistency = sum(1 for c in counts if c == first)
        score = consistency * 100 + sum(counts)
        if score > best_score:
            best_score = score
            best_delimiter = delim

    return best_delimiter


def _delimiter_label(delimiter: str) -> str:
    return {
        ",": "comma (,)",
        ";": "semicolon (;)",
        "\t": "tab (\\t)",
    }.get(delimiter, repr(delimiter))


def load_csv_bytes(
    raw_bytes: bytes,
    filename: str,
    settings: Settings,
) -> LoadedDataset:
    """Validate and parse CSV bytes into an unmodified string-preserving DataFrame."""
    if not raw_bytes:
        raise DatasetProcessingError(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "EMPTY_FILE",
            "The uploaded CSV file is empty.",
        )

    text, encoding = _decode_csv_bytes(raw_bytes)
    if not text.strip():
        raise DatasetProcessingError(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "EMPTY_FILE",
            "The uploaded CSV file contains no readable data.",
        )

    delimiter = _detect_delimiter(text)

    # Parse strictly so malformed rows, quotes, and limits are never silently ignored.
    csv.field_size_limit(min(max(len(raw_bytes), 131072), 16 * 1024 * 1024))
    stream = io.StringIO(text, newline="")

    try:
        reader = csv.reader(stream, delimiter=delimiter, strict=True)
        raw_header: list[str] | None = None
        for row in reader:
            if row:
                raw_header = row
                break

        if raw_header is None:
            raise DatasetProcessingError(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                "EMPTY_FILE",
                "The uploaded CSV file contains no header row.",
            )

        column_count = len(raw_header)
        if column_count > settings.max_dataset_columns:
            raise DatasetProcessingError(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                "COLUMN_LIMIT_EXCEEDED",
                (
                    f"This dataset has {column_count} columns, which exceeds the maximum limit "
                    f"of {settings.max_dataset_columns} columns."
                ),
            )

        # Single-column CSV with no usable header text is allowed and flagged as empty header.
        data_rows: list[list[str]] = []
        pending_blank_lines: list[list[str]] = []

        for file_row_index, row in enumerate(reader, start=2):
            if len(row) == 0:
                pending_blank_lines.append([""] * column_count)
                continue

            if pending_blank_lines:
                data_rows.extend(pending_blank_lines)
                pending_blank_lines.clear()
                if len(data_rows) > settings.max_dataset_rows:
                    raise DatasetProcessingError(
                        status.HTTP_422_UNPROCESSABLE_CONTENT,
                        "ROW_LIMIT_EXCEEDED",
                        (
                            f"This dataset exceeds the maximum limit of "
                            f"{settings.max_dataset_rows:,} rows."
                        ),
                    )

            if len(row) != column_count:
                raise DatasetProcessingError(
                    status.HTTP_422_UNPROCESSABLE_CONTENT,
                    "MALFORMED_CSV",
                    (
                        f"Malformed CSV detected at line {file_row_index}: expected "
                        f"{column_count} columns matching the header, found {len(row)}. "
                        "Check quotes, delimiters, or broken line breaks."
                    ),
                )

            data_rows.append(row)
            if len(data_rows) > settings.max_dataset_rows:
                raise DatasetProcessingError(
                    status.HTTP_422_UNPROCESSABLE_CONTENT,
                    "ROW_LIMIT_EXCEEDED",
                    (
                        f"This dataset exceeds the maximum limit of "
                        f"{settings.max_dataset_rows:,} rows."
                    ),
                )
    except csv.Error as exc:
        raise DatasetProcessingError(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "MALFORMED_CSV",
            f"Could not parse the CSV structure cleanly ({exc}). Check quoting and formatting.",
        ) from exc

    headers, duplicate_names = normalize_headers(raw_header)
    display_names = [h.display_name for h in headers]

    df = pd.DataFrame(data_rows, columns=display_names, dtype=object)

    notes = [
        f"Detected encoding: {encoding} · delimiter: {_delimiter_label(delimiter)}.",
    ]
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
        file_type="csv",
        file_size_bytes=len(raw_bytes),
        dataframe=df,
        headers=headers,
        selected_sheet=None,
        available_sheets=[],
        encoding=encoding,
        delimiter=delimiter,
        formulas_not_recalculated=False,
        notes=notes,
    )
