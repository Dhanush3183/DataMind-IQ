import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from 'react';
import {
  AlertTriangle,
  Database,
  Info,
  Loader2,
  Lock,
  Send,
  ShieldCheck,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { CopilotChart } from '@/components/charts/CopilotChart';
import { AgentActivityPanel } from '@/components/copilot/AgentActivityPanel';
import { EvidencePanel } from '@/components/copilot/EvidencePanel';
import { RecommendationsPanel } from '@/components/copilot/RecommendationsPanel';
import { SafeMarkdown } from '@/components/copilot/SafeMarkdown';
import { PageHeader } from '@/components/common/PageHeader';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { useSession } from '@/hooks/useSession';
import type { CopilotMessage } from '@/types/copilot';

function buildAdaptivePrompts(
  columns: Array<{ name: string; inferred_type: string; suggested_role: string }>,
): string[] {
  const prompts: string[] = ['Summarize my dataset and any data-quality issues.'];
  const measures = columns.filter((c) => c.suggested_role === 'measure' || c.inferred_type === 'numeric');
  const dims = columns.filter((c) => c.suggested_role === 'dimension' || c.inferred_type === 'categorical');
  const dates = columns.filter((c) => c.suggested_role === 'date' || c.inferred_type === 'datetime');

  const revCol = measures.find((c) => /rev|sales|amount/i.test(c.name));
  const qtyCol = measures.find((c) => /qty|quant|unit/i.test(c.name));
  const prodCol = dims.find((c) => /prod|item|dish|sku/i.test(c.name));
  const regCol = dims.find((c) => /reg|city|state|country|zone|market/i.test(c.name));
  const primaryMeasure = revCol ?? qtyCol ?? measures[0];
  const primaryDim = prodCol ?? regCol ?? dims[0];

  if (primaryMeasure && primaryDim) {
    prompts.push(`Which ${primaryDim.name} generated the highest ${primaryMeasure.name}?`);
  }
  if (dates.length > 0 && primaryMeasure) {
    prompts.push(`Show the historical ${primaryMeasure.name} trend over time.`);
  }
  if (measures.length >= 2) {
    prompts.push('Which numerical columns are most strongly correlated?');
  }
  if (primaryMeasure) {
    prompts.push(`Identify unusual outliers in ${primaryMeasure.name}.`);
  }
  if (dates.length > 0 && primaryMeasure) {
    prompts.push(`Predict future ${primaryMeasure.name} and explain which model was selected.`);
  }
  return prompts.slice(0, 6);
}

const STAGE_LABELS: Record<string, string> = {
  preparing: 'Preparing dataset metadata and conversation context...',
  analyzing: 'Waiting for Gemini and executing validated Python tools...',
  synthesizing: 'Preparing verified explanation...',
};

function MessageBubble({
  message,
  onFollowup,
  disabled,
}: {
  message: CopilotMessage;
  onFollowup: (prompt: string) => void;
  disabled: boolean;
}) {
  if (message.role === 'user') {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] rounded-2xl rounded-tr-sm bg-[#28685D] px-4 py-2.5 text-sm leading-relaxed text-white shadow-sm sm:max-w-[75%]">
          {message.content}
        </div>
      </div>
    );
  }

  const isError = message.status === 'error';
  const isConfigReq = message.status === 'configuration_required';
  const isBlocked = message.status === 'blocked';

  return (
    <div className="flex items-start gap-3">
      <div
        className={`mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border ${
          isError
            ? 'border-rose-200 bg-rose-50 text-rose-700'
            : isConfigReq || isBlocked
              ? 'border-[#EDD7A8] bg-[#FCF4E3] text-[#8A5610]'
              : 'border-[#E3D0E8] bg-[#F7F0F9] text-[#744180]'
        }`}
      >
        {isError || isConfigReq || isBlocked ? (
          <AlertTriangle className="h-4 w-4" aria-hidden="true" />
        ) : (
          <Sparkles className="h-4 w-4" aria-hidden="true" />
        )}
      </div>

      <div className="min-w-0 flex-1 space-y-2">
        <div
          className={`rounded-2xl rounded-tl-sm border px-4 py-3 shadow-xs ${
            isError
              ? 'border-rose-200 bg-rose-50/70 text-rose-900'
              : isConfigReq || isBlocked
                ? 'border-amber-200 bg-amber-50/70 text-amber-900'
                : 'border-slate-200 bg-white text-slate-800'
          }`}
        >
          {message.agentActivity && message.agentActivity.length > 0 && (
            <AgentActivityPanel
              activity={message.agentActivity}
              workflowSummary={message.workflowSummary}
              executionMetadata={message.executionMetadata}
            />
          )}

          <SafeMarkdown content={message.content} />

          {message.warnings && message.warnings.length > 0 && !isConfigReq && (
            <div className="mt-3 rounded-lg border border-amber-200/80 bg-amber-50/70 px-3 py-2 text-[11px] text-amber-800">
              {message.warnings.map((w, idx) => (
                <p key={idx}>{w}</p>
              ))}
            </div>
          )}

          {message.visualizations && message.visualizations.length > 0
            ? message.visualizations.map((viz, idx) => (
                <CopilotChart key={`${viz.title}-${idx}`} visualization={viz} />
              ))
            : message.visualization && <CopilotChart visualization={message.visualization} />}

          {message.recommendations && message.recommendations.length > 0 && (
            <RecommendationsPanel recommendations={message.recommendations} />
          )}

          {(message.evidence?.length || message.usedTools?.length) ? (
            <EvidencePanel
              evidence={message.evidence ?? []}
              usedTools={message.usedTools ?? []}
              metadata={message.metadata}
            />
          ) : null}
        </div>

        {message.suggestedFollowups && message.suggestedFollowups.length > 0 && (
          <div className="flex flex-wrap gap-1.5 pl-1">
            {message.suggestedFollowups.map((prompt) => (
              <button
                key={prompt}
                type="button"
                disabled={disabled}
                onClick={() => onFollowup(prompt)}
                className="cursor-pointer rounded-full border border-[#E9E5DC] bg-[#FAF9F6] px-3 py-1 text-left text-[11px] font-medium text-[#3D4A45] transition-colors hover:border-[#CCAED4] hover:bg-[#F7F0F9] hover:text-[#5E3368] disabled:cursor-not-allowed disabled:opacity-50"
              >
                {prompt}
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

export default function CopilotPage() {
  const {
    session,
    refreshCopilotStatus,
    sendCopilotMessage,
    clearCopilotConversation,
  } = useSession();

  const [draft, setDraft] = useState('');
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    void refreshCopilotStatus();
  }, [refreshCopilotStatus]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [session.chatHistory.length, session.isCopilotSending]);

  const hasDataset = session.activeDatasetLoaded && session.datasetProfile !== null;
  const maxLen = session.copilotStatus?.max_question_length ?? 2000;
  const copilotConfigured = session.copilotStatus?.configured ?? false;

  const suggestedPrompts = useMemo(() => {
    if (!session.datasetProfile) return [];
    return buildAdaptivePrompts(session.datasetProfile.columns);
  }, [session.datasetProfile]);

  const handleSubmit = async (questionText?: string) => {
    const text = (questionText ?? draft).trim();
    if (!text || !hasDataset || session.isCopilotSending) return;
    setDraft('');
    await sendCopilotMessage(text);
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      void handleSubmit();
    }
  };

  return (
    <div className="flex flex-col gap-5">
      <PageHeader
        eyebrow="LangGraph Multi-Agent AI"
        eyebrowClassName="text-[#744180]"
        title="DataMind Copilot"
        description="Coordinated team of specialist AI agents backed by validated Python calculations, PredictIQ forecasting, and evidence verification."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {session.copilotStatus ? (
              <Badge variant={copilotConfigured ? 'success' : 'warning'}>
                {copilotConfigured
                  ? `Gemini Ready · ${session.copilotStatus.model}`
                  : 'GEMINI_API_KEY not configured'}
              </Badge>
            ) : (
              <Badge variant="default">Checking AI status…</Badge>
            )}
            {session.chatHistory.length > 0 && (
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={clearCopilotConversation}
              >
                <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                Clear conversation
              </Button>
            )}
          </div>
        }
      />

      {/* Transparent data privacy notice */}
      <div className="flex items-start gap-2.5 rounded-2xl border border-[#E9E5DC] bg-[#F8F5EF] px-4 py-3 text-xs leading-relaxed text-[#535D57]">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#744180]" aria-hidden="true" />
        <p>
          <span className="font-semibold text-[#26332F]">Privacy &amp; tool-execution notice:</span>{' '}
          The uploaded dataset is processed in memory by the FastAPI backend. Relevant dataset
          summaries and aggregated analytical results are sent to Google Gemini to generate
          responses. DataMind IQ does not maintain permanent application-level dataset or chat
          storage, and Gemini never executes arbitrary SQL or Python code.
        </p>
      </div>

      {/* Main conversational workspace */}
      <div className="flex min-h-[540px] flex-col overflow-hidden rounded-2xl border border-[#E9E5DC] bg-white shadow-card">
        {/* Top workspace bar */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E9E5DC] bg-[#F8F5EF] px-5 py-3.5">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-[#E3D0E8] bg-[#F7F0F9] text-[#744180]">
              <Sparkles className="h-4 w-4" aria-hidden="true" />
            </div>
            <div>
              <p className="text-sm font-semibold text-[#26332F]">DataMind AI Team</p>
              <p className="text-xs text-[#666F69]">
                LangGraph Supervisor &amp; Specialists · Gemini interprets · Python calculates
                {session.copilotStatus
                  ? ` · ${session.copilotStatus.tool_count} approved tools`
                  : ''}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {hasDataset ? (
              <Badge variant="ai" className="max-w-[260px] truncate">
                <Database className="mr-1 h-3 w-3 shrink-0" aria-hidden="true" />
                {session.filename}
                {session.selectedSheet ? ` · ${session.selectedSheet}` : ''}
              </Badge>
            ) : (
              <Badge variant="default">No dataset loaded</Badge>
            )}
          </div>
        </div>

        {/* Conversation body */}
        <div className="flex-1 space-y-5 overflow-y-auto px-4 py-6 sm:px-6">
          {!hasDataset ? (
            <div className="flex h-full min-h-[320px] flex-col items-center justify-center text-center">
              <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-xl border border-slate-200 bg-slate-50 text-slate-400">
                <Database className="h-6 w-6" aria-hidden="true" />
              </div>
              <h2 className="text-base font-semibold tracking-tight text-slate-900 sm:text-lg">
                Load a dataset to start asking questions
              </h2>
              <p className="mt-2 max-w-md text-sm leading-relaxed text-slate-600">
                Upload a CSV or Excel workbook on the Overview page first. DataMind Copilot will
                inspect its schema and answer questions using verified Python analytics.
              </p>
              <Link
                to="/"
                className="mt-5 inline-flex items-center justify-center rounded-xl bg-[#744180] px-4 py-2 text-sm font-medium text-white shadow-sm transition-colors hover:bg-[#5E3368]"
              >
                Go to Overview Upload
              </Link>
            </div>
          ) : session.chatHistory.length === 0 ? (
            <div className="flex h-full min-h-[320px] flex-col items-center justify-center text-center">
              <div className="mb-4 flex h-13 w-13 items-center justify-center rounded-2xl border border-[#E3D0E8] bg-[#F7F0F9] text-[#744180]">
                <Sparkles className="h-6 w-6" aria-hidden="true" />
              </div>
              <h2 className="text-lg font-bold tracking-tight text-[#26332F] sm:text-xl">
                Meet your AI data analyst.
              </h2>
              <p className="mt-2 max-w-lg text-sm leading-relaxed text-slate-600">
                Ask questions about your data, understand business performance, explore forecasts,
                and uncover meaningful insights through natural conversation.
              </p>

              {session.copilotStatus && !copilotConfigured && (
                <div className="mt-4 max-w-xl rounded-lg border border-amber-200 bg-amber-50 px-4 py-2.5 text-left text-xs text-amber-900">
                  <p className="font-semibold">Backend configuration required</p>
                  <p className="mt-0.5 leading-relaxed">
                    Add <code className="font-mono">GEMINI_API_KEY</code> to{' '}
                    <code className="font-mono">backend/.env</code> (or Render environment
                    settings) to enable live Gemini responses. Other DataMind IQ pages work without
                    it.
                  </p>
                </div>
              )}

              <div className="mt-7 w-full max-w-2xl">
                <p className="mb-2.5 text-[11px] font-semibold tracking-wider text-slate-400 uppercase">
                  Suggested prompts for {session.filename}
                </p>
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  {suggestedPrompts.map((question) => (
                    <button
                      key={question}
                      type="button"
                      onClick={() => void handleSubmit(question)}
                      disabled={session.isCopilotSending}
                      className="card-interactive rounded-xl border border-[#E9E5DC] bg-[#FAF9F6] px-3.5 py-2.5 text-left text-xs leading-relaxed text-[#3D4A45] hover:border-[#CCAED4] hover:bg-[#F7F0F9] hover:text-[#4F2958] disabled:cursor-not-allowed disabled:opacity-50 cursor-pointer"
                    >
                      &ldquo;{question}&rdquo;
                    </button>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            <div className="mx-auto max-w-3xl space-y-5">
              {session.chatHistory.map((msg) => (
                <MessageBubble
                  key={msg.id}
                  message={msg}
                  onFollowup={(prompt) => void handleSubmit(prompt)}
                  disabled={session.isCopilotSending}
                />
              ))}

              {session.isCopilotSending && (
                <div
                  role="status"
                  aria-live="polite"
                  className="flex items-center gap-3 rounded-xl border border-[#E3D0E8] bg-[#F7F0F9]/80 px-4 py-3 text-xs text-[#5E3368]"
                >
                  <Loader2 className="h-4 w-4 shrink-0 animate-spin text-[#744180]" aria-hidden="true" />
                  <span>{STAGE_LABELS[session.copilotStage] ?? 'Working on your request…'}</span>
                </div>
              )}
              <div ref={bottomRef} />
            </div>
          )}
        </div>

        {/* Composer */}
        <div className="border-t border-[#E9E5DC] bg-[#F8F5EF] p-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void handleSubmit();
            }}
            className="mx-auto max-w-3xl"
          >
            <div
              className={`flex items-end gap-2 rounded-2xl border px-3.5 py-2 transition-all duration-150 ${
                hasDataset
                  ? 'border-[#D8D2C5] bg-white shadow-card focus-within:border-[#744180] focus-within:ring-2 focus-within:ring-[#E3D0E8]'
                  : 'border-[#E9E5DC] bg-[#F4F1EA]'
              }`}
            >
              {!hasDataset && (
                <Lock className="mb-2 h-4 w-4 shrink-0 text-slate-400" aria-hidden="true" />
              )}
              <textarea
                rows={1}
                value={draft}
                maxLength={maxLen}
                disabled={!hasDataset || session.isCopilotSending}
                onChange={(e) => setDraft(e.target.value)}
                onKeyDown={handleKeyDown}
                aria-label="Ask DataMind Copilot"
                placeholder={
                  hasDataset
                    ? 'Ask about totals, product rankings, trends, correlations, outliers, forecasts, or scenarios…'
                    : 'Upload a dataset on the Overview page to enable DataMind Copilot.'
                }
                className="max-h-32 min-h-[36px] w-full resize-none bg-transparent py-1.5 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none disabled:cursor-not-allowed disabled:text-slate-500"
              />
              <Button
                type="submit"
                variant="ai"
                size="sm"
                disabled={!hasDataset || session.isCopilotSending || !draft.trim()}
                aria-label="Send message"
                className="mb-0.5 shrink-0"
              >
                {session.isCopilotSending ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                ) : (
                  <Send className="h-3.5 w-3.5" aria-hidden="true" />
                )}
                <span className="hidden sm:inline">Send</span>
              </Button>
            </div>

            <div className="mt-2 flex flex-wrap items-center justify-between gap-2 px-1 text-[11px] text-slate-500">
              <span className="inline-flex items-center gap-1.5">
                <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
                No arbitrary SQL or Python execution · Enter to send · Shift+Enter for new line
              </span>
              <span className="font-mono text-[10px] text-slate-400">
                {draft.length}/{maxLen}
              </span>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
