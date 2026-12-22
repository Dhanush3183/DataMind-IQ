import { apiRequest } from '@/services/apiClient';
import type { AnalysisConfig } from '@/types/analysis';
import type {
  CopilotChatResponse,
  CopilotMessage,
  CopilotStatusResponse,
} from '@/types/copilot';
import type { ColumnRole } from '@/types/dataset';
import type { ForecastConfig } from '@/types/forecast';
import { COPILOT_TIMEOUT_MS } from '@/utils/constants';

function isCopilotStatusResponse(payload: unknown): payload is CopilotStatusResponse {
  if (typeof payload !== 'object' || payload === null) return false;
  const obj = payload as Record<string, unknown>;
  return typeof obj.configured === 'boolean' && typeof obj.model === 'string';
}

function isCopilotChatResponse(payload: unknown): payload is CopilotChatResponse {
  if (typeof payload !== 'object' || payload === null) return false;
  const obj = payload as Record<string, unknown>;
  if (typeof obj.status !== 'string' || typeof obj.conversation_id !== 'string') return false;
  if (typeof obj.message !== 'object' || obj.message === null) return false;
  const msg = obj.message as Record<string, unknown>;
  return msg.role === 'assistant' && typeof msg.content === 'string';
}

export async function fetchCopilotStatus(signal?: AbortSignal): Promise<CopilotStatusResponse> {
  const { data } = await apiRequest<CopilotStatusResponse>('/api/v1/copilot/status', {
    method: 'GET',
    signal,
    validate: isCopilotStatusResponse,
  });
  return data;
}

export interface SendCopilotOptions {
  question: string;
  history: CopilotMessage[];
  maxHistoryTurns?: number;
  sheetName?: string | null;
  columnRoleMappings?: Record<string, ColumnRole>;
  analysisConfig?: AnalysisConfig;
  forecastConfig?: ForecastConfig;
  conversationId?: string;
  activeSection?: string;
  selectedMetric?: string | null;
  signal?: AbortSignal;
}

export async function sendCopilotQuestion(
  file: File,
  options: SendCopilotOptions,
): Promise<CopilotChatResponse> {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('question', options.question);

  const maxMsgs = Math.max(2, (options.maxHistoryTurns ?? 10) * 2);
  const boundedHistory = options.history
    .filter((m) => m.role === 'user' || (m.role === 'assistant' && m.status !== 'error'))
    .slice(-maxMsgs)
    .map((m) => ({
      role: m.role,
      content: m.content.slice(0, 2500),
    }));
  formData.append('conversation_history', JSON.stringify(boundedHistory));

  if (options.sheetName) {
    formData.append('sheet_name', options.sheetName);
  }
  if (options.columnRoleMappings && Object.keys(options.columnRoleMappings).length > 0) {
    formData.append('column_role_mappings', JSON.stringify(options.columnRoleMappings));
  }
  if (options.analysisConfig && Object.keys(options.analysisConfig).length > 0) {
    formData.append('analysis_configuration', JSON.stringify(options.analysisConfig));
  }
  if (options.forecastConfig && Object.keys(options.forecastConfig).length > 0) {
    formData.append('forecast_configuration', JSON.stringify(options.forecastConfig));
  }
  if (options.conversationId) {
    formData.append('conversation_id', options.conversationId);
  }
  if (options.activeSection) {
    formData.append('active_section', options.activeSection);
  }
  if (options.selectedMetric) {
    formData.append('selected_metric', options.selectedMetric);
  }

  const { data } = await apiRequest<CopilotChatResponse>('/api/v1/copilot/chat', {
    method: 'POST',
    body: formData,
    timeoutMs: COPILOT_TIMEOUT_MS,
    signal: options.signal,
    validate: isCopilotChatResponse,
  });
  return data;
}
