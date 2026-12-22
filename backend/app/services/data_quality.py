"""Deterministic, rule-based data-quality analysis and recommendations."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

import pandas as pd

from app.schemas.dataset import (
    ColumnProfile,
    DataQualityReport,
    DuplicateIdentifierSummary,
    MissingValueItem,
    QualityRecommendation,
    QualityStatus,
    QualityWarning,
    TextInconsistencyItem,
    TypeConsistencyIssue,
)
from app.services.column_detector import ColumnDetectionResult
from app.services.dataset_types import LoadedDataset
from app.utils.serialization import is_missing_cell, to_json_scalar

_SENTINEL_TOKENS = {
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


def _row_duplicate_key(row: tuple[Any, ...]) -> tuple[tuple[str, Any], ...]:
    """Build a type-safe canonical key so booleans and ints aren't conflated."""
    key_parts: list[tuple[str, Any]] = []
    for value in row:
        if is_missing_cell(value):
            key_parts.append(("null", None))
        elif isinstance(value, bool):
            key_parts.append(("bool", value))
        elif isinstance(value, (int, float)):
            key_parts.append(("num", float(value)))
        elif isinstance(value, str):
            key_parts.append(("str", value))
        else:
            key_parts.append(("obj", to_json_scalar(value)))
    return tuple(key_parts)


def count_duplicate_rows(df: pd.DataFrame) -> int:
    """Count exact duplicate rows (keep-first convention, without mutating df)."""
    if len(df) == 0 or len(df.columns) == 0:
        return 0
    seen: set[tuple[tuple[str, Any], ...]] = set()
    duplicates = 0
    for row in df.itertuples(index=False, name=None):
        key = _row_duplicate_key(row)
        if key in seen:
            duplicates += 1
        else:
            seen.add(key)
    return duplicates


def find_empty_rows(df: pd.DataFrame, sample_limit: int = 10) -> tuple[int, list[int]]:
    """Return total count and up to ``sample_limit`` 1-based empty row numbers."""
    if len(df) == 0 or len(df.columns) == 0:
        return 0, []
    count = 0
    sample: list[int] = []
    for idx, row in enumerate(df.itertuples(index=False, name=None), start=1):
        if all(is_missing_cell(cell) for cell in row):
            count += 1
            if len(sample) < sample_limit:
                sample.append(idx)
    return count, sample


def missing_status_for_percentage(
    missing_percentage: float | None,
    has_non_missing: bool,
) -> QualityStatus:
    if not has_non_missing or missing_percentage is None:
        return "not_applicable"
    if missing_percentage >= 20.0:
        return "needs_review"
    if missing_percentage > 0.0:
        return "warning"
    return "good"


def analyze_data_quality(
    dataset: LoadedDataset,
    column_profiles: list[ColumnProfile],
    detections: list[ColumnDetectionResult],
    duplicate_row_count: int,
    completeness_percentage: float | None,
) -> DataQualityReport:
    """Run deterministic missingness, duplicate, type, structure, and text diagnostics."""
    df = dataset.dataframe
    row_count = int(len(df))

    empty_row_count, empty_row_sample = find_empty_rows(df)
    empty_column_names = [col.name for col in column_profiles if col.inferred_type == "empty"]
    duplicate_column_names: list[str] = []
    for header in dataset.headers:
        if header.is_duplicate_header:
            base = header.original_name.strip()
            if base and base not in duplicate_column_names:
                duplicate_column_names.append(base)
    empty_header_count = sum(1 for h in dataset.headers if h.is_empty_header)

    missing_items: list[MissingValueItem] = []
    duplicate_identifiers: list[DuplicateIdentifierSummary] = []
    type_issues: list[TypeConsistencyIssue] = []
    text_inconsistencies: list[TextInconsistencyItem] = []
    warnings: list[QualityWarning] = []
    recommendations: list[QualityRecommendation] = []

    # Completeness status
    if row_count == 0 or completeness_percentage is None:
        completeness_status: QualityStatus = "not_applicable"
    elif completeness_percentage < 80.0:
        completeness_status = "needs_review"
    elif completeness_percentage < 100.0:
        completeness_status = "warning"
    else:
        completeness_status = "good"

    # Duplicate status
    if row_count == 0:
        duplicate_status: QualityStatus = "not_applicable"
    elif duplicate_row_count == 0:
        duplicate_status = "good"
    elif (duplicate_row_count / row_count) >= 0.05:
        duplicate_status = "needs_review"
    else:
        duplicate_status = "warning"

    # Header warnings & recommendations
    if empty_header_count > 0:
        msg = f"{empty_header_count} column(s) had empty headers and were given placeholder names."
        warnings.append(
            QualityWarning(code="EMPTY_HEADERS", severity="warning", message=msg)
        )
        recommendations.append(
            QualityRecommendation(
                category="headers",
                severity="warning",
                title="Assign clear column headers",
                message="Rename empty header columns in the source file so downstream analysis labels are meaningful.",
                evidence=msg,
            )
        )

    if duplicate_column_names:
        joined = ", ".join(duplicate_column_names[:5])
        msg = f"Duplicate column header(s) detected: {joined}."
        warnings.append(
            QualityWarning(code="DUPLICATE_HEADERS", severity="warning", message=msg)
        )
        recommendations.append(
            QualityRecommendation(
                category="headers",
                severity="warning",
                title="Deduplicate column names",
                message="Rename duplicate column headers in the source file to prevent ambiguity in KPIs or filtering.",
                evidence=msg,
            )
        )

    # Empty structure recommendations
    if empty_row_count > 0:
        msg = f"{empty_row_count} completely empty row(s) detected."
        warnings.append(QualityWarning(code="EMPTY_ROWS", severity="warning", message=msg))
        recommendations.append(
            QualityRecommendation(
                category="empty_structure",
                severity="warning",
                title="Review completely empty rows",
                message="Confirm whether blank rows are formatting separators before analysis.",
                evidence=f"Sample row numbers: {', '.join(str(n) for n in empty_row_sample)}.",
            )
        )

    if empty_column_names:
        msg = f"{len(empty_column_names)} completely empty column(s): {', '.join(empty_column_names[:5])}."
        warnings.append(QualityWarning(code="EMPTY_COLUMNS", severity="warning", message=msg))
        recommendations.append(
            QualityRecommendation(
                category="empty_structure",
                severity="warning",
                title="Review empty columns",
                message="Empty columns carry no information and can be marked as Ignore or removed from the source file.",
                evidence=msg,
            )
        )

    # Duplicate rows recommendation
    if duplicate_row_count > 0 and row_count > 0:
        dup_pct = round(duplicate_row_count / row_count * 100, 2)
        sev = "needs_review" if dup_pct >= 5.0 else "warning"
        warnings.append(
            QualityWarning(
                code="DUPLICATE_ROWS",
                severity=sev,
                message=f"{duplicate_row_count:,} duplicate row(s) ({dup_pct}%) identified.",
            )
        )
        recommendations.append(
            QualityRecommendation(
                category="duplicates",
                severity=sev,
                title="Review duplicate records",
                message="Review repeated rows before calculating totals or averages to ensure transactions are not double-counted.",
                evidence=f"{duplicate_row_count:,} of {row_count:,} rows ({dup_pct}%) match an earlier row exactly.",
            )
        )

    # Per-column missing, duplicate ID, type, and text checks
    for col, det in zip(column_profiles, detections):
        series = df.iloc[:, col.index]

        miss_status = (
            "not_applicable"
            if row_count == 0
            else (
                "needs_review"
                if (col.missing_percentage or 0.0) >= 20.0
                else ("warning" if col.missing_count > 0 else "good")
            )
        )
        missing_items.append(
            MissingValueItem(
                column=col.name,
                missing_count=col.missing_count,
                null_count=col.null_count,
                empty_string_count=col.empty_string_count,
                whitespace_only_count=col.whitespace_only_count,
                missing_percentage=col.missing_percentage,
                status=miss_status,
            )
        )

        if col.missing_count > 0 and row_count > 0 and col.inferred_type != "empty":
            pct = col.missing_percentage or 0.0
            sev = "needs_review" if pct >= 20.0 else "warning"
            if pct >= 5.0 or col.suggested_role in {"date", "measure", "identifier"}:
                recommendations.append(
                    QualityRecommendation(
                        category="missing_values",
                        severity=sev,
                        column=col.name,
                        title=f"Review missing values in '{col.name}'",
                        message=(
                            f"'{col.name}' contains {col.missing_count:,} missing value(s) "
                            f"({pct}%). Review these records before running aggregations."
                        ),
                        evidence=(
                            f"Null: {col.null_count:,}, Empty string: {col.empty_string_count:,}, "
                            f"Whitespace-only: {col.whitespace_only_count:,}."
                        ),
                    )
                )
            if col.missing_count > 0:
                col.warnings.append(f"Contains {col.missing_count:,} missing value(s) ({pct}%).")

        # Duplicate values inside identifier-like columns
        if col.suggested_role == "identifier" and col.non_null_count > 0:
            dup_id_count = col.non_null_count - col.unique_count
            if dup_id_count > 0:
                duplicate_identifiers.append(
                    DuplicateIdentifierSummary(
                        column=col.name,
                        non_null_count=col.non_null_count,
                        unique_count=col.unique_count,
                        duplicate_value_count=dup_id_count,
                    )
                )
                msg = (
                    f"Identifier-like column '{col.name}' has {dup_id_count:,} repeated "
                    f"non-empty value(s)."
                )
                col.warnings.append(msg)
                warnings.append(
                    QualityWarning(
                        code="DUPLICATE_IDENTIFIER",
                        severity="warning",
                        column=col.name,
                        message=msg,
                    )
                )
                recommendations.append(
                    QualityRecommendation(
                        category="duplicates",
                        severity="warning",
                        column=col.name,
                        title=f"Verify repeated IDs in '{col.name}'",
                        message="Repeated identifier values can be expected for multi-line orders or may indicate duplicate entities.",
                        evidence=f"{col.unique_count:,} unique values across {col.non_null_count:,} non-empty rows.",
                    )
                )

        # Recommend confirming numeric ID columns aren't summed as measures.
        if col.suggested_role == "identifier" and det.numeric_values:
            recommendations.append(
                QualityRecommendation(
                    category="column_roles",
                    severity="info",
                    column=col.name,
                    title=f"'{col.name}' looks like an identifier",
                    message=(
                        f"'{col.name}' appears to be an identifier rather than a numerical "
                        "business measure. Confirm its role mapping before analysis."
                    ),
                    evidence=col.role_reason,
                )
            )

        # Type consistency issues
        if det.stored_as_string_numeric and col.inferred_type in {"numeric", "identifier"}:
            msg = (
                f"'{col.name}' stores numeric-looking values as text. Temporary parsing succeeded "
                f"for {len(det.numeric_values):,} of {col.non_null_count:,} non-empty values."
            )
            type_issues.append(
                TypeConsistencyIssue(
                    column=col.name,
                    issue_type="numeric_stored_as_string",
                    severity="warning",
                    message=msg,
                    affected_count=len(det.numeric_values),
                )
            )
            col.warnings.append("Numeric-looking values are stored as text.")
            warnings.append(
                QualityWarning(
                    code="NUMERIC_AS_STRING",
                    severity="warning",
                    column=col.name,
                    message=msg,
                )
            )

        if det.stored_as_string_date and col.inferred_type == "datetime":
            msg = f"'{col.name}' stores date-like values as text."
            type_issues.append(
                TypeConsistencyIssue(
                    column=col.name,
                    issue_type="date_stored_as_string",
                    severity="info",
                    message=msg,
                    affected_count=len(det.date_values),
                )
            )

        if det.date_format_ambiguous:
            msg = (
                f"Date values in '{col.name}' are ambiguous (DD/MM vs MM/DD cannot be determined "
                "from the data alone)."
            )
            type_issues.append(
                TypeConsistencyIssue(
                    column=col.name,
                    issue_type="ambiguous_date_format",
                    severity="warning",
                    message=msg,
                    affected_count=len(det.date_values),
                )
            )
            col.warnings.append(msg)
            warnings.append(
                QualityWarning(
                    code="AMBIGUOUS_DATE_FORMAT",
                    severity="warning",
                    column=col.name,
                    message=msg,
                )
            )
            recommendations.append(
                QualityRecommendation(
                    category="data_types",
                    severity="warning",
                    column=col.name,
                    title=f"Confirm date order in '{col.name}'",
                    message="Standardize ambiguous slash/dash dates to ISO format (YYYY-MM-DD) to avoid day/month swaps.",
                    evidence=msg,
                )
            )

        if det.date_format_conflict:
            msg = f"'{col.name}' appears to mix DD/MM/YYYY and MM/DD/YYYY date orders."
            type_issues.append(
                TypeConsistencyIssue(
                    column=col.name,
                    issue_type="invalid_date_values",
                    severity="needs_review",
                    message=msg,
                    affected_count=det.date_failed_count,
                    sample_values=det.date_failed_samples,
                )
            )
            col.warnings.append(msg)
            warnings.append(
                QualityWarning(
                    code="CONFLICTING_DATE_FORMATS",
                    severity="needs_review",
                    column=col.name,
                    message=msg,
                )
            )

        if col.inferred_type == "mixed":
            samples = det.numeric_failed_samples or det.date_failed_samples
            affected = det.numeric_failed_count if det.numeric_values else det.date_failed_count
            msg = f"'{col.name}' contains mixed data types or inconsistent formatting."
            type_issues.append(
                TypeConsistencyIssue(
                    column=col.name,
                    issue_type="mixed_types",
                    severity="needs_review",
                    message=msg,
                    affected_count=affected,
                    sample_values=samples,
                )
            )
            col.warnings.append(msg)
            warnings.append(
                QualityWarning(
                    code="MIXED_TYPES",
                    severity="needs_review",
                    column=col.name,
                    message=msg,
                )
            )
            recommendations.append(
                QualityRecommendation(
                    category="data_types",
                    severity="needs_review",
                    column=col.name,
                    title=f"Standardize mixed values in '{col.name}'",
                    message=f"'{col.name}' mixes incompatible value types. Review problematic entries before analysis.",
                    evidence=(
                        f"Example unparsed values: {', '.join(str(s) for s in samples[:3])}."
                        if samples
                        else msg
                    ),
                )
            )
        else:
            if det.numeric_values and det.numeric_failed_count > 0:
                msg = (
                    f"{det.numeric_failed_count:,} non-empty value(s) in '{col.name}' could not "
                    "be parsed as numbers."
                )
                type_issues.append(
                    TypeConsistencyIssue(
                        column=col.name,
                        issue_type="invalid_numeric_values",
                        severity="warning",
                        message=msg,
                        affected_count=det.numeric_failed_count,
                        sample_values=det.numeric_failed_samples,
                    )
                )
                col.warnings.append(msg)
                warnings.append(
                    QualityWarning(
                        code="INVALID_NUMERIC_VALUES",
                        severity="warning",
                        column=col.name,
                        message=msg,
                    )
                )

            if det.date_values and det.date_failed_count > 0:
                msg = (
                    f"{det.date_failed_count:,} non-empty value(s) in '{col.name}' could not "
                    "be interpreted consistently as dates."
                )
                type_issues.append(
                    TypeConsistencyIssue(
                        column=col.name,
                        issue_type="invalid_date_values",
                        severity="warning",
                        message=msg,
                        affected_count=det.date_failed_count,
                        sample_values=det.date_failed_samples,
                    )
                )
                col.warnings.append(msg)
                warnings.append(
                    QualityWarning(
                        code="INVALID_DATE_VALUES",
                        severity="warning",
                        column=col.name,
                        message=msg,
                    )
                )
                recommendations.append(
                    QualityRecommendation(
                        category="data_types",
                        severity="warning",
                        column=col.name,
                        title=f"Check unparsed dates in '{col.name}'",
                        message=msg,
                        evidence=(
                            f"Sample values: {', '.join(str(s) for s in det.date_failed_samples[:3])}."
                            if det.date_failed_samples
                            else msg
                        ),
                    )
                )

        # Text consistency diagnostics (strings only; never mutate raw values)
        if col.inferred_type in {"categorical", "text", "identifier"} or det.stored_as_string_numeric:
            non_missing_strs = [v for v in series.tolist() if not is_missing_cell(v) and isinstance(v, str)]
            if non_missing_strs:
                # 1. Leading / trailing whitespace
                ws_values = [v for v in non_missing_strs if v != v.strip()]
                if ws_values:
                    unique_ws = list(dict.fromkeys(ws_values))[:3]
                    msg = (
                        f"{len(ws_values):,} value(s) in '{col.name}' contain leading or "
                        "trailing whitespace."
                    )
                    text_inconsistencies.append(
                        TextInconsistencyItem(
                            column=col.name,
                            issue_type="leading_trailing_whitespace",
                            severity="warning",
                            message=msg,
                            affected_count=len(ws_values),
                            examples=[repr(s) for s in unique_ws],
                        )
                    )
                    col.warnings.append(msg)

                # 2. Sentinel missing markers (e.g., "N/A", "null", "#N/A")
                sentinel_hits = [v for v in non_missing_strs if v.strip().lower() in _SENTINEL_TOKENS]
                if sentinel_hits:
                    unique_sentinels = list(dict.fromkeys(v.strip() for v in sentinel_hits))[:4]
                    msg = (
                        f"{len(sentinel_hits):,} value(s) in '{col.name}' look like placeholder "
                        "missing markers (not counted as blank)."
                    )
                    text_inconsistencies.append(
                        TextInconsistencyItem(
                            column=col.name,
                            issue_type="sentinel_missing_markers",
                            severity="warning",
                            message=msg,
                            affected_count=len(sentinel_hits),
                            examples=unique_sentinels,
                        )
                    )
                    col.warnings.append(msg)

                # 3. Potential capitalization / whitespace category variants
                if col.inferred_type == "categorical":
                    variant_groups: dict[str, set[str]] = defaultdict(set)
                    for val in non_missing_strs:
                        canonical = " ".join(val.strip().lower().split())
                        if canonical:
                            variant_groups[canonical].add(val)

                    inconsistent_groups = [
                        sorted(variants)
                        for variants in variant_groups.values()
                        if len(variants) > 1
                    ]
                    if inconsistent_groups:
                        sample_group = inconsistent_groups[0][:4]
                        msg = (
                            f"'{col.name}' has {len(inconsistent_groups)} category group(s) "
                            "differing only by capitalization or extra whitespace."
                        )
                        text_inconsistencies.append(
                            TextInconsistencyItem(
                                column=col.name,
                                issue_type="inconsistent_capitalization",
                                severity="warning",
                                message=msg,
                                affected_count=len(inconsistent_groups),
                                examples=[", ".join(repr(x) for x in sample_group)],
                            )
                        )
                        col.warnings.append(msg)
                        recommendations.append(
                            QualityRecommendation(
                                category="text_consistency",
                                severity="warning",
                                column=col.name,
                                title=f"Normalize category labels in '{col.name}'",
                                message="Some category values appear to differ only by whitespace or capitalization, which could split grouped totals.",
                                evidence=f"Example variants: {', '.join(repr(x) for x in sample_group)}.",
                            )
                        )

                    # 4. High-cardinality categorical check
                    if col.unique_count > 50 and col.non_null_count > 0:
                        msg = (
                            f"Categorical column '{col.name}' has {col.unique_count:,} distinct "
                            "values (high cardinality)."
                        )
                        text_inconsistencies.append(
                            TextInconsistencyItem(
                                column=col.name,
                                issue_type="high_cardinality_categorical",
                                severity="info",
                                message=msg,
                                affected_count=col.unique_count,
                                examples=[
                                    str(v)
                                    for v, _ in Counter(v.strip() for v in non_missing_strs).most_common(3)
                                ],
                            )
                        )

        # Finalize column status deterministically
        if col.inferred_type == "empty" or row_count == 0:
            col.status = "not_applicable"
        elif (
            col.inferred_type == "mixed"
            or (col.missing_percentage or 0.0) >= 20.0
            or det.date_format_conflict
            or (
                col.non_null_count > 0
                and (det.numeric_failed_count / col.non_null_count >= 0.1 if det.numeric_values else False)
            )
            or (
                col.non_null_count > 0
                and (det.date_failed_count / col.non_null_count >= 0.1 if det.date_values else False)
            )
        ):
            col.status = "needs_review"
        elif col.missing_count > 0 or col.warnings or col.is_duplicate_header or col.is_empty_header:
            col.status = "warning"
        else:
            col.status = "good"

    # Sort recommendations so needs_review -> warning -> info.
    severity_rank = {"needs_review": 0, "warning": 1, "info": 2}
    recommendations.sort(key=lambda item: severity_rank[item.severity])

    return DataQualityReport(
        completeness_status=completeness_status,
        duplicate_status=duplicate_status,
        empty_row_count=empty_row_count,
        empty_row_numbers_sample=empty_row_sample,
        empty_column_count=len(empty_column_names),
        empty_column_names=empty_column_names,
        duplicate_column_names=duplicate_column_names,
        empty_header_count=empty_header_count,
        missing_values=missing_items,
        duplicate_identifiers=duplicate_identifiers,
        type_issues=type_issues,
        text_inconsistencies=text_inconsistencies,
        warnings=warnings,
        recommendations=recommendations,
    )
