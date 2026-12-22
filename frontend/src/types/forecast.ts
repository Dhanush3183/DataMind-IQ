import type { AggregationMethod, CandidateColumnOption } from '@/types/analysis';
import type { JsonScalar } from '@/types/dataset';

export type ForecastFrequency = 'daily' | 'weekly' | 'monthly' | 'quarterly' | 'yearly';
export type MissingPeriodPolicy = 'zero' | 'interpolate' | 'ffill' | 'strict';
export type AnomalyPolicy = 'keep' | 'clip_iqr';
export type SelectionMetric = 'wape' | 'mae';
export type SuitabilityStatus =
  | 'suitable'
  | 'suitable_with_warnings'
  | 'limited_history'
  | 'insufficient_data'
  | 'unsupported';
export type ModelName =
  | 'naive'
  | 'seasonal_naive'
  | 'moving_average'
  | 'exponential_smoothing'
  | 'ridge'
  | 'hist_gradient_boosting';
export type TargetKind = 'demand' | 'revenue' | 'orders' | 'generic';

export interface ForecastConfig {
  date_column?: string | null;
  target_column?: string | null;
  aggregation?: AggregationMethod;
  frequency?: ForecastFrequency | null;
  horizon?: number | null;
  validation_horizon?: number | null;
  moving_average_window?: number;
  group_by?: string | null;
  selected_groups?: string[] | null;
  missing_period_policy?: MissingPeriodPolicy;
  confirm_missing_zero?: boolean;
  anomaly_policy?: AnomalyPolicy;
  non_negative_target?: boolean;
  selection_metric?: SelectionMetric;
  manual_model?: ModelName | null;
  currency?: string | null;
}

export interface ScenarioConfig {
  adjustment_percentage: number;
  price_adjustment_percentage?: number | null;
  quantity_column?: string | null;
  unit_price_column?: string | null;
  optimistic_pct?: number;
  conservative_pct?: number;
}

export interface ProductInventoryAssumption {
  group: string;
  current_stock: number;
  lead_time_periods: number;
  safety_stock: number;
  reserved_stock: number;
}

export interface InventoryConfig {
  stock_column?: string | null;
  lead_time_column?: string | null;
  default_lead_time_periods?: number | null;
  safety_stock?: number;
  safety_stock_is_user_assumption?: boolean;
  reserved_stock?: number;
  product_assumptions?: ProductInventoryAssumption[];
}

export interface ForecastDatasetInfo {
  filename: string;
  file_type: 'csv' | 'xlsx';
  row_count: number;
  column_count: number;
  sheet_name: string | null;
}

export interface ForecastSuggestions {
  date_column: string | null;
  target_column: string | null;
  group_by: string | null;
  quantity_column: string | null;
  revenue_column: string | null;
  unit_price_column: string | null;
  stock_column: string | null;
  lead_time_column: string | null;
  date_columns: CandidateColumnOption[];
  numeric_columns: CandidateColumnOption[];
  dimension_columns: CandidateColumnOption[];
  available_groups: string[];
}

export interface ForecastMetadata {
  date_column: string | null;
  target_column: string | null;
  target_kind: TargetKind;
  aggregation: AggregationMethod;
  frequency: ForecastFrequency | null;
  seasonal_period: number | null;
  horizon: number | null;
  validation_horizon: number | null;
  history_start: string | null;
  history_end: string | null;
  forecast_start: string | null;
  forecast_end: string | null;
  missing_period_policy: MissingPeriodPolicy;
  anomaly_policy: AnomalyPolicy;
  non_negative_target: boolean;
  outliers_clipped_count: number;
  imputed_periods_count: number;
  validation_strategy: string;
  validation_folds: number;
  currency: string | null;
  warnings: string[];
}

export interface ForecastSuitability {
  status: SuitabilityStatus;
  valid_observations: number;
  observed_periods: number;
  missing_periods: number;
  duplicate_timestamps_aggregated: number;
  detected_frequency: ForecastFrequency | null;
  has_variation: boolean;
  is_regular: boolean;
  reason: string | null;
  warnings: string[];
}

export interface EvaluationMetrics {
  mae: number | null;
  rmse: number | null;
  wape: number | null;
  smape: number | null;
  mase: number | null;
  residual_count: number;
}

export interface ModelComparisonEntry {
  model_id: ModelName;
  display_name: string;
  model_type: 'baseline' | 'statistical' | 'ml';
  suitability_rule: string;
  status: 'evaluated' | 'skipped' | 'failed';
  skip_or_error_reason: string | null;
  metrics: EvaluationMetrics | null;
  runtime_ms: number | null;
  parameters: Record<string, JsonScalar>;
  selected: boolean;
  beats_baseline: boolean | null;
}

export interface SelectedModelInfo {
  model_id: ModelName;
  display_name: string;
  model_type: 'baseline' | 'statistical' | 'ml';
  selection_reason: string;
  selection_metric: SelectionMetric;
  manual_override: boolean;
  parameters: Record<string, JsonScalar>;
  metrics: EvaluationMetrics;
  runtime_ms: number | null;
}

export interface HistoricalSeriesPoint {
  timestamp: string;
  value: number;
  is_imputed: boolean;
  was_clipped: boolean;
}

export interface ForecastPayload {
  timestamps: string[];
  predictions: number[];
  lower_80: (number | null)[];
  upper_80: (number | null)[];
  lower_95: (number | null)[];
  upper_95: (number | null)[];
  interval_type: 'empirical_prediction_band' | 'unavailable';
  interval_note: string;
  total_predicted: number | null;
  average_predicted: number | null;
  peak_period: string | null;
  peak_value: number | null;
  low_period: string | null;
  low_value: number | null;
  total_is_applicable: boolean;
}

export interface ValidationFoldPoint {
  fold: number;
  timestamp: string;
  actual: number;
  predicted: number;
  residual: number;
}

export interface ValidationPayload {
  strategy: string;
  folds: number;
  validation_horizon: number;
  metrics: EvaluationMetrics;
  points: ValidationFoldPoint[];
  confidence_note: string;
}

export interface FeatureImportanceItem {
  feature: string;
  importance: number;
  group: 'lag' | 'rolling' | 'calendar' | 'trend';
}

export interface ExplainabilityPayload {
  model_id: ModelName;
  display_name: string;
  summary: string;
  why_selected: string[];
  components: Record<string, JsonScalar>;
  features_used: string[];
  feature_importance: FeatureImportanceItem[];
  importance_note: string | null;
  limitations: string[];
}

export interface GroupForecastSummary {
  group: string;
  eligible: boolean;
  reason: string | null;
  historical_observations: number;
  historical_aggregate: number | null;
  recent_period_average: number | null;
  forecast_aggregate: number | null;
  forecast_average: number | null;
  trend_direction: 'upward' | 'downward' | 'flat' | 'unknown';
  selected_model: ModelName | null;
  selected_model_name: string | null;
  validation_wape: number | null;
  validation_mae: number | null;
  timestamps: string[];
  historical_tail_timestamps: string[];
  historical_tail_values: number[];
  predictions: number[];
}

export interface GroupedForecastsPayload {
  enabled: boolean;
  group_by: string | null;
  total_groups_found: number;
  evaluated_groups_count: number;
  excluded_groups_count: number;
  selection_note: string | null;
  groups: GroupForecastSummary[];
}

export interface DemandFinding {
  title: string;
  detail: string;
  importance: 'high' | 'medium' | 'low';
}

export interface DemandIntelligencePayload {
  enabled: boolean;
  target_kind: TargetKind;
  reason: string | null;
  recent_historical_avg: number | null;
  forecast_avg: number | null;
  change_vs_recent_pct: number | null;
  variability_cv: number | null;
  trend_direction: 'upward' | 'downward' | 'flat' | 'unknown';
  peak_period: string | null;
  peak_value: number | null;
  low_period: string | null;
  low_value: number | null;
  findings: DemandFinding[];
}

export interface ForecastRunResponse {
  status: 'success' | 'unavailable';
  dataset: ForecastDatasetInfo;
  suggestions: ForecastSuggestions;
  forecast_metadata: ForecastMetadata;
  suitability: ForecastSuitability;
  history: HistoricalSeriesPoint[];
  model_comparison: ModelComparisonEntry[];
  selected_model: SelectedModelInfo | null;
  forecast: ForecastPayload | null;
  validation: ValidationPayload | null;
  explainability: ExplainabilityPayload | null;
  grouped_forecasts: GroupedForecastsPayload | null;
  demand_intelligence: DemandIntelligencePayload | null;
  limitations: string[];
}

export interface ScenarioSeries {
  name: 'baseline' | 'optimistic' | 'conservative' | 'custom';
  label: string;
  adjustment_percentage: number;
  price_adjustment_percentage: number | null;
  values: number[];
  total: number | null;
  difference_from_baseline: number | null;
}

export interface SimulationRunResponse {
  status: 'success' | 'unavailable';
  reason: string | null;
  target_column: string | null;
  frequency: ForecastFrequency | null;
  mode: 'target_adjustment' | 'price_quantity';
  price_quantity_supported: boolean;
  price_quantity_note: string | null;
  timestamps: string[];
  scenarios: ScenarioSeries[];
  assumptions: string[];
  caveat: string;
}

export interface InventoryItemResult {
  group: string;
  eligible: boolean;
  reason: string | null;
  current_stock: number | null;
  reserved_stock: number;
  available_stock: number | null;
  lead_time_periods: number | null;
  safety_stock: number;
  lead_time_demand: number | null;
  stock_coverage_periods: number | null;
  reorder_point: number | null;
  suggested_replenishment_qty: number | null;
  potential_shortage: number | null;
  status: 'sufficient' | 'below_reorder_point' | 'below_lead_time_demand' | 'unavailable';
  notes: string[];
}

export interface InventoryRunResponse {
  status: 'success' | 'unavailable';
  reason: string | null;
  frequency: ForecastFrequency | null;
  target_column: string | null;
  items: InventoryItemResult[];
  warnings: string[];
  assumptions: string[];
}
