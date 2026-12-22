import { CheckCircle2 } from 'lucide-react';
import { SectionCard } from '@/components/common/SectionCard';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import type { ModelComparisonEntry, ModelName } from '@/types/forecast';
import { formatNumber } from '@/utils/format';

interface ModelComparisonSectionProps {
  models: ModelComparisonEntry[];
  isForecasting: boolean;
  onSelectManualModel: (modelId: ModelName) => void;
}

export function ModelComparisonSection({
  models,
  isForecasting,
  onSelectManualModel,
}: ModelComparisonSectionProps) {
  return (
    <SectionCard
      title="Model Comparison"
      description="All eligible models were evaluated on identical expanding-window chronological folds."
    >
      <div className="-mx-5 overflow-x-auto sm:-mx-6">
        <table className="w-full min-w-[780px] border-collapse text-left text-sm">
          <thead>
            <tr className="border-y border-slate-200 bg-slate-50 text-xs font-semibold text-slate-600">
              <th className="py-2.5 pr-3 pl-5 sm:pl-6">Model</th>
              <th className="px-3 py-2.5">Type</th>
              <th className="px-3 py-2.5 text-right">MAE</th>
              <th className="px-3 py-2.5 text-right">RMSE</th>
              <th className="px-3 py-2.5 text-right">WAPE %</th>
              <th className="px-3 py-2.5 text-right">sMAPE %</th>
              <th className="px-3 py-2.5 text-right">Runtime</th>
              <th className="px-3 py-2.5">Status</th>
              <th className="py-2.5 pr-5 pl-3 text-right sm:pr-6">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 bg-white">
            {models.map((m) => (
              <tr key={m.model_id} className={m.selected ? 'bg-blue-50/40' : 'hover:bg-slate-50/70'}>
                <td className="py-3 pr-3 pl-5 sm:pl-6">
                  <div className="flex items-center gap-2">
                    <span className="font-medium text-slate-900">{m.display_name}</span>
                    {m.selected && (
                      <Badge variant="brand" className="gap-1 px-2 py-0 text-[10px]">
                        <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                        Selected
                      </Badge>
                    )}
                  </div>
                  {m.skip_or_error_reason && (
                    <p className="mt-0.5 max-w-xs text-[11px] leading-snug text-slate-500">
                      {m.skip_or_error_reason}
                    </p>
                  )}
                </td>
                <td className="px-3 py-3 text-xs text-slate-600">
                  {m.model_type === 'ml'
                    ? 'ML'
                    : m.model_type.charAt(0).toUpperCase() + m.model_type.slice(1)}
                </td>
                <td className="px-3 py-3 text-right font-mono text-xs text-slate-800 tabular-nums">
                  {m.metrics?.mae !== null && m.metrics?.mae !== undefined
                    ? formatNumber(m.metrics.mae, 2)
                    : '—'}
                </td>
                <td className="px-3 py-3 text-right font-mono text-xs text-slate-800 tabular-nums">
                  {m.metrics?.rmse !== null && m.metrics?.rmse !== undefined
                    ? formatNumber(m.metrics.rmse, 2)
                    : '—'}
                </td>
                <td className="px-3 py-3 text-right font-mono text-xs text-slate-900 tabular-nums">
                  {m.metrics?.wape !== null && m.metrics?.wape !== undefined
                    ? `${m.metrics.wape.toFixed(2)}%`
                    : '—'}
                </td>
                <td className="px-3 py-3 text-right font-mono text-xs text-slate-700 tabular-nums">
                  {m.metrics?.smape !== null && m.metrics?.smape !== undefined
                    ? `${m.metrics.smape.toFixed(2)}%`
                    : '—'}
                </td>
                <td className="px-3 py-3 text-right font-mono text-xs text-slate-500 tabular-nums">
                  {m.runtime_ms !== null ? `${m.runtime_ms.toFixed(0)} ms` : '—'}
                </td>
                <td className="px-3 py-3">
                  <Badge
                    variant={
                      m.status === 'evaluated'
                        ? 'success'
                        : m.status === 'failed'
                          ? 'danger'
                          : 'default'
                    }
                  >
                    {m.status}
                  </Badge>
                </td>
                <td className="py-3 pr-5 pl-3 text-right sm:pr-6">
                  {m.status === 'evaluated' && !m.selected ? (
                    <Button
                      variant="ghost"
                      size="sm"
                      disabled={isForecasting}
                      onClick={() => onSelectManualModel(m.model_id)}
                    >
                      Use model
                    </Button>
                  ) : (
                    <span className="text-xs text-slate-400">—</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </SectionCard>
  );
}
