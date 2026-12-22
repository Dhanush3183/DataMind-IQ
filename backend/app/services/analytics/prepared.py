"""Temporary, non-mutating prepared representation of a LoadedDataset for analytics."""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from app.schemas.analysis import AnalysisConfigRequest, AnalysisOptionsSummary, CandidateColumnOption
from app.schemas.dataset import ColumnRole
from app.services.column_detector import (
    ColumnDetectionResult,
    _ISO_DATE_RE,
    _SLASH_DASH_DATE_RE,
    detect_column_type_and_role,
    try_parse_numeric_scalar,
)
from app.services.dataset_types import LoadedDataset
from app.utils.serialization import is_missing_cell

_CURRENCY_SYMBOLS: dict[str, str] = {
    "₹": "INR",
    "$": "USD",
    "€": "EUR",
    "£": "GBP",
}

_REVENUE_STRONG_TOKENS = ("revenue", "net_sales", "gross_sales", "total_sales", "sales_amount", "total_amount", "order_total", "turnover")
_REVENUE_WEAK_TOKENS = ("sales", "amount")
_REVENUE_EXCLUDE_TOKENS = ("unit_price", "price", "cost", "unit_cost", "discount", "tax", "qty", "quantity", "units", "margin", "percent", "pct", "rate", "id", "year")

_QTY_TOKENS = ("quantity", "qty", "units_sold", "unit_qty", "units", "volume")
_ORDER_ID_TOKENS = ("order_id", "order_no", "order_number", "invoice_id", "invoice_no", "invoice", "transaction_id", "txn_id", "receipt_id")
_PRODUCT_TOKENS = ("product_name", "product", "item_name", "item", "sku_name", "dish", "service")
_REGION_TOKENS = ("region", "territory", "zone", "country", "state", "city", "market", "branch", "location", "warehouse")
_CATEGORY_TOKENS = ("sub_category", "subcategory", "category", "segment", "department", "channel", "brand", "group")


def tokenize_column_name(name: str) -> tuple[str, set[str]]:
    lower = re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")
    return lower, {p for p in lower.split("_") if p}


def matches_any_token(name: str, tokens: tuple[str, ...]) -> bool:
    lower, parts = tokenize_column_name(name)
    for token in tokens:
        if "_" in token:
            if token in lower:
                return True
        elif token in parts or lower == token:
            return True
    return False


def _build_numeric_series(series: pd.Series) -> tuple[pd.Series, int, bool]:
    """Return temporary float64 Series (NaN where missing/invalid), invalid count, stored_as_string."""
    values: list[float] = []
    invalid_count = 0
    saw_str = False
    saw_native = False

    for cell in series.tolist():
        if is_missing_cell(cell):
            values.append(np.nan)
            continue
        ok, num, was_str = try_parse_numeric_scalar(cell)
        if ok and num is not None:
            values.append(num)
            if was_str:
                saw_str = True
            else:
                saw_native = True
        else:
            values.append(np.nan)
            invalid_count += 1

    return pd.Series(values, index=series.index, dtype="float64"), invalid_count, (saw_str and not saw_native)


def _build_datetime_series(
    series: pd.Series,
    detection: ColumnDetectionResult,
) -> tuple[pd.Series, int, bool, bool]:
    """Return temporary datetime64[ns] Series (NaT where missing/invalid) using cached vectorized parsing."""
    raw_list = series.tolist()
    non_missing_indices: list[int] = []
    non_missing_vals: list[Any] = []

    for i, cell in enumerate(raw_list):
        if not is_missing_cell(cell):
            non_missing_indices.append(i)
            non_missing_vals.append(cell)

    if not non_missing_vals:
        return pd.Series([pd.NaT] * len(raw_list), index=series.index, dtype="datetime64[ns]"), 0, False, False

    ambiguous = detection.date_format_ambiguous
    conflict = detection.date_format_conflict

    slash_first_gt12 = False
    slash_second_gt12 = False
    unique_strings: list[str] = []
    seen_strings: set[str] = set()
    for val in non_missing_vals:
        if isinstance(val, str):
            stripped = val.strip()
            if stripped and stripped not in seen_strings:
                seen_strings.add(stripped)
                unique_strings.append(stripped)
            m = _SLASH_DASH_DATE_RE.match(stripped)
            if m:
                p1, p2 = int(m.group(1)), int(m.group(3))
                if p1 > 12 and p2 <= 12:
                    slash_first_gt12 = True
                elif p2 > 12 and p1 <= 12:
                    slash_second_gt12 = True
    dayfirst = slash_first_gt12 and not slash_second_gt12

    parsed_cache: dict[str, pd.Timestamp | None] = {}
    if unique_strings:
        iso_set = {s for s in unique_strings if _ISO_DATE_RE.match(s)}
        slash_set = {s for s in unique_strings if s not in iso_set and _SLASH_DASH_DATE_RE.match(s)}
        iso_list = [s for s in unique_strings if s in iso_set]
        slash_list = [s for s in unique_strings if s in slash_set]
        other_list = [s for s in unique_strings if s not in iso_set and s not in slash_set]

        if iso_list:
            for s, ts in zip(iso_list, pd.to_datetime(iso_list, errors="coerce", format="mixed")):
                if pd.isna(ts):
                    parsed_cache[s] = None
                else:
                    pts = pd.Timestamp(ts)
                    parsed_cache[s] = pts.tz_localize(None) if pts.tzinfo is not None else pts
        if slash_list:
            for s, ts in zip(
                slash_list,
                pd.to_datetime(slash_list, dayfirst=dayfirst, errors="coerce", format="mixed"),
            ):
                if pd.isna(ts):
                    parsed_cache[s] = None
                else:
                    pts = pd.Timestamp(ts)
                    parsed_cache[s] = pts.tz_localize(None) if pts.tzinfo is not None else pts
        if other_list:
            for s, ts in zip(other_list, pd.to_datetime(other_list, errors="coerce", format="mixed")):
                if pd.isna(ts):
                    parsed_cache[s] = None
                else:
                    pts = pd.Timestamp(ts)
                    parsed_cache[s] = pts.tz_localize(None) if pts.tzinfo is not None else pts

    out: list[pd.Timestamp | Any] = [pd.NaT] * len(raw_list)
    actual_invalid = 0

    for idx, val in zip(non_missing_indices, non_missing_vals):
        if isinstance(val, pd.Timestamp):
            if pd.isna(val):
                actual_invalid += 1
            else:
                out[idx] = val.tz_localize(None) if val.tzinfo is not None else val
        elif isinstance(val, (dt.datetime, dt.date)) and not isinstance(val, dt.time):
            try:
                ts = pd.Timestamp(val)
                out[idx] = ts.tz_localize(None) if ts.tzinfo is not None else ts
            except (ValueError, TypeError, OverflowError):
                actual_invalid += 1
        elif isinstance(val, str):
            ts_cached = parsed_cache.get(val.strip())
            if ts_cached is not None:
                out[idx] = ts_cached
            else:
                actual_invalid += 1
        else:
            actual_invalid += 1

    dt_series = pd.Series(pd.to_datetime(out, errors="coerce"), index=series.index)
    return dt_series, max(actual_invalid, detection.date_failed_count), ambiguous, conflict


def detect_currency_from_series(series: pd.Series) -> str | None:
    """Only infer a currency when raw string cells consistently carry a symbol."""
    found: set[str] = set()
    checked = 0
    for cell in series.tolist():
        if is_missing_cell(cell) or not isinstance(cell, str):
            continue
        stripped = cell.strip()
        if not stripped:
            continue
        checked += 1
        for sym, code in _CURRENCY_SYMBOLS.items():
            if sym in stripped:
                found.add(code)
        if checked >= 200:
            break
    if len(found) == 1:
        return next(iter(found))
    return None


def clean_dimension_series(series: pd.Series) -> pd.Series:
    """Temporary display Series preserving NaN for missing cells without mutating raw df."""
    values: list[str | None] = []
    for cell in series.tolist():
        if is_missing_cell(cell):
            values.append(None)
        elif isinstance(cell, bool):
            values.append("true" if cell else "false")
        else:
            values.append(str(cell))
    return pd.Series(values, index=series.index, dtype=object)


@dataclass
class PreparedDataset:
    """Non-mutating analytical view wrapping a single LoadedDataset parse."""

    loaded: LoadedDataset
    detections: dict[str, ColumnDetectionResult]
    effective_roles: dict[str, ColumnRole]
    numeric_series: dict[str, pd.Series]
    numeric_invalid_counts: dict[str, int]
    numeric_stored_as_string: dict[str, bool]
    date_series: dict[str, pd.Series]
    date_invalid_counts: dict[str, int]
    date_ambiguous: dict[str, bool]
    date_conflicts: dict[str, bool]
    column_missing_counts: dict[str, int]
    missing_cell_count: int
    duplicate_row_count: int
    completeness_percentage: float | None
    options: AnalysisOptionsSummary

    # Auto-suggested business column mappings (validated against actual columns & roles)
    revenue_col: str | None = None
    quantity_col: str | None = None
    order_id_col: str | None = None
    product_col: str | None = None
    region_col: str | None = None
    category_col: str | None = None
    default_date_col: str | None = None
    default_primary_metric: str | None = None
    default_secondary_metric: str | None = None
    default_group_by: str | None = None
    dataset_mode: str = "general_business"
    mode_reason: str = ""
    currency: str | None = None
    currency_source: str = "none"
    limitations: list[str] = field(default_factory=list)


def _pick_first_matching(candidates: list[str], tokens: tuple[str, ...], exclude: tuple[str, ...] = ()) -> str | None:
    for col in candidates:
        if exclude and matches_any_token(col, exclude):
            continue
        if matches_any_token(col, tokens):
            return col
    return None


def prepare_dataset_for_analysis(
    loaded: LoadedDataset,
    role_overrides: dict[str, ColumnRole],
    config: AnalysisConfigRequest,
) -> PreparedDataset:
    """Build temporary typed Series views and resolve safe defaults once per request."""
    from app.services.data_quality import count_duplicate_rows

    df = loaded.dataframe
    row_count = int(len(df))
    col_count = int(len(loaded.headers))

    detections: dict[str, ColumnDetectionResult] = {}
    effective_roles: dict[str, ColumnRole] = {}
    numeric_series: dict[str, pd.Series] = {}
    numeric_invalid_counts: dict[str, int] = {}
    numeric_stored_as_string: dict[str, bool] = {}
    date_series: dict[str, pd.Series] = {}
    date_invalid_counts: dict[str, int] = {}
    date_ambiguous: dict[str, bool] = {}
    date_conflicts: dict[str, bool] = {}
    column_missing_counts: dict[str, int] = {}
    total_missing = 0

    date_options: list[CandidateColumnOption] = []
    numeric_options: list[CandidateColumnOption] = []
    dimension_options: list[CandidateColumnOption] = []
    identifier_options: list[CandidateColumnOption] = []
    limitations: list[str] = []

    for header in loaded.headers:
        col_name = header.display_name
        series = df.iloc[:, header.index]
        det = detect_column_type_and_role(col_name, series)
        detections[col_name] = det

        role = role_overrides.get(col_name, det.suggested_role)
        effective_roles[col_name] = role

        miss_count = sum(1 for cell in series.tolist() if is_missing_cell(cell))
        column_missing_counts[col_name] = miss_count
        total_missing += miss_count

        if role == "ignore":
            continue

        # Build temporary numeric series for numeric, mixed-numeric, or user-overridden measures.
        if det.inferred_type == "numeric" or (det.inferred_type == "mixed" and det.numeric_values) or (role == "measure" and det.inferred_type != "datetime"):
            num_s, inv_cnt, as_str = _build_numeric_series(series)
            if int(num_s.notna().sum()) > 0:
                numeric_series[col_name] = num_s
                numeric_invalid_counts[col_name] = inv_cnt
                numeric_stored_as_string[col_name] = as_str
                if role != "identifier":
                    numeric_options.append(
                        CandidateColumnOption(name=col_name, inferred_type=det.inferred_type, role=role)
                    )

        # Build temporary datetime series for datetime, mixed-date, or user-overridden date columns.
        if det.inferred_type == "datetime" or (det.inferred_type == "mixed" and det.date_values) or role == "date":
            dt_s, inv_cnt, ambiguous, conflict = _build_datetime_series(series, det)
            valid_dt_count = int(dt_s.notna().sum())
            non_missing = max(1, row_count - miss_count)
            if valid_dt_count >= 2 and (valid_dt_count / non_missing) >= 0.5:
                date_series[col_name] = dt_s
                date_invalid_counts[col_name] = inv_cnt
                date_ambiguous[col_name] = ambiguous
                date_conflicts[col_name] = conflict
                date_options.append(
                    CandidateColumnOption(name=col_name, inferred_type=det.inferred_type, role=role)
                )
                if ambiguous:
                    limitations.append(
                        f"Date column '{col_name}' uses ambiguous slash/dash order (DD/MM vs MM/DD); verify period boundaries."
                    )
                if conflict:
                    limitations.append(
                        f"Date column '{col_name}' contains conflicting DD/MM and MM/DD formats."
                    )

        if role == "dimension" or (
            det.inferred_type in {"categorical", "boolean"} and role not in {"identifier", "ignore", "date", "measure"}
        ):
            dimension_options.append(
                CandidateColumnOption(name=col_name, inferred_type=det.inferred_type, role=role)
            )

        if role == "identifier" or det.inferred_type == "identifier":
            identifier_options.append(
                CandidateColumnOption(name=col_name, inferred_type=det.inferred_type, role=role)
            )

    total_cells = row_count * col_count
    completeness = (
        round((total_cells - total_missing) / total_cells * 100, 2)
        if total_cells > 0
        else None
    )
    dup_count = count_duplicate_rows(df)

    # Also allow numeric identifiers to be listed as options ONLY inside identifier_options (not default measures).
    measure_names = [opt.name for opt in numeric_options]
    dim_names = [opt.name for opt in dimension_options]
    id_names = [opt.name for opt in identifier_options]
    date_names = [opt.name for opt in date_options]

    # Auto-detect sales-specific semantic candidates carefully (never treating unit_price as revenue!).
    revenue_col = _pick_first_matching(measure_names, _REVENUE_STRONG_TOKENS, exclude=_REVENUE_EXCLUDE_TOKENS)
    if revenue_col is None:
        revenue_col = _pick_first_matching(measure_names, _REVENUE_WEAK_TOKENS, exclude=_REVENUE_EXCLUDE_TOKENS)

    quantity_col = _pick_first_matching(measure_names, _QTY_TOKENS)
    if quantity_col == revenue_col:
        quantity_col = None

    order_id_col = _pick_first_matching(id_names, _ORDER_ID_TOKENS)
    product_col = _pick_first_matching(dim_names, _PRODUCT_TOKENS)
    region_col = _pick_first_matching(dim_names, _REGION_TOKENS)
    category_col = _pick_first_matching(dim_names, _CATEGORY_TOKENS)

    # Avoid duplicating the same column across category/product/region blocks.
    if category_col == product_col:
        category_col = None
    if region_col in {product_col, category_col}:
        region_col = None

    default_date_col = date_names[0] if date_names else None
    default_primary_metric = revenue_col or (measure_names[0] if measure_names else None)
    default_secondary_metric = quantity_col or next(
        (m for m in measure_names if m != default_primary_metric),
        None,
    )
    default_group_by = product_col or category_col or region_col or (dim_names[0] if dim_names else None)

    # Determine sales_transactional vs general_business conservatively.
    if revenue_col and (order_id_col or quantity_col or product_col):
        dataset_mode = "sales_transactional"
        mode_reason = (
            f"Detected financial measure '{revenue_col}' alongside supporting "
            "transaction/product/quantity attributes."
        )
    else:
        dataset_mode = "general_business"
        mode_reason = (
            "No complete transactional sales schema was assumed; displaying adaptive "
            "generic KPIs and selected measure/dimension analyses."
        )

    # Currency: ONLY user-specified or consistently symbol-detected. Never assume INR!
    currency: str | None = None
    currency_source = "none"
    active_metric = config.primary_metric or default_primary_metric
    if config.currency and config.currency.strip():
        currency = config.currency.strip().upper()
        currency_source = "user_selected"
    elif active_metric and active_metric in loaded.dataframe.columns:
        detected = detect_currency_from_series(loaded.dataframe[active_metric])
        if detected:
            currency = detected
            currency_source = "detected"

    if loaded.formulas_not_recalculated:
        limitations.append("Excel formulas are not recalculated; cached workbook values were analyzed.")

    return PreparedDataset(
        loaded=loaded,
        detections=detections,
        effective_roles=effective_roles,
        numeric_series=numeric_series,
        numeric_invalid_counts=numeric_invalid_counts,
        numeric_stored_as_string=numeric_stored_as_string,
        date_series=date_series,
        date_invalid_counts=date_invalid_counts,
        date_ambiguous=date_ambiguous,
        date_conflicts=date_conflicts,
        column_missing_counts=column_missing_counts,
        missing_cell_count=total_missing,
        duplicate_row_count=dup_count,
        completeness_percentage=completeness,
        options=AnalysisOptionsSummary(
            date_columns=date_options,
            numeric_columns=numeric_options,
            dimension_columns=dimension_options,
            identifier_columns=identifier_options,
        ),
        revenue_col=revenue_col,
        quantity_col=quantity_col,
        order_id_col=order_id_col,
        product_col=product_col,
        region_col=region_col,
        category_col=category_col,
        default_date_col=default_date_col,
        default_primary_metric=default_primary_metric,
        default_secondary_metric=default_secondary_metric,
        default_group_by=default_group_by,
        dataset_mode=dataset_mode,
        mode_reason=mode_reason,
        currency=currency,
        currency_source=currency_source,
        limitations=limitations,
    )
