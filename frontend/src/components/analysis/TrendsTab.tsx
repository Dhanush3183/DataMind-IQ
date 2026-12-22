import { AlertTriangle, Calendar, TrendingDown, TrendingUp } from 'lucide-react';
import { TrendChart } from '@/components/charts/TrendChart';
import { EmptyState } from '@/components/common/EmptyState';
import { SectionCard } from '@/components/common/SectionCard';
import { Badge } from '@/components/ui/badge';
import { Card } from '@/components/ui/card';
import type { TimeGranularity, TrendAnalysisSection } from '@/types/analysis';
import { formatNumber } from '@/utils/format';

interface TrendsTabProps {
  trends: TrendAnalysisSection;
  isAnalyzing: boolean;
  onChangeGranularity: (granularity: TimeGranularity) => void;
}

export function TrendsTab({ trends, isAnalyzing, onChangeGranularity }: TrendsTabProps) {
  if (!trends.enabled || !trends.summary) {
    return (
      <EmptyState
        icon={Calendar}
        title="Historical trend analysis unavailable"
        description={
          trends.reason ??
          'A reliable date column with at least two valid historical observations is required.'
        }
      />
    );
  }

  const s = trends.summary;
  const metricLabel = trends.metric ? `${trends.aggregation}(${trends.metric})` : 'Record count';

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card className="p-4">
          <p className="text-xs font-medium text-slate-500">Trend Direction</p>
          <div className="mt-2 flex items-center gap-2">
            {s.trend_direction === 'upward' && (
              <TrendingUp className="h-5 w-5 text-emerald-600" aria-hidden="true" />
            )}
            {s.trend_direction === 'downward' && (
              <TrendingDown className="h-5 w-5 text-rose-600" aria-hidden="true" />
            )}
            <span className="text-lg font-semibold text-slate-900 capitalize">
              {s.trend_direction.replace('_', ' ')}
            </span>
          </div>
          <p className="mt-1 text-[11px] text-slate-500">
            {s.percentage_change !== null
              ? `${s.percentage_change > 0 ? '+' : ''}${s.percentage_change.toFixed(2)}% first → last`
              : 'Baseline change unavailable (zero baseline)'}
          </p>
        </Card>

        <Card className="p-4">
          <p className="text-xs font-medium text-slate-500">Peak Period</p>
          <p className="mt-2 text-lg font-semibold text-slate-900">
            {formatNumber(s.highest_value, 2)}
          </p>
          <p className="mt-1 font-mono text-[11px] text-slate-500">{s.highest_period}</p>
        </Card>

        <Card className="p-4">
          <p className="text-xs font-medium text-slate-500">Lowest Period</p>
          <p className="mt-2 text-lg font-semibold text-slate-900">
            {formatNumber(s.lowest_value, 2)}
          </p>
          <p className="mt-1 font-mono text-[11px] text-slate-500">{s.lowest_period}</p>
        </Card>

        <Card className="p-4">
          <p className="text-xs font-medium text-slate-500">Period Average</p>
          <p className="mt-2 text-lg font-semibold text-slate-900">
            {formatNumber(s.average_period_value, 2)}
          </p>
          <p className="mt-1 text-[11px] text-slate-500">
            {s.valid_period_count} observed · {s.missing_period_count} missing
          </p>
        </Card>
      </div>

      {trends.ambiguity_warning && (
        <div className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" aria-hidden="true" />
          <span>{trends.ambiguity_warning}</span>
        </div>
      )}

      <SectionCard
        title={`Historical Trend — ${metricLabel}`}
        description={`Date column: ${trends.date_column}. Historical observations only (no future forecasting).`}
        headerAction={
          <div className="flex flex-wrap items-center gap-1.5">
            {trends.available_granularities.map((g) => (
              <button
                key={g}
                type="button"
                disabled={isAnalyzing}
                onClick={() => onChangeGranularity(g)}
                className={`rounded-md border px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer disabled:opacity-50 ${
                  trends.granularity === g
                    ? 'border-[#2C629C] bg-[#EDF4FB] text-[#224E7E]'
                    : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
                }`}
              >
                {g.charAt(0).toUpperCase() + g.slice(1)}
              </button>
            ))}
          </div>
        }
      >
        <TrendChart data={trends.data} metricLabel={metricLabel} />

        <div className="mt-4 flex flex-wrap items-center gap-3 border-t border-slate-100 pt-3 text-xs text-slate-600">
          {s.pop_label && (
            <div className="flex items-center gap-2">
              <span className="font-medium text-slate-800">{s.pop_label}:</span>
              {s.pop_change_pct !== null ? (
                <Badge variant={s.pop_change_pct >= 0 ? 'success' : 'danger'}>
                  {s.pop_change_pct > 0 ? '+' : ''}
                  {s.pop_change_pct.toFixed(2)}%
                </Badge>
              ) : (
                <Badge variant="default">N/A</Badge>
              )}
              {s.pop_note && <span className="text-slate-500">{s.pop_note}</span>}
            </div>
          )}
          {trends.historical_anomalies_count > 0 && (
            <Badge variant="warning">
              {trends.historical_anomalies_count} unusual historical period(s)
            </Badge>
          )}
          {trends.downsampled && (
            <span className="text-slate-500">
              Chart points downsampled for smooth rendering; summary metrics use all observed periods.
            </span>
          )}
          {trends.excluded_rows_note && (
            <span className="text-slate-500">{trends.excluded_rows_note}</span>
          )}
        </div>
      </SectionCard>
    </div>
  );
}
