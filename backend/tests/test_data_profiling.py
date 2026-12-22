"""Hand-calculated profiling and JSON-safety tests."""

from __future__ import annotations

import datetime as dt
import io
import json
import math

import openpyxl
import pytest

from app.config import Settings
from app.services.csv_service import load_csv_bytes
from app.services.data_profiler import profile_dataset
from app.services.excel_service import load_xlsx_bytes
from app.utils.serialization import to_json_scalar


def test_profile_hand_calculated_csv_metrics() -> None:
    settings = Settings(environment="test")
    # 5 rows x 5 cols = 25 cells
    # Missing cells:
    #   row 2: Revenue="" (1)
    #   row 4: Region="   " (1)
    #   total missing = 2, non-missing = 23, completeness = 23/25*100 = 92.0%
    # Exact duplicate rows: row 5 == row 1 -> 1 duplicate (20.0%)
    # Revenue non-missing values: [100, 200, 300, 100]
    #   min=100, max=300, mean=175.0, median=150.0, sample std = sqrt(27500/3) ≈ 95.7427
    csv_bytes = (
        "Order_Date,Customer_ID,Product,Region,Revenue\n"
        "2025-01-01,1001,Widget,North,100\n"
        "2025-01-05,1002,Gadget,South,\n"
        "2025-01-10,1003,Widget,East,200\n"
        "2025-01-15,1004,Widget,   ,300\n"
        "2025-01-01,1001,Widget,North,100\n"
    ).encode("utf-8")

    loaded = load_csv_bytes(csv_bytes, "hand_calc.csv", settings)
    profile = profile_dataset(loaded, preview_limit=100)

    assert profile.dataset.row_count == 5
    assert profile.dataset.column_count == 5
    assert profile.overview.total_cells == 25
    assert profile.overview.missing_cells == 2
    assert profile.overview.non_missing_cells == 23
    assert profile.overview.completeness_percentage == 92.0
    assert profile.overview.duplicate_row_count == 1
    assert profile.overview.duplicate_row_percentage == 20.0

    by_name = {c.name: c for c in profile.columns}

    date_col = by_name["Order_Date"]
    assert date_col.inferred_type == "datetime"
    assert date_col.suggested_role == "date"
    assert date_col.date_statistics is not None
    assert date_col.date_statistics.earliest_date.startswith("2025-01-01")
    assert date_col.date_statistics.latest_date.startswith("2025-01-15")
    assert date_col.date_statistics.format_ambiguous is False

    id_col = by_name["Customer_ID"]
    assert id_col.inferred_type == "identifier"
    assert id_col.suggested_role == "identifier"
    assert id_col.numeric_statistics is None  # Identifiers must not show meaningless averages.

    product_col = by_name["Product"]
    assert product_col.inferred_type == "categorical"
    assert product_col.suggested_role == "dimension"
    assert product_col.unique_count == 2
    assert product_col.top_values[0].value == "Widget"
    assert product_col.top_values[0].count == 4

    rev_col = by_name["Revenue"]
    assert rev_col.inferred_type == "numeric"
    assert rev_col.suggested_role == "measure"
    assert rev_col.missing_count == 1
    assert rev_col.empty_string_count == 1
    assert rev_col.numeric_statistics is not None
    assert rev_col.numeric_statistics.minimum == 100.0
    assert rev_col.numeric_statistics.maximum == 300.0
    assert rev_col.numeric_statistics.mean == 175.0
    assert rev_col.numeric_statistics.median == 150.0
    assert rev_col.numeric_statistics.standard_deviation == pytest.approx(95.7427, rel=1e-4)

    # Confirm strict JSON serialization (no NaN/Inf/raw Timestamps).
    serialized = json.dumps(profile.model_dump(), allow_nan=False)
    assert "NaN" not in serialized


def test_profile_header_only_csv_has_safe_null_metrics() -> None:
    settings = Settings(environment="test")
    loaded = load_csv_bytes(b"A,B,C\n", "header_only.csv", settings)
    profile = profile_dataset(loaded)

    assert profile.dataset.row_count == 0
    assert profile.overview.total_cells == 0
    assert profile.overview.completeness_percentage is None
    assert profile.overview.duplicate_row_percentage is None
    assert all(c.inferred_type == "empty" for c in profile.columns)
    assert all(c.status == "not_applicable" for c in profile.columns)


def test_profile_xlsx_native_types_and_serialization() -> None:
    settings = Settings(environment="test")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Data"
    ws.append(["Date", "Active", "Amount", "Note"])
    ws.append([dt.date(2025, 2, 1), True, 15.5, "First"])
    ws.append([dt.date(2025, 2, 2), False, None, "Second"])
    ws.append([dt.date(2025, 2, 3), True, 24.5, "Third"])
    buf = io.BytesIO()
    wb.save(buf)
    wb.close()

    loaded = load_xlsx_bytes(buf.getvalue(), "native.xlsx", settings)
    profile = profile_dataset(loaded)
    by_name = {c.name: c for c in profile.columns}

    assert by_name["Date"].inferred_type == "datetime"
    assert by_name["Active"].inferred_type == "boolean"
    assert by_name["Amount"].inferred_type == "numeric"
    assert by_name["Amount"].numeric_statistics is not None
    assert by_name["Amount"].numeric_statistics.mean == 20.0
    assert by_name["Amount"].numeric_statistics.stored_as_string is False

    # JSON round-trip must succeed cleanly.
    json.dumps(profile.model_dump(), allow_nan=False)


def test_to_json_scalar_handles_nan_inf_and_dates() -> None:
    assert to_json_scalar(float("nan")) is None
    assert to_json_scalar(float("inf")) is None
    assert to_json_scalar(float("-inf")) is None
    assert to_json_scalar(True) is True
    assert to_json_scalar(dt.date(2025, 3, 1)) == "2025-03-01"
    assert to_json_scalar(math.pi) == math.pi
