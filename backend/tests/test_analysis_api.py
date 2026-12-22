"""FastAPI integration tests for POST /api/v1/analysis/run and stateless isolation."""

from __future__ import annotations

import io
import json

import openpyxl
from fastapi.testclient import TestClient


def _build_xlsx() -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Sales"
    ws.append(["Order_Date", "Order_ID", "Product", "Region", "Quantity", "Revenue"])
    ws.append(["2025-01-01", "O1", "Alpha", "North", 2, 100])
    ws.append(["2025-01-15", "O2", "Beta", "South", 3, 250])
    ws.append(["2025-02-01", "O3", "Alpha", "North", 4, 300])
    ws.append(["2025-02-15", "O4", "Gamma", "East", 1, 80])

    ws2 = wb.create_sheet("Other")
    ws2.append(["Metric"])
    ws2.append([10])

    buf = io.BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


def test_analysis_run_csv_and_xlsx_sheet_and_isolation(client: TestClient) -> None:
    xlsx_bytes = _build_xlsx()

    # Missing sheet selection rejected with 400.
    res_need_sheet = client.post(
        "/api/v1/analysis/run",
        files={
            "file": (
                "sales.xlsx",
                xlsx_bytes,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert res_need_sheet.status_code == 400
    assert res_need_sheet.json()["error"]["code"] == "SHEET_SELECTION_REQUIRED"

    # Valid XLSX analysis with sheet_name and config.
    res_xlsx = client.post(
        "/api/v1/analysis/run",
        files={
            "file": (
                "sales.xlsx",
                xlsx_bytes,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
        data={
            "sheet_name": "Sales",
            "column_role_mappings": json.dumps({"Region": "dimension"}),
            "analysis_config": json.dumps(
                {
                    "primary_metric": "Revenue",
                    "group_by": "Product",
                    "time_granularity": "monthly",
                    "correlation_method": "pearson",
                    "anomaly_method": "iqr",
                }
            ),
        },
    )
    assert res_xlsx.status_code == 200
    body = res_xlsx.json()
    assert body["status"] == "success"
    assert body["dataset"]["sheet_name"] == "Sales"
    assert body["dataset"]["row_count"] == 4
    assert body["analysis_metadata"]["dataset_mode"] == "sales_transactional"
    assert body["trends"]["enabled"] is True
    assert body["categories"]["enabled"] is True
    assert body["correlations"]["enabled"] is True

    # Independent CSV request must NOT inherit anything from the previous XLSX request.
    res_csv = client.post(
        "/api/v1/analysis/run",
        files={"file": ("independent.csv", b"Dept,Score\nHR,80\nIT,90\nHR,70\nIT,95\n", "text/csv")},
    )
    assert res_csv.status_code == 200
    csv_body = res_csv.json()
    assert csv_body["dataset"]["filename"] == "independent.csv"
    assert csv_body["dataset"]["sheet_name"] is None
    assert csv_body["analysis_metadata"]["dataset_mode"] == "general_business"
    assert csv_body["business_analysis"]["primary_metric"] == "Score"


def test_analysis_run_invalid_json_config_returns_400(client: TestClient) -> None:
    res = client.post(
        "/api/v1/analysis/run",
        files={"file": ("ok.csv", b"A,B\n1,2\n", "text/csv")},
        data={"analysis_config": "{not json"},
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "INVALID_ANALYSIS_CONFIG"


def test_phase1_and_phase2_endpoints_remain_intact(client: TestClient) -> None:
    assert client.get("/health").status_code == 200
    prof = client.post(
        "/api/v1/dataset/profile",
        files={"file": ("check.csv", b"A,B\n1,x\n2,y\n", "text/csv")},
    )
    assert prof.status_code == 200
    assert prof.json()["status"] == "ready"
