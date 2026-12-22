"""Internal dataclasses representing parsed, unmodified in-memory datasets."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

import pandas as pd


@dataclass(frozen=True)
class ColumnHeaderMeta:
    """Metadata preserved from raw file headers before unique display naming."""

    index: int
    display_name: str
    original_name: str
    is_empty_header: bool = False
    is_duplicate_header: bool = False


@dataclass
class LoadedDataset:
    """In-memory representation of a validated CSV or XLSX dataset."""

    filename: str
    file_type: Literal["csv", "xlsx"]
    file_size_bytes: int
    dataframe: pd.DataFrame
    headers: list[ColumnHeaderMeta]
    selected_sheet: str | None = None
    available_sheets: list[str] = field(default_factory=list)
    encoding: str | None = None
    delimiter: str | None = None
    formulas_not_recalculated: bool = False
    notes: list[str] = field(default_factory=list)


@dataclass
class SheetSelectionNeeded:
    """Signal indicating an XLSX workbook requires explicit worksheet selection."""

    filename: str
    file_size_bytes: int
    sheets: list[str]
    empty_sheets: list[str]


def normalize_headers(raw_headers: list[str]) -> tuple[list[ColumnHeaderMeta], list[str]]:
    """Preserve raw headers while assigning unique display names without data loss.

    Returns ``(header_metadata_list, unique_duplicate_original_names)``.
    """
    seen_counts: dict[str, int] = {}
    duplicate_originals: list[str] = []
    used_display_names: set[str] = set()
    metadata: list[ColumnHeaderMeta] = []

    for idx, raw in enumerate(raw_headers):
        original = str(raw) if raw is not None else ""
        stripped = original.strip()
        is_empty = stripped == ""

        if is_empty:
            base = f"Unnamed_{idx + 1}"
            is_duplicate = False
        else:
            base = stripped
            count = seen_counts.get(base, 0) + 1
            seen_counts[base] = count
            is_duplicate = count > 1
            if is_duplicate and base not in duplicate_originals:
                duplicate_originals.append(base)

        display = base
        if display in used_display_names:
            suffix = 2
            while f"{base} ({suffix})" in used_display_names:
                suffix += 1
            display = f"{base} ({suffix})"

        used_display_names.add(display)
        metadata.append(
            ColumnHeaderMeta(
                index=idx,
                display_name=display,
                original_name=original,
                is_empty_header=is_empty,
                is_duplicate_header=is_duplicate,
            )
        )

    return metadata, duplicate_originals
