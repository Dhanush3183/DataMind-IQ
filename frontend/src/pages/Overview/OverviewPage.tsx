import {
  BarChart3,
  Database,
  FileText,
  Info,
  LineChart,
  Sparkles,
  TrendingUp,
} from 'lucide-react';
import { FeatureCard, type FeatureAccent } from '@/components/common/FeatureCard';
import { DatasetUploadWorkspace } from '@/components/dataset/DatasetUploadWorkspace';
import { Badge } from '@/components/ui/badge';
import { Card } from '@/components/ui/card';
import { useSession } from '@/hooks/useSession';
import { APP_INFO } from '@/utils/constants';
import { formatNumber, formatPercentage } from '@/utils/format';

const WORKSPACE_FEATURES: readonly {
  icon: typeof BarChart3;
  title: string;
  description: string;
  statusLabel: string;
  accent: FeatureAccent;
  to: string;
  capabilities: readonly string[];
}[] = [
  {
    icon: BarChart3,
    title: 'Intelligent Data Analysis',
    description:
      'Automated profiling, adaptive KPIs, historical trends, category comparisons, correlations, statistical anomaly detection, and interactive Plotly charts.',
    statusLabel: 'Active',
    accent: 'analytics',
    to: '/analysis',
    capabilities: [
      'Automatic schema, type & role detection',
      'EDA, KPIs, trends, correlations & outlier detection',
      'Interactive lazy-loaded Plotly visualizations',
    ],
  },
  {
    icon: TrendingUp,
    title: 'Predictive Forecasting',
    description:
      'PredictIQ chronological backtesting across 6 baseline, statistical, and Scikit-learn models with empirical uncertainty, explainability, simulations, and inventory guidance.',
    statusLabel: 'Active',
    accent: 'forecast',
    to: '/forecasting',
    capabilities: [
      'Expanding-window validation (MAE, RMSE, WAPE, sMAPE)',
      'Empirical uncertainty bands & model explainability',
      'Grouped demand, What-if simulator & inventory planning',
    ],
  },
  {
    icon: Sparkles,
    title: 'Multi-Agent AI Copilot',
    description:
      'LangGraph Supervisor and specialist agents coordinating dataset profiling, BI analytics, PredictIQ forecasting, scenarios, evidence validation, and recommendations via Gemini.',
    statusLabel: 'Active',
    accent: 'copilot',
    to: '/copilot',
    capabilities: [
      'Supervisor + specialist roles with strict tool permissions',
      'Dynamic fan-out, sequential top-N forecasting & critic checks',
      'Stateless execution (no checkpointers or chat storage)',
    ],
  },
  {
    icon: FileText,
    title: 'Business Intelligence Reports',
    description:
      'Generate downloadable Executive, Comprehensive, and Predictive PDF reports in memory using ReportLab vector charts, verified tables, and optional AI commentary.',
    statusLabel: 'Active',
    accent: 'report',
    to: '/reports',
    capabilities: [
      '3 report formats, 3 print-friendly themes, A4/Letter',
      'Native ReportLab vector charts & multi-page tables',
      'Compiled in memory — zero server report storage',
    ],
  },
];

export default function OverviewPage() {
  const { session } = useSession();
  const profile = session.datasetProfile;

  const statusItems = [
    {
      label: 'Dataset',
      value: profile
        ? `${formatNumber(profile.dataset.row_count, 0)} rows × ${profile.dataset.column_count} cols`
        : 'No dataset loaded',
      detail: profile
        ? `${profile.dataset.filename}${profile.dataset.selected_sheet ? ` · ${profile.dataset.selected_sheet}` : ''}`
        : 'Upload a CSV or XLSX file to begin profiling',
      icon: Database,
      iconStyle: 'border-[#C4DDD5] bg-[#E8F3EF] text-[#28685D]',
    },
    {
      label: 'Data Profile',
      value: profile
        ? `Completeness ${formatPercentage(profile.overview.completeness_percentage)}`
        : 'Awaiting upload',
      detail: profile
        ? `${formatNumber(profile.overview.missing_cells, 0)} missing cells · ${formatNumber(profile.overview.duplicate_row_count, 0)} duplicates`
        : 'Generated automatically after upload',
      icon: BarChart3,
      iconStyle: 'border-[#C8DCF0] bg-[#EDF4FB] text-[#2C629C]',
    },
    {
      label: 'Forecast',
      value:
        session.forecastResults?.status === 'success' && session.forecastResults.selected_model
          ? session.forecastResults.selected_model.display_name
          : 'Not generated yet',
      detail:
        session.forecastResults?.status === 'success' &&
        session.forecastResults.forecast_metadata.horizon
          ? `${session.forecastResults.forecast_metadata.horizon} ${session.forecastResults.forecast_metadata.frequency ?? ''} periods projected`
          : 'Run PredictIQ in the Forecasting workspace',
      icon: LineChart,
      iconStyle: 'border-[#D5D2F2] bg-[#F1F0FB] text-[#4F46A5]',
    },
  ];

  return (
    <div className="space-y-9">
      {/* Editorial warm hero section */}
      <section className="rounded-3xl border border-[#E9E5DC] bg-gradient-to-br from-white via-[#FAF9F6] to-[#F4F1EA] px-6 py-7 shadow-card sm:px-9 sm:py-9">
        <div className="max-w-3xl">
          <div className="mb-3 flex flex-wrap items-center gap-2">
            <Badge variant="brand">{APP_INFO.phaseLabel}</Badge>
            <Badge variant="default">In-memory session</Badge>
          </div>
          <h1 className="text-3xl font-bold tracking-tight text-[#26332F] sm:text-[38px] sm:leading-[1.12]">
            Your data. Clearer decisions.
          </h1>
          <p className="mt-3 max-w-2xl text-[15px] leading-relaxed text-[#535D57] sm:text-base">
            Transform raw CSV and Excel spreadsheets into verified KPIs, interactive analytics,
            chronological forecasts, multi-agent AI insights, and boardroom-ready PDF reports.
          </p>
        </div>
      </section>

      {/* Functional dataset upload workspace */}
      <section aria-labelledby="dataset-workspace-heading">
        <DatasetUploadWorkspace />
      </section>

      {/* Live workspace status */}
      <section aria-labelledby="workspace-status-heading" className="space-y-3.5">
        <div className="flex items-center justify-between">
          <h2
            id="workspace-status-heading"
            className="text-[11px] font-semibold tracking-[0.1em] text-[#666F69] uppercase"
          >
            Live Session Status
          </h2>
          <span className="font-mono text-[11px] text-[#666F69]">
            Session {session.sessionId.slice(0, 8)}
          </span>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          {statusItems.map((item) => {
            const Icon = item.icon;
            return (
              <Card key={item.label} className="card-interactive p-5">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-xs font-medium text-[#666F69]">{item.label}</p>
                    <p className="mt-1.5 text-[15px] font-semibold tracking-tight text-[#26332F] tabular-nums">
                      {item.value}
                    </p>
                    <p className="mt-1 truncate text-xs text-[#666F69]">{item.detail}</p>
                  </div>
                  <div
                    className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border ${item.iconStyle}`}
                  >
                    <Icon className="h-4.5 w-4.5" aria-hidden="true" />
                  </div>
                </div>
              </Card>
            );
          })}
        </div>
      </section>

      {/* Platform capabilities with direct navigation shortcuts */}
      <section aria-labelledby="capabilities-heading" className="space-y-4">
        <div>
          <h2
            id="capabilities-heading"
            className="text-lg font-bold tracking-tight text-[#26332F]"
          >
            Platform Capabilities
          </h2>
          <p className="mt-1 text-sm text-[#535D57]">
            Explore any workspace directly — upload a dataset above to unlock live analysis,
            forecasting, AI reasoning, and PDF generation.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {WORKSPACE_FEATURES.map((feature) => (
            <FeatureCard
              key={feature.title}
              icon={feature.icon}
              title={feature.title}
              description={feature.description}
              capabilities={[...feature.capabilities]}
              statusLabel={feature.statusLabel}
              accent={feature.accent}
              to={feature.to}
            />
          ))}
        </div>
      </section>

      {/* Transparent data handling & privacy note */}
      <section
        aria-label="Data handling notice"
        className="flex items-start gap-3.5 rounded-2xl border border-[#E9E5DC] bg-[#F8F5EF] px-5 py-4 text-xs leading-relaxed text-[#535D57]"
      >
        <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-[#C4DDD5] bg-[#E8F3EF] text-[#28685D]">
          <Info className="h-3.5 w-3.5" aria-hidden="true" />
        </div>
        <p>
          <span className="font-semibold text-[#26332F]">Session privacy note:</span> Uploaded files
          remain in browser memory only during your active session and are sent to the FastAPI
          backend hosting provider for temporary in-memory processing (this is not a fully local
          application). When using DataMind Copilot or AI-powered report insights, compact dataset
          metadata and aggregated analytical results are sent to Google Gemini (subject to the API
          provider&apos;s terms). No database, disk upload folder, or browser storage (localStorage,
          sessionStorage, or IndexedDB) is used. Refreshing or clicking Clear Session removes the
          active dataset and conversation.
        </p>
      </section>
    </div>
  );
}
