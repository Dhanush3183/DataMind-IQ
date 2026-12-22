export type FileType = 'csv' | 'xlsx';

export type InferredColumnType =
  | 'numeric'
  | 'categorical'
  | 'datetime'
  | 'boolean'
  | 'text'
  | 'identifier'
  | 'mixed'
  | 'empty';

export type ColumnRole =
  | 'date'
  | 'measure'
  | 'dimension'
  | 'identifier'
  | 'text'
  | 'ignore'
  | 'unknown';

export type QualityStatus = 'good' | 'warning' | 'needs_review' | 'not_applicable';
export type RecommendationSeverity = 'info' | 'warning' | 'needs_review';

export type JsonScalar = string | number | boolean | null;

export interface DatasetSummary {
  filename: string;
  file_type: FileType;
  file_size_bytes: number;
  selected_sheet: string | null;
  available_sheets: string[];
  row_count: number;
  column_count: number;
  encoding: string | null;
  delimiter: string | null;
  formulas_not_recalculated: boolean;
  notes: string[];
}

export interface DatasetOverviewMetrics {
  total_cells: number;
  non_missing_cells: number;
  missing_cells: number;
  completeness_percentage: number | null;
  duplicate_row_count: number;
  duplicate_row_percentage: number | null;
}

export interface NumericColumnStatistics {
  minimum: number | null;
  maximum: number | null;
  mean: number | null;
  median: number | null;
  standard_deviation: number | null;
  parsed_count: number;
  failed_parse_count: number;
  stored_as_string: boolean;
}

export interface DateColumnStatistics {
  earliest_date: string | null;
  latest_date: string | null;
  parsed_count: number;
  failed_parse_count: number;
  format_ambiguous: boolean;
}

export interface ValueFrequency {
  value: JsonScalar;
  count: number;
  percentage: number;
}

export interface ColumnProfile {
  index: number;
  name: string;
  original_name: string;
  is_empty_header: boolean;
  is_duplicate_header: boolean;
  pandas_dtype: string;
  inferred_type: InferredColumnType;
  suggested_role: ColumnRole;
  role_reason: string;
  non_null_count: number;
  missing_count: number;
  null_count: number;
  empty_string_count: number;
  whitespace_only_count: number;
  missing_percentage: number | null;
  unique_count: number;
  status: QualityStatus;
  sample_values: JsonScalar[];
  numeric_statistics: NumericColumnStatistics | null;
  date_statistics: DateColumnStatistics | null;
  top_values: ValueFrequency[];
  warnings: string[];
}

export interface MissingValueItem {
  column: string;
  missing_count: number;
  null_count: number;
  empty_string_count: number;
  whitespace_only_count: number;
  missing_percentage: number | null;
  status: QualityStatus;
}

export interface DuplicateIdentifierSummary {
  column: string;
  non_null_count: number;
  unique_count: number;
  duplicate_value_count: number;
}

export interface TypeConsistencyIssue {
  column: string;
  issue_type:
    | 'numeric_stored_as_string'
    | 'date_stored_as_string'
    | 'mixed_types'
    | 'invalid_numeric_values'
    | 'invalid_date_values'
    | 'ambiguous_date_format';
  severity: RecommendationSeverity;
  message: string;
  affected_count: number;
  sample_values: JsonScalar[];
}

export interface TextInconsistencyItem {
  column: string;
  issue_type:
    | 'leading_trailing_whitespace'
    | 'inconsistent_capitalization'
    | 'high_cardinality_categorical'
    | 'sentinel_missing_markers';
  severity: RecommendationSeverity;
  message: string;
  affected_count: number;
  examples: string[];
}

export interface QualityWarning {
  code: string;
  severity: RecommendationSeverity;
  column: string | null;
  message: string;
}

export interface QualityRecommendation {
  category:
    | 'missing_values'
    | 'duplicates'
    | 'headers'
    | 'data_types'
    | 'empty_structure'
    | 'text_consistency'
    | 'column_roles';
  severity: RecommendationSeverity;
  column: string | null;
  title: string;
  message: string;
  evidence: string;
}

export interface DataQualityReport {
  completeness_status: QualityStatus;
  duplicate_status: QualityStatus;
  empty_row_count: number;
  empty_row_numbers_sample: number[];
  empty_column_count: number;
  empty_column_names: string[];
  duplicate_column_names: string[];
  empty_header_count: number;
  missing_values: MissingValueItem[];
  duplicate_identifiers: DuplicateIdentifierSummary[];
  type_issues: TypeConsistencyIssue[];
  text_inconsistencies: TextInconsistencyItem[];
  warnings: QualityWarning[];
  recommendations: QualityRecommendation[];
}

export interface PreviewRow {
  row_number: number;
  values: JsonScalar[];
}

export interface DatasetPreview {
  columns: string[];
  rows: PreviewRow[];
  offset: number;
  limit: number;
  total_rows: number;
  has_more: boolean;
}

export interface SheetSelectionRequiredResponse {
  status: 'sheet_selection_required';
  filename: string;
  file_size_bytes: number;
  sheets: string[];
  empty_sheets: string[];
  message: string;
}

export interface DatasetProfileResponse {
  status: 'ready';
  dataset: DatasetSummary;
  overview: DatasetOverviewMetrics;
  columns: ColumnProfile[];
  quality: DataQualityReport;
  preview: DatasetPreview;
}

export type ProfileApiResponse = DatasetProfileResponse | SheetSelectionRequiredResponse;

export interface DatasetPreviewResponse {
  status: 'ok';
  filename: string;
  selected_sheet: string | null;
  preview: DatasetPreview;
}

export type UploadWorkflowStatus =
  | 'idle'
  | 'file_selected'
  | 'uploading'
  | 'sheet_selection_required'
  | 'processing'
  | 'ready'
  | 'error';
