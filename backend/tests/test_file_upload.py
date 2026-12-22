"""In-memory file upload validation tests for CSV and XLSX datasets."""

from __future__ import annotations

import io
import zipfile

import openpyxl
import pytest

from app.config import Settings
from app.exceptions import DatasetProcessingError
from app.services.csv_service import load_csv_bytes
from app.services.dataset_types import SheetSelectionNeeded
from app.services.excel_service import load_xlsx_bytes


def _make_xlsx_bytes(sheets: dict[str, list[list[object]]]) -> bytes:
    wb = openpyxl.Workbook()
    default_ws = wb.active
    first = True
    for name, rows in sheets.items():
        if first:
            ws = default_ws
            ws.title = name
            first = False
        else:
            ws = wb.create_sheet(title=name)
        for row in rows:
            ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


def test_csv_utf8_bom_and_semicolon_delimiter() -> None:
    settings = Settings(environment="test")
    raw = "\ufeffOrder_Date;Product;Revenue\n2025-01-01;Widget;120.5\n2025-01-02;Gadget;200\n".encode(
        "utf-8"
    )
    loaded = load_csv_bytes(raw, "sales.csv", settings)
    assert loaded.encoding == "utf-8-sig"
    assert loaded.delimiter == ";"
    assert len(loaded.dataframe) == 2
    assert [h.display_name for h in loaded.headers] == ["Order_Date", "Product", "Revenue"]


def test_csv_empty_and_whitespace_only_rejected() -> None:
    settings = Settings(environment="test")
    with pytest.raises(DatasetProcessingError) as exc_empty:
        load_csv_bytes(b"", "empty.csv", settings)
    assert exc_empty.value.code == "EMPTY_FILE"
    assert exc_empty.value.status_code == 422

    with pytest.raises(DatasetProcessingError) as exc_ws:
        load_csv_bytes(b"   \n\t\n", "blank.csv", settings)
    assert exc_ws.value.code == "EMPTY_FILE"


def test_csv_malformed_row_count_rejected() -> None:
    settings = Settings(environment="test")
    raw = b"A,B,C\n1,2,3\n4,5\n"
    with pytest.raises(DatasetProcessingError) as exc:
        load_csv_bytes(raw, "bad.csv", settings)
    assert exc.value.code == "MALFORMED_CSV"
    assert exc.value.status_code == 422


def test_csv_duplicate_and_empty_headers_preserved() -> None:
    settings = Settings(environment="test")
    raw = b"Revenue,,Revenue\n10,x,20\n30,y,40\n"
    loaded = load_csv_bytes(raw, "headers.csv", settings)
    assert [h.display_name for h in loaded.headers] == [
        "Revenue",
        "Unnamed_2",
        "Revenue (2)",
    ]
    assert loaded.headers[1].is_empty_header is True
    assert loaded.headers[2].is_duplicate_header is True


def test_csv_row_and_column_limits_enforced() -> None:
    settings = Settings(environment="test", max_dataset_rows=3, max_dataset_columns=3)

    with pytest.raises(DatasetProcessingError) as exc_rows:
        load_csv_bytes(b"A,B\n1,2\n3,4\n5,6\n7,8\n", "many_rows.csv", settings)
    assert exc_rows.value.code == "ROW_LIMIT_EXCEEDED"
    assert exc_rows.value.status_code == 422

    with pytest.raises(DatasetProcessingError) as exc_cols:
        load_csv_bytes(b"A,B,C,D\n1,2,3,4\n", "many_cols.csv", settings)
    assert exc_cols.value.code == "COLUMN_LIMIT_EXCEEDED"
    assert exc_cols.value.status_code == 422


def test_csv_rejects_binary_content() -> None:
    settings = Settings(environment="test")
    with pytest.raises(DatasetProcessingError) as exc:
        load_csv_bytes(b"%PDF-1.7\x00binary", "fake.csv", settings)
    assert exc.value.status_code == 415
    assert exc.value.code == "UNSUPPORTED_FILE_TYPE"


def test_csv_cp1252_encoding_supported() -> None:
    settings = Settings(environment="test")
    raw = "City,Note\nMünchen,Café\n".encode("cp1252")
    loaded = load_csv_bytes(raw, "euro.csv", settings)
    assert loaded.encoding == "cp1252"
    assert loaded.dataframe.iloc[0, 1] == "Café"


def test_xlsx_single_sheet_auto_selected() -> None:
    settings = Settings(environment="test")
    raw = _make_xlsx_bytes(
        {
            "Sales": [["Product", "Revenue"], ["Widget", 100], ["Gadget", 250]],
            "UnusedEmpty": [],
        }
    )
    loaded = load_xlsx_bytes(raw, "single.xlsx", settings)
    assert not isinstance(loaded, SheetSelectionNeeded)
    assert loaded.selected_sheet == "Sales"
    assert loaded.formulas_not_recalculated is True
    assert len(loaded.dataframe) == 2


def test_xlsx_multiple_usable_sheets_require_selection() -> None:
    settings = Settings(environment="test")
    raw = _make_xlsx_bytes(
        {
            "Sales": [["Product", "Revenue"], ["A", 10]],
            "Inventory": [["SKU", "Qty"], ["S1", 5]],
            "Blank": [],
        }
    )
    result = load_xlsx_bytes(raw, "multi.xlsx", settings)
    assert isinstance(result, SheetSelectionNeeded)
    assert result.sheets == ["Sales", "Inventory"]
    assert result.empty_sheets == ["Blank"]

    loaded = load_xlsx_bytes(raw, "multi.xlsx", settings, sheet_name="Inventory")
    assert not isinstance(loaded, SheetSelectionNeeded)
    assert loaded.selected_sheet == "Inventory"
    assert [h.display_name for h in loaded.headers] == ["SKU", "Qty"]


def test_xlsx_invalid_sheet_and_empty_sheet_rejected() -> None:
    settings = Settings(environment="test")
    raw = _make_xlsx_bytes({"Sales": [["A"], [1]], "Empty": []})

    with pytest.raises(DatasetProcessingError) as exc_invalid:
        load_xlsx_bytes(raw, "wb.xlsx", settings, sheet_name="Missing")
    assert exc_invalid.value.code == "INVALID_SHEET_NAME"

    with pytest.raises(DatasetProcessingError) as exc_empty:
        load_xlsx_bytes(raw, "wb.xlsx", settings, sheet_name="Empty")
    assert exc_empty.value.code == "EMPTY_WORKSHEET"


def test_xlsx_corrupted_and_macro_content_rejected() -> None:
    settings = Settings(environment="test")

    with pytest.raises(DatasetProcessingError) as exc_bad:
        load_xlsx_bytes(b"not a zip at all", "corrupt.xlsx", settings)
    assert exc_bad.value.status_code == 415

    # Valid ZIP containing macro artifact disguised as .xlsx
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("[Content_Types].xml", "<Types></Types>")
        zf.writestr("xl/workbook.xml", "<workbook></workbook>")
        zf.writestr("xl/vbaProject.bin", b"fake macro")
    with pytest.raises(DatasetProcessingError) as exc_macro:
        load_xlsx_bytes(buf.getvalue(), "macro.xlsx", settings)
    assert exc_macro.value.status_code == 415

    # Valid ZIP missing workbook metadata
    bad_zip = io.BytesIO()
    with zipfile.ZipFile(bad_zip, "w") as zf:
        zf.writestr("hello.txt", "hi")
    with pytest.raises(DatasetProcessingError) as exc_missing:
        load_xlsx_bytes(bad_zip.getvalue(), "broken.xlsx", settings)
    assert exc_missing.value.code == "INVALID_EXCEL_FILE"


def test_xlsx_respects_row_and_column_limits() -> None:
    settings = Settings(environment="test", max_dataset_rows=2, max_dataset_columns=2)

    raw_rows = _make_xlsx_bytes({"S": [["A", "B"], [1, 2], [3, 4], [5, 6]]})
    with pytest.raises(DatasetProcessingError) as exc_r:
        load_xlsx_bytes(raw_rows, "r.xlsx", settings)
    assert exc_r.value.code == "ROW_LIMIT_EXCEEDED"

    raw_cols = _make_xlsx_bytes({"S": [["A", "B", "C"], [1, 2, 3]]})
    with pytest.raises(DatasetProcessingError) as exc_c:
        load_xlsx_bytes(raw_cols, "c.xlsx", settings)
    assert exc_c.value.code == "COLUMN_LIMIT_EXCEEDED"
