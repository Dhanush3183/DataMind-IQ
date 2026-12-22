import { apiRequest } from '@/services/apiClient';
import type { AnalysisConfig, AnalysisRunResponse } from '@/types/analysis';
import type { ColumnRole } from '@/types/dataset';
import { UPLOAD_TIMEOUT_MS } from '@/utils/constants';

export const ANALYSIS_RUN_ENDPOINT = '/api/v1/analysis/run';

function isAnalysisRunResponse(payload: unknown): payload is AnalysisRunResponse {
  if (typeof payload !== 'object' || payload === null) return false;
  const candidate = payload as Record<string, unknown>;
  return (
    candidate.status === 'success' &&
    typeof candidate.dataset === 'object' &&
    candidate.dataset !== null &&
    typeof candidate.overview === 'object' &&
    candidate.overview !== null &&
    typeof candidate.trends === 'object' &&
    candidate.trends !== null &&
    typeof candidate.categories === 'object' &&
    candidate.categories !== null &&
    typeof candidate.correlations === 'object' &&
    candidate.correlations !== null &&
    typeof candidate.anomalies === 'object' &&
    candidate.anomalies !== null
  );
}

export async function runDatasetAnalysis(
  file: File,
  options: {
    sheetName?: string | null;
    columnRoleMappings?: Record<string, ColumnRole>;
    analysisConfig?: AnalysisConfig;
    signal?: AbortSignal;
  } = {},
): Promise<AnalysisRunResponse> {
  const formData = new FormData();
  formData.append('file', file);
  if (options.sheetName && options.sheetName.trim()) {
    formData.append('sheet_name', options.sheetName.trim());
  }
  if (options.columnRoleMappings && Object.keys(options.columnRoleMappings).length > 0) {
    formData.append('column_role_mappings', JSON.stringify(options.columnRoleMappings));
  }
  if (options.analysisConfig) {
    formData.append('analysis_config', JSON.stringify(options.analysisConfig));
  }

  const { data } = await apiRequest<AnalysisRunResponse>(ANALYSIS_RUN_ENDPOINT, {
    method: 'POST',
    body: formData,
    timeoutMs: UPLOAD_TIMEOUT_MS,
    signal: options.signal,
    validate: isAnalysisRunResponse,
  });

  return data;
}
