import { API_BASE_URL, API_TIMEOUT_MS } from '@/utils/constants';
import type { ApiErrorPayload } from '@/types/api';

export type ApiClientErrorKind = 'timeout' | 'network' | 'http' | 'invalid_response';

export class ApiClientError extends Error {
  readonly kind: ApiClientErrorKind;
  readonly statusCode: number | null;
  readonly code: string;

  constructor(
    message: string,
    kind: ApiClientErrorKind,
    statusCode: number | null = null,
    code: string = kind,
  ) {
    super(message);
    this.name = 'ApiClientError';
    this.kind = kind;
    this.statusCode = statusCode;
    this.code = code;
  }
}

export interface RequestOptions<T> {
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE';
  headers?: Record<string, string>;
  body?: BodyInit | null;
  timeoutMs?: number;
  signal?: AbortSignal;
  validate?: (payload: unknown) => payload is T;
}

export function buildApiUrl(path: string): string {
  const normalizedPath = path.startsWith('/') ? path : `/${path}`;
  return `${API_BASE_URL}${normalizedPath}`;
}

export async function apiRequest<T>(
  path: string,
  options: RequestOptions<T> = {},
): Promise<{ data: T; latencyMs: number; url: string }> {
  const {
    method = 'GET',
    headers = {},
    body = null,
    timeoutMs = API_TIMEOUT_MS,
    signal,
    validate,
  } = options;

  const url = buildApiUrl(path);
  const controller = new AbortController();
  let didTimeout = false;

  const timeoutHandle = window.setTimeout(() => {
    didTimeout = true;
    controller.abort();
  }, timeoutMs);

  const forwardAbort = () => controller.abort();
  if (signal) {
    if (signal.aborted) {
      window.clearTimeout(timeoutHandle);
      throw new ApiClientError('Request was cancelled.', 'network', null, 'aborted');
    }
    signal.addEventListener('abort', forwardAbort, { once: true });
  }

  const startedAt = performance.now();

  try {
    const response = await fetch(url, {
      method,
      headers: {
        Accept: 'application/json',
        ...headers,
      },
      body,
      cache: 'no-store',
      signal: controller.signal,
    });

    const latencyMs = Math.max(1, Math.round(performance.now() - startedAt));

    if (!response.ok) {
      let message = `API responded with HTTP ${response.status}.`;
      let code = 'http_error';

      try {
        const errorJson = (await response.json()) as ApiErrorPayload;
        if (errorJson.error?.message) {
          message = errorJson.error.message;
        }
        if (errorJson.error?.code) {
          code = errorJson.error.code;
        }
      } catch {
        // Keep concise HTTP status fallback when response is not JSON.
      }

      throw new ApiClientError(message, 'http', response.status, code);
    }

    let payload: unknown;
    try {
      payload = await response.json();
    } catch {
      throw new ApiClientError(
        'Received an unreadable response from the API server.',
        'invalid_response',
        response.status,
      );
    }

    if (validate && !validate(payload)) {
      throw new ApiClientError(
        'API response did not match the expected schema.',
        'invalid_response',
        response.status,
      );
    }

    return { data: payload as T, latencyMs, url };
  } catch (error) {
    if (error instanceof ApiClientError) {
      throw error;
    }

    if (error instanceof DOMException && error.name === 'AbortError') {
      if (didTimeout) {
        throw new ApiClientError(
          `Request timed out after ${Math.round(timeoutMs / 1000)}s.`,
          'timeout',
        );
      }
      throw new ApiClientError('Request was cancelled.', 'network', null, 'aborted');
    }

    throw new ApiClientError(
      'Unable to reach the backend API. Confirm the FastAPI server is running.',
      'network',
    );
  } finally {
    window.clearTimeout(timeoutHandle);
    signal?.removeEventListener('abort', forwardAbort);
  }
}
