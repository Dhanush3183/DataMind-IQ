"""Strict Pydantic input schemas for all 14 approved Copilot analytical tools."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.analysis import AggregationMethod, AnomalyMethod, CorrelationMethod, TimeGranularity
from app.schemas.forecast import ForecastFrequency, ModelName, SelectionMetric

RoleFilter = Literal["date", "measure", "dimension", "identifier", "text", "ignore", "unknown"]
DescribeStat = Literal["sum", "mean", "median", "min", "max", "std", "count", "unique_count"]
SortOrder = Literal["descending", "ascending"]
GroupChartType = Literal["bar", "donut"]


class EmptyToolArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ListAvailableColumnsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filter_role: RoleFilter | None = Field(
        default=None,
        description="Optional column role filter such as measure, dimension, date, or identifier.",
    )


class GetColumnProfileArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    column_name: str = Field(..., min_length=1, max_length=200, description="Exact dataset column name.")


class DescribeMetricArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    metric: str = Field(..., min_length=1, max_length=200, description="Exact column name to summarize.")
    statistic: DescribeStat = Field(
        default="sum",
        description="Statistic to compute: sum, mean, median, min, max, std, count, or unique_count.",
    )


class CompareGroupsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    metric: str = Field(..., min_length=1, max_length=200, description="Exact numeric metric column name.")
    group_by: str = Field(..., min_length=1, max_length=200, description="Exact categorical grouping column name.")
    aggregation: AggregationMethod = Field(
        default="sum",
        description="Aggregation method: sum, mean, median, or count.",
    )
    sort: SortOrder = Field(default="descending", description="Sort order for ranked groups.")
    limit: int = Field(default=10, ge=1, le=20, description="Maximum number of ranked groups to return (1-20).")
    include_chart: bool = Field(default=False, description="Set true when the user asks to plot/visualize this comparison.")
    chart_type: GroupChartType = Field(default="bar", description="Chart style: bar or donut (low cardinality).")


class ComparePeriodsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    date_column: str = Field(..., min_length=1, max_length=200, description="Exact date column name.")
    metric: str = Field(..., min_length=1, max_length=200, description="Exact numeric metric column name.")
    granularity: TimeGranularity = Field(
        default="monthly",
        description="Period granularity: daily, weekly, monthly, quarterly, or yearly.",
    )
    aggregation: AggregationMethod = Field(default="sum", description="Aggregation: sum, mean, median, or count.")
    current_period: str | None = Field(
        default=None,
        max_length=32,
        description="Optional period label (e.g. '2025-03' or '2025-Q1'). Defaults to latest observed period.",
    )
    comparison_period: str | None = Field(
        default=None,
        max_length=32,
        description="Optional baseline period label. Defaults to previous observed period.",
    )


class AnalyzeTimeTrendArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    date_column: str = Field(..., min_length=1, max_length=200, description="Exact date column name.")
    metric: str = Field(..., min_length=1, max_length=200, description="Exact numeric metric column name.")
    frequency: TimeGranularity | None = Field(
        default=None,
        description="Time granularity: daily, weekly, monthly, quarterly, or yearly.",
    )
    aggregation: AggregationMethod = Field(default="sum", description="Aggregation: sum, mean, median, or count.")
    last_n_periods: int | None = Field(
        default=None,
        ge=2,
        le=60,
        description="Optional cap to return only the most recent N observed periods (e.g. 6 for last six months).",
    )
    include_chart: bool = Field(default=False, description="Set true when the user asks to plot/visualize the trend.")


class AnalyzeCorrelationArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    columns: list[str] | None = Field(
        default=None,
        max_length=12,
        description="Optional list of up to 12 exact numerical column names.",
    )
    method: CorrelationMethod = Field(default="pearson", description="Correlation method: pearson or spearman.")
    include_chart: bool = Field(default=False, description="Set true when the user requests a correlation heatmap.")


class InspectAnomaliesArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    column: str = Field(..., min_length=1, max_length=200, description="Exact numeric column name to inspect.")
    method: AnomalyMethod = Field(default="iqr", description="Outlier detection method: iqr or mad.")
    include_chart: bool = Field(default=False, description="Set true when the user asks to plot outliers.")


class RunForecastToolArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    date_column: str | None = Field(default=None, max_length=200, description="Optional exact date column name.")
    target_column: str | None = Field(default=None, max_length=200, description="Optional exact numeric target column.")
    frequency: ForecastFrequency | None = Field(
        default=None,
        description="Optional frequency: daily, weekly, monthly, quarterly, or yearly.",
    )
    horizon: int | None = Field(default=None, ge=1, le=60, description="Number of future periods to predict (1-60).")
    aggregation: AggregationMethod = Field(default="sum", description="Aggregation: sum, mean, median, or count.")
    group_by: str | None = Field(default=None, max_length=200, description="Optional grouping column for grouped demand forecasts.")
    selected_groups: list[str] | None = Field(default=None, max_length=10, description="Optional subset of group labels.")
    include_chart: bool = Field(default=True, description="Include historical + forecast chart specification.")


class CompareForecastModelsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    date_column: str | None = Field(default=None, max_length=200)
    target_column: str | None = Field(default=None, max_length=200)
    frequency: ForecastFrequency | None = None
    horizon: int | None = Field(default=None, ge=1, le=60)
    aggregation: AggregationMethod = "sum"
    selection_metric: SelectionMetric = "wape"


class ExplainForecastArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    date_column: str | None = Field(default=None, max_length=200)
    target_column: str | None = Field(default=None, max_length=200)
    frequency: ForecastFrequency | None = None
    horizon: int | None = Field(default=None, ge=1, le=60)
    aggregation: AggregationMethod = "sum"
    manual_model: ModelName | None = Field(
        default=None,
        description="Optional specific model ID to explain if evaluated.",
    )


class SimulateScenarioArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    adjustment_percentage: float = Field(
        ...,
        ge=-50.0,
        le=100.0,
        description="Demand/target percentage adjustment (e.g. 20 for +20%, -15 for -15%).",
    )
    price_adjustment_percentage: float | None = Field(
        default=None,
        ge=-50.0,
        le=100.0,
        description="Optional unit price percentage adjustment (used when quantity and unit_price columns exist).",
    )
    optimistic_pct: float = Field(default=20.0, ge=0.0, le=100.0)
    conservative_pct: float = Field(default=-15.0, ge=-50.0, le=0.0)
    date_column: str | None = Field(default=None, max_length=200)
    target_column: str | None = Field(default=None, max_length=200)
    frequency: ForecastFrequency | None = None
    horizon: int | None = Field(default=None, ge=1, le=60)
    include_chart: bool = Field(default=False, description="Include baseline vs scenario comparison chart.")


class AnalyzeInventoryArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    date_column: str | None = Field(default=None, max_length=200)
    target_column: str | None = Field(default=None, max_length=200)
    group_by: str | None = Field(default=None, max_length=200)
    stock_column: str | None = Field(default=None, max_length=200)
    lead_time_column: str | None = Field(default=None, max_length=200)
    default_lead_time_periods: float | None = Field(default=None, gt=0.0, le=365.0)
    safety_stock: float = Field(default=0.0, ge=0.0)
    reserved_stock: float = Field(default=0.0, ge=0.0)
    manual_group: str | None = Field(default=None, max_length=120)
    manual_current_stock: float | None = Field(default=None, ge=0.0)
    manual_lead_time_periods: float | None = Field(default=None, gt=0.0, le=365.0)
