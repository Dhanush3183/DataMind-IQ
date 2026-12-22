import { apiRequest } from '@/services/apiClient';
import type { ColumnRole } from '@/types/dataset';
import type {
  ForecastConfig,
  ForecastRunResponse,
  InventoryConfig,
  InventoryRunResponse,
  ScenarioConfig,
  SimulationRunResponse,
} from '@/types/forecast';
import { UPLOAD_TIMEOUT_MS } from '@/utils/constants';

export const FORECAST_RUN_ENDPOINT = '/api/v1/forecast/run';
export const FORECAST_SIMULATE_ENDPOINT = '/api/v1/forecast/simulate';
export const FORECAST_INVENTORY_ENDPOINT = '/api/v1/forecast/inventory';

function buildBaseFormData(
  file: File,
  sheetName?: string | null,
  roleMappings?: Record<string, ColumnRole>,
  forecastConfig?: ForecastConfig,
): FormData {
  const fd = new FormData();
  fd.append('file', file);
  if (sheetName && sheetName.trim()) fd.append('sheet_name', sheetName.trim());
  if (roleMappings && Object.keys(roleMappings).length > 0) {
    fd.append('column_role_mappings', JSON.stringify(roleMappings));
  }
  if (forecastConfig) {
    fd.append('forecast_config', JSON.stringify(forecastConfig));
  }
  return fd;
}

function isForecastResponse(payload: unknown): payload is ForecastRunResponse {
  if (typeof payload !== 'object' || payload === null) return false;
  const c = payload as Record<string, unknown>;
  return (
    (c.status === 'success' || c.status === 'unavailable') &&
    typeof c.suitability === 'object' &&
    c.suitability !== null &&
    typeof c.forecast_metadata === 'object' &&
    c.forecast_metadata !== null
  );
}

function isSimulationResponse(payload: unknown): payload is SimulationRunResponse {
  if (typeof payload !== 'object' || payload === null) return false;
  const c = payload as Record<string, unknown>;
  return (c.status === 'success' || c.status === 'unavailable') && Array.isArray(c.scenarios);
}

function isInventoryResponse(payload: unknown): payload is InventoryRunResponse {
  if (typeof payload !== 'object' || payload === null) return false;
  const c = payload as Record<string, unknown>;
  return (c.status === 'success' || c.status === 'unavailable') && Array.isArray(c.items);
}

export async function runDatasetForecast(
  file: File,
  options: {
    sheetName?: string | null;
    columnRoleMappings?: Record<string, ColumnRole>;
    forecastConfig?: ForecastConfig;
    signal?: AbortSignal;
  } = {},
): Promise<ForecastRunResponse> {
  const fd = buildBaseFormData(
    file,
    options.sheetName,
    options.columnRoleMappings,
    options.forecastConfig,
  );
  const { data } = await apiRequest<ForecastRunResponse>(FORECAST_RUN_ENDPOINT, {
    method: 'POST',
    body: fd,
    timeoutMs: UPLOAD_TIMEOUT_MS,
    signal: options.signal,
    validate: isForecastResponse,
  });
  return data;
}

export async function runForecastSimulation(
  file: File,
  options: {
    sheetName?: string | null;
    columnRoleMappings?: Record<string, ColumnRole>;
    forecastConfig?: ForecastConfig;
    scenarioConfig: ScenarioConfig;
    signal?: AbortSignal;
  },
): Promise<SimulationRunResponse> {
  const fd = buildBaseFormData(
    file,
    options.sheetName,
    options.columnRoleMappings,
    options.forecastConfig,
  );
  fd.append('scenario_config', JSON.stringify(options.scenarioConfig));
  const { data } = await apiRequest<SimulationRunResponse>(FORECAST_SIMULATE_ENDPOINT, {
    method: 'POST',
    body: fd,
    timeoutMs: UPLOAD_TIMEOUT_MS,
    signal: options.signal,
    validate: isSimulationResponse,
  });
  return data;
}

export async function runForecastInventory(
  file: File,
  options: {
    sheetName?: string | null;
    columnRoleMappings?: Record<string, ColumnRole>;
    forecastConfig?: ForecastConfig;
    inventoryConfig: InventoryConfig;
    signal?: AbortSignal;
  },
): Promise<InventoryRunResponse> {
  const fd = buildBaseFormData(
    file,
    options.sheetName,
    options.columnRoleMappings,
    options.forecastConfig,
  );
  fd.append('inventory_config', JSON.stringify(options.inventoryConfig));
  const { data } = await apiRequest<InventoryRunResponse>(FORECAST_INVENTORY_ENDPOINT, {
    method: 'POST',
    body: fd,
    timeoutMs: UPLOAD_TIMEOUT_MS,
    signal: options.signal,
    validate: isInventoryResponse,
  });
  return data;
}
