"""Data-quality diagnostics and recommendation rule tests."""

from __future__ import annotations

from app.config import Settings
from app.services.csv_service import load_csv_bytes
from app.services.data_profiler import profile_dataset


def test_detects_empty_rows_columns_text_inconsistencies_and_mixed_types() -> None:
    settings = Settings(environment="test")
    raw = (
        "Order_Date,City,Revenue,Notes,EmptyCol,Revenue\n"
        "01/02/2025,Hyderabad,100,ok,,1\n"
        "03/04/2025,hyderabad,250,ok,,2\n"
        "05/06/2025, HYDERABAD ,TBD,ok,,3\n"
        ",,,,,\n"
        "07/08/2025,Delhi,300,N/A,,4\n"
        "09/10/2025,Delhi,400,ok,,5\n"
    ).encode("utf-8")

    loaded = load_csv_bytes(raw, "messy.csv", settings)
    profile = profile_dataset(loaded)
    q = profile.quality

    # Empty row & empty column detection
    assert q.empty_row_count == 1
    assert q.empty_row_numbers_sample == [4]
    assert q.empty_column_count == 1
    assert q.empty_column_names == ["EmptyCol"]

    # Duplicate header detection
    assert q.duplicate_column_names == ["Revenue"]

    # Ambiguous slash date detection (all pairs <= 12)
    date_issues = [i for i in q.type_issues if i.column == "Order_Date"]
    assert any(i.issue_type == "ambiguous_date_format" for i in date_issues)

    # Mixed Revenue column ("TBD") detected without overwriting raw value
    rev_issues = [i for i in q.type_issues if i.column == "Revenue"]
    assert any(i.issue_type == "mixed_types" for i in rev_issues)
    assert loaded.dataframe.loc[2, "Revenue"] == "TBD"

    # City whitespace and capitalization inconsistencies
    city_text_issues = [i for i in q.text_inconsistencies if i.column == "City"]
    assert any(i.issue_type == "leading_trailing_whitespace" for i in city_text_issues)
    assert any(i.issue_type == "inconsistent_capitalization" for i in city_text_issues)

    # Sentinel missing marker ("N/A") detected without mutating counts
    notes_issues = [i for i in q.text_inconsistencies if i.column == "Notes"]
    assert any(i.issue_type == "sentinel_missing_markers" for i in notes_issues)

    # Rule-based recommendations generated
    assert len(q.recommendations) > 0
    categories = {r.category for r in q.recommendations}
    assert "headers" in categories
    assert "empty_structure" in categories
    assert "text_consistency" in categories
    assert "data_types" in categories


def test_numeric_stored_as_string_and_invalid_dates_flagged() -> None:
    settings = Settings(environment="test")
    raw = (
        "Order_Date,Sales\n"
        "2025-01-01,$100.50\n"
        "2025-01-02,$200.00\n"
        "2025-01-03,$300.25\n"
        "2025-01-04,$400.00\n"
        "2025-01-05,$500.00\n"
        "2025-01-06,$600.00\n"
        "2025-01-07,$700.00\n"
        "2025-01-08,$800.00\n"
        "2025-01-09,$900.00\n"
        '2025-01-10,"$1,000.00"\n'
        '2025-01-11,"$1,100.00"\n'
        'not-a-date,"$1,200.00"\n'
    ).encode("utf-8")

    loaded = load_csv_bytes(raw, "currency.csv", settings)
    profile = profile_dataset(loaded)
    by_name = {c.name: c for c in profile.columns}

    assert by_name["Sales"].inferred_type == "numeric"
    assert by_name["Sales"].numeric_statistics is not None
    assert by_name["Sales"].numeric_statistics.stored_as_string is True
    assert by_name["Sales"].numeric_statistics.minimum == 100.5
    assert by_name["Sales"].numeric_statistics.maximum == 1200.0

    assert by_name["Order_Date"].inferred_type == "datetime"
    assert by_name["Order_Date"].date_statistics is not None
    assert by_name["Order_Date"].date_statistics.failed_parse_count == 1
    assert any(
        i.issue_type == "invalid_date_values" and i.column == "Order_Date"
        for i in profile.quality.type_issues
    )
    # Original value untouched in DataFrame.
    assert loaded.dataframe.loc[11, "Order_Date"] == "not-a-date"


def test_duplicate_rows_do_not_conflate_bool_and_int() -> None:
    import pandas as pd
    from app.services.data_quality import count_duplicate_rows

    df = pd.DataFrame(
        [[True, "a"], [1, "a"], [True, "a"]],
        columns=["Flag", "Label"],
        dtype=object,
    )
    # Row 3 duplicates row 1, while row 2 (int 1) stays distinct from bool True.
    assert count_duplicate_rows(df) == 1
