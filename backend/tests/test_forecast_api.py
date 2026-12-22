"""FastAPI integration tests for /api/v1/forecast/run, /simulate, and /inventory."""

from __future__ import annotations

import datetime as dt
import io
import json

import openpyxl
from fastapi.testclient import TestClient


def _build_sales_xlsx() -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Orders"
    ws.append(["Order_Date", "Product", "Quantity", "Unit_Price", "Revenue"])
    cur = dt.date(2025, 1, 1)
    for i in range(32):
        qty = 10 + (i % 5)
        ws.append([cur, "Widget" if i % 2 == 0 else "Gadget", qty, 25, qty * 25])
        cur += dt.timedelta(days=1)

    ws2 = wb.create_sheet("Notes")
    ws2.append(["Info"])
    ws2.append(["Ignore"])

    buf = io.BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


def test_forecast_simulate_inventory_api_flow_and_stateless_isolation(client: TestClient) -> None:
    xlsx = _build_sales_xlsx()
    mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

    # Missing sheet selection -> 400
    res_no_sheet = client.post(
        "/api/v1/forecast/run",
        files={"file": ("sales.xlsx", xlsx, mime)},
    )
    assert res_no_sheet.status_code == 400
    assert res_no_sheet.json()["error"]["code"] == "SHEET_SELECTION_REQUIRED"

    # Valid forecast on Orders sheet
    cfg = {
        "date_column": "Order_Date",
        "target_column": "Quantity",
        "frequency": "daily",
        "horizon": 7,
        "group_by": "Product",
    }
    res_fc = client.post(
        "/api/v1/forecast/run",
        files={"file": ("sales.xlsx", xlsx, mime)},
        data={"sheet_name": "Orders", "forecast_config": json.dumps(cfg)},
    )
    assert res_fc.status_code == 200
    body = res_fc.json()
    assert body["status"] == "success"
    assert body["dataset"]["sheet_name"] == "Orders"
    assert len(body["forecast"]["predictions"]) == 7
    assert body["selected_model"] is not None
    assert body["grouped_forecasts"]["enabled"] is True

    # Simulate endpoint
    res_sim = client.post(
        "/api/v1/forecast/simulate",
        files={"file": ("sales.xlsx", xlsx, mime)},
        data={
            "sheet_name": "Orders",
            "forecast_config": json.dumps(cfg),
            "scenario_config": json.dumps({"adjustment_percentage": 25.0}),
        },
    )
    assert res_sim.status_code == 200
    assert res_sim.json()["status"] == "success"

    # Inventory endpoint without stock info -> unavailable (honest)
    res_inv = client.post(
        "/api/v1/forecast/inventory",
        files={"file": ("sales.xlsx", xlsx, mime)},
        data={"sheet_name": "Orders", "forecast_config": json.dumps(cfg)},
    )
    assert res_inv.status_code == 200
    assert res_inv.json()["status"] == "unavailable"

    # Invalid forecast_config -> 400
    res_bad = client.post(
        "/api/v1/forecast/run",
        files={"file": ("sales.xlsx", xlsx, mime)},
        data={"sheet_name": "Orders", "forecast_config": "{bad-json"},
    )
    assert res_bad.status_code == 400
    assert res_bad.json()["error"]["code"] == "INVALID_FORECAST_CONFIG"

    # Prior phases stay green
    assert client.get("/health").status_code == 200
