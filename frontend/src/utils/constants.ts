const rawApiBaseUrl = import.meta.env.VITE_API_BASE_URL?.trim();

export const API_BASE_URL = (rawApiBaseUrl || 'http://localhost:8000').replace(/\/+$/, '');

export const API_TIMEOUT_MS = 8000;
export const UPLOAD_TIMEOUT_MS = 60000;
export const COPILOT_TIMEOUT_MS = 90000;
export const REPORT_TIMEOUT_MS = 120000;
export const HEALTH_POLL_INTERVAL_MS = 30000;

export const UPLOAD_LIMITS = {
  maxFileSizeMb: 10,
  maxFileSizeBytes: 10 * 1024 * 1024,
  maxRows: 50000,
  maxColumns: 30,
  maxPreviewRows: 100,
  supportedExtensions: ['.csv', '.xlsx'] as const,
} as const;

export const APP_INFO = {
  name: 'DataMind IQ',
  tagline: "Your AI Data Scientist. Understand Your Data. Predict What's Next.",
  shortTagline: 'Business Intelligence',
  version: '0.1.0',
  phaseLabel: 'AI Analytics Platform',
} as const;
