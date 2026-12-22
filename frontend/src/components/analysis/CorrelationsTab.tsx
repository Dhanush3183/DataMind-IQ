import { Grid3x3, Info } from 'lucide-react';
import { CorrelationHeatmap } from '@/components/charts/CorrelationHeatmap';
import { EmptyState } from '@/components/common/EmptyState';
import { SectionCard } from '@/components/common/SectionCard';
import { Badge } from '@/components/ui/badge';
import type { CorrelationAnalysisSection, CorrelationMethod } from '@/types/analysis';

interface CorrelationsTabProps {
  correlations: CorrelationAnalysisSection;
  isAnalyzing: boolean;
  onChangeMethod: (method: CorrelationMethod) => void;
}

export function CorrelationsTab({
  correlations,
  isAnalyzing,
  onChangeMethod,
}: CorrelationsTabProps) {
  if (!correlations.enabled) {
    return (
      <EmptyState
        icon={Grid3x3}
        title="Correlation analysis unavailable"
        description={
          correlations.reason ??
          'At least two non-constant numerical columns with sufficient valid observations are required.'
        }
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-start gap-2 rounded-xl border border-blue-200 bg-blue-50/70 px-4 py-3 text-xs text-blue-900">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-blue-700" aria-hidden="true" />
        <span>
          <strong>Important caveat:</strong> {correlations.caveat} {correlations.thresholds_note}
        </span>
      </div>

      <SectionCard
        title={`Correlation Heatmap (${correlations.method.charAt(0).toUpperCase() + correlations.method.slice(1)})`}
        description="Pairwise valid observations across eligible non-identifier numerical columns."
        headerAction={
          <div className="flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 p-0.5">
            {(['pearson', 'spearman'] as const).map((m) => (
              <button
                key={m}
                type="button"
                disabled={isAnalyzing}
                onClick={() => onChangeMethod(m)}
                className={`rounded-md px-2.5 py-1 text-xs font-medium capitalize cursor-pointer disabled:opacity-50 ${
                  correlations.method === m
                    ? 'bg-white text-slate-900 shadow-card'
                    : 'text-slate-600'
                }`}
              >
                {m}
              </button>
            ))}
          </div>
        }
      >
        <CorrelationHeatmap
          columns={correlations.columns}
          matrix={correlations.matrix}
          sampleCounts={correlations.sample_counts}
        />

        {correlations.excluded_columns.length > 0 && (
          <div className="mt-4 border-t border-slate-100 pt-3 text-xs text-slate-500">
            <span className="font-medium text-slate-700">Excluded columns:</span>{' '}
            {correlations.excluded_columns
              .map((e) => `${e.column} (${e.reason})`)
              .join(' · ')}
          </div>
        )}
      </SectionCard>

      <SectionCard
        title="Pairwise Association Summary"
        description="Ordered by strongest absolute coefficient."
      >
        <div className="-mx-5 overflow-x-auto sm:-mx-6">
          <table className="w-full min-w-[600px] border-collapse text-left text-sm">
            <thead>
              <tr className="border-y border-slate-200 bg-slate-50 text-xs font-semibold text-slate-600">
                <th className="py-2.5 pr-3 pl-5 sm:pl-6">Variable A</th>
                <th className="px-3 py-2.5">Variable B</th>
                <th className="px-3 py-2.5 text-right">Coefficient (r)</th>
                <th className="px-3 py-2.5">Strength</th>
                <th className="py-2.5 pr-5 pl-3 text-right sm:pr-6">Paired Obs</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 bg-white">
              {correlations.pairs.map((pair) => (
                <tr
                  key={`${pair.column_a}-${pair.column_b}`}
                  className="hover:bg-slate-50/70"
                >
                  <td className="py-2.5 pr-3 pl-5 font-medium text-slate-900 sm:pl-6">
                    {pair.column_a}
                  </td>
                  <td className="px-3 py-2.5 font-medium text-slate-900">{pair.column_b}</td>
                  <td
                    className={`px-3 py-2.5 text-right font-mono text-xs font-semibold tabular-nums ${
                      pair.coefficient >= 0.5
                        ? 'text-blue-700'
                        : pair.coefficient <= -0.5
                          ? 'text-rose-700'
                          : 'text-slate-700'
                    }`}
                  >
                    {pair.coefficient.toFixed(4)}
                  </td>
                  <td className="px-3 py-2.5">
                    <Badge variant={Math.abs(pair.coefficient) >= 0.5 ? 'brand' : 'default'}>
                      {pair.strength.replace('_', ' ')} ({pair.direction})
                    </Badge>
                  </td>
                  <td className="py-2.5 pr-5 pl-3 text-right font-mono text-xs text-slate-600 tabular-nums sm:pr-6">
                    {pair.pair_count.toLocaleString()}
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
