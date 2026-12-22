import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiClientError } from '@/services/apiClient';
import { fetchBackendHealth, getHealthEndpointUrl } from '@/services/healthService';
import type { BackendHealthStatus } from '@/types/api';
import { HEALTH_POLL_INTERVAL_MS } from '@/utils/constants';

export interface UseBackendHealthResult {
  health: BackendHealthStatus;
  checkHealth: () => Promise<void>;
}

export function useBackendHealth(): UseBackendHealthResult {
  const [health, setHealth] = useState<BackendHealthStatus>(() => ({
    state: 'connecting',
    data: null,
    error: null,
    lastCheckedAt: null,
    latencyMs: null,
    endpointUrl: getHealthEndpointUrl(),
  }));

  const activeRequestRef = useRef<AbortController | null>(null);
  const isMountedRef = useRef(true);

  const checkHealth = useCallback(async () => {
    activeRequestRef.current?.abort();
    const controller = new AbortController();
    activeRequestRef.current = controller;

    setHealth((previous) => ({
      ...previous,
      state: 'connecting',
      error: null,
    }));

    try {
      const { data, latencyMs, url } = await fetchBackendHealth(controller.signal);
      if (!isMountedRef.current || controller.signal.aborted) {
        return;
      }

      setHealth({
        state: 'connected',
        data,
        error: null,
        lastCheckedAt: new Date(),
        latencyMs,
        endpointUrl: url,
      });
    } catch (error) {
      if (!isMountedRef.current || controller.signal.aborted) {
        return;
      }

      if (error instanceof ApiClientError && error.code === 'aborted') {
        return;
      }

      const message =
        error instanceof Error
          ? error.message
          : 'Unable to verify backend connection.';

      setHealth({
        state: 'disconnected',
        data: null,
        error: message,
        lastCheckedAt: new Date(),
        latencyMs: null,
        endpointUrl: getHealthEndpointUrl(),
      });
    } finally {
      if (activeRequestRef.current === controller) {
        activeRequestRef.current = null;
      }
    }
  }, []);

  useEffect(() => {
    isMountedRef.current = true;
    void checkHealth();

    const intervalId = window.setInterval(() => {
      if (document.visibilityState === 'visible') {
        void checkHealth();
      }
    }, HEALTH_POLL_INTERVAL_MS);

    const handleVisibilityChange = () => {
      if (document.visibilityState === 'visible') {
        void checkHealth();
      }
    };

    document.addEventListener('visibilitychange', handleVisibilityChange);

    return () => {
      isMountedRef.current = false;
      activeRequestRef.current?.abort();
      window.clearInterval(intervalId);
      document.removeEventListener('visibilitychange', handleVisibilityChange);
    };
  }, [checkHealth]);

  return { health, checkHealth };
}
