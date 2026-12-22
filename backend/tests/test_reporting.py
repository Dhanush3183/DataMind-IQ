"""Phase 7 ReportLab PDF generation, accuracy, security, and readiness tests."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.services.reporting.report_styles import (
    safe_markup,
    sanitize_download_filename,
    sanitize_pdf_text,
)
from app.services.reporting.report_validation import validate_pdf_bytes


def _sales_csv_bytes(rows_count: int = 45) -> bytes:
    dates = pd.date_range("2025-01-01", periods=rows_count, freq="D")
    lines = ["Order_Date,Product,Region,Quantity,Unit_Price,Revenue,Notes"]
    for i, d in enumerate(dates):
        prod = ("Burger", "Pizza", "Pasta")[i % 3]
        reg = "West" if i % 2 == 0 else "East"
        qty = 20 + (i % 5) * 3 + (10 if prod == "Burger" else 0)
        pr = 12.0 if prod == "Burger" else (16.0 if prod == "Pizza" else 14.0)
        rev = round(qty * pr * (0.6 if d.month == 2 else 1.0), 2)
        if i == 10:
            rev = 5000.0  # Injected outlier for anomaly detection section.
        note = "Sample INR note ₹100 → growth — <b>ok</b>" if i == 0 else "normal"
        lines.append(f'{d.strftime("%Y-%m-%d")},{prod},{reg},{qty},{pr},{rev},"{note}"')
    return "\n".join(lines).encode("utf-8")


def test_readiness_endpoint_does_not_call_gemini_or_leak_secrets() -> None:
    app = create_app(Settings(gemini_api_key="super-secret-value-123"))
    client = TestClient(app)
    res = client.get("/ready")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ready"
    assert body["langgraph_compiled"] is True
    assert body["gemini_configured"] is True
    assert body["pdf_engine"].startswith("reportlab==")
    assert "super-secret-value-123" not in json.dumps(body)


def test_filename_and_xml_unicode_sanitizers() -> None:
    safe_name = sanitize_download_filename('../../evil\\path;name="x.exe"', "executive")
    assert "/" not in safe_name and "\\" not in safe_name and ".." not in safe_name
    assert safe_name.endswith(".pdf")

    escaped = safe_markup("<script>alert(1)</script> & ₹500 → Δ10%")
    assert "<script>" not in escaped
    assert "&lt;script&gt;" in escaped
    assert "&amp;" in escaped
    assert "INR 500" in escaped
    assert "-&gt;" in escaped
    assert "Delta 10%" in escaped
    assert sanitize_pdf_text("Hello\x00World").replace("\x00", "") == "HelloWorld"


def test_report_preview_reflects_real_availability() -> None:
    app = create_app(Settings(gemini_api_key=None))
    client = TestClient(app)

    # Full 45-day sales CSV -> forecasting & regional enabled, inventory disabled.
    r1 = client.post(
        "/api/v1/report/preview",
        files={"file": ("sales45.csv", _sales_csv_bytes(45), "text/csv")},
        data={"report_config": json.dumps({"report_type": "comprehensive"})},
    )
    assert r1.status_code == 200
    p1 = r1.json()
    assert p1["forecast_available"] is True
    assert p1["inventory_available"] is False
    assert p1["ai_available"] is False
    sec_map = {s["id"]: s for s in p1["available_sections"]}
    assert sec_map["regional_analysis"]["available"] is True
    assert sec_map["forecasting"]["available"] is True
    assert sec_map["inventory_intelligence"]["available"] is False

    # Short 3-row CSV with no Region -> forecasting & regional disabled.
    short_csv = b"Product,Revenue\nA,100\nB,200\nC,150\n"
    r2 = client.post(
        "/api/v1/report/preview",
        files={"file": ("short.csv", short_csv, "text/csv")},
        data={"report_config": json.dumps({"report_type": "executive"})},
    )
    assert r2.status_code == 200
    p2 = r2.json()
    assert p2["forecast_available"] is False
    sec2 = {s["id"]: s for s in p2["available_sections"]}
    assert sec2["regional_analysis"]["available"] is False
    assert sec2["forecasting"]["available"] is False


def test_pdf_generation_all_types_themes_page_sizes_and_security() -> None:
    app = create_app(Settings(gemini_api_key=None))
    client = TestClient(app)
    csv_bytes = _sales_csv_bytes(45)

    backend_dir = Path(__file__).resolve().parent.parent
    before_pdfs = set(backend_dir.rglob("*.pdf"))

    configs = [
        {"report_type": "executive", "theme": "corporate_blue", "page_size": "a4", "include_ai_insights": True, "metadata": {"title": "../../Evil <Report> & Co."}},
        {"report_type": "comprehensive", "theme": "minimal_professional", "page_size": "letter", "include_ai_insights": False, "metadata": {"title": "Full Analytics", "organization": "Acme Analytics", "prepared_by": "QA"}},
        {"report_type": "predictive", "theme": "dark_executive", "page_size": "a4", "include_ai_insights": False, "metadata": {"title": "Demand Outlook", "confidentiality_label": "Internal"}},
    ]

    for cfg in configs:
        res = client.post(
            "/api/v1/report/pdf",
            files={"file": ("demo.csv", csv_bytes, "text/csv")},
            data={"report_config": json.dumps(cfg)},
        )
        assert res.status_code == 200, res.text
        assert res.headers["content-type"].startswith("application/pdf")
        assert ".." not in res.headers["content-disposition"]
        assert "no-store" in res.headers["cache-control"]
        assert res.headers["x-report-ai-used"] == "false"
        pages = validate_pdf_bytes(res.content)
        assert pages >= 2
        assert int(res.headers["x-report-pages"]) == pages

    # Guarantee zero generated PDF files were written to disk anywhere inside backend/.
    after_pdfs = set(backend_dir.rglob("*.pdf"))
    assert before_pdfs == after_pdfs


def test_report_invalid_config_and_dataset_isolation() -> None:
    app = create_app(Settings(gemini_api_key=None))
    client = TestClient(app)

    bad = client.post(
        "/api/v1/report/pdf",
        files={"file": ("a.csv", b"Product,Revenue\nA,10\n", "text/csv")},
        data={"report_config": "{not-valid-json"},
    )
    assert bad.status_code == 400
    assert bad.json()["error"]["code"] == "INVALID_REPORT_CONFIG"

    # Two distinct sequential reports succeed cleanly with independent metadata.
    r_a = client.post(
        "/api/v1/report/pdf",
        files={"file": ("dataset_a.csv", b"Product,Revenue\nAlpha,100\nBeta,200\n", "text/csv")},
        data={"report_config": json.dumps({"report_type": "executive", "metadata": {"title": "Report A"}})},
    )
    r_b = client.post(
        "/api/v1/report/pdf",
        files={"file": ("dataset_b.csv", b"Product,Revenue\nGamma,900\nDelta,1200\n", "text/csv")},
        data={"report_config": json.dumps({"report_type": "executive", "metadata": {"title": "Report B"}})},
    )
    assert r_a.status_code == 200 and r_b.status_code == 200
    assert "Report_A.pdf" in r_a.headers["content-disposition"]
    assert "Report_B.pdf" in r_b.headers["content-disposition"]
    assert validate_pdf_bytes(r_a.content) >= 2
    assert validate_pdf_bytes(r_b.content) >= 2
    assert os.environ.get("LANGSMITH_TRACING", "false").lower() == "false"
