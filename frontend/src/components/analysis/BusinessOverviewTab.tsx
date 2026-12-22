import { useState } from 'react';
import { Info, Sparkles } from 'lucide-react';
import { InsightCard } from '@/components/analysis/InsightCard';
import { KPISection } from '@/components/analysis/KPISection';
import { DistributionChart } from '@/components/charts/DistributionChart';
import { SectionCard } from '@/components/common/SectionCard';
import { Badge } from '@/components/ui/badge';
import type { AnalysisRunResponse, DimensionPerformanceBlock } from '@/types/analysis';
import { formatNumber } from '@/utils/format';

interface BusinessOverviewTabProps {
  analysis: AnalysisRunResponse;
}

function PerformanceSnapshotCard({ block }: { block: DimensionPerformanceBlock }) {
  return (
    <SectionCard
      title={block.title}
      description={`Metric: ${block.metric} · ${block.total_categories} categories`}
    >
      <div className="space-y-2.5">
        {block.top_items.slice(0, 5).map((item) => (
          <div key={item.label} className="space-y-1 text-xs">
            <div className="flex items-center justify-between gap-2">
              <span className="truncate font-medium text-slate-800">{item.label}</span>
              <span className="shrink-0 font-mono text-slate-600 tabular-nums">
                {formatNumber(item.value, 2)}
                {item.contribution_percentage !== null
                  ? ` (${item.contribution_percentage.toFixed(1)}%)`
                  : ''}
              </span>
            </div>
            <div className="h-1.5 overflow-hidden rounded-full bg-slate-100">
              <div
                className="h-full rounded-full bg-blue-600"
                style={{
                  width: `${Math.min(
                    100,
                    Math.max(
                      4,
                      item.contribution_percentage ??
                        ((Math.abs(item.value) /
                          Math.max(1, ...block.top_items.map((x) => Math.abs(x.value)))) *
                          100),
                    ),
                  )}%`,
                }}
              />
            </div>
          </div>
        ))}
      </div>
      {block.note && <p className="mt-3 text-[11px] text-slate-500">{block.note}</p>}
    </SectionCard>
  );
}

export function BusinessOverviewTab({ analysis }: BusinessOverviewTabProps) {
  const { analysis_metadata: meta, overview, business_analysis: biz } = analysis;
  const histogramCols = overview.descriptive_statistics.numeric.filter((s) => s.histogram.length > 0);
  const [selectedDistCol, setSelectedDistCol] = useState<string>(histogramCols[0]?.column ?? '');

  const activeDist =
    histogramCols.find((s) => s.column === selectedDistCol) ?? histogramCols[0] ?? null;

  const performanceBlocks = [
    biz.product_performance,
    biz.regional_performance,
    biz.category_performance,
    biz.primary_dimension_performance,
  ].filter((b): b is DimensionPerformanceBlock => b !== null);

  return (
    <div className="space-y-6">
      {/* Mode banner */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 text-xs text-slate-600 shadow-card">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant={meta.dataset_mode === 'sales_transactional' ? 'brand' : 'default'}>
            {meta.dataset_mode === 'sales_transactional'
              ? 'Sales / Transactional View'
              : 'General Business View'}
          </Badge>
          {meta.currency && (
            <Badge variant="default">
              Currency: {meta.currency} ({meta.currency_source})
            </Badge>
          )}
          <span>{meta.mode_reason}</span>
        </div>
      </div>

      {/* KPIs */}
      <section aria-labelledby="kpi-section-heading" className="space-y-3">
        <h2
          id="kpi-section-heading"
          className="text-xs font-semibold tracking-wider text-slate-500 uppercase"
        >
          Key Performance Indicators
        </h2>
        <KPISection kpis={overview.kpis} currency={meta.currency} />
      </section>

      {/* Automated Data Insights (strictly rule-based) */}
      <section aria-labelledby="insights-heading" className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <h2
              id="insights-heading"
              className="text-base font-semibold tracking-tight text-slate-900"
            >
              Automated Data Insights
            </h2>
            <Badge variant="default" className="gap-1 text-[11px]">
              <Sparkles className="h-3 w-3 text-slate-400" aria-hidden="true" />
              Rule-based (No Gemini)
            </Badge>
          </div>
          <span className="text-xs text-slate-500">
            Deterministic findings backed by exact Python calculations
          </span>
        </div>

        {overview.insights.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-200 bg-white px-5 py-6 text-sm text-slate-500">
            No strong rule-based patterns crossed significance thresholds for this dataset.
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {overview.insights.map((insight) => (
              <InsightCard key={insight.id} insight={insight} />
            ))}
          </div>
        )}
      </section>

      {/* Business Performance Snapshots */}
      {performanceBlocks.length > 0 && (
        <section className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {performanceBlocks.map((block) => (
            <PerformanceSnapshotCard key={block.title} block={block} />
          ))}
        </section>
      )}

      {/* Descriptive statistics table & DistributionChart */}
      {overview.descriptive_statistics.numeric.length > 0 && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <SectionCard
            title="Numerical Descriptive Statistics"
            description="Missing-value-aware quartiles, spread, and skewness."
            className={activeDist ? 'lg:col-span-2' : 'lg:col-span-3'}
          >
            <div className="-mx-5 overflow-x-auto sm:-mx-6">
              <table className="w-full min-w-[700px] border-collapse text-left text-xs">
                <thead>
                  <tr className="border-y border-slate-200 bg-slate-50 font-semibold text-slate-600">
                    <th className="py-2.5 pr-3 pl-5 sm:pl-6">Column</th>
                    <th className="px-2.5 py-2.5 text-right">Count</th>
                    <th className="px-2.5 py-2.5 text-right">Mean</th>
                    <th className="px-2.5 py-2.5 text-right">Median</th>
                    <th className="px-2.5 py-2.5 text-right">Std Dev</th>
                    <th className="px-2.5 py-2.5 text-right">Q1 / Q3</th>
                    <th className="px-2.5 py-2.5 text-right">Min / Max</th>
                    <th className="py-2.5 pr-5 pl-2.5 text-right sm:pr-6">Skew</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 bg-white font-mono">
                  {overview.descriptive_statistics.numeric.map((s) => (
                    <tr key={s.column} className="hover:bg-slate-50/70">
                      <td className="max-w-[160px] truncate py-2.5 pr-3 pl-5 font-sans font-medium text-slate-900 sm:pl-6">
                        {s.column}
                      </td>
                      <td className="px-2.5 py-2.5 text-right text-slate-700">
                        {formatNumber(s.count, 0)}
                      </td>
                      <td className="px-2.5 py-2.5 text-right text-slate-800">
                        {formatNumber(s.mean, 2)}
                      </td>
                      <td className="px-2.5 py-2.5 text-right text-slate-800">
                        {formatNumber(s.median, 2)}
                      </td>
                      <td className="px-2.5 py-2.5 text-right text-slate-700">
                        {formatNumber(s.std_dev, 2)}
                      </td>
                      <td className="px-2.5 py-2.5 text-right whitespace-nowrap text-slate-600">
                        {formatNumber(s.q1, 2)} / {formatNumber(s.q3, 2)}
                      </td>
                      <td className="px-2.5 py-2.5 text-right whitespace-nowrap text-slate-600">
                        {formatNumber(s.minimum, 2)} / {formatNumber(s.maximum, 2)}
                      </td>
                      <td className="py-2.5 pr-5 pl-2.5 text-right text-slate-600 sm:pr-6">
                        {s.skewness !== null ? s.skewness.toFixed(2) : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </SectionCard>

          {activeDist && (
            <SectionCard
              title="Distribution"
              description="Histogram computed via NumPy bins."
              headerAction={
                histogramCols.length > 1 && (
                  <select
                    aria-label="Distribution column"
                    value={activeDist.column}
                    onChange={(e) => setSelectedDistCol(e.target.value)}
                    className="h-8 rounded-md border border-slate-200 bg-white px-2 text-xs text-slate-800"
                  >
                    {histogramCols.map((col) => (
                      <option key={col.column} value={col.column}>
                        {col.column}
                      </option>
                    ))}
                  </select>
                )
              }
            >
              <DistributionChart bins={activeDist.histogram} columnName={activeDist.column} />
            </SectionCard>
          )}
        </div>
      )}

      {/* Limitations */}
      {meta.limitations.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-xs text-slate-600">
          <div className="flex items-start gap-2">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" aria-hidden="true" />
            <ul className="space-y-1">
              {meta.limitations.map((lim) => (
                <li key={lim}>{lim}</li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}
