import { useEffect, useState } from 'react';
import { Loader2, Play, RotateCcw, SlidersHorizontal, X } from 'lucide-react';
import { Button } from '@/components/ui/button';
import type {
  AggregationMethod,
  AnalysisConfig,
  AnalysisOptionsSummary,
  AnomalyMethod,
  CorrelationMethod,
  TimeGranularity,
} from '@/types/analysis';

interface AnalysisSettingsPanelProps {
  open: boolean;
  options: AnalysisOptionsSummary;
  resolvedConfig: Record<string, unknown>;
  currentConfig: AnalysisConfig;
  isAnalyzing: boolean;
  onApply: (config: AnalysisConfig) => void;
  onResetDefaults: () => void;
  onClose: () => void;
}

const GRANULARITY_OPTIONS: TimeGranularity[] = [
  'daily',
  'weekly',
  'monthly',
  'quarterly',
  'yearly',
];

export function AnalysisSettingsPanel({
  open,
  options,
  resolvedConfig,
  currentConfig,
  isAnalyzing,
  onApply,
  onResetDefaults,
  onClose,
}: AnalysisSettingsPanelProps) {
  const [draft, setDraft] = useState<AnalysisConfig>(currentConfig);

  useEffect(() => {
    if (open) {
      setDraft({
        date_column:
          currentConfig.date_column ?? (resolvedConfig.date_column as string | null) ?? null,
        primary_metric:
          currentConfig.primary_metric ?? (resolvedConfig.primary_metric as string | null) ?? null,
        group_by: currentConfig.group_by ?? (resolvedConfig.group_by as string | null) ?? null,
        aggregation:
          currentConfig.aggregation ??
          ((resolvedConfig.aggregation as AggregationMethod) || 'sum'),
        time_granularity:
          currentConfig.time_granularity ??
          (resolvedConfig.time_granularity as TimeGranularity | null) ??
          null,
        top_n_categories:
          currentConfig.top_n_categories ??
          ((resolvedConfig.top_n_categories as number) || 10),
        correlation_method:
          currentConfig.correlation_method ??
          ((resolvedConfig.correlation_method as CorrelationMethod) || 'pearson'),
        correlation_columns:
          currentConfig.correlation_columns ??
          ((resolvedConfig.correlation_columns as string[]) || []),
        anomaly_method:
          currentConfig.anomaly_method ??
          ((resolvedConfig.anomaly_method as AnomalyMethod) || 'iqr'),
        anomaly_column:
          currentConfig.anomaly_column ?? (resolvedConfig.anomaly_column as string | null) ?? null,
        currency:
          currentConfig.currency ?? (resolvedConfig.currency as string | null) ?? '',
      });
    }
  }, [open, currentConfig, resolvedConfig]);

  if (!open) return null;

  const toggleCorrelationColumn = (colName: string) => {
    setDraft((prev) => {
      const list = prev.correlation_columns ?? [];
      const next = list.includes(colName)
        ? list.filter((c) => c !== colName)
        : list.length < 12
          ? [...list, colName]
          : list;
      return { ...prev, correlation_columns: next };
    });
  };

  return (
    <section
      aria-label="Analysis settings"
      className="rounded-xl border border-slate-200 bg-white p-5 shadow-card sm:p-6"
    >
      <div className="flex items-start justify-between gap-3 border-b border-slate-100 pb-4">
        <div className="flex items-center gap-2.5">
          <SlidersHorizontal className="h-4 w-4 text-blue-700" aria-hidden="true" />
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Analysis Settings</h2>
            <p className="text-xs text-slate-500">
              Adjust columns, aggregation, and statistical methods, then click Apply Analysis.
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close analysis settings"
          className="rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700 cursor-pointer"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      <div className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <div>
          <label htmlFor="cfg-date" className="text-xs font-medium text-slate-700">
            Date Column
          </label>
          <select
            id="cfg-date"
            value={draft.date_column ?? ''}
            onChange={(e) => setDraft({ ...draft, date_column: e.target.value || null })}
            className="mt-1.5 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-900 focus:border-[#2C629C] focus:outline-none"
          >
            {options.date_columns.length === 0 && <option value="">No date columns detected</option>}
            {options.date_columns.map((c) => (
              <option key={c.name} value={c.name}>
                {c.name}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="cfg-granularity" className="text-xs font-medium text-slate-700">
            Time Granularity
          </label>
          <select
            id="cfg-granularity"
            value={draft.time_granularity ?? ''}
            onChange={(e) =>
              setDraft({
                ...draft,
                time_granularity: (e.target.value || null) as TimeGranularity | null,
              })
            }
            className="mt-1.5 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-900 focus:border-[#2C629C] focus:outline-none"
          >
            <option value="">Auto</option>
            {GRANULARITY_OPTIONS.map((g) => (
              <option key={g} value={g}>
                {g.charAt(0).toUpperCase() + g.slice(1)}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="cfg-metric" className="text-xs font-medium text-slate-700">
            Primary Measure
          </label>
          <select
            id="cfg-metric"
            value={draft.primary_metric ?? ''}
            onChange={(e) => setDraft({ ...draft, primary_metric: e.target.value || null })}
            className="mt-1.5 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-900 focus:border-[#2C629C] focus:outline-none"
          >
            {options.numeric_columns.length === 0 && (
              <option value="">No numeric measures detected</option>
            )}
            {options.numeric_columns.map((c) => (
              <option key={c.name} value={c.name}>
                {c.name}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="cfg-agg" className="text-xs font-medium text-slate-700">
            Aggregation Method
          </label>
          <select
            id="cfg-agg"
            value={draft.aggregation ?? 'sum'}
            onChange={(e) =>
              setDraft({ ...draft, aggregation: e.target.value as AggregationMethod })
            }
            className="mt-1.5 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-900 focus:border-[#2C629C] focus:outline-none"
          >
            <option value="sum">Sum</option>
            <option value="mean">Mean (Average)</option>
            <option value="median">Median</option>
            <option value="count">Count</option>
          </select>
        </div>

        <div>
          <label htmlFor="cfg-group" className="text-xs font-medium text-slate-700">
            Primary Grouping Dimension
          </label>
          <select
            id="cfg-group"
            value={draft.group_by ?? ''}
            onChange={(e) => setDraft({ ...draft, group_by: e.target.value || null })}
            className="mt-1.5 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-900 focus:border-[#2C629C] focus:outline-none"
          >
            {options.dimension_columns.length === 0 && (
              <option value="">No dimensions detected</option>
            )}
            {options.dimension_columns.map((c) => (
              <option key={c.name} value={c.name}>
                {c.name}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="cfg-topn" className="text-xs font-medium text-slate-700">
            Top Categories Shown
          </label>
          <select
            id="cfg-topn"
            value={draft.top_n_categories ?? 10}
            onChange={(e) => setDraft({ ...draft, top_n_categories: Number(e.target.value) })}
            className="mt-1.5 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-900 focus:border-[#2C629C] focus:outline-none"
          >
            <option value={5}>Top 5</option>
            <option value={10}>Top 10</option>
            <option value={15}>Top 15</option>
          </select>
        </div>

        <div>
          <label htmlFor="cfg-corr-method" className="text-xs font-medium text-slate-700">
            Correlation Method
          </label>
          <select
            id="cfg-corr-method"
            value={draft.correlation_method ?? 'pearson'}
            onChange={(e) =>
              setDraft({ ...draft, correlation_method: e.target.value as CorrelationMethod })
            }
            className="mt-1.5 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-900 focus:border-[#2C629C] focus:outline-none"
          >
            <option value="pearson">Pearson</option>
            <option value="spearman">Spearman (Rank)</option>
          </select>
        </div>

        <div>
          <label htmlFor="cfg-anom-method" className="text-xs font-medium text-slate-700">
            Anomaly Detection Method
          </label>
          <select
            id="cfg-anom-method"
            value={draft.anomaly_method ?? 'iqr'}
            onChange={(e) =>
              setDraft({ ...draft, anomaly_method: e.target.value as AnomalyMethod })
            }
            className="mt-1.5 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-900 focus:border-[#2C629C] focus:outline-none"
          >
            <option value="iqr">IQR (1.5 × IQR)</option>
            <option value="mad">Modified MAD (z &gt; 3.5)</option>
          </select>
        </div>

        <div>
          <label htmlFor="cfg-anom-col" className="text-xs font-medium text-slate-700">
            Anomaly Target Column
          </label>
          <select
            id="cfg-anom-col"
            value={draft.anomaly_column ?? ''}
            onChange={(e) => setDraft({ ...draft, anomaly_column: e.target.value || null })}
            className="mt-1.5 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-900 focus:border-[#2C629C] focus:outline-none"
          >
            {options.numeric_columns.length === 0 && (
              <option value="">No numeric columns detected</option>
            )}
            {options.numeric_columns.map((c) => (
              <option key={c.name} value={c.name}>
                {c.name}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="cfg-currency" className="text-xs font-medium text-slate-700">
            Currency Display (optional)
          </label>
          <select
            id="cfg-currency"
            value={draft.currency ?? ''}
            onChange={(e) => setDraft({ ...draft, currency: e.target.value || null })}
            className="mt-1.5 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-900 focus:border-[#2C629C] focus:outline-none"
          >
            <option value="">Neutral / Auto-detect symbol</option>
            <option value="USD">USD ($)</option>
            <option value="INR">INR (₹)</option>
            <option value="EUR">EUR (€)</option>
            <option value="GBP">GBP (£)</option>
          </select>
        </div>
      </div>

      {options.numeric_columns.length > 1 && (
        <div className="mt-5 border-t border-slate-100 pt-4">
          <p className="text-xs font-medium text-slate-700">
            Correlation Columns (select up to 12)
          </p>
          <div className="mt-2 flex flex-wrap gap-2">
            {options.numeric_columns.map((col) => {
              const selected = (draft.correlation_columns ?? []).includes(col.name);
              return (
                <button
                  key={col.name}
                  type="button"
                  onClick={() => toggleCorrelationColumn(col.name)}
                  className={`rounded-full border px-3 py-1 text-xs font-medium transition-colors cursor-pointer ${
                    selected
                      ? 'border-[#2C629C] bg-[#EDF4FB] text-[#224E7E]'
                      : 'border-slate-200 bg-slate-50 text-slate-600 hover:border-slate-300'
                  }`}
                >
                  {col.name}
                </button>
              );
            })}
          </div>
        </div>
      )}

      <div className="mt-5 flex flex-wrap items-center justify-end gap-2.5 border-t border-slate-100 pt-4">
        <Button variant="secondary" size="sm" onClick={onResetDefaults} disabled={isAnalyzing}>
          <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
          Reset defaults
        </Button>
        <Button
          size="sm"
          disabled={isAnalyzing}
          onClick={() =>
            onApply({
              ...draft,
              correlation_columns:
                draft.correlation_columns && draft.correlation_columns.length >= 2
                  ? draft.correlation_columns
                  : null,
              currency: draft.currency || null,
            })
          }
        >
          {isAnalyzing ? (
            <>
              <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
              Running...
            </>
          ) : (
            <>
              <Play className="h-3.5 w-3.5" aria-hidden="true" />
              Apply Analysis
            </>
          )}
        </Button>
      </div>
    </section>
  );
}
