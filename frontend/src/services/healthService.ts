import type { HealthResponse } from '@/types/api';
import { apiRequest, buildApiUrl } from '@/services/apiClient';

export const HEALTH_ENDPOINT_PATH = '/health';

function isHealthResponse(payload: unknown): payload is HealthResponse {
  if (typeof payload !== 'object' || payload === null) {
    return false;
  }

  const candidate = payload as Record<string, unknown>;
  return (
    candidate.status === 'ok' &&
    typeof candidate.service === 'string' &&
    candidate.service.length > 0 &&
    typeof candidate.version === 'string' &&
    candidate.version.length > 0
  );
}

export function getHealthEndpointUrl(): string {
  return buildApiUrl(HEALTH_ENDPOINT_PATH);
}

export async function fetchBackendHealth(
  signal?: AbortSignal,
): Promise<{ data: HealthResponse; latencyMs: number; url: string }> {
  return apiRequest<HealthResponse>(HEALTH_ENDPOINT_PATH, {
    method: 'GET',
    signal,
    validate: isHealthResponse,
  });
}
