import { ApiClientError, apiRequest, buildApiUrl } from '@/services/apiClient';
import type { ApiErrorPayload } from '@/types/api';
import type { AnalysisConfig } from '@/types/analysis';
import type { ColumnRole } from '@/types/dataset';
import type { ForecastConfig, InventoryConfig } from '@/types/forecast';
import type {
  GeneratedPdfResult,
  ReportConfig,
  ReportPreviewResponse,
} from '@/types/report';
import { REPORT_TIMEOUT_MS, UPLOAD_TIMEOUT_MS } from '@/utils/constants';

export interface ReportRequestOptions {
  sheetName?: string | null;
  columnRoleMappings?: Record<string, ColumnRole>;
  analysisConfig?: AnalysisConfig;
  forecastConfig?: ForecastConfig;
  inventoryConfig?: InventoryConfig;
  reportConfig: ReportConfig;
  signal?: AbortSignal;
}

function buildReportFormData(file: File, options: ReportRequestOptions): FormData {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('report_config', JSON.stringify(options.reportConfig));

  if (options.sheetName) {
    formData.append('sheet_name', options.sheetName);
  }
  if (options.columnRoleMappings && Object.keys(options.columnRoleMappings).length > 0) {
    formData.append('column_role_mappings', JSON.stringify(options.columnRoleMappings));
  }
  if (options.analysisConfig && Object.keys(options.analysisConfig).length > 0) {
    formData.append('analysis_config', JSON.stringify(options.analysisConfig));
  }
  if (options.forecastConfig && Object.keys(options.forecastConfig).length > 0) {
    formData.append('forecast_config', JSON.stringify(options.forecastConfig));
  }
  if (options.inventoryConfig) {
    formData.append('inventory_config', JSON.stringify(options.inventoryConfig));
  }
  return formData;
}

function isReportPreviewResponse(payload: unknown): payload is ReportPreviewResponse {
  if (typeof payload !== 'object' || payload === null) return false;
  const obj = payload as Record<string, unknown>;
  return typeof obj.dataset_filename === 'string' && Array.isArray(obj.available_sections);
}

export async function fetchReportPreview(
  file: File,
  options: ReportRequestOptions,
): Promise<ReportPreviewResponse> {
  const { data } = await apiRequest<ReportPreviewResponse>('/api/v1/report/preview', {
    method: 'POST',
    body: buildReportFormData(file, options),
    timeoutMs: UPLOAD_TIMEOUT_MS,
    signal: options.signal,
    validate: isReportPreviewResponse,
  });
  return data;
}

function extractSafeFilename(headerValue: string | null, fallbackTitle: string): string {
  if (headerValue) {
    const match = headerValue.match(/filename="?([^";]+)"?/i);
    if (match?.[1]) {
      const cleaned = match[1].replace(/[^A-Za-z0-9._-]/g, '_');
      if (cleaned.toLowerCase().endsWith('.pdf')) return cleaned;
    }
  }
  const safeBase = fallbackTitle.replace(/[^A-Za-z0-9_-]+/g, '_').replace(/^_+|_+$/g, '').slice(0, 60);
  return `${safeBase || 'DataMind_IQ_Report'}.pdf`;
}

export async function generateAndDownloadPdfReport(
  file: File,
  options: ReportRequestOptions,
): Promise<GeneratedPdfResult> {
  const url = buildApiUrl('/api/v1/report/pdf');
  const controller = new AbortController();
  let didTimeout = false;
  const timeoutHandle = window.setTimeout(() => {
    didTimeout = true;
    controller.abort();
  }, REPORT_TIMEOUT_MS);

  const forwardAbort = () => controller.abort();
  if (options.signal) {
    if (options.signal.aborted) {
      window.clearTimeout(timeoutHandle);
      throw new ApiClientError('Request cancelled.', 'network', null, 'aborted');
    }
    options.signal.addEventListener('abort', forwardAbort, { once: true });
  }

  try {
    const response = await fetch(url, {
      method: 'POST',
      headers: { Accept: 'application/pdf, application/json' },
      body: buildReportFormData(file, options),
      cache: 'no-store',
      signal: controller.signal,
    });

    if (!response.ok) {
      let message = `Unable to generate PDF (HTTP ${response.status}).`;
      let code = 'http_error';
      try {
        const errPayload = (await response.json()) as ApiErrorPayload;
        if (errPayload.error?.message) message = errPayload.error.message;
        if (errPayload.error?.code) code = errPayload.error.code;
      } catch {
        // Keep HTTP fallback message.
      }
      throw new ApiClientError(message, 'http', response.status, code);
    }

    const contentType = response.headers.get('Content-Type') ?? '';
    if (!contentType.toLowerCase().includes('application/pdf')) {
      throw new ApiClientError(
        'Server did not return a valid PDF document.',
        'invalid_response',
        response.status,
      );
    }

    const blob = await response.blob();
    if (blob.size < 200) {
      throw new ApiClientError('Generated PDF document was empty.', 'invalid_response', response.status);
    }

    const filename = extractSafeFilename(
      response.headers.get('Content-Disposition'),
      options.reportConfig.metadata.title,
    );
    const pagesHeader = response.headers.get('X-Report-Pages');
    const pageCount = pagesHeader && /^\d+$/.test(pagesHeader) ? Number(pagesHeader) : null;
    const aiUsed = response.headers.get('X-Report-AI-Used') === 'true';

    // Temporary Blob URL download, revoked immediately afterward (no permanent browser storage).
    const blobUrl = URL.createObjectURL(blob);
    try {
      const link = document.createElement('a');
      link.href = blobUrl;
      link.download = filename;
      link.rel = 'noopener';
      document.body.appendChild(link);
      link.click();
      link.remove();
    } finally {
      window.setTimeout(() => URL.revokeObjectURL(blobUrl), 1500);
    }

    return {
      filename,
      pageCount,
      aiUsed,
      sizeBytes: blob.size,
    };
  } catch (error) {
    if (error instanceof ApiClientError) throw error;
    if (error instanceof DOMException && error.name === 'AbortError') {
      if (didTimeout) {
        throw new ApiClientError(
          `Report generation timed out after ${Math.round(REPORT_TIMEOUT_MS / 1000)}s.`,
          'timeout',
        );
      }
      throw new ApiClientError('Report generation cancelled.', 'network', null, 'aborted');
    }
    throw new ApiClientError(
      'Unable to reach the backend API while generating the PDF report.',
      'network',
    );
  } finally {
    window.clearTimeout(timeoutHandle);
    options.signal?.removeEventListener('abort', forwardAbort);
  }
}
