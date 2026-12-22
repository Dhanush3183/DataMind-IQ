"""Hand-calculated KPI, business performance, and category analysis tests."""

from __future__ import annotations

from app.config import Settings
from app.schemas.analysis import AnalysisConfigRequest
from app.services.analytics.analysis_engine import run_analysis
from app.services.csv_service import load_csv_bytes


def test_sales_kpis_hand_calculated_multi_line_orders() -> None:
    settings = Settings(environment="test")
    # Order O1 appears TWICE (2 line items: 100 + 50 = 150)
    # Order O2 appears ONCE (250)
    # Order O3 appears ONCE (return: -50)
    # Distinct orders = 3 (NOT row count 4!)
    # Total Revenue = 100 + 50 + 250 - 50 = 350
    # Average Order Value = 350 / 3 = 116.67
    # Average Record Value = 350 / 4 = 87.50
    # Total Units = 2 + 1 + 5 - 1 = 7
    raw = (
        "Order_Date,Order_ID,Product,Region,Quantity,Revenue\n"
        "2025-01-10,O1,Widget,North,2,100\n"
        "2025-01-10,O1,Gadget,North,1,50\n"
        "2025-02-12,O2,Widget,South,5,250\n"
        "2025-02-15,O3,Gadget,South,-1,-50\n"
    ).encode("utf-8")

    loaded = load_csv_bytes(raw, "sales.csv", settings)
    res = run_analysis(loaded)

    assert res.analysis_metadata.dataset_mode == "sales_transactional"
    assert res.analysis_metadata.currency is None  # Never assume INR without symbol/user choice!

    kpis = {k.id: k for k in res.overview.kpis}
    assert kpis["total_records"].value == 4
    assert kpis["total_revenue"].value == 350.0
    assert kpis["total_units_sold"].value == 7.0
    assert kpis["number_of_orders"].value == 3
    assert kpis["average_order_value"].value == 116.67
    assert kpis["avg_selling_value"].value == 87.5

    # Business analysis blocks present
    assert res.business_analysis.enabled is True
    assert res.business_analysis.product_performance is not None
    top_prod = res.business_analysis.product_performance.top_items[0]
    assert top_prod.label == "Widget"
    assert top_prod.value == 350.0
    assert top_prod.units == 7.0

    # Period comparison Jan (150) vs Feb (200) -> +33.33% (partial because ends Feb 15)
    comp = res.business_analysis.period_comparison
    assert comp is not None and comp.enabled is True
    assert comp.previous_period == "2025-01"
    assert comp.current_period == "2025-02"
    assert comp.previous_value == 150.0
    assert comp.current_value == 200.0
    assert comp.percentage_change == 33.33
    assert comp.is_partial is True


def test_unit_price_is_not_treated_as_revenue_and_category_missing_kept_separate() -> None:
    settings = Settings(environment="test")
    raw = (
        "Product,Unit_Price,Category\n"
        "A,10,Cat1\n"
        "B,20,Cat1\n"
        "C,30,Cat2\n"
        "D,40,\n"
    ).encode("utf-8")

    loaded = load_csv_bytes(raw, "catalog.csv", settings)
    res = run_analysis(loaded, config=AnalysisConfigRequest(group_by="Category"))

    assert res.analysis_metadata.dataset_mode == "general_business"
    kpi_ids = {k.id for k in res.overview.kpis}
    assert "total_revenue" not in kpi_ids
    assert "average_order_value" not in kpi_ids

    cat = res.categories
    assert cat.enabled is True
    assert cat.missing_category_count == 1
    assert cat.missing_category_metric_total == 40.0
    # Valid categories only: Cat1 (30, 50%) and Cat2 (30, 50%)
    labels = {row.label for row in cat.top_categories}
    assert labels == {"Cat1", "Cat2"}


def test_currency_symbol_detected_only_when_consistent() -> None:
    settings = Settings(environment="test")
    raw = (
        "Order_ID,Product,Revenue\n"
        '1,A,"$100.00"\n'
        '2,B,"$200.00"\n'
        '3,C,"$300.00"\n'
    ).encode("utf-8")
    loaded = load_csv_bytes(raw, "usd.csv", settings)
    res = run_analysis(loaded)
    assert res.analysis_metadata.currency == "USD"
    assert res.analysis_metadata.currency_source == "detected"
