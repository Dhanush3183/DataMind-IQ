import type { AnalysisConfig, AnalysisRunResponse } from '@/types/analysis';
import type {
  CopilotMessage,
  CopilotStage,
  CopilotStatusResponse,
} from '@/types/copilot';
import type {
  ColumnRole,
  DatasetPreview,
  DatasetProfileResponse,
  FileType,
  UploadWorkflowStatus,
} from '@/types/dataset';
import type {
  ForecastConfig,
  ForecastRunResponse,
  InventoryConfig,
  InventoryRunResponse,
  ScenarioConfig,
  SimulationRunResponse,
} from '@/types/forecast';

/**
 * In-memory session state types.
 *
 * Strictly NO browser persistence (no localStorage, sessionStorage, or IndexedDB).
 */

export type SessionStatus = 'empty' | 'active';

export interface ChatMessageSlot {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  createdAt: string;
}

export interface SessionState {
  sessionId: string;
  startedAt: string;
  status: SessionStatus;
  hasDataset: boolean;
  hasAnalysis: boolean;
  hasForecast: boolean;
  resetCount: number;

  // Active dataset state (strictly in memory):
  selectedFile: File | null;
  filename: string | null;
  fileType: FileType | null;
  fileSizeBytes: number | null;
  selectedSheet: string | null;
  availableSheets: string[];
  emptySheets: string[];
  datasetProfile: DatasetProfileResponse | null;
  datasetPreview: DatasetPreview | null;
  columnRoleMappings: Record<string, ColumnRole>;
  uploadStatus: UploadWorkflowStatus;
  isProfiling: boolean;
  isPreviewLoading: boolean;
  activeDatasetLoaded: boolean;
  errorMessage: string | null;
  previewErrorMessage: string | null;

  // Analytical state (strictly in memory):
  analysisConfig: AnalysisConfig;
  analysisResults: AnalysisRunResponse | null;
  isAnalyzing: boolean;
  analysisErrorMessage: string | null;

  // PredictIQ forecasting state (strictly in memory):
  forecastConfig: ForecastConfig;
  forecastResults: ForecastRunResponse | null;
  isForecasting: boolean;
  forecastErrorMessage: string | null;
  scenarioConfig: ScenarioConfig;
  simulationResults: SimulationRunResponse | null;
  isSimulating: boolean;
  simulationErrorMessage: string | null;
  inventoryConfig: InventoryConfig;
  inventoryResults: InventoryRunResponse | null;
  isCheckingInventory: boolean;
  inventoryErrorMessage: string | null;

  // DataMind Copilot state (strictly in memory):
  copilotConversationId: string;
  copilotStatus: CopilotStatusResponse | null;
  isCopilotSending: boolean;
  copilotStage: CopilotStage;
  copilotErrorMessage: string | null;
  chatHistory: CopilotMessage[];

  // Multi-agent metadata slot (kept inline on Copilot messages):
  reportState: unknown | null;
}

export interface ProfileUploadOptions {
  file?: File;
  sheetName?: string | null;
  onSuccess?: () => void;
}

export interface RunAnalysisOptions {
  configOverride?: AnalysisConfig;
  fileOverride?: File;
  sheetNameOverride?: string | null;
  roleMappingsOverride?: Record<string, ColumnRole>;
}

export interface RunForecastOptions {
  configOverride?: ForecastConfig;
}

export interface SessionContextValue {
  session: SessionState;
  lastClearedAt: string | null;
  selectFile: (file: File) => { valid: boolean; error?: string };
  removeSelectedFile: () => void;
  submitForProfiling: (options?: ProfileUploadOptions) => Promise<boolean>;
  runAnalysis: (options?: RunAnalysisOptions) => Promise<boolean>;
  updateAnalysisConfig: (partial: Partial<AnalysisConfig>) => void;
  runForecast: (options?: RunForecastOptions) => Promise<boolean>;
  updateForecastConfig: (partial: Partial<ForecastConfig>) => void;
  runSimulation: (scenarioOverride?: ScenarioConfig) => Promise<boolean>;
  runInventoryCheck: (inventoryOverride?: InventoryConfig) => Promise<boolean>;
  refreshCopilotStatus: () => Promise<void>;
  sendCopilotMessage: (question: string) => Promise<boolean>;
  clearCopilotConversation: () => void;
  fetchPreviewPage: (offset: number, limit?: number) => Promise<boolean>;
  setColumnRoleOverride: (columnName: string, role: ColumnRole) => void;
  resetColumnRoleOverride: (columnName: string) => void;
  replaceActiveDataset: () => void;
  clearSession: () => void;
  dismissClearNotice: () => void;
}
