"""FastAPI integration tests for /api/v1/dataset/profile and /api/v1/dataset/preview."""

from __future__ import annotations

import io

import openpyxl
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def _build_multi_sheet_xlsx() -> bytes:
    wb = openpyxl.Workbook()
    ws1 = wb.active
    ws1.title = "Sales"
    ws1.append(["Product", "Revenue"])
    for i in range(5):
        ws1.append([f"Item_{i}", (i + 1) * 100])

    ws2 = wb.create_sheet("Regions")
    ws2.append(["Region", "Orders"])
    ws2.append(["North", 10])
    ws2.append(["South", 20])

    buf = io.BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


def test_profile_and_preview_csv_stateless_pagination(client: TestClient) -> None:
    lines = ["RowId,Category,Value"]
    for i in range(1, 151):
        lines.append(f"{i},Cat{i % 4},{i * 10}")
    csv_bytes = ("\n".join(lines) + "\n").encode("utf-8")

    # Profile returns first 100 rows.
    prof_res = client.post(
        "/api/v1/dataset/profile",
        files={"file": ("sample.csv", csv_bytes, "text/csv")},
    )
    assert prof_res.status_code == 200
    body = prof_res.json()
    assert body["status"] == "ready"
    assert body["dataset"]["row_count"] == 150
    assert body["preview"]["offset"] == 0
    assert body["preview"]["limit"] == 100
    assert len(body["preview"]["rows"]) == 100
    assert body["preview"]["has_more"] is True
    assert body["preview"]["rows"][0]["row_number"] == 1

    # Stateless preview request re-submits file to get rows 101-150.
    prev_res = client.post(
        "/api/v1/dataset/preview",
        files={"file": ("sample.csv", csv_bytes, "text/csv")},
        data={"offset": "100", "limit": "100"},
    )
    assert prev_res.status_code == 200
    prev_body = prev_res.json()
    assert prev_body["preview"]["offset"] == 100
    assert len(prev_body["preview"]["rows"]) == 50
    assert prev_body["preview"]["has_more"] is False
    assert prev_body["preview"]["rows"][0]["row_number"] == 101
    assert prev_body["preview"]["rows"][0]["values"][0] == "101"


def test_preview_rejects_limit_above_max(client: TestClient) -> None:
    csv_bytes = b"A,B\n1,2\n"
    res = client.post(
        "/api/v1/dataset/preview",
        files={"file": ("small.csv", csv_bytes, "text/csv")},
        data={"offset": "0", "limit": "101"},
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "PREVIEW_LIMIT_EXCEEDED"


def test_profile_xlsx_sheet_selection_flow(client: TestClient) -> None:
    xlsx_bytes = _build_multi_sheet_xlsx()

    res1 = client.post(
        "/api/v1/dataset/profile",
        files={
            "file": (
                "multi.xlsx",
                xlsx_bytes,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert res1.status_code == 200
    body1 = res1.json()
    assert body1["status"] == "sheet_selection_required"
    assert body1["sheets"] == ["Sales", "Regions"]

    res2 = client.post(
        "/api/v1/dataset/profile",
        files={
            "file": (
                "multi.xlsx",
                xlsx_bytes,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
        data={"sheet_name": "Regions"},
    )
    assert res2.status_code == 200
    body2 = res2.json()
    assert body2["status"] == "ready"
    assert body2["dataset"]["selected_sheet"] == "Regions"
    assert body2["dataset"]["row_count"] == 2

    res_prev = client.post(
        "/api/v1/dataset/preview",
        files={
            "file": (
                "multi.xlsx",
                xlsx_bytes,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
        data={"sheet_name": "Sales", "offset": "2", "limit": "2"},
    )
    assert res_prev.status_code == 200
    prev_rows = res_prev.json()["preview"]["rows"]
    assert len(prev_rows) == 2
    assert prev_rows[0]["row_number"] == 3
    assert prev_rows[0]["values"] == ["Item_2", 300]


def test_profile_rejects_unsupported_extensions_and_oversized_upload() -> None:
    small_settings = Settings(environment="test", max_upload_size_mb=1)
    app = create_app(small_settings)

    with TestClient(app) as limited_client:
        for bad_name in ("legacy.xls", "macro.xlsm", "data.json", "report.pdf", "run.exe"):
            res = limited_client.post(
                "/api/v1/dataset/profile",
                files={"file": (bad_name, b"dummy", "text/csv")},  # Spoofed MIME ignored.
            )
            assert res.status_code == 415
            assert res.json()["error"]["code"] == "UNSUPPORTED_FILE_TYPE"

        oversized = b"A,B\n" + (b"1,2\n" * 300_000)  # > 1 MB
        res_big = limited_client.post(
            "/api/v1/dataset/profile",
            files={"file": ("huge.csv", oversized, "text/csv")},
        )
        assert res_big.status_code == 413
        assert res_big.json()["error"]["code"] == "FILE_TOO_LARGE"


def test_health_endpoint_still_works_after_phase2(client: TestClient) -> None:
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {
        "status": "ok",
        "service": "datamind-iq-api",
        "version": "0.1.0",
    }
