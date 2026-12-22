"""Dataset preview pagination helper (strictly stateless)."""

from __future__ import annotations

from app.schemas.dataset import DatasetPreview, PreviewRow
from app.services.dataset_types import LoadedDataset
from app.utils.serialization import to_json_scalar


def build_preview(
    dataset: LoadedDataset,
    offset: int = 0,
    limit: int = 100,
) -> DatasetPreview:
    """Slice a JSON-safe preview page from an in-memory LoadedDataset."""
    df = dataset.dataframe
    total_rows = int(len(df))
    columns = [h.display_name for h in dataset.headers]

    safe_offset = max(0, offset)
    safe_limit = max(1, limit)

    end = min(safe_offset + safe_limit, total_rows)
    sliced = df.iloc[safe_offset:end] if safe_offset < total_rows else df.iloc[0:0]

    rows: list[PreviewRow] = []
    for idx, values in enumerate(sliced.itertuples(index=False, name=None)):
        rows.append(
            PreviewRow(
                row_number=safe_offset + idx + 1,
                values=[to_json_scalar(cell) for cell in values],
            )
        )

    return DatasetPreview(
        columns=columns,
        rows=rows,
        offset=safe_offset,
        limit=safe_limit,
        total_rows=total_rows,
        has_more=end < total_rows,
    )
