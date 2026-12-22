import { useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Database,
  Download,
  FileBarChart2,
  FileText,
  Info,
  Loader2,
  Palette,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  TrendingUp,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { PageHeader } from '@/components/common/PageHeader';
import { SectionCard } from '@/components/common/SectionCard';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { useSession } from '@/hooks/useSession';
import {
  fetchReportPreview,
  generateAndDownloadPdfReport,
} from '@/services/reportService';
import type {
  GeneratedPdfResult,
  ReportPageSize,
  ReportPreviewResponse,
  ReportSectionId,
  ReportTheme,
  ReportType,
} from '@/types/report';
import { formatFileSize } from '@/utils/format';

const REPORT_TYPES: Array<{
  id: ReportType;
  title: string;
  subtitle: string;
  audience: string;
  icon: typeof FileText;
  description: string;
}> = [
  {
    id: 'executive',
    title: 'Executive Business Report',
    subtitle: '4–8 pages · Concise',
    audience: 'Founders & Decision-Makers',
    icon: FileText,
    description:
      'Focused executive summary, top KPIs, key period shifts, forecast outlook, data-quality alerts, and prioritized recommendations.',
  },
  {
    id: 'comprehensive',
    title: 'Comprehensive Analytics Report',
    subtitle: '10–20 pages · Thorough',
    audience: 'Analysts & Business Teams',
    icon: FileBarChart2,
    description:
      'Complete analytical record including schema, data quality, KPIs, product/regional comparisons, correlations, anomalies, forecasts, scenarios, and methodology.',
  },
  {
    id: 'predictive',
    title: 'Predictive Intelligence Report',
    subtitle: '6–12 pages · Forecasting',
    audience: 'Planning & Operations',
    icon: TrendingUp,
    description:
      'PredictIQ-focused document covering model selection, chronological validation, actual-vs-forecast bands, grouped demand, scenarios, and inventory planning.',
  },
];

const THEMES: Array<{ id: ReportTheme; label: string; desc: string; swatch: string }> = [
  { id: 'corporate_blue', label: 'Corporate Blue', desc: 'Navy cover, blue accents, crisp white pages.', swatch: 'bg-blue-700' },
  { id: 'minimal_professional', label: 'Minimal Professional', desc: 'Clean white cover, slate ink-saving layout.', swatch: 'bg-slate-800' },
  { id: 'dark_executive', label: 'Dark Executive', desc: 'Charcoal cover, emerald accents, readable body.', swatch: 'bg-emerald-600' },
];

export default function ReportsPage() {
  const { session } = useSession();
  const hasDataset = session.activeDatasetLoaded && session.selectedFile !== null;

  const [reportType, setReportType] = useState<ReportType>('executive');
  const [selectedSections, setSelectedSections] = useState<ReportSectionId[]>([]);
  const [theme, setTheme] = useState<ReportTheme>('corporate_blue');
  const [pageSize, setPageSize] = useState<ReportPageSize>('a4');
  const [includeAi, setIncludeAi] = useState(false);
  const [title, setTitle] = useState('Business Intelligence Report');
  const [subtitle, setSubtitle] = useState('');
  const [organization, setOrganization] = useState('');
  const [preparedBy, setPreparedBy] = useState('');
  const [reportingPeriod, setReportingPeriod] = useState('');
  const [confidentiality, setConfidentiality] = useState('');

  const [preview, setPreview] = useState<ReportPreviewResponse | null>(null);
  const [isLoadingPreview, setIsLoadingPreview] = useState(false);
  const [previewError, setPreviewError] = useState<string | null>(null);

  const [isGenerating, setIsGenerating] = useState(false);
  const [genStage, setGenStage] = useState<string>('');
  const [genError, setGenError] = useState<string | null>(null);
  const [lastResult, setLastResult] = useState<GeneratedPdfResult | null>(null);

  const abortRef = useRef<AbortController | null>(null);

  // Reset all report state cleanly when dataset is cleared or changed.
  useEffect(() => {
    abortRef.current?.abort();
    setPreview(null);
    setPreviewError(null);
    setLastResult(null);
    setGenError(null);
    setIsGenerating(false);
    setGenStage('');
    if (session.filename) {
      const cleanBase = session.filename.replace(/\.[^.]+$/, '').replace(/[_-]+/g, ' ');
      setTitle(`${cleanBase} — BI Report`.slice(0, 100));
    } else {
      setTitle('Business Intelligence Report');
    }
  }, [session.sessionId, session.filename]);

  // Fetch genuine section availability & forecast status whenever dataset or reportType changes.
  useEffect(() => {
    if (!hasDataset || !session.selectedFile) return;

    const controller = new AbortController();
    let cancelled = false;
    setIsLoadingPreview(true);
    setPreviewError(null);

    void fetchReportPreview(session.selectedFile, {
      sheetName: session.selectedSheet,
      columnRoleMappings: session.columnRoleMappings,
      analysisConfig: session.analysisConfig,
      forecastConfig: session.forecastConfig,
      inventoryConfig: session.inventoryConfig,
      reportConfig: {
        report_type: reportType,
        theme,
        page_size: pageSize,
        include_ai_insights: includeAi,
        scenario_adjustment_pct: session.scenarioConfig.adjustment_percentage || 20,
        metadata: { title: title.trim() || 'Business Intelligence Report' },
      },
      signal: controller.signal,
    })
      .then((res) => {
        if (cancelled) return;
        setPreview(res);
        setSelectedSections(
          res.available_sections.filter((s) => s.default_enabled).map((s) => s.id),
        );
        setIsLoadingPreview(false);
      })
      .catch((err) => {
        if (cancelled || controller.signal.aborted) return;
        setPreviewError(err instanceof Error ? err.message : 'Unable to inspect report availability.');
        setIsLoadingPreview(false);
      });

    return () => {
      cancelled = true;
      controller.abort();
    };
  }, [
    hasDataset,
    session.selectedFile,
    session.selectedSheet,
    reportType,
  ]);

  const enabledSectionsList = useMemo(() => {
    if (!preview) return [];
    const availSet = new Set(preview.available_sections.filter((s) => s.available).map((s) => s.id));
    return selectedSections.filter((id) => availSet.has(id));
  }, [preview, selectedSections]);

  const toggleSection = (id: ReportSectionId) => {
    setSelectedSections((prev) =>
      prev.includes(id) ? prev.filter((s) => s !== id) : [...prev, id],
    );
  };

  const handleGenerate = async () => {
    if (!session.selectedFile || isGenerating || enabledSectionsList.length === 0) return;

    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setIsGenerating(true);
    setGenError(null);
    setLastResult(null);
    setGenStage('Preparing dataset & calculating verified metrics...');

    const stageTimer = window.setTimeout(() => {
      if (!controller.signal.aborted) {
        setGenStage(
          includeAi
            ? 'Running AI executive commentary & compiling vector charts into PDF...'
            : 'Rendering vector charts, tables & building PDF in memory...',
        );
      }
    }, 900);

    try {
      const result = await generateAndDownloadPdfReport(session.selectedFile, {
        sheetName: session.selectedSheet,
        columnRoleMappings: session.columnRoleMappings,
        analysisConfig: session.analysisConfig,
        forecastConfig: session.forecastConfig,
        inventoryConfig: session.inventoryConfig,
        reportConfig: {
          report_type: reportType,
          sections: enabledSectionsList,
          theme,
          page_size: pageSize,
          include_ai_insights: includeAi,
          scenario_adjustment_pct: session.scenarioConfig.adjustment_percentage || 20,
          metadata: {
            title: title.trim() || 'Business Intelligence Report',
            subtitle: subtitle.trim() || undefined,
            organization: organization.trim() || undefined,
            prepared_by: preparedBy.trim() || undefined,
            reporting_period: reportingPeriod.trim() || undefined,
            confidentiality_label: confidentiality.trim() || undefined,
          },
        },
        signal: controller.signal,
      });

      window.clearTimeout(stageTimer);
      setLastResult(result);
      setIsGenerating(false);
      setGenStage('');
    } catch (err) {
      window.clearTimeout(stageTimer);
      if (controller.signal.aborted) return;
      setGenError(err instanceof Error ? err.message : 'PDF generation failed.');
      setIsGenerating(false);
      setGenStage('');
    } finally {
      if (abortRef.current === controller) abortRef.current = null;
    }
  };

  if (!hasDataset) {
    return (
      <div className="space-y-6">
        <PageHeader
          eyebrow="ReportLab PDF Studio"
          eyebrowClassName="text-[#C25E3A]"
          title="Business Intelligence Reports"
          description="Transform your data analysis and predictive insights into comprehensive business reports."
        />
        <div className="flex min-h-[340px] flex-col items-center justify-center rounded-2xl border border-dashed border-[#D8D2C5] bg-white px-6 py-12 text-center shadow-card">
          <div className="mb-4 flex h-13 w-13 items-center justify-center rounded-2xl border border-[#F0D0C1] bg-[#FDF2EC] text-[#C25E3A]">
            <FileText className="h-6 w-6" aria-hidden="true" />
          </div>
          <h2 className="text-base font-semibold text-[#26332F]">
            Load a dataset to create a PDF report
          </h2>
          <p className="mt-2 max-w-md text-sm leading-relaxed text-[#535D57]">
            Upload a CSV or Excel dataset on the Overview page first. Reports are compiled strictly
            in memory using ReportLab and downloaded directly without server storage.
          </p>
          <Link
            to="/"
            className="mt-5 inline-flex items-center justify-center rounded-xl bg-[#C25E3A] px-4 py-2 text-sm font-medium text-white shadow-sm transition-colors hover:bg-[#A94E2E]"
          >
            Go to Overview Upload
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="ReportLab PDF Studio"
        eyebrowClassName="text-[#C25E3A]"
        title="Business Intelligence Report Studio"
        description="Create professional reports from your business analytics, predictions, and AI-powered insights."
        actions={
          <Badge variant="report" className="max-w-[260px] truncate">
            <Database className="mr-1 h-3 w-3 shrink-0" aria-hidden="true" />
            {session.filename}
            {session.selectedSheet ? ` · ${session.selectedSheet}` : ''}
          </Badge>
        }
      />

      {/* Transparent privacy & stateless notice */}
      <div className="flex items-start gap-2.5 rounded-xl border border-slate-200 bg-white px-4 py-3 text-xs leading-relaxed text-slate-600 shadow-xs">
        <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" aria-hidden="true" />
        <p>
          <span className="font-semibold text-slate-800">In-memory PDF generation:</span> Reports
          are compiled inside a temporary server buffer and streamed straight to your browser
          download. No generated PDFs or uploaded datasets are stored on disk or in a database.
        </p>
      </div>

      {/* Step 1: Choose report type */}
      <SectionCard
        title="1. Choose Report Type"
        description="Select the format and depth suited to your audience."
      >
        <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
          {REPORT_TYPES.map((rt) => {
            const Icon = rt.icon;
            const selected = reportType === rt.id;
            const disabled = rt.id === 'predictive' && preview !== null && !preview.forecast_available;

            return (
              <button
                key={rt.id}
                type="button"
                disabled={disabled}
                onClick={() => setReportType(rt.id)}
                className={`flex flex-col items-start rounded-2xl border p-4 text-left transition-all duration-150 ${
                  selected
                    ? 'border-[#C25E3A] bg-[#FDF2EC]/70 ring-1 ring-[#C25E3A] shadow-card'
                    : disabled
                      ? 'cursor-not-allowed border-[#E9E5DC] bg-[#F8F5EF] opacity-60'
                      : 'cursor-pointer border-[#E9E5DC] bg-white hover:border-[#E4B49E] hover:bg-[#FAF9F6]'
                }`}
              >
                <div className="flex w-full items-center justify-between gap-2">
                  <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-[#F0D0C1] bg-[#FDF2EC] text-[#C25E3A]">
                    <Icon className="h-4 w-4" aria-hidden="true" />
                  </div>
                  <Badge variant={selected ? 'report' : disabled ? 'warning' : 'default'}>
                    {disabled ? 'Forecast unavailable' : rt.subtitle}
                  </Badge>
                </div>
                <p className="mt-3 text-sm font-semibold text-[#26332F]">{rt.title}</p>
                <p className="mt-0.5 text-[11px] font-medium text-[#A94E2E]">{rt.audience}</p>
                <p className="mt-2 text-xs leading-relaxed text-slate-600">{rt.description}</p>
                {disabled && preview?.forecast_reason && (
                  <p className="mt-2 text-[11px] text-amber-800">{preview.forecast_reason}</p>
                )}
              </button>
            );
          })}
        </div>
      </SectionCard>

      {/* Step 2: Configure sections */}
      <SectionCard
        title="2. Configure Included Sections"
        description="Unavailable sections are automatically disabled with explanations."
        headerAction={
          isLoadingPreview ? (
            <span className="inline-flex items-center gap-1.5 text-xs text-slate-500">
              <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
              Checking dataset…
            </span>
          ) : (
            <Badge variant="default">
              {enabledSectionsList.length} selected
            </Badge>
          )
        }
      >
        {previewError && (
          <div className="mb-3 rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-800">
            {previewError}
          </div>
        )}

        {preview && (
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {preview.available_sections.map((sec) => {
              const checked = selectedSections.includes(sec.id) && sec.available;
              return (
                <label
                  key={sec.id}
                  className={`flex items-start gap-2.5 rounded-lg border px-3 py-2.5 text-xs transition-colors ${
                    !sec.available
                      ? 'cursor-not-allowed border-slate-200 bg-slate-50/70 text-slate-400'
                      : checked
                        ? 'cursor-pointer border-[#F0D0C1] bg-[#FDF2EC]/60 text-[#26332F]'
                        : 'cursor-pointer border-[#E9E5DC] bg-white text-[#3D4A45] hover:border-[#D8D2C5]'
                  }`}
                >
                  <input
                    type="checkbox"
                    disabled={!sec.available}
                    checked={checked}
                    onChange={() => toggleSection(sec.id)}
                    className="mt-0.5 rounded accent-[#C25E3A]"
                  />
                  <div className="min-w-0">
                    <p className="font-semibold">{sec.label}</p>
                    <p className="mt-0.5 text-[11px] leading-snug text-slate-500">
                      {sec.available ? sec.description : sec.reason}
                    </p>
                  </div>
                </label>
              );
            })}
          </div>
        )}
      </SectionCard>

      {/* Step 3: Branding & Theme */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <SectionCard
          title="3. Report Branding & Metadata"
          description="Optional cover metadata (strictly escaped inside the PDF)."
        >
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <label className="sm:col-span-2">
              <span className="mb-1 block text-xs font-medium text-slate-700">Report Title</span>
              <input
                type="text"
                maxLength={120}
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-[#C25E3A] focus:ring-2 focus:ring-[#F0D0C1]/60 focus:outline-none"
              />
            </label>
            <label className="sm:col-span-2">
              <span className="mb-1 block text-xs font-medium text-slate-700">Subtitle (optional)</span>
              <input
                type="text"
                maxLength={180}
                value={subtitle}
                onChange={(e) => setSubtitle(e.target.value)}
                placeholder="Quarterly review & near-term demand outlook"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-[#C25E3A] focus:ring-2 focus:ring-[#F0D0C1]/60 focus:outline-none"
              />
            </label>
            <label>
              <span className="mb-1 block text-xs font-medium text-slate-700">Organization (optional)</span>
              <input
                type="text"
                maxLength={100}
                value={organization}
                onChange={(e) => setOrganization(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-[#C25E3A] focus:ring-2 focus:ring-[#F0D0C1]/60 focus:outline-none"
              />
            </label>
            <label>
              <span className="mb-1 block text-xs font-medium text-slate-700">Prepared By (optional)</span>
              <input
                type="text"
                maxLength={80}
                value={preparedBy}
                onChange={(e) => setPreparedBy(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-[#C25E3A] focus:ring-2 focus:ring-[#F0D0C1]/60 focus:outline-none"
              />
            </label>
            <label>
              <span className="mb-1 block text-xs font-medium text-slate-700">Reporting Period (optional)</span>
              <input
                type="text"
                maxLength={80}
                value={reportingPeriod}
                onChange={(e) => setReportingPeriod(e.target.value)}
                placeholder="Jan 2025 – Feb 2025"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-[#C25E3A] focus:ring-2 focus:ring-[#F0D0C1]/60 focus:outline-none"
              />
            </label>
            <label>
              <span className="mb-1 block text-xs font-medium text-slate-700">Classification Label (optional)</span>
              <input
                type="text"
                maxLength={40}
                value={confidentiality}
                onChange={(e) => setConfidentiality(e.target.value)}
                placeholder="Internal Use Only"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-[#C25E3A] focus:ring-2 focus:ring-[#F0D0C1]/60 focus:outline-none"
              />
            </label>
          </div>
        </SectionCard>

        <SectionCard
          title="4. Design Theme & AI Commentary"
          description="Choose a print-friendly theme and optional Gemini/LangGraph narrative."
        >
          <div className="space-y-4">
            <div>
              <p className="mb-2 flex items-center gap-1.5 text-xs font-medium text-slate-700">
                <Palette className="h-3.5 w-3.5 text-slate-500" aria-hidden="true" />
                Visual Theme
              </p>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                {THEMES.map((t) => (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => setTheme(t.id)}
                    className={`cursor-pointer rounded-xl border p-2.5 text-left text-xs transition-all duration-150 ${
                      theme === t.id
                        ? 'border-[#C25E3A] bg-[#FDF2EC]/60 ring-1 ring-[#C25E3A]'
                        : 'border-[#E9E5DC] bg-white hover:border-[#E4B49E]'
                    }`}
                  >
                    <span className={`mb-1.5 block h-2 w-8 rounded-full ${t.swatch}`} />
                    <p className="font-semibold text-slate-900">{t.label}</p>
                    <p className="mt-0.5 text-[10px] leading-snug text-slate-500">{t.desc}</p>
                  </button>
                ))}
              </div>
            </div>

            <div>
              <p className="mb-1.5 text-xs font-medium text-slate-700">Page Size</p>
              <div className="flex gap-2">
                {(['a4', 'letter'] as const).map((sz) => (
                  <button
                    key={sz}
                    type="button"
                    onClick={() => setPageSize(sz)}
                    className={`cursor-pointer rounded-lg border px-3.5 py-1.5 text-xs font-medium uppercase transition-colors ${
                      pageSize === sz
                        ? 'border-[#C25E3A] bg-[#FDF2EC] text-[#A94E2E]'
                        : 'border-[#E9E5DC] bg-white text-[#535D57] hover:border-[#D8D2C5]'
                    }`}
                  >
                    {sz}
                  </button>
                ))}
              </div>
            </div>

            <label className="flex items-start gap-2.5 rounded-xl border border-slate-200 bg-slate-50/70 p-3 text-xs">
              <input
                type="checkbox"
                checked={includeAi}
                onChange={(e) => setIncludeAi(e.target.checked)}
                className="mt-0.5 rounded accent-[#744180]"
              />
              <div>
                <p className="flex items-center gap-1.5 font-semibold text-[#26332F]">
                  <Sparkles className="h-3.5 w-3.5 text-[#744180]" aria-hidden="true" />
                  Include AI-powered executive insights
                </p>
                <p className="mt-1 leading-relaxed text-[#535D57]">
                  Runs the LangGraph + Gemini multi-agent pipeline with compact analytical summaries
                  (external API request). Falls back cleanly to deterministic verified findings if
                  Gemini is unavailable.
                </p>
              </div>
            </label>
          </div>
        </SectionCard>
      </div>

      {/* Step 5 & 6: Real Pre-Generation Review + Generate PDF */}
      <SectionCard
        title="5. Review & Generate PDF"
        description="Verified configuration summary based on live dataset profiling."
      >
        <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
          <div className="space-y-2 text-xs text-slate-600">
            <div className="flex flex-wrap gap-2">
              <Badge variant="report">{reportType.toUpperCase()}</Badge>
              <Badge variant="default">{enabledSectionsList.length} sections</Badge>
              <Badge variant="default">{pageSize.toUpperCase()}</Badge>
              {preview && <Badge variant="default">{preview.estimated_pages_range}</Badge>}
              <Badge variant={includeAi ? 'ai' : 'success'}>
                {includeAi ? 'AI insights ON' : 'Deterministic mode'}
              </Badge>
            </div>

            {preview && preview.summary_highlights.length > 0 && (
              <div className="mt-2 space-y-1">
                <p className="font-semibold text-[#26332F]">Verified Report Highlights:</p>
                {preview.summary_highlights.map((h) => (
                  <p key={h} className="flex items-center gap-1.5 text-[#535D57]">
                    <Info className="h-3.5 w-3.5 shrink-0 text-[#C25E3A]" aria-hidden="true" />
                    {h}
                  </p>
                ))}
              </div>
            )}
          </div>

          <div className="flex shrink-0 flex-col items-stretch gap-2 sm:items-end">
            <Button
              type="button"
              variant="report"
              size="lg"
              onClick={() => void handleGenerate()}
              disabled={isGenerating || isLoadingPreview || enabledSectionsList.length === 0}
              className="gap-2"
            >
              {isGenerating ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                  Generating PDF…
                </>
              ) : (
                <>
                  <Download className="h-4 w-4" aria-hidden="true" />
                  Generate &amp; Download PDF
                </>
              )}
            </Button>
            {isGenerating && genStage && (
              <p role="status" aria-live="polite" className="text-[11px] font-medium text-[#A94E2E]">
                {genStage}
              </p>
            )}
          </div>
        </div>

        {genError && (
          <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800">
            <span className="inline-flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
              {genError}
            </span>
            <Button type="button" variant="outline" size="sm" onClick={() => void handleGenerate()}>
              <RefreshCw className="mr-1 h-3 w-3" aria-hidden="true" />
              Retry
            </Button>
          </div>
        )}

        {lastResult && (
          <div className="mt-4 flex flex-wrap items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs text-emerald-900">
            <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" aria-hidden="true" />
            <span className="font-semibold">PDF downloaded:</span>
            <span className="font-mono">{lastResult.filename}</span>
            <span>
              · {formatFileSize(lastResult.sizeBytes)}
              {lastResult.pageCount ? ` · ${lastResult.pageCount} pages` : ''}
              {lastResult.aiUsed ? ' · AI insights included' : ' · Deterministic findings'}
            </span>
          </div>
        )}
      </SectionCard>
    </div>
  );
}
