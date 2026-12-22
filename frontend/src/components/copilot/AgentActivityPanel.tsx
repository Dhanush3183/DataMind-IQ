import { useState } from 'react';
import {
  AlertCircle,
  BarChart3,
  Bot,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Database,
  GitBranch,
  Lightbulb,
  LineChart,
  MinusCircle,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
} from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import type {
  AgentActivityItem,
  AgentName,
  ExecutionMetadata,
  WorkflowSummary,
} from '@/types/copilot';

interface AgentActivityPanelProps {
  activity: AgentActivityItem[];
  workflowSummary?: WorkflowSummary | null;
  executionMetadata?: ExecutionMetadata | null;
}

const AGENT_ICONS: Record<AgentName, typeof Bot> = {
  supervisor: GitBranch,
  dataset_intelligence: Database,
  business_analytics: BarChart3,
  forecasting: LineChart,
  scenario_inventory: SlidersHorizontal,
  visualization: BarChart3,
  business_insights: Lightbulb,
  validation: ShieldCheck,
  response_composer: Sparkles,
  general_assistant: Bot,
};

const AGENT_ICON_COLORS: Record<AgentName, string> = {
  supervisor: 'text-[#744180]',
  dataset_intelligence: 'text-[#28685D]',
  business_analytics: 'text-[#2C629C]',
  forecasting: 'text-[#4F46A5]',
  scenario_inventory: 'text-[#9A6316]',
  visualization: 'text-[#2C629C]',
  business_insights: 'text-[#C25E3A]',
  validation: 'text-[#2A7456]',
  response_composer: 'text-[#744180]',
  general_assistant: 'text-[#535D57]',
};

function statusBadgeVariant(status: AgentActivityItem['status']) {
  if (status === 'completed') return 'success' as const;
  if (status === 'failed') return 'danger' as const;
  if (status === 'working') return 'ai' as const;
  return 'default' as const;
}

export function AgentActivityPanel({
  activity,
  workflowSummary,
  executionMetadata,
}: AgentActivityPanelProps) {
  const [expanded, setExpanded] = useState(false);

  if (activity.length === 0) return null;

  const completedCount = activity.filter((a) => a.status === 'completed').length;
  const failedCount = activity.filter((a) => a.status === 'failed').length;

  return (
    <div className="mb-3 rounded-xl border border-[#E3D0E8] bg-[#FBF8FC]">
      <button
        type="button"
        onClick={() => setExpanded((prev) => !prev)}
        aria-expanded={expanded}
        className="flex w-full cursor-pointer items-center justify-between gap-2 px-3 py-2 text-left text-xs text-[#535D57] transition-colors hover:text-[#26332F]"
      >
        <span className="inline-flex flex-wrap items-center gap-1.5">
          {expanded ? (
            <ChevronDown className="h-3.5 w-3.5 text-[#744180]" aria-hidden="true" />
          ) : (
            <ChevronRight className="h-3.5 w-3.5 text-[#744180]" aria-hidden="true" />
          )}
          <GitBranch className="h-3.5 w-3.5 text-[#744180]" aria-hidden="true" />
          <span className="font-semibold text-[#26332F]">DataMind AI Team</span>
          <span className="text-[11px] text-slate-500">
            · {completedCount} completed{failedCount > 0 ? `, ${failedCount} failed` : ''}
          </span>
          {executionMetadata && (
            <span className="text-[11px] text-slate-400">
              · {executionMetadata.tool_calls} tool call{executionMetadata.tool_calls === 1 ? '' : 's'}
              · {executionMetadata.gemini_calls} Gemini call{executionMetadata.gemini_calls === 1 ? '' : 's'}
              · {executionMetadata.duration_ms} ms
            </span>
          )}
        </span>
        <div className="flex items-center gap-1.5">
          {workflowSummary && (
            <Badge
              variant={
                workflowSummary.validation_status === 'passed'
                  ? 'success'
                  : workflowSummary.validation_status === 'failed'
                    ? 'danger'
                    : 'warning'
              }
              className="text-[10px]"
            >
              {workflowSummary.complexity.replace('_', ' ')}
            </Badge>
          )}
          <span className="text-[11px] font-semibold text-[#744180]">
            {expanded ? 'Hide' : 'Activity'}
          </span>
        </div>
      </button>

      {expanded && (
        <div className="space-y-1.5 border-t border-slate-200 px-3 py-2.5">
          {activity.map((item, idx) => {
            const Icon = AGENT_ICONS[item.agent] ?? Bot;
            const StatusIcon =
              item.status === 'completed'
                ? CheckCircle2
                : item.status === 'failed'
                  ? AlertCircle
                  : MinusCircle;

            return (
              <div
                key={`${item.agent}-${idx}`}
                className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-slate-200/80 bg-white px-2.5 py-1.5 text-xs"
              >
                <div className="flex min-w-0 items-center gap-2">
                  <Icon
                    className={`h-3.5 w-3.5 shrink-0 ${AGENT_ICON_COLORS[item.agent] ?? 'text-[#535D57]'}`}
                    aria-hidden="true"
                  />
                  <div className="min-w-0">
                    <span className="font-semibold text-slate-800">{item.display_name}</span>
                    <span className="ml-2 text-slate-500">{item.summary}</span>
                  </div>
                </div>
                <div className="flex shrink-0 items-center gap-1.5">
                  {item.duration_ms != null && (
                    <span className="font-mono text-[10px] text-slate-400">
                      {item.duration_ms}ms
                    </span>
                  )}
                  <Badge variant={statusBadgeVariant(item.status)} className="text-[10px]">
                    <StatusIcon className="mr-1 h-2.5 w-2.5" aria-hidden="true" />
                    {item.status}
                  </Badge>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
