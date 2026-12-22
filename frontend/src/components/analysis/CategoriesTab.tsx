import { useState } from 'react';
import { AlertTriangle, Layers } from 'lucide-react';
import { CategoryBarChart } from '@/components/charts/CategoryBarChart';
import { EmptyState } from '@/components/common/EmptyState';
import { SectionCard } from '@/components/common/SectionCard';
import { Badge } from '@/components/ui/badge';
import type { CategoryAnalysisSection } from '@/types/analysis';
import { formatNumber } from '@/utils/format';

interface CategoriesTabProps {
  categories: CategoryAnalysisSection;
}

export function CategoriesTab({ categories }: CategoriesTabProps) {
  const [chartType, setChartType] = useState<'bar' | 'donut'>('bar');

  if (!categories.enabled) {
    return (
      <EmptyState
        icon={Layers}
        title="Category comparison unavailable"
        description={
          categories.reason ?? 'Select a valid categorical dimension to compare categories.'
        }
      />
    );
  }

  const metricLabel = categories.metric
    ? `${categories.aggregation}(${categories.metric})`
    : 'Record count';

  const allowDonut =
    categories.chart_categories.length <= 8 &&
    categories.chart_categories.every((r) => r.contribution_percentage !== null);

  const effectiveChart = allowDonut ? chartType : 'bar';

  return (
    <div className="space-y-6">
      {categories.high_cardinality_warning && (
        <div className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" aria-hidden="true" />
          <span>
            High cardinality detected ({categories.total_categories} distinct categories in{' '}
            <strong>{categories.dimension}</strong>). Showing Top {categories.top_n} for clarity.
          </span>
        </div>
      )}

      <SectionCard
        title={`${categories.dimension} by ${metricLabel}`}
        description={`Top ${categories.top_n} of ${categories.total_categories} distinct categories`}
        headerAction={
          allowDonut && (
            <div className="flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 p-0.5">
              <button
                type="button"
                onClick={() => setChartType('bar')}
                className={`rounded-md px-2.5 py-1 text-xs font-medium cursor-pointer ${
                  effectiveChart === 'bar'
                    ? 'bg-white text-slate-900 shadow-card'
                    : 'text-slate-600'
                }`}
              >
                Bar
              </button>
              <button
                type="button"
                onClick={() => setChartType('donut')}
                className={`rounded-md px-2.5 py-1 text-xs font-medium cursor-pointer ${
                  effectiveChart === 'donut'
                    ? 'bg-white text-slate-900 shadow-card'
                    : 'text-slate-600'
                }`}
              >
                Donut
              </button>
            </div>
          )
        }
      >
        <CategoryBarChart
          rows={categories.chart_categories}
          metricLabel={metricLabel}
          variant={effectiveChart}
        />

        <div className="mt-3 flex flex-wrap items-center gap-3 text-xs text-slate-500">
          {categories.missing_category_count > 0 && (
            <Badge variant="warning">
              {categories.missing_category_count} row(s) with missing '{categories.dimension}' kept separate
              {categories.missing_category_metric_total !== null
                ? ` (${formatNumber(categories.missing_category_metric_total, 2)})`
                : ''}
            </Badge>
          )}
          {categories.note && <span>{categories.note}</span>}
        </div>
      </SectionCard>

      <SectionCard title="Category Ranking Table" description="Exact calculated values per category.">
        <div className="-mx-5 overflow-x-auto sm:-mx-6">
          <table className="w-full min-w-[640px] border-collapse text-left text-sm">
            <thead>
              <tr className="border-y border-slate-200 bg-slate-50 text-xs font-semibold text-slate-600">
                <th className="py-2.5 pr-2 pl-5 sm:pl-6">Rank</th>
                <th className="px-3 py-2.5">Category</th>
                <th className="px-3 py-2.5 text-right">{metricLabel}</th>
                <th className="px-3 py-2.5 text-right">Records</th>
                <th className="px-3 py-2.5 text-right">Average</th>
                <th className="py-2.5 pr-5 pl-3 text-right sm:pr-6">Share %</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 bg-white">
              {categories.top_categories.map((row) => (
                <tr key={row.label} className="hover:bg-slate-50/70">
                  <td className="py-2.5 pr-2 pl-5 font-mono text-xs text-slate-400 sm:pl-6">
                    #{row.rank}
                  </td>
                  <td className="max-w-[240px] truncate px-3 py-2.5 font-medium text-slate-900">
                    {row.label}
                  </td>
                  <td className="px-3 py-2.5 text-right font-mono text-xs text-slate-900 tabular-nums">
                    {formatNumber(row.metric_value, 2)}
                  </td>
                  <td className="px-3 py-2.5 text-right font-mono text-xs text-slate-600 tabular-nums">
                    {formatNumber(row.count, 0)}
                  </td>
                  <td className="px-3 py-2.5 text-right font-mono text-xs text-slate-600 tabular-nums">
                    {row.average !== null ? formatNumber(row.average, 2) : '—'}
                  </td>
                  <td className="py-2.5 pr-5 pl-3 text-right font-mono text-xs text-slate-700 tabular-nums sm:pr-6">
                    {row.contribution_percentage !== null
                      ? `${row.contribution_percentage.toFixed(2)}%`
                      : '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </SectionCard>
    </div>
  );
}
