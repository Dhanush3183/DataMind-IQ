import { createContext, useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { runDatasetAnalysis } from '@/services/analysisService';
import { ApiClientError } from '@/services/apiClient';
import { fetchCopilotStatus, sendCopilotQuestion } from '@/services/copilotService';
import { fetchDatasetPreviewPage, uploadAndProfileDataset } from '@/services/datasetService';
import {
  runDatasetForecast,
  runForecastInventory,
  runForecastSimulation,
} from '@/services/forecastService';
import type { AnalysisConfig } from '@/types/analysis';
import type { CopilotMessage } from '@/types/copilot';
import type { ColumnRole } from '@/types/dataset';
import type { ForecastConfig, InventoryConfig, ScenarioConfig } from '@/types/forecast';
import type {
  ProfileUploadOptions,
  RunAnalysisOptions,
  RunForecastOptions,
  SessionContextValue,
  SessionState,
} from '@/types/session';
import { UPLOAD_LIMITS } from '@/utils/constants';
import { validateClientFile } from '@/utils/format';

function createSessionId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `session-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

const DEFAULT_SCENARIO_CONFIG: ScenarioConfig = {
  adjustment_percentage: 20,
  price_adjustment_percentage: null,
  optimistic_pct: 20,
  conservative_pct: -15,
};

const DEFAULT_INVENTORY_CONFIG: InventoryConfig = {
  safety_stock: 0,
  safety_stock_is_user_assumption: true,
  reserved_stock: 0,
  product_assumptions: [],
};

function buildEmptySession(resetCount: number): SessionState {
  return {
    sessionId: createSessionId(),
    startedAt: new Date().toISOString(),
    status: 'empty',
    hasDataset: false,
    hasAnalysis: false,
    hasForecast: false,
    resetCount,

    selectedFile: null,
    filename: null,
    fileType: null,
    fileSizeBytes: null,
    selectedSheet: null,
    availableSheets: [],
    emptySheets: [],
    datasetProfile: null,
    datasetPreview: null,
    columnRoleMappings: {},
    uploadStatus: 'idle',
    isProfiling: false,
    isPreviewLoading: false,
    activeDatasetLoaded: false,
    errorMessage: null,
    previewErrorMessage: null,

    analysisConfig: {},
    analysisResults: null,
    isAnalyzing: false,
    analysisErrorMessage: null,

    forecastConfig: {},
    forecastResults: null,
    isForecasting: false,
    forecastErrorMessage: null,
    scenarioConfig: { ...DEFAULT_SCENARIO_CONFIG },
    simulationResults: null,
    isSimulating: false,
    simulationErrorMessage: null,
    inventoryConfig: { ...DEFAULT_INVENTORY_CONFIG, product_assumptions: [] },
    inventoryResults: null,
    isCheckingInventory: false,
    inventoryErrorMessage: null,

    copilotConversationId: createSessionId(),
    copilotStatus: null,
    isCopilotSending: false,
    copilotStage: 'idle',
    copilotErrorMessage: null,
    chatHistory: [],
    reportState: null,
  };
}

export const SessionContext = createContext<SessionContextValue | null>(null);

interface SessionProviderProps {
  children: ReactNode;
}

export function SessionProvider({ children }: SessionProviderProps) {
  const [session, setSession] = useState<SessionState>(() => buildEmptySession(0));
  const [lastClearedAt, setLastClearedAt] = useState<string | null>(null);

  const sessionGenerationRef = useRef(0);
  const analysisGenerationRef = useRef(0);
  const forecastGenerationRef = useRef(0);
  const simGenerationRef = useRef(0);
  const invGenerationRef = useRef(0);
  const copilotGenerationRef = useRef(0);

  const profileAbortRef = useRef<AbortController | null>(null);
  const previewAbortRef = useRef<AbortController | null>(null);
  const analysisAbortRef = useRef<AbortController | null>(null);
  const forecastAbortRef = useRef<AbortController | null>(null);
  const simAbortRef = useRef<AbortController | null>(null);
  const invAbortRef = useRef<AbortController | null>(null);
  const copilotAbortRef = useRef<AbortController | null>(null);

  const sessionRef = useRef(session);
  sessionRef.current = session;

  const abortInFlight = useCallback(() => {
    profileAbortRef.current?.abort();
    profileAbortRef.current = null;
    previewAbortRef.current?.abort();
    previewAbortRef.current = null;
    analysisAbortRef.current?.abort();
    analysisAbortRef.current = null;
    forecastAbortRef.current?.abort();
    forecastAbortRef.current = null;
    simAbortRef.current?.abort();
    simAbortRef.current = null;
    invAbortRef.current?.abort();
    invAbortRef.current = null;
    copilotAbortRef.current?.abort();
    copilotAbortRef.current = null;
  }, []);

  useEffect(() => abortInFlight, [abortInFlight]);

  const bumpAllGenerations = useCallback(() => {
    sessionGenerationRef.current += 1;
    analysisGenerationRef.current += 1;
    forecastGenerationRef.current += 1;
    simGenerationRef.current += 1;
    invGenerationRef.current += 1;
    copilotGenerationRef.current += 1;
  }, []);

  const runAnalysis = useCallback(async (options: RunAnalysisOptions = {}): Promise<boolean> => {
    const current = sessionRef.current;
    const targetFile = options.fileOverride ?? current.selectedFile;
    if (!targetFile) return false;

    analysisAbortRef.current?.abort();
    const sessionGen = sessionGenerationRef.current;
    const analysisGen = ++analysisGenerationRef.current;
    const controller = new AbortController();
    analysisAbortRef.current = controller;

    const effectiveConfig = options.configOverride ?? current.analysisConfig;
    const effectiveSheet =
      options.sheetNameOverride !== undefined ? options.sheetNameOverride : current.selectedSheet;
    const effectiveRoles = options.roleMappingsOverride ?? current.columnRoleMappings;

    setSession((prev) => ({
      ...prev,
      analysisConfig: effectiveConfig,
      isAnalyzing: true,
      analysisErrorMessage: null,
    }));

    try {
      const result = await runDatasetAnalysis(targetFile, {
        sheetName: effectiveSheet,
        columnRoleMappings: effectiveRoles,
        analysisConfig: effectiveConfig,
        signal: controller.signal,
      });

      if (
        sessionGen !== sessionGenerationRef.current ||
        analysisGen !== analysisGenerationRef.current ||
        controller.signal.aborted
      ) {
        return false;
      }

      setSession((prev) => ({
        ...prev,
        analysisResults: result,
        hasAnalysis: true,
        isAnalyzing: false,
        analysisErrorMessage: null,
      }));
      return true;
    } catch (error) {
      if (
        sessionGen !== sessionGenerationRef.current ||
        analysisGen !== analysisGenerationRef.current ||
        controller.signal.aborted
      ) {
        return false;
      }
      if (error instanceof ApiClientError && error.code === 'aborted') return false;

      setSession((prev) => ({
        ...prev,
        isAnalyzing: false,
        analysisErrorMessage:
          error instanceof Error ? error.message : 'Unable to run exploratory analysis.',
      }));
      return false;
    } finally {
      if (analysisAbortRef.current === controller) analysisAbortRef.current = null;
    }
  }, []);

  const runForecast = useCallback(async (options: RunForecastOptions = {}): Promise<boolean> => {
    const current = sessionRef.current;
    if (!current.selectedFile) return false;

    forecastAbortRef.current?.abort();
    simAbortRef.current?.abort();
    invAbortRef.current?.abort();
    const sessionGen = sessionGenerationRef.current;
    const forecastGen = ++forecastGenerationRef.current;
    simGenerationRef.current += 1;
    invGenerationRef.current += 1;
    const controller = new AbortController();
    forecastAbortRef.current = controller;

    const effectiveConfig = options.configOverride ?? current.forecastConfig;

    setSession((prev) => ({
      ...prev,
      forecastConfig: effectiveConfig,
      isForecasting: true,
      forecastErrorMessage: null,
      simulationResults: null,
      simulationErrorMessage: null,
      inventoryResults: null,
      inventoryErrorMessage: null,
    }));

    try {
      const result = await runDatasetForecast(current.selectedFile, {
        sheetName: current.selectedSheet,
        columnRoleMappings: current.columnRoleMappings,
        forecastConfig: effectiveConfig,
        signal: controller.signal,
      });

      if (
        sessionGen !== sessionGenerationRef.current ||
        forecastGen !== forecastGenerationRef.current ||
        controller.signal.aborted
      ) {
        return false;
      }

      setSession((prev) => ({
        ...prev,
        forecastResults: result,
        hasForecast: result.status === 'success',
        isForecasting: false,
        forecastErrorMessage: null,
      }));
      return true;
    } catch (error) {
      if (
        sessionGen !== sessionGenerationRef.current ||
        forecastGen !== forecastGenerationRef.current ||
        controller.signal.aborted
      ) {
        return false;
      }
      if (error instanceof ApiClientError && error.code === 'aborted') return false;

      setSession((prev) => ({
        ...prev,
        isForecasting: false,
        forecastErrorMessage:
          error instanceof Error ? error.message : 'Unable to execute forecasting pipeline.',
      }));
      return false;
    } finally {
      if (forecastAbortRef.current === controller) forecastAbortRef.current = null;
    }
  }, []);

  const runSimulation = useCallback(async (scenarioOverride?: ScenarioConfig): Promise<boolean> => {
    const current = sessionRef.current;
    if (!current.selectedFile) return false;

    simAbortRef.current?.abort();
    const sessionGen = sessionGenerationRef.current;
    const simGen = ++simGenerationRef.current;
    const controller = new AbortController();
    simAbortRef.current = controller;

    const effectiveScenario = scenarioOverride ?? current.scenarioConfig;

    setSession((prev) => ({
      ...prev,
      scenarioConfig: effectiveScenario,
      isSimulating: true,
      simulationErrorMessage: null,
    }));

    try {
      const result = await runForecastSimulation(current.selectedFile, {
        sheetName: current.selectedSheet,
        columnRoleMappings: current.columnRoleMappings,
        forecastConfig: current.forecastConfig,
        scenarioConfig: effectiveScenario,
        signal: controller.signal,
      });

      if (
        sessionGen !== sessionGenerationRef.current ||
        simGen !== simGenerationRef.current ||
        controller.signal.aborted
      ) {
        return false;
      }

      setSession((prev) => ({
        ...prev,
        simulationResults: result,
        isSimulating: false,
        simulationErrorMessage: null,
      }));
      return true;
    } catch (error) {
      if (
        sessionGen !== sessionGenerationRef.current ||
        simGen !== simGenerationRef.current ||
        controller.signal.aborted
      ) {
        return false;
      }
      if (error instanceof ApiClientError && error.code === 'aborted') return false;

      setSession((prev) => ({
        ...prev,
        isSimulating: false,
        simulationErrorMessage:
          error instanceof Error ? error.message : 'Unable to run scenario simulation.',
      }));
      return false;
    } finally {
      if (simAbortRef.current === controller) simAbortRef.current = null;
    }
  }, []);

  const runInventoryCheck = useCallback(async (inventoryOverride?: InventoryConfig): Promise<boolean> => {
    const current = sessionRef.current;
    if (!current.selectedFile) return false;

    invAbortRef.current?.abort();
    const sessionGen = sessionGenerationRef.current;
    const invGen = ++invGenerationRef.current;
    const controller = new AbortController();
    invAbortRef.current = controller;

    const effectiveInv = inventoryOverride ?? current.inventoryConfig;

    setSession((prev) => ({
      ...prev,
      inventoryConfig: effectiveInv,
      isCheckingInventory: true,
      inventoryErrorMessage: null,
    }));

    try {
      const result = await runForecastInventory(current.selectedFile, {
        sheetName: current.selectedSheet,
        columnRoleMappings: current.columnRoleMappings,
        forecastConfig: current.forecastConfig,
        inventoryConfig: effectiveInv,
        signal: controller.signal,
      });

      if (
        sessionGen !== sessionGenerationRef.current ||
        invGen !== invGenerationRef.current ||
        controller.signal.aborted
      ) {
        return false;
      }

      setSession((prev) => ({
        ...prev,
        inventoryResults: result,
        isCheckingInventory: false,
        inventoryErrorMessage: null,
      }));
      return true;
    } catch (error) {
      if (
        sessionGen !== sessionGenerationRef.current ||
        invGen !== invGenerationRef.current ||
        controller.signal.aborted
      ) {
        return false;
      }
      if (error instanceof ApiClientError && error.code === 'aborted') return false;

      setSession((prev) => ({
        ...prev,
        isCheckingInventory: false,
        inventoryErrorMessage:
          error instanceof Error ? error.message : 'Unable to evaluate inventory guidance.',
      }));
      return false;
    } finally {
      if (invAbortRef.current === controller) invAbortRef.current = null;
    }
  }, []);

  const refreshCopilotStatus = useCallback(async () => {
    try {
      const status = await fetchCopilotStatus();
      setSession((prev) => ({ ...prev, copilotStatus: status }));
    } catch {
      // Leave status null gracefully when backend is unreachable.
    }
  }, []);

  const clearCopilotConversation = useCallback(() => {
    copilotAbortRef.current?.abort();
    copilotAbortRef.current = null;
    copilotGenerationRef.current += 1;
    setSession((prev) => ({
      ...prev,
      copilotConversationId: createSessionId(),
      isCopilotSending: false,
      copilotStage: 'idle',
      copilotErrorMessage: null,
      chatHistory: [],
    }));
  }, []);

  const sendCopilotMessage = useCallback(async (rawQuestion: string): Promise<boolean> => {
    const current = sessionRef.current;
    const question = rawQuestion.trim();
    if (!current.selectedFile || !current.activeDatasetLoaded || !question) return false;
    if (current.isCopilotSending) return false;

    const sessionGen = sessionGenerationRef.current;
    const copilotGen = ++copilotGenerationRef.current;
    const controller = new AbortController();
    copilotAbortRef.current = controller;

    const userMessage: CopilotMessage = {
      id: createSessionId(),
      role: 'user',
      content: question,
      createdAt: new Date().toISOString(),
    };
    const priorHistory = current.chatHistory;

    setSession((prev) => ({
      ...prev,
      chatHistory: [...prev.chatHistory, userMessage],
      isCopilotSending: true,
      copilotStage: 'preparing',
      copilotErrorMessage: null,
    }));

    // Subtle honest stage progression tied to waiting on backend Gemini + tool execution.
    const stageTimer = window.setTimeout(() => {
      if (
        sessionGen === sessionGenerationRef.current &&
        copilotGen === copilotGenerationRef.current &&
        !controller.signal.aborted
      ) {
        setSession((prev) =>
          prev.isCopilotSending ? { ...prev, copilotStage: 'analyzing' } : prev,
        );
      }
    }, 350);

    try {
      const response = await sendCopilotQuestion(current.selectedFile, {
        question,
        history: priorHistory,
        maxHistoryTurns: current.copilotStatus?.max_history_turns ?? 10,
        sheetName: current.selectedSheet,
        columnRoleMappings: current.columnRoleMappings,
        analysisConfig: current.analysisConfig,
        forecastConfig: current.forecastConfig,
        conversationId: current.copilotConversationId,
        activeSection: 'copilot',
        selectedMetric:
          current.forecastConfig.target_column ?? current.analysisConfig.primary_metric ?? null,
        signal: controller.signal,
      });

      window.clearTimeout(stageTimer);
      if (
        sessionGen !== sessionGenerationRef.current ||
        copilotGen !== copilotGenerationRef.current ||
        controller.signal.aborted
      ) {
        return false;
      }

      const assistantMessage: CopilotMessage = {
        id: createSessionId(),
        role: 'assistant',
        content: response.message.content,
        createdAt: new Date().toISOString(),
        status: response.status,
        agentActivity: response.agent_activity ?? [],
        workflowSummary: response.workflow_summary ?? null,
        evidence: response.evidence,
        recommendations: response.recommendations ?? [],
        usedTools: response.used_tools,
        visualization: response.visualization,
        visualizations:
          response.visualizations && response.visualizations.length > 0
            ? response.visualizations
            : response.visualization
              ? [response.visualization]
              : [],
        suggestedFollowups: response.suggested_followups,
        warnings: response.warnings,
        metadata: response.metadata,
        executionMetadata: response.execution_metadata ?? null,
      };

      setSession((prev) => ({
        ...prev,
        chatHistory: [...prev.chatHistory, assistantMessage],
        isCopilotSending: false,
        copilotStage: 'idle',
        copilotErrorMessage: null,
      }));
      return response.status === 'success';
    } catch (error) {
      window.clearTimeout(stageTimer);
      if (
        sessionGen !== sessionGenerationRef.current ||
        copilotGen !== copilotGenerationRef.current ||
        controller.signal.aborted
      ) {
        return false;
      }
      if (error instanceof ApiClientError && error.code === 'aborted') return false;

      const msg =
        error instanceof Error
          ? error.message
          : 'DataMind Copilot could not complete this request.';

      setSession((prev) => ({
        ...prev,
        isCopilotSending: false,
        copilotStage: 'idle',
        copilotErrorMessage: msg,
        chatHistory: [
          ...prev.chatHistory,
          {
            id: createSessionId(),
            role: 'assistant',
            content: msg,
            createdAt: new Date().toISOString(),
            status: 'error',
          },
        ],
      }));
      return false;
    } finally {
      window.clearTimeout(stageTimer);
      if (copilotAbortRef.current === controller) copilotAbortRef.current = null;
    }
  }, []);

  const selectFile = useCallback(
    (file: File): { valid: boolean; error?: string } => {
      abortInFlight();
      bumpAllGenerations();

      const check = validateClientFile(file);
      if (!check.valid) {
        setSession((prev) => ({
          ...buildEmptySession(prev.resetCount),
          filename: file.name,
          fileSizeBytes: file.size,
          uploadStatus: 'error',
          errorMessage: check.error,
        }));
        return { valid: false, error: check.error };
      }

      setSession((prev) => ({
        ...buildEmptySession(prev.resetCount),
        selectedFile: file,
        filename: file.name,
        fileType: check.fileType,
        fileSizeBytes: file.size,
        uploadStatus: 'file_selected',
      }));
      return { valid: true };
    },
    [abortInFlight, bumpAllGenerations],
  );

  const removeSelectedFile = useCallback(() => {
    abortInFlight();
    bumpAllGenerations();
    setSession((prev) => buildEmptySession(prev.resetCount));
  }, [abortInFlight, bumpAllGenerations]);

  const submitForProfiling = useCallback(
    async (options: ProfileUploadOptions = {}): Promise<boolean> => {
      const targetFile = options.file ?? sessionRef.current.selectedFile;
      if (!targetFile) return false;
      if (sessionRef.current.isProfiling && !options.sheetName) return false;

      abortInFlight();
      bumpAllGenerations();
      const generation = sessionGenerationRef.current;
      const controller = new AbortController();
      profileAbortRef.current = controller;

      const requestedSheet =
        options.sheetName !== undefined ? options.sheetName : sessionRef.current.selectedSheet;

      setSession((prev) => ({
        ...prev,
        selectedFile: targetFile,
        filename: targetFile.name,
        fileSizeBytes: targetFile.size,
        selectedSheet: requestedSheet ?? null,
        uploadStatus: requestedSheet ? 'processing' : 'uploading',
        isProfiling: true,
        analysisConfig: {},
        analysisResults: null,
        hasAnalysis: false,
        analysisErrorMessage: null,
        forecastConfig: {},
        forecastResults: null,
        hasForecast: false,
        forecastErrorMessage: null,
        simulationResults: null,
        simulationErrorMessage: null,
        inventoryResults: null,
        inventoryErrorMessage: null,
        errorMessage: null,
        previewErrorMessage: null,
      }));

      try {
        const result = await uploadAndProfileDataset(
          targetFile,
          requestedSheet,
          controller.signal,
        );

        if (generation !== sessionGenerationRef.current || controller.signal.aborted) {
          return false;
        }

        if (result.status === 'sheet_selection_required') {
          setSession((prev) => ({
            ...prev,
            selectedFile: targetFile,
            filename: result.filename,
            fileType: 'xlsx',
            fileSizeBytes: result.file_size_bytes,
            availableSheets: result.sheets,
            emptySheets: result.empty_sheets,
            selectedSheet: null,
            datasetProfile: null,
            datasetPreview: null,
            uploadStatus: 'sheet_selection_required',
            isProfiling: false,
            activeDatasetLoaded: false,
            hasDataset: false,
            errorMessage: null,
          }));
          return true;
        }

        const initialMappings: Record<string, ColumnRole> = {};
        for (const col of result.columns) {
          initialMappings[col.name] = col.suggested_role;
        }

        setSession((prev) => ({
          ...prev,
          status: 'active',
          hasDataset: true,
          activeDatasetLoaded: true,
          selectedFile: targetFile,
          filename: result.dataset.filename,
          fileType: result.dataset.file_type,
          fileSizeBytes: result.dataset.file_size_bytes,
          selectedSheet: result.dataset.selected_sheet,
          availableSheets: result.dataset.available_sheets,
          datasetProfile: result,
          datasetPreview: result.preview,
          columnRoleMappings: initialMappings,
          analysisConfig: {},
          analysisResults: null,
          hasAnalysis: false,
          forecastConfig: {},
          forecastResults: null,
          hasForecast: false,
          uploadStatus: 'ready',
          isProfiling: false,
          errorMessage: null,
          previewErrorMessage: null,
          analysisErrorMessage: null,
          copilotConversationId: createSessionId(),
          chatHistory: [],
          isCopilotSending: false,
          copilotStage: 'idle',
          copilotErrorMessage: null,
        }));

        options.onSuccess?.();
        void runAnalysis({
          fileOverride: targetFile,
          sheetNameOverride: result.dataset.selected_sheet,
          roleMappingsOverride: initialMappings,
          configOverride: {},
        });
        return true;
      } catch (error) {
        if (generation !== sessionGenerationRef.current || controller.signal.aborted) {
          return false;
        }
        if (error instanceof ApiClientError && error.code === 'aborted') return false;

        setSession((prev) => ({
          ...prev,
          uploadStatus: 'error',
          isProfiling: false,
          errorMessage:
            error instanceof Error
              ? error.message
              : 'Unable to process the uploaded dataset. Please try again.',
        }));
        return false;
      } finally {
        if (profileAbortRef.current === controller) profileAbortRef.current = null;
      }
    },
    [abortInFlight, bumpAllGenerations, runAnalysis],
  );

  const updateAnalysisConfig = useCallback((partial: Partial<AnalysisConfig>) => {
    setSession((prev) => ({
      ...prev,
      analysisConfig: { ...prev.analysisConfig, ...partial },
    }));
  }, []);

  const updateForecastConfig = useCallback((partial: Partial<ForecastConfig>) => {
    setSession((prev) => ({
      ...prev,
      forecastConfig: { ...prev.forecastConfig, ...partial },
    }));
  }, []);

  const fetchPreviewPage = useCallback(
    async (offset: number, limit: number = UPLOAD_LIMITS.maxPreviewRows): Promise<boolean> => {
      const current = sessionRef.current;
      if (!current.selectedFile || !current.activeDatasetLoaded) return false;

      previewAbortRef.current?.abort();
      const generation = sessionGenerationRef.current;
      const controller = new AbortController();
      previewAbortRef.current = controller;

      setSession((prev) => ({
        ...prev,
        isPreviewLoading: true,
        previewErrorMessage: null,
      }));

      try {
        const result = await fetchDatasetPreviewPage(
          current.selectedFile,
          offset,
          Math.min(limit, UPLOAD_LIMITS.maxPreviewRows),
          current.selectedSheet,
          controller.signal,
        );

        if (generation !== sessionGenerationRef.current || controller.signal.aborted) {
          return false;
        }

        setSession((prev) => ({
          ...prev,
          datasetPreview: result.preview,
          isPreviewLoading: false,
          previewErrorMessage: null,
        }));
        return true;
      } catch (error) {
        if (generation !== sessionGenerationRef.current || controller.signal.aborted) {
          return false;
        }
        if (error instanceof ApiClientError && error.code === 'aborted') return false;

        setSession((prev) => ({
          ...prev,
          isPreviewLoading: false,
          previewErrorMessage:
            error instanceof Error ? error.message : 'Could not load the requested preview page.',
        }));
        return false;
      } finally {
        if (previewAbortRef.current === controller) previewAbortRef.current = null;
      }
    },
    [],
  );

  const setColumnRoleOverride = useCallback((columnName: string, role: ColumnRole) => {
    setSession((prev) => ({
      ...prev,
      columnRoleMappings: { ...prev.columnRoleMappings, [columnName]: role },
    }));
  }, []);

  const resetColumnRoleOverride = useCallback((columnName: string) => {
    setSession((prev) => {
      const original = prev.datasetProfile?.columns.find((c) => c.name === columnName);
      if (!original) return prev;
      return {
        ...prev,
        columnRoleMappings: {
          ...prev.columnRoleMappings,
          [columnName]: original.suggested_role,
        },
      };
    });
  }, []);

  const replaceActiveDataset = useCallback(() => {
    abortInFlight();
    bumpAllGenerations();
    setSession((prev) => buildEmptySession(prev.resetCount));
  }, [abortInFlight, bumpAllGenerations]);

  const clearSession = useCallback(() => {
    abortInFlight();
    bumpAllGenerations();
    setSession((previous) => buildEmptySession(previous.resetCount + 1));
    setLastClearedAt(new Date().toISOString());
  }, [abortInFlight, bumpAllGenerations]);

  const dismissClearNotice = useCallback(() => {
    setLastClearedAt(null);
  }, []);

  const value = useMemo<SessionContextValue>(
    () => ({
      session,
      lastClearedAt,
      selectFile,
      removeSelectedFile,
      submitForProfiling,
      runAnalysis,
      updateAnalysisConfig,
      runForecast,
      updateForecastConfig,
      runSimulation,
      runInventoryCheck,
      refreshCopilotStatus,
      sendCopilotMessage,
      clearCopilotConversation,
      fetchPreviewPage,
      setColumnRoleOverride,
      resetColumnRoleOverride,
      replaceActiveDataset,
      clearSession,
      dismissClearNotice,
    }),
    [
      session,
      lastClearedAt,
      selectFile,
      removeSelectedFile,
      submitForProfiling,
      runAnalysis,
      updateAnalysisConfig,
      runForecast,
      updateForecastConfig,
      runSimulation,
      runInventoryCheck,
      refreshCopilotStatus,
      sendCopilotMessage,
      clearCopilotConversation,
      fetchPreviewPage,
      setColumnRoleOverride,
      resetColumnRoleOverride,
      replaceActiveDataset,
      clearSession,
      dismissClearNotice,
    ],
  );

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}
