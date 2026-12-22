import { useState } from 'react';
import {
  Activity,
  BarChart3,
  Columns3,
  Grid3x3,
  Layers,
  LayoutGrid,
  Loader2,
  RefreshCw,
  ShieldAlert,
  SlidersHorizontal,
  Table2,
  TrendingUp,
  UploadCloud,
} from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { AnalysisSettingsPanel } from '@/components/analysis/AnalysisSettingsPanel';
import { AnomaliesTab } from '@/components/analysis/AnomaliesTab';
import { BusinessOverviewTab } from '@/components/analysis/BusinessOverviewTab';
import { CategoriesTab } from '@/components/analysis/CategoriesTab';
import { CorrelationsTab } from '@/components/analysis/CorrelationsTab';
import { TrendsTab } from '@/components/analysis/TrendsTab';
import { ConfirmDialog } from '@/components/common/ConfirmDialog';
import { EmptyState } from '@/components/common/EmptyState';
import { ErrorState } from '@/components/common/ErrorState';
import { LoadingIndicator } from '@/components/common/LoadingIndicator';
import { PageHeader } from '@/components/common/PageHeader';
import { AnalysisOverviewTab } from '@/components/dataset/AnalysisOverviewTab';
import { ColumnsTab } from '@/components/dataset/ColumnsTab';
import { DataPreviewTab } from '@/components/dataset/DataPreviewTab';
import { DataQualityTab } from '@/components/dataset/DataQualityTab';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { useSession } from '@/hooks/useSession';
import type { AnalysisConfig, AnomalyMethod, CorrelationMethod, TimeGranularity } from '@/types/analysis';
import { cn } from '@/utils/cn';
import { formatNumber } from '@/utils/format';

type AnalysisTabId =
  | 'overview'
  | 'trends'
  | 'categories'
  | 'correlations'
  | 'anomalies'
  | 'columns'
  | 'preview'
  | 'quality';

const TABS: readonly { id: AnalysisTabId; label: string; icon: typeof LayoutGrid }[] = [
  { id: 'overview', label: 'Overview', icon: LayoutGrid },
  { id: 'trends', label: 'Trends', icon: TrendingUp },
  { id: 'categories', label: 'Categories', icon: Layers },
  { id: 'correlations', label: 'Correlations', icon: Grid3x3 },
  { id: 'anomalies', label: 'Anomalies', icon: Activity },
  { id: 'columns', label: 'Columns', icon: Columns3 },
  { id: 'preview', label: 'Data Preview', icon: Table2 },
  { id: 'quality', label: 'Data Quality', icon: ShieldAlert },
] as const;

export default function AnalysisPage() {
  const navigate = useNavigate();
  const {
    session,
    runAnalysis,
    fetchPreviewPage,
    setColumnRoleOverride,
    resetColumnRoleOverride,
    replaceActiveDataset,
  } = useSession();

  const [activeTab, setActiveTab] = useState<AnalysisTabId>('overview');
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [replaceDialogOpen, setReplaceDialogOpen] = useState(false);

  const profile = session.datasetProfile;
  const preview = session.datasetPreview;
  const analysis = session.analysisResults;

  if (!profile || !preview) {
    return (
      <div className="space-y-6">
        <PageHeader
          eyebrow="Business Intelligence"
          eyebrowClassName="text-[#2C629C]"
          title="Data Analysis"
          description="Explore dataset structure, business KPIs, historical trends, category comparisons, correlations, statistical outliers, and data-quality diagnostics."
        />

        <EmptyState
          icon={BarChart3}
          title="No dataset currently loaded"
          description="Upload a CSV or Excel (.xlsx) file on the Overview page to automatically profile data quality and run exploratory business intelligence analysis."
          action={
            <Button onClick={() => navigate('/')}>
              <UploadCloud className="h-4 w-4" aria-hidden="true" />
              Upload a dataset
            </Button>
          }
        />
      </div>
    );
  }

  const { dataset, quality } = profile;

  const handleConfirmReplace = () => {
    setReplaceDialogOpen(false);
    setSettingsOpen(false);
    replaceActiveDataset();
    navigate('/');
  };

  const handleApplyConfig = (nextConfig: AnalysisConfig) => {
    setSettingsOpen(false);
    void runAnalysis({ configOverride: nextConfig });
  };

  const handleResetConfig = () => {
    setSettingsOpen(false);
    void runAnalysis({ configOverride: {} });
  };

  const handleChangeGranularity = (granularity: TimeGranularity) => {
    void runAnalysis({
      configOverride: { ...session.analysisConfig, time_granularity: granularity },
    });
  };

  const handleChangeCorrelationMethod = (method: CorrelationMethod) => {
    void runAnalysis({
      configOverride: { ...session.analysisConfig, correlation_method: method },
    });
  };

  const handleChangeAnomalySelection = (column: string, method: AnomalyMethod) => {
    void runAnalysis({
      configOverride: {
        ...session.analysisConfig,
        anomaly_column: column,
        anomaly_method: method,
      },
    });
  };

  const analysisStatusBadge = session.isAnalyzing ? (
    <Badge variant="analytics" className="gap-1.5">
      <Loader2 className="h-3 w-3 animate-spin" aria-hidden="true" />
      Analyzing...
    </Badge>
  ) : session.analysisErrorMessage ? (
    <Badge variant="danger">Analysis error</Badge>
  ) : analysis ? (
    <Badge variant="success">Analysis ready</Badge>
  ) : (
    <Badge variant="default">Profile ready</Badge>
  );

  return (
    <div className="space-y-6">
      {/* Dataset summary & action header */}
      <div className="flex flex-col gap-4 border-b border-slate-200/80 pb-5 lg:flex-row lg:items-end lg:justify-between">
        <div className="min-w-0">
          <div className="mb-2 flex flex-wrap items-center gap-2">
            {analysisStatusBadge}
            <Badge variant="default">{dataset.file_type.toUpperCase()}</Badge>
            {dataset.selected_sheet && (
              <Badge variant="analytics">Sheet: {dataset.selected_sheet}</Badge>
            )}
            <Badge variant="default">In-memory session</Badge>
          </div>
          <h1 className="truncate text-2xl font-bold tracking-tight text-[#26332F] sm:text-[28px]">
            {dataset.filename}
          </h1>
          <p className="mt-1 text-sm text-[#535D57]">
            {formatNumber(dataset.row_count, 0)} rows · {formatNumber(dataset.column_count, 0)}{' '}
            columns · Stateless Python analytics
          </p>
        </div>

        <div className="flex shrink-0 flex-wrap items-center gap-2">
          {analysis && (
            <Button
              variant={settingsOpen ? 'analytics' : 'secondary'}
              size="sm"
              onClick={() => setSettingsOpen((open) => !open)}
            >
              <SlidersHorizontal className="h-3.5 w-3.5" aria-hidden="true" />
              Settings
            </Button>
          )}
          <Button
            variant="analytics"
            size="sm"
            disabled={session.isAnalyzing}
            onClick={() => void runAnalysis()}
          >
            <RefreshCw
              className={cn('h-3.5 w-3.5', session.isAnalyzing && 'animate-spin')}
              aria-hidden="true"
            />
            Re-run Analysis
          </Button>
          <Button variant="secondary" size="sm" onClick={() => setReplaceDialogOpen(true)}>
            <UploadCloud className="h-3.5 w-3.5" aria-hidden="true" />
            Upload another file
          </Button>
        </div>
      </div>

      {/* Collapsible Analysis Settings panel */}
      {analysis && (
        <AnalysisSettingsPanel
          open={settingsOpen}
          options={analysis.options}
          resolvedConfig={analysis.analysis_metadata.resolved_config}
          currentConfig={session.analysisConfig}
          isAnalyzing={session.isAnalyzing}
          onApply={handleApplyConfig}
          onResetDefaults={handleResetConfig}
          onClose={() => setSettingsOpen(false)}
        />
      )}

      {/* Analysis error banner (keeps profiling & quality tabs usable) */}
      {session.analysisErrorMessage && (
        <ErrorState
          title="Analysis could not complete"
          description={session.analysisErrorMessage}
          action={
            <Button variant="secondary" size="sm" onClick={() => void runAnalysis()}>
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Retry Analysis
            </Button>
          }
        />
      )}

      {/* Section tabs */}
      <div
        role="tablist"
        aria-label="Data analysis sections"
        className="flex gap-0.5 overflow-x-auto border-b border-slate-200 pb-px"
      >
        {TABS.map((tab) => {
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
                'inline-flex shrink-0 items-center gap-1.5 rounded-t-lg border-b-2 px-3 py-2.5 text-[13px] font-medium whitespace-nowrap transition-all duration-150 cursor-pointer',
                isActive
                  ? 'border-[#2C629C] bg-[#EDF4FB]/60 text-[#224E7E]'
                  : 'border-transparent text-[#535D57] hover:border-[#D8D2C5] hover:bg-[#F4F1EA]/60 hover:text-[#26332F]',
              )}
            >
              <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              <span>{tab.label}</span>
              {tab.id === 'quality' && quality.warnings.length > 0 && (
                <span className="rounded-full bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800">
                  {quality.warnings.length}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {/* Active tab panel */}
      <div role="tabpanel">
        {activeTab === 'overview' && (
          <div className="space-y-8">
            {session.isAnalyzing && !analysis ? (
              <LoadingIndicator label="Running exploratory data analysis and building KPIs..." />
            ) : analysis ? (
              <BusinessOverviewTab analysis={analysis} />
            ) : (
              <div className="rounded-xl border border-dashed border-slate-300 bg-white p-6 text-center">
                <p className="text-sm text-slate-600">
                  Analytical calculations have not completed yet.
                </p>
                <div className="mt-4">
                  <Button variant="analytics" onClick={() => void runAnalysis()} disabled={session.isAnalyzing}>
                    Run Analysis
                  </Button>
                </div>
              </div>
            )}

            {/* Preserved dataset completeness & metadata overview */}
            <AnalysisOverviewTab
              profile={profile}
              columnRoleMappings={session.columnRoleMappings}
              onSelectTab={(tab) => setActiveTab(tab)}
            />
          </div>
        )}

        {activeTab === 'trends' &&
          (analysis ? (
            <TrendsTab
              trends={analysis.trends}
              isAnalyzing={session.isAnalyzing}
              onChangeGranularity={handleChangeGranularity}
            />
          ) : session.isAnalyzing ? (
            <LoadingIndicator label="Computing historical trends..." />
          ) : (
            <EmptyState
              icon={TrendingUp}
              title="Run analysis to view trends"
              description="Click Re-run Analysis to aggregate historical periods."
            />
          ))}

        {activeTab === 'categories' &&
          (analysis ? (
            <CategoriesTab categories={analysis.categories} />
          ) : session.isAnalyzing ? (
            <LoadingIndicator label="Computing category comparisons..." />
          ) : (
            <EmptyState
              icon={Layers}
              title="Run analysis to view categories"
              description="Click Re-run Analysis to compare dimensions."
            />
          ))}

        {activeTab === 'correlations' &&
          (analysis ? (
            <CorrelationsTab
              correlations={analysis.correlations}
              isAnalyzing={session.isAnalyzing}
              onChangeMethod={handleChangeCorrelationMethod}
            />
          ) : session.isAnalyzing ? (
            <LoadingIndicator label="Computing pairwise correlations..." />
          ) : (
            <EmptyState
              icon={Grid3x3}
              title="Run analysis to view correlations"
              description="Click Re-run Analysis to generate the correlation matrix."
            />
          ))}

        {activeTab === 'anomalies' &&
          (analysis ? (
            <AnomaliesTab
              anomalies={analysis.anomalies}
              isAnalyzing={session.isAnalyzing}
              onChangeSelection={handleChangeAnomalySelection}
            />
          ) : session.isAnalyzing ? (
            <LoadingIndicator label="Running statistical outlier detection..." />
          ) : (
            <EmptyState
              icon={Activity}
              title="Run analysis to view outliers"
              description="Click Re-run Analysis to detect IQR or MAD anomalies."
            />
          ))}

        {activeTab === 'columns' && (
          <ColumnsTab
            columns={profile.columns}
            columnRoleMappings={session.columnRoleMappings}
            onChangeRole={setColumnRoleOverride}
            onResetRole={resetColumnRoleOverride}
          />
        )}

        {activeTab === 'preview' && (
          <DataPreviewTab
            preview={preview}
            isLoading={session.isPreviewLoading}
            errorMessage={session.previewErrorMessage}
            onFetchPage={fetchPreviewPage}
          />
        )}

        {activeTab === 'quality' && <DataQualityTab profile={profile} />}
      </div>

      <ConfirmDialog
        open={replaceDialogOpen}
        title="Replace active dataset?"
        description="Uploading a different file clears the current dataset, profile, preview, analysis results, settings, and manual column-role mappings from memory."
        confirmLabel="Replace dataset"
        onCancel={() => setReplaceDialogOpen(false)}
        onConfirm={handleConfirmReplace}
      />
    </div>
  );
}
