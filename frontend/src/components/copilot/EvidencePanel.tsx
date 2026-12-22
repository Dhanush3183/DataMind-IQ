import { useState } from 'react';
import { ChevronDown, ChevronRight, ShieldCheck, Wrench } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import type { CopilotEvidenceItem, CopilotResponseMetadata } from '@/types/copilot';

interface EvidencePanelProps {
  evidence: CopilotEvidenceItem[];
  usedTools: string[];
  metadata?: CopilotResponseMetadata;
}

export function EvidencePanel({ evidence, usedTools, metadata }: EvidencePanelProps) {
  const [expanded, setExpanded] = useState(false);

  if (evidence.length === 0 && usedTools.length === 0) return null;

  return (
    <div className="mt-3 rounded-lg border border-slate-200 bg-slate-50/70">
      <button
        type="button"
        onClick={() => setExpanded((prev) => !prev)}
        aria-expanded={expanded}
        className="flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-xs text-slate-600 transition-colors hover:text-slate-900"
      >
        <span className="inline-flex flex-wrap items-center gap-1.5">
          {expanded ? (
            <ChevronDown className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
          ) : (
            <ChevronRight className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
          )}
          <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
          <span className="font-medium text-slate-700">
            Verified Evidence ({evidence.length || usedTools.length})
          </span>
          {metadata && metadata.tool_calls_executed > 0 && (
            <span className="text-[11px] text-slate-400">
              · {metadata.tool_calls_executed} tool call{metadata.tool_calls_executed === 1 ? '' : 's'} · {metadata.tool_rounds} round{metadata.tool_rounds === 1 ? '' : 's'}
            </span>
          )}
        </span>
        <span className="text-[11px] font-medium text-blue-700">
          {expanded ? 'Hide details' : 'View details'}
        </span>
      </button>

      {expanded && (
        <div className="space-y-2.5 border-t border-slate-200 px-3 py-2.5">
          {usedTools.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5">
              <Wrench className="h-3 w-3 text-slate-400" aria-hidden="true" />
              {usedTools.map((tool) => (
                <Badge key={tool} variant="default" className="font-mono text-[10px]">
                  {tool}
                </Badge>
              ))}
            </div>
          )}

          {evidence.map((item, idx) => (
            <div
              key={`${item.evidence_id ?? item.tool}-${idx}`}
              className="rounded-md border border-slate-200 bg-white px-3 py-2 text-xs"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-1.5">
                  {item.evidence_id && (
                    <Badge variant="brand" className="font-mono text-[10px]">
                      {item.evidence_id}
                    </Badge>
                  )}
                  <p className="font-semibold text-slate-800">{item.title}</p>
                </div>
                <span className="font-mono text-[10px] text-slate-400">
                  {item.source_agent ? `${item.source_agent} · ` : ''}
                  {item.tool}
                </span>
              </div>
              <p className="mt-1 text-slate-600">{item.result_summary}</p>
              <div className="mt-1.5 flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-slate-500">
                {item.metric && (
                  <span>
                    Metric: <span className="font-medium text-slate-700">{item.metric}</span>
                  </span>
                )}
                {item.group_by && (
                  <span>
                    Group: <span className="font-medium text-slate-700">{item.group_by}</span>
                  </span>
                )}
                {item.date_column && (
                  <span>
                    Date: <span className="font-medium text-slate-700">{item.date_column}</span>
                  </span>
                )}
                {item.method && (
                  <span>
                    Method: <span className="font-medium text-slate-700">{item.method}</span>
                  </span>
                )}
              </div>
              {item.limitations && item.limitations.length > 0 && (
                <p className="mt-1 text-[10px] text-slate-400">
                  Note: {item.limitations.join(' ')}
                </p>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
