import { Loader2, Play, SlidersHorizontal } from 'lucide-react';
import { Button } from '@/components/ui/button';
import type { AggregationMethod } from '@/types/analysis';
import type {
  AnomalyPolicy,
  ForecastConfig,
  ForecastFrequency,
  MissingPeriodPolicy,
  SelectionMetric,
} from '@/types/forecast';

interface ForecastConfigPanelProps {
  draft: ForecastConfig;
  onChange: (next: ForecastConfig) => void;
  dateColumns: string[];
  numericColumns: string[];
  dimensionColumns: string[];
  availableGroups: string[];
  isForecasting: boolean;
  onRun: () => void;
}

export function ForecastConfigPanel({
  draft,
  onChange,
  dateColumns,
  numericColumns,
  dimensionColumns,
  availableGroups,
  isForecasting,
  onRun,
}: ForecastConfigPanelProps) {
  const toggleGroup = (g: string) => {
    const current = draft.selected_groups ?? [];
    const next = current.includes(g)
      ? current.filter((x) => x !== g)
      : current.length < 10
        ? [...current, g]
        : current;
    onChange({ ...draft, selected_groups: next.length > 0 ? next : null });
  };

  return (
    <section
      aria-label="Forecast configuration"
      className="rounded-2xl border border-[#E9E5DC] bg-white p-5 shadow-card sm:p-6"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#F4F1EA] pb-4">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-[#D5D2F2] bg-[#F1F0FB] text-[#4F46A5]">
            <SlidersHorizontal className="h-4 w-4" aria-hidden="true" />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-[#26332F]">Forecast Configuration</h2>
            <p className="text-xs text-[#666F69]">
              Select target, calendar frequency, horizon, and preprocessing policies.
            </p>
          </div>
        </div>
        <Button variant="forecast" onClick={onRun} disabled={isForecasting}>
          {isForecasting ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              Running Forecast...
            </>
          ) : (
            <>
              <Play className="h-4 w-4" aria-hidden="true" />
              Run Forecast
            </>
          )}
        </Button>
      </div>

      <div className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div>
          <label htmlFor="fc-date" className="text-xs font-medium text-slate-700">
            Date Column
          </label>
          <select
            id="fc-date"
            value={draft.date_column ?? ''}
            onChange={(e) => onChange({ ...draft, date_column: e.target.value || null })}
            className="mt-1.5 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-900"
          >
            {dateColumns.length === 0 && <option value="">Auto-detect</option>}
            {dateColumns.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="fc-target" className="text-xs font-medium text-slate-700">
            Target Measure
          </label>
          <select
            id="fc-target"
            value={draft.target_column ?? ''}
            onChange={(e) => onChange({ ...draft, target_column: e.target.value || null })}
            className="mt-1.5 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-900"
          >
            {numericColumns.length === 0 && <option value="">Auto-detect</option>}
            {numericColumns.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="fc-agg" className="text-xs font-medium text-slate-700">
            Aggregation
          </label>
          <select
            id="fc-agg"
            value={draft.aggregation ?? 'sum'}
            onChange={(e) =>
              onChange({ ...draft, aggregation: e.target.value as AggregationMethod })
            }
            className="mt-1.5 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-900"
          >
            <option value="sum">Sum</option>
            <option value="mean">Mean</option>
            <option value="median">Median</option>
            <option value="count">Count</option>
          </select>
        </div>

        <div>
          <label htmlFor="fc-freq" className="text-xs font-medium text-slate-700">
            Time Frequency
          </label>
          <select
            id="fc-freq"
            value={draft.frequency ?? ''}
            onChange={(e) =>
              onChange({
                ...draft,
                frequency: (e.target.value || null) as ForecastFrequency | null,
              })
            }
            className="mt-1.5 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-900"
          >
            <option value="">Auto-detect</option>
            <option value="daily">Daily</option>
            <option value="weekly">Weekly</option>
            <option value="monthly">Monthly</option>
            <option value="quarterly">Quarterly</option>
            <option value="yearly">Yearly</option>
          </select>
        </div>

        <div>
          <label htmlFor="fc-horizon" className="text-xs font-medium text-slate-700">
            Forecast Horizon (periods)
          </label>
          <input
            id="fc-horizon"
            type="number"
            min={1}
            max={90}
            value={draft.horizon ?? ''}
            placeholder="Auto"
            onChange={(e) =>
              onChange({
                ...draft,
                horizon: e.target.value ? Math.max(1, Math.min(90, Number(e.target.value))) : null,
              })
            }
            className="mt-1.5 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-900"
          />
        </div>

        <div>
          <label htmlFor="fc-group" className="text-xs font-medium text-slate-700">
            Group By (optional)
          </label>
          <select
            id="fc-group"
            value={draft.group_by ?? ''}
            onChange={(e) =>
              onChange({
                ...draft,
                group_by: e.target.value || null,
                selected_groups: null,
              })
            }
            className="mt-1.5 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-900"
          >
            <option value="">None (overall series)</option>
            {dimensionColumns.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="fc-missing" className="text-xs font-medium text-slate-700">
            Missing Period Policy
          </label>
          <select
            id="fc-missing"
            value={draft.missing_period_policy ?? 'zero'}
            onChange={(e) =>
              onChange({
                ...draft,
                missing_period_policy: e.target.value as MissingPeriodPolicy,
              })
            }
            className="mt-1.5 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-900"
          >
            <option value="zero">Fill with 0</option>
            <option value="interpolate">Linear interpolation</option>
            <option value="ffill">Forward fill</option>
            <option value="strict">Do not fill (strict)</option>
          </select>
        </div>

        <div>
          <label htmlFor="fc-anomaly" className="text-xs font-medium text-slate-700">
            Anomaly Handling
          </label>
          <select
            id="fc-anomaly"
            value={draft.anomaly_policy ?? 'keep'}
            onChange={(e) =>
              onChange({ ...draft, anomaly_policy: e.target.value as AnomalyPolicy })
            }
            className="mt-1.5 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-900"
          >
            <option value="keep">Keep original values</option>
            <option value="clip_iqr">Clip to IQR bounds</option>
          </select>
        </div>
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-5 border-t border-slate-100 pt-4 text-xs text-slate-700">
        <label className="inline-flex cursor-pointer items-center gap-2">
          <input
            type="checkbox"
            checked={draft.non_negative_target ?? true}
            onChange={(e) => onChange({ ...draft, non_negative_target: e.target.checked })}
            className="h-4 w-4 rounded accent-[#4F46A5]"
          />
          Enforce non-negative forecasts
        </label>

        <div className="flex items-center gap-2">
          <span className="text-slate-500">Selection metric:</span>
          <select
            aria-label="Model selection metric"
            value={draft.selection_metric ?? 'wape'}
            onChange={(e) =>
              onChange({ ...draft, selection_metric: e.target.value as SelectionMetric })
            }
            className="h-7 rounded border border-slate-200 bg-white px-2 text-xs text-slate-800"
          >
            <option value="wape">WAPE (preferred)</option>
            <option value="mae">MAE</option>
          </select>
        </div>
      </div>

      {draft.group_by && availableGroups.length > 0 && (
        <div className="mt-4 border-t border-slate-100 pt-4">
          <p className="text-xs font-medium text-slate-700">
            Select Specific Groups (optional, max 10; defaults to top 5)
          </p>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {availableGroups.slice(0, 20).map((g) => {
              const selected = (draft.selected_groups ?? []).includes(g);
              return (
                <button
                  key={g}
                  type="button"
                  onClick={() => toggleGroup(g)}
                  className={`rounded-full border px-2.5 py-0.5 text-xs font-medium cursor-pointer transition-colors ${
                    selected
                      ? 'border-[#4F46A5] bg-[#F1F0FB] text-[#40388C]'
                      : 'border-slate-200 bg-slate-50 text-slate-600 hover:border-slate-300'
                  }`}
                >
                  {g}
                </button>
              );
            })}
          </div>
        </div>
      )}
    </section>
  );
}
