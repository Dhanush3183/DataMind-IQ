import { useEffect } from 'react';
import { AlertTriangle, RotateCcw, X } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import type { ColumnProfile, ColumnRole } from '@/types/dataset';
import {
  ALL_COLUMN_ROLES,
  formatNumber,
  formatPercentage,
  INFERRED_TYPE_LABELS,
  QUALITY_STATUS_LABELS,
  qualityStatusBadgeVariant,
  ROLE_LABELS,
} from '@/utils/format';

interface ColumnDetailPanelProps {
  column: ColumnProfile | null;
  activeRole: ColumnRole;
  onChangeRole: (role: ColumnRole) => void;
  onResetRole: () => void;
  onClose: () => void;
}

export function ColumnDetailPanel({
  column,
  activeRole,
  onChangeRole,
  onResetRole,
  onClose,
}: ColumnDetailPanelProps) {
  useEffect(() => {
    if (!column) return;
    const handleKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose();
    };
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    document.addEventListener('keydown', handleKey);
    return () => {
      document.body.style.overflow = prevOverflow;
      document.removeEventListener('keydown', handleKey);
    };
  }, [column, onClose]);

  if (!column) return null;

  const isOverridden = activeRole !== column.suggested_role;

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end"
      role="dialog"
      aria-modal="true"
      aria-labelledby="column-detail-heading"
    >
      <div
        className="fixed inset-0 bg-slate-950/40 backdrop-blur-[1px]"
        onClick={onClose}
        aria-hidden="true"
      />
      <div className="shadow-elevated relative z-10 flex h-full w-full max-w-lg flex-col border-l border-slate-200 bg-white">
        {/* Header */}
        <div className="flex items-start justify-between gap-3 border-b border-slate-200 px-6 py-5">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant={qualityStatusBadgeVariant(column.status)}>
                {QUALITY_STATUS_LABELS[column.status]}
              </Badge>
              <Badge variant="default">{INFERRED_TYPE_LABELS[column.inferred_type]}</Badge>
            </div>
            <h2
              id="column-detail-heading"
              className="mt-2 truncate text-lg font-semibold tracking-tight text-slate-900"
            >
              {column.name}
            </h2>
            {(column.is_duplicate_header || column.is_empty_header) && (
              <p className="mt-0.5 text-xs text-amber-700">
                {column.is_empty_header
                  ? 'Assigned placeholder name because the source header was empty.'
                  : `Original header "${column.original_name}" appeared more than once.`}
              </p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close column details"
            className="rounded-md p-1.5 text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-700 cursor-pointer"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 space-y-6 overflow-y-auto px-6 py-5">
          {/* Role mapping override */}
          <section className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
            <div className="flex items-center justify-between gap-2">
              <label htmlFor="detail-role-select" className="text-xs font-semibold text-slate-800">
                Semantic Role Mapping
              </label>
              {isOverridden && (
                <button
                  type="button"
                  onClick={onResetRole}
                  className="inline-flex items-center gap-1 text-xs font-medium text-blue-700 hover:text-blue-800 cursor-pointer"
                >
                  <RotateCcw className="h-3 w-3" aria-hidden="true" />
                  Reset to suggested
                </button>
              )}
            </div>
            <select
              id="detail-role-select"
              value={activeRole}
              onChange={(event) => onChangeRole(event.target.value as ColumnRole)}
              className="mt-2 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-[#28685D] focus:outline-none"
            >
              {ALL_COLUMN_ROLES.map((role) => (
                <option key={role} value={role}>
                  {ROLE_LABELS[role]}
                  {role === column.suggested_role ? ' (Suggested)' : ''}
                </option>
              ))}
            </select>
            <p className="mt-2 text-xs leading-relaxed text-slate-600">{column.role_reason}</p>
            <p className="mt-1 text-[11px] text-slate-400">
              Overrides are stored only in browser memory for this active session.
            </p>
          </section>

          {/* Counts grid */}
          <section className="grid grid-cols-2 gap-3 text-sm">
            <div className="rounded-lg border border-slate-200 p-3">
              <p className="text-xs text-slate-500">Non-empty count</p>
              <p className="mt-1 font-semibold text-slate-900">
                {formatNumber(column.non_null_count, 0)}
              </p>
            </div>
            <div className="rounded-lg border border-slate-200 p-3">
              <p className="text-xs text-slate-500">Unique values</p>
              <p className="mt-1 font-semibold text-slate-900">
                {formatNumber(column.unique_count, 0)}
              </p>
            </div>
            <div className="rounded-lg border border-slate-200 p-3">
              <p className="text-xs text-slate-500">Missing count</p>
              <p className="mt-1 font-semibold text-slate-900">
                {formatNumber(column.missing_count, 0)} ({formatPercentage(column.missing_percentage)})
              </p>
            </div>
            <div className="rounded-lg border border-slate-200 p-3">
              <p className="text-xs text-slate-500">Missing breakdown</p>
              <p className="mt-1 text-xs text-slate-700">
                Null {column.null_count} · Empty {column.empty_string_count} · Spaces{' '}
                {column.whitespace_only_count}
              </p>
            </div>
          </section>

          {/* Numeric stats */}
          {column.numeric_statistics && (
            <section className="space-y-2.5">
              <h3 className="text-xs font-semibold tracking-wider text-slate-500 uppercase">
                Numeric Statistics
              </h3>
              {column.numeric_statistics.stored_as_string && (
                <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
                  Values are stored as text; statistics reflect temporary parsing of{' '}
                  {formatNumber(column.numeric_statistics.parsed_count, 0)} value(s) without
                  modifying the original column.
                </p>
              )}
              <dl className="grid grid-cols-2 gap-3 text-sm">
                <div className="rounded-lg border border-slate-100 bg-slate-50 p-3">
                  <dt className="text-xs text-slate-500">Minimum</dt>
                  <dd className="mt-0.5 font-mono text-sm font-medium text-slate-900">
                    {formatNumber(column.numeric_statistics.minimum, 4)}
                  </dd>
                </div>
                <div className="rounded-lg border border-slate-100 bg-slate-50 p-3">
                  <dt className="text-xs text-slate-500">Maximum</dt>
                  <dd className="mt-0.5 font-mono text-sm font-medium text-slate-900">
                    {formatNumber(column.numeric_statistics.maximum, 4)}
                  </dd>
                </div>
                <div className="rounded-lg border border-slate-100 bg-slate-50 p-3">
                  <dt className="text-xs text-slate-500">Mean</dt>
                  <dd className="mt-0.5 font-mono text-sm font-medium text-slate-900">
                    {formatNumber(column.numeric_statistics.mean, 4)}
                  </dd>
                </div>
                <div className="rounded-lg border border-slate-100 bg-slate-50 p-3">
                  <dt className="text-xs text-slate-500">Median</dt>
                  <dd className="mt-0.5 font-mono text-sm font-medium text-slate-900">
                    {formatNumber(column.numeric_statistics.median, 4)}
                  </dd>
                </div>
                <div className="col-span-2 rounded-lg border border-slate-100 bg-slate-50 p-3">
                  <dt className="text-xs text-slate-500">Standard Deviation (sample)</dt>
                  <dd className="mt-0.5 font-mono text-sm font-medium text-slate-900">
                    {column.numeric_statistics.standard_deviation !== null
                      ? formatNumber(column.numeric_statistics.standard_deviation, 4)
                      : 'Insufficient values'}
                  </dd>
                </div>
              </dl>
            </section>
          )}

          {/* Date stats */}
          {column.date_statistics && (
            <section className="space-y-2.5">
              <h3 className="text-xs font-semibold tracking-wider text-slate-500 uppercase">
                Date Statistics
              </h3>
              {column.date_statistics.format_ambiguous && (
                <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
                  Date format is ambiguous (DD/MM vs MM/DD cannot be determined from the data
                  alone). Ranges shown use conservative temporary parsing.
                </p>
              )}
              <dl className="grid grid-cols-1 gap-3 text-sm sm:grid-cols-2">
                <div className="rounded-lg border border-slate-100 bg-slate-50 p-3">
                  <dt className="text-xs text-slate-500">Earliest detected date</dt>
                  <dd className="mt-0.5 font-mono text-xs text-slate-900">
                    {column.date_statistics.earliest_date ?? '—'}
                  </dd>
                </div>
                <div className="rounded-lg border border-slate-100 bg-slate-50 p-3">
                  <dt className="text-xs text-slate-500">Latest detected date</dt>
                  <dd className="mt-0.5 font-mono text-xs text-slate-900">
                    {column.date_statistics.latest_date ?? '—'}
                  </dd>
                </div>
                <div className="rounded-lg border border-slate-100 bg-slate-50 p-3">
                  <dt className="text-xs text-slate-500">Successfully parsed</dt>
                  <dd className="mt-0.5 font-medium text-slate-900">
                    {formatNumber(column.date_statistics.parsed_count, 0)}
                  </dd>
                </div>
                <div className="rounded-lg border border-slate-100 bg-slate-50 p-3">
                  <dt className="text-xs text-slate-500">Unparsed non-empty</dt>
                  <dd className="mt-0.5 font-medium text-slate-900">
                    {formatNumber(column.date_statistics.failed_parse_count, 0)}
                  </dd>
                </div>
              </dl>
            </section>
          )}

          {/* Top frequent values */}
          {column.top_values.length > 0 && (
            <section className="space-y-2.5">
              <h3 className="text-xs font-semibold tracking-wider text-slate-500 uppercase">
                Most Frequent Values
              </h3>
              <ul className="space-y-2">
                {column.top_values.map((item, idx) => (
                  <li key={`${String(item.value)}-${idx}`} className="space-y-1 text-xs">
                    <div className="flex items-center justify-between gap-3">
                      <span className="truncate font-medium text-slate-800">
                        {item.value === null ? 'null' : String(item.value)}
                      </span>
                      <span className="shrink-0 font-mono text-slate-500">
                        {formatNumber(item.count, 0)} ({item.percentage.toFixed(1)}%)
                      </span>
                    </div>
                    <div className="h-1.5 overflow-hidden rounded-full bg-slate-100">
                      <div
                        className="h-full rounded-full bg-blue-600/80"
                        style={{ width: `${Math.min(100, Math.max(2, item.percentage))}%` }}
                      />
                    </div>
                  </li>
                ))}
              </ul>
            </section>
          )}

          {/* Sample values */}
          <section className="space-y-2.5">
            <h3 className="text-xs font-semibold tracking-wider text-slate-500 uppercase">
              Sample Values
            </h3>
            {column.sample_values.length > 0 ? (
              <div className="flex flex-wrap gap-2">
                {column.sample_values.map((sample, idx) => (
                  <span
                    key={`${String(sample)}-${idx}`}
                    className="max-w-full truncate rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1 font-mono text-xs text-slate-700"
                    title={String(sample)}
                  >
                    {String(sample)}
                  </span>
                ))}
              </div>
            ) : (
              <p className="text-xs text-slate-500">No non-empty sample values available.</p>
            )}
          </section>

          {/* Warnings */}
          {column.warnings.length > 0 && (
            <section className="space-y-2">
              <h3 className="text-xs font-semibold tracking-wider text-slate-500 uppercase">
                Validation Warnings
              </h3>
              <ul className="space-y-2">
                {column.warnings.map((warning) => (
                  <li
                    key={warning}
                    className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs leading-relaxed text-amber-900"
                  >
                    <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600" aria-hidden="true" />
                    <span>{warning}</span>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>

        <div className="flex justify-end border-t border-slate-200 px-6 py-4">
          <Button variant="secondary" onClick={onClose}>
            Close
          </Button>
        </div>
      </div>
    </div>
  );
}
