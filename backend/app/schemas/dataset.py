"""Pydantic schemas for dataset ingestion, profiling, quality analysis, and preview."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.utils.serialization import JsonScalar

FileType = Literal["csv", "xlsx"]

InferredColumnType = Literal[
    "numeric",
    "categorical",
    "datetime",
    "boolean",
    "text",
    "identifier",
    "mixed",
    "empty",
]

ColumnRole = Literal[
    "date",
    "measure",
    "dimension",
    "identifier",
    "text",
    "ignore",
    "unknown",
]

QualityStatus = Literal["good", "warning", "needs_review", "not_applicable"]
RecommendationSeverity = Literal["info", "warning", "needs_review"]


class DatasetSummary(BaseModel):
    """High-level metadata describing the active processed dataset."""

    filename: str
    file_type: FileType
    file_size_bytes: int
    selected_sheet: str | None = None
    available_sheets: list[str] = Field(default_factory=list)
    row_count: int
    column_count: int
    encoding: str | None = None
    delimiter: str | None = None
    formulas_not_recalculated: bool = False
    notes: list[str] = Field(default_factory=list)


class DatasetOverviewMetrics(BaseModel):
    """Exact completeness and duplication metrics calculated from the dataset."""

    total_cells: int
    non_missing_cells: int
    missing_cells: int
    completeness_percentage: float | None = None
    duplicate_row_count: int
    duplicate_row_percentage: float | None = None


class NumericColumnStatistics(BaseModel):
    """Descriptive statistics applicable to numeric or numeric-like columns."""

    minimum: float | None = None
    maximum: float | None = None
    mean: float | None = None
    median: float | None = None
    standard_deviation: float | None = None
    parsed_count: int = 0
    failed_parse_count: int = 0
    stored_as_string: bool = False


class DateColumnStatistics(BaseModel):
    """Range and parsing diagnostics applicable to date-like columns."""

    earliest_date: str | None = None
    latest_date: str | None = None
    parsed_count: int = 0
    failed_parse_count: int = 0
    format_ambiguous: bool = False


class ValueFrequency(BaseModel):
    """Most frequent value summary for categorical/text/boolean columns."""

    value: JsonScalar
    count: int
    percentage: float


class ColumnProfile(BaseModel):
    """Complete profile metadata and diagnostics for a single column."""

    index: int
    name: str
    original_name: str
    is_empty_header: bool = False
    is_duplicate_header: bool = False
    pandas_dtype: str
    inferred_type: InferredColumnType
    suggested_role: ColumnRole
    role_reason: str
    non_null_count: int
    missing_count: int
    null_count: int
    empty_string_count: int
    whitespace_only_count: int
    missing_percentage: float | None = None
    unique_count: int
    status: QualityStatus
    sample_values: list[JsonScalar] = Field(default_factory=list)
    numeric_statistics: NumericColumnStatistics | None = None
    date_statistics: DateColumnStatistics | None = None
    top_values: list[ValueFrequency] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class MissingValueItem(BaseModel):
    """Column-wise missing value breakdown."""

    column: str
    missing_count: int
    null_count: int
    empty_string_count: int
    whitespace_only_count: int
    missing_percentage: float | None = None
    status: QualityStatus


class DuplicateIdentifierSummary(BaseModel):
    """Repeated value diagnostics for identifier-like columns."""

    column: str
    non_null_count: int
    unique_count: int
    duplicate_value_count: int


class TypeConsistencyIssue(BaseModel):
    """Detected type inconsistency or string-stored numeric/date column."""

    column: str
    issue_type: Literal[
        "numeric_stored_as_string",
        "date_stored_as_string",
        "mixed_types",
        "invalid_numeric_values",
        "invalid_date_values",
        "ambiguous_date_format",
    ]
    severity: RecommendationSeverity
    message: str
    affected_count: int = 0
    sample_values: list[JsonScalar] = Field(default_factory=list)


class TextInconsistencyItem(BaseModel):
    """Potential text formatting or capitalization inconsistency."""

    column: str
    issue_type: Literal[
        "leading_trailing_whitespace",
        "inconsistent_capitalization",
        "high_cardinality_categorical",
        "sentinel_missing_markers",
    ]
    severity: RecommendationSeverity
    message: str
    affected_count: int = 0
    examples: list[str] = Field(default_factory=list)


class QualityWarning(BaseModel):
    """Structured warning raised by deterministic data-quality rules."""

    code: str
    severity: RecommendationSeverity
    column: str | None = None
    message: str


class QualityRecommendation(BaseModel):
    """Rule-based cleaning or review recommendation grounded in evidence."""

    category: Literal[
        "missing_values",
        "duplicates",
        "headers",
        "data_types",
        "empty_structure",
        "text_consistency",
        "column_roles",
    ]
    severity: RecommendationSeverity
    column: str | None = None
    title: str
    message: str
    evidence: str


class DataQualityReport(BaseModel):
    """Comprehensive deterministic data-quality report for a dataset."""

    completeness_status: QualityStatus
    duplicate_status: QualityStatus
    empty_row_count: int
    empty_row_numbers_sample: list[int] = Field(default_factory=list)
    empty_column_count: int
    empty_column_names: list[str] = Field(default_factory=list)
    duplicate_column_names: list[str] = Field(default_factory=list)
    empty_header_count: int = 0
    missing_values: list[MissingValueItem] = Field(default_factory=list)
    duplicate_identifiers: list[DuplicateIdentifierSummary] = Field(default_factory=list)
    type_issues: list[TypeConsistencyIssue] = Field(default_factory=list)
    text_inconsistencies: list[TextInconsistencyItem] = Field(default_factory=list)
    warnings: list[QualityWarning] = Field(default_factory=list)
    recommendations: list[QualityRecommendation] = Field(default_factory=list)


class PreviewRow(BaseModel):
    """A single preview row indexed by its 1-based data row number."""

    row_number: int
    values: list[JsonScalar]


class DatasetPreview(BaseModel):
    """Paginated preview slice of the uploaded dataset."""

    columns: list[str]
    rows: list[PreviewRow]
    offset: int
    limit: int
    total_rows: int
    has_more: bool


class SheetSelectionRequiredResponse(BaseModel):
    """Returned when an uploaded XLSX workbook has multiple usable worksheets."""

    status: Literal["sheet_selection_required"] = "sheet_selection_required"
    filename: str
    file_size_bytes: int
    sheets: list[str]
    empty_sheets: list[str] = Field(default_factory=list)
    message: str


class DatasetProfileResponse(BaseModel):
    """Full response returned by POST /api/v1/dataset/profile when profiling completes."""

    status: Literal["ready"] = "ready"
    dataset: DatasetSummary
    overview: DatasetOverviewMetrics
    columns: list[ColumnProfile]
    quality: DataQualityReport
    preview: DatasetPreview


class DatasetPreviewResponse(BaseModel):
    """Response returned by POST /api/v1/dataset/preview."""

    status: Literal["ok"] = "ok"
    filename: str
    selected_sheet: str | None = None
    preview: DatasetPreview
