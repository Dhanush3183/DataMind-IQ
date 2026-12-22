import type { ColumnRole, InferredColumnType, JsonScalar } from '@/types/dataset';

export type AggregationMethod = 'sum' | 'mean' | 'median' | 'count';
export type TimeGranularity = 'daily' | 'weekly' | 'monthly' | 'quarterly' | 'yearly';
export type CorrelationMethod = 'pearson' | 'spearman';
export type AnomalyMethod = 'iqr' | 'mad';
export type CorrelationStrength = 'very_weak' | 'weak' | 'moderate' | 'strong' | 'very_strong';
export type TrendDirection = 'upward' | 'downward' | 'flat' | 'insufficient_data';
export type InsightImportance = 'high' | 'medium' | 'low';

export interface AnalysisConfig {
  date_column?: string | null;
  primary_metric?: string | null;
  secondary_metric?: string | null;
  quantity_column?: string | null;
  identifier_column?: string | null;
  group_by?: string | null;
  secondary_group_by?: string | null;
  aggregation?: AggregationMethod;
  time_granularity?: TimeGranularity | null;
  top_n_categories?: number;
  correlation_method?: CorrelationMethod;
  correlation_columns?: string[] | null;
  anomaly_method?: AnomalyMethod;
  anomaly_column?: string | null;
  currency?: string | null;
}

export interface AnalysisDatasetInfo {
  filename: string;
  file_type: 'csv' | 'xlsx';
  row_count: number;
  column_count: number;
  sheet_name: string | null;
}

export interface AnalysisMetadata {
  analysis_type: 'exploratory_and_business_analysis';
  dataset_mode: 'sales_transactional' | 'general_business';
  mode_reason: string;
  currency: string | null;
  currency_source: 'detected' | 'user_selected' | 'none';
  generated_sections: string[];
  resolved_config: Record<string, JsonScalar | string[]>;
  limitations: string[];
}

export interface DatasetLevelSummary {
  total_rows: number;
  total_columns: number;
  numeric_column_count: number;
  categorical_column_count: number;
  date_column_count: number;
  text_column_count: number;
  boolean_column_count: number;
  identifier_column_count: number;
  mixed_column_count: number;
  empty_column_count: number;
  missing_cell_count: number;
  duplicate_row_count: number;
  unique_record_count: number;
  completeness_percentage: number | null;
  total_numeric_values: number;
}

export interface HistogramBin {
  label: string;
  start: number;
  end: number;
  count: number;
}

export interface NumericDescriptiveStat {
  column: string;
  role: ColumnRole;
  count: number;
  missing_count: number;
  excluded_non_numeric_count: number;
  stored_as_string: boolean;
  is_constant: boolean;
  mean: number | null;
  median: number | null;
  std_dev: number | null;
  variance: number | null;
  minimum: number | null;
  maximum: number | null;
  q1: number | null;
  q3: number | null;
  iqr: number | null;
  skewness: number | null;
  histogram: HistogramBin[];
}

export interface CategoryFrequencyEntry {
  label: string;
  count: number;
  percentage: number;
}

export interface CategoricalDescriptiveStat {
  column: string;
  role: ColumnRole;
  non_null_count: number;
  missing_count: number;
  unique_count: number;
  most_frequent_value: string | null;
  most_frequent_count: number;
  most_frequent_percentage: number | null;
  top_categories: CategoryFrequencyEntry[];
  other_count: number;
  least_frequent_categories: CategoryFrequencyEntry[];
  high_cardinality_warning: boolean;
}

export interface DatePeriodCount {
  period: string;
  count: number;
}

export interface DateDescriptiveStat {
  column: string;
  valid_count: number;
  invalid_count: number;
  missing_count: number;
  distinct_dates: number;
  earliest_date: string | null;
  latest_date: string | null;
  span_days: number | null;
  format_ambiguous: boolean;
  period_distribution: DatePeriodCount[];
}

export interface DescriptiveStatisticsSection {
  numeric: NumericDescriptiveStat[];
  categorical: CategoricalDescriptiveStat[];
  dates: DateDescriptiveStat[];
}

export interface KPICardItem {
  id: string;
  name: string;
  category: 'generic' | 'sales';
  value: number | string | null;
  unit: string | null;
  format_hint: 'number' | 'currency' | 'percentage' | 'text' | 'date_range';
  comparison_label: string | null;
  comparison_change_pct: number | null;
  comparison_is_partial: boolean;
  explanation: string;
  data_coverage: string | null;
}

export interface AutomatedInsight {
  id: string;
  title: string;
  description: string;
  category:
    | 'growth'
    | 'concentration'
    | 'correlation'
    | 'anomaly'
    | 'data_quality'
    | 'distribution'
    | 'trend';
  importance: InsightImportance;
  columns: string[];
  evidence: Record<string, JsonScalar>;
  suggested_investigation: string;
}

export interface DimensionRankingItem {
  label: string;
  value: number;
  count: number;
  average: number | null;
  units: number | null;
  contribution_percentage: number | null;
}

export interface DimensionPerformanceBlock {
  title: string;
  dimension: string;
  metric: string;
  total_categories: number;
  top_items: DimensionRankingItem[];
  bottom_items: DimensionRankingItem[];
  note: string | null;
}

export interface PeriodComparisonBlock {
  enabled: boolean;
  granularity: TimeGranularity | null;
  current_period: string | null;
  previous_period: string | null;
  current_value: number | null;
  previous_value: number | null;
  absolute_change: number | null;
  percentage_change: number | null;
  is_partial: boolean;
  note: string | null;
}

export interface BusinessAnalysisSection {
  enabled: boolean;
  reason: string | null;
  primary_metric: string | null;
  grouping_column: string | null;
  secondary_grouping_column: string | null;
  product_performance: DimensionPerformanceBlock | null;
  regional_performance: DimensionPerformanceBlock | null;
  category_performance: DimensionPerformanceBlock | null;
  primary_dimension_performance: DimensionPerformanceBlock | null;
  period_comparison: PeriodComparisonBlock | null;
  excluded_records_note: string | null;
}

export interface TrendPoint {
  period: string;
  value: number | null;
  count: number;
  is_missing_period: boolean;
  is_partial_period: boolean;
  is_anomaly: boolean;
}

export interface TrendSummary {
  first_period: string | null;
  first_value: number | null;
  last_period: string | null;
  last_value: number | null;
  absolute_change: number | null;
  percentage_change: number | null;
  highest_period: string | null;
  highest_value: number | null;
  lowest_period: string | null;
  lowest_value: number | null;
  average_period_value: number | null;
  valid_period_count: number;
  missing_period_count: number;
  trend_direction: TrendDirection;
  declining_periods_count: number;
  pop_label: string | null;
  pop_change_pct: number | null;
  pop_note: string | null;
}

export interface TrendAnalysisSection {
  enabled: boolean;
  reason: string | null;
  date_column: string | null;
  metric: string | null;
  aggregation: AggregationMethod;
  granularity: TimeGranularity | null;
  available_granularities: TimeGranularity[];
  available_date_columns: string[];
  data: TrendPoint[];
  downsampled: boolean;
  summary: TrendSummary | null;
  historical_anomalies_count: number;
  excluded_rows_note: string | null;
  ambiguity_warning: string | null;
}

export interface CategoryRankingRow {
  rank: number;
  label: string;
  total: number | null;
  average: number | null;
  median: number | null;
  count: number;
  metric_value: number;
  contribution_percentage: number | null;
}

export interface CategoryAnalysisSection {
  enabled: boolean;
  reason: string | null;
  dimension: string | null;
  metric: string | null;
  aggregation: AggregationMethod;
  top_n: number;
  total_categories: number;
  high_cardinality_warning: boolean;
  missing_category_count: number;
  missing_category_metric_total: number | null;
  top_categories: CategoryRankingRow[];
  bottom_categories: CategoryRankingRow[];
  chart_categories: CategoryRankingRow[];
  other_bucket_value: number | null;
  other_bucket_count: number;
  available_dimensions: string[];
  available_metrics: string[];
  note: string | null;
}

export interface CorrelationPair {
  column_a: string;
  column_b: string;
  coefficient: number;
  pair_count: number;
  direction: 'positive' | 'negative' | 'none';
  strength: CorrelationStrength;
}

export interface ExcludedCorrelationColumn {
  column: string;
  reason: string;
}

export interface CorrelationAnalysisSection {
  enabled: boolean;
  reason: string | null;
  method: CorrelationMethod;
  columns: string[];
  available_columns: string[];
  excluded_columns: ExcludedCorrelationColumn[];
  matrix: (number | null)[][];
  sample_counts: number[][];
  pairs: CorrelationPair[];
  strongest_positive: CorrelationPair | null;
  strongest_negative: CorrelationPair | null;
  caveat: string;
  thresholds_note: string;
}

export interface AnomalyRecordSample {
  row_number: number;
  value: number;
  direction: 'high' | 'low';
  score: number | null;
  context: Record<string, JsonScalar>;
}

export interface ColumnAnomalyResult {
  column: string;
  enabled: boolean;
  reason: string | null;
  method: AnomalyMethod;
  observations_examined: number;
  outlier_count: number;
  outlier_percentage: number | null;
  lower_bound: number | null;
  upper_bound: number | null;
  q1: number | null;
  q3: number | null;
  iqr: number | null;
  median: number | null;
  mad: number | null;
  z_threshold: number | null;
  sampled_values: number[];
  outlier_values_high: number[];
  outlier_values_low: number[];
  samples: AnomalyRecordSample[];
  method_note: string;
}

export interface AnomalyAnalysisSection {
  enabled: boolean;
  reason: string | null;
  method: AnomalyMethod;
  selected_column: string | null;
  available_columns: string[];
  results: ColumnAnomalyResult[];
  disclaimer: string;
}

export interface CandidateColumnOption {
  name: string;
  inferred_type: InferredColumnType;
  role: ColumnRole;
}

export interface AnalysisOptionsSummary {
  date_columns: CandidateColumnOption[];
  numeric_columns: CandidateColumnOption[];
  dimension_columns: CandidateColumnOption[];
  identifier_columns: CandidateColumnOption[];
}

export interface AnalysisRunResponse {
  status: 'success';
  dataset: AnalysisDatasetInfo;
  analysis_metadata: AnalysisMetadata;
  options: AnalysisOptionsSummary;
  overview: {
    summary: DatasetLevelSummary;
    kpis: KPICardItem[];
    descriptive_statistics: DescriptiveStatisticsSection;
    insights: AutomatedInsight[];
  };
  business_analysis: BusinessAnalysisSection;
  trends: TrendAnalysisSection;
  categories: CategoryAnalysisSection;
  correlations: CorrelationAnalysisSection;
  anomalies: AnomalyAnalysisSection;
}
