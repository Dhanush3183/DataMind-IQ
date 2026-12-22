export interface ApiErrorPayload {
  error?: {
    code?: string;
    message?: string;
    status_code?: number;
  };
}

export interface HealthResponse {
  status: 'ok';
  service: string;
  version: string;
}

export type ConnectionState = 'connecting' | 'connected' | 'disconnected';

export interface BackendHealthStatus {
  state: ConnectionState;
  data: HealthResponse | null;
  error: string | null;
  lastCheckedAt: Date | null;
  latencyMs: number | null;
  endpointUrl: string;
}
