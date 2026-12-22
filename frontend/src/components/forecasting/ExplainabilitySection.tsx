import { CheckCircle2, Info } from 'lucide-react';
import { SectionCard } from '@/components/common/SectionCard';
import { Badge } from '@/components/ui/badge';
import type { ExplainabilityPayload } from '@/types/forecast';

interface ExplainabilitySectionProps {
  explainability: ExplainabilityPayload;
}

export function ExplainabilitySection({ explainability }: ExplainabilitySectionProps) {
  return (
    <SectionCard
      title={`Model Explainability — ${explainability.display_name}`}
      description="Transparent configuration details derived strictly from the fitted model and validation folds (no Gemini AI)."
    >
      <p className="text-sm leading-relaxed text-slate-700">{explainability.summary}</p>

      <div className="mt-5 grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div>
          <h4 className="text-xs font-semibold tracking-wider text-slate-500 uppercase">
            Why This Model Was Selected
          </h4>
          <ul className="mt-2.5 space-y-2 text-xs leading-relaxed text-slate-700">
            {explainability.why_selected.map((reason) => (
              <li key={reason} className="flex items-start gap-2">
                <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600" aria-hidden="true" />
                <span>{reason}</span>
              </li>
            ))}
          </ul>

          {Object.keys(explainability.components).length > 0 && (
            <div className="mt-4 rounded-lg border border-slate-100 bg-slate-50 p-3.5">
              <p className="text-[11px] font-semibold text-slate-600 uppercase">
                Fitted Parameters &amp; Components
              </p>
              <dl className="mt-2 grid grid-cols-2 gap-x-4 gap-y-1.5 text-xs">
                {Object.entries(explainability.components).map(([k, v]) => (
                  <div key={k} className="flex items-center justify-between gap-2">
                    <dt className="text-slate-500">{k.replace(/_/g, ' ')}</dt>
                    <dd className="font-mono font-medium text-slate-800">
                      {v === null ? 'none' : String(v)}
                    </dd>
                  </div>
                ))}
              </dl>
            </div>
          )}
        </div>

        <div>
          {explainability.feature_importance.length > 0 ? (
            <>
              <h4 className="text-xs font-semibold tracking-wider text-slate-500 uppercase">
                Held-Out Permutation Feature Importance
              </h4>
              <ul className="mt-2.5 space-y-2 text-xs">
                {explainability.feature_importance.map((fi) => (
                  <li key={fi.feature} className="space-y-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="flex items-center gap-1.5 font-mono text-slate-800">
                        {fi.feature}
                        <Badge variant="default" className="px-1.5 py-0 font-sans text-[10px]">
                          {fi.group}
                        </Badge>
                      </span>
                      <span className="font-mono text-slate-600">{fi.importance.toFixed(1)}%</span>
                    </div>
                    <div className="h-1.5 overflow-hidden rounded-full bg-slate-100">
                      <div
                        className="h-full rounded-full bg-blue-600"
                        style={{ width: `${Math.min(100, Math.max(2, fi.importance))}%` }}
                      />
                    </div>
                  </li>
                ))}
              </ul>
              {explainability.importance_note && (
                <p className="mt-2 text-[11px] text-slate-500">{explainability.importance_note}</p>
              )}
            </>
          ) : (
            <>
              <h4 className="text-xs font-semibold tracking-wider text-slate-500 uppercase">
                Known Limitations
              </h4>
              <ul className="mt-2.5 space-y-2 text-xs leading-relaxed text-slate-600">
                {explainability.limitations.map((lim) => (
                  <li key={lim} className="flex items-start gap-2">
                    <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-400" aria-hidden="true" />
                    <span>{lim}</span>
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>
      </div>

      {explainability.feature_importance.length > 0 && explainability.limitations.length > 0 && (
        <div className="mt-5 border-t border-slate-100 pt-4 text-xs text-slate-600">
          <p className="font-semibold text-slate-700">Limitations</p>
          <ul className="mt-1.5 list-disc space-y-1 pl-5">
            {explainability.limitations.map((lim) => (
              <li key={lim}>{lim}</li>
            ))}
          </ul>
        </div>
      )}
    </SectionCard>
  );
}
