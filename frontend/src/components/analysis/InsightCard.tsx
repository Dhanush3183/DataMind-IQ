import { Lightbulb } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import type { AutomatedInsight, InsightImportance } from '@/types/analysis';

interface InsightCardProps {
  insight: AutomatedInsight;
}

function importanceBadgeVariant(importance: InsightImportance): 'danger' | 'warning' | 'default' {
  if (importance === 'high') return 'danger';
  if (importance === 'medium') return 'warning';
  return 'default';
}

export function InsightCard({ insight }: InsightCardProps) {
  return (
    <article className="rounded-xl border border-slate-200 bg-white p-4 shadow-card sm:p-5">
      <div className="flex flex-wrap items-center gap-2">
        <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-blue-100 bg-blue-50 text-blue-700">
          <Lightbulb className="h-3.5 w-3.5" aria-hidden="true" />
        </div>
        <Badge variant={importanceBadgeVariant(insight.importance)}>
          {insight.importance === 'high'
            ? 'High priority'
            : insight.importance === 'medium'
              ? 'Medium'
              : 'Info'}
        </Badge>
        <span className="text-[11px] font-medium text-slate-400 uppercase">
          {insight.category.replace('_', ' ')}
        </span>
        {insight.columns.slice(0, 2).map((col) => (
          <Badge key={col} variant="brand" className="font-mono text-[10px]">
            {col}
          </Badge>
        ))}
      </div>

      <h4 className="mt-3 text-sm font-semibold tracking-tight text-slate-900">
        {insight.title}
      </h4>
      <p className="mt-1 text-xs leading-relaxed text-slate-700">{insight.description}</p>

      <p className="mt-3 rounded-lg border border-slate-100 bg-slate-50 px-3 py-2 text-[11px] leading-relaxed text-slate-600">
        <span className="font-semibold text-slate-700">Suggested investigation:</span>{' '}
        {insight.suggested_investigation}
      </p>
    </article>
  );
}
