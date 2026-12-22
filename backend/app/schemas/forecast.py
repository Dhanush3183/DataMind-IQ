"""Pydantic request and response schemas for PredictIQ (Phase 4 forecasting & simulation)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.analysis import AggregationMethod, CandidateColumnOption
from app.utils.serialization import JsonScalar

ForecastFrequency = Literal["daily", "weekly", "monthly", "quarterly", "yearly"]
MissingPeriodPolicy = Literal["zero", "interpolate", "ffill", "strict"]
AnomalyPolicy = Literal["keep", "clip_iqr"]
SelectionMetric = Literal["wape", "mae"]
SuitabilityStatus = Literal[
    "suitable",
    "suitable_with_warnings",
    "limited_history",
    "insufficient_data",
    "unsupported",
]
ModelName = Literal[
    "naive",
    "seasonal_naive",
    "moving_average",
    "exponential_smoothing",
    "ridge",
    "hist_gradient_boosting",
]
TargetKind = Literal["demand", "revenue", "orders", "generic"]


class ForecastConfigRequest(BaseModel):
    """Validated user configuration submitted to forecast, simulate, and inventory endpoints."""

    date_column: str | None = None
    target_column: str | None = None
    aggregation: AggregationMethod = "sum"
    frequency: ForecastFrequency | None = None
    horizon: int | None = Field(default=None, ge=1, le=90)
    validation_horizon: int | None = Field(default=None, ge=1, le=30)
    moving_average_window: int = Field(default=3, ge=2, le=30)
    group_by: str | None = None
    selected_groups: list[str] | None = None
    missing_period_policy: MissingPeriodPolicy = "zero"
    confirm_missing_zero: bool = False
    anomaly_policy: AnomalyPolicy = "keep"
    non_negative_target: bool = True
    selection_metric: SelectionMetric = "wape"
    manual_model: ModelName | None = None
    currency: str | None = Field(default=None, max_length=10)


class ScenarioConfigRequest(BaseModel):
    """Transparent arithmetic scenario assumptions for What-if simulations."""

    adjustment_percentage: float = Field(default=0.0, ge=-50.0, le=100.0)
    price_adjustment_percentage: float | None = Field(default=None, ge=-50.0, le=100.0)
    quantity_column: str | None = None
    unit_price_column: str | None = None
    optimistic_pct: float = Field(default=20.0, ge=0.0, le=100.0)
    conservative_pct: float = Field(default=-15.0, ge=-50.0, le=0.0)


class ProductInventoryAssumption(BaseModel):
    """Optional user-provided in-memory inventory assumptions for a product/group."""

    group: str
    current_stock: float = Field(..., ge=0.0)
    lead_time_periods: float = Field(..., gt=0.0, le=365.0)
    safety_stock: float = Field(default=0.0, ge=0.0)
    reserved_stock: float = Field(default=0.0, ge=0.0)


class InventoryConfigRequest(BaseModel):
    """Inventory planning configuration using dataset columns or temporary session assumptions."""

    stock_column: str | None = None
    lead_time_column: str | None = None
    default_lead_time_periods: float | None = Field(default=None, gt=0.0, le=365.0)
    safety_stock: float = Field(default=0.0, ge=0.0)
    safety_stock_is_user_assumption: bool = True
    reserved_stock: float = Field(default=0.0, ge=0.0)
    product_assumptions: list[ProductInventoryAssumption] = Field(default_factory=list)


class ForecastDatasetInfo(BaseModel):
    filename: str
    file_type: Literal["csv", "xlsx"]
    row_count: int
    column_count: int
    sheet_name: str | None = None


class ForecastSuggestions(BaseModel):
    date_column: str | None = None
    target_column: str | None = None
    group_by: str | None = None
    quantity_column: str | None = None
    revenue_column: str | None = None
    unit_price_column: str | None = None
    stock_column: str | None = None
    lead_time_column: str | None = None
    date_columns: list[CandidateColumnOption] = Field(default_factory=list)
    numeric_columns: list[CandidateColumnOption] = Field(default_factory=list)
    dimension_columns: list[CandidateColumnOption] = Field(default_factory=list)
    available_groups: list[str] = Field(default_factory=list)


class ForecastMetadata(BaseModel):
    date_column: str | None = None
    target_column: str | None = None
    target_kind: TargetKind = "generic"
    aggregation: AggregationMethod = "sum"
    frequency: ForecastFrequency | None = None
    seasonal_period: int | None = None
    horizon: int | None = None
    validation_horizon: int | None = None
    history_start: str | None = None
    history_end: str | None = None
    forecast_start: str | None = None
    forecast_end: str | None = None
    missing_period_policy: MissingPeriodPolicy = "zero"
    anomaly_policy: AnomalyPolicy = "keep"
    non_negative_target: bool = True
    outliers_clipped_count: int = 0
    imputed_periods_count: int = 0
    validation_strategy: str = "none"
    validation_folds: int = 0
    currency: str | None = None
    warnings: list[str] = Field(default_factory=list)


class ForecastSuitability(BaseModel):
    status: SuitabilityStatus
    valid_observations: int
    observed_periods: int
    missing_periods: int
    duplicate_timestamps_aggregated: int = 0
    detected_frequency: ForecastFrequency | None = None
    has_variation: bool = False
    is_regular: bool = True
    reason: str | None = None
    warnings: list[str] = Field(default_factory=list)


class EvaluationMetrics(BaseModel):
    mae: float | None = None
    rmse: float | None = None
    wape: float | None = None
    smape: float | None = None
    mase: float | None = None
    residual_count: int = 0


class ModelComparisonEntry(BaseModel):
    model_id: ModelName
    display_name: str
    model_type: Literal["baseline", "statistical", "ml"]
    suitability_rule: str
    status: Literal["evaluated", "skipped", "failed"]
    skip_or_error_reason: str | None = None
    metrics: EvaluationMetrics | None = None
    runtime_ms: float | None = None
    parameters: dict[str, JsonScalar] = Field(default_factory=dict)
    selected: bool = False
    beats_baseline: bool | None = None


class SelectedModelInfo(BaseModel):
    model_id: ModelName
    display_name: str
    model_type: Literal["baseline", "statistical", "ml"]
    selection_reason: str
    selection_metric: SelectionMetric
    manual_override: bool = False
    parameters: dict[str, JsonScalar] = Field(default_factory=dict)
    metrics: EvaluationMetrics
    runtime_ms: float | None = None


class HistoricalSeriesPoint(BaseModel):
    timestamp: str
    value: float
    is_imputed: bool = False
    was_clipped: bool = False


class ForecastPayload(BaseModel):
    timestamps: list[str] = Field(default_factory=list)
    predictions: list[float] = Field(default_factory=list)
    lower_80: list[float | None] = Field(default_factory=list)
    upper_80: list[float | None] = Field(default_factory=list)
    lower_95: list[float | None] = Field(default_factory=list)
    upper_95: list[float | None] = Field(default_factory=list)
    interval_type: Literal["empirical_prediction_band", "unavailable"] = "unavailable"
    interval_note: str
    total_predicted: float | None = None
    average_predicted: float | None = None
    peak_period: str | None = None
    peak_value: float | None = None
    low_period: str | None = None
    low_value: float | None = None
    total_is_applicable: bool = True


class ValidationFoldPoint(BaseModel):
    fold: int
    timestamp: str
    actual: float
    predicted: float
    residual: float


class ValidationPayload(BaseModel):
    strategy: str
    folds: int
    validation_horizon: int
    metrics: EvaluationMetrics
    points: list[ValidationFoldPoint] = Field(default_factory=list)
    confidence_note: str


class FeatureImportanceItem(BaseModel):
    feature: str
    importance: float
    group: Literal["lag", "rolling", "calendar", "trend"]


class ExplainabilityPayload(BaseModel):
    model_id: ModelName
    display_name: str
    summary: str
    why_selected: list[str] = Field(default_factory=list)
    components: dict[str, JsonScalar] = Field(default_factory=dict)
    features_used: list[str] = Field(default_factory=list)
    feature_importance: list[FeatureImportanceItem] = Field(default_factory=list)
    importance_note: str | None = None
    limitations: list[str] = Field(default_factory=list)


class GroupForecastSummary(BaseModel):
    group: str
    eligible: bool
    reason: str | None = None
    historical_observations: int = 0
    historical_aggregate: float | None = None
    recent_period_average: float | None = None
    forecast_aggregate: float | None = None
    forecast_average: float | None = None
    trend_direction: Literal["upward", "downward", "flat", "unknown"] = "unknown"
    selected_model: ModelName | None = None
    selected_model_name: str | None = None
    validation_wape: float | None = None
    validation_mae: float | None = None
    timestamps: list[str] = Field(default_factory=list)
    historical_tail_timestamps: list[str] = Field(default_factory=list)
    historical_tail_values: list[float] = Field(default_factory=list)
    predictions: list[float] = Field(default_factory=list)


class GroupedForecastsPayload(BaseModel):
    enabled: bool
    group_by: str | None = None
    total_groups_found: int = 0
    evaluated_groups_count: int = 0
    excluded_groups_count: int = 0
    selection_note: str | None = None
    groups: list[GroupForecastSummary] = Field(default_factory=list)


class DemandFinding(BaseModel):
    title: str
    detail: str
    importance: Literal["high", "medium", "low"]


class DemandIntelligencePayload(BaseModel):
    enabled: bool
    target_kind: TargetKind
    reason: str | None = None
    recent_historical_avg: float | None = None
    forecast_avg: float | None = None
    change_vs_recent_pct: float | None = None
    variability_cv: float | None = None
    trend_direction: Literal["upward", "downward", "flat", "unknown"] = "unknown"
    peak_period: str | None = None
    peak_value: float | None = None
    low_period: str | None = None
    low_value: float | None = None
    findings: list[DemandFinding] = Field(default_factory=list)


class ForecastRunResponse(BaseModel):
    status: Literal["success", "unavailable"]
    dataset: ForecastDatasetInfo
    suggestions: ForecastSuggestions
    forecast_metadata: ForecastMetadata
    suitability: ForecastSuitability
    history: list[HistoricalSeriesPoint] = Field(default_factory=list)
    model_comparison: list[ModelComparisonEntry] = Field(default_factory=list)
    selected_model: SelectedModelInfo | None = None
    forecast: ForecastPayload | None = None
    validation: ValidationPayload | None = None
    explainability: ExplainabilityPayload | None = None
    grouped_forecasts: GroupedForecastsPayload | None = None
    demand_intelligence: DemandIntelligencePayload | None = None
    limitations: list[str] = Field(default_factory=list)


class ScenarioSeries(BaseModel):
    name: Literal["baseline", "optimistic", "conservative", "custom"]
    label: str
    adjustment_percentage: float
    price_adjustment_percentage: float | None = None
    values: list[float]
    total: float | None = None
    difference_from_baseline: float | None = None


class SimulationRunResponse(BaseModel):
    status: Literal["success", "unavailable"]
    reason: str | None = None
    target_column: str | None = None
    frequency: ForecastFrequency | None = None
    mode: Literal["target_adjustment", "price_quantity"] = "target_adjustment"
    price_quantity_supported: bool = False
    price_quantity_note: str | None = None
    timestamps: list[str] = Field(default_factory=list)
    scenarios: list[ScenarioSeries] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    caveat: str = (
        "Scenario adjustments apply user-defined arithmetic multipliers to the baseline forecast. "
        "They do not represent causal predictions of business interventions."
    )


class InventoryItemResult(BaseModel):
    group: str
    eligible: bool
    reason: str | None = None
    current_stock: float | None = None
    reserved_stock: float = 0.0
    available_stock: float | None = None
    lead_time_periods: float | None = None
    safety_stock: float = 0.0
    lead_time_demand: float | None = None
    stock_coverage_periods: float | None = None
    reorder_point: float | None = None
    suggested_replenishment_qty: float | None = None
    potential_shortage: float | None = None
    status: Literal["sufficient", "below_reorder_point", "below_lead_time_demand", "unavailable"] = "unavailable"
    notes: list[str] = Field(default_factory=list)


class InventoryRunResponse(BaseModel):
    status: Literal["success", "unavailable"]
    reason: str | None = None
    frequency: ForecastFrequency | None = None
    target_column: str | None = None
    items: list[InventoryItemResult] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
