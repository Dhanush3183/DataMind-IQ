import { Lightbulb } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import type { BusinessRecommendation } from '@/types/copilot';

interface RecommendationsPanelProps {
  recommendations: BusinessRecommendation[];
}

export function RecommendationsPanel({ recommendations }: RecommendationsPanelProps) {
  if (recommendations.length === 0) return null;

  return (
    <div className="mt-3 space-y-2.5 rounded-xl border border-[#E3D0E8] bg-[#F7F0F9]/50 p-3.5">
      <div className="flex items-center gap-1.5 text-xs font-semibold text-[#26332F]">
        <Lightbulb className="h-3.5 w-3.5 text-[#C25E3A]" aria-hidden="true" />
        Evidence-Backed Recommendations
      </div>

      <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
        {recommendations.map((rec, idx) => (
          <div
            key={`${rec.title}-${idx}`}
            className="card-interactive rounded-xl border border-[#E9E5DC] bg-white p-3.5 text-xs shadow-card"
          >
            <div className="flex items-start justify-between gap-2">
              <p className="font-semibold text-slate-900">{rec.title}</p>
              <Badge
                variant={
                  rec.importance === 'high'
                    ? 'danger'
                    : rec.importance === 'medium'
                      ? 'warning'
                      : 'default'
                }
                className="shrink-0 text-[10px] uppercase"
              >
                {rec.importance}
              </Badge>
            </div>
            <p className="mt-1.5 leading-relaxed text-slate-600">{rec.finding}</p>
            <p className="mt-2 leading-relaxed text-slate-800">
              <span className="font-semibold">Next step:</span> {rec.suggested_action}
            </p>
            <div className="mt-2 flex flex-wrap items-center justify-between gap-1.5 text-[10px] text-slate-500">
              <span>Monitor: {rec.metric_to_monitor}</span>
              <div className="flex flex-wrap gap-1">
                {rec.evidence_ids.map((id) => (
                  <Badge key={id} variant="ai" className="font-mono text-[9px]">
                    {id}
                  </Badge>
                ))}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
