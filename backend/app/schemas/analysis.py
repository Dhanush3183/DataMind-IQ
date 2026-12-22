"""Pydantic request and response schemas for Phase 3 exploratory & BI analytics."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.dataset import ColumnRole, InferredColumnType
from app.utils.serialization import JsonScalar

AggregationMethod = Literal["sum", "mean", "median", "count"]
TimeGranularity = Literal["daily", "weekly", "monthly", "quarterly", "yearly"]
CorrelationMethod = Literal["pearson", "spearman"]
AnomalyMethod = Literal["iqr", "mad"]
CorrelationStrength = Literal["very_weak", "weak", "moderate", "strong", "very_strong"]
TrendDirection = Literal["upward", "downward", "flat", "insufficient_data"]
InsightImportance = Literal["high", "medium", "low"]


class AnalysisConfigRequest(BaseModel):
    """User-configurable parameters validated against the actual uploaded dataset."""

    date_column: str | None = None
    primary_metric: str | None = None
    secondary_metric: str | None = None
    quantity_column: str | None = None
    identifier_column: str | None = None
    group_by: str | None = None
    secondary_group_by: str | None = None
    aggregation: AggregationMethod = "sum"
    time_granularity: TimeGranularity | None = None
    top_n_categories: int = Field(default=10, ge=3, le=15)
    correlation_method: CorrelationMethod = "pearson"
    correlation_columns: list[str] | None = None
    anomaly_method: AnomalyMethod = "iqr"
    anomaly_column: str | None = None
    currency: str | None = Field(default=None, max_length=10)


class AnalysisDatasetInfo(BaseModel):
    filename: str
    file_type: Literal["csv", "xlsx"]
    row_count: int
    column_count: int
    sheet_name: str | None = None


class AnalysisMetadata(BaseModel):
    analysis_type: Literal["exploratory_and_business_analysis"] = "exploratory_and_business_analysis"
    dataset_mode: Literal["sales_transactional", "general_business"]
    mode_reason: str
    currency: str | None = None
    currency_source: Literal["detected", "user_selected", "none"] = "none"
    generated_sections: list[str] = Field(default_factory=list)
    resolved_config: dict[str, JsonScalar | list[str]] = Field(default_factory=dict)
    limitations: list[str] = Field(default_factory=list)


class DatasetLevelSummary(BaseModel):
    total_rows: int
    total_columns: int
    numeric_column_count: int
    categorical_column_count: int
    date_column_count: int
    text_column_count: int
    boolean_column_count: int
    identifier_column_count: int
    mixed_column_count: int
    empty_column_count: int
    missing_cell_count: int
    duplicate_row_count: int
    unique_record_count: int
    completeness_percentage: float | None = None
    total_numeric_values: int


class HistogramBin(BaseModel):
    label: str
    start: float
    end: float
    count: int


class NumericDescriptiveStat(BaseModel):
    column: str
    role: ColumnRole
    count: int
    missing_count: int
    excluded_non_numeric_count: int
    stored_as_string: bool
    is_constant: bool
    mean: float | None = None
    median: float | None = None
    std_dev: float | None = None
    variance: float | None = None
    minimum: float | None = None
    maximum: float | None = None
    q1: float | None = None
    q3: float | None = None
    iqr: float | None = None
    skewness: float | None = None
    histogram: list[HistogramBin] = Field(default_factory=list)


class CategoryFrequencyEntry(BaseModel):
    label: str
    count: int
    percentage: float


class CategoricalDescriptiveStat(BaseModel):
    column: str
    role: ColumnRole
    non_null_count: int
    missing_count: int
    unique_count: int
    most_frequent_value: str | None = None
    most_frequent_count: int = 0
    most_frequent_percentage: float | None = None
    top_categories: list[CategoryFrequencyEntry] = Field(default_factory=list)
    other_count: int = 0
    least_frequent_categories: list[CategoryFrequencyEntry] = Field(default_factory=list)
    high_cardinality_warning: bool = False


class DatePeriodCount(BaseModel):
    period: str
    count: int


class DateDescriptiveStat(BaseModel):
    column: str
    valid_count: int
    invalid_count: int
    missing_count: int
    distinct_dates: int
    earliest_date: str | None = None
    latest_date: str | None = None
    span_days: int | None = None
    format_ambiguous: bool = False
    period_distribution: list[DatePeriodCount] = Field(default_factory=list)


class DescriptiveStatisticsSection(BaseModel):
    numeric: list[NumericDescriptiveStat] = Field(default_factory=list)
    categorical: list[CategoricalDescriptiveStat] = Field(default_factory=list)
    dates: list[DateDescriptiveStat] = Field(default_factory=list)


class KPICardItem(BaseModel):
    id: str
    name: str
    category: Literal["generic", "sales"]
    value: float | str | None = None
    unit: str | None = None
    format_hint: Literal["number", "currency", "percentage", "text", "date_range"] = "number"
    comparison_label: str | None = None
    comparison_change_pct: float | None = None
    comparison_is_partial: bool = False
    explanation: str
    data_coverage: str | None = None


class AutomatedInsight(BaseModel):
    id: str
    title: str
    description: str
    category: Literal[
        "growth",
        "concentration",
        "correlation",
        "anomaly",
        "data_quality",
        "distribution",
        "trend",
    ]
    importance: InsightImportance
    columns: list[str] = Field(default_factory=list)
    evidence: dict[str, JsonScalar] = Field(default_factory=dict)
    suggested_investigation: str


class AnalysisOverviewSection(BaseModel):
    summary: DatasetLevelSummary
    kpis: list[KPICardItem] = Field(default_factory=list)
    descriptive_statistics: DescriptiveStatisticsSection
    insights: list[AutomatedInsight] = Field(default_factory=list)


class DimensionRankingItem(BaseModel):
    label: str
    value: float
    count: int
    average: float | None = None
    units: float | None = None
    contribution_percentage: float | None = None


class DimensionPerformanceBlock(BaseModel):
    title: str
    dimension: str
    metric: str
    total_categories: int
    top_items: list[DimensionRankingItem] = Field(default_factory=list)
    bottom_items: list[DimensionRankingItem] = Field(default_factory=list)
    note: str | None = None


class PeriodComparisonBlock(BaseModel):
    enabled: bool
    granularity: TimeGranularity | None = None
    current_period: str | None = None
    previous_period: str | None = None
    current_value: float | None = None
    previous_value: float | None = None
    absolute_change: float | None = None
    percentage_change: float | None = None
    is_partial: bool = False
    note: str | None = None


class BusinessAnalysisSection(BaseModel):
    enabled: bool
    reason: str | None = None
    primary_metric: str | None = None
    grouping_column: str | None = None
    secondary_grouping_column: str | None = None
    product_performance: DimensionPerformanceBlock | None = None
    regional_performance: DimensionPerformanceBlock | None = None
    category_performance: DimensionPerformanceBlock | None = None
    primary_dimension_performance: DimensionPerformanceBlock | None = None
    period_comparison: PeriodComparisonBlock | None = None
    excluded_records_note: str | None = None


class TrendPoint(BaseModel):
    period: str
    value: float | None = None
    count: int = 0
    is_missing_period: bool = False
    is_partial_period: bool = False
    is_anomaly: bool = False


class TrendSummary(BaseModel):
    first_period: str | None = None
    first_value: float | None = None
    last_period: str | None = None
    last_value: float | None = None
    absolute_change: float | None = None
    percentage_change: float | None = None
    highest_period: str | None = None
    highest_value: float | None = None
    lowest_period: str | None = None
    lowest_value: float | None = None
    average_period_value: float | None = None
    valid_period_count: int = 0
    missing_period_count: int = 0
    trend_direction: TrendDirection = "insufficient_data"
    declining_periods_count: int = 0
    pop_label: str | None = None
    pop_change_pct: float | None = None
    pop_note: str | None = None


class TrendAnalysisSection(BaseModel):
    enabled: bool
    reason: str | None = None
    date_column: str | None = None
    metric: str | None = None
    aggregation: AggregationMethod = "sum"
    granularity: TimeGranularity | None = None
    available_granularities: list[TimeGranularity] = Field(default_factory=list)
    available_date_columns: list[str] = Field(default_factory=list)
    data: list[TrendPoint] = Field(default_factory=list)
    downsampled: bool = False
    summary: TrendSummary | None = None
    historical_anomalies_count: int = 0
    excluded_rows_note: str | None = None
    ambiguity_warning: str | None = None


class CategoryRankingRow(BaseModel):
    rank: int
    label: str
    total: float | None = None
    average: float | None = None
    median: float | None = None
    count: int
    metric_value: float
    contribution_percentage: float | None = None


class CategoryAnalysisSection(BaseModel):
    enabled: bool
    reason: str | None = None
    dimension: str | None = None
    metric: str | None = None
    aggregation: AggregationMethod = "sum"
    top_n: int = 10
    total_categories: int = 0
    high_cardinality_warning: bool = False
    missing_category_count: int = 0
    missing_category_metric_total: float | None = None
    top_categories: list[CategoryRankingRow] = Field(default_factory=list)
    bottom_categories: list[CategoryRankingRow] = Field(default_factory=list)
    chart_categories: list[CategoryRankingRow] = Field(default_factory=list)
    other_bucket_value: float | None = None
    other_bucket_count: int = 0
    available_dimensions: list[str] = Field(default_factory=list)
    available_metrics: list[str] = Field(default_factory=list)
    note: str | None = None


class CorrelationPair(BaseModel):
    column_a: str
    column_b: str
    coefficient: float
    pair_count: int
    direction: Literal["positive", "negative", "none"]
    strength: CorrelationStrength


class ExcludedCorrelationColumn(BaseModel):
    column: str
    reason: str


class CorrelationAnalysisSection(BaseModel):
    enabled: bool
    reason: str | None = None
    method: CorrelationMethod = "pearson"
    columns: list[str] = Field(default_factory=list)
    available_columns: list[str] = Field(default_factory=list)
    excluded_columns: list[ExcludedCorrelationColumn] = Field(default_factory=list)
    matrix: list[list[float | None]] = Field(default_factory=list)
    sample_counts: list[list[int]] = Field(default_factory=list)
    pairs: list[CorrelationPair] = Field(default_factory=list)
    strongest_positive: CorrelationPair | None = None
    strongest_negative: CorrelationPair | None = None
    caveat: str = "Correlation indicates statistical association, not proof of causation."
    thresholds_note: str = (
        "|r| < 0.10 very weak, 0.10–0.29 weak, 0.30–0.49 moderate, "
        "0.50–0.79 strong, ≥ 0.80 very strong."
    )


class AnomalyRecordSample(BaseModel):
    row_number: int
    value: float
    direction: Literal["high", "low"]
    score: float | None = None
    context: dict[str, JsonScalar] = Field(default_factory=dict)


class ColumnAnomalyResult(BaseModel):
    column: str
    enabled: bool
    reason: str | None = None
    method: AnomalyMethod
    observations_examined: int = 0
    outlier_count: int = 0
    outlier_percentage: float | None = None
    lower_bound: float | None = None
    upper_bound: float | None = None
    q1: float | None = None
    q3: float | None = None
    iqr: float | None = None
    median: float | None = None
    mad: float | None = None
    z_threshold: float | None = None
    sampled_values: list[float] = Field(default_factory=list)
    outlier_values_high: list[float] = Field(default_factory=list)
    outlier_values_low: list[float] = Field(default_factory=list)
    samples: list[AnomalyRecordSample] = Field(default_factory=list)
    method_note: str = ""


class AnomalyAnalysisSection(BaseModel):
    enabled: bool
    reason: str | None = None
    method: AnomalyMethod = "iqr"
    selected_column: str | None = None
    available_columns: list[str] = Field(default_factory=list)
    results: list[ColumnAnomalyResult] = Field(default_factory=list)
    disclaimer: str = (
        "Statistical outliers are unusual observations relative to the dataset distribution. "
        "They are not automatically errors, fraud, or business risk."
    )


class CandidateColumnOption(BaseModel):
    name: str
    inferred_type: InferredColumnType
    role: ColumnRole


class AnalysisOptionsSummary(BaseModel):
    date_columns: list[CandidateColumnOption] = Field(default_factory=list)
    numeric_columns: list[CandidateColumnOption] = Field(default_factory=list)
    dimension_columns: list[CandidateColumnOption] = Field(default_factory=list)
    identifier_columns: list[CandidateColumnOption] = Field(default_factory=list)


class AnalysisRunResponse(BaseModel):
    status: Literal["success"] = "success"
    dataset: AnalysisDatasetInfo
    analysis_metadata: AnalysisMetadata
    options: AnalysisOptionsSummary
    overview: AnalysisOverviewSection
    business_analysis: BusinessAnalysisSection
    trends: TrendAnalysisSection
    categories: CategoryAnalysisSection
    correlations: CorrelationAnalysisSection
    anomalies: AnomalyAnalysisSection
