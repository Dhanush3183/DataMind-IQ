"""Rule-based column type inference, conservative parsing, and semantic role suggestions."""

from __future__ import annotations

import datetime as dt
import math
import re
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from app.schemas.dataset import ColumnRole, InferredColumnType
from app.utils.serialization import is_missing_cell, to_json_scalar

_BOOL_TRUE_TOKENS = {"true", "yes", "y", "t"}
_BOOL_FALSE_TOKENS = {"false", "no", "n", "f"}
_BOOL_PAIRS = (
    ({"true", "false"},),
    ({"yes", "no"},),
    ({"t", "f"},),
    ({"y", "n"},),
)

_CURRENCY_NUMERIC_RE = re.compile(
    r"^[+-]?\s*(?:[$€£₹]\s*)?(?:[+-]\s*)?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?$"
)
_LEADING_ZERO_CODE_RE = re.compile(r"^0\d{2,}$")

# Conservative date/datetime pre-filter so plain numbers/codes are never parsed as dates.
_ISO_DATE_RE = re.compile(
    r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}(?:[T\s]\d{1,2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?)?$"
)
_SLASH_DASH_DATE_RE = re.compile(
    r"^(\d{1,2})([-/])(\d{1,2})\2(\d{4})(?:\s+\d{1,2}:\d{2}(?::\d{2})?)?$"
)
_NAMED_MONTH_DATE_RE = re.compile(
    r"^(?:\d{1,2}[\s\-/][A-Za-z]{3,9}[\s\-/,]+\d{2,4}|[A-Za-z]{3,9}[\s\-/]+\d{1,2},?[\s\-/]+\d{2,4}|\d{4}[\s\-/][A-Za-z]{3,9}[\s\-/]\d{1,2})$"
)

_SENTINEL_MISSING_TOKENS = {
    "n/a",
    "na",
    "null",
    "none",
    "nil",
    "nan",
    "-",
    "--",
    "?",
    "#n/a",
    "#value!",
    "#ref!",
    "#div/0!",
    "#name?",
}

_IDENTIFIER_NAME_TOKENS = (
    "uuid",
    "guid",
    "sku",
    "invoice",
    "order_id",
    "order_no",
    "order_number",
    "customer_id",
    "user_id",
    "account_id",
    "account_no",
    "product_id",
    "transaction_id",
    "txn_id",
    "ref_id",
    "reference_id",
    "postal",
    "pincode",
    "zipcode",
    "zip_code",
    "zip",
    "phone",
    "mobile",
    "ssn",
    "email",
    "code",
)
_DATE_NAME_TOKENS = (
    "date",
    "timestamp",
    "datetime",
    "created_at",
    "updated_at",
    "order_dt",
    "month",
    "quarter",
    "week",
    "day",
    "time",
)
_MEASURE_NAME_TOKENS = (
    "revenue",
    "sales",
    "amount",
    "price",
    "cost",
    "profit",
    "margin",
    "qty",
    "quantity",
    "unit",
    "units",
    "total",
    "discount",
    "tax",
    "spend",
    "income",
    "expense",
    "balance",
    "volume",
    "score",
    "rating",
    "weight",
    "rate",
    "salary",
    "budget",
    "value",
    "count",
    "fee",
)
_DIMENSION_NAME_TOKENS = (
    "region",
    "country",
    "state",
    "city",
    "product",
    "category",
    "subcategory",
    "sub_category",
    "segment",
    "channel",
    "brand",
    "department",
    "status",
    "type",
    "group",
    "store",
    "branch",
    "warehouse",
    "currency",
    "payment",
    "method",
    "tier",
    "class",
    "zone",
    "rep",
    "customer_name",
    "name",
    "gender",
)
_TEXT_NAME_TOKENS = (
    "comment",
    "comments",
    "note",
    "notes",
    "description",
    "desc",
    "feedback",
    "review",
    "summary",
    "address",
    "message",
    "reason",
    "remark",
    "remarks",
)


@dataclass
class ColumnDetectionResult:
    """Detailed result of inspecting a single column without mutating source values."""

    inferred_type: InferredColumnType
    suggested_role: ColumnRole
    role_reason: str
    stored_as_string_numeric: bool = False
    stored_as_string_date: bool = False
    numeric_values: list[float] = field(default_factory=list)
    numeric_failed_count: int = 0
    numeric_failed_samples: list[Any] = field(default_factory=list)
    date_values: list[pd.Timestamp] = field(default_factory=list)
    date_failed_count: int = 0
    date_failed_samples: list[Any] = field(default_factory=list)
    date_format_ambiguous: bool = False
    date_format_conflict: bool = False
    mixed_types_detected: bool = False
    leading_zero_code: bool = False


def _tokenize_name(name: str) -> tuple[str, set[str]]:
    lower = re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")
    parts = {part for part in lower.split("_") if part}
    return lower, parts


def _has_name_token(lower_name: str, parts: set[str], tokens: tuple[str, ...]) -> bool:
    for token in tokens:
        if "_" in token:
            if token in lower_name:
                return True
        elif token in parts or lower_name.endswith(f"_{token}"):
            return True
    return False


def _is_identifier_name(name: str) -> bool:
    lower, parts = _tokenize_name(name)
    if "id" in parts or lower == "id" or lower.endswith("_id") or lower.startswith("id_"):
        return True
    if "key" in parts and not _has_name_token(lower, parts, ("keyword",)):
        return True
    return _has_name_token(lower, parts, _IDENTIFIER_NAME_TOKENS)


def try_parse_numeric_scalar(value: Any) -> tuple[bool, float | None, bool]:
    """Return ``(ok, float_value, was_string)`` without modifying source value."""
    if isinstance(value, (bool, np.bool_)):
        return False, None, False
    if isinstance(value, (int, np.integer)):
        num = float(int(value))
        return math.isfinite(num), num if math.isfinite(num) else None, False
    if isinstance(value, (float, np.floating)):
        num = float(value)
        return math.isfinite(num), num if math.isfinite(num) else None, False
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return False, None, True
        if _CURRENCY_NUMERIC_RE.match(stripped):
            cleaned = re.sub(r"[$€£₹,\s]", "", stripped)
            try:
                num = float(cleaned)
                if math.isfinite(num):
                    return True, num, True
            except ValueError:
                return False, None, True
        return False, None, True
    return False, None, False


def _looks_like_date_string(text: str) -> bool:
    stripped = text.strip()
    if len(stripped) < 6 or len(stripped) > 40:
        return False
    return bool(
        _ISO_DATE_RE.match(stripped)
        or _SLASH_DASH_DATE_RE.match(stripped)
        or _NAMED_MONTH_DATE_RE.match(stripped)
    )


def analyze_date_candidates(
    non_missing_values: list[Any],
) -> tuple[list[pd.Timestamp], int, list[Any], bool, bool, bool, bool]:
    """Conservatively analyze date/datetime values.

    Returns ``(parsed_ts, failed_count, failed_samples, any_string, any_native, ambiguous, conflict)``.
    """
    native_count = 0
    string_candidate_count = 0
    slash_first_gt12 = False
    slash_second_gt12 = False
    slash_count = 0

    for val in non_missing_values:
        if isinstance(val, (pd.Timestamp, dt.datetime, dt.date)) and not isinstance(
            val, dt.time
        ):
            native_count += 1
        elif isinstance(val, str):
            stripped = val.strip()
            if _looks_like_date_string(stripped):
                string_candidate_count += 1
                match = _SLASH_DASH_DATE_RE.match(stripped)
                if match:
                    slash_count += 1
                    first = int(match.group(1))
                    second = int(match.group(3))
                    if first > 12 and second <= 12:
                        slash_first_gt12 = True
                    elif second > 12 and first <= 12:
                        slash_second_gt12 = True

    total_candidates = native_count + string_candidate_count
    if total_candidates == 0:
        return [], 0, [], False, False, False, False

    total = len(non_missing_values)
    # Only attempt full column parsing if at least 20% look date-like.
    if total_candidates / total < 0.2:
        return [], 0, [], False, native_count > 0, False, False

    format_conflict = slash_first_gt12 and slash_second_gt12
    format_ambiguous = slash_count > 0 and not slash_first_gt12 and not slash_second_gt12
    dayfirst = slash_first_gt12 and not slash_second_gt12

    parsed_ts: list[pd.Timestamp] = []
    failed_samples: list[Any] = []
    failed_count = 0

    # Vectorized cache: parse each distinct candidate string at most once (huge speedup on 50k rows).
    unique_candidates: list[str] = []
    seen_candidates: set[str] = set()
    for val in non_missing_values:
        if isinstance(val, str):
            stripped = val.strip()
            if (
                stripped not in seen_candidates
                and _looks_like_date_string(stripped)
                and stripped.lower() not in _SENTINEL_MISSING_TOKENS
            ):
                seen_candidates.add(stripped)
                unique_candidates.append(stripped)

    parsed_cache: dict[str, pd.Timestamp | None] = {}
    if unique_candidates:
        iso_only = [s for s in unique_candidates if _ISO_DATE_RE.match(s)]
        slash_only = [s for s in unique_candidates if s not in set(iso_only) and _SLASH_DASH_DATE_RE.match(s)]
        other_only = [s for s in unique_candidates if s not in set(iso_only) and s not in set(slash_only)]

        if iso_only:
            iso_res = pd.to_datetime(iso_only, errors="coerce", format="mixed")
            for s, ts in zip(iso_only, iso_res):
                parsed_cache[s] = None if pd.isna(ts) else pd.Timestamp(ts)
        if slash_only:
            slash_res = pd.to_datetime(slash_only, dayfirst=dayfirst, errors="coerce", format="mixed")
            for s, ts in zip(slash_only, slash_res):
                parsed_cache[s] = None if pd.isna(ts) else pd.Timestamp(ts)
        if other_only:
            other_res = pd.to_datetime(other_only, errors="coerce", format="mixed")
            for s, ts in zip(other_only, other_res):
                parsed_cache[s] = None if pd.isna(ts) else pd.Timestamp(ts)

    for val in non_missing_values:
        if isinstance(val, pd.Timestamp):
            if pd.isna(val):
                failed_count += 1
            else:
                parsed_ts.append(val)
            continue
        if isinstance(val, (dt.datetime, dt.date)) and not isinstance(val, dt.time):
            try:
                parsed_ts.append(pd.Timestamp(val))
            except (ValueError, TypeError, OverflowError):
                failed_count += 1
                if len(failed_samples) < 5:
                    failed_samples.append(to_json_scalar(val))
            continue
        if isinstance(val, str):
            stripped = val.strip()
            if stripped in parsed_cache:
                ts = parsed_cache[stripped]
                if ts is not None:
                    parsed_ts.append(ts)
                    continue
                failed_count += 1
                if len(failed_samples) < 5:
                    failed_samples.append(to_json_scalar(val))
                continue

        failed_count += 1
        if len(failed_samples) < 5:
            failed_samples.append(to_json_scalar(val))

    return (
        parsed_ts,
        failed_count,
        failed_samples,
        string_candidate_count > 0,
        native_count > 0,
        format_ambiguous,
        format_conflict,
    )


def _is_boolean_series(non_missing_values: list[Any]) -> bool:
    if not non_missing_values:
        return False

    if all(isinstance(v, (bool, np.bool_)) for v in non_missing_values):
        return True

    if all(isinstance(v, str) for v in non_missing_values):
        lower_tokens = {v.strip().lower() for v in non_missing_values}
        if not lower_tokens:
            return False
        if lower_tokens.issubset({"true", "false"}) or lower_tokens.issubset({"yes", "no"}):
            return True
        if lower_tokens == {"t", "f"} or lower_tokens == {"y", "n"}:
            return True

    return False


def _suggest_role(
    column_name: str,
    inferred_type: InferredColumnType,
    unique_ratio: float,
    non_missing_count: int,
    numeric_values: list[float],
    leading_zero_code: bool,
) -> tuple[ColumnRole, str]:
    lower, parts = _tokenize_name(column_name)

    if inferred_type == "empty":
        return "ignore", "Column contains no non-empty values."

    if inferred_type == "datetime":
        return "date", "Values were conservatively parsed as dates or timestamps."

    if inferred_type == "identifier":
        if _is_identifier_name(column_name):
            return "identifier", "Column name and uniqueness resemble a record identifier."
        if leading_zero_code:
            return "identifier", "Values look like fixed/leading-zero codes rather than measures."
        return "identifier", "High proportion of unique short values suggests an identifier."

    if inferred_type == "numeric":
        if _is_identifier_name(column_name) and (unique_ratio >= 0.8 or non_missing_count <= 20):
            return "identifier", "Numeric values match an identifier-style column name."
        if _has_name_token(lower, parts, _MEASURE_NAME_TOKENS):
            return "measure", "Numeric column name matches a quantitative business measure."
        if lower == "year" and numeric_values and all(1900 <= v <= 2100 and v.is_integer() for v in numeric_values[:200]):
            return "dimension", "Integer year values are typically used for grouping rather than summing."
        return "measure", "Numeric values are suitable for quantitative aggregation."

    if inferred_type == "boolean":
        return "dimension", "Boolean values typically serve as categorical segments or flags."

    if inferred_type == "categorical":
        if _is_identifier_name(column_name) and unique_ratio >= 0.85:
            return "identifier", "Column name and cardinality suggest an identifier."
        if _has_name_token(lower, parts, _TEXT_NAME_TOKENS):
            return "text", "Column name indicates descriptive free-text content."
        if _has_name_token(lower, parts, _DIMENSION_NAME_TOKENS):
            return "dimension", "Categorical column name matches a grouping dimension."
        return "dimension", "Low-to-moderate distinct values suggest a categorical dimension."

    if inferred_type == "text":
        if _has_name_token(lower, parts, _DIMENSION_NAME_TOKENS) and not _has_name_token(
            lower, parts, _TEXT_NAME_TOKENS
        ):
            return "dimension", "Column name suggests a high-cardinality grouping attribute."
        return "text", "High-cardinality or long-form string content suggests free text."

    # mixed
    if _has_name_token(lower, parts, _DATE_NAME_TOKENS) and inferred_type == "mixed":
        return "unknown", "Mixed values include date-like entries; review before assigning a role."
    if _has_name_token(lower, parts, _MEASURE_NAME_TOKENS):
        return "unknown", "Mixed values include numeric entries; review invalid records before aggregating."
    return "unknown", "Column contains mixed data types and requires manual review."


def detect_column_type_and_role(column_name: str, series: pd.Series) -> ColumnDetectionResult:
    """Inspect a Pandas Series and return inferred type, suggested role, and parse diagnostics."""
    non_missing = [val for val in series.tolist() if not is_missing_cell(val)]
    non_missing_count = len(non_missing)

    if non_missing_count == 0:
        return ColumnDetectionResult(
            inferred_type="empty",
            suggested_role="ignore",
            role_reason="Column contains no non-empty values.",
        )

    # Distinct normalized counts for cardinality heuristics (no null included).
    unique_keys = {str(v).strip() if isinstance(v, str) else repr(v) for v in non_missing}
    unique_count = len(unique_keys)
    unique_ratio = unique_count / non_missing_count

    # 1. Booleans (native or consistent yes/no, true/false pairs).
    if _is_boolean_series(non_missing):
        role, reason = _suggest_role(column_name, "boolean", unique_ratio, non_missing_count, [], False)
        return ColumnDetectionResult(
            inferred_type="boolean",
            suggested_role=role,
            role_reason=reason,
        )

    # 2. Check native numeric / numeric-in-string BEFORE dates so plain numbers stay numeric.
    num_parsed: list[float] = []
    num_failed_count = 0
    num_failed_samples: list[Any] = []
    native_num_count = 0
    string_num_count = 0
    leading_zero_count = 0
    non_num_native_date_count = 0

    for val in non_missing:
        if isinstance(val, (pd.Timestamp, dt.datetime, dt.date)) and not isinstance(val, dt.time):
            non_num_native_date_count += 1
            num_failed_count += 1
            continue
        ok, num, was_str = try_parse_numeric_scalar(val)
        if ok and num is not None:
            num_parsed.append(num)
            if was_str:
                string_num_count += 1
                if _LEADING_ZERO_CODE_RE.match(str(val).strip()):
                    leading_zero_count += 1
            else:
                native_num_count += 1
        else:
            num_failed_count += 1
            if len(num_failed_samples) < 5:
                num_failed_samples.append(to_json_scalar(val))

    num_rate = len(num_parsed) / non_missing_count
    leading_zero_code = (
        string_num_count > 0 and (leading_zero_count / max(1, string_num_count)) >= 0.5
    )

    # 3. Check dates conservatively.
    (
        date_parsed,
        date_failed_count,
        date_failed_samples,
        date_any_str,
        date_any_native,
        date_ambiguous,
        date_conflict,
    ) = analyze_date_candidates(non_missing)
    date_rate = len(date_parsed) / non_missing_count

    # Purely native or strongly date-like column.
    if date_rate >= 0.9 and (date_any_native or date_any_str):
        role, reason = _suggest_role(column_name, "datetime", unique_ratio, non_missing_count, [], False)
        return ColumnDetectionResult(
            inferred_type="datetime",
            suggested_role=role,
            role_reason=reason,
            stored_as_string_date=date_any_str and not date_any_native,
            date_values=date_parsed,
            date_failed_count=date_failed_count,
            date_failed_samples=date_failed_samples,
            date_format_ambiguous=date_ambiguous,
            date_format_conflict=date_conflict,
            mixed_types_detected=date_failed_count > 0 and not all(
                isinstance(v, str) for v in non_missing
            ),
        )

    # Numeric or identifier-coded numeric column.
    if num_rate >= 0.9:
        is_id = leading_zero_code or (
            _is_identifier_name(column_name)
            and (
                unique_ratio >= 0.85
                or all(float(v).is_integer() and v >= 0 for v in num_parsed[:200])
            )
        )
        inferred: InferredColumnType = "identifier" if is_id else "numeric"
        role, reason = _suggest_role(
            column_name, inferred, unique_ratio, non_missing_count, num_parsed, leading_zero_code
        )
        return ColumnDetectionResult(
            inferred_type=inferred,
            suggested_role=role,
            role_reason=reason,
            stored_as_string_numeric=string_num_count > 0 and native_num_count == 0,
            numeric_values=num_parsed,
            numeric_failed_count=num_failed_count,
            numeric_failed_samples=num_failed_samples,
            mixed_types_detected=(native_num_count > 0 and string_num_count > 0)
            or (num_failed_count > 0 and native_num_count > 0),
            leading_zero_code=leading_zero_code,
        )

    # Mixed columns containing substantial numeric or date subsets (20% - 90%).
    if 0.2 <= num_rate < 0.9:
        role, reason = _suggest_role(
            column_name, "mixed", unique_ratio, non_missing_count, num_parsed, leading_zero_code
        )
        return ColumnDetectionResult(
            inferred_type="mixed",
            suggested_role=role,
            role_reason=reason,
            stored_as_string_numeric=string_num_count > 0,
            numeric_values=num_parsed,
            numeric_failed_count=num_failed_count,
            numeric_failed_samples=num_failed_samples,
            mixed_types_detected=True,
        )

    if 0.2 <= date_rate < 0.9 and (date_any_native or date_any_str):
        role, reason = _suggest_role(column_name, "mixed", unique_ratio, non_missing_count, [], False)
        return ColumnDetectionResult(
            inferred_type="mixed",
            suggested_role=role,
            role_reason=reason,
            stored_as_string_date=date_any_str,
            date_values=date_parsed,
            date_failed_count=date_failed_count,
            date_failed_samples=date_failed_samples,
            date_format_ambiguous=date_ambiguous,
            date_format_conflict=date_conflict,
            mixed_types_detected=True,
        )

    # Native mixed Python types (e.g., Excel cells mixing dates and strings).
    if non_num_native_date_count > 0:
        return ColumnDetectionResult(
            inferred_type="mixed",
            suggested_role="unknown",
            role_reason="Column mixes date values with other value types.",
            date_values=date_parsed,
            date_failed_count=date_failed_count,
            date_failed_samples=date_failed_samples,
            mixed_types_detected=True,
        )

    # 4. String-based classification: identifier vs categorical vs text.
    str_values = [str(v).strip() for v in non_missing]
    avg_len = sum(len(s) for s in str_values) / len(str_values)
    avg_words = sum(len(s.split()) for s in str_values) / len(str_values)
    has_spaces_ratio = sum(1 for s in str_values if " " in s) / len(str_values)

    if _is_identifier_name(column_name) and (
        unique_ratio >= 0.7 or (has_spaces_ratio < 0.1 and avg_len <= 40)
    ):
        role, reason = _suggest_role(column_name, "identifier", unique_ratio, non_missing_count, [], False)
        return ColumnDetectionResult(
            inferred_type="identifier",
            suggested_role=role,
            role_reason=reason,
        )

    if unique_ratio >= 0.95 and non_missing_count >= 20 and has_spaces_ratio < 0.05 and avg_len <= 36:
        role, reason = _suggest_role(column_name, "identifier", unique_ratio, non_missing_count, [], False)
        return ColumnDetectionResult(
            inferred_type="identifier",
            suggested_role=role,
            role_reason=reason,
        )

    if unique_count <= 50 and (unique_ratio <= 0.5 or non_missing_count <= 20) and avg_len <= 60:
        role, reason = _suggest_role(column_name, "categorical", unique_ratio, non_missing_count, [], False)
        return ColumnDetectionResult(
            inferred_type="categorical",
            suggested_role=role,
            role_reason=reason,
        )

    lower_name, parts = _tokenize_name(column_name)
    if (
        _has_name_token(lower_name, parts, _DIMENSION_NAME_TOKENS)
        and not _has_name_token(lower_name, parts, _TEXT_NAME_TOKENS)
        and avg_len <= 60
        and avg_words <= 5
    ):
        role, reason = _suggest_role(column_name, "categorical", unique_ratio, non_missing_count, [], False)
        return ColumnDetectionResult(
            inferred_type="categorical",
            suggested_role=role,
            role_reason=reason,
        )

    role, reason = _suggest_role(column_name, "text", unique_ratio, non_missing_count, [], False)
    return ColumnDetectionResult(
        inferred_type="text",
        suggested_role=role,
        role_reason=reason,
    )
