import { useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  Boxes,
  CheckCircle2,
  FlaskConical,
  Gauge,
  Info,
  Layers,
  Loader2,
  Sparkles,
  TrendingUp,
  UploadCloud,
} from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { ForecastChart } from '@/components/charts/ForecastChart';
import { ValidationChart } from '@/components/charts/ValidationChart';
import { EmptyState } from '@/components/common/EmptyState';
import { ErrorState } from '@/components/common/ErrorState';
import { PageHeader } from '@/components/common/PageHeader';
import { SectionCard } from '@/components/common/SectionCard';
import { ExplainabilitySection } from '@/components/forecasting/ExplainabilitySection';
import { ForecastConfigPanel } from '@/components/forecasting/ForecastConfigPanel';
import { GroupedForecastSection } from '@/components/forecasting/GroupedForecastSection';
import { InventoryIntelligenceSection } from '@/components/forecasting/InventoryIntelligenceSection';
import { ModelComparisonSection } from '@/components/forecasting/ModelComparisonSection';
import { WhatIfSimulatorSection } from '@/components/forecasting/WhatIfSimulatorSection';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { useSession } from '@/hooks/useSession';
import type { ForecastConfig, ModelName, SuitabilityStatus } from '@/types/forecast';
import { cn } from '@/utils/cn';
import { formatNumber } from '@/utils/format';

type ForecastTabId = 'overview' | 'models' | 'explain' | 'groups' | 'simulator' | 'inventory';

const PIPELINE_STAGES = [
  'Preparing time series',
  'Checking model eligibility',
  'Performing historical backtesting',
  'Comparing forecasting models',
  'Selecting the suitable model',
  'Generating future predictions',
] as const;

const SUITABILITY_META: Record<
  SuitabilityStatus,
  { label: string; variant: 'success' | 'warning' | 'danger' | 'default' }
> = {
  suitable: { label: 'Suitable', variant: 'success' },
  suitable_with_warnings: { label: 'Suitable with warnings', variant: 'warning' },
  limited_history: { label: 'Limited historical data', variant: 'warning' },
  insufficient_data: { label: 'Insufficient data', variant: 'danger' },
  unsupported: { label: 'Unsupported structure', variant: 'danger' },
};

const FORECAST_TABS: readonly { id: ForecastTabId; label: string; icon: typeof TrendingUp }[] = [
  { id: 'overview', label: 'Overview', icon: TrendingUp },
  { id: 'models', label: 'Models & Validation', icon: Gauge },
  { id: 'explain', label: 'Explainability', icon: Sparkles },
  { id: 'groups', label: 'Grouped Demand', icon: Layers },
  { id: 'simulator', label: 'What-if Lab', icon: FlaskConical },
  { id: 'inventory', label: 'Inventory', icon: Boxes },
] as const;

export default function ForecastingPage() {
  const navigate = useNavigate();
  const {
    session,
    runForecast,
    runSimulation,
    runInventoryCheck,
  } = useSession();

  const [draftConfig, setDraftConfig] = useState<ForecastConfig>(session.forecastConfig);
  const [activeTab, setActiveTab] = useState<ForecastTabId>('overview');

  const profile = session.datasetProfile;
  const fc = session.forecastResults;

  // Populate initial column suggestions from profiling metadata when dataset changes.
  useEffect(() => {
    if (!profile) {
      setDraftConfig({});
      return;
    }

    const dateCols = profile.columns.filter((c) => {
      const role = session.columnRoleMappings[c.name] ?? c.suggested_role;
      return role === 'date' || c.inferred_type === 'datetime';
    });
    const numCols = profile.columns.filter((c) => {
      const role = session.columnRoleMappings[c.name] ?? c.suggested_role;
      return role !== 'ignore' && role !== 'identifier' && (c.inferred_type === 'numeric' || role === 'measure');
    });

    setDraftConfig((prev) => ({
      ...prev,
      date_column: prev.date_column ?? session.analysisResults?.options.date_columns[0]?.name ?? dateCols[0]?.name ?? null,
      target_column:
        prev.target_column ??
        (session.analysisResults?.analysis_metadata.resolved_config.primary_metric as string | null) ??
        numCols[0]?.name ??
        null,
    }));
  }, [profile, session.analysisResults, session.columnRoleMappings]);

  const dateColumnNames = useMemo(() => {
    if (fc?.suggestions.date_columns.length) return fc.suggestions.date_columns.map((c) => c.name);
    if (session.analysisResults?.options.date_columns.length) {
      return session.analysisResults.options.date_columns.map((c) => c.name);
    }
    return (
      profile?.columns
        .filter((c) => {
          const r = session.columnRoleMappings[c.name] ?? c.suggested_role;
          return r === 'date' || c.inferred_type === 'datetime';
        })
        .map((c) => c.name) ?? []
    );
  }, [fc, session.analysisResults, profile, session.columnRoleMappings]);

  const numericColumnNames = useMemo(() => {
    if (fc?.suggestions.numeric_columns.length) return fc.suggestions.numeric_columns.map((c) => c.name);
    if (session.analysisResults?.options.numeric_columns.length) {
      return session.analysisResults.options.numeric_columns.map((c) => c.name);
    }
    return (
      profile?.columns
        .filter((c) => {
          const r = session.columnRoleMappings[c.name] ?? c.suggested_role;
          return r !== 'ignore' && r !== 'identifier' && (c.inferred_type === 'numeric' || r === 'measure');
        })
        .map((c) => c.name) ?? []
    );
  }, [fc, session.analysisResults, profile, session.columnRoleMappings]);

  const dimensionColumnNames = useMemo(() => {
    if (fc?.suggestions.dimension_columns.length) {
      return fc.suggestions.dimension_columns.map((c) => c.name);
    }
    if (session.analysisResults?.options.dimension_columns.length) {
      return session.analysisResults.options.dimension_columns.map((c) => c.name);
    }
    return (
      profile?.columns
        .filter((c) => {
          const r = session.columnRoleMappings[c.name] ?? c.suggested_role;
          return r === 'dimension' || c.inferred_type === 'categorical';
        })
        .map((c) => c.name) ?? []
    );
  }, [fc, session.analysisResults, profile, session.columnRoleMappings]);

  if (!profile) {
    return (
      <div className="space-y-6">
        <PageHeader
          eyebrow="PREDICTIQ ENGINE"
          eyebrowClassName="text-[#4F46A5]"
          title="Predictive Intelligence"
          description="Understand future business performance through data-driven forecasting and intelligent simulations."
        />

        <EmptyState
          icon={TrendingUp}
          title="No dataset currently loaded"
          description="Upload a historical CSV or Excel (.xlsx) dataset on the Overview page to evaluate forecasting suitability, compare statistical and Scikit-learn models chronologically, and simulate business scenarios."
          meta={
            <>
              <Badge variant="forecast">6 candidate models</Badge>
              <Badge variant="default">Expanding-window backtesting</Badge>
              <Badge variant="default">What-if Lab</Badge>
            </>
          }
          action={
            <Button variant="forecast" onClick={() => navigate('/')}>
              <UploadCloud className="h-4 w-4" aria-hidden="true" />
              Upload a dataset
            </Button>
          }
        />
      </div>
    );
  }

  const handleRunForecast = () => {
    const cleanConfig: ForecastConfig = { ...draftConfig, manual_model: null };
    setDraftConfig(cleanConfig);
    void runForecast({ configOverride: cleanConfig });
  };

  const handleSelectManualModel = (modelId: ModelName) => {
    const next: ForecastConfig = { ...session.forecastConfig, manual_model: modelId };
    setDraftConfig(next);
    void runForecast({ configOverride: next });
  };

  const hasSeparatePriceQty = Boolean(
    fc?.suggestions.quantity_column &&
      fc?.suggestions.unit_price_column &&
      fc.forecast_metadata.target_column === fc.suggestions.quantity_column,
  );

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="PREDICTIQ ENGINE"
        eyebrowClassName="text-[#4F46A5]"
        title="Predictive Intelligence"
        description="Understand future business performance through data-driven forecasting and intelligent simulations."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="default">{profile.dataset.filename}</Badge>
            {profile.dataset.selected_sheet && (
              <Badge variant="forecast">Sheet: {profile.dataset.selected_sheet}</Badge>
            )}
          </div>
        }
      />

      {/* Configuration panel */}
      <ForecastConfigPanel
        draft={draftConfig}
        onChange={setDraftConfig}
        dateColumns={dateColumnNames}
        numericColumns={numericColumnNames}
        dimensionColumns={dimensionColumnNames}
        availableGroups={fc?.suggestions.available_groups ?? []}
        isForecasting={session.isForecasting}
        onRun={handleRunForecast}
      />

      {/* Honest stage-based loading indicator (no fake percentage progress) */}
      {session.isForecasting && (
        <div
          role="status"
          aria-live="polite"
          className="rounded-2xl border border-[#D5D2F2] bg-white p-5 shadow-card"
        >
          <div className="flex items-center gap-2.5 text-sm font-semibold text-[#26332F]">
            <Loader2 className="h-4 w-4 animate-spin text-[#4F46A5]" aria-hidden="true" />
            Executing PredictIQ forecasting pipeline in memory...
          </div>
          <ol className="mt-3 grid grid-cols-1 gap-2 text-xs text-[#535D57] sm:grid-cols-2 lg:grid-cols-3">
            {PIPELINE_STAGES.map((stage, idx) => (
              <li key={stage} className="flex items-center gap-2">
                <span className="font-mono text-[10px] font-semibold text-[#4F46A5]">{idx + 1}.</span>
                <span>{stage}</span>
              </li>
            ))}
          </ol>
        </div>
      )}

      {session.forecastErrorMessage && (
        <ErrorState
          title="Forecast request failed"
          description={session.forecastErrorMessage}
          action={
            <Button variant="secondary" size="sm" onClick={handleRunForecast}>
              Retry Forecast
            </Button>
          }
        />
      )}

      {/* Suitability Card (always visible once backend responds) */}
      {fc && (
        <section
          aria-label="Forecast suitability"
          className="rounded-xl border border-slate-200 bg-white p-5 shadow-card"
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-semibold tracking-wider text-slate-500 uppercase">
                Suitability:
              </span>
              <Badge variant={SUITABILITY_META[fc.suitability.status].variant}>
                {SUITABILITY_META[fc.suitability.status].label}
              </Badge>
              <Badge variant="default" className="capitalize">
                {fc.forecast_metadata.target_kind} target
              </Badge>
              {fc.forecast_metadata.frequency && (
                <Badge variant="default" className="capitalize">
                  {fc.forecast_metadata.frequency}
                </Badge>
              )}
            </div>
            <div className="font-mono text-[11px] text-slate-500">
              {fc.suitability.valid_observations} valid obs · {fc.suitability.observed_periods}{' '}
              observed periods · {fc.suitability.missing_periods} missing
            </div>
          </div>

          {fc.suitability.reason && (
            <p className="mt-2.5 text-sm text-rose-800">{fc.suitability.reason}</p>
          )}

          {fc.forecast_metadata.warnings.length > 0 && (
            <ul className="mt-3 space-y-1.5 text-xs text-amber-900">
              {fc.forecast_metadata.warnings.map((w) => (
                <li key={w} className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-1.5">
                  <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600" aria-hidden="true" />
                  <span>{w}</span>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}

      {/* Results tabs */}
      {fc && fc.status === 'success' && fc.forecast && fc.selected_model && fc.validation && (
        <>
          <div
            role="tablist"
            aria-label="Forecasting sections"
            className="flex gap-0.5 overflow-x-auto border-b border-slate-200 pb-px"
          >
            {FORECAST_TABS.map((tab) => {
              const Icon = tab.icon;
              const isActive = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  role="tab"
                  aria-selected={isActive}
                  onClick={() => setActiveTab(tab.id)}
                  className={cn(
                    'inline-flex shrink-0 items-center gap-1.5 border-b-2 px-3 py-2.5 text-[13px] font-medium whitespace-nowrap transition-colors cursor-pointer',
                    isActive
                      ? 'border-[#4F46A5] bg-[#F1F0FB]/60 text-[#40388C]'
                      : 'border-transparent text-[#535D57] hover:border-[#D8D2C5] hover:bg-[#F4F1EA]/60 hover:text-[#26332F]',
                  )}
                >
                  <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                  <span>{tab.label}</span>
                </button>
              );
            })}
          </div>

          <div role="tabpanel" className="space-y-6">
            {activeTab === 'overview' && (
              <>
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
                  <Card className="p-4">
                    <p className="text-xs font-medium text-slate-500">
                      {fc.forecast.total_is_applicable ? 'Predicted Total' : 'Average Predicted'}
                    </p>
                    <p className="mt-2 text-2xl font-semibold text-slate-900">
                      {formatNumber(
                        fc.forecast.total_is_applicable
                          ? fc.forecast.total_predicted
                          : fc.forecast.average_predicted,
                        2,
                      )}
                    </p>
                    <p className="mt-1 text-[11px] text-slate-500">
                      {fc.forecast_metadata.forecast_start} → {fc.forecast_metadata.forecast_end}
                    </p>
                  </Card>

                  <Card className="p-4">
                    <p className="text-xs font-medium text-slate-500">Avg Predicted / Period</p>
                    <p className="mt-2 text-2xl font-semibold text-slate-900">
                      {formatNumber(fc.forecast.average_predicted, 2)}
                    </p>
                    <p className="mt-1 text-[11px] text-slate-500">
                      Peak {formatNumber(fc.forecast.peak_value, 2)} ({fc.forecast.peak_period})
                    </p>
                  </Card>

                  <Card className="p-4">
                    <p className="text-xs font-medium text-slate-500">Selected Model</p>
                    <p className="mt-2 truncate text-lg font-semibold text-slate-900">
                      {fc.selected_model.display_name}
                    </p>
                    <p className="mt-1 text-[11px] text-slate-500">
                      {fc.selected_model.model_type === 'ml'
                        ? 'ML'
                        : fc.selected_model.model_type.charAt(0).toUpperCase() +
                          fc.selected_model.model_type.slice(1)}
                      {fc.selected_model.manual_override ? ' · manual override' : ' · auto-selected'}
                    </p>
                  </Card>

                  <Card className="p-4">
                    <p className="text-xs font-medium text-slate-500">Validation Accuracy</p>
                    <p className="mt-2 text-2xl font-semibold text-slate-900">
                      {fc.selected_model.metrics.wape !== null
                        ? `${fc.selected_model.metrics.wape.toFixed(2)}%`
                        : formatNumber(fc.selected_model.metrics.mae, 2)}
                    </p>
                    <p className="mt-1 text-[11px] text-slate-500">
                      {fc.selected_model.metrics.wape !== null ? 'WAPE' : 'MAE'} ·{' '}
                      {fc.validation.folds} fold(s) · h={fc.validation.validation_horizon}
                    </p>
                  </Card>
                </div>

                <SectionCard
                  title={`Historical vs Forecast — ${fc.forecast_metadata.target_column}`}
                  description={`Horizon: ${fc.forecast_metadata.horizon} ${fc.forecast_metadata.frequency} period(s) · Non-guaranteed empirical projection`}
                >
                  <ForecastChart
                    history={fc.history}
                    forecast={fc.forecast}
                    targetLabel={fc.forecast_metadata.target_column ?? 'Target'}
                  />
                  <p className="mt-3 flex items-start gap-2 border-t border-slate-100 pt-3 text-[11px] text-slate-500">
                    <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-400" aria-hidden="true" />
                    <span>{fc.forecast.interval_note}</span>
                  </p>
                </SectionCard>

                {fc.demand_intelligence?.enabled && (
                  <SectionCard
                    title={
                      fc.demand_intelligence.target_kind === 'demand'
                        ? 'Demand Intelligence'
                        : fc.demand_intelligence.target_kind === 'revenue'
                          ? 'Revenue Projection Summary'
                          : 'Target Projection Summary'
                    }
                    description="Distinguishes unit demand, financial revenue, and transaction volume honestly."
                  >
                    <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                      {fc.demand_intelligence.findings.map((f) => (
                        <div
                          key={f.title}
                          className="rounded-lg border border-slate-200 bg-slate-50/70 p-3.5"
                        >
                          <div className="flex items-center gap-2">
                            <CheckCircle2 className="h-3.5 w-3.5 text-blue-600" aria-hidden="true" />
                            <h4 className="text-xs font-semibold text-slate-900">{f.title}</h4>
                          </div>
                          <p className="mt-1 text-xs leading-relaxed text-slate-600">{f.detail}</p>
                        </div>
                      ))}
                    </div>
                  </SectionCard>
                )}
              </>
            )}

            {activeTab === 'models' && (
              <>
                <ModelComparisonSection
                  models={fc.model_comparison}
                  isForecasting={session.isForecasting}
                  onSelectManualModel={handleSelectManualModel}
                />

                <SectionCard
                  title={`Chronological Backtest Validation (${fc.validation.strategy.replace(/_/g, ' ')})`}
                  description={fc.validation.confidence_note}
                >
                  <ValidationChart points={fc.validation.points} />
                </SectionCard>
              </>
            )}

            {activeTab === 'explain' && fc.explainability && (
              <ExplainabilitySection explainability={fc.explainability} />
            )}

            {activeTab === 'groups' &&
              (fc.grouped_forecasts && fc.grouped_forecasts.enabled ? (
                <GroupedForecastSection
                  grouped={fc.grouped_forecasts}
                  targetLabel={fc.forecast_metadata.target_column ?? 'Target'}
                />
              ) : (
                <EmptyState
                  icon={Layers}
                  title="No grouped forecasts generated"
                  description={
                    fc.grouped_forecasts?.selection_note ??
                    'Choose a grouping column (e.g., Product or Region) in Forecast Configuration and click Run Forecast.'
                  }
                />
              ))}

            {activeTab === 'simulator' && (
              <WhatIfSimulatorSection
                scenarioConfig={session.scenarioConfig}
                simulationResults={session.simulationResults}
                hasSeparatePriceQty={hasSeparatePriceQty}
                isSimulating={session.isSimulating}
                errorMessage={session.simulationErrorMessage}
                onRunSimulation={(cfg) => void runSimulation(cfg)}
              />
            )}

            {activeTab === 'inventory' && (
              <InventoryIntelligenceSection
                stockColumnDetected={fc.suggestions.stock_column}
                eligibleGroups={
                  fc.grouped_forecasts?.enabled
                    ? fc.grouped_forecasts.groups.filter((g) => g.eligible).map((g) => g.group)
                    : []
                }
                inventoryResults={session.inventoryResults}
                isChecking={session.isCheckingInventory}
                errorMessage={session.inventoryErrorMessage}
                onRunInventory={(cfg) => void runInventoryCheck(cfg)}
              />
            )}
          </div>
        </>
      )}

      {!fc && !session.isForecasting && !session.forecastErrorMessage && (
        <EmptyState
          icon={TrendingUp}
          title="Ready to run PredictIQ"
          description="Confirm your date column, target measure, frequency, and horizon above, then click Run Forecast to train and chronologically compare baseline, statistical, and Scikit-learn models in memory."
        />
      )}
    </div>
  );
}
