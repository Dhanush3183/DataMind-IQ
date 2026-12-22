import { AlertTriangle, CheckCircle2, Info, ShieldCheck } from 'lucide-react';
import { SectionCard } from '@/components/common/SectionCard';
import { Badge } from '@/components/ui/badge';
import { Card } from '@/components/ui/card';
import type { DatasetProfileResponse, RecommendationSeverity } from '@/types/dataset';
import {
  formatNumber,
  formatPercentage,
  QUALITY_STATUS_LABELS,
  qualityStatusBadgeVariant,
  SEVERITY_LABELS,
} from '@/utils/format';

interface DataQualityTabProps {
  profile: DatasetProfileResponse;
}

function severityVariant(severity: RecommendationSeverity): 'default' | 'warning' | 'danger' {
  if (severity === 'needs_review') return 'danger';
  if (severity === 'warning') return 'warning';
  return 'default';
}

export function DataQualityTab({ profile }: DataQualityTabProps) {
  const { overview, quality } = profile;

  return (
    <div className="space-y-6">
      {/* Summary strip */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card className="p-4">
          <p className="text-xs font-medium text-slate-500">Completeness</p>
          <div className="mt-2 flex items-center justify-between gap-2">
            <p className="text-xl font-semibold text-slate-900">
              {overview.completeness_percentage !== null
                ? formatPercentage(overview.completeness_percentage)
                : 'N/A'}
            </p>
            <Badge variant={qualityStatusBadgeVariant(quality.completeness_status)}>
              {QUALITY_STATUS_LABELS[quality.completeness_status]}
            </Badge>
          </div>
          <p className="mt-1 text-[11px] text-slate-500">
            non_missing_cells ÷ total_cells × 100
          </p>
        </Card>

        <Card className="p-4">
          <p className="text-xs font-medium text-slate-500">Duplicate Rows</p>
          <div className="mt-2 flex items-center justify-between gap-2">
            <p className="text-xl font-semibold text-slate-900">
              {formatNumber(overview.duplicate_row_count, 0)}
            </p>
            <Badge variant={qualityStatusBadgeVariant(quality.duplicate_status)}>
              {QUALITY_STATUS_LABELS[quality.duplicate_status]}
            </Badge>
          </div>
          <p className="mt-1 text-[11px] text-slate-500">
            {overview.duplicate_row_percentage !== null
              ? `${formatPercentage(overview.duplicate_row_percentage)} of rows match an earlier row`
              : 'Not applicable'}
          </p>
        </Card>

        <Card className="p-4">
          <p className="text-xs font-medium text-slate-500">Empty Rows / Columns</p>
          <p className="mt-2 text-xl font-semibold text-slate-900">
            {formatNumber(quality.empty_row_count, 0)} / {formatNumber(quality.empty_column_count, 0)}
          </p>
          <p className="mt-1 text-[11px] text-slate-500">
            {quality.empty_row_numbers_sample.length > 0
              ? `Empty row #s: ${quality.empty_row_numbers_sample.join(', ')}`
              : 'No completely empty rows detected'}
          </p>
        </Card>

        <Card className="p-4">
          <p className="text-xs font-medium text-slate-500">Header Checks</p>
          <p className="mt-2 text-xl font-semibold text-slate-900">
            {quality.duplicate_column_names.length + quality.empty_header_count}
          </p>
          <p className="mt-1 text-[11px] text-slate-500">
            {quality.duplicate_column_names.length} duplicate · {quality.empty_header_count} empty
          </p>
        </Card>
      </div>

      {/* Rule-based recommendations */}
      <SectionCard
        title="Rule-Based Cleaning & Review Recommendations"
        description="Deterministic observations grounded in actual profiling evidence. No Gemini/AI generation is used for data-quality checks."
        headerAction={
          <span className="inline-flex items-center gap-1.5 text-xs text-slate-500">
            <ShieldCheck className="h-3.5 w-3.5 text-blue-600" aria-hidden="true" />
            Original data untouched
          </span>
        }
      >
        {quality.recommendations.length === 0 ? (
          <div className="flex items-center gap-2.5 rounded-lg border border-emerald-200 bg-emerald-50/70 px-4 py-3 text-sm text-emerald-900">
            <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" aria-hidden="true" />
            <span>No rule-based data-quality issues were flagged in this dataset.</span>
          </div>
        ) : (
          <ul className="space-y-3">
            {quality.recommendations.map((rec, idx) => (
              <li
                key={`${rec.category}-${rec.column ?? 'all'}-${idx}`}
                className="rounded-xl border border-slate-200 bg-slate-50/60 p-4"
              >
                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant={severityVariant(rec.severity)}>
                    {SEVERITY_LABELS[rec.severity]}
                  </Badge>
                  {rec.column && <Badge variant="brand">{rec.column}</Badge>}
                  <span className="text-[11px] text-slate-400 uppercase">{rec.category.replace('_', ' ')}</span>
                </div>
                <h4 className="mt-2 text-sm font-semibold text-slate-900">{rec.title}</h4>
                <p className="mt-1 text-xs leading-relaxed text-slate-700">{rec.message}</p>
                <p className="mt-1.5 font-mono text-[11px] text-slate-500">
                  Evidence: {rec.evidence}
                </p>
              </li>
            ))}
          </ul>
        )}
      </SectionCard>

      {/* Missing-value breakdown table */}
      <SectionCard
        title="Missing-Value Breakdown by Column"
        description="Counts true nulls, empty strings, and whitespace-only cells separately."
      >
        <div className="-mx-5 overflow-x-auto sm:-mx-6">
          <table className="w-full min-w-[680px] border-collapse text-left text-sm">
            <thead>
              <tr className="border-y border-slate-200 bg-slate-50 text-xs font-semibold text-slate-600">
                <th className="py-2.5 pr-3 pl-5 sm:pl-6">Column</th>
                <th className="px-3 py-2.5 text-right">Null</th>
                <th className="px-3 py-2.5 text-right">Empty String</th>
                <th className="px-3 py-2.5 text-right">Whitespace</th>
                <th className="px-3 py-2.5 text-right">Total Missing</th>
                <th className="px-3 py-2.5">Missing %</th>
                <th className="py-2.5 pr-5 pl-3 sm:pr-6">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 bg-white">
              {quality.missing_values.map((item) => {
                const pct = item.missing_percentage ?? 0;
                return (
                  <tr key={item.column} className="hover:bg-slate-50/70">
                    <td className="max-w-[200px] truncate py-2.5 pr-3 pl-5 font-medium text-slate-900 sm:pl-6">
                      {item.column}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono text-xs text-slate-700 tabular-nums">
                      {formatNumber(item.null_count, 0)}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono text-xs text-slate-700 tabular-nums">
                      {formatNumber(item.empty_string_count, 0)}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono text-xs text-slate-700 tabular-nums">
                      {formatNumber(item.whitespace_only_count, 0)}
                    </td>
                    <td className="px-3 py-2.5 text-right font-medium text-slate-900 tabular-nums">
                      {formatNumber(item.missing_count, 0)}
                    </td>
                    <td className="px-3 py-2.5">
                      <div className="flex items-center gap-2">
                        <div className="h-1.5 w-20 overflow-hidden rounded-full bg-slate-100">
                          <div
                            className={`h-full rounded-full ${
                              pct >= 20 ? 'bg-rose-500' : pct > 0 ? 'bg-amber-500' : 'bg-emerald-500'
                            }`}
                            style={{ width: `${Math.min(100, pct)}%` }}
                          />
                        </div>
                        <span className="font-mono text-xs text-slate-600 tabular-nums">
                          {formatPercentage(item.missing_percentage)}
                        </span>
                      </div>
                    </td>
                    <td className="py-2.5 pr-5 pl-3 sm:pr-6">
                      <Badge variant={qualityStatusBadgeVariant(item.status)}>
                        {QUALITY_STATUS_LABELS[item.status]}
                      </Badge>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </SectionCard>

      {/* Type & Text consistency diagnostics */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <SectionCard
          title="Type Consistency Checks"
          description="Detects numeric/date values stored as text, mixed types, and ambiguous date formats."
        >
          {quality.type_issues.length === 0 ? (
            <p className="flex items-center gap-2 text-xs text-slate-600">
              <CheckCircle2 className="h-4 w-4 text-emerald-600" aria-hidden="true" />
              No type-consistency issues detected.
            </p>
          ) : (
            <ul className="space-y-3">
              {quality.type_issues.map((issue, idx) => (
                <li
                  key={`${issue.column}-${issue.issue_type}-${idx}`}
                  className="rounded-lg border border-slate-200 bg-slate-50/70 p-3.5 text-xs"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant={severityVariant(issue.severity)}>
                      {SEVERITY_LABELS[issue.severity]}
                    </Badge>
                    <span className="font-semibold text-slate-900">{issue.column}</span>
                  </div>
                  <p className="mt-1.5 leading-relaxed text-slate-700">{issue.message}</p>
                  {issue.sample_values.length > 0 && (
                    <p className="mt-1 font-mono text-[11px] text-slate-500">
                      Samples: {issue.sample_values.map((s) => String(s)).join(', ')}
                    </p>
                  )}
                </li>
              ))}
            </ul>
          )}
        </SectionCard>

        <SectionCard
          title="Text & Category Consistency"
          description="Flags possible whitespace, capitalization variants, sentinel placeholders, and high cardinality."
        >
          {quality.text_inconsistencies.length === 0 ? (
            <p className="flex items-center gap-2 text-xs text-slate-600">
              <CheckCircle2 className="h-4 w-4 text-emerald-600" aria-hidden="true" />
              No potential text inconsistencies detected.
            </p>
          ) : (
            <ul className="space-y-3">
              {quality.text_inconsistencies.map((item, idx) => (
                <li
                  key={`${item.column}-${item.issue_type}-${idx}`}
                  className="rounded-lg border border-slate-200 bg-slate-50/70 p-3.5 text-xs"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant={severityVariant(item.severity)}>
                      {SEVERITY_LABELS[item.severity]}
                    </Badge>
                    <span className="font-semibold text-slate-900">{item.column}</span>
                  </div>
                  <p className="mt-1.5 leading-relaxed text-slate-700">{item.message}</p>
                  {item.examples.length > 0 && (
                    <p className="mt-1 font-mono text-[11px] text-slate-500">
                      Examples: {item.examples.join(' · ')}
                    </p>
                  )}
                </li>
              ))}
            </ul>
          )}
        </SectionCard>
      </div>

      {/* Duplicate identifier diagnostics */}
      {quality.duplicate_identifiers.length > 0 && (
        <SectionCard
          title="Repeated Identifier Values"
          description="Identifier-like columns containing repeated non-empty values."
        >
          <ul className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            {quality.duplicate_identifiers.map((item) => (
              <li
                key={item.column}
                className="flex items-start gap-2.5 rounded-lg border border-amber-200 bg-amber-50/70 p-3.5 text-xs text-amber-900"
              >
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" aria-hidden="true" />
                <div>
                  <p className="font-semibold">{item.column}</p>
                  <p className="mt-0.5">
                    {formatNumber(item.duplicate_value_count, 0)} repeated value(s) (
                    {formatNumber(item.unique_count, 0)} unique across{' '}
                    {formatNumber(item.non_null_count, 0)} non-empty rows).
                  </p>
                </div>
              </li>
            ))}
          </ul>
        </SectionCard>
      )}

      <p className="flex items-start gap-2 text-xs text-slate-500">
        <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-400" aria-hidden="true" />
        <span>
          Quality labels (Good, Warning, Needs review) follow transparent rules on completeness,
          duplicates, headers, and parsing consistency. No arbitrary composite score is invented.
        </span>
      </p>
    </div>
  );
}
