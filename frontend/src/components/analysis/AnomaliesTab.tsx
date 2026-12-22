import { Activity, Info } from 'lucide-react';
import { AnomalyChart } from '@/components/charts/AnomalyChart';
import { EmptyState } from '@/components/common/EmptyState';
import { SectionCard } from '@/components/common/SectionCard';
import { Badge } from '@/components/ui/badge';
import { Card } from '@/components/ui/card';
import type { AnomalyAnalysisSection, AnomalyMethod } from '@/types/analysis';
import { formatNumber } from '@/utils/format';

interface AnomaliesTabProps {
  anomalies: AnomalyAnalysisSection;
  isAnalyzing: boolean;
  onChangeSelection: (column: string, method: AnomalyMethod) => void;
}

export function AnomaliesTab({
  anomalies,
  isAnalyzing,
  onChangeSelection,
}: AnomaliesTabProps) {
  const selected =
    anomalies.results.find((r) => r.column === anomalies.selected_column) ??
    anomalies.results[0] ??
    null;

  if (!anomalies.available_columns.length || !selected) {
    return (
      <EmptyState
        icon={Activity}
        title="Statistical anomaly detection unavailable"
        description={
          anomalies.reason ??
          'No eligible numerical columns exist for statistical outlier detection.'
        }
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-start gap-2 rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-xs text-slate-700">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-blue-600" aria-hidden="true" />
        <span>{anomalies.disclaimer}</span>
      </div>

      {/* Controls */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2.5">
          <label htmlFor="anom-col-picker" className="text-xs font-medium text-slate-600">
            Column:
          </label>
          <select
            id="anom-col-picker"
            value={selected.column}
            disabled={isAnalyzing}
            onChange={(e) => onChangeSelection(e.target.value, anomalies.method)}
            className="h-8 rounded-lg border border-slate-200 bg-white px-2.5 text-xs font-medium text-slate-800 disabled:opacity-50"
          >
            {anomalies.available_columns.map((col) => (
              <option key={col} value={col}>
                {col}
              </option>
            ))}
          </select>
        </div>

        <div className="flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 p-0.5">
          {(['iqr', 'mad'] as const).map((m) => (
            <button
              key={m}
              type="button"
              disabled={isAnalyzing}
              onClick={() => onChangeSelection(selected.column, m)}
              className={`rounded-md px-2.5 py-1 text-xs font-medium uppercase cursor-pointer disabled:opacity-50 ${
                anomalies.method === m
                  ? 'bg-white text-slate-900 shadow-card'
                  : 'text-slate-600'
              }`}
            >
              {m}
            </button>
          ))}
        </div>
      </div>

      {!selected.enabled ? (
        <EmptyState
          icon={Activity}
          title={`Outlier detection not applicable for '${selected.column}'`}
          description={selected.reason ?? selected.method_note}
        />
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card className="p-4">
              <p className="text-xs font-medium text-slate-500">Flagged Outliers</p>
              <p className="mt-2 text-2xl font-semibold text-slate-900">
                {formatNumber(selected.outlier_count, 0)}
              </p>
              <p className="mt-1 text-[11px] text-slate-500">
                {selected.outlier_percentage?.toFixed(2)}% of {formatNumber(selected.observations_examined, 0)} observations
              </p>
            </Card>
            <Card className="p-4">
              <p className="text-xs font-medium text-slate-500">Lower Threshold</p>
              <p className="mt-2 font-mono text-lg font-semibold text-slate-900">
                {formatNumber(selected.lower_bound, 2)}
              </p>
              <p className="mt-1 text-[11px] text-slate-500">Values below this are flagged low</p>
            </Card>
            <Card className="p-4">
              <p className="text-xs font-medium text-slate-500">Upper Threshold</p>
              <p className="mt-2 font-mono text-lg font-semibold text-slate-900">
                {formatNumber(selected.upper_bound, 2)}
              </p>
              <p className="mt-1 text-[11px] text-slate-500">Values above this are flagged high</p>
            </Card>
            <Card className="p-4">
              <p className="text-xs font-medium text-slate-500">Method</p>
              <p className="mt-2 text-lg font-semibold text-slate-900 uppercase">
                {selected.method}
              </p>
              <p className="mt-1 text-[11px] text-slate-500">{selected.method_note}</p>
            </Card>
          </div>

          <SectionCard
            title={`Distribution & Outliers — ${selected.column}`}
            description="Interactive boxplot showing calculated thresholds (dashed lines) and flagged observations."
          >
            <AnomalyChart result={selected} />
          </SectionCard>

          <SectionCard
            title="Flagged Observation Samples"
            description="Up to 20 most extreme observations sorted by distance from the median."
          >
            {selected.samples.length === 0 ? (
              <p className="text-sm text-slate-500">
                No observations fell outside the calculated {selected.method.toUpperCase()} thresholds.
              </p>
            ) : (
              <div className="-mx-5 overflow-x-auto sm:-mx-6">
                <table className="w-full min-w-[600px] border-collapse text-left text-sm">
                  <thead>
                    <tr className="border-y border-slate-200 bg-slate-50 text-xs font-semibold text-slate-600">
                      <th className="py-2.5 pr-3 pl-5 sm:pl-6">Row #</th>
                      <th className="px-3 py-2.5 text-right">{selected.column}</th>
                      <th className="px-3 py-2.5">Direction</th>
                      {selected.method === 'mad' && (
                        <th className="px-3 py-2.5 text-right">Modified Z</th>
                      )}
                      <th className="py-2.5 pr-5 pl-3 sm:pr-6">Row Context</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 bg-white">
                    {selected.samples.map((sample) => (
                      <tr key={sample.row_number} className="hover:bg-slate-50/70">
                        <td className="py-2.5 pr-3 pl-5 font-mono text-xs text-slate-500 sm:pl-6">
                          {sample.row_number}
                        </td>
                        <td className="px-3 py-2.5 text-right font-mono text-xs font-semibold text-slate-900">
                          {formatNumber(sample.value, 4)}
                        </td>
                        <td className="px-3 py-2.5">
                          <Badge variant={sample.direction === 'high' ? 'danger' : 'warning'}>
                            {sample.direction}
                          </Badge>
                        </td>
                        {selected.method === 'mad' && (
                          <td className="px-3 py-2.5 text-right font-mono text-xs text-slate-700">
                            {sample.score !== null ? sample.score.toFixed(2) : '—'}
                          </td>
                        )}
                        <td className="py-2.5 pr-5 pl-3 text-xs text-slate-600 sm:pr-6">
                          {Object.entries(sample.context)
                            .map(([k, v]) => `${k}: ${String(v)}`)
                            .join(' · ') || '—'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </SectionCard>
        </>
      )}
    </div>
  );
}
