export type ReportType = 'executive' | 'comprehensive' | 'predictive';
export type ReportTheme = 'corporate_blue' | 'minimal_professional' | 'dark_executive';
export type ReportPageSize = 'a4' | 'letter';

export type ReportSectionId =
  | 'executive_summary'
  | 'dataset_overview'
  | 'data_quality'
  | 'kpi_analysis'
  | 'business_performance'
  | 'product_analysis'
  | 'regional_analysis'
  | 'historical_trends'
  | 'correlation_analysis'
  | 'anomaly_detection'
  | 'forecasting'
  | 'model_comparison'
  | 'demand_intelligence'
  | 'what_if_scenarios'
  | 'inventory_intelligence'
  | 'recommendations'
  | 'methodology_limitations';

export interface ReportMetadataInput {
  title: string;
  subtitle?: string;
  organization?: string;
  prepared_by?: string;
  reporting_period?: string;
  confidentiality_label?: string;
}

export interface ReportConfig {
  report_type: ReportType;
  sections?: ReportSectionId[];
  theme: ReportTheme;
  page_size: ReportPageSize;
  include_ai_insights: boolean;
  scenario_adjustment_pct: number;
  metadata: ReportMetadataInput;
}

export interface SectionAvailabilityItem {
  id: ReportSectionId;
  label: string;
  description: string;
  available: boolean;
  default_enabled: boolean;
  reason: string | null;
}

export interface ReportPreviewResponse {
  dataset_filename: string;
  file_type: 'csv' | 'xlsx';
  sheet_name: string | null;
  row_count: number;
  column_count: number;
  report_type: ReportType;
  theme: ReportTheme;
  page_size: ReportPageSize;
  available_sections: SectionAvailabilityItem[];
  forecast_available: boolean;
  forecast_reason: string | null;
  inventory_available: boolean;
  inventory_reason: string | null;
  ai_available: boolean;
  ai_note: string;
  estimated_pages_range: string;
  complexity_label: 'Concise' | 'Standard' | 'Comprehensive';
  summary_highlights: string[];
  warnings: string[];
}

export interface GeneratedPdfResult {
  filename: string;
  pageCount: number | null;
  aiUsed: boolean;
  sizeBytes: number;
}
