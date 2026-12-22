import { apiRequest } from '@/services/apiClient';
import type {
  DatasetPreviewResponse,
  ProfileApiResponse,
} from '@/types/dataset';
import { UPLOAD_TIMEOUT_MS } from '@/utils/constants';

export const DATASET_PROFILE_ENDPOINT = '/api/v1/dataset/profile';
export const DATASET_PREVIEW_ENDPOINT = '/api/v1/dataset/preview';

function isProfileApiResponse(payload: unknown): payload is ProfileApiResponse {
  if (typeof payload !== 'object' || payload === null) return false;
  const candidate = payload as Record<string, unknown>;

  if (candidate.status === 'sheet_selection_required') {
    return (
      typeof candidate.filename === 'string' &&
      Array.isArray(candidate.sheets) &&
      candidate.sheets.every((s) => typeof s === 'string')
    );
  }

  if (candidate.status === 'ready') {
    return (
      typeof candidate.dataset === 'object' &&
      candidate.dataset !== null &&
      typeof candidate.overview === 'object' &&
      candidate.overview !== null &&
      Array.isArray(candidate.columns) &&
      typeof candidate.quality === 'object' &&
      candidate.quality !== null &&
      typeof candidate.preview === 'object' &&
      candidate.preview !== null
    );
  }

  return false;
}

function isPreviewResponse(payload: unknown): payload is DatasetPreviewResponse {
  if (typeof payload !== 'object' || payload === null) return false;
  const candidate = payload as Record<string, unknown>;
  if (candidate.status !== 'ok') return false;
  const preview = candidate.preview as Record<string, unknown> | undefined;
  return (
    typeof preview === 'object' &&
    preview !== null &&
    Array.isArray(preview.columns) &&
    Array.isArray(preview.rows) &&
    typeof preview.total_rows === 'number'
  );
}

export async function uploadAndProfileDataset(
  file: File,
  sheetName?: string | null,
  signal?: AbortSignal,
): Promise<ProfileApiResponse> {
  const formData = new FormData();
  formData.append('file', file);
  if (sheetName && sheetName.trim()) {
    formData.append('sheet_name', sheetName.trim());
  }

  const { data } = await apiRequest<ProfileApiResponse>(DATASET_PROFILE_ENDPOINT, {
    method: 'POST',
    body: formData,
    timeoutMs: UPLOAD_TIMEOUT_MS,
    signal,
    validate: isProfileApiResponse,
  });

  return data;
}

export async function fetchDatasetPreviewPage(
  file: File,
  offset: number,
  limit: number,
  sheetName?: string | null,
  signal?: AbortSignal,
): Promise<DatasetPreviewResponse> {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('offset', String(Math.max(0, offset)));
  formData.append('limit', String(Math.max(1, limit)));
  if (sheetName && sheetName.trim()) {
    formData.append('sheet_name', sheetName.trim());
  }

  const { data } = await apiRequest<DatasetPreviewResponse>(DATASET_PREVIEW_ENDPOINT, {
    method: 'POST',
    body: formData,
    timeoutMs: UPLOAD_TIMEOUT_MS,
    signal,
    validate: isPreviewResponse,
  });

  return data;
}
